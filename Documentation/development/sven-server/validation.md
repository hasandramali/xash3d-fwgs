# Server rewrite validation

Historical per-slice run logs have been condensed. Tests and their fixtures
remain the executable record; the snapshot retains pinned static evidence.
Passing a build or extracted-method test is not a live compatibility result.

## F136 — shared timer dispatch and real owner timebase

The bounded manifest now covers 19 targets; the final repeat reports 19 cache
hits and no failed target. Both native snapshot paths execute the actual shock
writer. The five shock prediction tests pass in 0.325 seconds, covering paired
writer/readback, native UseDecrement, both common snapshots, both custom timer
hooks and both PostThink arithmetic slices invoking the actual custom hook.
The latter checks only the bounded timer block, not all original PostThink.

The paired holster/area group passes two tests in 0.221 seconds after removing
the clock replacement from holster. The actual portable holster uses the
actual UTIL_WeaponTimeBase function in CLIENT_WEAPONS=0/1 builds and passes
map times 0/100/86400 under ASan/UBSan (one test, 14.361 seconds). This catches
the previous map-time-sized owner attack lock; staged weapon timers still use
their existing absolute representation pending complete migration.

The new timer group passes two tests in 4.661 seconds under ASan/UBSan and both
CLIENT_WEAPONS builds: common floors, idle/fuser1 sentinels, a custom override,
invalid elapsed/timer values, callback deletion at getter/decrement/custom
boundaries, owner/item/next identity, recursion, mutation, cycles, duplicate
visits, aliases and bounded capacity. The actual PostThink callsite fragment
is also executed with owner deletion before the remaining owner-timer write.
The initial fixture compile lacked GET_PRIVATE; its missing mock macro was
added rather than changing the production EHANDLE implementation.

Android ARM64 server links with the new source/header contract (47.926 seconds
initial rebuild; final timer-source rebuild 0.927 seconds). The existing
non-VGUI ARM64 client profile also links in 16.009 seconds. No warning or
configure check was disabled. Factory activation, ARMv7/iOS and live gameplay
remain unvalidated; GitLab and client prediction behavior were not modified.
Final full run: all 232 server regressions pass in 215.524 seconds using
`python -m unittest discover -s scripts/tests -p 'test_sven_server_*.py' -v`.
The regenerated inventory matches the checked-in JSON and both repositories
pass git diff --check. No complete-shockrifle or whole-server compatibility
claim follows from these automated checks.

## F135 — manual caller, named-drop policy and snapshot evidence

Run the bounded tool as in F134; the manifest now selects 13 functions.
New focused groups are `test_sven_server_drop_policy.py` and
`test_sven_server_shock_prediction_native.py` under scripts/tests. The former
passes two tests in 0.690 seconds: paired native policy cases and actual
portable policy under ASan/UBSan. The latter passes two native tests in 0.146
seconds: paired raw snapshot/readback boundaries and integrated Windows
GetWeaponData invoking the real shock writer. An initial test metadata offset
was corrected from +0x2c to the verified +0x30; no game code was changed to
accommodate the fixture.

After adding paired execution of the actual UseDecrement entries (both
return true), the two prediction tests pass again in 0.183 seconds. The
latest inventory and actual ammo-writer foundation group passes all four
tests in 12.469 seconds. The final repeated reverse batch reports 13 cache
hits and no failed target; this is tool reuse, not runtime equivalence.

The shock world group passes six tests in 0.857 seconds, including the new
actual caller-to-conversion paths on both binaries, primed state, allocation
failure and unchanged reserve arrays. The integrated portable Uzi/drop group
passes three tests in 8.976 seconds under both timer models, covering policy
gating, cvar-callback owner deletion and recursive drop alongside prior cases.
Native engine callbacks remain controlled. Factories, client predictor,
strip/death logic, timer interpretation and the GitLab copy are unchanged.

The Android ARM64 server links using the existing isolated Waf profile in
4.125 seconds. No ARMv7, iOS or live gameplay run was performed.

The first broad run executed 226 tests in 199.776 seconds and found one
tool-test race: after process-group SIGKILL and parent reaping, /proc can
briefly still show the child's pre-termination state. The test now allows at
most one second for disappearance or Z/X state, still rejecting a surviving
descendant. Runtime termination code was not weakened. The four tool tests
pass after this correction (0.763 seconds); the full suite is rerun below.

Final full run: all 226 server regressions pass in 205.285 seconds using
`python -m unittest discover -s scripts/tests -p 'test_sven_server_*.py' -v`.
The regenerated inventory matches the checked-in JSON; both repositories pass
git diff --check. This closes the automated checks for this slice, not the
remaining prediction, save/load, factory activation or live compatibility work.

