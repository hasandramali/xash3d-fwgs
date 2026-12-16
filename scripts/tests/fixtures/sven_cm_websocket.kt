package su.xash.svencoop.model

import java.io.ByteArrayInputStream
import java.io.IOException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.zip.GZIPInputStream
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okio.ByteString
import okio.ByteString.Companion.toByteString

internal class ControlledSocket : WebSocket {
    var cancelled = false
    val sent = mutableListOf<ByteString>()
    override fun request() = Request.Builder().url("https://localhost/cmsocket/").build()
    override fun queueSize() = 0L
    override fun send(text: String) = error("binary frames required")
    override fun send(bytes: ByteString): Boolean { sent.add(bytes); return !cancelled }
    override fun close(code: Int, reason: String?) = true
    override fun cancel() { cancelled = true }
}

private fun expectClosed(transport: SteamCMWebSocket) {
    try { transport.receive(); error("expected closed connection") } catch (_: IOException) {}
}

private fun word(value: Int) = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(value).array()
private fun intAt(bytes: ByteArray, offset: Int) =
    ByteBuffer.wrap(bytes, offset, 4).order(ByteOrder.LITTLE_ENDIAN).int
private fun varint(number: Long): ByteArray {
    var remaining = number
    val bytes = ArrayList<Byte>()
    do {
        bytes.add(((remaining and 127) or if (remaining ushr 7 != 0L) 128 else 0).toByte())
        remaining = remaining ushr 7
    } while (remaining != 0L)
    return bytes.toByteArray()
}
private fun number(field: Int, value: Long) = varint((field shl 3).toLong()) + varint(value)
private fun data(field: Int, value: ByteArray) = varint(((field shl 3) or 2).toLong()) + varint(value.size.toLong()) + value

private fun anonymousProbe(host: String, port: Int) {
    val transport = SteamCMWebSocket()
    val finished = CountDownLatch(1)
    Thread {
        if (!finished.await(25, TimeUnit.SECONDS)) transport.close()
    }.apply { isDaemon = true; start() }
    try {
        transport.open(host, port)
        fun message(emsg: Int, body: ByteArray) {
            val header = byteArrayOf(9) + ByteBuffer.allocate(8).order(ByteOrder.LITTLE_ENDIAN)
                .putLong((1L shl 56) or (10L shl 52)).array() + number(2, 0)
            transport.send(word(emsg or Int.MIN_VALUE) + word(header.size) + header + body)
        }
        message(9805, number(1, 65581))
        message(5514, number(1, 65581) + data(6, "english".toByteArray()) +
            number(7, (-500L) and 0xffffffffL) + data(30, "SvenClient transport test".toByteArray()))
        fun messages(pdu: ByteArray): List<ByteArray> {
            if (intAt(pdu, 0) and Int.MAX_VALUE != 1) return listOf(pdu)
            val body = pdu.copyOfRange(8 + intAt(pdu, 4), pdu.size)
            var cursor = 0
            fun read(): Int {
                var result = 0
                var shift = 0
                while (true) {
                    val next = body[cursor++].toInt() and 255
                    result = result or ((next and 127) shl shift)
                    if (next and 128 == 0) return result
                    shift += 7
                }
            }
            var unpackedSize = 0
            var packed = byteArrayOf()
            while (cursor < body.size) {
                when (val tag = read()) {
                    8 -> unpackedSize = read()
                    18 -> { val size = read(); packed = body.copyOfRange(cursor, cursor + size); cursor += size }
                    else -> error("unexpected Multi field $tag")
                }
            }
            val stream = if (unpackedSize > 0) GZIPInputStream(ByteArrayInputStream(packed)).readBytes() else packed
            cursor = 0
            val result = mutableListOf<ByteArray>()
            while (cursor < stream.size) {
                val size = intAt(stream, cursor); cursor += 4
                result.addAll(messages(stream.copyOfRange(cursor, cursor + size))); cursor += size
            }
            return result
        }
        while (true) {
            for (pdu in messages(transport.receive())) {
                if (intAt(pdu, 0) and Int.MAX_VALUE != 751) continue
                val offset = 8 + intAt(pdu, 4)
                check(pdu[offset].toInt() == 8 && pdu[offset + 1].toInt() == 1) { "anonymous logon rejected" }
                println("Verified WSS anonymous logon: $host:$port; local IPv4=${transport.localAddress?.hostAddress}")
                message(706, byteArrayOf())
                return
            }
        }
    } finally { finished.countDown(); transport.close() }
}

fun main(args: Array<String>) {
    if (args.size == 2) {
        anonymousProbe(args[0], args[1].toInt())
        kotlin.system.exitProcess(0)
    }
    val response = Response.Builder().request(Request.Builder().url("https://localhost").build())
        .protocol(Protocol.HTTP_1_1).code(101).message("Switching Protocols").build()
    checkFraming(response)
    run {
        val transport = SteamCMWebSocket(); val socket = ControlledSocket()
        transport.onOpen(socket, response)
        val pdu = byteArrayOf(1, 2, 3, 4, 5, 6, 7, 8)
        transport.send(pdu)
        check(socket.sent.single() == pdu.toByteString())
        transport.onMessage(socket, ByteString.EMPTY)
        transport.onMessage(socket, pdu.toByteString())
        transport.onMessage(socket, byteArrayOf(9).toByteString())
        check(transport.receive().contentEquals(pdu))
        check(transport.receive().contentEquals(byteArrayOf(9)))
        transport.close(); check(socket.cancelled); expectClosed(transport)
        try { transport.send(pdu); error("send after close") } catch (_: IOException) {}
    }
    for (mode in 0..3) {
        val transport = SteamCMWebSocket(); val socket = ControlledSocket()
        transport.onOpen(socket, response)
        when (mode) {
            0 -> transport.onMessage(socket, ByteArray(1_000_001).toByteString())
            1 -> repeat(65) { transport.onMessage(socket, byteArrayOf(1).toByteString()) }
            2 -> repeat(5) { transport.onMessage(socket, ByteArray(1_000_000).toByteString()) }
            3 -> transport.onMessage(socket, "not a Steam PDU")
        }
        check(socket.cancelled); expectClosed(transport)
    }
    run {
        val transport = SteamCMWebSocket(); val socket = ControlledSocket()
        val waiting = CountDownLatch(1)
        val reader = Thread { waiting.countDown(); expectClosed(transport) }
        reader.start(); check(waiting.await(1, TimeUnit.SECONDS))
        transport.onFailure(socket, IOException("test reset"), null)
        reader.join(1000); check(!reader.isAlive)
        transport.onOpen(socket, response); check(socket.cancelled)
    }
    run {
        val transport = SteamCMWebSocket(); val socket = ControlledSocket()
        transport.onOpen(socket, response)
        try { transport.send(ByteArray(1_000_001)); error("oversized send") } catch (_: IOException) {}
        check(socket.sent.isEmpty())
        transport.onClosing(socket, 1000, "done"); expectClosed(transport)
    }
}
