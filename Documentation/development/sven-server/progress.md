# Sven server rewrite: current progress

Server work resumed at the user's request (2026-12-20), with F136 below.
The preceding
client-only regression is documented in
`../sven-message-version-compatibility.md`: a remote 5.25 server's one-byte
HideHUD was framed as the pinned 5.26 two-byte format, consuming camera view
commands; its ScoreInfo also uses the existing 22-byte variant. The engine
now selects the known pre-signon profile and honors explicit native message
registrations. This does not change staged server weapon work below.
Validation: all 259 regressions passed in 228.363 seconds; the Android ARM64
client linked and all three modified engine units passed syntax checks.
The user reports no remaining client issue and has resumed server work;
no new device capture was supplied for independent verification.

Updated: 2026-12-20. Historical per-step build logs have been condensed.
This is a partial server rewrite, not a declaration that P0–P11 are complete.
Server development resumed with F117 (2026-12-09): local inventory routing
and single-player skill loading. Later client/engine fixes are documented
separately. SevenKewp is an additional source reference, not a native oracle.

Optional scoreboard badges were removed at the user's request (2026-12-12).
The engine decoder/native-object interface, client identity cache, badge icon
loading/drawing and badge-only tests are deleted. Badge columns are removed;
their space returns to player names. Historical badge research in findings.md
and validation.md is no longer an implemented-feature claim. Server rewrite
work resumed with F129 below after the client follow-ups.

ClExtrasInfo stays registered as an intentionally ignored optional message so
original servers do not become unconnectable. Both ScoreInfo readers still
consume the original 20-byte role fields without storing them, and preserve
the existing 22-byte local-server variant. Health, armor, scores, team routing,
voice indicators and the local-player highlight are unchanged. New tests
exercise both actual readers and verify decoder/rendering removal.

Removal validation: all 248 regressions passed in 190.356 seconds. The
Android ARM64 client linked in 12.423 seconds. Engine system.c and the four
modified VGUI-enabled client translation units pass native syntax checks;
existing unrelated compiler warnings remain. No device or iOS build was run.

## References and working tree

Steam launcher follow-up (2026-12-13): xash_logs.txt shows an empty TCP CM
directory followed by stale fallback-IP timeouts, before token logon. Both
platforms now request netfilter explicitly and fall back to the official
GetCMList endpoint when discovery fails/returns no TCP records. Three tests
pass, including execution of the actual Android discovery under Kotlin/JVM;
two live discovered CMs sent a Steam ChannelEncryptRequest. Account login and
full mobile builds remain untested. See `../sven-cm-directory-recovery.md`.

iOS build follow-up (2026-12-12): buildlog.txt stops in Stream_OpenWAV,
where goto invalid bypasses initialized declarations and Apple Clang reports
-Werror=jump-misses-init. Function-scope declarations now precede the failure
branches; decoding, allocation order and cleanup are unchanged. No compiler
warning or configure test was disabled. A C++-compiled extraction of the real
chunk finder/open function passes ASan/UBSan for PCM, IMA ADPCM, truncated and
malformed headers, and missing files (one test, 1.335 seconds). The complete
C translation unit passes native syntax checking. Xcode/iOS linking remains
unavailable in this Termux environment.

Crash follow-up (2026-12-12): the supplied Android ARM64 log identifies
R_MarkLights through R_PushDlightsForBmodel, not voice decoding. Render-light
roots, node/plane membership and surface ranges are now validated, with a
bounded traversal. A negative-root sanitizer reproduction fails before and
passes after the fix; valid lighting comparisons pass. See
`../sven-brush-light-traversal.md` for evidence and unresolved pointer origin.
Server work remains paused and the GitLab copy is untouched.

Concurrent voice audit (2026-12-12): original hw.dll confirms rate=50000;
the project default remains 25000 at the user's request, without overriding
archived user settings. The brief default-rate increase was reverted.
Four rate/pacing/native-record tests and client syntax checking pass. No log
for the reported incident is present, so its root cause remains unconfirmed.
See `../sven-network-limits.md`; codec and server behavior are unchanged.

Client follow-up: cl_lw 1 canonical medkit placement collided with a registered
custom melee weapon's server cell, hiding it from selection. The bounded HUD
collision fallback now handles customs too, and unchanged metadata refreshes
retain actual grid bookkeeping. See `../sven-custom-weapon-slot-collisions.md`
for the supplied log evidence, native comparison and regression scope. Server
rewrite remains paused; no GitLab synchronization was requested.

Server work is temporarily paused at the user's request for a client regression:
local-map prediction state surviving a later remote connection. The isolated
connection/video reset and validation are documented in
`../sven-prediction-session-reset.md`. No server weapon mechanics or GitLab
copy were changed for that fix; 243 regressions and the ARM64 client build pass.

The subsequent first-connection report exposed extended ammo indices outside
the old 32-slot client predictor and incorrect M16 empty/load defaults.
See `../sven-prediction-extended-ammo.md` for native-client evidence and the
separate decal cache/lifetime hardening. All 248 regressions pass; client-only
ammo capacity is 256 and the server's 32-slot layout is unchanged. Server
rewrite work remains paused.

