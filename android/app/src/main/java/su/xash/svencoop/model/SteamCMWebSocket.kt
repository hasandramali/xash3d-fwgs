package su.xash.svencoop.model

import java.io.IOException
import java.net.InetAddress
import java.net.Socket
import java.net.SocketTimeoutException
import java.util.ArrayDeque
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import okhttp3.HttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import okio.ByteString.Companion.toByteString
import javax.net.SocketFactory

internal class SteamCMWebSocket : WebSocketListener() {
    companion object {
        private const val MAX_MESSAGE_BYTES = 1_000_000
        private const val MAX_PENDING_BYTES = 4_000_000
        private const val MAX_PENDING_MESSAGES = 64
        private val client = OkHttpClient.Builder()
            .connectTimeout(7, TimeUnit.SECONDS)
            .readTimeout(0, TimeUnit.SECONDS)
            .writeTimeout(10, TimeUnit.SECONDS)
            .pingInterval(0, TimeUnit.SECONDS)
            .followSslRedirects(false)
            .build()
    }

    private val ready = CountDownLatch(1)
    private val monitor = Object()
    private val messages = ArrayDeque<ByteArray>()
    private var pendingBytes = 0
    private var failure: IOException? = null
    private var opened = false
    private var socket: WebSocket? = null
    @Volatile private var networkSocket: Socket? = null
    val localAddress: InetAddress?
        get() = networkSocket?.takeIf { it.isConnected }?.localAddress

    private val socketFactory = object : SocketFactory() {
        private val delegate = SocketFactory.getDefault()
        private fun track(socket: Socket) = socket.also { networkSocket = it }
        override fun createSocket() = track(delegate.createSocket())
        override fun createSocket(host: String, port: Int) = track(delegate.createSocket(host, port))
        override fun createSocket(host: InetAddress, port: Int) = track(delegate.createSocket(host, port))
        override fun createSocket(host: String, port: Int, local: InetAddress, localPort: Int) =
            track(delegate.createSocket(host, port, local, localPort))
        override fun createSocket(host: InetAddress, port: Int, local: InetAddress, localPort: Int) =
            track(delegate.createSocket(host, port, local, localPort))
    }

    fun open(host: String, port: Int) {
        val url = HttpUrl.Builder().scheme("https").host(host).port(port)
            .addPathSegment("cmsocket").addPathSegment("").build()
        val connectionClient = client.newBuilder().socketFactory(socketFactory).build()
        val created = connectionClient.newWebSocket(Request.Builder().url(url).build(), this)
        synchronized(monitor) {
            if (failure != null) created.cancel() else socket = created
        }
        try {
            if (!ready.await(8, TimeUnit.SECONDS)) throw IOException("Steam WebSocket handshake timed out")
            synchronized(monitor) {
                failure?.let { throw it }
                if (!opened) throw IOException("Steam WebSocket did not open")
            }
        } catch (error: Exception) {
            close()
            throw error
        }
    }

    override fun onOpen(webSocket: WebSocket, response: Response) {
        synchronized(monitor) {
            if (failure != null) webSocket.cancel() else {
                socket = webSocket
                opened = true
            }
            ready.countDown()
        }
    }

    override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
        if (bytes.size == 0) return
        synchronized(monitor) {
            if (failure != null) return
            if (bytes.size > MAX_MESSAGE_BYTES || messages.size >= MAX_PENDING_MESSAGES ||
                bytes.size > MAX_PENDING_BYTES - pendingBytes) {
                fail(IOException("Steam WebSocket receive queue limit exceeded"))
                return
            }
            messages.addLast(bytes.toByteArray())
            pendingBytes += bytes.size
            monitor.notifyAll()
        }
    }

    override fun onMessage(webSocket: WebSocket, text: String) {
        fail(IOException("Unexpected text message from Steam CM"))
    }

    override fun onFailure(webSocket: WebSocket, error: Throwable, response: Response?) {
        fail(IOException("Steam WebSocket connection failed", error))
    }

    override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
        fail(IOException("Steam WebSocket closed ($code)"))
    }

    override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
        fail(IOException("Steam WebSocket closed ($code)"))
    }

    fun receive(): ByteArray = receive(0L)

    // Timed variant mirroring a TCP socket soTimeout: throws
    // SocketTimeoutException when no complete message arrives within
    // timeoutMs. timeoutMs <= 0 waits indefinitely (receive()).
    fun receive(timeoutMs: Long): ByteArray = synchronized(monitor) {
        if (timeoutMs > 0L) {
            val deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(timeoutMs)
            while (messages.isEmpty() && failure == null) {
                val remainingMs = TimeUnit.NANOSECONDS.toMillis(deadline - System.nanoTime())
                if (remainingMs <= 0L) throw SocketTimeoutException("Steam WebSocket receive timed out")
                monitor.wait(remainingMs)
            }
        } else {
            while (messages.isEmpty() && failure == null) monitor.wait()
        }
        failure?.let { throw it }
        messages.removeFirst().also { pendingBytes -= it.size }
    }

    fun send(bytes: ByteArray) {
        synchronized(monitor) {
            failure?.let { throw it }
            if (!opened || bytes.size > MAX_MESSAGE_BYTES || socket?.send(bytes.toByteString()) != true)
                throw IOException("Steam WebSocket send failed")
        }
    }

    fun close() {
        fail(IOException("Steam WebSocket disconnected"))
    }

    private fun fail(error: IOException) {
        synchronized(monitor) {
            if (failure != null) return
            failure = error
            messages.clear()
            pendingBytes = 0
            socket?.cancel()
            ready.countDown()
            monitor.notifyAll()
        }
    }
}