## F134 — cached reverse and standalone shockrifle commit

Run the bounded development analysis with a local matching plugin runtime:

```sh
python scripts/sven_server_reverse.py --runtime "$SVEN_RZ_GHIDRA_RUNTIME"
python -m unittest discover -s scripts/tests -p 'test_sven_server_reverse.py' -v
python -m unittest discover -s scripts/tests -p 'test_sven_server_shock_drop.py' -v
python -m unittest discover -s scripts/tests -p 'test_sven_server_shock_world_native.py' -v
```

The runtime contains `core_ghidra.so` and `rz_ghidra_sleigh/`; alternatively
`--disassembly-only` requires only LLVM. Cache is ignored and can be rebuilt.
The initial batch produced three Windows pseudocode outputs in one process
and three independent Linux disassemblies; repeating it reported six cache
hits. Four tool tests cover hash corruption, malformed/missing cache data,
explicit bounds/names, bounded output, timeout and descendant termination.

Two new paired native-body tests validate owner-handle gating, finalizer
dispatch despite owner-detach rejection, callback clearing and the 0.1-second
removal deadline. The actual portable weapon is compiled under ASan/UBSan.
The drop group passes four tests, including normal/primed commit, allocation
and detach rejection, replacement IDs, reinsertion, recursive drop/attack,
weapon/owner deletion, child serial reuse and UpdateOnRemove cancellation.
Preparation and independently computed native throw directions remain covered.
Those focused drop tests passed in 23.177 seconds before the final no-double-
cleanup guard; the broader run below rechecks the final source.

The Android ARM64 server build uses the existing isolated profile:
`WAFLOCK=.lock-waf_sven_server python ./waf build -j2` from the SDK directory.
The first attempt found a missing gamerules declaration in the new translation
unit; adding the existing gamerules header resolved it. No configure check or
warning was suppressed. Full native caller, live spawn/drop/strip/save-load,
ARMv7 and iOS are not validated; neither shock-family factory is enabled.

Final validation: all 221 server regressions passed in 197.379 seconds using
`python -m unittest discover -s scripts/tests -p 'test_sven_server_*.py' -v`.
The final ARM64 server build linked in 2.787 seconds. After the last cache
validation guard, the four tool tests passed again in 0.759 seconds and the
real six-target repeat reported six cache hits. Regenerated reference inventory
matches the checked-in JSON semantically. These are server/tool checks, not
live gameplay or a complete client/platform compatibility certification.

## F133 — standalone manual-drop dispatch

Run `python -m unittest discover -s scripts/tests -p
'test_sven_server_uzi_weapon.py' -v` on one shell line. The extraction uses the
actual new base enum/default method and actual DropPlayerItem, plus actual
EHANDLE and box methods. ASan/UBSan executes both timer models for terminal
success/failure, unhandled box fallback, recursive drop, callback deletion of
owner/weapon and mutations of inventory link, owner, ID and serial. Rules and
weaponstay rejection do not call the hook. Handled results allocate no box,
switch no weapon and leave reserve ammo to the handler. Existing Uzi cases
exercise unchanged single/dual packing and failure paths in the same run.

A source boundary test verifies the hook is server-only and neither strip nor
the destruction-oriented Drop calls it. This does not execute the full strip
lifecycle or a native manual-command caller. No shockrifle override or live
conversion is claimed: create/detach/commit remains the next slice.

The focused group passes all three tests in 13.697 seconds. Android ARM64 Waf
server and non-VGUI client builds link successfully in 81.831 and 40.154 seconds
respectively, with pre-existing warnings. Regenerated inventory matches after
four player.cpp registration source-line shifts; entity counts are unchanged.
Live gameplay, complete strip/death lifecycle, ARMv7 and iOS remain untested.
All 214 server-only regressions pass in 257.092 seconds. Both repositories
pass git diff --check; the unrelated client touch-offset test was not changed
or included in this server-only run.

## F132 — staged living-drop preparation

Three new test_sven_server_shock_drop tests check registration boundaries,
actual preparation under ASan/UBSan and twelve portable velocity comparisons
against the pinned native direction helpers. The native world test also now
executes pitch/yaw helpers for six triples in both binaries; ELF sincosf is a
controlled math-library boundary and Windows fsincos instructions execute in
Unicorn. Portable AngleVectors is controlled by the engine-math fixture.