Optional spray/decal audit: original defaults are decalfrequency=30,
r_decals=4096 and mp_decals=300; accepted spray timing is server-controlled.
See `../sven-spray-limits.md` for native addresses and overlap/retention limits.
Explicit decal cleanup in GL/software now scans the whole bounded pool after
ring wrap, rather than treating the allocator cursor as an active count.
No cooldown, decal budget or remote-server behavior was changed.

- The active SDK is a separate repository at `hlsdk-portable/`; other checkouts
  may use `3rdparty/hlsdk-portable/`. Check the actual location before editing.
- Reference hashes, exports, addresses, message registrations and disassembly
  are stored in `reference-inventory.json`. Use `inventory.md`, `findings.md`
  and `protocol.md` for scope and interpretation.
- Keep the stable remote-server client behavior as the regression baseline.
  Do not synchronize `resvenclient`, commit or push unless requested.
- AngelScript remains P12; optional insecure Steam/P2P hosting remains P13.

## Implemented subsets

| Area | Work completed | Important remaining limits |
| --- | --- | --- |
| P0/P1 foundations | Pinned ELF/PE inventory, 50 DLL callback slots, 85 message registrations, common ammo/weapon writers | Full export/entity/config coverage and runtime compatibility are not complete |
| HUD/player lifecycle | Health/ScoreInfo formats, HUD reset/resend, observer clientdata, spawn/control/death and restore safety | Full observer, team, privilege and save/load behavior |
| Co-op rules | Mode queries, fall damage, relationship/damage gates, respawn deadline/countdown/ready messages | Complete co-op policy and original engine comparison |
| Inventory/equipment | Default equipment, GiveNamedItem lifetime guards, full/selective strip, drop/respawn/deploy callback guards | Extended-ID ownership, arbitrary reentrant pickup transactions and native drop presentation |
| Configuration/items | Bounded map loadout, server/skill settings subsets, armor capacity, health/battery amount/cap/model handling | Full config/replacement/classic controller and grant APIs |
| Medkit | Primary healing, ammo/regen, player and persistent bloody NPC revival subsets, no-revive gate and provocation cleanup | Special NPC states, complete unstuck/death policy, poison and prediction |
| Shared combat | Reload start/transfer, reload pose, explicit damage/gib flags, MultiDamage and impact lifetime guards | Other bullet families, penetration/hitgroups, NPC/shooter lifetime and complete effect parity |
| Map rules | Basic runtime behavior of ten map-rule entities and world-bound checks | Remaining entity families, keys, flags and live map tests |
| Weapons | Partial revolver, Eagle, sniper, M249/SAW, M16, single/dual Uzi and minigun implementations | Native prediction, remaining mechanics and full live/save/load comparison |

These entries describe tested subsets only. Existing Half-Life classes and
client prediction code do not establish Sven server feature completeness.

## Latest slice: F136, timer dispatch and owner holster timebase

- Previous goal turn F135 made concrete progress: a paired named-drop policy
  implementation and executable caller/snapshot evidence. The overall server
  goal remains active; no stage is declared complete from these subsets.
- Executed the Linux common snapshot with the actual shockrifle writer,
  matching Windows field output. Both native timebase helpers return zero;
  earlier arithmetic probes that replaced them with a clock at 100 were
  controlled parameter experiments, not proof of absolute native deadlines.
- Executed both native shock timer overrides and both PostThink timer slices
  through the actual override. The auxiliary word is a countdown, alongside
  low-charge decay, with a -0.01 floor and no 1000 sentinel. Its gameplay
  trigger role is still unknown. Shared attack timers have distinct floors
  and idle retains its 1000 no-decrement sentinel.
- Added server-only DecrementPredictionTimers dispatch after common timers.
  The bounded helper handles cycles/duplicates, callback deletion and list
  mutation, owner/item/next identity and recursive entry. PostThink validates
  the owner before continuing after the callback. Existing HL fuser1 default
  behavior is preserved; shockrifle's full timer migration remains staged.
- Fixed shockrifle Holster's owner attack gate to use UTIL_WeaponTimeBase,
  avoiding a map-age-sized lock in CLIENT_WEAPONS builds. Actual local
  methods pass under both timer builds; native holster now runs without the
  clock replacement. No shock factory or client prediction behavior changed.
- The manifest now covers 19 targets and all 19 repeated analyses hit cache.
  All 232 server regressions pass in 215.524 seconds. ARM64 server and
  non-VGUI client link; focused sanitizer/native checks and both repository
  diff checks pass. These are not live/device compatibility results.
- Next: migrate the staged shockrifle's common/decay timers and snapshot
  serializer coherently, after verifying the original receiver's auxiliary
  and beam-state handling. Full factory activation, save/load and live/mobile
  comparison remain open. No GitLab sync was requested.

## Previous slice: F135, paired manual caller and prediction evidence

- The active goal is completion of the documented server rewrite, not a
  declaration that the remaining stages are already implemented. GitLab and
  stable client sources remain untouched.
- Expanded the bounded manifest to 13 targets. The two original manual-drop
  callers now execute the actual shockrifle conversion under controlled
  factory/presentation boundaries. A null conversion result, on success or
  factory failure, exits before boxing or reserve transfer. Full original
  engine operation and the local best-weapon-switch adaptation remain open.
