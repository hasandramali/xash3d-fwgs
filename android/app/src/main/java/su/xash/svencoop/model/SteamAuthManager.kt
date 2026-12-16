package su.xash.svencoop.model

import android.content.Context
import android.os.Build
import android.util.Base64
import android.util.Log
import su.xash.svencoop.R
import java.io.ByteArrayInputStream
import java.io.InputStream
import java.io.IOException
import java.io.EOFException
import android.os.SystemClock
import java.io.OutputStream
import java.math.BigInteger
import java.net.InetAddress
import java.net.HttpURLConnection
import java.net.InetSocketAddress
import java.net.ServerSocket
import java.net.Socket
import java.net.URL
import java.security.KeyFactory
import java.security.SecureRandom
import java.security.spec.RSAPublicKeySpec
import java.util.concurrent.CompletableFuture
import java.util.concurrent.ConcurrentHashMap
import java.util.concurrent.LinkedBlockingQueue
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.concurrent.atomic.AtomicLong
import java.util.concurrent.atomic.AtomicBoolean
import java.util.zip.CRC32
import java.util.zip.GZIPInputStream
import javax.crypto.Cipher
import javax.crypto.Mac
import javax.crypto.spec.IvParameterSpec
import javax.crypto.spec.SecretKeySpec
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/**
 * Self-contained Steam CM client that performs a real user logon (password / email code / 2FA /
 * persistent login key), buffers game connect tokens, and generates the combined Steam auth
 * session ticket expected by the engine's SteamBroker (cl_steam.c, cl_ticket_generator "steam").
 *
 * It serves a local SBRK broker on 127.0.0.1:27420 that responds to "sb_connect" frames with
 * the combined auth+ownership session ticket. The appid is taken from the engine's sb_connect
 * frame (per gamedir, see cl_steam.c SteamBroker_GetGoldSrcAppId) and defaults to Sven Co-op 225840.
 *
 * Protocol facts verified against steam-refs/ (JavaSteam + SteamKit2):
 *  - EMsg: ClientLogon=5514, ClientLogOnResponse=751, ClientLoggedOff=757, ClientGameConnectTokens=779,
 *    ClientGetAppOwnershipTicket=857/858, ClientAuthList=5432, ClientAuthListAck=5575,
 *    ClientTicketAuthComplete=5429, ClientNewLoginKey=5463/5464, ClientLogOff=706, ClientHeartBeat=1009.
 *  - EResult: OK=1, InvalidPassword=5, AccountLogonDenied=63, AccountLogonDeniedNoMail=66,
 *    LogonDeniedVerifiedEmailRequired=74, RateLimitExceeded=84, AccountLoginDeniedNeedTwoFactor=85,
 *    TwoFactorCodeMismatch=88, TwoFactorActivationCodeMismatch=89.
 */
class SteamAuthManager(private val ctx: Context) {

    companion object {
        private const val TAG = "SteamAuth"
        const val APPID = 225840
        const val BROKER_PORT = 27420
        const val PREF_AUTO_CONNECT = "steam_auto_connect"

        private val CM_SERVERS = listOf(
            "162.254.197.40" to 27017,
            "162.254.199.170" to 27017,
            "155.133.248.34" to 27017,
            "155.133.248.35" to 27017,
            "155.133.246.43" to 27017,
        )

        private const val PROTO_MASK = 0x80000000.toInt()
        private const val TCP_MAGIC = 0x31305456

        // EResult codes
        private const val ER_OK = 1
        private const val ER_INVALID_PASSWORD = 5
        private const val ER_SERVICE_UNAVAILABLE = 20
        private const val ER_TRY_ANOTHER_CM = 48
        private const val ER_ACCOUNT_DISABLED = 43
        private const val ER_ACCOUNT_LOGON_DENIED = 63
        private const val ER_ACCOUNT_LOGON_DENIED_NO_MAIL = 66
        private const val ER_LOGON_DENIED_VERIFIED_EMAIL_REQUIRED = 74
        private const val ER_RATE_LIMIT_EXCEEDED = 84
        private const val ER_LOGIN_DENIED_NEED_TWO_FACTOR = 85
        private const val ER_TWO_FACTOR_CODE_MISMATCH = 88
        private const val ER_TWO_FACTOR_ACTIVATION_CODE_MISMATCH = 89
        private const val ER_DUPLICATE_REQUEST = 29
        private const val ER_INVALID_LOGIN_AUTH_CODE = 65

        private const val PROTOCOL_VERSION = 65581
        private const val CLIENT_OS_TYPE_ANDROID_UNKNOWN = -500

        // Unified message (ServiceMethod) EMsg numbers, see JavaSteam emsg.steamd.
        private const val EMsg_SERVICE_METHOD_CALL_FROM_CLIENT_NON_AUTHED = 9804
        private const val EMsg_SERVICE_METHOD_RESPONSE = 147
        private const val EMSG_CLIENT_PERSONA_STATE = 766
        private const val EMSG_CLIENT_REQUEST_FRIEND_DATA = 815

        // CAuthentication_AllowedConfirmation.confirmation_type (EAuthSessionGuardType)
        private const val GUARD_TYPE_NONE = 1
        private const val GUARD_TYPE_EMAIL_CODE = 2
        private const val GUARD_TYPE_DEVICE_CODE = 3
        private const val GUARD_TYPE_DEVICE_CONFIRMATION = 4

        // EAuthTokenPlatformType
        private const val PLATFORM_STEAM_CLIENT = 1

        // SteamAuthTicket.TicketType (SteamKit2): AuthSession=2, WebApiTicket=5
        private const val TICKET_TYPE_AUTH_SESSION = 2

        // ESessionPersistence (enums.proto)
        private const val PERSISTENCE_EPHEMERAL = 0
        private const val PERSISTENCE_PERSISTENT = 1

        private const val AUTH_POLL_TIMEOUT_MS = 300_000L // 5 min: device-approve waits need room

        // SteamID(accountID=0, instance=1, universe=1, Individual) used as the header steamid
        // for a fresh username/password logon (mirrors JavaSteam SteamID.UNKNOWN_INDIVIDUAL).
        private const val UNKNOWN_INDIVIDUAL_STEAM_ID = 0x0110000100000000L

        @Volatile
        private var instance: SteamAuthManager? = null

        /** Process-wide singleton so the CM connection + broker outlive the fragment. */
        @JvmStatic
        fun get(ctx: Context): SteamAuthManager =
            instance ?: synchronized(this) {
                instance ?: SteamAuthManager(ctx.applicationContext).also { instance = it }
            }

        // Steam Public Universe RSA Public Key (from SteamKit2 KeyDictionary), same as downloader.
        private val STEAM_PUBLIC_KEY = byteArrayOf(
            0x30.toByte(), 0x81.toByte(), 0x9D.toByte(), 0x30.toByte(), 0x0D.toByte(), 0x06.toByte(), 0x09.toByte(), 0x2A.toByte(),
            0x86.toByte(), 0x48.toByte(), 0x86.toByte(), 0xF7.toByte(), 0x0D.toByte(), 0x01.toByte(), 0x01.toByte(), 0x01.toByte(),
            0x05.toByte(), 0x00.toByte(), 0x03.toByte(), 0x81.toByte(), 0x8B.toByte(), 0x00.toByte(), 0x30.toByte(), 0x81.toByte(),
            0x87.toByte(), 0x02.toByte(), 0x81.toByte(), 0x81.toByte(), 0x00.toByte(), 0xDF.toByte(), 0xEC.toByte(), 0x1A.toByte(),
            0xD6.toByte(), 0x2C.toByte(), 0x10.toByte(), 0x66.toByte(), 0x2C.toByte(), 0x17.toByte(), 0x35.toByte(), 0x3A.toByte(),
            0x14.toByte(), 0xB0.toByte(), 0x7C.toByte(), 0x59.toByte(), 0x11.toByte(), 0x7F.toByte(), 0x9D.toByte(), 0xD3.toByte(),
            0xD8.toByte(), 0x2B.toByte(), 0x7A.toByte(), 0xE3.toByte(), 0xE0.toByte(), 0x15.toByte(), 0xCD.toByte(), 0x19.toByte(),
            0x1E.toByte(), 0x46.toByte(), 0xE8.toByte(), 0x7B.toByte(), 0x87.toByte(), 0x74.toByte(), 0xA2.toByte(), 0x18.toByte(),
            0x46.toByte(), 0x31.toByte(), 0xA9.toByte(), 0x03.toByte(), 0x14.toByte(), 0x79.toByte(), 0x82.toByte(), 0x8E.toByte(),
            0xE9.toByte(), 0x45.toByte(), 0xA2.toByte(), 0x49.toByte(), 0x12.toByte(), 0xA9.toByte(), 0x23.toByte(), 0x68.toByte(),
            0x73.toByte(), 0x89.toByte(), 0xCF.toByte(), 0x69.toByte(), 0xA1.toByte(), 0xB1.toByte(), 0x61.toByte(), 0x46.toByte(),
            0xBD.toByte(), 0xC1.toByte(), 0xBE.toByte(), 0xBF.toByte(), 0xD6.toByte(), 0x01.toByte(), 0x1B.toByte(), 0xD8.toByte(),
            0x81.toByte(), 0xD4.toByte(), 0xDC.toByte(), 0x90.toByte(), 0xFB.toByte(), 0xFE.toByte(), 0x4F.toByte(), 0x52.toByte(),
            0x73.toByte(), 0x66.toByte(), 0xCB.toByte(), 0x95.toByte(), 0x70.toByte(), 0xD7.toByte(), 0xC5.toByte(), 0x8E.toByte(),
            0xBA.toByte(), 0x1C.toByte(), 0x7A.toByte(), 0x33.toByte(), 0x75.toByte(), 0xA1.toByte(), 0x62.toByte(), 0x34.toByte(),
            0x46.toByte(), 0xBB.toByte(), 0x60.toByte(), 0xB7.toByte(), 0x80.toByte(), 0x68.toByte(), 0xFA.toByte(), 0x13.toByte(),
            0xA7.toByte(), 0x7A.toByte(), 0x8A.toByte(), 0x37.toByte(), 0x4B.toByte(), 0x9E.toByte(), 0xC6.toByte(), 0xF4.toByte(),
            0x5D.toByte(), 0x5F.toByte(), 0x3A.toByte(), 0x99.toByte(), 0xF9.toByte(), 0x9E.toByte(), 0xC4.toByte(), 0x3A.toByte(),
            0xE9.toByte(), 0x63.toByte(), 0xA2.toByte(), 0xBB.toByte(), 0x88.toByte(), 0x19.toByte(), 0x28.toByte(), 0xE0.toByte(),
            0xE7.toByte(), 0x14.toByte(), 0xC0.toByte(), 0x42.toByte(), 0x89.toByte(), 0x02.toByte(), 0x01.toByte(), 0x11.toByte()
        )
    }

    sealed class LoginState {
        object Connecting : LoginState()
        object Success : LoginState()
        object NeedEmailCode : LoginState()
        object NeedTwoFactor : LoginState()
        object NeedDeviceConfirmation : LoginState()
        data class Failed(val eresult: Int, val message: String) : LoginState()
        data class Error(val message: String) : LoginState()
    }

    data class CMServerChoice(
        val title: String,
        val host: String?,
        val port: Int?,
        val isDefault: Boolean = false,
        val isSelected: Boolean = false
    ) {
        val endpoint: String? get() = if (host != null && port != null) "$host:$port" else null
    }

    val preferredCMServer: String?
        get() {
            val host = prefs.getString("preferred_cm_host", null) ?: return null
            val port = prefs.getInt("preferred_cm_port", 0)
            return if (port in 1..65535) "$host:$port" else null
        }

    fun setPreferredCMServer(choice: CMServerChoice) {
        val editor = prefs.edit()
        if (choice.isDefault || choice.host.isNullOrBlank() || choice.port == null || choice.port !in 1..65535) {
            editor.remove("preferred_cm_host").remove("preferred_cm_port")
        } else {
            editor.putString("preferred_cm_host", choice.host).putInt("preferred_cm_port", choice.port!!)
        }
        editor.apply()
    }

    suspend fun getCMServerChoices(): List<CMServerChoice> = withContext(Dispatchers.IO) {
        val servers = orderedCMServers().toMutableList()
        val preferredHost = prefs.getString("preferred_cm_host", null)
        val preferredPort = prefs.getInt("preferred_cm_port", 0)
        if (!preferredHost.isNullOrBlank() && preferredPort in 1..65535 &&
            (preferredHost to preferredPort) !in servers) {
            servers.add(0, preferredHost to preferredPort)
        }
        var defaultHost = prefs.getString("default_cm_host", null)
        var defaultPort = prefs.getInt("default_cm_port", 0)
        if (defaultHost.isNullOrBlank() || defaultPort !in 1..65535) {
            val lastHost = prefs.getString("last_cm_host", null)
            val lastPort = prefs.getInt("last_cm_port", 0)
            val defaultServer = if (preferredHost.isNullOrBlank() && !lastHost.isNullOrBlank() && lastPort in 1..65535) {
                lastHost to lastPort
            } else {
                servers.firstOrNull() ?: ("ext1-sea1.steamserver.net" to 27017)
            }
            defaultHost = defaultServer.first
            defaultPort = defaultServer.second
            prefs.edit().putString("default_cm_host", defaultHost).putInt("default_cm_port", defaultPort).apply()
        }
        val defaultServer = defaultHost!! to defaultPort
        val defaultIsSelected = preferredHost.isNullOrBlank() || preferredPort !in 1..65535 ||
            (preferredHost == defaultServer.first && preferredPort == defaultServer.second)
        buildList {
            add(CMServerChoice("Default: ${defaultServer.first}:${defaultServer.second}", null, null, true, defaultIsSelected))
            servers.filter { it != defaultServer }.forEach { (host, port) ->
                add(CMServerChoice("$host:$port", host, port, isSelected = host == preferredHost && port == preferredPort))
            }
        }
    }

    private class SteamMsg(val emsg: Int, val body: ByteArray, val header: ByteArray = ByteArray(0))

    // A decoded packet with the (already stripped) proto header kept for job correlation.
    private class Packet(val emsg: Int, val body: ByteArray, val isProto: Boolean, val header: ByteArray)

    // A service method (unified message) call that failed with a non-OK eresult.
    private class AuthException(val eresult: Int, message: String) : Exception(message)

    // Result of CAuthentication_PollAuthSessionStatus.
    private class PollResult(
        val accountName: String,
        val accessToken: String,
        val refreshToken: String,
        val guardData: String
    )

    // In-flight credentials auth session (mirrors JavaSteam CredentialsAuthSession).
    private class AuthSessionState(
        var clientId: Long,
        val requestId: ByteArray,
        var pollingIntervalMs: Long,
        val allowedConfirmations: MutableList<Pair<Int, String>>,
        var steamId: Long,
        var pendingCodeType: Int = GUARD_TYPE_DEVICE_CODE
    )

    private val prefs = ctx.getSharedPreferences("steam_auth", Context.MODE_PRIVATE)

    // connection state
    private val connectLock = Mutex()
    private var socket: Socket? = null
    private var output: OutputStream? = null
    private var input: InputStream? = null
    private var sessionKey = ByteArray(32)
    @Volatile private var encrypted = false
    @Volatile private var currentSessionId = 0
    @Volatile private var currentSteamId = 0L
    private var heartbeatJob: Thread? = null
    private var heartbeatSeconds = 9
    @Volatile private var readerThread: Thread? = null
    private val readerStateLock = Any()
    @Volatile private var currentCMEndpoint: Pair<String, Int>? = null
    @Volatile private var cmWebSocket: SteamCMWebSocket? = null
    @Volatile private var connected = false
    @Volatile private var loggedIn = false
        set(value) {
            val changed = field != value
            field = value
            if (changed) {
                val session = librarySession.incrementAndGet()
                svenLibraryPromptPending = false
                svenLibraryStatus = if (value) SvenLibraryStatus.CHECKING else SvenLibraryStatus.UNKNOWN
                notifyAuthStateChanged()
                if (value) libraryScope.launch { checkSvenLibrary(session) }
            }
        }

    enum class SvenLibraryStatus { UNKNOWN, CHECKING, OWNED, MISSING, ERROR }
    private val librarySession = AtomicLong(0L)
    private val libraryScope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    val svenLibrarySession: Long get() = librarySession.get()
    @Volatile var svenLibraryStatus = SvenLibraryStatus.UNKNOWN
        private set
    @Volatile var svenLibraryPromptPending = false
        private set

    // job correlation
    private val nextJobId = AtomicLong(1L)
    private val pendingJobs = ConcurrentHashMap<Long, CompletableFuture<SteamMsg>>()
    private val pendingFriendServers = ConcurrentHashMap<Long, CompletableFuture<String>>()

    // logon response future (single in-flight logon at a time)
    @Volatile private var logonFuture: CompletableFuture<Int>? = null
    @Volatile private var expectDisconnect = false
    private val reconnectGeneration = AtomicLong(0L)
    private val sessionRestoreRunning = AtomicBoolean(false)
    private var lastGameRecoveryAttempt = -30_000L

