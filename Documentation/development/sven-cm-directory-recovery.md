# Steam TCP CM directory recovery

Follow-up (2026-12-16): the next supplied log reaches CM authentication but
receives ServiceUnavailable (20). Account-logon failover and authenticated
endpoint promotion are documented in `sven-cm-logon-recovery.md`; the original
directory-only observations below remain historical.

## Observed failure (2026-12-13)

xash_logs.txt reports `Steam Directory returned 0 TCP CM servers`, followed
by five-second connection timeouts to old fallback addresses and one
EHOSTUNREACH. Failure occurs before refresh-token authentication, so this log
does not justify removing credentials or changing Steam Guard handling.

The application's previous GetCMListForConnect request specified maxcount
only and accepted records of type netfilter. Live public API checks returned
only websockets records, including with cellid=0 alone. An explicit
cmtype=netfilter query returned TCP records in one check, but other checks
returned HTTP 500. These are observed responses, not a claim that the
directory always behaves this way in every region.

The official GetCMList/v1/?cellid=0 response returned 83 TCP endpoint strings.
Two returned endpoints accepted a TCP connection and sent the 52-byte Steam
ChannelEncryptRequest frame: length 44, VT01 framing, EMsg 1303. No account,
password, refresh token or logon packet was used for these probes.

## Change

Android and iOS explicitly request TCP/netfilter records with cellid=0 from
GetCMListForConnect. If it fails, returns malformed data or contains no usable
TCP records, they try the official GetCMList service and parse its endpoint
string list. WebSocket endpoints are not passed to the raw TCP transport.
Both lists validate ports and remove duplicates. The existing successful
30-minute cache remains; an older successful cache is retained as a fallback
if both directory services fail, without marking it fresh.

The Android data installer already shares SteamAuthManager's discovery, and
the iOS account service already shares the downloader's directory helper.
Thus both login and anonymous installation use the corrected discovery.
Existing manual selection, remembered-success priority, failed-endpoint
ordering, credentials, socket framing, encryption and Steam/P2P sessions are
unchanged. This is not a new WebSocket implementation and cannot guarantee
access when a network blocks all Steam TCP endpoints.

## Validation

Three targeted tests pass in 12.634 seconds. They check the two platforms'
explicit transport query and shared discovery wiring, and compile/execute the
actual Android discovery function under Kotlin/JVM with controlled HTTP/JSON
boundaries. Scenarios cover mixed transport records, endpoint casing, blank
fields, bad ports, duplicates, IPv6 brackets, HTTP 500, WebSocket-only replies,
malformed JSON, cache reuse, stale-cache fallback and closing HTTP resources.
The JSON boundary fixture is not a replacement for Android's JSON library or
an end-to-end account login. No full APK build or Xcode/iOS build was run here.