- Found and implemented the native named-drop gate in local DropPlayerItem:
  mp_dropweapons rejects negative integer modes, permits only minigun at zero,
  and permits other named weapons at positive modes. Shockrifle and null/empty
  names bypass this particular gate. Built-in exceptions are native behavior,
  not mappings for external custom weapons. Existing multiplayer/weaponstay,
  strip and death paths are unchanged. Callback deletion/reentry is tested.
- Paired native snapshot writers/readers establish primary/secondary ammo
  index/reserve outputs; readback changes only primary ammo and one auxiliary
  word. The Windows common writer also executes with the actual shock writer.
  It does not populate m_fInSpecialReload from beam state. The auxiliary
  word's gameplay meaning and complete timer/predictor contract remain unknown;
  no guessed field or ARM private offset was added and factories stay disabled.
- All 226 server regressions passed in 205.285 seconds after correcting a
  process-termination observation race in the tool test. Focused native,
  sanitizer and integrated drop tests passed; the Android ARM64 server linked
  in 4.125 seconds. Runtime termination code was not weakened.
- Next: execute the Linux common snapshot and establish auxiliary/timer
  semantics against the original receiver before changing snapshot eligibility
  or enabling the shock-family factories. Full save/load and live comparison
  remain separate validation requirements.

## Previous slice: F134, cached reverse and standalone shockrifle commit

- Added `scripts/sven_server_reverse.py` and a six-target bounded manifest.
  One Rizin/rz-ghidra session decompiles the three Windows targets; paired
  Linux disassembly remains independently available. Binary, tool, runtime
  language-file and target hashes identify each cached result; changed or
  corrupted artifacts are rejected. Entire process groups are retired on
  timeout, output is bounded, and generated pseudocode is never compiled into
  the game. The existing inventory and native-body tests remain authoritative.
- The selected Linux decompile still timed out in bounded probes, so this
  batch deliberately uses the fast Windows decompiler plus LLVM/Unicorn on
  both references. Six repeated targets hit the cache without reanalysis.
  This is a workflow optimization, not a measured whole-port speedup.
- Paired native execution confirms the shared detach helper gates the owner
  virtual call on handle validity but always tail-calls the weapon finalizer,
  including a false owner-detach result. The finalizer clears callbacks and
  schedules removal at time + 0.1. This closes the previously mocked helper
  boundary; the original manual-command caller remains unverified.
- Implemented the staged shockrifle `DropStandalone` override: prepare a
  living child, stop beam state, switch/detach through the local checked API,
  preserve replacement ID ownership, send primed-off and retire the old weapon
  after 0.1 seconds. Allocation failure retains the weapon, an explicit safety
  deviation from native unconditional detach. Uncommitted children are removed
  on callback invalidation; reused edicts and new-map generations are untouched.
  Reentry, a reinserted original weapon and repeated drops cannot publish a
  second child. Strip still uses the separate destruction-oriented Drop.
- This remains a staged class: no shock-family factory or stable remote-client
  gameplay is changed. Full prediction, native caller policy, actual engine
  save/load and live/mobile comparison remain open. No GitLab sync was requested.
- Next: verify the manual caller's switch/ownership policy and finish the
  original client/server prediction contract before enabling the factories.
  All 221 server regressions passed in 197.379 seconds; the final Android
  ARM64 server build linked in 2.787 seconds. The four reverse-tool tests
  also passed after the final cache validation guard (0.759 seconds).

## Previous slice: F133, standalone manual-drop dispatch

- Added a server-only DropStandalone result contract before weaponbox
  allocation, ammo inspection and automatic switching in DropPlayerItem.
  Unhandled items retain the existing box path. Handled success and failure
  both stop that path; the caller does not touch the item after completion.
- The caller revalidates owner, item identity, ID and inventory link before
  an unhandled result can continue. Its existing reentry scope also covers
  the new callback. Initialized the previously uninitialized box EHANDLE:
  early returns must not inspect arbitrary storage during scope cleanup.
- The actual caller runs under ASan/UBSan for both local timer models, with
  explicit success/failure, fallback, callback deletion of either participant,
  inventory/ID/serial changes, nested drop and weaponstay/rules rejection.
  Existing Uzi single/dual box-drop cases remain in the same fixture.
- This is the dispatch foundation, not completed shockrifle ownership
  transfer. No weapon overrides the new hook yet; factories remain disabled.
  Strip still invokes inherited destruction-oriented Drop and cannot create
  creatures through this hook. The API is local, not an original vtable/ABI
  compatibility claim. Client gameplay and the GitLab copy are unchanged.
- Next: implement the shockrifle override as a create/detach/commit operation,
  with checked rollback of an uncommitted child, primed/beam cleanup and
  replacement ownership handling. Allocation/detach failure policy must be
  explicit; the native conversion detaches even on factory failure.
- Focused validation: three Uzi/manual-drop tests passed in 13.697 seconds.
  The Android ARM64 server linked in 81.831 seconds and the non-VGUI client
  linked in 40.154 seconds after the shared header change. Inventory snapshot
  regeneration matches after updating four shifted player.cpp source lines.
  Existing compiler warnings remain. No live, ARMv7 or iOS build was run.
  The complete server-only regression suite passes all 214 tests in 257.092
  seconds. Both repositories pass git diff --check.