    // ticket state
    @Volatile private var currentGameDir: String? = null
    @Volatile private var currentGamePlaying: Int? = null
    // Server binding for CMsgClientGamesPlayed (InitiateGameConnection/AdvertiseGame equivalent).
    // Set per sb_connect in getSessionTicket; cleared on sb_disconnect. When set, sendGamesPlayed
    // advertises the full server-bound session (steam_id_gs + game IP/port + secure + token) so the
    // game server's periodic re-validation finds an active client<->server session in the backend.
    @Volatile private var boundServerSteamId: Long = 0L
    @Volatile private var boundServerIp: String = ""
    @Volatile private var boundServerPort: Int = 0
    @Volatile private var boundServerSecure: Boolean = false
    @Volatile private var boundServerToken: ByteArray? = null
    private val ticketSequence = AtomicLong(0L)
    private val gameConnectTokens = LinkedBlockingQueue<ByteArray>()
    private val ticketsByGame = ConcurrentHashMap<Int, MutableList<CMsgAuthTicket>>()
    private val ticketChangeLock = Any()

    // broker
    @Volatile private var brokerServer: ServerSocket? = null
    @Volatile private var brokerThread: Thread? = null
    @Volatile private var brokerWanted = false
    private val brokerClients = java.util.Collections.newSetFromMap(ConcurrentHashMap<Socket, Boolean>())
    private data class P2PBinding(val owner: Socket, val request: Long, val peer: Long, val session: SteamP2PSession)
    @Volatile private var p2pBinding: P2PBinding? = null
    private val p2pLock = Any()

    private fun closeP2P(owner: Socket? = null, request: Long? = null) = synchronized(p2pLock) {
        val binding = p2pBinding
        if (binding != null && (owner == null || binding.owner === owner) && (request == null || binding.request == request)) {
            p2pBinding = null
            binding.session.close()
        }
    }

    private fun startP2P(owner: Socket, outs: OutputStream, command: String) {
        val parts = command.trim().split(Regex("\\s+"))
        val request = parts.getOrNull(1)?.toLongOrNull()?.takeIf { it in 1L..0xffffffffL } ?: return
        val peer = parts.getOrNull(2)?.toLongOrNull() ?: 0L
        val app = parts.getOrNull(3)?.toIntOrNull() ?: 0
        val invalid = when {
            parts.size != 4 || peer <= 0 -> "invalid_request"
            !connected || !loggedIn -> "steam_not_logged_in"
            peer == currentSteamId -> "self_target: use the hosting friend's SteamID, not the logged-in account"
            app != APPID -> "unsupported_app"
            else -> null
        }
        if (invalid != null) {
            writeSbrkText(outs, "sb_p2p_error $request $invalid")
            return
        }
        writeSbrkText(outs, "sb_p2p_state $request starting")
        closeP2P()
        try {
            val steamId = currentSteamId
            val session = SteamP2PSession(steamId, peer, app,
                { signal ->
                    val binding = p2pBinding
                    if (!connected || !loggedIn || currentSteamId != steamId || binding == null ||
                        binding.owner !== owner || binding.request != request || binding.peer != peer)
                        throw IllegalStateException("Steam P2P session replaced")
                    sendProtobufMsg(5434, signal, buildProtoHeader(steamId, currentSessionId))
                },
                { packet ->
                    val binding = p2pBinding
                    if (binding != null && binding.owner === owner && binding.request == request && binding.peer == peer) {
                        val body = "sb_p2p_data\n".toByteArray(Charsets.US_ASCII) + Proto.packInt32(request.toInt()) + Proto.packInt64(peer) + packet
                        writeSbrkBinary(outs, body)
                    }
                },
                { reason ->
                    try { writeSbrkText(outs, "sb_p2p_error $request $reason") } catch (_: Exception) {}
                },
                { state ->
                    val binding = p2pBinding
                    if (binding != null && binding.owner === owner && binding.request == request && binding.peer == peer)
                        writeSbrkText(outs, "sb_p2p_state $request $state")
                })
            synchronized(p2pLock) {
                if (!connected || !loggedIn || currentSteamId != steamId) {
                    session.close()
                    throw IllegalStateException("Steam disconnected")
                }
                p2pBinding = P2PBinding(owner, request, peer, session)
            }
            sendGamesPlayed(app)
            currentGamePlaying = app
            session.start()
        } catch (failure: Exception) {
            closeP2P(owner, request)
            writeSbrkText(outs, "sb_p2p_error $request ${failure.javaClass.simpleName}")
        }
    }

    private fun sendP2P(owner: Socket, payload: ByteArray) {
        if (payload.size <= 24 || payload.size > 1224) return
        val input = java.nio.ByteBuffer.wrap(payload, 12, payload.size - 12).order(java.nio.ByteOrder.LITTLE_ENDIAN)
        val request = input.int.toLong() and 0xffffffffL
        val peer = input.long
        val binding = p2pBinding ?: return
        if (binding.owner !== owner || binding.request != request || binding.peer != peer) return
        binding.session.send(payload.copyOfRange(24, payload.size))
    }

    // stored session
    val accountName: String? get() = prefs.getString("account_name", null)
    val storedSteamId: Long get() = prefs.getLong("steam_id", 0L)
    val hasStoredKey: Boolean
        get() = !prefs.getString("login_key", "").isNullOrEmpty() ||
            !prefs.getString("refresh_token", "").isNullOrEmpty()
    val hasStoredRefreshToken: Boolean get() = !prefs.getString("refresh_token", "").isNullOrEmpty()
    val isLoggedIn: Boolean get() = loggedIn
    val currentUsername: String get() = prefs.getString("account_name", null) ?: ""

    // auth pipeline serialization + in-flight session (kept across user code submission)
    private val authMutex = Mutex()
    private var authSession: AuthSessionState? = null

    private fun machineName(): String = Build.MODEL.ifEmpty { "Android" }
    private fun machineId(): ByteArray = (Build.MODEL + "-Xash3D").toByteArray(Charsets.UTF_8)

    /**
     * Connects to CM, performs the encryption handshake and starts the reader thread.
     * Throws on failure.
     */
    suspend fun connect() = withContext(Dispatchers.IO) {
        connectLock.withLock {
            if (connected) return@withContext
            recoverCM(authenticated = false) { ER_OK }
            Log.i(TAG, "connected to Steam CM")
        }
    }

    /**
     * Logs in with username/password, optionally supplying an email auth code or 2FA code.
     * On success persists the login key returned by Steam.
     */
    suspend fun login(
        username: String,
        password: String,
        authCode: String? = null,
        twoFactorCode: String? = null
    ): LoginState = withContext(Dispatchers.IO) {
        try {
            val result = connectLock.withLock {
                prefs.edit().putString("account_name", username).apply()

                sendLogon(
                    username = username,
                    password = password,
                    authCode = authCode,
                    twoFactorCode = twoFactorCode,
                    loginKey = null,
                    steamId = null
                )
            }
            handleLogonResult(result)
        } catch (e: Exception) {
            Log.e(TAG, "login error: ${e.message}")
            LoginState.Error(e.message ?: "login error")
        }
    }

    /**
     * Re-login using a stored login key (persistent session).
     */
    suspend fun loginWithStoredKey(): LoginState = withContext(Dispatchers.IO) {
        val loginKey = prefs.getString("login_key", null)
        val steamId = storedSteamId
        if (loginKey.isNullOrEmpty() || steamId == 0L) return@withContext LoginState.Failed(0, "No stored login key")
        try {
            authMutex.withLock {
                if (loggedIn) return@withContext LoginState.Success
                val result = connectLock.withLock {
                    sendLogon(
                        username = prefs.getString("account_name", "") ?: "",
                        password = null,
                        authCode = null,
                        twoFactorCode = null,
                        loginKey = loginKey,
                        steamId = steamId
                    )
                }
                if (result == ER_OK) {
                    return@withContext handleLogonResult(result)
                }
                prefs.edit().putBoolean("logged_in", false).apply()
                if (result == ER_SERVICE_UNAVAILABLE || result == ER_TRY_ANOTHER_CM) handleLogonResult(result)
                else LoginState.Failed(result, "Login key rejected ($result)")
            }
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            Log.e(TAG, "stored key login error: ${e.message}")
            LoginState.Error(authErrorMessage(e))
        }
    }

    // ------------------------------------------------------------------
    // Modern token auth (SteamWeb API via unified messages, mirrors Pluvia/JavaSteam)
    // ------------------------------------------------------------------

    /**
     * Logs in with username/password through the modern token-auth flow:
     * GetPasswordRSAPublicKey -> BeginAuthSessionViaCredentials -> (guard) -> PollAuthSessionStatus
     * -> refresh_token -> ClientLogon with access_token (field 108).
     * Returns NeedEmailCode/NeedTwoFactor when a guard code is required; call [submitAuthCode]
     * to continue. Persistent refresh token is stored for [loginWithStoredRefreshToken].
     */
    suspend fun loginModern(
        username: String,
        password: String,
        persistent: Boolean = true
    ): LoginState = withContext(Dispatchers.IO) {
        authMutex.withLock {
            if (loggedIn) return@withLock LoginState.Success
            try {
                connectLock.withLock {
                    if (!connected) {
                        recoverCM(authenticated = false) { ER_OK }
                    }
                }
                prefs.edit().putString("account_name", username).apply()

                val session = beginAuthSession(username, password, persistent)
                authSession = session

                val preferred = sortConfirmations(session.allowedConfirmations).firstOrNull()
                    ?: return@withLock LoginState.Failed(2, "No allowed confirmations")
                when (preferred.first) {
                    GUARD_TYPE_NONE -> finishAuthSession(session)
                    GUARD_TYPE_DEVICE_CONFIRMATION -> {
                        // No code to type: the user approves in the Steam app.
                        // Return now so the UI can explain the wait; the caller
                        // continues with awaitDeviceConfirmation().
                        LoginState.NeedDeviceConfirmation
                    }
                    GUARD_TYPE_EMAIL_CODE -> {
                        session.pendingCodeType = GUARD_TYPE_EMAIL_CODE
                        LoginState.NeedEmailCode
                    }
                    GUARD_TYPE_DEVICE_CODE -> {
                        session.pendingCodeType = GUARD_TYPE_DEVICE_CODE
                        LoginState.NeedTwoFactor
                    }
                    else -> LoginState.Failed(2, "Unsupported confirmation type ${preferred.first}")
                }
            } catch (e: AuthException) {
                Log.w(TAG, "loginModern auth failure: eresult=${e.eresult} ${e.message}")
                authSession = null
                LoginState.Failed(
                    e.eresult,
                    if (e.eresult == ER_INVALID_PASSWORD) ctx.getString(R.string.steam_invalid_credentials)
                    else e.message ?: "authentication failed"
                )
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                Log.e(TAG, "loginModern error: ${e.message}")
                connectLock.withLock { disconnect() }
                authSession = null
                LoginState.Error(authErrorMessage(e))
            }
        }
    }

    /**
     * Continues an in-progress credentials auth session by submitting the Steam Guard
     * code (email or 2FA) the account asked for, then polls to completion.
     */
    suspend fun submitAuthCode(code: String): LoginState = withContext(Dispatchers.IO) {
        authMutex.withLock {
            val session = authSession
                ?: return@withLock LoginState.Failed(0, "No auth session in progress")
            try {
                sendSteamGuardCode(session, code.trim(), session.pendingCodeType)
                finishAuthSession(session)
            } catch (e: AuthException) {
                when (e.eresult) {
                    ER_INVALID_LOGIN_AUTH_CODE, ER_TWO_FACTOR_CODE_MISMATCH -> {
                        // Session stays alive; user can retype and resubmit.
                        LoginState.Failed(e.eresult, "Incorrect code, try again")
                    }
                    else -> {
                        authSession = null
                        LoginState.Failed(e.eresult, e.message ?: "code rejected")
                    }
                }
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                Log.e(TAG, "submitAuthCode error: ${e.message}")
                connectLock.withLock { disconnect() }
                authSession = null
                LoginState.Error(authErrorMessage(e))
            }
        }
    }

    /**
     * Continues an in-progress credentials auth session that waits for an
     * in-app device confirmation (Steam mobile app "Approve", no code).
     * Polls up to AUTH_POLL_TIMEOUT_MS while the user approves.
     */
    suspend fun awaitDeviceConfirmation(): LoginState = withContext(Dispatchers.IO) {
        authMutex.withLock {
            val session = authSession
                ?: return@withLock LoginState.Failed(0, "No auth session in progress")
            try {
                finishAuthSession(session)
            } catch (e: Exception) {
                if (e is CancellationException) throw e
                Log.e(TAG, "awaitDeviceConfirmation error: ${e.message}")
                connectLock.withLock { disconnect() }
                authSession = null
                LoginState.Error(authErrorMessage(e))
            }
        }
    }

    /**
     * Abandons a pending guard/device-confirmation wait so a fresh login can
     * start. In-flight poll loops are coroutine-cancellable; clearing the
     * session here prevents a late poll from completing into a stale login.
     */
    fun cancelPendingAuth() {
        authSession = null
    }

    val hasPendingAuth: Boolean get() = authSession != null

    private fun authErrorMessage(error: Exception): String = when (error) {
        is IOException -> ctx.getString(R.string.steam_connection_interrupted)
        else -> error.message ?: ctx.getString(R.string.steam_connection_interrupted)
    }

    // -- auth-state listeners (UI refresh: toolbar icon tint etc.) ----------

    private val authStateListeners = java.util.concurrent.CopyOnWriteArrayList<() -> Unit>()

    /** Listener runs on an arbitrary thread; post to Main inside. */
    fun addAuthStateListener(l: () -> Unit) {
        authStateListeners.add(l)
    }

    fun removeAuthStateListener(l: () -> Unit) {
        authStateListeners.remove(l)
    }

    private fun notifyAuthStateChanged() {
        for (l in authStateListeners) {
            try { l() } catch (e: Exception) { Log.w(TAG, "auth listener failed: ${e.message}") }
        }
    }

    private fun librarySessionActive(session: Long) =
        loggedIn && connected && librarySession.get() == session

    private suspend fun libraryRequest(session: Long, body: ByteArray): SteamMsg {
        check(librarySessionActive(session)) { "Steam session changed" }
        val jobId = nextJobId.getAndIncrement()
        val future = CompletableFuture<SteamMsg>()
        pendingJobs[jobId] = future
        try {
            connectLock.withLock {
                check(librarySessionActive(session)) { "Steam session changed" }
                val header = ByteArrayOutputStream()
                header.write(buildProtoHeader(currentSteamId, currentSessionId, jobId))
                writeStringField(header, 12, "Player.GetOwnedGames#1")
                sendProtobufMsg(151, body, header.toByteArray())
            }
            val reply = awaitJob(future, "Player.GetOwnedGames#1")
            check(librarySessionActive(session)) { "Steam session changed" }
            check(reply.emsg == 147) { "Unexpected Steam library response" }
            val result = readHeaderEresult(reply.header)
            check(result == ER_OK) { "Steam library request failed (result $result). Please try again later." }
            return reply
        } finally {
            pendingJobs.remove(jobId, future)
        }
    }

    private suspend fun ownsSven(session: Long): Boolean {
        val reply = libraryRequest(session, SteamLibraryProtocol.ownedGamesQuery(currentSteamId))
        return SteamLibraryProtocol.ownsSven(reply.body)
    }

    private suspend fun checkSvenLibrary(session: Long) {
        try {
            val owned = ownsSven(session)
            if (!librarySessionActive(session)) return
            svenLibraryStatus = if (owned) SvenLibraryStatus.OWNED else SvenLibraryStatus.MISSING
            svenLibraryPromptPending = !owned
            notifyAuthStateChanged()
        } catch (error: Exception) {
            if (!librarySessionActive(session)) return
            svenLibraryStatus = SvenLibraryStatus.ERROR
            Log.w(TAG, "Steam library check failed: ${error.message}")
            notifyAuthStateChanged()
        }
    }

    fun acknowledgeSvenLibraryNotice(session: Long) {
        if (!librarySessionActive(session)) return
        svenLibraryPromptPending = false
    }

    fun isBrokerRunning(): Boolean = brokerServer?.let { it.isBound && !it.isClosed } == true

    /**
     * Re-login using a stored refresh token (persistent session from [loginModern]).
     */
    suspend fun loginWithStoredRefreshToken(): LoginState = withContext(Dispatchers.IO) {
        val refreshToken = prefs.getString("refresh_token", null)
        val accountName = prefs.getString("account_name", null)
        if (refreshToken.isNullOrEmpty() || accountName.isNullOrEmpty()) {
            return@withContext LoginState.Failed(0, "No stored refresh token")
        }
        try {
            authMutex.withLock {
                if (loggedIn) return@withContext LoginState.Success
                val result = connectLock.withLock {
                    sendLogon(
                        username = accountName,
                        password = null,
                        authCode = null,
                        twoFactorCode = null,
                        loginKey = null,
                        steamId = null,
                        accessToken = refreshToken
                    )
                }
                if (result == ER_OK) {
                    return@withContext handleLogonResult(result)
                }
                prefs.edit().putBoolean("logged_in", false).apply()
                if (result == ER_SERVICE_UNAVAILABLE || result == ER_TRY_ANOTHER_CM) handleLogonResult(result)
                else LoginState.Failed(result, "Refresh token rejected ($result)")
            }
        } catch (e: Exception) {
            if (e is CancellationException) throw e
            Log.e(TAG, "stored refresh token login error: ${e.message}")
            LoginState.Error(authErrorMessage(e))
        }
    }

    /**
     * Light sign-out: ends the CM session and stops the broker, but KEEPS
     * stored credentials (username/refresh token/login key) so a later
     * login needs no password. Unlike logout(), nothing is wiped.
     * Used by auto-connect OFF and the broker stop button so the account
     * is actually freed (e.g. for a PC broker) instead of lingering.
     */
    suspend fun signOut() = withContext(Dispatchers.IO) {
        reconnectGeneration.incrementAndGet()
        authMutex.withLock {
            connectLock.withLock {
                expectDisconnect = true
                try {
                    if (connected) sendRawMsg(ByteArray(0), 706) // ClientLogOff
                } catch (_: Exception) { }
                prefs.edit()
                    .putBoolean("logged_in", false)
                    .putLong("steam_id", 0L)
                    .apply()
                stopBroker()
                disconnect()
            }
        }
    }