Preparation checks include pre-Spawn origin/owner/yaw/spawnflag, post-Spawn
velocity, touch clearing, activity and primed state, unchanged weapon/ammo/HUD
and no global basis mutation. Entity creation failure and invalid inputs do
not consume ownership. Weapon deletion is injected during allocation, typed
construction, Spawn, direction and activity boundaries. Other scenarios
cover owner serial changes, lost owner binding, Holster/removal cancellation,
nonfinite callback values, child deletion/reuse, map change and recursive
drop/primary/secondary attempts. They verify pending-child cleanup and that
reused slots are not removed.

The test GetClassPtr/Spawn/activity boundaries use a minimal typed creature;
this harness does not run the real AI/model/physics. The real shockroach has
separate existing sanitizer/native tests. Neither factory is registered.
No inventory detach or generic Drop policy is enabled by these tests, and
no native allocation-failure detach parity or original save/load is claimed.

Initial checks: three preparation tests passed in 14.201 seconds; four
shockrifle tests passed in 22.555 seconds. The ARM64 server linked successfully
in 3.665 seconds. The final server-only test discovery passed all 213 tests
in 184.843 seconds, including the explicit non-null Spawn touch callback
that must be cleared. Regenerated inventory JSON matches the snapshot.
The general client suite was not rerun; its unrelated touch-offset expectation
reported under F131 remains outside this server change.

## F131 — staged secondary entry, continuation and underwater integration

The entry oracle executes both pinned original functions for the existing
nine-case state/charge/FL_INWATER matrix and returns observations. A new
actual-class sanitizer test compares fourteen non-depleting records against
the portable state, remaining charge, weapon volume, clocks, ordered sounds,
muzzle/empty calls and trace counts. The arc's independent consume deadline
is held in the future and traces miss, isolating entry from damage/consumption
which is compared separately by F130. The four low-water records cross an
intercepted native depletion boundary and are not declared portable parity.

Additional actual-class scenarios cover startup without immediate arcs,
first/equal/future continuation clocks, five-charge cost on every FL_INWATER
invocation, combined primary twenty plus secondary five, low-charge removal
without an unsafe tail, missing muzzle resources and no repeated presentation
creation. Weapon deletion is injected during gun position, vector building,
startup sound, muzzle creation, trace and event callbacks. Cancellation tests
cover active-item/serial/map-generation changes, Holster during startup and
nonfinite callback clock values; reentrant attacks are rejected. Invalid
owner/ammo/event/state/clock/angle cases leave ammo and presentation alone.

The native generic empty virtual remains an explicit inherited/prediction
boundary, not a claim that the existing HLSDK dry-fire sound equals Sven's
generic event. Neither weapon nor shockroach factory is activated. Native
world combat, arbitrary nested damage isolation, actual save/load, full
prediction and ARMv7/iOS device testing remain open.

General validation: 260 tests ran in 200.919 seconds; 259 passed. The one
failure is test_sven_touch_orbit's existing -16 camera-offset expectation
against the SDK's already-committed -15 setting, outside this server change.
The ARM64 server build passes (2.650-second initial link, 1.090-second final
guard rebuild); regenerated inventory JSON matches the checked-in snapshot.

## F130 — staged continuous-beam core

`test_sven_server_shock_weapon.py` compiles the actual class, primary and new
attack module with ASan/UBSan. Its paired-oracle test executes 21 cases in both
original arc bodies, checks their mutual agreement, then compares the portable
victim order, weighted damage, armor, area strength, clear/apply counts and
damage/consumption deadlines against those outputs. Cases include mobile and
nonmobile priority, later-index nonmobile selection, duplicate/allsolid hits,
misses, map damage override, strict damage/equality consumption clocks, allied
armor caps and dead/nonfriendly targets.

An extra near-zero fraction case records the native ELF x87 versus PE SSE
selection difference; portable float arithmetic is checked against PE for
that explicit tie, rather than asserting both originals always agree.

Additional actual-method scenarios cover nonfinite traces/basis/time/ammo,
missing event registration, last-charge depletion, stale serial/private data,
weapon/owner/target deletion during trace/query/relation/damage/apply/area
callbacks, primary/beam reentry, and a different nested MultiDamage target.
A map teardown frees the old weapon's edict during the trace callback. The
new transient latch is excluded from saved fields and reset on Restore.

The updated entry oracle checks volume 450 at the verified Windows +0x664
field, not the previously unasserted +0x668 setup. Its existing water/state
matrix confirms a five-charge cost on every FL_INWATER secondary call.

There is no SecondaryAttack override or factory activation in this slice.
Tests control damage/area/event boundaries; full world combat, native save
format, client prediction and mobile gameplay parity remain unverified.