## Previous slice: F132, safe living-drop preparation

- Added a private, staged CreateLivingDrop/BuildLivingDrop core that creates
  a typed shockroach, sets the owner's origin/yaw/edict and native high spawn
  flag before Spawn, throws along view pitch/yaw at speed 400, clears Touch,
  selects local ACT_LEAP (native activity value 8) and copies primed state.
- The native direction helpers are independently executed for six view-angle
  triples in each binary. Portable velocity agrees at the tested engine-math
  boundary. Roll and punch are not added; the global aim basis is unchanged.
- Pending entities have identity/serial/generation-aware cleanup. Allocation
  failure, owner loss, child deletion/reuse, callback cancellation and map
  changes cannot publish an invalid result or remove a replacement entity.
  Drop preparation blocks recursive creation/attacks; transient state is not
  serialized and resets during Spawn/Restore.
- This is preparation, not a completed inventory transaction: successful
  creation returns the child but leaves the weapon/ammo/HUD intact. The
  caller must eventually commit detach and SRPrimedOff, or discard the child.
  That orchestration is still pending. In particular, HLSDK's inherited Drop
  is also called by RemoveAllItems: overriding it blindly would turn strip
  operations into creature spawning. No such override or factory was enabled.
- The three focused preparation tests pass (14.201 seconds). The existing
  four-test shockrifle group also passes (22.555 seconds), and the ARM64 server
  links with the new module (3.665 seconds). All 213 server-only regressions
  pass in 184.843 seconds, including the final touch-clearing check.
  Regenerated inventory JSON matches the checked-in snapshot. The unrelated
  client touch-offset test noted under F131 was not rerun or changed.
  No live gameplay, ARMv7 or iOS build is claimed; client/engine/launchers and
  the GitLab copy remain untouched.

## Previous slice: F131, shockrifle secondary entry and water integration

- Connected the staged SecondaryAttack override to the tested four-trace
  core. State 0 initializes consumption, plays weapon-channel beamstart and
  static-channel lhit, schedules the damage gate at now+0.2 and creates the
  existing four-slot muzzle presentation. It does not fire arcs immediately.
- State 1 runs the core and maintains volume 450; empty continuation stops
  the beam. FL_INWATER consumes five on every secondary call, independently
  of the timed one-charge drain. Underwater primary now reaches this real
  path after its separate twenty-charge cost, with no inherited no-op call.
- Transient reentry/cancellation state keeps primary, secondary and trace
  callbacks from recursively starting another attack. Holster/removal during
  startup cancels the tail. Owner/weapon deletion, map-generation changes and
  nonfinite clock/input values stop work without accessing stale state.
- Both original entry functions are executed for the existing nine-case
  matrix. Fourteen surviving portable/native boundary comparisons check
  state, charge, volume, clocks, empty dispatch, sounds and muzzle calls.
  Additional actual-class tests cover combined underwater costs, timed
  continuation, resource failure and deletion/cancellation during callbacks.
- Neither shock-family factory is enabled. Living conversion/drop, complete
  prediction (including native generic empty-sound presentation), full
  save/load and live gameplay comparison remain open. No client, engine,
  launcher or GitLab edits accompany this server slice.
- Validation: 259 of 260 general regressions passed in 200.919 seconds.
  The sole failure is unrelated to this slice: the pre-existing committed
  touch-camera offset is -15 while test_sven_touch_orbit still expects -16.
  That client preference/test was not changed. The ARM64 server linked
  successfully (2.650 seconds initially, 1.090 seconds after the final guard).
  Snapshot regeneration is JSON-equivalent to the checked-in inventory.
  The final focused four-test shockrifle group passed in 21.504 seconds.
  No live device, ARMv7 or iOS build/gameplay comparison was run.

## Previous slice: F130, bounded shockrifle continuous-beam core

- Added private FireBeam/TraceBeams methods in the feature-specific server
  attack module. The core performs four fixed traces, native target selection
  and ordered weight redistribution, independent damage/consumption clocks,
  direct damage or friendly-player armor, coalesced area effects and the beam
  event. It does not allocate per frame or precache during an attack.
- The effects precache helper returns its existing lightning sprite index;
  the weapon caches it during Precache, without another model search. New
  attack-latch state is transient and reset on Spawn/Restore.
- The actual portable methods match both original arc bodies for 21 selected
  cases, including allsolid duplicate hits and the native order-dependent
  nonmobile selection edge. Those comparisons control trace/damage/area/event
  boundaries, rather than running full native combat or world physics.
- Added bounded input checks, identity/serial and generation guards, mutual
  primary/beam reentry prevention, and no ApplyMultiDamage against an accumulator
  replaced by a nested callback. Complete arbitrary nested damage isolation
  remains a shared-combat limitation, not solved by this weapon helper.
- The entry oracle now verifies weapon volume 450 at the correct Windows
  player offset. FL_INWATER consumes five on every secondary invocation,
  including continuation; the earlier description as startup-only was wrong.
