import java.io.ByteArrayInputStream
import java.io.IOException
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.URL as RealURL
import java.util.concurrent.TimeUnit

object Network {
    val replies = mutableListOf<String?>()
    val requests = mutableListOf<String>()
    var disconnects = 0
    fun reset(vararg responses: String?) {
        replies.clear()
        replies.addAll(responses)
        requests.clear()
        disconnects = 0
    }
}

class URL(private val address: String) {
    fun openConnection(): HttpURLConnection {
        Network.requests.add(address)
        val reply = Network.replies.removeAt(0)
        return object : HttpURLConnection(RealURL(address)) {
            override fun connect() = Unit
            override fun usingProxy() = false
            override fun disconnect() { ++Network.disconnects }
            override fun getInputStream(): InputStream {
                check(connectTimeout == 5000 && readTimeout == 5000)
                if (reply == null) throw IOException("HTTP 500")
                return ByteArrayInputStream(reply.toByteArray())
            }
        }
    }
}

object Log {
    fun i(tag: String, message: String) = Unit
    fun w(tag: String, message: String) = Unit
}

class Directory {
    val TAG = "Directory"
    var cmDirectoryCache: List<Pair<String, Int>> = emptyList()
    var cmDirectoryCachedAt = 0L
    var wssDirectoryCache: List<Pair<String, Int>> = emptyList()
    var wssDirectoryCachedAt = 0L
    class Preferences {
        var host: String? = null
        var port = 0
        fun getString(key: String, fallback: String?) = host ?: fallback
        fun getInt(key: String, fallback: Int) = if (port == 0) fallback else port
    }
    val prefs = Preferences()
    val failures = mutableSetOf<Pair<String, Int>>()
    fun hasRecentCMFailure(host: String, port: Int) = (host to port) in failures
    fun resolveWSS() = webSocketCMServers()
    fun resolve(): List<Pair<String, Int>> = discoverCMServers()
ACTUAL_DISCOVERY
ACTUAL_WSS_DISCOVERY
}

fun main() {
    fun register(name: String, records: List<Any?>) {
        org.json.Registry.responses[name] = mapOf("response" to mapOf("serverlist" to records))
    }
    register("websocket-only", listOf(mapOf("type" to "websockets", "endpoint" to "web.example:443")))
    register("websockets", listOf(
        mapOf("type" to "websockets", "endPoint" to "web.example:443"),
        mapOf("type" to "websockets", "endpoint" to "web.example:443"),
        mapOf("type" to "websockets", "endpoint" to "backup.example:27018"),
        mapOf("type" to "websockets", "endpoint" to "bad.example:0"),
        mapOf("type" to "netfilter", "endpoint" to "tcp.example:27017")
    ))
    Network.reset("websockets")
    val web = Directory()
    check(web.resolveWSS() == listOf("web.example" to 443, "backup.example" to 27018))
    check(Network.requests.single().contains("cmtype=websockets"))
    check(web.resolveWSS().size == 2 && Network.requests.size == 1 && Network.disconnects == 1)
    web.failures.add("web.example" to 443)
    check(web.resolveWSS().first() == ("backup.example" to 27018))
    web.prefs.host = "remembered.example"; web.prefs.port = 443
    check(web.resolveWSS().first() == ("remembered.example" to 443))
    Network.reset(null)
    web.wssDirectoryCachedAt = 0
    check(web.resolveWSS().size == 3 && Network.disconnects == 1)
    register("tcp", listOf(
        mapOf("type" to "websockets", "endpoint" to "web.example:443"),
        mapOf("type" to "netfilter", "endpoint" to "mirror.example:27017"),
        mapOf("type" to "netfilter", "endPoint" to "mirror.example:27017"),
        mapOf("type" to "netfilter", "endPoint" to "", "endpoint" to "[::1]:27018"),
        mapOf("type" to "netfilter", "endpoint" to "bad.example:70000"),
        mapOf("type" to "netfilter", "endpoint" to "bad.example:not-a-port"),
        mapOf("type" to "netfilter", "endpoint" to "[]:27017"),
        123
    ))
    register("legacy", listOf("legacy.example:27017", "legacy.example:27017", "bad:0", 123, mapOf("endpoint" to "web:443")))
    val expected = listOf("mirror.example" to 27017, "::1" to 27018)
    Network.reset("tcp")
    val directory = Directory()
    check(directory.resolve() == expected)
    check(Network.requests.size == 1 && Network.disconnects == 1)
    check(Network.requests[0].contains("cmtype=netfilter"))
    check(directory.resolve() == expected && Network.requests.size == 1)
    for (reply in listOf(null, "websocket-only", "malformed")) {
        Network.reset(reply, "legacy")
        check(Directory().resolve() == listOf("legacy.example" to 27017))
        check(Network.requests.size == 2 && Network.disconnects == 2)
        check(Network.requests[1].contains("/GetCMList/v1/"))
    }
    Network.reset(null, null)
    val stale = Directory()
    stale.cmDirectoryCache = expected
    check(stale.resolve() == expected && stale.cmDirectoryCachedAt == 0L)
    check(Network.disconnects == 2)
    Network.reset(null, null)
    check(Directory().resolve().isEmpty())
}
