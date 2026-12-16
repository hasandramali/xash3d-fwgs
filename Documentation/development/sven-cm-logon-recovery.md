# Steam CM sign-in recovery (2026-12-16)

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
"fix" result 20. No authentication bypass or WebSocket transport was added.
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
All five targeted tests pass in 32.748 seconds, including the actual Android
result-finalization method and a delayed reader that survives interruption
until after a replacement connection is established. git diff --check passes.
No real account login, full APK build, Xcode build or device test is claimed.
No server/client gameplay, server rewrite files or GitLab copy is changed by
this follow-up. Prior server changes in the working tree are preserved.