- The core is not connected to a SecondaryAttack override yet. Startup sounds,
  muzzle/state entry, continuation and water dispatch integration come next;
  living drop, prediction and factory activation remain later work. No client,
  engine, launcher or GitLab edits accompany this slice.
- Validation: all 257 regressions pass in 199.309 seconds. The final focused
  actual-class and paired-oracle group passes three tests in 15.521 seconds;
  the nine native arc/entry tests pass in 1.664 seconds and the two effect
  helper tests pass in 6.836 seconds. The ARM64 server linked successfully
  (initial build 5.584 seconds; final incremental build 1.078 seconds).
  No live device, ARMv7 or iOS build/gameplay comparison was run.

## Previous slice: F129, shockrifle primary projectile integration

Server work resumed on 2026-12-13 after the separately requested GitLab sync.
Only the main checkout is changed by this slice; the GitLab copy and stable
client/engine remain unchanged.

- Added the staged weapon's primary event, checked shock_beam creation,
  view/punch-angle presentation, velocity 2000, player attack pose, 0.2-second
  attack delay, shared-random 10..15-second idle and two-charge consumption.
- Extended the native oracle to Windows PrimaryAttack at 0x10243e60, alongside
  the existing Linux 0x004df0a8 test. Its 24 cases check event/create/animation
  ordering, charge thresholds, beam stop, projectile angles and water dispatch.
- The origin follows forward*16 - up*12 + right*8, not the conventional
  forward/right/up muzzle formula. Native view angles build the basis without
  punch; only projectile angles add punch and negate pitch.
- Guarded allocation, Spawn rejection, projectile deletion/reuse, ownership
  loss, reentry and map teardown. The attack-in-progress latch is transient,
  not serialized. Depleted/removed weapons do not continue a secondary call.
- Underwater primary consumes 20 and dispatches SecondaryAttack before its
  0.5-second delay. That secondary implementation is still pending; the class
  stays unregistered and is not presented as a playable complete weapon.
- Next bounded work: secondary entry/continuous four-trace damage and armor
  integration, then living drop/conversion and factory activation only after
  those dependencies pass.
- Validation: all 256 regressions pass in 233.349 seconds. The final actual
  class sanitizer fixture passes two tests in 6.481 seconds; the final Windows
  primary oracle passes in 0.094 seconds. ARM64 server linking passed after
  rebuilding 124 tasks (65.171 seconds), with the final incremental check
  passing in 0.537 seconds. No live/device, ARMv7 or iOS build was run.

## Previous slice: F128, shockrifle priming, idle and depletion integration

- Connected the staged class to native-shaped postframe priming and existing
  low-charge presentation. The five-byte message contains owner index and
  raw float32 time bits; priming stays sticky, including after ammo rises.
- Connected idle decay to an idempotent depletion transaction: PVS visual,
  owner damage, weapon-origin splash, next-weapon selection, checked detach,
  ownership-bit cleanup, immediate removal scheduling and primed-off message.
  Reentrant calls cannot explode twice or re-grant the depleted instance.
- Added idle timing/animation with a newly executed paired native oracle:
  random >0.75 selects animation 0/+3.75 seconds, otherwise 4/+2.5 seconds.
  Beam stop and charge decay happen before the idle deadline check.
- Corrected a research ambiguity: underwater primary's virtual follow-up is
  SecondaryAttack, not an independent discharge callback. Both original
  vtables and call sites confirm it; the isolated primary test does not run
  that nested attack or its additional water cost.
- Actual-class ASan/UBSan tests cover priming, decay/depletion, message bytes,
  replacement ownership, death and deletion/map teardown during callbacks.
- Factory registration, primary/secondary firing, living drop/conversion and
  complete prediction remain pending. No client, engine or GitLab edits.
- Final validation: all 241 regressions pass in 229.091 seconds. The final
  focused actual-class sanitizer and paired idle/dispatch tests also pass;
  ARM64 server linking passes in 3.723 seconds. No live/device test.

## Previous slice: F127, concrete staged shockrifle core

- Added the actual server CSvenShockRifle class with world resources,
  canonical metadata (ID 28, HUD slot 9, internal bucket 4, maximum 100),
  exclusive-hold state and checked owner binding. It is not factory-registered.
- Implemented charge arithmetic and strict one-step low-charge decay as
  explicit kernel methods returning a depletion transition. The explosion
  is still pending and is not silently claimed by these methods.
- Added deploy, native-shaped holster/beam cleanup, remove cleanup and own
  save fields. SRPrimed(5) and SRPrimedOff(1) are registered at runtime;
  empty-deploy and holster payloads match the previously verified reader format.
- The cached 0..20 sk_plr_shockrifle_recharge value is secondary armor gain,
  not ammo regeneration. Both beam/recharge cvars now use the server skill
  configuration path. No speculative ammo-regeneration loop was added.
- Tested the actual class under ASan/UBSan, including callback deletion and
  actual old-map edict deallocation. Identity checks are static so entering
  a nonstatic member on a deleted object is not used as a lifetime guard.
- Primary/secondary attack wiring, depletion explosion/removal, primed
  postframe, living drop and complete prediction remain unfinished. Neither
  this weapon nor the dependent roach factory is enabled yet; no client or
  GitLab edits. This is not a completely playable shockrifle.