    suspend fun logout() = withContext(Dispatchers.IO) {
        reconnectGeneration.incrementAndGet()
        authMutex.withLock {
            connectLock.withLock {
                expectDisconnect = true
                try {
                    if (connected) sendRawMsg(ByteArray(0), 706) // ClientLogOff
                } catch (_: Exception) { }
                prefs.edit()
                    .putBoolean("logged_in", false)
                    .putLong("steam_id", 0L)
                    .putString("refresh_token", null)
                    .putString("login_key", null)
                    .putString("guard_data", null)
                    .apply()
                stopBroker()
                disconnect()
            }
        }
    }

    /**
     * Non-suspending helper for XashActivity: restores the persisted session in the background
     * and starts the broker, so a game launched directly (without visiting the auth screen)
     * still gets tickets.
     */
    fun ensureSessionAsync() {
        // Auto-connect OFF means hands off: never restore or start anything
        // behind the user's back (game launch must not resurrect the session).
        if (!prefs.getBoolean(PREF_AUTO_CONNECT, true)) {
            Log.i(TAG, "ensureSessionAsync: auto-connect OFF, doing nothing")
            return
        }
        Log.i(TAG, "ensureSessionAsync: isLoggedIn=$isLoggedIn hasStoredKey=$hasStoredKey")
        if (isLoggedIn) {
            Log.i(TAG, "ensureSessionAsync: already logged in, starting broker")
            startBroker()
            return
        }
        if (!hasStoredKey) return
        if (!sessionRestoreRunning.compareAndSet(false, true)) return
        val generation = reconnectGeneration.get()
        Thread {
            try {
                kotlinx.coroutines.runBlocking {
                    if (generation != reconnectGeneration.get()) return@runBlocking
                    val state = if (hasStoredRefreshToken) loginWithStoredRefreshToken() else loginWithStoredKey()
                    Log.i(TAG, "ensureSessionAsync: restore result=$state")
                    if (state is LoginState.Success && generation == reconnectGeneration.get()) {
                        Log.i(TAG, "ensureSessionAsync: restore OK, starting broker")
                        synchronized(this@SteamAuthManager) {
                            if (generation == reconnectGeneration.get() && loggedIn) startBroker()
                        }
                    } else {
                        Log.e(TAG, "ensureSessionAsync: restore FAILED, broker NOT started")
                    }
                }
            } finally {
                sessionRestoreRunning.set(false)
            }
        }.apply { isDaemon = true; start() }
    }

    @Synchronized
    fun recoverGameSessionAsync() {
        if (!brokerWanted) return
        if (isLoggedIn) {
            startBroker()
            return
        }
        synchronized(this) {
            val now = SystemClock.elapsedRealtime()
            if (now - lastGameRecoveryAttempt < 30_000L) return
            lastGameRecoveryAttempt = now
        }
        ensureSessionAsync()
    }

    /**
     * Generates the Steam auth session ticket for [appid].
     *
     * GoldSrc-era servers (Sven Co-op and other HL1 games) expect the LEGACY
     * InitiateGameConnection ticket, which is exactly:
     *   [int32 tokenLen=20][token(20)][int32 sessionSize=190][appOwnershipTicket(190)]  (218 bytes)
     * The 857 app-ownership ticket IS the legacy session blob verbatim (version=62, count=4,
     * steamid, appid, timestamp, clientIP, serverIP, signature). We must NOT wrap it in the modern
     * [authTicket][int32 appTicketSize][appTicket] framing, or SteamGameServer_BeginAuthSession
     * mis-parses and rejects with "9STEAM validation rejected". ClientAuthList is skipped for legacy.
     *
     * Source-era games use the modern combined ticket (authTicket + int32LE(appTicketSize) + appTicket).
     */
    suspend fun getSessionTicket(appid: Int = APPID, serverSteamId: Long = 0L, serverIp: String = "", serverPort: Int = 0, secure: Boolean = false): ByteArray = withContext(Dispatchers.IO) {
        // Wait for connection with timeout (reconnection might be in progress)
        val timeoutMs = 30000L // 30 seconds max wait for reconnection
        val startTime = System.currentTimeMillis()
        while ((!connected || !loggedIn) && !Thread.interrupted()) {
            if (System.currentTimeMillis() - startTime > timeoutMs) {
                throw Exception("Not connected to Steam (timeout waiting for reconnection)")
            }
            delay(500)
        }
        if (!loggedIn) throw Exception("Steam session is not logged in")
        Log.i(TAG, "getSessionTicket: START appid=$appid serverSteamId=$serverSteamId connected=$connected loggedIn=$loggedIn tokensQueued=${gameConnectTokens.size}")

        val token = gameConnectTokens.poll()
            ?: throw Exception("No game connect tokens left (not yet delivered?)")
        Log.i(TAG, "getSessionTicket: got game connect token size=${token.size}")

        // Bind the playing session to THIS server (InitiateGameConnection/AdvertiseGame
        // equivalent, FINDINGS 19) BEFORE advertising, so the GamesPlayed message carries
        // steam_id_gs + game IP/port + secure + token. Advertise the game as "playing" so
        // Steam authorizes the server's periodic ticket re-validation (see sendGamesPlayed).
        // Without this the Sven server kicks with "Unable to connect to Steam" after ~130s.
        boundServerSteamId = serverSteamId
        boundServerIp = serverIp
        boundServerPort = serverPort
        boundServerSecure = secure
        boundServerToken = token
        try {
            sendGamesPlayed(appid)
            currentGamePlaying = appid
        } catch (e: Exception) {
            Log.w(TAG, "getSessionTicket: sendGamesPlayed failed: ${e.message}")
        }

        if (isGoldSrcAppId(appid)) {
            val appTicket = requestAppOwnershipTicket(appid)
                .also { Log.i(TAG, "getSessionTicket: legacy app ownership ticket OK size=${it.size}") }

            // IMPORTANT: do NOT patch the clientIP field (offset 24) in the app-ownership
            // blob. The official Steam client reports its obfuscated private IP at LOGIN
            // (CMsgClientLogon fields 2/11); Steam signs that IP INTO the 857 ticket. When
            // we overwrote the field locally the signature broke and the server rejected
            // immediately with "STEAM validation rejected". Fix is in buildLogonBody.

            // Register the auth session with the Steam backend via ClientAuthList (EMsg 5432)
            // BEFORE the server starts its periodic (~60-90s) re-validation. Without the
            // CM-side registration the ownership ticket passes the initial connect check, but
            // the server's revalidation finds no active session and kicks with
            // "Unable to connect to Steam" after the first interval. Real GoldSrc clients
            // register their auth session tickets exactly like this.
            val authTicket = buildAuthTicket(token, 2, resolveExternalIp(), resolveInternalIp())
            val crc = crc32(authTicket)
            synchronized(ticketChangeLock) {
                ticketsByGame.getOrPut(appid) { ArrayList() }.add(
                    CMsgAuthTicket(gameid = appid.toLong(), ticket = authTicket, ticketCrc = crc)
                )
            }
            val ackBody = sendAuthList(appid)
            val ackCrcs = readRepeatedVarints(ackBody, 1)
            Log.i(TAG, "getSessionTicket: auth list sent (legacy), ack crcs=${ackCrcs.joinToString()} our=$crc")
            if (ackCrcs.none { it == crc }) {
                Log.w(TAG, "getSessionTicket: AuthList ack did not contain our crc $crc (got ${ackCrcs.joinToString()})")
            }

            val out = ByteArrayOutputStream()
            out.write(Proto.packInt32(token.size))
            out.write(token)
            out.write(Proto.packInt32(appTicket.size))
            out.write(appTicket)
            Log.i(TAG, "getSessionTicket: DONE legacy ticket size=${out.size}")
            return@withContext out.toByteArray()
        }

        val appTicket = requestAppOwnershipTicket(appid)
            .also { Log.i(TAG, "getSessionTicket: app ownership ticket OK size=${it.size}") }
        val authTicket = buildAuthTicket(token, 2, resolveExternalIp(), resolveInternalIp())
        Log.i(TAG, "getSessionTicket: built auth ticket size=${authTicket.size}")

        // Register the auth ticket with the Steam backend via ClientAuthList (EMsg 5432) BEFORE the
        // server calls BeginAuthSession, otherwise validation fails and the server NOPs forever.
        val crc = crc32(authTicket)
        synchronized(ticketChangeLock) {
            ticketsByGame.getOrPut(appid) { ArrayList() }.add(
                CMsgAuthTicket(gameid = appid.toLong(), ticket = authTicket, ticketCrc = crc)
            )
        }
        val ackBody = sendAuthList(appid)
        val ackCrcs = readRepeatedVarints(ackBody, 1)
        Log.i(TAG, "getSessionTicket: auth list sent, ack crcs=${ackCrcs.joinToString()} our=$crc")
        if (ackCrcs.none { it == crc }) {
            Log.w(TAG, "getSessionTicket: AuthList ack did not contain our crc $crc (got ${ackCrcs.joinToString()})")
        }

        val combined = combineTickets(authTicket, appTicket)
        Log.i(TAG, "getSessionTicket: DONE combined ticket size=${combined.size}")
        combined
    }


    // ------------------------------------------------------------------
    // Broker server (SBRK protocol for cl_steam.c)
    // ------------------------------------------------------------------

    @Synchronized
    fun startBroker() {
        brokerWanted = true
        if (brokerThread?.isAlive == true) return
        Log.i(TAG, "startBroker: creating ServerSocket on 127.0.0.1:$BROKER_PORT")
        val worker = Thread {
            try {
                while (brokerWanted && brokerThread === Thread.currentThread() && !Thread.currentThread().isInterrupted) {
                    var server: ServerSocket? = null
                    try {
                        val listener = ServerSocket()
                        server = listener
                        listener.reuseAddress = true
                        listener.bind(InetSocketAddress(InetAddress.getByName("127.0.0.1"), BROKER_PORT), 4)
                        synchronized(this@SteamAuthManager) {
                            if (!brokerWanted || brokerThread !== Thread.currentThread()) return@Thread
                            brokerServer = listener
                        }
                        notifyAuthStateChanged()
                        Log.i(TAG, "SteamBroker listening on 127.0.0.1:$BROKER_PORT")
                        while (!listener.isClosed && brokerWanted && brokerThread === Thread.currentThread()) {
                            val client = listener.accept()
                            val accepted = synchronized(this@SteamAuthManager) {
                                if (!brokerWanted || brokerServer !== listener) {
                                    client.close()
                                    false
                                } else {
                                    brokerClients.add(client)
                                    true
                                }
                            }
                            if (!accepted) break
                            client.soTimeout = 0
                            Thread { handleBrokerClient(client) }.apply { isDaemon = true; start() }
                        }
                    } catch (e: Exception) {
                        if (brokerWanted && brokerThread === Thread.currentThread())
                            Log.w(TAG, "broker listener stopped: ${e.message}", e)
                    } finally {
                        try { server?.close() } catch (_: Exception) { }
                        synchronized(this@SteamAuthManager) {
                            if (brokerServer === server) brokerServer = null
                        }
                        notifyAuthStateChanged()
                    }
                    if (brokerWanted && brokerThread === Thread.currentThread()) Thread.sleep(1000)
                }
            } catch (_: InterruptedException) {
                Thread.currentThread().interrupt()
            } finally {
                synchronized(this@SteamAuthManager) {
                    if (brokerThread === Thread.currentThread()) brokerThread = null
                }
                notifyAuthStateChanged()
            }
        }.apply { isDaemon = true; name = "sbrk-broker" }
        brokerThread = worker
        worker.start()
    }

    @Synchronized
    fun stopBroker() {
        brokerWanted = false
        closeP2P()
        Log.i(TAG, "stopBroker: closing broker")
        try { brokerServer?.close() } catch (e: Exception) { Log.w(TAG, "stopBroker close: ${e.message}", e) }
        brokerServer = null
        brokerThread?.interrupt()
        brokerThread = null
        brokerClients.forEach { try { it.close() } catch (_: Exception) { } }
        brokerClients.clear()
        notifyAuthStateChanged()
    }

