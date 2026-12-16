import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.io.EOFException
import java.io.InputStream
import java.util.concurrent.TimeUnit
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.CountDownLatch
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

object SystemClock {
    var now = 0L
    fun elapsedRealtime() = now
}
object Log {
    fun i(tag: String, message: String) {}
    fun w(tag: String, message: String, error: Exception? = null) {}
    fun d(tag: String, message: String) {}
    fun e(tag: String, message: String) {}
}
class Preferences {
    val values = mutableMapOf<String, Any>()
    fun getString(key: String, fallback: String?) = values[key] as? String ?: fallback
    fun getInt(key: String, fallback: Int) = values[key] as? Int ?: fallback
    fun getLong(key: String, fallback: Long) = values[key] as? Long ?: fallback
    fun edit() = Editor()
    inner class Editor {
        fun putString(key: String, value: String) = apply { values[key] = value }
        fun putInt(key: String, value: Int) = apply { values[key] = value }
        fun putLong(key: String, value: Long) = apply { values[key] = value }
        fun putBoolean(key: String, value: Boolean) = apply { values[key] = value }
        fun remove(key: String) = apply { values.remove(key) }
        fun apply() {}
    }
}
data class InetSocketAddress(val host: String, val port: Int)
object Network {
    val tried = mutableListOf<Pair<String, Int>>()
    val unreachable = mutableSetOf<Pair<String, Int>>()
    val replies = ArrayDeque<Any>()
    val handshakeInput = mutableMapOf<Pair<String, Int>, ByteArray>()
    val handshakeErrors = mutableMapOf<Pair<String, Int>, Throwable>()
    val handshakes = mutableListOf<Pair<String, Int>>()
    val webSockets = mutableListOf<Pair<String, Int>>()
    val unreachableWebSockets = mutableSetOf<Pair<String, Int>>()
    fun reset(vararg results: Any) {
        tried.clear(); unreachable.clear(); replies.clear(); replies.addAll(results.toList())
        handshakeInput.clear(); handshakeErrors.clear(); handshakes.clear()
        webSockets.clear(); unreachableWebSockets.clear()
        SystemClock.now = 0
    }
}
class Socket {
    val readGate = CountDownLatch(1)
    var lateGate: CountDownLatch? = null
    var soTimeout = 0
    var closed = false
    fun connect(address: InetSocketAddress, timeout: Int) {
        check(timeout == 5000)
        val endpoint = address.host to address.port
        Network.tried.add(endpoint)
        if (endpoint in Network.unreachable) {
            SystemClock.now += timeout
            throw IOException("connect timed out")
        }
    }
    fun getInputStream() = ByteArrayInputStream(byteArrayOf())
    fun getOutputStream() = ByteArrayOutputStream()
    fun close() { closed = true; readGate.countDown() }
}
object R { object string { const val steam_invalid_credentials = 1 } }
class Context { fun getString(identifier: Int) = "Invalid credentials" }
class SteamCMWebSocket {
    val readGate = CountDownLatch(1)
    fun open(host: String, port: Int) {
        Network.webSockets.add(host to port)
        if ((host to port) in Network.unreachableWebSockets) throw IOException("WSS unavailable")
    }
    fun close() { readGate.countDown() }
}
sealed class LoginState {
    object Success : LoginState()
    object NeedEmailCode : LoginState()
    object NeedTwoFactor : LoginState()
    data class Failed(val result: Int, val message: String) : LoginState()
    data class Error(val message: String) : LoginState()
}