- Final validation: all 239 regressions pass in 174.464 seconds, including
  inventory reproduction and the two new core tests. ARM64 server linking
  passes; final incremental build takes 1.286 seconds. No live/device test.

## Previous slice: F126, shockroach schedule and persistence completion work

- Executed both native ChangeSchedule overrides. Priming must happen before
  base schedule installation, not only after the 0.6-second wait reaches its
  detonation task. The local server's ChangeSchedule is now virtual and the
  roach override implements that ordering. The client declaration is unchanged.
- Executed the native landing task across groundentity/ground-flag/failure
  states and implemented its local symbolic equivalent. It is not inserted
  into a schedule that did not contain it in the reference.
- Replaced the roach's save macro with explicit base/field result propagation,
  identity/lifecycle checks, finite deadline validation and transient pickup
  latch reset. Own saved fields are unchanged. Typed fixture round trips
  cover deadline rebasing and primed/already-detonated state; the actual
  engine serializer and live save/load remain untested.
- Guarded ambient RNG/sound callbacks against deletion and rejected invalid
  bite damage. Added a combined actual PickupUse + checked-grant fixture;
  rejected gifts preserve the roach, retries acquire a real inventory node,
  duplicate/exclusive/missing registration cannot falsely report success.
- This does **not** make shockroach completely playable: its full shockrifle
  dependency is still absent. The factory remains unregistered, rather than
  exposing a broken pickup or substituting a placeholder weapon. Common
  monster AI/save/physics parity also remains part of P8/P9 live validation.
- Final verification: all 237 regressions pass in 192.074 seconds, including
  inventory reproduction. ARM64 server and client builds pass in 55.527 and
  15.161 seconds respectively. Focused roach tests pass 13 checks and the
  combined grant group passes three. Root/SDK whitespace checks pass.

## Previous slices: F124–F125, checked grants and staged roach pickup

- Executed the post-touch ownership cleanup tail in both pinned originals.
  Missing, stale, free or private-data-less owner handles trigger removal;
  a valid owner or null item does not. This is not a full native grant test.
- Added `SvenTryGiveNewWeapon` for canonical registered weapons not already
  owned. Success requires the actual created item in the player's existing
  list, with its owner/aiment attachment intact; classname or ammo guesses
  are not accepted as ownership. Duplicate-ammo conversion is deliberately
  outside this API, and legacy GiveNamedItem/DefaultTouch are unchanged.
- Failed unattached gifts are discarded; transferred, linked, reused or
  private-data-replaced entities are not deleted by an old transaction.
  Bounded inventory traversal, per-player reentry exclusion and lifecycle
  resets protect the helper. No per-frame work or client changes were added.
- Resolved the original active-item gate through matching Linux/Windows
  AngelScript property registrations: it is `m_bExclusiveHold`, not a
  weapon-ID test. Added the saved server-only field and staged roach Use
  handler, installed after MonsterInit so the base handler cannot override
  it. Failed grants leave the roach available; successful attachment removes
  it once. Player deletion releases the in-progress guard for another user.
- This does not enable a map-spawnable roach or complete the shockrifle.
  The full weapon remains next; factory registration still waits for it.
  Full exclusive-hold selection/ownership policy and native grant flags
  are separate unfinished work; no client or GitLab edits were made.
- Final validation: all 234 regressions pass in 187.128 seconds, including
  inventory reproduction, paired-original checks and sanitizer fixtures.
  ARM64 server and client Waf linking pass. No live map/device parity claim.

## Previous slices: F122–F123, shockroach schedules and primed detonation

- Executed both native base selectors to identify the actual schedule enum
  meanings: native 25 means Range Attack1, 34 means Die. These are not local
  numeric enum values. Local selection now uses symbolic SCHED_* values;
  the custom detonation task is local LAST_COMMON_TASK-relative, not 115.
- Connected the saved 20-second deadline to native-equivalent selection,
  added thrown-death and 0.6-second primed schedules, falling-phase
  detonation, direct/radius shock damage, owner attribution and PVS
  SRDetonate output. New message registration is 13 bytes; the client is
  unchanged. Damage cvars and the effect's model/sound resources are precached
  or registered outside the per-frame path.
- Added idempotent explosion state and saved primed/detonated fields.
  Handle checks stop later operations if callbacks delete participants;
  invalid damage values do not produce invalid radius calculations.
- Independently executed the native Use and its actual active-weapon query:
  the gate is an opaque active-item byte, not weapon ownership. Native grant
  flags are 0x5000 and the roach is removed even if a mocked grant fails.
  A success-aware portable grant adapter remains necessary; no guessed
  shared weapon flag or ownership heuristic was introduced.
- The roach factory remains unregistered until pickup is implemented and
  the real weapon is available. The full shockrifle and other unfinished
  Sven weapons are **not complete**. No client/GitLab synchronization.
- Final validation: all 229 regressions pass in 221.515 seconds; the focused
  shock-family group passes 38 tests, and ARM64 server linking passes.

## Previous slice: F121, shockroach normal movement/combat core

- Resolved the actual shockroach vtables and executed both native spawn,
  range-check, leap and bite bodies with controlled engine boundaries.
  Native bounds are 24 units tall, movement starts as STEP, yaw speed is
  270 and health/bite use headcrab skill values. SevenKewp's 4-unit/Fly
  startup and yaw policy are not the behavior of these pinned originals.
