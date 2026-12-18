# Steam CM sign-in recovery (2026-12-16)

## Follow-up: disconnect before encryption

The newer capture at 12:46 reaches 162.254.197.39:27017, then reports
`stored refresh token login error: connection closed` without any encryption
or logon response. Directory fallback returned 15 TCP endpoints successfully.
This is earlier than the original result-20 failure below; it does not prove
why that endpoint closed the socket.

A passive probe in this environment reproduced zero-byte EOF from the logged
endpoint and two other directory endpoints. A fourth, 162.254.196.67:27017,
returned length 44, VT01 framing and EMsg 1303. These probes only received the
initial 12 header bytes: no auth material or encryption response was sent.
TCP reachability alone demonstrably does not establish CM readiness. This is
not proof that account authentication succeeds on that fourth endpoint, nor
a reason to hardcode its address in the application.

Two omissions in the preceding fix allowed this failure to escape recovery:
stored-token/key and credential callers still performed their first TCP and
handshake outside sendLogon's retry loop, and readExact threw a plain
Exception on EOF rather than a transport IOException. The previous fixture
also preconnected before entering recovery and did not test handshake EOF.

All Android account bootstrap paths now use the same recoverCM policy.
Logon callers no longer preconnect, while public connect, modern-login setup
and unified-request connection setup use recovery without promoting an
unauthenticated CM. Automatic reconnect retires the old transport and leaves
the replacement connection to the stored-login recovery path. EOF, missing
streams and zero-progress reads are transport errors; framing/crypto checks
are not weakened. readExact captures one stream for the whole read, avoiding
cross-connection reads if the shared input reference changes. Recovery logs
identify connect/handshake/logon stage and endpoint without credentials.

On iOS, failed-handshake clients are recovered from the current client handle
before it is cleared, marked bad and added to the exclusion set. The initial
modern-login bootstrap also has bounded recovery. Token login calls the
single-attempt bootstrap internally, avoiding nested four-by-four retries.
Generation checks prevent cancelled attempts from retiring a new login.

New regressions execute the actual Android public stored-refresh-token and
connect entry points, not just the inner loop. They cover empty/partial first
handshake reads, connection reset, all four handshakes failing, cancellation,
normal reads, missing input and a zero-progress stream. A source guard checks
that the handshake/reader startup cannot acquire another bypassing caller.
Android's RSA/encryption boundary is controlled, not independently emulated.
The stored-login fixture also checks three consecutive early EOFs followed
by success at the fourth CM, with only one credential-bearing logon sent.
All six targeted CM tests pass in 34.960 seconds after this follow-up;
git diff --check passes. The live probe above only verifies initial transport
behavior. Full APK/Xcode builds and real account login remain untested here.

## Evidence and root cause

The supplied xash_logs.txt connects to ext1-sea1.steamserver.net:27017,
successfully negotiates channel encryption, then receives ClientLogOnResponse
(751) with body `0814C00100C80100`: field 1 is result 20. The peer resets the
connection afterward. This is not a DNS failure, a rejected password, an
invalid refresh token, or evidence that the protocol version must change.

