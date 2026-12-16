package su.xash.svencoop.model

import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.InputStream
import java.io.IOException
import java.io.EOFException
import java.nio.ByteBuffer
import java.nio.ByteOrder
import okhttp3.Response
import okio.ByteString.Companion.toByteString

private object Log { fun d(tag: String, message: String) {} }
private object Proto {
    fun packInt32(value: Int) = ByteBuffer.allocate(4).order(ByteOrder.LITTLE_ENDIAN).putInt(value).array()
    fun readInt32LE(bytes: ByteArray, offset: Int) = ByteBuffer.wrap(bytes, offset, 4).order(ByteOrder.LITTLE_ENDIAN).int
}
private class Packet(val emsg: Int, val body: ByteArray, val isProto: Boolean, val header: ByteArray)
private class Framing {
    val TAG = "test"
    val PROTO_MASK = Int.MIN_VALUE
    val TCP_MAGIC = 0x31305456
    var cmWebSocket: SteamCMWebSocket? = null
    var input: InputStream? = null
    var output: ByteArrayOutputStream? = null
    var encrypted = false
    var decryptions = 0
    fun decryptAES(bytes: ByteArray): ByteArray { decryptions++; return bytes }
    fun receive() = readPacket()
    fun send(bytes: ByteArray) = sendRaw(bytes)
    ACTUAL_PACKET_READ
    ACTUAL_READ_EXACT
    ACTUAL_RAW_SEND
}

internal fun checkFraming(response: Response) {
    val header = byteArrayOf(8, 1)
    val body = byteArrayOf(8, 20)
    val pdu = Proto.packInt32(751 or Int.MIN_VALUE) + Proto.packInt32(header.size) + header + body
    val wire = Proto.packInt32(pdu.size) + Proto.packInt32(0x31305456) + pdu
    val tcp = Framing()
    tcp.input = ByteArrayInputStream(wire)
    tcp.output = ByteArrayOutputStream()
    tcp.encrypted = true
    check(tcp.receive().body.contentEquals(body) && tcp.decryptions == 1)
    tcp.send(pdu); check(tcp.output!!.toByteArray().contentEquals(wire))
    val socket = ControlledSocket()
    val transport = SteamCMWebSocket()
    transport.onOpen(socket, response)
    val websocket = Framing()
    websocket.cmWebSocket = transport
    transport.onMessage(socket, pdu.toByteString())
    val packet = websocket.receive()
    check(packet.emsg == 751 && packet.isProto && packet.header.contentEquals(header) && packet.body.contentEquals(body))
    check(websocket.decryptions == 0)
    websocket.send(pdu); check(socket.sent.single() == pdu.toByteString())
    for (malformed in listOf(
        Proto.packInt32(751 or Int.MIN_VALUE) + Proto.packInt32(-1),
        Proto.packInt32(751 or Int.MIN_VALUE) + Proto.packInt32(100),
        ByteArray(7),
        Proto.packInt32(1303) + ByteArray(4)
    )) {
        transport.onMessage(socket, malformed.toByteString())
        try { websocket.receive(); error("malformed header accepted") } catch (_: IOException) {}
    }
    transport.close()
}