Final validation: **257 regressions pass in 199.309 seconds**. The final
actual-class/paired-oracle group passes three tests in 15.521 seconds; nine
native arc/entry tests pass in 1.664 seconds, and two area/muzzle helper tests
pass in 6.836 seconds. The ARM64 server links successfully (5.584 seconds
initially, 1.078 seconds for the final incremental build). Existing unrelated
compiler warnings remain; no live ARMv7/iOS or full-world comparison was run.

## F129 — staged shockrifle primary

`test_sven_server_shock_primary_native.py` executes the pinned Windows primary
body over 24 cases: six reserves, two water levels and two beam states. It
controls event/factory/animation/clock/RNG/secondary/stop/depletion boundaries,
checks exact event arguments, projectile origin/angles/velocity, charge cost
and timers. The existing Linux primary oracle remains independent and passes
the same normal versus water contract at its stated seven scenarios.

The extended `sven_shock_weapon.cpp` fixture compiles the actual class with
ASan/UBSan, real EHANDLE and validity methods. It checks dry-fire/depletion,
water charge/virtual-dispatch boundaries, missing event registration, invalid
ammo/angles/time, dead or inactive owners, reentry, factory failure, rejected
Spawn, projectile destruction, owner changes, and weapon deletion at seven
attack callback boundaries. The water secondary boundary is deliberately
controlled: no complete secondary gameplay or client prediction is tested.

The class stays unregistered. No live/mobile/ARMv7/iOS equivalence is claimed.

Final validation: **256 regressions pass in 233.349 seconds**. The final
actual-class sanitizer group passes two tests in 6.481 seconds and the
Windows primary oracle passes in 0.094 seconds. The ARM64 server target
linked successfully after 124 build tasks (65.171 seconds); the final cached
build check passes in 0.537 seconds. Existing unrelated warnings remain.

## F128 — staged shockrifle postframe, idle and depletion

`test_sven_server_shock_idle_native.py` executes both original idle bodies
over 72 scenarios (two binaries, two beam states, three deadlines, six random
samples), with stop/decay/RNG/animation boundaries controlled. It checks the
0.75 threshold, animation 0/+3.75 versus 4/+2.5, deadline equality, and
stop-before-decay ordering. A separate static assertion resolves underwater
primary's indirect call through each actual weapon vtable to SecondaryAttack.
Existing paired postframe/depletion native tests remain independent oracles;
this is not a full native physics/damage integration test.

The actual portable class fixture runs with ASan/UBSan and real EHANDLE/
entity-validity methods. Added cases cover the charge/primed matrix, exact
float-bit message payloads, sticky priming, no duplicate explosion/grant,
idle/decay deadlines, replacement ID preservation, dead/inactive/invalid-ammo
guards, and weapon/owner deletion at gun/message/damage/radius/switch/detach/
spark boundaries. A map-generation change actually frees the old weapon's
edict before returning from gun-position lookup. Save fields now include the
depletion latch; real engine time/handle serialization is not covered.

The class remains unregistered while firing/drop/prediction is unfinished.
No live ARMv7, Android/iOS device or complete shockrifle gameplay result is
claimed. The stable client and GitLab copy are unchanged.

Final complete run: **241 tests pass in 229.091 seconds**. The final focused
actual-class sanitizer group passes two tests in 5.818 seconds; paired idle/
dispatch passes two in 0.228 seconds. ARM64 server Waf linking passes in
3.723 seconds. These are local test/build results, not live gameplay parity.

## F124–F125 — checked new-weapon grants and staged roach Use

`test_sven_server_weapon_grant.py` checks both lifecycle reset registrations
and compiles the actual new grant implementation with the actual EHANDLE and
entity-validity methods under ASan/UBSan. Factory/Spawn/Touch/removal remain
controlled boundaries. Scenarios cover successful attachment, existing and
unregistered weapons, invalid metadata/dead/numeric input, factory/spawn
failure, rejected touch cleanup, renamed gifts, owner deletion at each
boundary, serial/private replacement, foreign or incomplete attachment,
cyclic lists, same-player reentry, eight nested distinct-player transactions
and subsequent slot reuse. Three map-unload scenarios actually free the gift
and its edict before returning from factory, Spawn or Touch.

The additional `test_sven_server_shockroach_native.py` tail test executes six
post-touch ownership states in each pinned original. It does not stand in
for full native factory, spawn, touch, cleanup or end-to-end roach pickup.
The staged helper is not used by legacy GiveNamedItem, so existing duplicate
ammo pickup and weapon equip behavior must remain unchanged.