class Session(val prefs: Preferences = Preferences()) {
    companion object {
        const val TAG = "test"
        ACTUAL_RESULTS
        const val APPID = 225840
        val CM_SERVERS = emptyList<Pair<String, Int>>()
        val sessions = mutableListOf<Session>()
    }
    var encrypted = false
    var currentSteamId = 0L
    var currentSessionId = 0
    var currentCMEndpoint: Pair<String, Int>? = null
    var cmWebSocket: SteamCMWebSocket? = null
    var socket: Socket? = null
    var input: InputStream? = null
    var output: ByteArrayOutputStream? = null
    var connected = false
    var loggedIn = false
    val ctx = Context()
    var heartbeats = 0
    @Volatile private var readerThread: Thread? = null
    private val readerStateLock = Any()
    private val authMutex = Mutex()
    private val connectLock = Mutex()
    @Volatile private var expectDisconnect = false
    @Volatile private var logonFuture: CompletableFuture<Int>? = null
    private var heartbeatJob: Thread? = null
    private val gameConnectTokens = ConcurrentHashMap<Int, Int>()
    private val ticketsByGame = mutableMapOf<Int, Int>()
    private val ticketChangeLock = Any()
    private val pendingJobs = ConcurrentHashMap<Int, CompletableFuture<Int>>()
    private var currentGamePlaying: Int? = null
    private var authSession: String? = null
    var sends = 0
    var disconnects = 0
    var cacheRefreshes = 0
    var cmDirectoryCache = listOf("cached" to 27017)
    var cmDirectoryCachedAt = 123L
    var wssDirectoryCache = emptyList<Pair<String, Int>>()
    var wssDirectoryCachedAt = 0L
    var wssDirectory = emptyList<Pair<String, Int>>()
    fun webSocketCMServers() = wssDirectory
    var directory = (0..15).map { "cm$it.example" to 27017 }
    val used = mutableListOf<Pair<String, Int>>()
    val delays = mutableListOf<Long>()
    var sendHook: (() -> Unit)? = null
    @Volatile var packetsHandled = 0
    init { sessions.add(this) }
    fun discoverCMServers(): List<Pair<String, Int>> {
        if (cmDirectoryCache.isEmpty()) cacheRefreshes++
        cmDirectoryCache = directory
        return directory
    }
    fun doHandshake() {
        val endpoint = checkNotNull(currentCMEndpoint)
        Network.handshakes.add(endpoint)
        if (cmWebSocket != null) { encrypted = false; return }
        Network.handshakeErrors[endpoint]?.let { throw it }
        Network.handshakeInput[endpoint]?.let { bytes ->
            input = ByteArrayInputStream(bytes)
            readExact(4)
        }
        encrypted = true
    }
    fun authErrorMessage(error: Exception) = error.message ?: "connection error"
    fun startHeartbeat() { heartbeats++ }
    fun sendOnline() {}
    fun sendGamesPlayed(app: Int) { check(app == APPID) }
    fun finalizeLogin(result: Int) = handleLogonResult(result)
    fun closeP2P() { disconnects++ }
    fun scheduleReconnect() { error("unexpected reconnect during pre-logon recovery") }
    fun readPacket(): Int {
        cmWebSocket?.let {
            it.readGate.await()
            throw IOException("WebSocket closed")
        }
        val source = socket ?: throw IOException("no socket")
        while (true) {
            try { source.readGate.await(); break }
            catch (error: InterruptedException) { if (source.lateGate == null) throw error }
        }
        source.lateGate?.let { gate ->
            while (true) {
                try { gate.await(); break }
                catch (_: InterruptedException) {}
            }
            return 0
        }
        throw IOException("socket closed")
    }
    fun handlePacket(packet: Int) { packetsHandled++ }
    fun reader() = readerThread
    fun shutdown() { disconnect() }
    suspend fun delay(duration: Long) { delays.add(duration); SystemClock.now += duration }
    suspend fun sendLogonOnce(username: String, password: String?, authCode: String?,
        twoFactorCode: String?, loginKey: String?, steamId: Long?, accessToken: String?, timeoutMs: Long): Int {
        check(username == "test-user" && accessToken == "test-refresh")
        check(password == null && authCode == null && twoFactorCode == null && loginKey == null && steamId == null)
        check(timeoutMs in 1..30000)
        sends++; used.add(checkNotNull(currentCMEndpoint)); sendHook?.invoke()
        val reply = Network.replies.removeFirst()
        if (reply is Throwable) throw reply
        return reply as Int
    }
    suspend fun login(): Int {
        return sendLogon("test-user", null, null, null, null, null, "test-refresh")
    }
    fun exact(length: Int) = readExact(length)
    suspend fun connectOnly(excluded: Set<Pair<String, Int>> = emptySet()) { connectSocket(excluded) }
    suspend fun bootstrapTCP() { connectSocket(); doHandshake(); startReader() }
    fun recent(host: String, port: Int) = hasRecentCMFailure(host, port)
    ACTUAL_CONNECT
    ACTUAL_ORDERING
    ACTUAL_RECOVERY
    ACTUAL_READER
    ACTUAL_DISCONNECT
    ACTUAL_RESULT_HANDLER
    ACTUAL_READ_EXACT
    ACTUAL_PUBLIC_CONNECT
    ACTUAL_STORED_LOGIN
}

