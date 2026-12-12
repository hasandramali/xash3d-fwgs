# Sven network limits and snapshot storage

## Reference observations

These addresses refer to the local `steam-refs/sven/hw.dll` reference build,
not every Sven release. They are virtual addresses, not file offsets.

| Observation | Reference |
| --- | --- |
| Packet entity output is capped at 1024 states | `0x1d21e90` and `0x1d21f7b` compare against `0x400` |
| Temporary entity pool has 2048 entries | Allocator overflow paths at `0x1d38db0` and `0x1d38e40` use `0x800` |
| `rate` default is 50000 | Cvar structure at `0x1edf214` |
| `cl_updaterate` default is 60 | Cvar structure at `0x1edf228` |
| `cl_cmdrate` default is 200 | Cvar structure at `0x1edf14c` |
| Legacy `-heapsize` uses kilobytes without a suffix | Conversion at `0x1dbc4fb`; subsequent heap-size check against 512 MiB at `0x1dbc51f` |

## Snapshot storage

The engine previously reserved 256 states per history slot. With 64 slots,
that retains only about 16 complete 1000-entity snapshots. Delta validation
also reserved only 256 output states, allowing a larger output snapshot to
overwrite its own source snapshot while decoding.

For Sven, history capacity now grows from 256 through 512 to 1024 states per
slot when needed. Growth remaps retained states by their absolute indices
and invalidates snapshots whose data had already been overwritten. Validation
reserves the declared output count. The decoder checks that count before
appending states and rejects snapshots whose decoded count does not match.

At 340 bytes per state, a 64-slot history uses approximately 5.31 MiB initially
and 21.25 MiB at maximum capacity, excluding allocator metadata. During the
largest growth step, both allocations temporarily occupy about 31.88 MiB.
Capacity is not repeatedly grown and shrunk during normal snapshot processing.

Model index zero and nonsolid state do not establish packet corruption.
Active-play entities with those properties remain in snapshot history rather
than being discarded or triggering an automatic reconnect. The independent
signon baseline checks remain enabled.

## Limits that should not be blindly doubled

Entity/model/sound index widths and delta sequence widths are wire protocol
properties. Movement structures such as `playermove_t` also share an ABI with
the client library. Increasing those constants locally is not a connection
optimization and can break compatibility.

Increasing temporary entity capacity above the reference's 2048 entries can
increase collision, update and rendering work. It does not guarantee lower
latency. Socket buffers already request 512 KiB in each direction; the OS may
cap the granted capacity. Incoming packets are drained in a receive loop.

This engine's memory pools allocate dynamically through `Q_malloc`; they are
not the reference engine's fixed startup heap. Adding a legacy `-heapsize`
reservation would not make the snapshot history or network transport faster.

The reference rate defaults above are comparison data, not forced settings.
Existing user settings and server rate restrictions remain untouched. Actual
latency still depends on server load, rendering time, packet loss, bandwidth
and the network route; these changes do not establish lower latency than the
original Sven client.

## Validation

### December 10, 2026: sbmesh latency investigation

The supplied December 9 log connects directly to `109.176.229.158:27022`,
not through Steam P2P. Its recorded `status` response on lost-world reports
89 ms and 0 percent loss for the local player. The later xenwalk session has
no comparable ping sample; the reported approximately 200 ms interval is not
captured. FastDL connection time and duplicate split fragments alone do not
establish gameplay RTT or its cause.

The reference `hw.dll` SHA-256 is
`e3c7f374b70845fb6f45c05906e4b5fe3dc9f394ab37bb653501d3b6a3282596`.
Reading the PE cvar name/default pointers at the addresses above confirms
`rate=50000`, `cl_updaterate=60`, and `cl_cmdrate=200`. These are defaults,
not measured effective rates on this server. Our log reports `rate=25000`.
No defaults or saved settings were changed on the basis of this comparison.

One local inconsistency was fixed: connection setup applied `rate` to the
outgoing netchannel only once. Changing it while connected updated userinfo
but left the outgoing bandwidth limiter at the old value until reconnect.
The active command path now reapplies the same existing MIN_RATE/MAX_RATE
clamp before sending. It does not reset sequence numbers, reliable state or
the existing bandwidth deadline, bypass choke, or send extra packets.
This is not evidence that the reported 200 ms latency has been resolved.