F125 extends the actual roach sanitizer fixture with player/dead/grounded and
exclusive-hold gates, failed/retried/successful grant, invalid active entry,
reentry, user/roach deletion, handler installation after base initialization
and real old-map edict deallocation. The grant remains a controlled boundary
in that fixture and is tested separately with the actual grant implementation.
Paired property-registration checks name the byte read by both native queries;
the actual portable server-only field and save declaration are also checked.

Final complete run: **234 tests pass in 187.128 seconds**, including the
reproducible reference inventory. ARM64 server rebuild after the shared
server-only field change passed in 43.013 seconds, the final incremental
server link in 1.187 seconds, and the client rebuild/link in 15.882 seconds.
The initial F124 full run exposed a missing lifecycle-boundary declaration
in the multidamage fixture; the new reset is now explicitly mocked there.
The final clean run includes that corrected fixture. No Android APK/iOS or
ARMv7 device test, real save/load or original-server gameplay comparison
was performed in this slice. These results do not complete the shockrifle.

## F126 — shockroach persistence and schedule dispatch

The focused roach group passes 13 tests: paired-native normal behavior,
Use/property/grant-tail/detonation/schedule checks, new landing and
ChangeSchedule executions, server-only virtual declaration and the actual
portable class under ASan/UBSan. New fixture cases cover deadline rebasing,
primed and exploded state round trips, cleared pickup latch, base/field
serialization failures, invalid restored time, deletion during each save
boundary, and deletion during either ambient RNG callback.

The grant fixture also executes the actual PickupUse together with the actual
checked grant, not just a mocked grant result. Its weapon factory/Spawn/Touch
are test doubles; this is an integration test for ownership/lifetime decisions,
not evidence that a complete local shockrifle exists or fires correctly.
ARM64 server/client builds pass. Real engine save/load, ARMv7/iOS and live
gameplay/physics remain untested; the unregistered factory is not counted as
completed playable content.

Final F126 run: **237 tests pass in 192.074 seconds**, with the inventory
snapshot reproduced exactly. Focused roach tests pass 13 checks; the grant
group passes three tests including combined pickup/grant scenarios. ARM64
server build/link passed in 55.527 seconds and client build/link in 15.161
seconds. Root and SDK diff whitespace checks pass. No device/live test was
performed and no resvenclient synchronization was requested or performed.

## Automated checks

F127 adds `test_sven_server_shock_weapon.py`. Two tests check runtime message
registrations and the absence of an incomplete factory, then compile the
actual staged class with actual EHANDLE/validity code under ASan/UBSan.
Coverage includes metadata, world resources, custom model, armor clamp,
32 reserve/cost combinations and 30 decay/deadline combinations, strict time
gates, empty/nonempty deploy, holster/off payloads, muzzle cleanup, field
round trips, invalid restored time, owner/ammo index/failed-add handling,
and weapon destruction during add/sound/remove/message/save/restore/precache.
Map-reset scenarios actually free the edict memory. Engine, player base,
serializer and effect-removal boundaries are controlled, not complete native
world or gameplay tests. Neither attacks nor a playable factory are tested
or claimed. Existing native charge/world/holster tests supply independent
reference coverage for the implemented subset.

Final F127 verification: **239 tests pass in 174.464 seconds**, including exact
inventory reproduction. The two new class tests pass independently. ARM64
server build/link passes (initial 3.873 seconds, final incremental 1.286
seconds); root and SDK whitespace checks pass. No client code was changed,
and no APK/iOS or live gameplay/save-load comparison was performed.

```sh
python scripts/tests/test_sven_server_foundations.py -v
python -m unittest discover -s scripts/tests -p 'test_sven_server*.py' -v
python -m unittest discover -s scripts/tests -p 'test_sven_*.py' -q
```

The foundations test checks callback/message metadata, reproduces the inventory
when reference binaries/tools are available and exercises actual ammo writers.
Other suites extract actual local methods or emulate original i386 function
bodies with controlled engine boundaries. Refer to each fixture for its scope.

F117 adds `test_sven_local_inventory.py`: the actual HUD source-selection
helper, transition reset and ownership loop are compiled with ASan/UBSan.
It covers local `cl_lw 0/1`, native Sven ownership, returning to the same
legacy bitmask and losing one weapon. This verifies ownership routing, not
an on-device end-to-end weapon switch. The equipment suite exercises the
shared skill-only loader with global/map precedence, skill-2 translation and
no server-setting/loadout mutation; the armor suite rejects zero/nonfinite
healthkit amounts without sounds, pickup messages or healing.