fun main() = runBlocking {
    val bad = "cm0.example" to 27017
    val good = "cm1.example" to 27017
    val web = "cm-web.example" to 443
    run {
        Network.reset(1)
        val session = Session()
        session.wssDirectory = listOf(web)
        session.connect()
        check(session.cmWebSocket != null && !session.encrypted && session.connected)
        check(session.prefs.values["last_wss_cm_host"] == null)
        check(session.login() == 1 && session.used == listOf(web) && Network.tried.isEmpty())
        check(session.prefs.values["last_wss_cm_host"] == web.first)
        check(session.prefs.values["last_cm_host"] == null)
    }
    run {
        Network.reset(20, 1)
        val session = Session()
        session.wssDirectory = listOf(web)
        session.prefs.values["preferred_cm_host"] = bad.first
        session.prefs.values["preferred_cm_port"] = bad.second
        check(session.login() == 1 && session.used == listOf(web, bad))
        check(session.cmWebSocket == null && session.recent(web.first, web.second))
    }
    run {
        Network.reset(20, 1)
        val session = Session()
        session.wssDirectory = listOf(web)
        session.bootstrapTCP()
        check(session.login() == 1 && session.used == listOf(bad, web))
        check(session.cmWebSocket != null && session.recent(bad.first, bad.second))
    }
    run {
        Network.reset(20, 1)
        val session = Session()
        session.wssDirectory = listOf(web)
        check(session.login() == 1 && session.used == listOf(web, bad))
        check(session.cmWebSocket == null && session.prefs.values["last_wss_cm_host"] == null)
        check(session.recent(web.first, web.second))
    }
    run {
        Network.reset(1)
        Network.unreachableWebSockets.add(web)
        val session = Session()
        session.wssDirectory = listOf(web)
        check(session.login() == 1 && session.used == listOf(bad))
        check(session.recent(web.first, web.second))
    }
    for (partial in listOf(byteArrayOf(), byteArrayOf(1, 2))) {
        Network.reset(1)
        Network.handshakeInput[bad] = partial
        val session = Session()
        session.prefs.values["account_name"] = "test-user"
        session.prefs.values["refresh_token"] = "test-refresh"
        check(session.loginWithStoredRefreshToken() === LoginState.Success)
        check(Network.handshakes == listOf(bad, good) && session.used == listOf(good))
        check(session.sends == 1 && session.disconnects == 1 && session.recent(bad.first, bad.second))
    }
    run {
        Network.reset(1)
        Network.handshakeErrors[bad] = java.net.SocketException("Connection reset during handshake")
        val session = Session()
        check(session.login() == 1 && session.used == listOf(good) && session.disconnects == 1)
    }
    run {
        Network.reset(1)
        Network.handshakeInput[bad] = byteArrayOf()
        val session = Session()
        session.connect()
        check(Network.handshakes == listOf(bad, good) && session.connected && !session.loggedIn)
        check(session.prefs.values["last_cm_host"] == null)
        check(session.login() == 1 && session.prefs.values["last_cm_host"] == good.first)
    }
    run {
        Network.reset(1)
        val session = Session()
        session.directory.take(3).forEach { Network.handshakeInput[it] = byteArrayOf() }
        session.prefs.values["account_name"] = "test-user"
        session.prefs.values["refresh_token"] = "test-refresh"
        check(session.loginWithStoredRefreshToken() === LoginState.Success)
        check(session.used == listOf(session.directory[3]) && session.sends == 1)
        check(session.disconnects == 3 && session.cacheRefreshes == 1)
    }
    run {
        Network.reset()
        val session = Session()
        session.directory.take(4).forEach { Network.handshakeInput[it] = byteArrayOf() }
        session.prefs.values["account_name"] = "test-user"
        session.prefs.values["refresh_token"] = "test-refresh"
        check(session.loginWithStoredRefreshToken() is LoginState.Error)
        check(session.sends == 0 && session.disconnects == 4 && Network.handshakes.distinct().size == 4)
        check(session.prefs.values["refresh_token"] == "test-refresh")
    }
    run {
        Network.reset()
        Network.handshakeErrors[bad] = CancellationException("cancelled during handshake")
        val session = Session()
        try { session.login(); error("expected cancellation") } catch (_: CancellationException) {}
        check(session.sends == 0 && session.disconnects == 1 && !session.recent(bad.first, bad.second))
    }
    run {
        val session = Session()
        session.input = ByteArrayInputStream(byteArrayOf(1, 2, 3, 4))
        check(session.exact(4).contentEquals(byteArrayOf(1, 2, 3, 4)))
        try { session.exact(1); error("expected EOF") } catch (_: EOFException) {}
        session.input = null
        try { session.exact(1); error("expected missing stream") } catch (_: IOException) {}
        session.input = object : InputStream() {
            override fun read(): Int = 0
            override fun read(bytes: ByteArray, offset: Int, length: Int): Int = 0
        }
        try { session.exact(1); error("expected no-progress rejection") } catch (_: IOException) {}
    }
    for (temporary in listOf(20, 48, IOException("connection reset"))) {
        Network.reset(temporary, 1)
        val first = Session()
        first.prefs.values["refresh_token"] = "preserved-token"
        check(first.login() == 1)
        check(first.used == listOf(bad, good) && first.sends == 2 && first.disconnects == 1)
        check(first.prefs.values["last_cm_host"] == good.first && first.recent(bad.first, bad.second))
        check(first.prefs.values["default_cm_host"] == bad.first)
        check(first.prefs.values["refresh_token"] == "preserved-token")
        val second = Session(first.prefs)
        Network.reset(1)
        check(second.login() == 1 && Network.tried == listOf(good))
    }
    for (terminal in listOf(5, 43, 63, 65, 84, 85, 88, 89)) {
        Network.reset(terminal)
        val session = Session()
        check(session.login() == terminal && session.sends == 1 && session.disconnects == 0)
        check(!session.recent(bad.first, bad.second) && session.prefs.values["last_cm_host"] == null)
    }
    run {
        Network.reset(20, 48, 20, 48)
        val session = Session()
        check(session.login() == 48 && session.sends == 4 && session.disconnects == 4)
        check(session.used.distinct().size == 4 && session.cacheRefreshes == 1)
        check(session.delays == listOf(500L, 1000L, 1500L))
        check(session.prefs.values["last_cm_host"] == null)
    }
    run {
        Network.reset(IOException("lost"), IOException("lost"), IOException("lost"), IOException("lost"))
        val session = Session()
        try { session.login(); error("expected failure") } catch (_: IOException) {}
        check(session.sends == 4 && session.disconnects == 4 && session.used.distinct().size == 4)
    }
    run {
        Network.reset(IOException("deadline"))
        val session = Session()
        session.sendHook = { SystemClock.now += 120000 }
        try { session.login(); error("expected deadline") } catch (_: IOException) {}
        check(session.sends == 1 && session.disconnects == 1)
    }
    run {
        Network.reset(CancellationException("cancelled"))
        val session = Session()
        try { session.login(); error("expected cancellation") } catch (_: CancellationException) {}
        check(session.sends == 1 && session.disconnects == 1 && !session.recent(bad.first, bad.second))
    }
    run {
        Network.reset(1)
        val session = Session()
        session.sendHook = { if (session.sends == 1) session.connected = false }
        Network.replies.addLast(1)
        check(session.login() == 1 && session.used == listOf(bad, good))
    }
    run {
        Network.reset(20, 1)
        val session = Session()
        val release = CountDownLatch(1)
        var oldReader: Thread? = null
        session.sendHook = {
            if (session.sends == 1) {
                session.socket!!.lateGate = release
                oldReader = session.reader()
            }
        }
        check(session.login() == 1)
        release.countDown(); oldReader!!.join(1000)
        check(!oldReader!!.isAlive && session.connected && session.currentCMEndpoint == good)
        check(session.packetsHandled == 0)
    }
    run {
        Network.reset()
        val session = Session()
        session.prefs.values["cm_connect_failed:${bad.first}:${bad.second}"] = System.currentTimeMillis()
        session.connectOnly()
        check(session.recent(bad.first, bad.second))
        check(session.currentCMEndpoint == good)
        check(session.prefs.values["last_cm_host"] == null)
    }
    run {
        Network.reset()
        val session = Session()
        session.connectOnly(session.directory.take(12).toSet())
        check(Network.tried == listOf(session.directory[12]))
    }
    run {
        Network.reset()
        val session = Session()
        session.prefs.values["preferred_cm_host"] = bad.first
        session.prefs.values["preferred_cm_port"] = bad.second
        Network.unreachable.add(bad)
        session.connectOnly()
        check(Network.tried.count { it == bad } == 1 && session.currentCMEndpoint == good)
    }
    run {
        val session = Session()
        session.prefs.values["cm_connect_failed:${bad.first}:${bad.second}"] = System.currentTimeMillis() + 86400000L
        check(!session.recent(bad.first, bad.second))
    }
    run {
        Network.reset(1)
        val session = Session()
        check(session.login() == 1 && session.finalizeLogin(1) === LoginState.Success)
        check(session.loggedIn && session.heartbeats == 1)
        session.shutdown()
        check(session.finalizeLogin(1) is LoginState.Error && !session.loggedIn && session.heartbeats == 1)
        val failure = session.finalizeLogin(20)
        check(failure is LoginState.Failed && failure.result == 20 && failure.message.contains("temporarily unavailable"))
    }
    println("CM sign-in recovery: transient failover, durable promotion, bounded retries, cancellation and credential rejection passed")
    Session.sessions.forEach { it.shutdown() }
}
