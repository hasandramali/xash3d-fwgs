# Steam connection retries — 2026-12-07

## Observation and limits

The new engine.log and xash_logs.txt contain five attempts from the same
application session to join sbmesh at 109.176.229.158:27022.
The challenge stays unchanged, but each attempt generates a new sb_connect
request ID, ownership ticket and game-connect token. Android AuthList ACKs
include the corresponding CRC; the ownership result is also successful.
The AuthList ticket count rises from 1 to 5.

This recording contains no CM/broker connection failure, server acceptance
or explicit rejection. FastDL has not started yet. Disconnecting from another
remote server is not a prerequisite in this new recording. Therefore, neither
disconnect as the sole cause nor a Cloudflare/FastDL failure was established.

Confirmed client behavior: the ticket/CM record and cdkey are regenerated on
UDP connect retries. This might restart slow server-side validation, but without
a server log it cannot be claimed as the definite cause of this server's silence.

## Fix

- The last connect datagram prepared with a real Steam ticket is retained only
  for retransmission during the same connection attempt. Because it is not
  serialized again, the ticket, cdkey and userinfo remain identical.
- The cache is valid only for ca_connecting/GoldSrc, with matching address+port,
  challenge, server SteamID, secure flag, appid setting, gamefolder and userinfo.
  Its maximum lifetime is 60 seconds; it holds one 2048-byte datagram and fixed
  metadata. The fake/null-ticket path is not cached.
- Manual disconnect, even if already disconnected, ticket cancellation and
  broker transport loss zero the entire cache. A new connection cannot reuse
  another server's ticket.
- While a ticket is pending, a second CM job is not started for the same binding.
  Retries do not extend the existing 15-second watchdog deadline. Changes to
  challenge/address/SteamID/appid/secure start a new request. A failed send does
  not let the new request inherit the old deadline.
- Overflowed connect packets are neither sent nor cached; the wire-size limit
  was not increased. Existing connection retry counts and server policy
  were not changed.
- With cl_goldsrc_debug>=1, connectionless replies from the server being joined
  are also visible. No new per-frame spam was added to the default console.

The shared engine path applies to Android/iOS; launcher/auth message formats,
signed ownership ticket contents and license/VAC rules are unchanged.
No server-specific address/model/weapon mappings were added.

## Validation

scripts/tests/test_sven_steam_connect_retry.py runs the actual C cache/builder
and broker request/cancel bodies at controlled engine boundaries under
ASan/UBSan. It tests five byte-identical retransmissions, no new cdkey generation,
binding/timeout/lifecycle invalidation, overflow, fake tickets and slow
CM/pending-request scenarios. Disconnect and broker-loss call sites are also
checked in the source.

cl_main.c and cl_steam.c passed ARM64/Termux clang C syntax checks against their
actual headers. This is not an SDL-linked APK/iOS build or proof that a real
Steam server accepts the new build.
A live sbmesh connection test with the new build is required. If silence
continues, a cl_goldsrc_debug 1 recording will now also show connectionless
replies; a server log or packet capture may provide additional distinguishing
evidence.

## Successful recording and reconnect after force-stop

engine1.log shows first-attempt acceptance and completed signon on sbmesh with
the same 68366c9 build, in a new application session approximately six minutes
later. Ownership/AuthList acknowledgements were also successful in the failed
recording. Because FastDL does not start before acceptance, game-file caching
does not directly explain the accept/no-accept difference between these logs.
An old session may have expired during the wait; these two recordings alone
do not prove this. The successful recording does not yet include this patch
and therefore does not demonstrate its success.

Additional source comparison:

- steam-refs/goldsrc-reverse/engine/net_ws.cpp and
  steam-refs/ReHLDS_Sven/rehlds/engine/net_ws.cpp use clientport 27005.
- The corresponding sv_main.cpp SV_ConnectClient flow recognizes the same full
  remote address (IP+UDP port) as a reconnect. It invokes the old player's
  callback/Steam disconnect notification, then processes the new connection
  through standard authentication. The ReHLDS_FIXES branch also has relaxed
  matching for same-IP records older than 10 seconds; the port does not need
  to depend on that behavior.
- These are existing source references, not binary/live evidence that every
  custom Sven server uses the same reconnect policy.

Our clientport was 0, so restarting the process selected a different local
UDP port. The default was changed to 27005. Explicit -clientport, ip_clientport,
cl_nat and the ephemeral fallback when the port is occupied are preserved.
The shared engine path applies to Android/iOS; the app is not assumed to be
able to execute code during force-stop.

This does not delete an old player based on a claimed SteamID or bypass
authentication. If the external address is preserved, it makes the server's
existing reconnect policy easier to reach. If NAT assigns a different port,
the IP/network changes, another process holds 27005 or a custom server blocks
reconnects, the client cannot forcibly remove the old session's timeout.
Instant slot takeover is not guaranteed in these cases. No blind retry loop
was added for every ambiguous Steam validation rejection.

Broker transport loss also invalidates the pending request ID/deadline;
a pending job from the old TCP session is not inherited by the new broker.

The additional regression runs the actual NET_OpenIP body using POSIX UDP
sockets: the server observes the same source IP/port across three socket
close/open cycles; occupied-port fallback, cl_nat, explicit ports and port 0
are covered. This local socket test does not prove NAT/Steam server behavior
or graceful quit transmission during SIGKILL.

Final validation: three targeted tests passed in 3.795s, and all 206 Sven
regressions passed in 142.999s. The three changed C translation units passed
ARM64 clang syntax checks with actual headers, with XASH_ENGINE_TESTS both
disabled and enabled. A full APK/iOS link and device testing of sbmesh/force-stop
reconnect were not performed. resvenclient and the HLSDK server port were
not changed in this work.