The local JavaSteam CMClient handles ServiceUnavailable and TryAnotherCM by
marking the current CM bad. The same behavior is visible in the upstream
[SteamKit CMClient](https://github.com/SteamRE/SteamKit/blob/master/SteamKit2/SteamKit2/Steam/CMClient.cs).
The [EResult definition](https://github.com/SteamRE/SteamKit/blob/master/Resources/SteamLanguage/eresult.steamd)
assigns these results 20 and 48 respectively.

Previously, Android treated a successful TCP connect as a successful CM:
it immediately remembered the endpoint and cleared its failure marker.
Stored-token login then returned "Refresh token rejected (20)" without trying
another CM. The iOS token path likewise described every non-success result as
a rejected saved session. A reachable but temporarily unusable CM could thus
remain sticky across launches even though directory discovery worked.

## Implementation

- Android's common sendLogon path now retries only transient CM results
  20/48 and transport IO failures, at most four sign-in attempts. It tracks
  attempted endpoints so a failed logon is not sent to the same CM repeatedly.
  Password/Guard/account/rate-limit rejections are not retried across mirrors.
- Successful authentication, not TCP connection alone, promotes the last
  working CM and clears its failure marker. A recently failing endpoint is
  demoted for six hours; the fixed UI Default label is not changed. Explicit
  user preference remains first when healthy, followed by last authenticated
  success before the default fallback. Clock rollback does not pin failures.
- Recovery uses a 120-second elapsed-time budget, checked between operations,
  at most 30 seconds per logon response and 0.5/1/1.5-second backoff. The final
  retry invalidates the directory cache once. DNS/directory/TCP operations have
  their existing timeouts, so this is not a strict whole-operation deadline.
- iOS token login has the equivalent exclusions, retry classification, budget,
  backoff and cache refresh. Its authenticated-endpoint preference is separate
  from the downloader's last TCP endpoint. Both platforms retain credentials
  on temporary service failures and show a temporary-unavailability message
  rather than asking users to replace valid credentials.
- Android detaches old readers before closing their sockets and checks reader
  identity before packet dispatch. Reader teardown, replacement publication
  and disconnect share a lifecycle monitor, preventing an old finalizer from
  clearing a replacement session. The response future and reader reference
  have cross-thread visibility. iOS serializes receive/teardown/replacement
  through a recursive lifecycle mutex and checks the concrete CM client.

No Steam endpoints, keys, account tokens or protocol versions were changed to
"fix" result 20. At that stage no authentication bypass or WebSocket transport was added.
Anonymous downloader logon does not gain this account-token retry loop; it
continues to share directory discovery and endpoint failure ordering. General
Steam outages and networks blocking every supported TCP endpoint cannot be
repaired by switching mirrors, and recovery is intentionally bounded.

## Validation

Run `python -m unittest discover -s scripts/tests -p 'test_sven_cm_*.py' -v`.
The JVM fixture compiles and executes the actual Android endpoint selector,
ordering/health methods, recovery loop, reader and disconnect methods with
controlled sockets, preferences, clock and logon responses. It checks 20/48,
connection reset, same-token reuse, persistent promotion on a fresh instance,
no retries for credential/Guard/rate-limit rejection, four-attempt exhaustion,
budget exhaustion, cancellation, directory refresh, exclusion before the
12-endpoint cap, duplicate endpoint suppression, clock rollback and delayed
old-reader packets arriving after replacement. Existing discovery tests still
cover malformed/empty responses and official directory fallback.

The iOS checks are source-boundary checks, not execution of its account flow.
The original result-20 run passed all five targeted tests in 32.748 seconds, including the actual Android
result-finalization method and a delayed reader that survives interruption
until after a replacement connection is established. git diff --check passes.
No real account login, full APK build, Xcode build or device test is claimed.
No server/client gameplay, server rewrite files or GitLab copy is changed by
this follow-up. Prior server changes in the working tree are preserved.

## 2026-12-16: Android secure WebSocket transport

The newer `xash_logs.txt` proves TCP endpoint rotation and encrypted channel
initialization work, but three CMs return `ServiceUnavailable` (20) to account
logon. One additional peer closes during the handshake. Increasing TCP retries
alone does not establish a remedy. The log does not establish an expired token
or a global Steam outage either.
The user also reports that signing out and performing a fresh login produces
`Steam connection interrupted`; this is not limited to stored-session reuse.

Updated local JavaSteam reference: commit `563d415`. Relevant changes include
`6dcf63a` and `36fa208`; inspect `WebSocketConnection.kt`,
`IConnectionFactory.java`, `SteamUser.kt` and `CMClient.java`. Its default factory
prefers a secure WebSocket CM. This path uses TLS plus binary Steam PDUs at
`/cmsocket/`, without the TCP `VT01` prefix or RSA/AES channel envelope.
JavaSteam disables periodic WebSocket pings because CMs do not answer them;
application-level Steam heartbeats remain necessary.

Android now supports this same transport boundary using pinned OkHttp 4.12.0
and its normal platform certificate/hostname verification. No Steam TLS key,
custom trust policy, authentication bypass or hardcoded WebSocket mirror is
introduced. HTTPS-to-HTTP redirects are disallowed. Discovery requests the
official `cmtype=websockets` directory, caches valid results for 30 minutes,
and promotes the last **authenticated** WSS endpoint separately from TCP.
WSS is preferred even with an older saved TCP mirror preference; the manual
TCP selection remains honored when falling back to TCP. Logon 20/48 or
transport failure switches transport preference within the existing bounded
four-attempt recovery. Credentials are preserved.

Each WSS instance owns its callback state and teardown. Incoming queue limits
are 64 messages, 4 MB total and 1 MB per message. Overflow closes the session
rather than discarding arbitrary PDUs. Closing wakes blocked reads and cancels
the underlying connection. There is no periodic WS ping worker. The actual
route's local socket address remains available to the existing auth-ticket
construction, rather than substituting a CM server's address. The common PDU
parser also rejects negative protobuf header lengths and truncated binary
headers. Two pre-existing EResult constants were corrected against Steam's
enumeration: DuplicateRequest=29 and InvalidLoginAuthCode=65.

Validation extends the actual-method JVM fixtures to execute WSS/TCP failover,
manual preference, authentication-only promotion, directory filtering/cache
and stale-reader protection. `test_sven_cm_websocket.py` compiles the actual
transport plus actual manager framing methods, testing raw binary frames,
TCP framing, malformed headers, queue limits, failure wakeups and late callbacks.
Set `SVEN_OKHTTP_TEST_CLASSPATH` to the OkHttp 4.12.0 and Okio JVM 3.6.0 jars
to run this optional library-backed test. The tests never download dependencies
or transmit account credentials.
The seven targeted CM tests pass with the library-backed transport test enabled.

A separate opt-in anonymous probe uses the actual transport against dynamic
official directory endpoints. Anonymous logon succeeded over verified TLS on
two CMs, with the connected socket's local IPv4 available to ticket construction.
This verifies the new wire path, **not** the user's refresh token or broker
authorization. A full APK build, real account sign-in and device reconnect
remain to be tested. At that Android-only stage the iOS transport remained TCP;
the follow-up below adds its WSS path. No server/client gameplay change is claimed.

## iOS WSS follow-up

`SteamCMWebSocket.inc` uses the iOS 13+ system `NSURLSessionWebSocketTask`.
The existing deployment target is already iOS 13. Certificate and hostname
verification remain with the system; redirects are rejected, and there is no
custom trust callback or automatic WebSocket ping loop. The open/send deadline
is eight seconds. Receive waits respect the existing CM request deadline and
are woken when the connection closes. Binary PDUs remain unwrapped, and TLS
replaces the legacy RSA/AES envelope on this transport only.

The shared CM client used by login and the anonymous downloader prefers WSS,
then falls back to TCP. The directory cache is separate per transport and is
invalidated for both during bounded recovery. Account logon 20/48 and transport
failure switch preference for the next attempt; the retiring client's transport
is kept identifiable even after reader teardown. An authenticated WSS endpoint
is stored separately, never as a TCP mirror. Existing manually selected TCP
mirrors still apply to the TCP fallback. The broker and P2P payload logic are
unchanged. Since URLSession does not expose a BSD descriptor, logon obtains a
non-loopback local IPv4 from active interfaces when no TCP descriptor exists;
this is an interface fallback, not proof of the exact route on a VPN.

Native receive limits match Android: a maximum 1 MB frame, 64 queued messages
and 4 MB queued bytes. Overflows terminate the connection, clear queued data
and wake readers. A separate serial URLSession delegate queue handles network
callbacks without blocking the main UI. Closing also cancels/invalidate the
session to break delegate ownership; late callbacks cannot reopen a closed
transport. Guard result mappings now match Android (29/65).

The targeted suite reports eight passing tests and one skipped native Apple
test on Termux. iOS checks in that run are source-boundary checks, not a native
build. `test_native_ios_queue_and_callbacks` compiles the actual transport
against Foundation on macOS and exercises controlled binary callbacks, bounded
queues, close wakeups and late opens. It is intentionally skipped without
Apple Foundation. A full Xcode build, iOS account sign-in, anonymous install,
broker ticket and background/reconnect device tests remain required.