Live follow-up: open the same local map with real Sven skill.cfg installed,
check nonzero skill data, damage/heal with item_healthkit, then compare slot,
next/previous and classname selection under `cl_lw 0/1`. Also reconnect to an
original remote server to check that native weapon-data ownership is retained.

F117 verification: 15 targeted regressions passed in 11.724 seconds, and all
210 regressions passed in 166.510 seconds. Separate ARM64 server and client
Waf builds passed. These are host/fixture results, not device gameplay tests.

December 10 optional badge follow-up: the broader suite passed 214 tests in
184.145 seconds. Four focused badge tests cover the original client envelope
reader/key-format boundaries, the real bundled crypto decoder against OpenSSL,
matching engine/SDK API headers, and actual client-source lifecycle/failure
handling under ASan/UBSan. Additional hostname coverage uses all 127 bytes of
the original 128-byte buffer and preserves signon metadata across InitHUD.
ARM64 client Waf linking and VGUI source syntax checks passed; the engine's
native-object registration passed syntax checking with existing warnings.
No APK/iOS device build, live original crypto session or sbmesh donor-roster
comparison has been performed. Optional badge failure must remain cosmetic:
do not turn decryption failures into Host_Error, retries or disconnects.

| Area | Coverage |
| --- | --- |
| Wire/HUD/clientdata | LONG ammo, SHORT weapon IDs, secondary clips, clear/resend, ScoreInfo float bits, observer routing and bounded physinfo |
| Player/rules | Spawn/death/control, respawn gates/deadlines, damage modes/relationships, restore failures and callback invalidation |
| Equipment/map rules/config | Target selection, bounded parsing, loadout/strip, callback deletion/reuse, config order and armor capacities |
| Vital items/medkit | Pickup amount/caps/models, regen, player/NPC revival eligibility, pending-state cleanup and retained inventory |
| Combat/reload | Clip transfer, staged reload, damage flags, MultiDamage target identity and impact callback lifetime |
| Weapons | Revolver, Eagle, sniper, M249, M16, Uzi/akimbo and minigun subsets; native-body comparisons where available |
| Shockrifle research | Native metadata/charge/primary/secondary/depletion/holster/muzzle/priming boundaries |
| Shockrifle local cores | Projectile, area-hit and single-muzzle helpers under ASan/UBSan |

High wire IDs used by fixtures test encoding widths, not full gameplay support
for those IDs. A dummy save macro or field-copy test does not prove a binary
save-file roundtrip. Engine/combat/trace/factory callbacks mocked in native
tests remain unverified boundaries.

## Independent server/client builds

CMake could not start in this Termux environment because its executable lacked
a libc++ symbol; this was not a source-level CMake failure. Separate Waf locks
and output directories were used without replacing the working client cache.

```sh
cd hlsdk-portable
WAFLOCK=.lock-waf_sven_server ./waf configure \
  --out=build/server-port --skip-subprojects=cl_dll \
  --build-type=debug --64bits --disable-werror
WAFLOCK=.lock-waf_sven_server ./waf build \
  --out=build/server-port --targets=server -j2

WAFLOCK=.lock-waf_sven_client ./waf configure \
  --out=build/server-port-client --skip-subprojects=dlls \
  --build-type=debug --64bits --disable-werror
WAFLOCK=.lock-waf_sven_client ./waf build \
  --out=build/server-port-client --targets=client -j2
```

Observed artifacts were Android/AArch64
`build/server-port/dlls/libhl_android_arm64.so` and
`build/server-port-client/cl_dll/libclient_android_arm64.so`.
Waf still used valve/hl defaults; no automatic installation into a running Sven
server was performed. The no-VGUI client check is not a full FreeVGUI APK/IPA build.

## Latest server validation: F116

- 25 targeted tests passed in 9.819 seconds.
- All 203 regressions at that point passed in 144.418 seconds.
- ARM64 server build: 2.491 seconds; unchanged cached client: 0.300 seconds.
- The snapshot was reproduced and Python syntax/diff checks passed.
- A later client/engine run passed 208 regressions in 142.479 seconds;
  it did not establish additional server gameplay coverage.

Key current fixtures:

- `test_sven_server_shock_native.py`: original charge/primary/depletion bodies,
  callback order and exact message payloads; callbacks are controlled boundaries.
- `test_sven_server_shock_arcs_native.py`: four traces, hit weighting,
  timing, armor/relationship gates and native secondary entry paths.
- `test_sven_server_shock_area_native.py`: native radius/LOS/damage/beam
  arguments and holster/stop cleanup.
- `test_sven_server_shock_muzzle_native.py`: four-slot reuse/recreation and
  priming thresholds/messages in both binaries.