- Added a server-only CSvenShockRoach core with preserved map model/health,
  resource precache, normal attack schedule, targeting, grounded range gate,
  aimed/fallback jump, cooldown, bite and sounds. It uses portable local
  fields, not i386 offsets. Invalid input and callback-deleted identities
  stop subsequent state writes/damage. Attack touch is cleared before a
  damage callback to prevent a repeated bite through reentry.
- This class is deliberately **not registered**. Its native pickup/use,
  primed detonation and thrown-death schedules must be completed before a
  map can spawn it or the shockrifle conversion can use it. The saved
  20-second schedule deadline is captured, not yet integrated into schedule
  selection. No complete shockrifle, new usermessage, client or GitLab edits.
- Five focused tests pass: four paired-original emulations and one actual
  portable core ASan/UBSan fixture. ARM64 server links successfully; full
  regression passes all 226 tests in 153.488 seconds. No live parity claim.

## Previous slice: F120, shockrifle world contract and four-slot muzzle lifecycle

- Verified native world spawn, internal bucket/caps and the roach-conversion
  virtual in both server binaries with controlled factory, spawn, direction,
  activity and detach boundaries. HUD slot 9 is not the internal item bucket:
  the latter is 4. Native default charge is 100; spawn clamps
  `sk_plr_shockrifle_recharge` to 0..20 in the weapon's cached field.
- The conversion creates `monster_shockroach`, prepares owner/origin/yaw and
  spawnflags before spawning it, scales a direction result by 400, and carries
  priming presentation state. This is not a generic weaponbox drop. A local
  shockroach implementation is a real dependency, not an optional model alias.
- Added four-slot ensure/reuse and snapshot-based removal helpers. They
  preserve valid sprites, retry missing slots after partial factory failure,
  and clear caller handles before removal callbacks. Callback-published new
  handles are not overwritten or removed as part of the old snapshot.
- Serial/private-data checks, owner changes, reentry and lifecycle generations
  guard partial work. Member arrays can disappear with the weapon during a
  callback; no subsequent access is made through that dangling reference.
  The single-sprite helper now rejects a map-generation change before even
  wrapping the factory result, which may already have been freed.
- There is still no registered complete shockrifle weapon. Transient handle
  initialization, weapon save/restore/holster/remove integration and shockroach
  AI/pickup/primed behavior remain necessary. No client or resvenclient edits.

## Previous slice: F119, bounded shockrifle charge-spark helper

- Implemented `SvenPrecacheShockRifleEffects` and
  `SvenShockRifleLowChargeEffects` in the existing effects module. One
  invocation can create at most one temporary beam, scheduled for removal
  after 50 ms, plus the reference-gated spark sound. It does not consume ammo
  or add an independent Think loop.
- Uses the F118 native charge probability, pitch/basis/point geometry,
  randomized factory width, attachment range, shade-in flag, scroll/noise,
  color and allocation-failure sound behavior. Uses named SDK fields; native
  `+0x134` is animtime/scroll, not framerate or render brightness.
- Guards invalid ammo indexes, dead/inactive or stripped owners, changed
  charge/seed, malformed numeric state, allocation failure, callback deletion,
  entity reuse and same-weapon reentry. Map lifecycle generation prevents
  touching a newly loaded map's entities through old handles.
- These are implemented helpers, not a finished registered weapon. The
  future shockrifle class must precache these resources during its Precache
  phase and call the spark helper from its primed postframe state. No global
  per-frame precache scan or new client/server message was added.

## Previous slice: F118, shockrifle low-charge reference contract

- Executed the pinned Linux `0x004dd9b0` and Windows `0x102459f0` function
  bodies with controlled random, beam factory, geometry and sound boundaries.
  The new regression checks 48 scenarios across the two binaries, including
  charge thresholds, allocation failure and silent/effect-only branches.
- Confirmed the charge-derived probability, random factory argument, point
  geometry, four attachment choices, 50 ms lifetime and optional spark sound.
  See findings.md for the exact contract and the raw-field caveat.
- Native save metadata resolves the old unknown bit: entvars `+0x1a0` is
  spawnflags, while effects is `+0x118`, in both builds. The existing muzzle
  helper incorrectly wrote `effects |= 0x8000`; it now sets
  `spawnflags |= SF_SPRITE_TEMPORARY`, preserving rendering effects and other
  spawnflags. Actual sprite ObjectCaps tests check save/transition exclusion.
- The low-charge contract is completed reference research, not a registered
  shockrifle weapon or a new live spark implementation. The complete weapon
  state machine and MP5 classic synchronization remain open. No production
  client behavior was changed in this server slice.
- Ping pacing and optional badge follow-ups have bounded local tests, but
  their Android/iOS crowded-server behavior has not been live-validated here.
  No new connection/authentication changes accompany this server research.

## Previous slice: F117, local testing regressions

- The HUD previously treated any `cl_lw 1` connection as native Sven
  weapon-data ownership. Our local Xash protocol never calls the native
  ownership bridge, so its legacy weapon bitmask was ignored. The HUD now
  requires actual Sven weapon-data activation before choosing that path;
  `cl_lw` itself and weapon prediction are not disabled. Source changes reset
  the old bitmask cache so unchanged ownership can be repopulated.
