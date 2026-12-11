# Spray cooldown and decal retention

## Native reference evidence

Inspected statically on 2026-12-11, without running the original engine:

- server.dll SHA-256
  f8be8b7ba8af2a5006127c3c36ced3717d94aec1120ef8b5678e28b23f0b07c0.
- hw.dll SHA-256
  e3c7f374b70845fb6f45c05906e4b5fe3dc9f394ab37bb653501d3b6a3282596.

The server cvar record at 0x104e2830 registers `decalfrequency` with default
string `30` (name 0x10413f04, value string 0x10413f14). The spray handler at
0x102050f0 reads that cvar through the engine callback. At 0x1020512c it
compares against the float -1 at 0x103eb238 and rejects values <= -1. At
0x10205149 it compares the player's next-spray deadline against global time
and rejects an early request. At 0x10205412 it adds the configured frequency
to current time and stores the new deadline at player +0xb38. These offsets
describe only the reference build, not portable C++ layouts.

Thus default accepted sprays have a 30-second cooldown; zero permits rapid
sprays. Sending impulse 201 repeatedly is not itself proof of a cooldown bug:
acceptance belongs to the server and can be changed by plugins/configuration.
The local SDK already defaults to 30 and checks the deadline, but lacks the
native <= -1 disable gate. That separate local-server difference is recorded,
not silently replaced by a client-side throttle while server work is paused.

The engine records at 0x01ee02ec and 0x01ee0300 register `r_decals=4096` and
`mp_decals=300`. At 0x01d2e515 the engine compares their values and lowers
r_decals when mp_decals is smaller. Registration at 0x01d56a63/0x01d56a6d
and the initialization immediately following also confirm these are active
records, not orphan strings. Our defaults and multiplayer clamp match.

The native decal allocator at 0x01d5b7b0 caps its pool at 0x1000 (4096).
At 0x01d5b800 it advances a circular cursor, wraps at the effective limit and
tests protected-entry flags. Older ordinary decals are therefore replaceable;
sprays are not guaranteed permanent. The intersect/create path at
0x01d5b4f1 also chooses a replacement after four qualifying overlaps. Our GL
renderer has its own projection/overlap calculation and threshold six;
complete geometric overlap parity is not claimed or changed here.

## Local behavior and correction

Blood, bullet marks and sprays share the surface-decal pool. A decal spanning
several surfaces can consume several entries. With the normal multiplayer
budget of 300, older sprays can disappear during heavy combat without a
packet error or a time-based spray lifetime. Surface overlap replacement,
map reset, explicit decal removal and customization changes are additional
local reasons for disappearance. This does not identify which happened in a
specific unrecorded session.

Both GL and software R_DecalRemoveAll incorrectly used the allocator's current
ring cursor as a population count. After wrapping, explicit cleanup skipped
valid entries above the cursor. They now scan the bounded full pool, matching
the existing clear-all strategy, and still preserve permanent decals. This
fix prevents incomplete cleanup; it is not presented as a reproduction or a
fix for ordinary budget-driven spray eviction. Pool budgets, cooldowns and
remote-server behavior are unchanged.

Actual unlink and cleanup methods from both renderers are exercised under
ASan/UBSan with a wrapped cursor, entries above that cursor, a zero cursor,
selective/all removal, invalid texture indices and permanent-entry retention.
Device/original-engine live comparison remains outstanding.

Validation: the three decal lifetime/lookup/cleanup regressions passed in
1.300 seconds, including cleanup extracted from each renderer. Both modified
GL and software translation units pass native C syntax checks; existing
header/compiler warnings remain. The full server suite was not rerun for
this renderer-only correction.