- `test_sven_server_shockbeam.py`: actual local projectile/EHANDLE behavior,
  impact/reentry/cleanup and callback-driven removal.
- `test_sven_server_shock_area.py`: actual local area and single-muzzle helpers,
  serial/private-data identity, owner/active-item changes, generation reset,
  bounded cursors, invalid input and nested/reentrant calls.

The native muzzle wrapper was exercised in 10 cases; priming/frame behavior in
24 cases; area-hit and holster/stop in 16+12 cases. Low-charge random effects,
full weapon integration, real allocation/rendering and engine packet delivery
are not completed by these fixtures.

## Required live smoke tests

Use a small controlled map and verify both listen and dedicated paths:

1. Join and spawn with health 100, a living scoreboard entry and working movement.
2. Compare two-player health/armor/HUD updates and observer transitions.
3. Pick up, consume and exhaust ammo; test large counts and transitions to zero.
4. Switch, reload and zoom; test `cl_lw 0` and `cl_lw 1` separately.
5. Die, respawn, revive and strip; reacquire a weapon within 0.1 seconds.
6. Disconnect/reconnect and changelevel; verify fresh HUD/ammo/FOV/control state.
7. Test equipment callbacks, failed factories and map-config limits.
8. Exercise supported weapons under attack/reload spam, underwater use,
   cancelled reload, fast switch and drop/reacquisition.
9. Test shockrifle cores only within their implemented scope; they do not
   constitute a complete local weapon.
10. Run real save/load and prolonged multi-player/NPC/projectile stress tests.

Original-engine gameplay comparison, ARMv7/iOS builds/device tests and full
save/load/AI/script behavior remain open. No original binary was executed as
a complete game server in this environment. Native-body emulation is independent
evidence, but does not replace those tests.

## F120 addendum — world contract and four-slot muzzle lifecycle

`test_sven_server_shock_world_native.py` executes both original world-spawn
and conversion functions under Unicorn. It checks factory export thunks and
vtable entries, model mapping, default charge/ID, six finite recharge settings,
internal bucket 4 versus HUD slot 9, ObjectCaps 8, roach pre-spawn state,
direction scaling, activity selection and primed/failed-allocation branches.
Factory/AI/physics/message boundaries are controlled, not complete gameplay.

The existing ASan/UBSan fixture now exercises actual four-slot helpers with
real EHANDLE methods. Cases include intact slots, all four stale-handle modes,
total/partial creation failure and retry, owner/weapon loss during creation,
callback conflict, recursive creation, reentrant repopulation during removal,
duplicate references and destruction of heap-resident member arrays. A level
reset case frees both the weapon and sprites inside the creation callback;
the helper must not wrap or dereference the stale result afterwards.

The shock-family group passed 30 tests in 18.625 seconds. The final ARM64
server Waf target linked in 1.428 seconds. The final complete regression run
passed all 221 tests in 161.249 seconds, including inventory reproducibility.
Full weapon/NPC gameplay, original
engine comparison, save/load, ARMv7 and iOS device tests remain unperformed.
This slice does not establish a working registered shockrifle weapon.

## F119 addendum — bounded low-charge spark helper

Run the shock-family group with
`python -m unittest discover -s scripts/tests -p 'test_sven_server_shock*.py' -q`.
The focused group passed 28 tests in 13.029 seconds. The helper fixture uses
the actual area/muzzle/spark implementation, real EHANDLE methods and valid
entity checks, the SDK beam enum/flags, and the actual temporary-sprite caps.
It runs under AddressSanitizer and UndefinedBehaviorSanitizer on ARM64.

Spark cases cover reserve thresholds, every attachment and sound choice,
factory width, point geometry, encoded endpoint, shade-in/scroll/noise/color,
unchanged brightness/effects/ammo, temporary spawnflags and 50 ms scheduled
removal. Failure/safety cases cover absent/invalid ammo, dead/inactive owners,
invalid random values, nonfinite health/angles/basis/time, 12-bit endpoint
overflow, callback weapon/owner deletion, strip/ammo change, factory failure,
serial/private-data invalidation, same-weapon reentry and map-generation reset.
The resource helper checks two models and all six sounds outside the effect
path. Beam factory and sound/geometry boundaries are mocked, not a live engine.
In particular this does not prove that the legacy GetClassPtr allocator can
recover from engine edict/heap exhaustion before BeamCreate returns.