- Single-player rules now use the same bounded global/map skill loader as
  co-op, before refreshing skill data. The log showed skill level 1 with
  zero healthkit/NPC capacities and unknown unsuffixed Sven skill commands;
  only co-op previously translated these into the local skill-2 backend.
- A healthkit with a zero/nonfinite effective heal amount no longer reports
  a successful pickup without healing. Existing health caps remain unchanged.
- MP5 modern/classic synchronization, non-predicted Sven weapons and IDs
  outside the legacy ownership mask remain open. No usercmd-selection hack
  was added: the original CmdStart also does not consume weaponselect.

## Previous server slice: F111–F116, shockrifle foundations

Implemented and built:

- `shock_beam` projectile core: spawn/precache, one-time beam effects,
  impact/damage, low-health gib behavior, ShkFlash and effect cleanup.
- `SvenShockRifleAreaHit`: radius/LOS/extra damage and beam presentation,
  bounded traversal, entity identity checks, reentry guards and map reset.
- `SvenCreateShockRifleMuzzleSprite`: safe creation of one attached muzzle
  sprite, with owner/active-item checks and lifecycle generation protection.

Independently investigated in both original binaries:

- Weapon metadata, charge consumption/decay, primary and underwater discharge.
- Four-trace secondary attack distribution, timing, damage and armor branches.
- Depletion, holster/stop, four muzzle slots and ItemPostFrame priming messages.

**There is still no complete local `weapon_shockrifle` server class.**
The helpers are not a finished weapon and must not be exposed through a
placeholder/no-op factory. The stable client was not changed for this research.

Next bounded server work:

1. Implement the native classic controller/HUD contract and MP5 modern mode
   coherently on the local server and its prediction path; SevenKewp's MP5
   still uses HL's grenade secondary and cannot supply that contract.
2. The native internal bucket and world/conversion boundaries are verified.
   Shockroach normal combat, timed/thrown/primed schedules, explosion and
   checked new-weapon Use/pickup are staged without a factory. Complete the
   weapon and its living-drop integration before exposing that dependency.
3. Integrate the prepared living drop with an explicit ownership commit/
   caller policy, then finish the prediction/generic-empty-event contract.
   F131 connects primary, secondary, priming,
   idle/decay and depletion with the existing projectile/area/muzzle cores.
   SevenKewp's conventional 10-charge/recharging shockrifle is not a drop-in
   implementation of the native 100-charge priming/depletion behavior.
4. Test primary/secondary/depletion/holster/drop transitions before expanding
   to other unfinished weapons and entities.

## Validation status

- At F122–F123: all 229 regressions passed in 221.515 seconds; 38 focused
  shock-family tests passed in 23.755 seconds. The ARM64 server target linked
  in 4.062 seconds. Native schedule/detonation/Use boundaries and portable
  lifecycle safety have tests, not live NPC/full-weapon parity. Pickup and
  complete weapon integration, real save/load and ARMv7/iOS remain open.
- At F121: all 226 regressions passed in 153.488 seconds. The five new
  shockroach tests passed in 2.455 seconds, inventory/foundation checks passed
  separately, and the final ARM64 server target linked in 0.807 seconds.
  The class remains unregistered pending native pickup/primed integration;
  no full NPC gameplay, original save format or ARMv7/iOS parity is claimed.
- At F120: all 221 regressions passed in 161.249 seconds. The shock-family
  group passed 30 tests in 18.625 seconds; the final ARM64 server target linked
  in 1.428 seconds. Full weapon/roach gameplay, save/load and ARMv7/iOS device
  parity remain untested; no complete weapon factory was enabled.
- At F119: all 219 regressions passed in 188.257 seconds. The shock-family
  group passed 28 tests in 13.029 seconds; the final ARM64 server target linked
  in 1.160 seconds. The new spark helper is compiled/tested but not yet
  invoked by a complete shockrifle weapon. No live/device parity is claimed.
- At F118: all 219 regressions passed in 187.712 seconds after the final
  helper/test corrections. The ARM64 server Waf target linked in 1.323 seconds.
  Native metadata/ObjectCaps checks and low-charge body emulation pass for
  both originals. No live save/load, Android/iOS device or complete shockrifle
  gameplay comparison is claimed.
- At F117: all 210 regressions passed in 166.510 seconds; the targeted
  inventory/equipment/armor/skill group passed 15 tests in 11.724 seconds.
  Separate ARM64 server and client Waf builds passed. Local gameplay,
  ARMv7/iOS and remote-server device regressions remain to be tested.
- At F116: 203 regressions passed in 144.418 seconds; targeted 25 tests passed
  in 9.819 seconds. ARM64 server and cached client builds passed.
- A later client/engine regression run passed 208 tests in 142.479 seconds;
  this was not new server coverage.
- Native function-body emulation, extracted-method sanitizer tests and local
  builds are evidence at their stated boundaries, not live gameplay parity.
- Original-engine gameplay, full save/load, ARMv7/iOS device tests and the
  complete server compatibility matrix remain open. See `validation.md`.