A follow-up disassembly found a separate pacing mismatch. In the same
reference `hw.dll`, `0x1d270a6` loads `cl_cmdrate.value` from `0x1edf158`;
`0x1d270b9..0x1d270d4` computes `realtime + 1 / cl_cmdrate` and stores the
next command deadline. Our previous expression used the greater of cmdrate
and FPS, allowing high-FPS clients to exceed the configured packet rate.
It now uses the reference deadline expression after the existing 10..250
cmdrate clamp. Existing held-back command accumulation, bandwidth checks,
backup commands and signon ACKs are unchanged. Sending remains frame-bound:
this does not create 200 packets per second at 60 FPS or a catch-up burst.
The focused test exercises six cmdrates at seven framerates from 15 to 999.
Lower packet overhead is expected when FPS exceeds cmdrate; an improvement
in this server's actual ping has not been measured. The old source comment
claiming the FPS override matched the original was unsupported and removed.

`test_sven_network_rate.py` compiles the actual packet-entry code under
AddressSanitizer/UndefinedBehaviorSanitizer and checks live increases,
decreases, bounds, channel-state preservation, demo/disconnected guards,
and the pre-signon ACK path for both protocols. A device comparison still
needs same-server, same-time `status` and `net_graph 3` observations; server
choke, rendering stalls and network RTT must not be conflated.

Temporary harnesses using the actual snapshot functions and network bit reader
exercise history growth and wraparound, preservation of retained states,
non-resurrection of overwritten snapshots, output reservations, 16-bit delta
sequence wraparound, the 63/64-frame age boundary, 1000-entity full/delta
snapshots, models without geometry, signon baseline rejection, and malformed
or truncated entity counts. These checks run with UndefinedBehaviorSanitizer.
They do not replace an Android/iOS crowded-server performance test.

## Concurrent voice review (2026-12-12)

There is no engine.log in the current workspace for the new four/five-speaker
ping report. A source review cannot attribute that incident to the device,
Wi-Fi, the server or its route. In particular CPU-induced frame stalls,
server choke and physical network latency must not be reported as one cause.

The original hw.dll rate cvar record at 0x01edf214 was rechecked: name pointer
0x01e66db0, default string pointer 0x01e66db8, value `50000`, flags 2.
SHA-256 e3c7f374b70845fb6f45c05906e4b5fe3dc9f394ab37bb653501d3b6a3282596.
The project default remains 25000 bytes/second at the user's request; the
brief change to 50000 was reverted. Original-engine defaults are comparison
data, not proof that a higher rate improves this connection. Existing archived
settings and server rate caps are not overridden.
Command/update frequencies and sound quality are unchanged.

The local ReHLDS_Sven reference (not an original-source guarantee) shows
SV_ParseVoiceData appending relayed voice to each recipient's unreliable
datagram. SV_SendClientDatagram combines that with client/entity updates;
Netchan_Transmit advances cleartime by total bytes divided by channel rate.
Several speakers can therefore compete with world updates for the same
budget. A low rate is a plausible contributor, not proof of the reported
incident or a guarantee of lower RTT after raising it. Dropping decoded audio
locally cannot recover bandwidth already used on the server-to-client link.
Prioritizing world updates over relayed voice requires server-side scheduling;
this client change neither implements nor guarantees that policy.

Voice_ProcessGSData has bounded input/frame/sample processing and reuses a
per-speaker Opus decoder initialized outside the normal receive path. Decoded
audio uses a shared scratch buffer and bounded raw-channel rings. No obvious
per-packet decoder creation or unbounded allocation was found in that path.
This is not a measured performance result; no codec, buffering or scheduling
changes are justified by the missing incident capture.

Four network-rate tests pass, including the pinned native cvar record,
registration flags, command pacing and actual runtime packet-entry behavior.
The modified client translation unit passes native syntax checking with
existing unrelated warnings. No full engine/mobile build or live five-speaker
comparison was performed. For such a comparison capture `net_graph 3` and FPS
under the same conditions before/after `rate 50000`; `voice_enable 0` can help
isolate local decode/mix cost, but does not guarantee the server stops sending
voice bytes. Its result is not a bandwidth-free control case.