The final ARM64 server Waf target linked successfully in 1.160 seconds.
The final complete regression run passed all 219 tests in 188.257 seconds,
including native inventory reproducibility and the expanded helper fixture.
There is no complete registered shockrifle weapon yet: no live priming,
depletion/drop/save-load, crowded-server, ARMv7 or iOS comparison is claimed.
No client or resvenclient synchronization accompanies this slice.

## F122–F123 — shockroach schedules/detonation and pickup research

Run the shock-family group with `python -m unittest discover -s scripts/tests
-p 'test_sven_server_shock*.py' -q` on one shell line. The final focused run
passes 38 tests, including eight roach tests, in 23.755 seconds.

New paired-native coverage executes base selector meanings, all three raw
schedule/task tables, 72 roach selection combinations per binary, complete
detonation bodies (direct/radius filters, message bytes, owner attribution,
cleanup and repeated calls), and complete Use plus its actual active-item
query (ground/dead/player/active-item validity/block flag and failed grants).
Grant execution, damage callbacks, the common radius routine, base Killed
and engine writers are explicitly controlled boundaries, not live gameplay.

The actual portable class fixture under ASan/UBSan adds local enum mapping,
20-second expiry, thrown/primed task selection, upward/falling detonation,
damage/radius/message output, owner loss/no-private owner, repeated/reentrant
death, participant deletion from damage/radius/message callbacks, invalid
damage/radius values, absent message registration and a reset that actually
frees the old roach plus its edict. It verifies all effect resource precaches.
The save serializer and complete scheduler remain mocked, and actual engine
RadiusDamage/Killed internals are not covered by this fixture.

ARM64 server linked successfully in 4.062 seconds after lifecycle-generation
integration. The existing client.cpp nontrivial-memset warning remains
unrelated and unchanged. No complete weapon or roach factory was enabled.
No live/mobile gameplay, ARMv7/iOS or original save-file parity is claimed.
The final complete regression run passed all 229 tests in 221.515 seconds,
including the reproduced inventory snapshot with updated player.cpp source
line locations after message registration. The earlier stale source-line
snapshot mismatch was corrected; it was not a wire-protocol test failure.

## F121 — shockroach normal core (2026-12-10)

Run `python -m unittest discover -s scripts/tests -p
'test_sven_server_shockroach*.py' -v` on one shell line. Five tests pass:
four execute pinned Linux/Windows native function bodies (spawn/caps,
range gates, aimed/fallback leap and bite), and one compiles the actual
portable implementation under ASan/UBSan with actual EHANDLE and validity
methods plus mocked monster/engine boundaries. The native floating threshold
edge, missing/stale enemy, map health, world bounds and cooldown are checked.

The local fixture checks resources/custom model, map health, targeting,
normal attack task completion and fallback, gravity clamping, long-jump speed
cap, missing/stale enemy, invalid numeric input, and callbacks deleting the
roach during origin/vector/gravity/RNG/sound or deleting a bite participant.
The fixture does not test the engine save serializer: its save boundary is
mocked, and save/load still needs live validation. No map can spawn this
unregistered staged class yet. Pickup/use, primed/thrown AI, their messages,
actual physics/model animation, ARMv7 and iOS device parity remain open.

ARM64 server Waf build passed in 0.807 seconds. No client rebuild is required
for this isolated server source, and no client or resvenclient edits were made.
The final complete regression run passed all 226 tests in 153.488 seconds;
the independent foundation/inventory group also passed its four tests.

## F118 addendum — shockrifle low-charge presentation

Run `python -m unittest discover -s scripts/tests -p
'test_sven_server_shock_lowcharge_native.py' -v` on one shell line.
The focused test passes 48 sub-scenarios: both pinned binaries, eight charge
counts (0, 1, 24, 25, 26, 29, 30, 31), three gate/allocation combinations.
It checks the probability gate, random ranges, beam factory argument, output
point, attachment 4, raw beam presentation fields, 50 ms lifetime and optional
last-table spark sound even if beam creation fails. Geometry/RNG/beam/sound
boundaries are controlled; this is not live rendering, a full original weapon
test, a completed portable effect helper or proof of ARM ABI equivalence.
The additional native metadata test resolves the spawnflags/effects fields
from both save tables. Local helper and actual CSprite::ObjectCaps sanitizer
tests ensure the temporary spawnflag is set without altering effects and
prevents save/transition persistence. The ARM64 server Waf target linked
successfully after the one-line correction; no new client binary is needed
for this server-only change. Local gameplay/save-load is not live-tested.
The final complete suite passed 219 tests in 187.712 seconds, including the
corrected helper fixture, actual sprite caps, native field metadata and both
native ObjectCaps bodies. Earlier editing-time harness failures were resolved
before this clean run; they are not reported as passing validation.