    private fun handleBrokerClient(client: Socket) {
        val tag = "sbrk-client-${client.port}"
        try {
            client.use { c ->
                val ins = c.getInputStream()
                val outs = c.getOutputStream()
                Log.i(TAG, "$tag: handler started")
                while (true) {
                    Log.d(TAG, "$tag: waiting for SBRK frame")
                    val payload = try {
                        readSbrkFrame(ins, tag)
                    } catch (e: java.net.SocketTimeoutException) {
                        // Should not trigger (SO_TIMEOUT=0), but keep the connection alive if it does.
                        Log.d(TAG, "$tag: read timeout (idle broker), keeping connection alive")
                        continue
                    } ?: run {
                        Log.w(TAG, "$tag: readSbrkFrame returned null (EOF/bad header), closing client")
                        break
                    }
                    if (payload.size >= 12 && payload.copyOfRange(0, 12).contentEquals("sb_p2p_send\n".toByteArray(Charsets.US_ASCII))) {
                        sendP2P(c, payload)
                        continue
                    }
                    val command = String(payload, Charsets.UTF_8)
                    Log.i(TAG, "$tag: frame payload(${payload.size}): \"$command\" hex=${payload.joinToString(" ") { "%02x".format(it) }}")
                    if (command.startsWith("sb_p2p_start ")) {
                        startP2P(c, outs, command)
                    } else if (command.startsWith("sb_p2p_stop ")) {
                        command.substringAfter(' ').trim().toLongOrNull()?.let { closeP2P(c, it) }
                    } else if (command.startsWith("sb_connect")) {
                        val parts = command.split(" ")
                        val serverAddr = if (parts.size > 1) parts[1] else ""
                        val serverIp = if (serverAddr.startsWith("steam:")) "" else serverAddr.substringBefore(':')
                        val serverPort = if (serverAddr.startsWith("steam:")) 0 else serverAddr.substringAfter(':', "").toIntOrNull() ?: 0
                        val serverSteamId = if (parts.size > 2) parts[2].toLongOrNull() ?: 0L else 0L
                        val secure = if (parts.size > 3) parts[3] != "0" else false
                        val challenge = if (parts.size > 4) parts[4].toIntOrNull() ?: 0 else 0
                        val reqAppid = if (parts.size > 5) parts[5].toIntOrNull() ?: 0 else 0
                        val requestId = parts.getOrNull(6)?.toLongOrNull()?.takeIf { it in 1L..0xffffffffL }
                        val effectiveAppid = if (reqAppid > 0) reqAppid else (appidFromGameDir(currentGameDir) ?: APPID)
                        Log.i(TAG, "sb_connect server=$serverAddr serverSteamId=$serverSteamId secure=$secure challenge=$challenge reqAppid=$reqAppid effectiveAppid=$effectiveAppid gamedir=$currentGameDir parts=${parts.toList()}")
                        Log.d(TAG, "$tag: connected=${connected} loggedIn=$loggedIn tokens=${gameConnectTokens.size} steamId=$currentSteamId")
                        val ticket = try {
                            kotlinx.coroutines.runBlocking(Dispatchers.IO) { getSessionTicket(effectiveAppid, serverSteamId, serverIp, serverPort, secure) }
                        } catch (e: Exception) {
                            // Do not tear down the broker connection: the engine can retry with a
                            // fresh sb_connect (e.g. after tokens arrive) without reconnecting.
                            Log.e(TAG, "$tag: getSessionTicket FAILED: ${e.message}", e)
                            continue
                        }
                        val steamId = currentSteamId
                        Log.i(TAG, "Sending ticket size=${ticket.size} steamId=$steamId appid=$effectiveAppid")
                        Log.i(TAG, "Ticket hex: ${ticket.joinToString(" ") { "%02x".format(it) }}")
                        writeSbrkResponse(outs, challenge, steamId, ticket, requestId)
                        Log.i(TAG, "$tag: response written")
                    } else if (command.startsWith("sb_gamedir")) {
                        val parts = command.split(" ")
                        currentGameDir = if (parts.size > 1) parts[1] else null
                        Log.i(TAG, "sb_gamedir=$currentGameDir")
                    } else if (command.startsWith("sb_masterlist ")) {
                        val parts = command.trim().split(Regex("\\s+"))
                        val appid = parts.getOrNull(2)?.toIntOrNull() ?: 0
                        if (parts.size != 3 || parts[1] != "svencoop" || appid != APPID) {
                            writeSbrkText(outs, "sb_masterlist_end 0 invalid_request")
                            continue
                        }
                        try {
                            val servers = requestMasterList(appid)
                            for (address in servers) writeSbrkText(outs, "sb_masterlist_entry $address")
                            writeSbrkText(outs, "sb_masterlist_end ${servers.size} ok")
                        } catch (e: Exception) {
                            Log.w(TAG, "$tag: Steam masterlist query failed", e)
                            writeSbrkText(outs, "sb_masterlist_end 0 error")
                        }
                    } else if (command.startsWith("sb_friend ")) {
                        val steamId = command.substringAfter(' ').trim().toLongOrNull()
                        if (steamId == null || steamId <= 0L) {
                            writeSbrkFriendResult(outs, false, "")
                            continue
                        }
                        try {
                            val address = requestFriendServer(steamId)
                            writeSbrkFriendResult(outs, true, address)
                        } catch (e: Exception) {
                            Log.w(TAG, "$tag: friend server lookup failed for $steamId: ${e.message}")
                            writeSbrkFriendResult(outs, false, "ERR:" + (e.message ?: "lookup failed"))
                        }
                    } else if (command.startsWith("sb_disconnect")) {
                        closeP2P(c)
                        // Player left a game server but the engine stays connected to the broker
                        // (SBRK_STATE_CONNECTED, ready for the next game/connect). Keep alive.
                        // Drop the server binding so the periodic heartbeat advertises plain
                        // "playing" again until the next sb_connect re-binds (FINDINGS 19).
                        boundServerSteamId = 0L
                        boundServerIp = ""
                        boundServerPort = 0
                        boundServerSecure = false
                        boundServerToken = null
                        Log.i(TAG, "sb_disconnect recorded (keeping broker connection alive)")
                    } else if (command.startsWith("sb_terminate")) {
                        // Engine is shutting down (SteamBroker_AnnounceGameShutdown).
                        Log.i(TAG, "sb_terminate: engine shutting down, closing broker connection")
                        break
                    } else {
                        Log.w(TAG, "unknown broker command: $command")
                    }
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "$tag: broker client error: ${e.message}", e)
        } finally {
            brokerClients.remove(client)
            closeP2P(client)
        }
        Log.i(TAG, "$tag: handler exiting")
    }

    private fun appidFromGameDir(gameDir: String?): Int? = when (gameDir?.lowercase()) {
        "svencoop" -> 225840
        "gearbox" -> 50
        "bshift" -> 130
        "tfc" -> 20
        "dod" -> 30
        "dmc" -> 40
        "ricochet" -> 60
        else -> 10 // valve, cstrike, hldm and other GoldSrc mods
    }

    private fun isGoldSrcAppId(appid: Int): Boolean = when (appid) {
        10, 20, 30, 40, 50, 60, 130, 225840 -> true
        else -> false
    }

    private fun readSbrkFrame(ins: InputStream, tag: String = "sbrk"): ByteArray? {
        val header = ByteArray(4)
        var off = 0
        while (off < 4) {
            val r = ins.read(header, off, 4 - off)
            if (r == -1) return null
            off += r
        }
        Log.d(TAG, "$tag: frame header=${String(header, Charsets.US_ASCII)} bytes=${header.joinToString(" ") { "%02x".format(it) }}")
        if (String(header, Charsets.US_ASCII) != "SBRK") {
            Log.w(TAG, "bad SBRK header: ${String(header, Charsets.US_ASCII)}")
            return null
        }
        val lenBytes = ByteArray(2)
        off = 0
        while (off < 2) {
            val r = ins.read(lenBytes, off, 2 - off)
            if (r == -1) return null
            off += r
        }
        val size = (lenBytes[0].toInt() and 0xFF) or ((lenBytes[1].toInt() and 0xFF) shl 8)
        Log.d(TAG, "$tag: frame size=$size")
        if (size <= 0 || size > 8192) return null
        val payload = ByteArray(size)
        off = 0
        while (off < size) {
            val r = ins.read(payload, off, size - off)
            if (r == -1) return null
            off += r
        }
        return payload
    }

    private fun writeSbrkResponse(outs: OutputStream, challenge: Int, steamId: Long, ticket: ByteArray, requestId: Long? = null) {
        val responseHeader = (if (requestId != null) "sb_connect2\n" else "sb_connect\n").toByteArray(Charsets.UTF_8)
        val payload = ByteArrayOutputStream()
        payload.write(responseHeader)
        payload.write(Proto.packInt32(challenge))
        if (requestId != null) payload.write(Proto.packInt32(requestId.toInt()))
        payload.write(Proto.packInt64(steamId))
        payload.write(Proto.packInt32(ticket.size))
        payload.write(ticket)
        val body = payload.toByteArray()
        val frame = ByteArrayOutputStream()
        frame.write("SBRK".toByteArray(Charsets.US_ASCII))
        frame.write(byteArrayOf((body.size and 0xFF).toByte(), ((body.size shr 8) and 0xFF).toByte()))
        frame.write(body)
        Log.i(TAG, "writeSbrkResponse: header=${String(responseHeader, Charsets.UTF_8).trim()} challenge=$challenge steamId=$steamId ticketSize=${ticket.size} bodySize=${body.size} frameSize=${body.size + 6}")
        Log.i(TAG, "writeSbrkResponse frame hex: ${frame.toByteArray().joinToString(" ") { "%02x".format(it) }}")
        synchronized(outs) {
            outs.write(frame.toByteArray())
            outs.flush()
        }
    }

    private fun writeSbrkText(outs: OutputStream, text: String) {
        writeSbrkBinary(outs, text.toByteArray(Charsets.US_ASCII))
    }

    private fun writeSbrkBinary(outs: OutputStream, payload: ByteArray) {
        require(payload.size <= 65535)
        val frame = ByteArrayOutputStream()
        frame.write("SBRK".toByteArray(Charsets.US_ASCII))
        frame.write(byteArrayOf((payload.size and 0xFF).toByte(), ((payload.size shr 8) and 0xFF).toByte()))
        frame.write(payload)
        synchronized(outs) {
            outs.write(frame.toByteArray())
            outs.flush()
        }
    }

    private fun writeSbrkFriendResult(outs: OutputStream, found: Boolean, address: String) {
        writeSbrkText(outs, "sb_friend_result\n${if (found) address else ""}")
    }

    private fun requestMasterList(appid: Int): List<String> {
        check(connected && loggedIn) { "Steam login required for server list" }
        val jobId = nextJobId.getAndIncrement()
        val future = CompletableFuture<SteamMsg>()
        pendingJobs[jobId] = future
        try {
            sendProtobufMsg(6403, SteamServerListProtocol.query(appid),
                buildProtoHeader(currentSteamId, currentSessionId, jobId))
            val response = future.get(15, TimeUnit.SECONDS)
            check(response.emsg == 6404) { "Unexpected Steam server list response: ${response.emsg}" }
            return SteamServerListProtocol.servers(response.body)
        } finally {
            pendingJobs.remove(jobId, future)
        }
    }

    // Last persona sighting per pending lookup: (gameAppId, ip, port),
    // (-1,-1,-1) = no data yet. Lets timeouts explain WHY the lookup
    // failed instead of a bare empty result.
    private val pendingFriendSeen = ConcurrentHashMap<Long, Triple<Int, Int, Int>>()

    private fun requestFriendServer(steamId: Long): String {
        if (!connected || !loggedIn) throw Exception("Steam CM is not logged in")
        val future = CompletableFuture<String>()
        pendingFriendServers[steamId] = future
        pendingFriendSeen[steamId] = Triple(-1, -1, -1)
        try {
            val body = ByteArrayOutputStream()
            body.write(Proto.packVarint((1 shl 3) or 0))
            body.write(Proto.packVarint(20))
            body.write(Proto.packVarint((2 shl 3) or 1))
            body.write(Proto.packInt64(steamId))
            sendProtobufMsg(EMSG_CLIENT_REQUEST_FRIEND_DATA, body.toByteArray(), buildProtoHeader(currentSteamId, currentSessionId))
            try {
                return future.get(12, TimeUnit.SECONDS)
            } catch (e: java.util.concurrent.TimeoutException) {
                val seen = pendingFriendSeen[steamId] ?: Triple(-1, -1, -1)
                val (gameAppId, ip, port) = seen
                throw Exception(when {
                    gameAppId < 0 -> "no persona data (friend offline, invisible, or not on friends list?)"
                    gameAppId != APPID -> "friend not in Sven Co-op (game appid $gameAppId)"
                    else -> "no public server address advertised (NAT? private profile? listen host unreachable?) ip=$ip port=$port"
                })
            }
        } finally {
            pendingFriendServers.remove(steamId)
            pendingFriendSeen.remove(steamId)
        }
    }

    private fun handlePersonaState(body: ByteArray) {
        val reader = ProtoReader(body)
        while (reader.remaining > 0) {
            val tag = reader.readVarint()
            when (tag shr 3) {
                2 -> {
                    val length = reader.readVarint()
                    val friend = ProtoReader(reader.readBytes(length))
                    var steamId = 0L
                    var gameAppId = 0
                    var ip = 0
                    var port = 0
                    while (friend.remaining > 0) {
                        val friendTag = friend.readVarint()
                        when (friendTag shr 3) {
                            1 -> if ((friendTag and 7) == 1) steamId = friend.readLongLE() else friend.skipField(friendTag)
                            3 -> if ((friendTag and 7) == 0) gameAppId = friend.readVarint() else friend.skipField(friendTag)
                            4 -> if ((friendTag and 7) == 0) ip = friend.readVarint() else friend.skipField(friendTag)
                            5 -> if ((friendTag and 7) == 0) port = friend.readVarint() else friend.skipField(friendTag)
                            else -> friend.skipField(friendTag)
                        }
                    }
                    if (steamId != 0L) {
                        val pending = pendingFriendServers[steamId]
                        if (pending != null) {
                            Log.d(TAG, "persona for $steamId: gameAppId=$gameAppId ip=$ip port=$port")
                            pendingFriendSeen[steamId] = Triple(gameAppId, ip, port)
                            if (gameAppId == APPID && ip != 0 && port in 1..65535) {
                                val address = "${ip ushr 24 and 255}.${ip ushr 16 and 255}.${ip ushr 8 and 255}.${ip and 255}:$port"
                                Log.i(TAG, "friend $steamId advertises $address")
                                pending.complete(address)
                            }
                            // else: keep waiting -- persona arrives incrementally and the
                            // first entry often carries no game data yet. Completing
                            // here would kill lookups that a later update would
                            // satisfy; the 12s request timeout covers true absence.
                        }
                    }
                }
                else -> reader.skipField(tag)
            }
        }
    }

    @Volatile private var wssDirectoryCache: List<Pair<String, Int>> = emptyList()
    @Volatile private var wssDirectoryCachedAt = 0L

    private fun webSocketCMServers(): List<Pair<String, Int>> {
        val age = System.currentTimeMillis() - wssDirectoryCachedAt
        if (wssDirectoryCache.isEmpty() || age !in 0 until TimeUnit.MINUTES.toMillis(30)) {
            var connection: HttpURLConnection? = null
            try {
                connection = URL("https://api.steampowered.com/ISteamDirectory/GetCMListForConnect/v1/?cellid=0&cmtype=websockets&maxcount=20")
                    .openConnection() as HttpURLConnection
                connection.connectTimeout = 5_000
                connection.readTimeout = 5_000
                val response = connection.inputStream.bufferedReader().use { it.readText() }
                val servers = org.json.JSONObject(response).getJSONObject("response").getJSONArray("serverlist")
                val endpoints = buildList {
                    for (index in 0 until servers.length()) {
                        val server = servers.optJSONObject(index) ?: continue
                        if (server.optString("type") != "websockets") continue
                        val endpoint = server.optString("endPoint").ifBlank { server.optString("endpoint") }
                        val separator = endpoint.lastIndexOf(':')
                        if (separator <= 0) continue
                        val host = endpoint.substring(0, separator).trim('[', ']')
                        val port = endpoint.substring(separator + 1).toIntOrNull() ?: continue
                        if (host.isNotBlank() && port in 1..65535) add(host to port)
                    }
                }.distinct()
                if (endpoints.isNotEmpty()) {
                    wssDirectoryCache = endpoints
                    wssDirectoryCachedAt = System.currentTimeMillis()
                }
            } catch (error: Exception) {
                Log.w(TAG, "Steam WebSocket directory unavailable: ${error.message}")
            } finally {
                connection?.disconnect()
            }
        }
        val lastHost = prefs.getString("last_wss_cm_host", null)
        val lastPort = prefs.getInt("last_wss_cm_port", 0)
        val last = if (!lastHost.isNullOrBlank() && lastPort in 1..65535) listOf(lastHost to lastPort) else emptyList()
        return (last + wssDirectoryCache).distinct().sortedBy { (host, port) -> hasRecentCMFailure(host, port) }
    }

    // ------------------------------------------------------------------
    // CM connection + handshake
    // ------------------------------------------------------------------

    private suspend fun connectSocket(
        excluded: Set<Pair<String, Int>> = emptySet(),
        preferWebSocket: Boolean = false
    ) = suspendCancellableCoroutine<Unit> { cont ->
        var connectingSocket: Socket? = null
        var connectingWebSocket: SteamCMWebSocket? = null
        cont.invokeOnCancellation {
            try { connectingSocket?.close() } catch (_: Exception) { }
            connectingWebSocket?.close()
        }
        synchronized(readerStateLock) {
            encrypted = false
            currentCMEndpoint = null
            currentSteamId = 0L
            currentSessionId = 0
        }
        val attempted = mutableSetOf<Pair<String, Int>>()
        try {
            if (preferWebSocket) {
                for ((host, port) in webSocketCMServers().filter { it !in excluded }.take(2)) {
                    if (!cont.isActive) return@suspendCancellableCoroutine
                    val transport = SteamCMWebSocket()
                    connectingWebSocket = transport
                    try {
                        transport.open(host, port)
                        if (!cont.isActive) {
                            transport.close()
                            return@suspendCancellableCoroutine
                        }
                        cmWebSocket = transport
                        currentCMEndpoint = host to port
                        Log.i(TAG, "connected to Steam CM via WSS $host:$port")
                        cont.resume(Unit)
                        return@suspendCancellableCoroutine
                    } catch (error: Exception) {
                        transport.close()
                        if (!cont.isActive) return@suspendCancellableCoroutine
                        prefs.edit().putLong(cmFailureKey(host, port), System.currentTimeMillis()).apply()
                        Log.w(TAG, "WSS connect failed $host:$port: ${error.message}")
                    }
                }
            }
            fun tryConnect(host: String, port: Int): Boolean {
                if (!cont.isActive || (host to port) in excluded || !attempted.add(host to port)) return false
                try {
                    val sock = Socket()
                    connectingSocket = sock
                    sock.connect(InetSocketAddress(host, port), 5_000)
                    if (!cont.isActive) {
                        sock.close()
                        return false
                    }
                    sock.soTimeout = 30_000
                    socket = sock
                    input = sock.getInputStream()
                    output = sock.getOutputStream()
                    currentCMEndpoint = host to port
                    if (prefs.getString("default_cm_host", null).isNullOrBlank()) {
                        prefs.edit().putString("default_cm_host", host).putInt("default_cm_port", port).apply()
                    }
                    Log.i(TAG, "connected to $host:$port")
                    return true
                } catch (e: Exception) {
                    try { connectingSocket?.close() } catch (_: Exception) { }
                    if (cont.isActive) {
                        prefs.edit().putLong(cmFailureKey(host, port), System.currentTimeMillis()).apply()
                        Log.w(TAG, "connect failed $host:$port: ${e.message}")
                    }
                    return false
                }
            }

            val preferredHost = prefs.getString("preferred_cm_host", null)
            val preferredPort = prefs.getInt("preferred_cm_port", 0)
            if (!preferredHost.isNullOrBlank() && preferredPort in 1..65535 &&
                !hasRecentCMFailure(preferredHost, preferredPort) && tryConnect(preferredHost, preferredPort)) {
                cont.resume(Unit)
                return@suspendCancellableCoroutine
            }
            if (!cont.isActive) return@suspendCancellableCoroutine

            val lastHost = prefs.getString("last_cm_host", null)
            val lastPort = prefs.getInt("last_cm_port", 0)
            if (!lastHost.isNullOrBlank() && lastPort in 1..65535 &&
                !hasRecentCMFailure(lastHost, lastPort) && tryConnect(lastHost, lastPort)) {
                cont.resume(Unit)
                return@suspendCancellableCoroutine
            }
            if (!cont.isActive) return@suspendCancellableCoroutine

            if (preferredHost.isNullOrBlank() || preferredPort !in 1..65535) {
                val defaultHost = prefs.getString("default_cm_host", null)
                val defaultPort = prefs.getInt("default_cm_port", 0)
                if (!defaultHost.isNullOrBlank() && defaultPort in 1..65535 &&
                    !hasRecentCMFailure(defaultHost, defaultPort) && tryConnect(defaultHost, defaultPort)) {
                    cont.resume(Unit)
                    return@suspendCancellableCoroutine
                }
            }
            if (!cont.isActive) return@suspendCancellableCoroutine

            val servers = orderedCMServers()
            for ((host, port) in servers.filter { it !in excluded && it !in attempted }.take(12)) {
                if (!cont.isActive) return@suspendCancellableCoroutine
                if (tryConnect(host, port)) {
                    cont.resume(Unit)
                    return@suspendCancellableCoroutine
                }
            }
            cont.resumeWithException(IOException("[connect] No Steam CM server reachable, try change SteamCM mirror"))
        } catch (e: Exception) {
            cont.resumeWithException(e)
        }
    }

    private fun cmFailureKey(host: String, port: Int) = "cm_connect_failed:$host:$port"

    private fun markCMLogonFailure() {
        currentCMEndpoint?.let { (host, port) ->
            prefs.edit().putLong(cmFailureKey(host, port), System.currentTimeMillis()).apply()
        }
    }

    private fun markCMLogonSuccess() {
        currentCMEndpoint?.let { (host, port) ->
            val prefix = if (cmWebSocket != null) "last_wss_cm" else "last_cm"
            prefs.edit().putString("${prefix}_host", host).putInt("${prefix}_port", port)
                .remove(cmFailureKey(host, port)).apply()
        }
    }

    private fun orderedCMServers(): List<Pair<String, Int>> =
        (discoverCMServers() + listOf("ext1-sea1.steamserver.net" to 27017) + CM_SERVERS)
            .distinct()
            .sortedBy { (host, port) -> hasRecentCMFailure(host, port) }

    private fun hasRecentCMFailure(host: String, port: Int): Boolean {
        val key = cmFailureKey(host, port)
        val failedAt = prefs.getLong(key, 0L)
        if (failedAt == 0L) return false
        val age = System.currentTimeMillis() - failedAt
        if (age >= 0 && age < TimeUnit.HOURS.toMillis(6)) return true
        prefs.edit().remove(key).apply()
        return false
    }

    // The directory answer changes rarely; asking on every connect cost a
    // round trip (up to 10 s on bad networks) before each download.
    @Volatile private var cmDirectoryCache: List<Pair<String, Int>> = emptyList()
    @Volatile private var cmDirectoryCachedAt = 0L

    private fun discoverCMServers(): List<Pair<String, Int>> {
        val cached = cmDirectoryCache
        if (cached.isNotEmpty() && System.currentTimeMillis() - cmDirectoryCachedAt < TimeUnit.MINUTES.toMillis(30))
            return cached
        val directories = listOf(
            "https://api.steampowered.com/ISteamDirectory/GetCMListForConnect/v1/?cellid=0&cmtype=netfilter&maxcount=100",
            "https://api.steampowered.com/ISteamDirectory/GetCMList/v1/?cellid=0"
        )
        for ((directoryIndex, address) in directories.withIndex()) {
            var connection: HttpURLConnection? = null
            try {
                connection = URL(address).openConnection() as HttpURLConnection
                connection.connectTimeout = 5_000
                connection.readTimeout = 5_000
                connection.setRequestProperty("User-Agent", "SvenClient/1.0")
                val response = connection.inputStream.bufferedReader().use { it.readText() }
                val servers = org.json.JSONObject(response)
                    .getJSONObject("response")
                    .getJSONArray("serverlist")
                val endpoints = buildList {
                    for (index in 0 until servers.length()) {
                        val endpoint = if (directoryIndex == 0) {
                            val server = servers.optJSONObject(index) ?: continue
                            if (server.optString("type") != "netfilter") continue
                            server.optString("endPoint").ifBlank { server.optString("endpoint") }
                        } else {
                            servers.opt(index) as? String ?: continue
                        }
                        val separator = endpoint.lastIndexOf(':')
                        if (separator <= 0) continue
                        val host = endpoint.substring(0, separator).trim('[', ']')
                        val port = endpoint.substring(separator + 1).toIntOrNull() ?: continue
                        if (host.isNotBlank() && port in 1..65535) add(host to port)
                    }
                }.distinct()
                if (endpoints.isNotEmpty()) {
                    Log.i(TAG, "Steam Directory returned ${endpoints.size} TCP CM servers")
                    cmDirectoryCache = endpoints
                    cmDirectoryCachedAt = System.currentTimeMillis()
                    return endpoints
                }
                Log.w(TAG, "Steam Directory returned no TCP CM servers; trying alternate directory")
            } catch (e: Exception) {
                Log.w(TAG, "Steam Directory lookup failed: ${e.message}")
            } finally {
                connection?.disconnect()
            }
        }
        return cached
    }

    private fun doHandshake() {
        if (cmWebSocket != null) {
            encrypted = false
            sendProtobufMsg(9805, buildClientHello(), buildProtoHeader(0L, 0))
            return
        }
        SecureRandom().nextBytes(sessionKey)
        encrypted = false

        // 1. ChannelEncryptRequest (1301) — read and parse RSA key + challenge
        val encReq = readPacket()
        val pubKeyData: ByteArray
        val challenge: ByteArray
        if (encReq.isProto) {
            val pr = ProtoReader(encReq.body)
            pr.skipFieldAtTag() // protocol_version
            pr.skipFieldAtTag() // universe
            val tag3 = pr.readVarint()
            if (tag3 != (3 shl 3 or 2)) throw Exception("unexpected encrypt request field")
            val keyLen = pr.readVarint()
            pubKeyData = pr.readBytes(keyLen)
            challenge = if (pr.remaining > 0) pr.readBytes(pr.remaining) else ByteArray(0)
        } else {
            // binary handshake: header[8] then RSA key; use hardcoded key
            pubKeyData = STEAM_PUBLIC_KEY
            challenge = if (encReq.body.size > 8) encReq.body.copyOfRange(8, encReq.body.size) else ByteArray(0)
        }

        val pubKey = if (pubKeyData.contentEquals(STEAM_PUBLIC_KEY)) {
            KeyFactory.getInstance("RSA").generatePublic(
                java.security.spec.X509EncodedKeySpec(pubKeyData)
            )
        } else {
            val expLen = pubKeyData[0].toInt() and 0xFF
            val exp = pubKeyData.copyOfRange(1, 1 + expLen)
            val mod = pubKeyData.copyOfRange(1 + expLen, pubKeyData.size)
            KeyFactory.getInstance("RSA").generatePublic(
                RSAPublicKeySpec(BigInteger(1, mod), BigInteger(1, exp))
            )
        }

        val rsa = Cipher.getInstance("RSA/ECB/OAEPWithSHA-1AndMGF1Padding")
        rsa.init(Cipher.ENCRYPT_MODE, pubKey)
        val encryptedBlob = rsa.doFinal(sessionKey + challenge)
        val crc = CRC32().apply { update(encryptedBlob) }.value.toInt()

        // 2. ChannelEncryptResponse (1304)
        sendRaw(buildEncryptResponse(encryptedBlob, crc))

        // 3. ChannelEncryptResult (1303) — expect eresult 1
        val result = readPacket()
        val eresult = Proto.readInt32LE(result.body, 0)
        if (eresult != 1) throw Exception("Encryption handshake failed: eresult=$eresult")
        encrypted = true
        Log.i(TAG, "handshake complete, encryption on")

        // 4. ClientHello (9805)
        sendProtobufMsg(9805, buildClientHello(), buildProtoHeader(0L, 0))
    }

    private fun startReader() = synchronized(readerStateLock) {
        if (readerThread?.isAlive == true) return@synchronized
        socket?.soTimeout = 0
        expectDisconnect = false
        val currentReader = Thread {
            Log.i(TAG, "reader: thread started (name=${Thread.currentThread().name})")
            try {
                while (!Thread.interrupted()) {
                    try {
                        if (readerThread !== Thread.currentThread()) break
                        val packet = readPacket()
                        if (readerThread !== Thread.currentThread()) break
                        handlePacket(packet)
                    } catch (e: java.net.SocketTimeoutException) {
                        // soTimeout guard: keep the loop (and the CM session) alive while idle.
                        Log.d(TAG, "reader read timeout, continuing")
                    }
                }
            } catch (e: Exception) {
                if (Thread.interrupted()) return@Thread
                Log.w(TAG, "reader stopped: ${e.message}", e)
            } finally {
                synchronized(readerStateLock) {
                    val isCurrentReader = readerThread === Thread.currentThread()
                    if (isCurrentReader) readerThread = null
                    if (isCurrentReader && !expectDisconnect) {
                        val wasLoggedIn = loggedIn
                        closeP2P()
                        Log.e(TAG, "reader: UNEXPECTED STOP — marking disconnected (was connected=$connected loggedIn=$loggedIn)")
                        connected = false
                        loggedIn = false
                        prefs.edit().putBoolean("logged_in", false).apply()
                        try { heartbeatJob?.interrupt() } catch (_: Exception) { }
                        try { socket?.close() } catch (_: Exception) { }
                        cmWebSocket?.close()
                        cmWebSocket = null
                        gameConnectTokens.clear()
                        synchronized(ticketChangeLock) { ticketsByGame.clear() }
                        val failure = IOException("Connection to Steam was lost")
                        logonFuture?.completeExceptionally(failure)
                        pendingJobs.values.forEach { it.completeExceptionally(failure) }
                        pendingJobs.clear()
                        // Schedule automatic reconnection with stored credentials
                        if (wasLoggedIn) scheduleReconnect()
                    } else {
                        Log.i(TAG, "reader: stopped after replacement or expected disconnect")
                    }
                }
            }
        }.apply { isDaemon = true; name = "sbrk-reader" }
        readerThread = currentReader
        connected = true
        currentReader.start()
    }

    /** Schedules a reconnection attempt with exponential backoff after an unexpected disconnect. */
    private fun scheduleReconnect() {
        val generation = reconnectGeneration.get()
        Thread {
            var attempt = 0
            val maxAttempts = 10
            val baseDelayMs = 5000L // 5 seconds initial delay
            var reloggedIn = false

            while (attempt < maxAttempts && !Thread.interrupted() && !reloggedIn &&
                generation == reconnectGeneration.get()) {
                attempt++
                val delayMs = (baseDelayMs * (1L shl (attempt - 1))).coerceAtMost(60_000L)
                Log.i(TAG, "Reconnect attempt $attempt/$maxAttempts in ${delayMs}ms...")
                try {
                    Thread.sleep(delayMs)
                } catch (_: InterruptedException) {
                    return@Thread
                }
                
                // Try to reconnect and re-login
                kotlinx.coroutines.runBlocking {
                    if (generation != reconnectGeneration.get()) return@runBlocking
                    connectLock.withLock {
                        if (generation != reconnectGeneration.get()) return@withLock
                        if (loggedIn) {
                            reloggedIn = true
                            return@withLock
                        }
                        try {
                            disconnect()
                        } catch (e: Exception) {
                            Log.w(TAG, "Reconnect attempt $attempt failed: ${e.message}")
                            connected = false
                            return@withLock
                        }
                    }

                    // Re-login using stored credentials. NOTE: this must run OUTSIDE
                    // connectLock — loginWithStored*() re-acquires connectLock internally
                    // and kotlinx.coroutines Mutex is not reentrant; calling it inside the
                    // lock above would deadlock the reconnect and leave the session logged out
                    // forever (ticket requests would then fail with "logged off").
                    if (generation != reconnectGeneration.get()) return@runBlocking
                    val state = if (hasStoredRefreshToken) loginWithStoredRefreshToken() else loginWithStoredKey()
                    if (generation != reconnectGeneration.get()) return@runBlocking
                    if (state is LoginState.Success) {
                        Log.i(TAG, "Re-login successful after reconnect")
                        reloggedIn = true
                        synchronized(this@SteamAuthManager) {
                            if (brokerWanted && generation == reconnectGeneration.get()) startBroker()
                        }
                    } else {
                        Log.w(TAG, "Re-login failed after reconnect: $state")
                        connected = false
                        loggedIn = false
                    }
                }
            }
            
            if (attempt >= maxAttempts && generation == reconnectGeneration.get()) {
                Log.e(TAG, "All reconnect attempts exhausted. Giving up.")
                // Mark as fully disconnected so UI can show error
                connected = false
                loggedIn = false
                prefs.edit().putBoolean("logged_in", false).apply()
            }
        }.apply { isDaemon = true; name = "steam-reconnect"; start() }
    }

    private fun handlePacket(packet: Packet) {
        val emsg = packet.emsg
        try {
            when (emsg) {
                1 -> handleMulti(packet.body)
                779 -> handleGameConnectTokens(packet.body)
                EMSG_CLIENT_PERSONA_STATE -> handlePersonaState(packet.body)
                5463 -> handleNewLoginKey(packet.body)
                5434, 5435 -> {
                    Log.d(TAG, "Steam P2P signal emsg=$emsg bytes=${packet.body.size} active=${p2pBinding != null}")
                    if (connected && loggedIn && packet.isProto) p2pBinding?.session?.receiveSignal(emsg, packet.body)
                }
                751 -> handleLogonResponse(packet)
                757 -> {
                    closeP2P()
                    Log.i(TAG, "logged off (eresult=${readEresult(packet.body)})")
                    connected = false
                    loggedIn = false
                    gameConnectTokens.clear()
                    logonFuture?.completeExceptionally(Exception("Logged off"))
                }
                5429 -> { /* TicketAuthComplete — engine already validated */ }
                else -> {
                    if (packet.isProto) {
                        val jobId = readHeaderJobIdTarget(packet.header)
                        if (jobId != 0L) {
                            pendingJobs.remove(jobId)?.complete(SteamMsg(emsg, packet.body, packet.header))
                            return
                        }
                    }
                    Log.d(TAG, "ignoring emsg=$emsg size=${packet.body.size}")
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "handlePacket emsg=$emsg FAILED: ${e.message} body=${packet.body.take(128).joinToString("") { "%02X".format(it) }} header=${packet.header.take(64).joinToString("") { "%02X".format(it) }}")
            // The packet is already fully consumed by readPacket(); do not tear down
            // the reader thread (and with it the CM session + logon future) on a
            // single malformed body/header.
        }
    }

    private fun handleLogonResponse(packet: Packet) {
        // extract steamid (field 1 fixed64) + sessionid (field 2 varint) from proto header
        try {
            if (packet.isProto) {
                val hr = ProtoReader(packet.header)
                while (hr.remaining > 0) {
                    val tag = hr.readVarint()
                    when (tag shr 3) {
                        1 -> if ((tag and 7) == 1) currentSteamId = hr.readLongLE() else hr.skipField(tag)
                        2 -> if ((tag and 7) == 0) currentSessionId = hr.readVarint() else hr.skipField(tag)
                        else -> hr.skipField(tag)
                    }
                }
            }
        } catch (e: Exception) {
            Log.w(TAG, "logon header parse failed: ${e.message} header=${packet.header.joinToString("") { "%02X".format(it) }}")
        }
        val rdr = ProtoReader(packet.body)
        var eresult = 2
        var eresultExtended = 0
        var legacyHeartbeat = 0
        try {
            while (rdr.remaining > 0) {
                val tag = rdr.readVarint()
                when (tag shr 3) {
                    1 -> eresult = rdr.readVarint()
                    2 -> legacyHeartbeat = rdr.readVarint()
                    3 -> heartbeatSeconds = rdr.readVarint()
                    10 -> eresultExtended = rdr.readVarint()
                    else -> rdr.skipField(tag)
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "logon body parse failed: ${e.message} body=${packet.body.joinToString("") { "%02X".format(it) }}")
            logonFuture?.completeExceptionally(e)
            return
        }
        if (heartbeatSeconds <= 0) heartbeatSeconds = legacyHeartbeat
        Log.i(TAG, "logon response eresult=$eresult extended=$eresultExtended steamId=$currentSteamId sessionId=$currentSessionId heartbeat=$heartbeatSeconds")
        logonFuture?.complete(eresult)
    }

    private fun handleMulti(body: ByteArray) {
        val rdr = ProtoReader(body)
        var sizeUnzipped = 0u
        var msgBody: ByteArray? = null
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> sizeUnzipped = rdr.readVarint().toUInt()
                2 -> { val len = rdr.readVarint(); msgBody = rdr.readBytes(len) }
                else -> rdr.skipField(tag)
            }
        }
        if (msgBody == null) return
        var subData = msgBody
        if (sizeUnzipped > 0u) {
            val gis = GZIPInputStream(ByteArrayInputStream(msgBody))
            subData = gis.readBytes()
            gis.close()
            Log.d(TAG, "multi decompressed ${msgBody.size} -> ${subData.size} bytes")
        }
        var off = 0
        while (off < subData.size) {
            val subSize = Proto.readInt32LE(subData, off)
            off += 4
            if (subSize <= 0 || off + subSize > subData.size) break
            val subMsg = subData.copyOfRange(off, off + subSize)
            off += subSize
            val rawEmsg = Proto.readInt32LE(subMsg, 0)
            val subIsProto = (rawEmsg and PROTO_MASK) != 0
            val subEmsg = rawEmsg and 0x7FFFFFFF
            Log.d(TAG, "multi sub-msg emsg=$subEmsg proto=$subIsProto size=${subMsg.size}")
            if (subIsProto) {
                val headerLen = Proto.readInt32LE(subMsg, 4)
                val subHeader = if (headerLen > 0) subMsg.copyOfRange(8, 8 + headerLen) else ByteArray(0)
                val subBody = subMsg.copyOfRange(8 + headerLen, subMsg.size)
                handlePacket(Packet(subEmsg, subBody, true, subHeader))
            } else {
                handlePacket(Packet(subEmsg, subMsg.copyOfRange(20, subMsg.size), false, ByteArray(0)))
            }
        }
    }

    private fun handleGameConnectTokens(body: ByteArray) {
        val rdr = ProtoReader(body)
        var maxTokens = 10
        val tokens = mutableListOf<ByteArray>()
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> maxTokens = rdr.readVarint()
                2 -> { val len = rdr.readVarint(); tokens.add(rdr.readBytes(len)) }
                else -> rdr.skipField(tag)
            }
        }
        tokens.forEach { gameConnectTokens.offer(it) }
        while (gameConnectTokens.size > maxTokens) gameConnectTokens.poll()
        Log.i(TAG, "buffered ${tokens.size} game connect tokens (total ${gameConnectTokens.size})")
    }

    private fun handleNewLoginKey(body: ByteArray) {
        val rdr = ProtoReader(body)
        var uniqueId = 0
        var key = ""
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> uniqueId = rdr.readVarint()
                2 -> { val len = rdr.readVarint(); key = String(rdr.readBytes(len), Charsets.UTF_8) }
                else -> rdr.skipField(tag)
            }
        }
        Log.i(TAG, "received new login key (unique_id=$uniqueId)")
        prefs.edit()
            .putString("login_key", key)
            .putLong("steam_id", currentSteamId)
            .putBoolean("logged_in", true)
            .apply()
        loggedIn = true
        // ack ClientNewLoginKeyAccepted (5464)
        try {
            val ackBody = ByteArrayOutputStream()
            ackBody.write(Proto.packVarint(1 shl 3 or 0))
            ackBody.write(Proto.packVarint(uniqueId))
            sendProtobufMsg(5464, ackBody.toByteArray(), buildProtoHeader(currentSteamId, currentSessionId))
        } catch (e: Exception) {
            Log.w(TAG, "new login key ack failed: ${e.message}")
        }
        try { sendOnline() } catch (e: Exception) { Log.w(TAG, "sendOnline failed: ${e.message}") }
    }

    // ------------------------------------------------------------------
    // Logon
    // ------------------------------------------------------------------

    private suspend fun sendLogon(
        username: String,
        password: String?,
        authCode: String?,
        twoFactorCode: String?,
        loginKey: String?,
        steamId: Long?,
        accessToken: String? = null
    ): Int = recoverCM(authenticated = true) { timeoutMs ->
        sendLogonOnce(username, password, authCode, twoFactorCode, loginKey,
            steamId, accessToken, timeoutMs)
    }

    private suspend fun recoverCM(
        authenticated: Boolean,
        operation: suspend (Long) -> Int
    ): Int {
        val deadline = SystemClock.elapsedRealtime() + 120_000L
        val attempted = mutableSetOf<Pair<String, Int>>()
        var preferWebSocket = true
        for (attempt in 0 until 4) {
            var phase = "connect"
            var wasWebSocket = cmWebSocket != null
            try {
                if (!connected) {
                    connectSocket(attempted, preferWebSocket)
                    wasWebSocket = cmWebSocket != null
                    phase = "handshake"
                    doHandshake()
                    startReader()
                }
                phase = if (authenticated) "logon" else "session initialization"
                currentCMEndpoint?.let { attempted.add(it) }
                val remaining = deadline - SystemClock.elapsedRealtime()
                if (remaining <= 0) throw IOException("Steam sign-in recovery timed out. Please try again later.")
                val result = operation(minOf(30_000L, remaining))
                if (result != ER_SERVICE_UNAVAILABLE && result != ER_TRY_ANOTHER_CM) {
                    if (result == ER_OK) {
                        if (!connected) throw IOException("Steam disconnected during sign-in")
                        if (authenticated) markCMLogonSuccess()
                    }
                    return result
                }
                markCMLogonFailure()
                preferWebSocket = !wasWebSocket
                disconnect()
                if (attempt == 3) return result
                Log.w(TAG, "Steam CM temporarily unavailable (result=$result); trying another endpoint")
            } catch (error: IOException) {
                val endpoint = currentCMEndpoint?.let { "${it.first}:${it.second}" } ?: "unselected endpoint"
                currentCMEndpoint?.let { attempted.add(it) }
                markCMLogonFailure()
                preferWebSocket = !wasWebSocket
                disconnect()
                Log.w(TAG, "Steam CM $phase failed at $endpoint: ${error.message}")
                if (attempt == 3 || SystemClock.elapsedRealtime() >= deadline) throw error
            } catch (error: CancellationException) {
                disconnect()
                throw error
            }
            if (attempt == 2) {
                cmDirectoryCache = emptyList()
                cmDirectoryCachedAt = 0L
                wssDirectoryCache = emptyList()
                wssDirectoryCachedAt = 0L
            }
            delay(500L * (attempt + 1))
        }
        throw IOException("Steam sign-in recovery exhausted")
    }

    private suspend fun sendLogonOnce(
        username: String,
        password: String?,
        authCode: String?,
        twoFactorCode: String?,
        loginKey: String?,
        steamId: Long?,
        accessToken: String?,
        timeoutMs: Long
    ): Int {
        val body = buildLogonBody(
            username = username,
            password = password,
            authCode = authCode,
            twoFactorCode = twoFactorCode,
            loginKey = loginKey,
            steamId = steamId,
            accessToken = accessToken
        )
        val headerSteamId = steamId ?: UNKNOWN_INDIVIDUAL_STEAM_ID
        val header = buildProtoHeader(headerSteamId, 0)
        val future = CompletableFuture<Int>()
        logonFuture = future
        try {
            sendProtobufMsg(5514, body, header)
            return kotlinx.coroutines.withTimeout(timeoutMs) {
                suspendCancellableCoroutine { continuation ->
                    continuation.invokeOnCancellation { future.cancel(false) }
                    future.whenComplete { value, error ->
                        if (error != null) continuation.resumeWithException(error)
                        else continuation.resume(value)
                    }
                }
            }
        } catch (e: kotlinx.coroutines.TimeoutCancellationException) {
            throw IOException("Steam logon response timed out", e)
        } finally {
            if (logonFuture === future) logonFuture = null
        }
    }

    private fun handleLogonResult(result: Int): LoginState = synchronized(readerStateLock) {
        when (result) {
            ER_OK -> {
                if (!connected) return@synchronized LoginState.Error("Steam disconnected during sign-in. Please try again.")
                prefs.edit().putBoolean("logged_in", true).apply()
                loggedIn = true
                startHeartbeat()
                // Advertise online persona + active Sven Co-op session so Steam (and the game
                // server's re-validation) sees an active, online client even BEFORE any server
                // connect (mirrors SteamKit2 SteamFriends.SetPersonaState(Online) + notifyGamesPlayed).
                try { sendOnline() } catch (e: Exception) { Log.w(TAG, "sendOnline failed: ${e.message}") }
                try { sendGamesPlayed(APPID) } catch (e: Exception) { Log.w(TAG, "sendGamesPlayed failed: ${e.message}") }
                currentGamePlaying = APPID
                LoginState.Success
            }
            ER_INVALID_PASSWORD -> LoginState.Failed(result, ctx.getString(R.string.steam_invalid_credentials))
            ER_SERVICE_UNAVAILABLE,
            ER_TRY_ANOTHER_CM -> LoginState.Failed(result, "Steam sign-in is temporarily unavailable. Please try again later.")
            ER_ACCOUNT_DISABLED -> LoginState.Failed(result, "Account disabled")
            ER_ACCOUNT_LOGON_DENIED,
            ER_ACCOUNT_LOGON_DENIED_NO_MAIL,
            ER_LOGON_DENIED_VERIFIED_EMAIL_REQUIRED -> LoginState.NeedEmailCode
            ER_LOGIN_DENIED_NEED_TWO_FACTOR -> LoginState.NeedTwoFactor
            ER_TWO_FACTOR_CODE_MISMATCH,
            ER_TWO_FACTOR_ACTIVATION_CODE_MISMATCH -> LoginState.Failed(result, "Two-factor code mismatch")
            ER_RATE_LIMIT_EXCEEDED -> LoginState.Failed(result, "Rate limited, try again later")
            else -> LoginState.Failed(result, "Login failed (eresult=$result)")
        }
    }

    // ------------------------------------------------------------------
    // Token auth pipeline internals (mirror JavaSteam SteamAuthentication/AuthSession)
    // ------------------------------------------------------------------

    /** Sends a unified message (ServiceMethodCallFromClientNonAuthed) and awaits the response. */
    private suspend fun unifiedRequest(
        serviceMethod: String,
        body: ByteArray,
        allowedEresults: Set<Int> = setOf(ER_OK)
    ): ByteArray {
        connectLock.withLock {
            if (!connected) {
                recoverCM(authenticated = false) { ER_OK }
            }
        }
        val jobId = nextJobId.getAndIncrement()
        val future = CompletableFuture<SteamMsg>()
        pendingJobs[jobId] = future
        val resp = try {
            sendProtobufMsg(
                EMsg_SERVICE_METHOD_CALL_FROM_CLIENT_NON_AUTHED,
                body,
                buildUnifiedHeader(serviceMethod, jobId)
            )
            awaitJob(future, serviceMethod)
        } finally {
            pendingJobs.remove(jobId)
        }
        val eresult = readHeaderEresult(resp.header)
        if (eresult !in allowedEresults) {
            throw AuthException(eresult, "$serviceMethod failed: eresult=$eresult")
        }
        return resp.body
    }

    private suspend fun beginAuthSession(
        username: String,
        password: String,
        persistent: Boolean
    ): AuthSessionState {
        // 1. GetPasswordRSAPublicKey
        val rsaReq = ByteArrayOutputStream()
        writeStringField(rsaReq, 1, username)
        val rsaResp = unifiedRequest("Authentication.GetPasswordRSAPublicKey#1", rsaReq.toByteArray())
        val rdr = ProtoReader(rsaResp)
        var modHex = ""
        var expHex = ""
        var timestamp = 0L
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> { val len = rdr.readVarint(); modHex = String(rdr.readBytes(len), Charsets.UTF_8) }
                2 -> { val len = rdr.readVarint(); expHex = String(rdr.readBytes(len), Charsets.UTF_8) }
                3 -> timestamp = rdr.readLongVarint()
                else -> rdr.skipField(tag)
            }
        }
        if (modHex.isEmpty() || expHex.isEmpty()) throw Exception("No password RSA key returned")
        val encryptedPassword = encryptPasswordRsa(password, modHex, expHex)

        // 2. BeginAuthSessionViaCredentials
        val req = ByteArrayOutputStream()
        writeStringField(req, 2, username)
        writeStringField(req, 3, encryptedPassword)
        req.write(Proto.packVarint(4 shl 3 or 0)); req.write(Proto.packLongVarint(timestamp))
        req.write(Proto.packVarint(7 shl 3 or 0)); req.write(Proto.packVarint(if (persistent) PERSISTENCE_PERSISTENT else PERSISTENCE_EPHEMERAL))
        writeStringField(req, 8, "Client")
        val device = ByteArrayOutputStream()
        writeStringField(device, 1, machineName())
        device.write(Proto.packVarint(2 shl 3 or 0)); device.write(Proto.packVarint(PLATFORM_STEAM_CLIENT))
        device.write(Proto.packVarint(3 shl 3 or 0)); device.write(Proto.packVarint(CLIENT_OS_TYPE_ANDROID_UNKNOWN))
        val devBytes = device.toByteArray()
        req.write(Proto.packVarint(9 shl 3 or 2)); req.write(Proto.packVarint(devBytes.size)); req.write(devBytes)
        prefs.getString("guard_data", null)?.takeIf { it.isNotEmpty() }?.let { writeStringField(req, 10, it) }

        val resp = unifiedRequest("Authentication.BeginAuthSessionViaCredentials#1", req.toByteArray())
        val respRdr = ProtoReader(resp)
        var clientId = 0L
        var requestId = ByteArray(0)
        var interval = 5f
        var steamId = 0L
        val confirmations = mutableListOf<Pair<Int, String>>()
        while (respRdr.remaining > 0) {
            val tag = respRdr.readVarint()
            when (tag shr 3) {
                1 -> clientId = respRdr.readLongVarint()
                2 -> { val len = respRdr.readVarint(); requestId = respRdr.readBytes(len) }
                3 -> interval = Float.fromBits(respRdr.readFixed32())
                4 -> { val len = respRdr.readVarint(); confirmations.add(parseAllowedConfirmation(respRdr.readBytes(len))) }
                5 -> steamId = respRdr.readLongVarint()
                else -> respRdr.skipField(tag)
            }
        }
        if (clientId == 0L) throw Exception("BeginAuthSessionViaCredentials returned no client_id")
        return AuthSessionState(
            clientId = clientId,
            requestId = requestId,
            pollingIntervalMs = (interval.toLong() * 1000L).coerceAtLeast(500L),
            allowedConfirmations = confirmations,
            steamId = steamId
        )
    }

    private fun encryptPasswordRsa(password: String, modHex: String, expHex: String): String {
        val pubKey = KeyFactory.getInstance("RSA").generatePublic(
            RSAPublicKeySpec(BigInteger(modHex, 16), BigInteger(expHex, 16))
        )
        val cipher = Cipher.getInstance("RSA/ECB/PKCS1Padding")
        cipher.init(Cipher.ENCRYPT_MODE, pubKey)
        val encrypted = cipher.doFinal(password.toByteArray(Charsets.UTF_8))
        // JavaSteam: base64 then drop the trailing "="
        return Base64.encodeToString(encrypted, Base64.NO_WRAP).dropLast(1)
    }

    private fun parseAllowedConfirmation(data: ByteArray): Pair<Int, String> {
        val rdr = ProtoReader(data)
        var type = 0
        var msg = ""
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> type = rdr.readVarint()
                2 -> { val len = rdr.readVarint(); msg = String(rdr.readBytes(len), Charsets.UTF_8) }
                else -> rdr.skipField(tag)
            }
        }
        return type to msg
    }

    private fun sortConfirmations(list: List<Pair<Int, String>>): List<Pair<Int, String>> {
        val order = mapOf(
            GUARD_TYPE_NONE to 0,
            GUARD_TYPE_DEVICE_CONFIRMATION to 1,
            GUARD_TYPE_DEVICE_CODE to 2,
            GUARD_TYPE_EMAIL_CODE to 3,
            5 to 4, // EmailConfirmation
            6 to 5, // MachineToken
            0 to 6  // Unknown
        )
        return list.sortedBy { order[it.first] ?: Int.MAX_VALUE }
    }

    private suspend fun sendSteamGuardCode(session: AuthSessionState, code: String, codeType: Int) {
        val body = ByteArrayOutputStream()
        body.write(Proto.packVarint(1 shl 3 or 0)); body.write(Proto.packLongVarint(session.clientId))
        body.write(Proto.packVarint(2 shl 3 or 1)); body.write(Proto.packInt64(session.steamId))
        writeStringField(body, 3, code)
        body.write(Proto.packVarint(4 shl 3 or 0)); body.write(Proto.packVarint(codeType))
        // DuplicateRequest happens when the code was already accepted elsewhere; the next poll succeeds.
        unifiedRequest(
            "Authentication.UpdateAuthSessionWithSteamGuardCode#1",
            body.toByteArray(),
            allowedEresults = setOf(ER_OK, ER_DUPLICATE_REQUEST)
        )
    }

    private suspend fun pollAuthSessionStatus(session: AuthSessionState): PollResult? {
        val body = ByteArrayOutputStream()
        body.write(Proto.packVarint(1 shl 3 or 0)); body.write(Proto.packLongVarint(session.clientId))
        body.write(Proto.packVarint(2 shl 3 or 2))
        body.write(Proto.packVarint(session.requestId.size))
        body.write(session.requestId)
        val resp = unifiedRequest("Authentication.PollAuthSessionStatus#1", body.toByteArray())
        val rdr = ProtoReader(resp)
        var refreshToken = ""
        var accessToken = ""
        var accountName = ""
        var guardData = ""
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> session.clientId = rdr.readLongVarint()
                3 -> { val len = rdr.readVarint(); refreshToken = String(rdr.readBytes(len), Charsets.UTF_8) }
                4 -> { val len = rdr.readVarint(); accessToken = String(rdr.readBytes(len), Charsets.UTF_8) }
                6 -> { val len = rdr.readVarint(); accountName = String(rdr.readBytes(len), Charsets.UTF_8) }
                7 -> { val len = rdr.readVarint(); guardData = String(rdr.readBytes(len), Charsets.UTF_8) }
                else -> rdr.skipField(tag)
            }
        }
        if (refreshToken.isEmpty()) return null
        return PollResult(accountName, accessToken, refreshToken, guardData)
    }

    private suspend fun finishAuthSession(session: AuthSessionState): LoginState {
        val deadline = SystemClock.elapsedRealtime() + AUTH_POLL_TIMEOUT_MS
        while (SystemClock.elapsedRealtime() < deadline) {
            if (authSession !== session) throw CancellationException("Authentication cancelled")
            val result = pollAuthSessionStatus(session)
            if (authSession !== session) throw CancellationException("Authentication cancelled")
            if (result != null) return completeAuth(result, session.steamId)
            delay(session.pollingIntervalMs)
        }
        authSession = null
        return LoginState.Failed(2, "Auth session timed out")
    }

    private suspend fun completeAuth(result: PollResult, steamId: Long): LoginState {
        val username = result.accountName.ifEmpty { prefs.getString("account_name", "") ?: "" }
        prefs.edit()
            .putString("account_name", username)
            .putString("refresh_token", result.refreshToken)
            .putString("guard_data", result.guardData.orEmpty())
            .putLong("steam_id", steamId)
            .apply()
        authSession = null
        val logonResult = connectLock.withLock {
            sendLogon(
                username = username,
                password = null,
                authCode = null,
                twoFactorCode = null,
                loginKey = null,
                steamId = null,
                accessToken = result.refreshToken
            )
        }
        return handleLogonResult(logonResult)
    }

    private fun buildLogonBody(
        username: String,
        password: String?,
        authCode: String?,
        twoFactorCode: String?,
        loginKey: String?,
        steamId: Long?,
        accessToken: String? = null
    ): ByteArray {
        val buf = ByteArrayOutputStream()
        // 1 protocol_version
        buf.write(Proto.packVarint(1 shl 3 or 0)); buf.write(Proto.packVarint(PROTOCOL_VERSION))
        // 5 client_package_version (JavaSteam sends 1771 on token logons)
        if (accessToken != null) {
            buf.write(Proto.packVarint(5 shl 3 or 0)); buf.write(Proto.packVarint(1771))
        }
        // 6 client_language
        writeStringField(buf, 6, "english")
        // 7 client_os_type
        buf.write(Proto.packVarint(7 shl 3 or 0)); buf.write(Proto.packVarint(CLIENT_OS_TYPE_ANDROID_UNKNOWN))
        // 8 should_remember_password
        buf.write(Proto.packVarint(8 shl 3 or 0)); buf.write(Proto.packVarint(1))
        // 2 deprecated_obfustucated_private_ip (uint32 legacy) + 11 obfuscated_private_ip
        // (CMsgIPAddress). Real Steam clients advertise their private IPv4 here (XOR
        // 0xBAADF00D); Steam decodes it and SIGNS it into the EMsg 857 app-ownership
        // ticket's clientIP field. Without this field Steam stamps the raw obfuscation
        // mask (0xBAADF00D) as clientIP, which the server's BeginAuthSession rejects.
        resolveInternalIp()?.takeIf { it.size == 4 }?.let { internalIp ->
            val v4 = ((internalIp[0].toInt() and 0xff) shl 24) or
                ((internalIp[1].toInt() and 0xff) shl 16) or
                ((internalIp[2].toInt() and 0xff) shl 8) or
                (internalIp[3].toInt() and 0xff)
            val obfuscated = v4 xor 0xBAADF00D.toInt()
            // field 2 deprecated_obfustucated_private_ip (uint32)
            buf.write(Proto.packVarint(2 shl 3 or 0))
            buf.write(Proto.packLongVarint(obfuscated.toLong() and 0xFFFFFFFFL))
            // field 11 obfuscated_private_ip = CMsgIPAddress { fixed32 v4 = 1 }
            val inner = ByteArrayOutputStream()
            inner.write(Proto.packVarint(1 shl 3 or 5)) // field 1, wire type 5 (fixed32)
            inner.write(Proto.packInt32(obfuscated))
            val innerBytes = inner.toByteArray()
            buf.write(Proto.packVarint(11 shl 3 or 2))
            buf.write(Proto.packVarint(innerBytes.size))
            buf.write(innerBytes)
            Log.i(TAG, "buildLogonBody: obfuscated_private_ip=${internalIp.joinToString(".") { (it.toInt() and 0xff).toString() }} -> ${obfuscated.toLong() and 0xFFFFFFFFL}")
        }
        // 30 machine_id
        val mid = machineId()
        buf.write(Proto.packVarint(30 shl 3 or 2)); buf.write(Proto.packVarint(mid.size)); buf.write(mid)
        // 50 account_name
        writeStringField(buf, 50, username)
        // 51 password
        password?.let { writeStringField(buf, 51, it) }
        // 60 login_key
        loginKey?.let { writeStringField(buf, 60, it) }
        // 22 client_supplied_steam_id (fixed64)
        steamId?.let { buf.write(Proto.packVarint(22 shl 3 or 1)); buf.write(Proto.packInt64(it)) }
        // 84 auth_code (email)
        authCode?.let { writeStringField(buf, 84, it) }
        // 101 two_factor_code
        twoFactorCode?.let { writeStringField(buf, 101, it) }
        // 96 machine_name
        writeStringField(buf, 96, machineName())
        // 102 supports_rate_limit_response
        buf.write(Proto.packVarint(102 shl 3 or 0)); buf.write(Proto.packVarint(1))
        // 108 access_token (refresh token from the token auth flow)
        accessToken?.let { writeStringField(buf, 108, it) }
        return buf.toByteArray()
    }

    private fun writeStringField(buf: ByteArrayOutputStream, field: Int, value: String) {
        val bytes = value.toByteArray(Charsets.UTF_8)
        buf.write(Proto.packVarint(field shl 3 or 2))
        buf.write(Proto.packVarint(bytes.size))
        buf.write(bytes)
    }

    // ------------------------------------------------------------------
    // Ticket flow
    // ------------------------------------------------------------------

    private suspend fun requestAppOwnershipTicket(appid: Int): ByteArray {
        val jobId = nextJobId.getAndIncrement()
        val future = CompletableFuture<SteamMsg>()
        pendingJobs[jobId] = future

        val body = ByteArrayOutputStream()
        body.write(Proto.packVarint(1 shl 3 or 0)); body.write(Proto.packVarint(appid))
        sendProtobufMsg(857, body.toByteArray(), buildProtoHeader(currentSteamId, currentSessionId, jobId))
        Log.i(TAG, "requestAppOwnershipTicket: sent emsg=857 jobId=$jobId steamId=$currentSteamId sessionId=$currentSessionId")

        val resp = awaitJob(future, "GetAppOwnershipTicket")
        Log.i(TAG, "requestAppOwnershipTicket: response emsg=${resp.emsg} bodySize=${resp.body.size} bodyHex=${resp.body.joinToString(" ") { "%02x".format(it) }}")
        val rdr = ProtoReader(resp.body)
        var eresult = 2
        var ticket: ByteArray? = null
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                1 -> eresult = rdr.readVarint()
                3 -> { val len = rdr.readVarint(); ticket = rdr.readBytes(len) }
                else -> rdr.skipField(tag)
            }
        }
        Log.i(TAG, "requestAppOwnershipTicket: eresult=$eresult ticket=${ticket?.size?.let { "${it} bytes" } ?: "null"}")
        if (eresult != ER_OK || ticket == null) {
            throw Exception("Failed to obtain app ownership ticket: eresult=$eresult")
        }
        return ticket
    }

    // Modern Steam auth session ticket (matches JavaSteam SteamAuthTicket.buildAuthTicket /
    // SteamKit2 GetAuthSessionTicket). This is what SteamGameServer_BeginAuthSession expects.
    // Layout: int32 tokenLen | token[tokenLen] | int32 sessionSize(=24) |
    //         int32 1 | int32 ticketType | 8 bytes (externalIP+internalIP) |
    //         int32 timestamp(nonce) | int32 seq
    // Steam backends correlate the ticket's network identity with the client session, so the
    // external (public) and internal (LAN) IPv4 fields must carry the real client addresses.
    // Fall back to random bytes only if neither address can be resolved.
    private val authTicketSequence = AtomicInteger(0)

    // Resolve the public-facing IPv4 used for the Steam CM connection. This is the client's
    // "network identity" address the Steam backend matches against the auth ticket's externalIP.
    private var externalIpCache: ByteArray? = null
    private var internalIpCache: ByteArray? = null

    private fun resolveExternalIp(): ByteArray? {
        // getLocalHost() is loopback on Android; prefer the CM socket's local endpoint
        // (the address Android uses towards the Internet), else the CM's own address.
        try {
            val localAddr = socket?.localSocketAddress as? java.net.InetSocketAddress
            val local = cmWebSocket?.localAddress?.address ?: localAddr?.address?.getAddress()
            if (local != null && local.size == 4) {
                val b0 = local[0].toInt() and 0xff
                if (b0 != 0 && b0 != 127) {
                    externalIpCache = local
                    Log.i(TAG, "resolveExternalIp: socket local=${InetAddress.getByAddress(local).hostAddress} (fallback)")
                    return local
                }
            }
        } catch (_: Exception) { }
        try {
            val cmIp = socket?.inetAddress?.address
            if (cmIp != null && cmIp.size == 4) {
                Log.i(TAG, "resolveExternalIp: cm=${java.net.InetAddress.getByAddress(cmIp)} (fallback)")
                return cmIp
            }
        } catch (_: Exception) { }
        return null
    }

    private fun resolveInternalIp(): ByteArray? {
        try {
            val interfaces = java.net.NetworkInterface.getNetworkInterfaces()
            while (interfaces.hasMoreElements()) {
                val ni = interfaces.nextElement()
                if (!ni.isUp || ni.isLoopback) continue
                val addrs = ni.inetAddresses
                while (addrs.hasMoreElements()) {
                    val ia = addrs.nextElement()
                    if (ia is java.net.Inet4Address && !ia.isLoopbackAddress && !ia.isLinkLocalAddress) {
                        internalIpCache = ia.address
                        Log.i(TAG, "resolveInternalIp: ${ia.hostAddress} on ${ni.name}")
                        return ia.address
                    }
                }
            }
        } catch (_: Exception) { }
        return null
    }

    private fun buildAuthTicket(
        gameConnectToken: ByteArray,
        ticketType: Int = 2,
        externalIp: ByteArray? = null,
        internalIp: ByteArray? = null,
    ): ByteArray {
        val sessionSize = 4 + 4 + 4 + 4 + 4 + 4 // = 24
        val ipFields = ByteArray(8)
        if (externalIp?.size == 4 && internalIp?.size == 4) {
            System.arraycopy(externalIp, 0, ipFields, 0, 4)
            System.arraycopy(internalIp, 0, ipFields, 4, 4)
        } else {
            SecureRandom().nextBytes(ipFields)
        }
        val stream = ByteArrayOutputStream()
        stream.write(Proto.packInt32(gameConnectToken.size))
        stream.write(gameConnectToken)
        stream.write(Proto.packInt32(sessionSize))
        stream.write(Proto.packInt32(1))
        stream.write(Proto.packInt32(ticketType))
        stream.write(ipFields)
        stream.write(Proto.packInt32(System.nanoTime().toInt()))
        stream.write(Proto.packInt32(authTicketSequence.incrementAndGet()))
        val bytes = stream.toByteArray()
        val ipStr = if (externalIp?.size == 4 && internalIp?.size == 4)
            "${externalIp.joinToString(".") { (it.toInt() and 0xff).toString() }}," +
                "${internalIp.joinToString(".") { (it.toInt() and 0xff).toString() }}"
        else "random"
        Log.i(TAG, "buildAuthTicket(modern): ticket=${bytes.size}B (expected 52, tokenLen=${gameConnectToken.size} sessionSize=$sessionSize ip=$ipStr)")
        return bytes
    }

    private suspend fun sendAuthList(appid: Int): ByteArray {
        val jobId = nextJobId.getAndIncrement()
        val future = CompletableFuture<SteamMsg>()
        pendingJobs[jobId] = future

        val body = ByteArrayOutputStream()
        // 1 tokens_left
        body.write(Proto.packVarint(1 shl 3 or 0)); body.write(Proto.packVarint(gameConnectTokens.size))
        // 5 app_ids
        body.write(Proto.packVarint(5 shl 3 or 0)); body.write(Proto.packVarint(appid))
        // 4 tickets (CMsgAuthTicket: gameid=4 fixed64, ticket_crc=6 varint, ticket=7 bytes)
        val tickets = synchronized(ticketChangeLock) { ticketsByGame[appid] ?: emptyList() }
        tickets.forEach { t ->
            val sub = ByteArrayOutputStream()
            sub.write(Proto.packVarint(4 shl 3 or 1)); sub.write(Proto.packInt64(t.gameid))
            sub.write(Proto.packVarint(6 shl 3 or 0)); sub.write(Proto.packVarint(t.ticketCrc))
            sub.write(Proto.packVarint(7 shl 3 or 2)); sub.write(Proto.packVarint(t.ticket.size)); sub.write(t.ticket)
            body.write(Proto.packVarint(4 shl 3 or 2)); body.write(Proto.packVarint(sub.size)); body.write(sub.toByteArray())
        }

        sendProtobufMsg(5432, body.toByteArray(), buildProtoHeader(currentSteamId, currentSessionId, jobId))
        Log.i(TAG, "sendAuthList: sent emsg=5432 jobId=$jobId tokensLeft=${gameConnectTokens.size} appid=$appid tickets=${tickets.size}")
        val resp = awaitJob(future, "ClientAuthListAck")
        Log.i(TAG, "sendAuthList: ack emsg=${resp.emsg} bodySize=${resp.body.size} bodyHex=${resp.body.joinToString(" ") { "%02x".format(it) }}")
        return resp.body
    }

    private fun combineTickets(authTicket: ByteArray, appTicket: ByteArray): ByteArray {
        val out = ByteArrayOutputStream()
        out.write(authTicket)
        out.write(Proto.packInt32(appTicket.size))
        out.write(appTicket)
        Log.i(TAG, "combineTickets: authTicket=${authTicket.size}B appTicket=${appTicket.size}B combined=${out.size}B")
        return out.toByteArray()
    }

    private class CMsgAuthTicket(val gameid: Long, val ticket: ByteArray, val ticketCrc: Int)

    private fun crc32(data: ByteArray): Int = CRC32().apply { update(data) }.value.toInt()

    /**
     * Notifies Steam that the user is "playing" [appid] (CMsgClientGamesPlayed, EMsg 742).
     *
     * The PC steam-broker path uses a real Steam client, whose InitiateGameConnection registers the
     * user as actively playing Sven Co-op (the friend list shows "Playing Sven Co-op"). The Sven
     * server's periodic (~60-90s) ticket re-validation then succeeds. JavaSteam never advertised a
     * playing session, so Steam reports no active game session and the server kicks with
     * "Unable to connect to Steam" after the first interval. This is the producer-side fix: register
     * the goldsrc appid as played, like SteamKit2's SteamApps.notifyGamesPlayed / SteamClient does.
     *
     * Server binding (FINDINGS 19): game_id alone only flips the friends "playing" state. The real
     * client's InitiateGameConnection/AdvertiseGame ALSO binds the session to the game server
     * (steam_id_gs + game IP/port + secure + token, see Steamworks.NET ISteamUser docs and JavaSteam
     * SteamApps.notifyGamesPlayed). Without the binding the server's re-validation still finds no
     * active client<->server session and kicks at ~130s even though the account shows "playing".
     * The binding comes from [boundServerSteamId]/[boundServerIp]/[boundServerPort]/
     * [boundServerSecure]/[boundServerToken], set per-connection by getSessionTicket.
     */
    private fun sendGamesPlayed(appid: Int) {
        try {
            if (!connected || !loggedIn) return
            val sub = ByteArrayOutputStream()
            val gsId = boundServerSteamId
            if (gsId != 0L) {
                sub.write(Proto.packVarint(1 shl 3 or 0)); sub.write(Proto.packLongVarint(gsId)) // steam_id_gs
            }
            sub.write(Proto.packVarint(2 shl 3 or 1)); sub.write(Proto.packInt64(appid.toLong())) // game_id fixed64
            val ipInt = ipv4ToInt(boundServerIp)
            if (ipInt != 0) {
                sub.write(Proto.packVarint(3 shl 3 or 0)); sub.write(Proto.packVarint(ipInt)) // deprecated_game_ip_address
            }
            if (boundServerPort != 0) {
                sub.write(Proto.packVarint(4 shl 3 or 0)); sub.write(Proto.packVarint(boundServerPort)) // game_port
                sub.write(Proto.packVarint(5 shl 3 or 0)); sub.write(Proto.packVarint(if (boundServerSecure) 1 else 0)) // is_secure
            }
            boundServerToken?.let { tok ->
                if (tok.isNotEmpty()) {
                    sub.write(Proto.packVarint(6 shl 3 or 2)); sub.write(Proto.packVarint(tok.size)); sub.write(tok) // token
                }
            }
            sub.write(Proto.packVarint(9 shl 3 or 0)); sub.write(Proto.packVarint(0)) // process_id
            sub.write(Proto.packVarint(12 shl 3 or 0)); sub.write(Proto.packVarint(currentSteamId.toInt())) // owner_id = accountid
            if (ipInt != 0) {
                // game_ip_address (field 23) = CMsgIPAddress{ v4 fixed32 }.
                val ipMsg = ByteArrayOutputStream()
                ipMsg.write(Proto.packVarint(1 shl 3 or 5)); ipMsg.write(Proto.packInt32(ipInt)) // v4
                val ipBytes = ipMsg.toByteArray()
                sub.write(Proto.packVarint(23 shl 3 or 2)); sub.write(Proto.packVarint(ipBytes.size)); sub.write(ipBytes)
            }

            val gamesPlayed = ByteArrayOutputStream()
            gamesPlayed.write(Proto.packVarint(1 shl 3 or 2)); gamesPlayed.write(Proto.packVarint(sub.size)); gamesPlayed.write(sub.toByteArray())
            gamesPlayed.write(Proto.packVarint(2 shl 3 or 0)); gamesPlayed.write(Proto.packVarint(0)) // client_os_type

            val payload = gamesPlayed.toByteArray()
            // Both the legacy and the modern-with-data-blob wrappers, matching what SteamKit2's
            // notifyGamesPlayed (EMsg.ClientGamesPlayedWithDataBlob=5410) and old clients (742) send.
            sendProtobufMsg(742, payload, buildProtoHeader(currentSteamId, currentSessionId))
            sendProtobufMsg(5410, payload, buildProtoHeader(currentSteamId, currentSessionId))
            Log.i(TAG, "sendGamesPlayed: advertised appid=$appid as playing (emsg=742+5410) boundGs=$gsId")
        } catch (e: Exception) {
            Log.w(TAG, "sendGamesPlayed failed: ${e.message}")
        }
    }

    private fun ipv4ToInt(ip: String): Int {
        val p = ip.split(".")
        if (p.size != 4) return 0
        return try {
            ((p[0].toInt() and 0xFF) shl 24) or ((p[1].toInt() and 0xFF) shl 16) or
                ((p[2].toInt() and 0xFF) shl 8) or (p[3].toInt() and 0xFF)
        } catch (e: Exception) { 0 }
    }

    // ------------------------------------------------------------------
    // Low-level proto helpers
    // ------------------------------------------------------------------

    private fun readEresult(body: ByteArray): Int {
        val rdr = ProtoReader(body)
        return try {
            rdr.readVarint() // tag
            rdr.readVarint()
        } catch (e: Exception) { 0 }
    }

    private fun readRepeatedVarints(body: ByteArray, fieldNum: Int): List<Int> {
        val rdr = ProtoReader(body)
        val result = mutableListOf<Int>()
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            if (tag shr 3 == fieldNum && (tag and 7) == 0) result.add(rdr.readVarint())
            else rdr.skipField(tag)
        }
        return result
    }

    private fun readHeaderJobIdTarget(header: ByteArray): Long {
        val rdr = ProtoReader(header)
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                11 -> if ((tag and 7) == 1) return rdr.readLongLE() else rdr.skipField(tag)
                else -> rdr.skipField(tag)
            }
        }
        return 0L
    }

    // CMsgProtoBufHeader.eresult (field 13) — carries the service method result.
    private fun readHeaderEresult(header: ByteArray): Int {
        val rdr = ProtoReader(header)
        var eresult = 2
        while (rdr.remaining > 0) {
            val tag = rdr.readVarint()
            when (tag shr 3) {
                13 -> if ((tag and 7) == 0) eresult = rdr.readVarint() else rdr.skipField(tag)
                else -> rdr.skipField(tag)
            }
        }
        return eresult
    }

    // ------------------------------------------------------------------
    // Packet framing / encryption (mirrors GameDataDownloader transport)
    // ------------------------------------------------------------------

    private fun readPacket(): Packet {
        val webSocket = cmWebSocket
        val payload = if (webSocket != null) webSocket.receive() else readTCPPayload()
        if (payload.size < 8) throw IOException("payload too small: ${payload.size}")
        val rawEmsg = Proto.readInt32LE(payload, 0)
        val isProto = (rawEmsg and PROTO_MASK) != 0
        val emsg = rawEmsg and 0x7FFFFFFF
        val body: ByteArray
        val header: ByteArray
        if (isProto) {
            val headerLen = Proto.readInt32LE(payload, 4)
            if (headerLen < 0 || headerLen > payload.size - 8)
                throw IOException("invalid Steam protobuf header length: $headerLen")
            header = payload.copyOfRange(8, 8 + headerLen)
            body = payload.copyOfRange(8 + headerLen, payload.size)
        } else {
            if (payload.size < 20) throw IOException("Steam binary header truncated")
            header = ByteArray(0)
            body = payload.copyOfRange(20, payload.size)
        }
        Log.d(TAG, "[read] emsg=$emsg proto=$isProto size=${body.size}")
        return Packet(emsg, body, isProto, header)
    }

    private fun readTCPPayload(): ByteArray {
        val lenBytes = readExact(4)
        val packetLen = (lenBytes[0].toInt() and 0xFF) or
            ((lenBytes[1].toInt() and 0xFF) shl 8) or
            ((lenBytes[2].toInt() and 0xFF) shl 16) or
            ((lenBytes[3].toInt() and 0xFF) shl 24)
        if (packetLen < 4 || packetLen > 1000000) throw Exception("suspicious packetLen=$packetLen")

        val magicBytes = readExact(4)
        val magic = (magicBytes[0].toInt() and 0xFF) or
            ((magicBytes[1].toInt() and 0xFF) shl 8) or
            ((magicBytes[2].toInt() and 0xFF) shl 16) or
            ((magicBytes[3].toInt() and 0xFF) shl 24)
        if (magic != TCP_MAGIC) throw Exception("invalid magic 0x%08X".format(magic))

        val encryptedPayload = readExact(packetLen)
        Log.d(TAG, String.format("[read] packetLen=%d magic=0x%08X encHex=%s", packetLen, magic, encryptedPayload.take(16).joinToString("") { "%02X".format(it) } + "..."))
        return if (encrypted) decryptAES(encryptedPayload) else encryptedPayload
    }

    private fun readExact(len: Int): ByteArray {
        val stream = input ?: throw IOException("Steam disconnected")
        val data = ByteArray(len)
        var off = 0
        while (off < len) {
            val r = stream.read(data, off, len - off)
            if (r < 0) throw EOFException("Steam connection closed while reading ($off/$len bytes)")
            if (r == 0) throw IOException("Steam connection made no read progress")
            off += r
        }
        return data
    }

    private fun sendRaw(data: ByteArray) {
        cmWebSocket?.let {
            it.send(data)
            return
        }
        Log.d(TAG, "sendRaw: ${data.size} bytes chunks...")
        val final = ByteArray(data.size + 8)
        Proto.packInt32(data.size).copyInto(final, 0)
        Proto.packInt32(TCP_MAGIC).copyInto(final, 4)
        data.copyInto(final, 8)
        val stream = output ?: throw IOException("Steam disconnected")
        synchronized(stream) {
            stream.write(final)
            stream.flush()
        }
    }

    private fun sendRawMsg(body: ByteArray, emsg: Int) {
        val bos = ByteArrayOutputStream()
        bos.write(Proto.packInt32(emsg or PROTO_MASK))
        bos.write(Proto.packInt32(0))
        bos.write(body)
        sendRaw(if (encrypted) encryptAES(bos.toByteArray()) else bos.toByteArray())
    }

    private fun sendProtobufMsg(emsg: Int, body: ByteArray, header: ByteArray?) {
        val bos = ByteArrayOutputStream()
        bos.write(Proto.packInt32(emsg or PROTO_MASK))
        val headerBytes = header ?: ByteArray(0)
        bos.write(Proto.packInt32(headerBytes.size))
        bos.write(headerBytes)
        bos.write(body)
        sendRaw(if (encrypted) encryptAES(bos.toByteArray()) else bos.toByteArray())
    }

    private fun encryptAES(data: ByteArray): ByteArray {
        val random3 = ByteArray(3)
        SecureRandom().nextBytes(random3)
        val hmac = Mac.getInstance("HmacSHA1")
        hmac.init(SecretKeySpec(sessionKey.copyOfRange(0, 16), "HmacSHA1"))
        hmac.update(random3)
        hmac.update(data)
        val hash = hmac.doFinal()
        val iv = hash.copyOfRange(0, 13) + random3
        val ecb = Cipher.getInstance("AES/ECB/NoPadding")
        ecb.init(Cipher.ENCRYPT_MODE, SecretKeySpec(sessionKey, "AES"))
        val ecbIv = ecb.doFinal(iv)
        val cbc = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cbc.init(Cipher.ENCRYPT_MODE, SecretKeySpec(sessionKey, "AES"), IvParameterSpec(iv))
        return ecbIv + cbc.doFinal(data)
    }

    private fun decryptAES(data: ByteArray): ByteArray {
        val ecb = Cipher.getInstance("AES/ECB/NoPadding")
        ecb.init(Cipher.DECRYPT_MODE, SecretKeySpec(sessionKey, "AES"))
        val iv = ecb.doFinal(data.copyOfRange(0, 16))
        val cbc = Cipher.getInstance("AES/CBC/PKCS5Padding")
        cbc.init(Cipher.DECRYPT_MODE, SecretKeySpec(sessionKey, "AES"), IvParameterSpec(iv))
        return cbc.doFinal(data.copyOfRange(16, data.size))
    }

    private fun disconnect() = synchronized(readerStateLock) {
        val previousReader = readerThread
        readerThread = null
        closeP2P()
        expectDisconnect = true
        try { heartbeatJob?.interrupt() } catch (_: Exception) { }
        try { previousReader?.interrupt() } catch (_: Exception) { }
        try { socket?.close() } catch (_: Exception) { }
        cmWebSocket?.close()
        cmWebSocket = null
        socket = null
        currentCMEndpoint = null
        input = null
        output = null
        readerThread = null
        heartbeatJob = null
        connected = false
        loggedIn = false
        encrypted = false
        logonFuture?.completeExceptionally(IOException("Disconnected"))
        logonFuture = null
        gameConnectTokens.clear()
        currentGamePlaying = null
        synchronized(ticketChangeLock) { ticketsByGame.clear() }
        authSession = null
        pendingJobs.values.forEach { it.completeExceptionally(Exception("Disconnected")) }
        pendingJobs.clear()
    }

    private fun startHeartbeat() {
        heartbeatJob?.interrupt()
        heartbeatJob = Thread {
            try {
                while (!Thread.interrupted()) {
                    Thread.sleep(heartbeatSeconds * 1000L)
                    if (Thread.interrupted()) break
                    val body = ByteArrayOutputStream()
                    body.write(Proto.packVarint(1 shl 3 or 0)); body.write(Proto.packVarint(1))
                    sendProtobufMsg(1009, body.toByteArray(), buildProtoHeader(currentSteamId, currentSessionId))
                    sendProtobufMsg(703, ByteArray(0), buildProtoHeader(currentSteamId, currentSessionId))
                    currentGamePlaying?.let { sendGamesPlayed(it) }
                }
            } catch (_: InterruptedException) {
            } catch (e: Exception) {
                Log.w(TAG, "heartbeat error: ${e.message}")
            }
        }.apply { isDaemon = true; start() }
    }

    /**
     * Sets the Steam persona state to Online (CMsgClientChangeStatus, EMsg 716).
     *
     * A client that logs in but never advertises an online persona shows up as "Offline" on Steam.
     * The PC steam-broker path uses a real Steam client (which is fully online and playing), so
     * Steam authorizes the goldsrc server's periodic ticket re-validation. JavaSteam must mirror
     * that: likely inability to stay "playing" (and thus the ~60-90s "Unable to connect to Steam"
     * kick) stems from Steam seeing the account offline with no active game session.
     */
    private fun sendOnline() {
        try {
            if (!connected || !loggedIn) return
            val body = ByteArrayOutputStream()
            body.write(Proto.packVarint(1 shl 3 or 0)); body.write(Proto.packVarint(1)) // persona_state = Online
            body.write(Proto.packVarint(5 shl 3 or 0)); body.write(Proto.packVarint(1)) // persona_set_by_user
            sendProtobufMsg(716, body.toByteArray(), buildProtoHeader(currentSteamId, currentSessionId))
            Log.i(TAG, "sendOnline: declared persona Online (emsg=716)")
        } catch (e: Exception) {
            Log.w(TAG, "sendOnline failed: ${e.message}")
        }
    }

    private suspend fun awaitJob(future: CompletableFuture<SteamMsg>, what: String): SteamMsg {
        // Bound the wait so a dead/half-open CM socket cannot pin the broker client thread
        // forever; the engine retries the request anyway (see its ticket watchdog).
        return try {
            kotlinx.coroutines.withTimeout(if (what.startsWith("Authentication.")) 60_000L else 20_000L) {
                suspendCancellableCoroutine { cont ->
                    cont.invokeOnCancellation { future.cancel(false) }
                    future.whenComplete { value, error ->
                        if (error != null) cont.resumeWithException(error)
                        else cont.resume(value)
                    }
                }
            }
        } catch (e: kotlinx.coroutines.TimeoutCancellationException) {
            throw IOException("$what timed out", e)
        }
    }

    // ------------------------------------------------------------------
    // Proto encode helpers (duplicated from GameDataDownloader, file-private there)
    // ------------------------------------------------------------------

    private class ByteArrayOutputStream {
        private val data = mutableListOf<Byte>()
        fun write(b: ByteArray) { data.addAll(b.toList()) }
        fun write(b: Byte) { data.add(b) }
        val size get() = data.size
        fun toByteArray(): ByteArray = data.toByteArray()
    }

    private class ProtoReader(val data: ByteArray) {
        var pos = 0
        val remaining get() = data.size - pos

        fun readVarint(): Int {
            var result = 0
            var shift = 0
            while (pos < data.size) {
                val b = data[pos++].toInt() and 0xFF
                result = result or ((b and 0x7F) shl shift)
                if (b and 0x80 == 0) return result
                shift += 7
            }
            throw Exception("Truncated varint")
        }

        fun readLongVarint(): Long {
            var result = 0L
            var shift = 0
            while (pos < data.size) {
                val b = data[pos++].toInt() and 0xFF
                result = result or ((b and 0x7F).toLong() shl shift)
                if (b and 0x80 == 0) return result
                shift += 7
            }
            throw Exception("Truncated varint")
        }

        fun readFixed32(): Int {
            val result = (data[pos].toInt() and 0xFF) or
                ((data[pos + 1].toInt() and 0xFF) shl 8) or
                ((data[pos + 2].toInt() and 0xFF) shl 16) or
                ((data[pos + 3].toInt() and 0xFF) shl 24)
            pos += 4
            return result
        }

        fun readLongLE(): Long {
            val result = (data[pos].toLong() and 0xFF) or
                ((data[pos + 1].toLong() and 0xFF) shl 8) or
                ((data[pos + 2].toLong() and 0xFF) shl 16) or
                ((data[pos + 3].toLong() and 0xFF) shl 24) or
                ((data[pos + 4].toLong() and 0xFF) shl 32) or
                ((data[pos + 5].toLong() and 0xFF) shl 40) or
                ((data[pos + 6].toLong() and 0xFF) shl 48) or
                ((data[pos + 7].toLong() and 0xFF) shl 56)
            pos += 8
            return result
        }

        fun readBytes(len: Int): ByteArray {
            val result = data.copyOfRange(pos, pos + len)
            pos += len
            return result
        }

        fun skipField(tag: Int) {
            when (tag and 0x7) {
                0 -> readVarint()
                1 -> pos += 8
                2 -> { val len = readVarint(); pos += len }
                3, 4 -> { }
                5 -> pos += 4
                else -> pos += 1
            }
        }

        fun skipFieldAtTag() {
            if (pos >= data.size) return
            val tag = readVarint()
            skipField(tag)
        }
    }

    private object Proto {
        fun packVarint(value: Int): ByteArray {
            val bos = ByteArrayOutputStream()
            var v = value
            while (v and -0x80 != 0) {
                bos.write(((v and 0x7F) or 0x80).toByte())
                v = v ushr 7
            }
            bos.write((v and 0x7F).toByte())
            return bos.toByteArray()
        }

        fun packInt32(v: Int) = byteArrayOf(
            (v and 0xFF).toByte(), ((v shr 8) and 0xFF).toByte(),
            ((v shr 16) and 0xFF).toByte(), ((v shr 24) and 0xFF).toByte()
        )

        fun packLongVarint(value: Long): ByteArray {
            val bos = ByteArrayOutputStream()
            var v = value
            while (v and -0x80L != 0L) {
                bos.write(((v and 0x7F) or 0x80).toByte())
                v = v ushr 7
            }
            bos.write((v and 0x7F).toByte())
            return bos.toByteArray()
        }

        fun packInt64(v: Long): ByteArray = byteArrayOf(
            (v and 0xFF).toByte(),
            ((v shr 8) and 0xFF).toByte(),
            ((v shr 16) and 0xFF).toByte(),
            ((v shr 24) and 0xFF).toByte(),
            ((v shr 32) and 0xFF).toByte(),
            ((v shr 40) and 0xFF).toByte(),
            ((v shr 48) and 0xFF).toByte(),
            ((v shr 56) and 0xFF).toByte()
        )

        fun readInt32LE(data: ByteArray, offset: Int): Int {
            return (data[offset].toInt() and 0xFF) or
                ((data[offset + 1].toInt() and 0xFF) shl 8) or
                ((data[offset + 2].toInt() and 0xFF) shl 16) or
                ((data[offset + 3].toInt() and 0xFF) shl 24)
        }
    }

    // ------------------------------------------------------------------
    // Builders (same layout as GameDataDownloader)
    // ------------------------------------------------------------------

    private fun buildEncryptResponse(encryptedKey: ByteArray, keyCrc: Int): ByteArray {
        val msgHdr = ByteArrayOutputStream()
        msgHdr.write(Proto.packInt32(1304))
        msgHdr.write(Proto.packInt64(-1L))
        msgHdr.write(Proto.packInt64(-1L))
        val hdrBytes = msgHdr.toByteArray()

        val body = ByteArrayOutputStream()
        body.write(Proto.packInt32(1))
        body.write(Proto.packInt32(encryptedKey.size))
        val bodyBytes = body.toByteArray()

        val payload = ByteArrayOutputStream()
        payload.write(encryptedKey)
        payload.write(Proto.packInt32(keyCrc))
        payload.write(Proto.packInt32(0))
        val payloadBytes = payload.toByteArray()

        val fos = ByteArrayOutputStream()
        fos.write(hdrBytes)
        fos.write(bodyBytes)
        fos.write(payloadBytes)
        return fos.toByteArray()
    }

    private fun buildClientHello(): ByteArray {
        val buf = ByteArrayOutputStream()
        buf.write(Proto.packVarint(1 shl 3 or 0))
        buf.write(Proto.packVarint(65581))
        return buf.toByteArray()
    }

    private fun buildProtoHeader(steamId: Long, sessionId: Int, jobidSource: Long? = null): ByteArray {
        val buf = ByteArrayOutputStream()
        buf.write(Proto.packVarint(1 shl 3 or 1)); buf.write(Proto.packInt64(steamId))
        buf.write(Proto.packVarint(2 shl 3 or 0)); buf.write(Proto.packVarint(sessionId))
        if (jobidSource != null) {
            buf.write(Proto.packVarint(10 shl 3 or 1)); buf.write(Proto.packInt64(jobidSource))
        }
        return buf.toByteArray()
    }

    // Non-authed ServiceMethod header: steamid/sessionid 0, jobid_source, target_job_name.
    private fun buildUnifiedHeader(serviceMethod: String, jobidSource: Long): ByteArray {
        val buf = ByteArrayOutputStream()
        buf.write(Proto.packVarint(1 shl 3 or 1)); buf.write(Proto.packInt64(0L))
        buf.write(Proto.packVarint(2 shl 3 or 0)); buf.write(Proto.packVarint(0))
        buf.write(Proto.packVarint(10 shl 3 or 1)); buf.write(Proto.packInt64(jobidSource))
        val name = serviceMethod.toByteArray(Charsets.UTF_8)
        buf.write(Proto.packVarint(12 shl 3 or 2)); buf.write(Proto.packVarint(name.size)); buf.write(name)
        return buf.toByteArray()
    }
}
