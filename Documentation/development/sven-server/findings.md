# Sven server reverse-engineering findings

Historical completed-step narratives have been condensed. Keep
`reference-inventory.json` and the native/local test fixtures as the detailed,
reproducible evidence. This document retains the research boundaries and
unfinished weapon work; it does not mark the entire server port complete.

## Reference identity and confidence

| Binary | SHA-256 |
| --- | --- |
| server.so | `7a980bbd4b03f7380092e45d0a7515085ffb5142e62589d87e2596e90d89d2ca` |
| server.dll | `f8be8b7ba8af2a5006127c3c36ced3717d94aec1120ef8b5678e28b23f0b07c0` |

Both references are i386. Addresses below apply only to these builds.
Do not copy private structure offsets into ARM C++ types. A string or export
name is a clue, not proof of mechanics. Labels such as
`monster_chumtoad+...` may be disassembler fallbacks for hidden functions,
not class ownership.

Confidence levels: verified static evidence, verified controlled function-body
execution, strong inference, hypothesis and unknown. Native-body tests use
Unicorn with controlled engine callbacks; the original engine/game server
was not run here. Local safety guards are independent implementation choices,
not claims that the original binaries contain the same guards.

## Completed-subset evidence index

| Finding IDs | Subject | Snapshot/test evidence and limits |
| --- | --- | --- |
| F001–F005 | DLL API, message registrations and weapon/ammo writers | callbacks, messages, wire_writers; formats are summarized in protocol.md |
| F006 | Downloader/debug references | Directory names do not prove depot ownership; symbol identities must match |
| F007–F013 | ScoreInfo/HUD, observer/clientdata, spawn/control/death and restore | player_entrypoints and extracted local method fixtures |
| F014–F021 | Rules queries, fall/relationship/damage and respawn timing/messages | rules_contract, respawn_contract; full co-op policy remains open |
| F022–F026 | Equipment targeting/default gates/save fields and ClientKill | equipment_contract; inventory-mode backend is incomplete |
| F027–F040 | Ten map-rule subsets, world bounds and callback lifetime | maprule_contracts, world_contract; not complete P6 coverage |
| F041–F055 | Loadout, GiveNamedItem, strip/remove and config reader | equipment_contract, strip_contract, map_config_contract |
| F056–F062 | Server/skill settings and armor capacity | map_config_contract, armor_contract; full config/classic API is incomplete |
| F063–F081 | Medkit, vital items, death inventory and revival | medkit_contract, vital_item_contract, death_inventory_contract |
| F082–F088 | Weapondata, revolver control/attack/idle, Eagle and reload pose | weapondata_contract, python_control_contract, eagle_contract, player_reload_contract |
| F089–F097 | Revolver classic/reload/map damage, gib flags and combat lifetime | pistol_damage_contract, multidamage_contract, player_bullet_impact_contract |
| F098–F100 | Sniper, M249/SAW and M16 server subsets | sniper_contract, m249_contract, m16_contract |
| F101–F106 | Uzi/akimbo, shared reload and split-drop | uzi_contract, reload_start_contract, reload_transfer_contract |
| F107–F110 | Minigun, heavy movement, internal buckets and tertiary | Local minigun/native tests; full native prediction/world policy remains open |
| F111–F116 | Shockrifle research and effect cores | shockrifle_contract and tests listed in validation.md; full weapon class is absent |

Important corrections retained from the historical notes:

- CurWeapon bit 4 is dual wielding, not reloading; the earlier F005
  interpretation was superseded by F104.
- IsCoOp and IsDeathmatch are not mutually exclusive in the reference rules.
- The medkit target cleanup previously labeled poison handling actually clears
  provocation/suspicion and enemy memory. Time-based poison remains separate.
- The medkit entry previously labeled Deploy was corrected to AddToPlayer.
- Native bullet IDs and local Half-Life enums are not interchangeable.
- The M249/sniper internal item bucket is 3; HUD slot 5 is a different field.

## Foundational addresses and debug references

GetEntityAPI: Linux `0x002fc204`, Windows `0x100fc140`; interface 140,
50 pointers. Tables: Linux `0x00b16640`, Windows `0x104e0c70`.
Windows registration routine: `0x1021c630–0x1021cc03`; wrapper
`0x1011e190` calls through `0x104f9dfc`. Match result stores after the
registration call, not an earlier unrelated register store.

Windows CurWeapon writer `0x102026e0` sends BYTE/SHORT/LONG/LONG;
clear writer `0x10202750` sends `(0,-1,0,0)`.
WeaponList writer is `0x10202560–0x102026d4`; WeapPickup writer
`0x102a9910` sends SHORT IDs. ScoreInfo sender `0x101fd630` writes
20 bytes with float score/health/armor; reset helper `0x101fd120`
invalidates caches after sending ResetHUD. See protocol.md for field meanings.

ELF debuglink: `sv_public.so.debug`.
Windows PDB: `server.pdb`, GUID
`F592C581-7E0E-4DB7-8F3E-0F0FFC597528`, age 19.
These names do not establish public depot availability. A future symbol file
must match GUID/age or debuglink/build identity before use.

## Current research: F111–F116, shockrifle

### Native countdown dispatch and owner timebase: F136

Linux GetWeaponData `0x0030a1f0` now executes with the actual per-weapon
writer, producing the same controlled snapshot as Windows `0x1012d200`.
Both include the item without a UseDecrement gate and do not synthesize beam
state into m_fInSpecialReload. The complete original engine is not executed.

Native weapon timebase bodies are Windows `0x1026c880–0x1026c883` (fldz/ret)
and Linux `0x00544680–0x0054468c` (zero through the x87 return convention).
The holster/StopBeam test now executes these unchanged bodies: owner attack
delay is 0.5, beam-stop attacks 0.5 and idle 2. Earlier probes replacing this
helper with a clock at 100 established arithmetic dependencies only, not the
actual absolute/relative representation. The local staged weapon's common
timers remain absolute while UseDecrement is false, but its owner gate must
follow the shared owner countdown in CLIENT_WEAPONS builds. Holster now uses
the actual local UTIL_WeaponTimeBase and is tested at map times 0/100/86400
under both build configurations. No save-field/timer migration is inferred.

The original PostThink timer block dispatches a per-weapon callback at Windows
slot +0x2b0 (`0x101facd7`) / Linux +0x2b4 (`0x004aaa8b`). Shockrifle resolves
to Windows `0x102435c0–0x1024360d` / Linux `0x004dc7b0–0x004dc80d`. It subtracts
elapsed from the auxiliary float sent as fuser1 and the low-charge decay
float, clamping each at -0.01 (Windows double `0x10423520`), including when
either starts at 1000. The auxiliary gameplay trigger is not yet established;
being a countdown does not identify it as a beam-state bit or consume timer.

Controlled native slices Windows `0x101fac0b–0x101facdd` / Linux
`0x004aa9dd–0x004aaa91` execute the common timer arithmetic and actual shock
callback. They verify the -1 primary floor, -0.001 secondary/tertiary/idle
floors, idle=1000 sentinel, and the two custom -0.01 floors. Only the six
expected floats change. These slices do not cover the whole PostThink method.

The local server-only DecrementPredictionTimers method and bounded
SvenAdvanceWeaponTimers helper provide the missing override boundary. The
default preserves the old HL pev->fuser1 decrement/sentinel. Native-style
custom overrides do not implicitly call that default. The helper validates
handles around virtual boundaries, limits traversal to existing capacity,
rejects duplicate/cyclic visits and guards same-owner reentry. A deleted
owner cannot be accessed by the remainder of PostThink after the new call.
Bad elapsed values are rejected and non-finite local timer values are floored;
these are local safety policies. Valid earlier updates are not rolled back
when a later callback invalidates the list. This adds neither a wire field
nor a full original binary-plugin C++ ABI guarantee. Factory activation and
shockrifle's countdown/snapshot migration are still pending.

### Paired manual caller and snapshot fields: F135

Pinned original manual callers are Windows `0x10200ca0–0x10200e37` and Linux
`0x004a41e2–0x004a43c4`. New controlled execution enters each caller with a
null item name, resolves the weapon through controlled lookup/GetWeaponPtr,
and executes the actual shockrifle conversion instead of mocking its result.
For primed/unprimed and successful/failed child allocation, conversion returns
null and the caller exits before dynamic_cast, reserve arithmetic, repeated
detach or box placement. The whole controlled reserve array is unchanged.
The conversion's existing detach boundary is still controlled; F134 executes
that helper/finalizer separately. This is not a full native-server session.

The named gate is inlined in the Windows caller and separate at Linux
`0x004a3c2a–0x004a3ca6`. Both use case-insensitive built-in class comparisons.
Null/empty names and weapon_shockrifle bypass the cvar gate. Other named items
query mp_dropweapons: a truncated negative integer rejects, zero permits only
weapon_minigun, and positive permits all. Paired execution covers fractional,
negative, very large and non-finite inputs, mixed case and external names.
The portable gate avoids undefined float-to-int conversion, retains existing
local multiplayer/weaponstay checks, and revalidates the owner after the cvar
callback. It changes neither RemoveAllItems nor death packing. The deliberate
early local best-weapon switch is still an adaptation, not proven native policy.

Snapshot writers: Windows `0x10246390–0x1024641a`, Linux
`0x004dc82c–0x004dc898`. Readers: Windows `0x10246420–0x1024646c`, Linux
`0x004dc898–0x004dc8f6`. Native weapon slots are Windows +0x298/+0x29c and
Linux +0x29c/+0x2a0. Output record offsets +0x38/+0x3c contain primary ammo
index/reserve, +0x40/+0x44 secondary ammo index/reserve, and +0x48 one raw word.
Tests verify untouched bytes around and inside the 88-byte record, including
NaN/sign payload preservation for that word. Reader execution only applies
primary index/reserve and the raw word, not the incoming secondary fields.
These are record offsets, not permission to copy private object layouts.

Integrated Windows GetWeaponData at `0x1012d200` invokes the actual per-weapon
writer with an 88-byte record indexed by metadata ID 28. No UseDecrement gate
is executed, and the zeroed m_fInSpecialReload remains zero even with native
beam state set. The per-weapon auxiliary word comes from Windows object +0x228
or Linux +0x234; its gameplay meaning has not been established. Do not equate
it with charge decay, beam consume time or a beam-state bit. Local absolute
timers and the existing eligibility gate are unchanged pending a complete
receiver/timing contract. Linux common snapshot execution remains next work.

Both native shockrifle UseDecrement entries return true (Windows `0x100d07b0`,
Linux `0x004dfacc`), confirmed by controlled execution through their vtable
slots +0x280/+0x284. Local false remains an explicit staging restriction, not
an equivalent native policy. Flipping it without converting timer semantics
would prematurely expose server absolute deadlines to local prediction.

### Cached analysis and standalone commit: F134

The original hashes at the top of this file are unchanged. The initial bounded
`reverse-targets.json` manifest selected three Windows/Linux function pairs:
shockrifle conversion `0x10243c50` / `0x004df8b4`, shared detach helper
`0x102a8b30` / `0x00560184`, and removal scheduler `0x102a8f40` / `0x0055acc6`.
The Windows half is decompiled in one Rizin 0.9.1/rz-ghidra 0.9.0 process.
The Linux half is disassembled and independently executed, not represented as
successful decompilation after the selected ELF probes timed out. F135 extends
the manifest with the manual callers, named gate and snapshot writer/readers.

New Unicorn tests execute the detach helpers for valid, absent, stale-serial,
free and missing-private owner handles. Valid owners receive the item through
virtual slot +0x94. Both a true and false mocked owner result are followed by
the weapon's finalizer (Windows +0x1ac, Linux +0x1b0). Finalizer execution
clears Touch/Use member-pointer storage, installs the removal Think callback,
sets its removal byte and writes nextthink = now + 0.1. Windows double
`0x104af570` is 0.1; Linux scheduling independently produces the same result.
These are controlled boundary tests, not complete original-engine execution.

The portable class now overrides the local server-only DropStandalone hook,
not the inherited destruction-oriented Drop used by strip. The helper creates
and validates the child before detaching, keeps the weapon on allocation
failure, and discards an uncommitted child on participant invalidation. The
native conversion detaches even if creation fails; retaining the item is an
intentional local failure policy, not a native-equivalence claim. Local checked
RemovePlayerItem failure likewise does not publish a child. Callback-driven
strip/deletion is respected rather than restoring removed inventory.

The committing state blocks attacks and recursive drops. A remaining-item
scan preserves another ID 28, refuses to retire a reinserted original, and
does not clear ownership on incomplete/cyclic lists. Reserve ammo is not
invented, transferred or zeroed by this operation. The old weapon is retired
with the verified 0.1-second delay; owner references clear after primed-off.
Manual caller policy, full prediction and live save/load are still open, so
the shockrifle/roach factories remain disabled.

Cached outputs live under ignored `.cache/sven-server-reverse/`. Keys include
the pinned binary, explicit bounds, analysis runner, LLVM/Rizin executables and
plugin/language hashes. Cache hits verify artifact bytes. A tool exit code or
pseudocode text is never promoted to behavioral proof. The runtime directory
is an explicit development-tool input, not a dependency of the built game.

### Manual drop and destruction must remain separate: F133

The F132 native conversion evidence below establishes a world-entity result,
not a packed weaponbox. The corresponding original manual-command caller is
not yet independently mapped; its policy is still unknown. Local source
inspection establishes that DropPlayerItem always allocated a weaponbox,
whereas RemoveAllItems calls CBasePlayerItem::Drop to schedule destruction.
Reusing that virtual for creature conversion would incorrectly spawn creatures
on strip. These are distinct operations in the portable implementation.

Added a local server-only DropStandalone result contract to the manual caller.
Not handled continues the box path after identity/link revalidation; success
or failure returns without box/ammo/switch work. No staged shock-family class
overrides it yet. This is infrastructure for the pending ownership transaction,
not evidence of a complete native command/drop/death implementation or binary
plugin ABI. Death inventory packing remains on its existing path.

The scope's box EHANDLE had no initialization before early returns. EHANDLE
has no clearing constructor in this SDK; it is now explicitly assigned NULL.
This is a portable lifetime fix, not an original-binary behavioral claim.

### Living-drop preparation and direction helper: F132

Conversion entries remain ELF `0x004df8b4` / PE `0x10243c50`, under the
pinned hashes above. Reinspection confirms origin, owner, view yaw and flag
`0x80000000` precede Spawn, then view-angle direction times 400, Touch=NULL,
activity 8 and the optional primed byte. Native detach follows that sequence
even when its factory fails; the F120 controlled conversion test retains that
observation rather than pretending a different failure policy is native.

The previously intercepted direction calls are ELF `0x00186970..0x00186a00`
and PE `0x100d6770..0x100d6815`. Both compute forward from pitch/yaw using
degree-to-radian conversion; roll is not read. PE performs fsincos directly.
ELF calls sincosf twice (PLT `0x000cd710`). Tests now execute these helpers
for six angle triples, with a controlled libm boundary on ELF; PE's actual
fsincos instructions are emulated. Positive view pitch points downward.

The new portable module prepares the typed staged shockroach using the
existing SDK edict/GetClassPtr allocation path. It checks edict exhaustion,
sets the required fields before Spawn, uses private AngleVectors output
without overwriting global vectors, and maps activity 8 to local ACT_LEAP.
SetActivity and Spawn are controlled boundaries in the weapon harness, not
proof of native model-sequence/AI parity. The shockroach's actual methods
remain covered separately by their existing tests.

A pending-child guard only removes the same entity/private identity in the
same map generation. It never removes a reused slot or a callback's new
private object. Holster/removal cancels in-progress preparation. Owner loss,
nonfinite input/output and failure leave weapon ownership, ammo and HUD
unchanged. The transient preparation state blocks recursive creation and
attacks while the child is being initialized. It does not guard a future
transaction after successful return; orchestration must own that commit.

No generic Drop override was installed. Local player.cpp RemoveAllItems
calls item->Drop to destroy stripped weapons, while DropPlayerItem uses
PackDrop/weaponbox. Neither is automatically equivalent to the original's
conversion virtual. The next slice must define the explicit drop/ownership
route and send SRPrimedOff only after the outcome is known. Current preparation
does not detach or send it, and neither shock-family factory is activated.
Do not expose a conversion path that creates a creature but leaves a usable
duplicate weapon. Process-wide private-heap exhaustion still follows the
existing SDK allocator policy; only edict creation failure is simulated here.

### Secondary entry integration: F131

Pinned PE `0x102442d0..0x102445e3` and ELF `0x004df488` are exercised by
`ShockArcsNative.run_entries`. They obtain the gun position, build basis
vectors from view+punch angles, consume five for FL_INWATER, then switch on
the beam state. State 0 with charge sets nextConsume=now and volume=450,
plays `debris/beamstart15.wav` on channel 1 followed by `weapons/lhit.wav`
on channel 6 (volume 1, attenuation 0.8, flags 0, pitch 100), sets the
weapon dmgtime=now+0.2, enters state 1 and calls the muzzle helper. It does
not call the arc helper during startup. State 1 calls the arc helper,
sets volume 450 and stops if no charge remains. Other states do not start
an attack. Empty state 0 dispatches the inherited empty-sound virtual.

The portable class now implements this control flow and invokes the tested
four-trace core. Primary waterlevel==3 spends twenty before the private,
guarded secondary dispatcher; the additional five still depends separately
on FL_INWATER. In normal engine state both conditions may hold together.
Timed continuation consumption remains independent and has no catch-up loop.

Native entry tests intercept the arc and depletion boundaries. Portable
comparison uses a future consume deadline and no-hit traces to hold the
arc resource/damage work constant. Fourteen cases compare both originals'
actual recorded outputs with the actual portable class. The four remaining
low-water cases cross native depletion; our implementation deliberately
stops after detach/removal instead of following the unchecked original tail.
Separate sanitizer tests cover those depletion paths, including the combined
twenty-plus-five cost from underwater primary.

Reentry and startup cancellation are transient, not saved state. They reset
on Spawn/Restore; primary cannot be recursively invoked by startup, trace or
sound callbacks. Holster/removal cancels in-progress secondary work without
opening reentry. Four muzzle slots use the existing bounded helper; an
allocation failure does not allocate/retry every continuation frame.

The native empty virtual resolves to PE `0x102a9bb0` / ELF `0x0055cd64`.
PE consults UseDecrement and either plays a generic runtime event or emits
`weapons/scock1.wav` on channel 0 at volume/attenuation 0.8. The staged class
still deliberately uses UseDecrement=false and the existing HLSDK generic
empty-sound gateway; that presentation is not native parity. Complete
prediction/empty-event policy must be integrated before factory activation.
Living shockroach conversion/drop, full save/load and device gameplay remain
unfinished. No remote-client behavior was changed by F131.

### Metadata, charge and primary

F129 resumes the staged weapon with primary integration. References remain
the pinned server hashes above. Disassembly of ELF 0x004df0a8..0x004df487
and PE 0x10243e60..0x102442c1 agrees with the existing Linux boundary test;
the new Windows test executes 24 reserve/water/beam combinations.

Both send an event with flags 1, the runtime fire-event index, computed muzzle
origin, zero angles and zero event parameters, then create shock_beam and set
velocity to the forward basis times 2000. Player animation is 5 (local
PLAYER_ATTACK1), weapon volume/flash are 200/512, next primary is now+0.2,
idle is now+sharedRandom(seed,10,15), and charge cost is 2. View angles alone
feed engine MakeVectors (ELF 0x005461ba -> engine slot 0x4c; PE 0x10266430
-> pointer 0x104f9d1c). Projectile angles add punch, then invert pitch.
The muzzle arithmetic is forward*16 - up*12 + right*8 under the portable
globalvars ABI. The two native tests deliberately control the basis and
factory; they do not prove live projectile collision or damage parity.

The portable creation path uses an edict/EHANDLE before DispatchSpawn instead
of trusting CBaseEntity::Create's raw post-Spawn pointer. It checks lifecycle
generation before wrapping a factory result, serial/private identity after
Spawn, and removes rejected Spawns. Allocation failure cannot crash a null
projectile; the remaining pose/timer/charge path still completes. Reentrant
primary calls are blocked by a transient latch. Map teardown/deletion/owner
changes stop further weapon/player access. Unlike native's unchecked water
tail, depletion that detaches/removes the weapon prevents secondary dispatch.

The class is still not registered: underwater secondary effects and the
continuous attack are not implemented by this slice. No placeholder secondary
override was added and no native-weapon completeness claim is made.

Verified metadata: ID 28, ammo `shock charges`, maximum 100, clip -1,
HUD slot 9/position 0, flags 6, weight 25.
`events/shockrifle.sc` and `events/shockriflebeam.sc` are separate runtime
precache registrations, not fixed event IDs.

Normal primary consumes 2 charge; underwater discharge consumes 20.
Low-charge decay consumes 1 at the <=30 threshold; it is not normal recharge.
The native helpers and primary call boundaries were tested independently.
The complete local server weapon, prediction writer and lifecycle integration
are still absent.

### Projectile core: F112–F113

| Entry | Linux | Windows |
| --- | --- | --- |
| shock_beam factory | `0x004e5592` | `0x10250660` |
| Spawn | `0x004dff26` | `0x10242b60` |
| Precache | `0x004dfec4` | `0x102430d0` |
| Touch | `0x004e0b32` | `0x102431d0` |
| FX Think | `0x004e4d18` | `0x10242c20` |

Spawn uses MOVETYPE_BOUNCEMISSILE, SOLID_BBOX, zero bounds and
`models/shock_effect.mdl`; the next Think creates two `lgtning.spr` beams
once, rather than recreating them each frame. Beam widths are 40/80,
colors 180/255/96 and 85/200/255, brightness 100/200 and noise 40/0.

Player-owned damage comes from sk_plr_shockrifle; other owners use
sk_shocktrooper_maxcharge. The latter was verified through cvar name pointers,
not guessed from its name. Impact damage flags are 0x08000100.
The low-health player branch can gib at health<=10 when RANDOM_LONG(0,5)==5.
Non-damage surfaces use sparks and ofscorch1/2/3 decals; existing decal
indices were preserved by appending local entries.

Impact sends ShkFlash with float32 x/y/z and BYTE 1, fixed 13 bytes, MSG_PVS.
The local projectile includes handle/identity guards, one-impact protection,
cleanup and reentry checks. Full shock-glow combat behavior, allocation safety,
native save format and live collision/effect parity remain open.

### Depletion: F113

Verified bodies: Linux `0x004ddfe4–0x004de467`,
Windows `0x10245ff0–0x10246382`.
SRDetonate is MSG_PVS, float32 visual origin x/y/z plus charge byte 64.
Visual origin need not equal weapon origin. Direct/radius damage, rules and
owner detach precede SRPrimedOff (MSG_ONE, one owner-index byte) and removal.
Native engine float writers must not be confused with the local quantized
WRITE_COORD path. Message formats are retained in protocol.md.

### Four-trace secondary: F114

F130 implements the private portable beam core in
`dlls/sven_shockrifle_attack.cpp`, without a factory or secondary override.
The paired oracle executes the pinned ELF 0x004de4dc and PE 0x10244600
bodies with controlled engine/combat boundaries; the actual portable class
matches their target/damage/armor/area/timer outputs across 21 cases under
ASan/UBSan. The coefficients read from ELF 0x008fa360 and PE 0x1043a184
are identical: (1,0,0), (.995,-.0995,0), (.995,.0995,0), (.995,0,.0995),
in forward/right/up order. Directions are not renormalized.

Preserve the native ascending-index redistribution operation: zero a
nonmobile trace's weight, then increment the selected trace. If a later
nonmobile trace is selected, its own zeroing discards previous increments.
One nonmobile hit in index 3 therefore receives weight 1, not 4. Both original
bodies agree. The implementation and paired comparisons preserve this edge
rather than silently replacing it with a total-weight-conserving formula.
Duplicate-hit area strength counts matching raw trace hit edicts, including
an allsolid duplicate; direct damage still skips that trace's zero weight.

A separate near-zero fraction probe (2e-8 versus 1e-8) exposes a reference-body
difference with the fixture's FPCW=0x37f: ELF x87 chooses the second mobile
target (damage 2,6), while PE
SSE rounds both `1024-(1-fraction)*1024` distances to zero and keeps the first
(damage 6,2). Portable float arithmetic retains that expression and matches
the PE result in the ARM64 sanitizer fixture. The 21-case paired comparison
does not imply bit-identical Linux/Windows behavior at all floating boundaries.
Full original-runtime FPU setup and release-compiler contraction are not tested.

The portable loop captures serial/private identity before later trace or
combat callbacks, snapshots the basis, bounds all local arrays at four, and
never dereferences old-map handles after a generation change. Invalid numeric
traces, missing registrations and stale entities fail safely. Depletion skips
the native unchecked event tail after owner detachment. A foreign MultiDamage
accumulator is not applied as this target's damage; this is not full nested
combat rollback. Area damage and muzzle startup are separately tested helpers,
not assumed equivalent just because the beam-core boundary matches.

The trace/damage helper is Linux `0x004de4dc` /
Windows `0x10244600`; secondary entry is `0x004df488` /
`0x102442d0`.

Damage is sk_plr_shockrifle_beam multiplied by trace weight; a positive map
override uses override/10 multiplied by weight. Do not divide damage by the
number of hits. Each processed trace independently clears/applies MultiDamage.
The same entity can receive four TraceAttack calls.

The friendly living-player branch adds an increment to armor up to armortype,
without multiplying that increment by trace weight. F120 resolved the native
increment's world initialization to sk_plr_shockrifle_recharge clamped to 0..20;
the staged weapon caches that value rather than guessing a constant.
The IsPlayer slot interpretation is a strong inference; IsAlive behavior was
verified. This branch is not health healing.

Damage uses strict now>dmgtime and sets now+0.2. Charge consumption uses
now>=nextConsume, consumes 1 even without a hit and sets now+0.08.
There is no overdue-frame catch-up loop.

The area helper is called once per unique target, using the first weighted
damage multiplied by that target's hit count. For the tested skill-2 case,
four normal hits give area strength 8; two hits plus two misses give 12 despite
TraceAttack totaling 8. This helper is not merely cosmetic or a direct-damage sum.

Initial secondary entry plays startup sounds, creates muzzle effects and enters
state 1; it does not immediately perform the arc attack. FL_INWATER consumes
another 5 charge on every secondary invocation, including state-1 continuation,
separately from primary's underwater discharge and the timed one-charge cost.
F130 corrects the entry oracle's Windows weapon-volume offset to +0x664 and
asserts value 450 in both originals; +0x668 was an unasserted test setup error.
Linux passes a forward vector while Windows passes aim angles to the entry
helper; the actual arc helper derives directions from global basis vectors,
so the test must not assume these arguments are identical.

### Area-hit helper and holster: F115

Area-hit: Linux `0x004dcde2`, Windows `0x10244d30`.
Holster: `0x004dd6e4` / `0x10243b20`.
Stop: `0x004dd5fe` / `0x102451b0`.

Radius is 256. Skip the owner, non-damageable entities and DEAD_DEAD targets;
DEAD_DYING is not automatically skipped. The primary-hit edict is the trace
ignore entity, not a sphere-search exclusion. Accept a clear trace or direct
target hit; an intervening obstruction suppresses extra damage and beam.
Damage is strength/1.5, without distance falloff. Partial/startsolid paths
use TraceAttack/MultiDamage; clear non-startsolid paths use TakeDamage.
See protocol.md for the beam payload.

`SvenShockRifleAreaHit` is implemented in
`dlls/sven_shockrifle_effects.h/.cpp` and included in server builds.
It validates owner/active-item/target identity, inputs and trace data;
bounds sphere traversal by maxEntities; captures the next candidate before
damage callbacks; and stops safely if a pending candidate disappears.
Invalid sprite indices suppress the beam, not valid damage.
The caller owns resource precaching.

Reentry guards allow at most eight distinct nested area calls on the main
thread. Map activation/deactivation resets guard state; generation checks stop
old scopes/callbacks from modifying new-map state. These are local defenses,
not claimed native limits or full future-script transaction guarantees.

Stop removes four valid effect handles, clears them, resets state 0, sets
primary/secondary to now+0.5 and idle to now+2. Holster also sets owner nextattack
to now+0.5, clears viewmodel and sends SRPrimedOff even for state 0/skiplocal 1.
The complete local weapon has not yet been connected to these contracts.

### Muzzle and priming: F116

Muzzle wrapper: Linux `0x004dd2fc`, Windows `0x102452c0`.
Sprite factory: `0x0036471c` / `0x1014e980`.
ItemPostFrame: `0x004df802` / `0x102456a0`.
Priming sender: Linux `0x004dd866`; Windows equivalent is inline.

The four effects are CSprite objects, not CBeam. Model:
`sprites/blueflare1.spr`; zero origin, animate=false, framerate 0,
attachments 1..4, scale 0.5, kRenderGlow, RGB 96/180/255, alpha 255,
kRenderFxNoDissipation. Native spawnflags ORs 0x8000 (corrected in F118 after
checking the save-field tables; this is not the effects field). skin stores the owner index,
body the attachment, aiment the owner edict, and movetype is MOVETYPE_FOLLOW.

Valid slots are left untouched; missing/free/serial-mismatched/private-invalid
slots are recreated. F118 resolves the previously misidentified bit through
native save tables and ObjectCaps bodies: it is the temporary spawnflag,
not an extra renderer/network effect. No new renderer behavior was added.

`SvenCreateShockRifleMuzzleSprite` implements one attachment with owner,
active-weapon, serial/private-data and generation checks before/after factory
and ENTINDEX callbacks. It shares the area helper's reentry guard and cleans up
new effects when context is lost. Four-handle ownership, reuse, cleanup and
save belong to the future weapon class. This helper is not the complete
idempotent native four-slot wrapper or proof of general allocator OOM safety.

When ammo<=30 and not already primed, ItemPostFrame sets primed and sends
SRPrimed once: owner BYTE plus four raw bytes of global-time float32.
Ammo<=0 then invokes depletion; primed effects precede the base ItemPostFrame.
Increasing ammo above 30 does not clear primed in this body.
There is no direct decay call here. Low-charge random effects, the complete
base-frame chain and full weapon integration remain unfinished.

## F117: local inventory and single-player skill setup (2026-12-09)

SevenKewp reference checkout: `eff00a72`. Its `dlls/hooks/hlds_hooks.cpp`
CmdStart and `dlls/weapon/CMP5.cpp`
are useful comparisons, but it does not provide Sven's modern MP5 zoom.
No reference source files were copied or modified.

**Verified local cause:** `CHudAmmo::Think` and slot selection used
`cl_lw != 0` alone to select native ownership. However the engine invokes
HUD_SvenWeaponData only for the Sven protocol. A local Xash server supplies
the normal clientdata weapon mask; it cannot activate that bridge. Requiring
`g_bSvenLocalWeapons` restores the legacy ownership reader without changing
prediction preference or the remote Sven wire format. This is a necessary
client-side correction at the local server/client boundary, not a server
ownership heuristic. It does not solve ownership for IDs beyond that mask.

**Verified local cause:** only CHalfLifeMultiplay's co-op constructor called
the bounded skill parser before RefreshSkillData. CHalfLifeRules did not.
The supplied engine.log reports GAME SKILL LEVEL:1, unknown `sk_healthkit`
and zero `sk_healthkit1`, alongside zero NPC/weapon skill fields. The existing
parser translates unsuffixed Sven settings to the skill-2 backend; it is now
shared with the single-player constructor. Global skills still precede map
overrides, and skill-only initialization does not apply server settings or
replace retained equipment records. Missing NPC classes are not supplied by
this correction. Zero/nonfinite healthkit healing is rejected before pickup
notification/consumption; the general TakeHealthWithLimit API is unchanged.

**Verified original boundary:** pinned server.so CmdStart at
`0x0030a87c..0x0030a8f5` handles group tracing and random_seed; it does not
read the usercmd pointer/weaponselect. Its Windows callback is `0x1012d3b0`
in the existing snapshot. Therefore a missing CmdStart weaponselect branch
is not, by itself, evidence of Sven incompatibility.

MP5 remains a separate unfinished contract: the current server always runs
the HL grenade secondary, while the native client-derived prediction has a
40-degree zoom outside classic mode. Registering a cvar alone would not
implement classic support, HUD synchronization or compatible local prediction.

## F118 — Shockrifle low-charge visual contract (2026-12-10)

Evidence uses the pinned server hashes listed in reference-inventory.json.
`test_sven_server_shock_lowcharge_native.py` executes the complete Linux
`0x004dd9b0..0x004ddfe4` and Windows `0x102459f0..0x10245fe4` low-charge
effect bodies under Unicorn, intercepting shared random, global basis setup,
gun-position query, beam creation/relink and sound emission. It does not
execute the original game, renderer, allocator or random algorithm.

**Verified within those boundaries, both builds:**

- Let `fraction = min((30 - reserve) / 5.0, 1.0)`. Continue only if a shared
  random sample in `[0,1]` is strictly less than that fraction. Thus reserve
  30 has no spark; reserves at/below 25 have the maximum probability. There
  is no extra time gate in this function; its caller controls invocation.
- The random seed is read from the owner, not generated per effect. A normal
  integer random call selects an attachment from 1 through 4.
- Compute `base = int(5 + 20 * fraction)`, then pass the integer-truncated
  shared random value in `[base, base + 30 * fraction]` as the second beam
  factory argument. It is not simply `base` or a fixed 25.
- Multiply only view pitch by 9 before the basis setup boundary. The point
  is gun position plus forward times 24 plus right times 4, with one shared
  random displacement per axis in `[-jitter,+jitter]`, where
  `jitter = 8 + 16 * fraction`. Independent controlled basis vectors verify
  the two coefficients and axis order; the real angle math is outside this
  test boundary.
- Resource: `sprites/lgtning.spr`. Raw native entvars writes are type/flags
  `0x41` at `+0x148`, owner index plus attachment in `+0x110`, scalar 50 at
  `+0x134`, integer 100 at `+0x114`, RGB `(96,180,255)` at `+0x150`, and
  removal scheduled at `now + 0.05` through `+0x104`.
- The function also writes `0x8000` at entvars `+0x1a0`. Native save tables
  independently identify this field as **spawnflags**, not effects. The
  FIELD_INTEGER/name/offset/count records are Linux `0x00b234e0` and Windows
  `0x104eddb0`; effects records at `0x00b23310` and `0x104edbe0` instead name
  offset `+0x118`. Tests read both records directly, including the field names.
  The local equivalent is `SF_BEAM_TEMPORARY` / `SF_SPRITE_TEMPORARY`; the
  local ObjectCaps implementation excludes temporary sprites from saves.
  Portable code uses named fields/constants, never these i386 offsets.
- Sprite factory constructors install vtables Linux `0x00ac54a0` and Windows
  `0x10410078`. Slot 9 resolves to `0x00364bf0` / `0x101635f0`; executing
  these native ObjectCaps bodies returns `0x80000000` if and only if
  spawnflags contains `0x8000`, independent of effects. The metadata test
  also exercises these bodies for six spawnflag and four effect masks per
  binary. This confirms the temporary/non-save policy, not just its name.
- After the beam attempt, a separate shared random `[0,1]` sample strictly
  greater than the double constant 0.7 permits a sound. Choose one of
  `buttons/spark1.wav` through `spark6.wav` with ordinary integer random;
  channel 0, volume 1, attenuation 0.8, flags 0 and pitch
  `int(100 + 20 * fraction)`. Beam allocation failure does not suppress this
  sound branch. All six paths were read directly from the native table;
  the emulated selection deliberately exercises its last entry.

No low-charge spark helper was added yet: the complete weapon still needs
correct precaching, owner/lifecycle validation, primed state and safe effect
scheduling. Native postframe can invoke effects
after depletion; a portable implementation must revalidate ownership rather
than assuming a pre-depletion pointer is still usable. The existing muzzle
helper's incorrect `effects |= 0x8000` was corrected to
`spawnflags |= SF_SPRITE_TEMPORARY`; existing effect bits and unrelated
spawnflags are preserved. Extracted-method sanitizer tests verify the actual
sprite ObjectCaps behavior as well as helper writes and handle guards. The
area helper retains its previous scope. MP5 modern/classic synchronization
is independently still pending; this investigation does not enable classic
mode or change remote-server prediction.

## F119 — Local low-charge effect helper (2026-12-10)

The F118 contract is now implemented by `SvenShockRifleLowChargeEffects` in
the existing server effects module. `SvenPrecacheShockRifleEffects` supplies
the two sprite resources and six native spark sounds for the future weapon's
Precache phase. The helper is deliberately not called globally or exposed
as a placeholder weapon factory.

Native field metadata distinguishes animtime `+0x134`, framerate `+0x138`,
scale `+0x144` and renderamt `+0x14c`. The native constant 50 is therefore
implemented with `SetScrollRate(50)`, not a 50 FPS animation or opacity.
The beam's `0x40` flag is the actual SDK `BEAM_FSHADEIN`. Its point-to-owner
endpoint uses the existing 12-bit entity/4-bit attachment encoding, checked
before packing. Native brightness remains the beam factory's default.

The existing lifecycle/reentry scope is shared by area, muzzle and spark
helpers. Serial/private-data checked handles are revalidated after external
boundaries; callbacks that strip/destroy the weapon, change the owner/ammo,
or reset the map stop subsequent work. An effect already created in the same
generation is removed when its owning context becomes invalid. A lifecycle
reset does not remove a possibly reused new-map entity. Invalid/dead owners,
out-of-range ammo/index values and nonfinite numeric state are rejected.
These are explicit portable safety policies, not claims that the native
functions contained equivalent guards.

There is no new ammo authority, ownership heuristic, damage callback or
network parser. The helper allocates at most one beam per call, with the
native 50 ms expiry; caller timing still belongs to the future weapon's
ItemPostFrame implementation. Sound may still occur when allocation fails,
as independently verified in both native bodies. Priming/depletion and
world/drop policy remain separate unfinished work.

## F120 — World/conversion contract and muzzle ownership (2026-12-10)

Pinned original server hashes are unchanged. New tests execute complete
native weapon spawn and conversion bodies with explicitly controlled engine
boundaries; no original game session or native NPC AI was executed.

**World spawn:** Linux `0x004dcb0a`, Windows `0x102438c0` precache, request the
mapped `models/w_shock_rifle.mdl`, set ID 28/default charge 100, capture the
map damage field and enter the native fall-init boundary. The cached recharge
value is clamped to 0..20 from `sk_plr_shockrifle_recharge`. Tests cover six
finite settings including both sides of that clamp. The field is not named
an armor capacity just because it is used near later armor handling.

Native weapon vtables are Linux `0x00ae3fb0` / Windows `0x1043ac34`.
Linux slot 137 (`0x004dfac6`) and Windows slot 136 (`0x1014a650`) return the
internal item bucket **4**, independently of GetItemInfo's HUD slot **9**.
Both slot-9 ObjectCaps bodies return **8** (the local impulse-use cap value).
The caps result alone does not implement the Use/pickup handler. Do not store
this weapon in a local six-bucket array at index 9.

**Conversion/drop-like virtual:** Linux slot 139 (`0x004df8b4`), Windows slot
138 (`0x10243c50`) invokes the `monster_shockroach` class factory, not a
weaponbox. Export thunks `0x004dc116` / `0x10247420` independently jump to
the same factory addresses `0x004dc184` / `0x10250750` used by this method.

Before the spawned object's virtual Spawn call, it receives the player's
origin, owner edict, view yaw and raw spawnflag `0x80000000`. The method then
passes owner view angles to a direction helper and multiplies its output by
400, clears the touch member callback and requests activity value 8. The
direction helper and activity implementation are controlled test boundaries;
this test does not simulate their physics or animation. When the weapon is
primed, an additional native roach state byte is set and SRPrimedOff is sent
to the owner. Native detach is called at the end and the method returns zero,
even if the mocked factory returns null. A future portable allocation-failure
policy must be explicit, not disguised as successful native AI behavior.

The shockroach spawn/pickup/primed AI must therefore be implemented before
this route can be fully connected. SevenKewp `eff00a72` supplies useful
structure, but its CShockRifle starts with 10 charges and recharges ammo;
copying it would not reproduce the native 100-charge priming/depletion path.
No reference source or binary was copied into the runtime for this slice.

**Local muzzle lifecycle:** `SvenEnsureShockRifleMuzzleSprites` accepts a
caller-owned, zero-initialized four-EHANDLE array. Valid private-data slots
are left unchanged; missing/free/killed/serial-invalid slots are recreated.
Partial allocation failure keeps successful slots available for retry.
Context loss removes effects created by the current call without stealing
another callback's published replacement. A weapon's existing effects still
belong to its future holster/remove implementation.

`SvenRemoveShockRifleMuzzleSprites` snapshots and clears all four caller
handles before the first removal. It works only on that snapshot afterwards,
so callbacks may delete the weapon/member array or repopulate it safely.
Serial checks and map-generation checks prevent removal of reused entities.
The single-sprite factory now checks the lifecycle generation before touching
its returned pointer: a level reset can have freed that object already.
All new temporary EHANDLE arrays are explicitly value-initialized because
this SDK's EHANDLE has no default constructor that clears its members.

The real-method sanitizer fixture covers four-slot properties, unchanged
valid reuse, stale/partial/failing slots, successful retries, callback deletion
of heap-resident member arrays, recursive ensure/removal, new-slot publication,
duplicate handles and a reset that actually frees both the weapon and freshly
created sprites. The complete weapon class and live save/load remain pending.

## F121 — Shockroach normal combat foundations (2026-12-10)

Pinned original server hashes are unchanged. The factory constructors install
vtables Linux `0x00ae3c48` / Windows `0x1043aef8`; this identifies the class
independently of nearby export-name labels in disassembly. No original
engine session was run. Evidence below distinguishes full body emulation
with mocked engine boundaries from still-open AI and pickup interpretation.

**Verified by paired-body execution:** Spawn Linux `0x004db308` / Windows
`0x10246470` uses `models/w_shock_rifle.mdl`, bounds (-12,-12,0)..(12,12,24),
SOLID_SLIDEBOX, MOVETYPE_STEP, blood color 195, view height 20, FOV 0.5,
MONSTERSTATE_NONE and a schedule deadline at now + **20 seconds**. Zero map
health is replaced by the headcrab-health skill value; nonzero health is
preserved. The native custom-model resolver, model/size setters, Precache
and MonsterInit are controlled boundaries, not fully executed subsystems.
ObjectCaps returns 10 (impulse-use plus across-transition).

Range check Linux `0x004dafca` / Windows `0x102470a0` requires FL_ONGROUND,
distance <=256 and a float dot promoted against the double literal 0.65.
Consequently float32(0.65) itself is slightly below the double threshold;
the next higher test value passes. Secondary range attack returns false.
Yaw setters `0x004dafb8` / `0x102469d0` write 270; Center helpers
`0x004daf4c` / `0x10246ab0` target origin + (0,0,6).

Animation event 2, Linux `0x004dba94` / Windows `0x10246cf0`, clears grounded
state, raises origin by 1, and computes an aimed jump using gravity >=1,
height >=16, sqrt(2*gravity*height), a maximum vector length of 650 and a
two-second attack deadline. No valid enemy uses forward.x/forward.y/up.z
times 350. Tests execute complete native bodies for valid, absent and stale
enemy handles, short and long trajectories, with controlled MakeVectors,
origin, RNG, gravity and sound boundaries. This does not execute collision
physics or model animation events. Both jump sounds are real resource names.

LeapTouch Linux `0x004db966` / Windows `0x102469e0` ignores non-damageable
or same-class entities without clearing touch. A different damageable entity
clears touch, but only an airborne roach emits the bite and applies headcrab
bite damage with DMG_SLASH. Native damage callbacks are mocked. The local
core deliberately clears touch before callbacks, rather than after damage,
to prevent repeated bites through callback reentry. It also checks handle
serial/private identity around callbacks and rejects nonfinite jump input.
The jump arithmetic uses double intermediates for overflow safety; ordinary
native inputs agree within 0.001 units, not bit-identical floating-point math.

**Not ported yet:** native Use (`0x004db6f6` / `0x102470f0`) includes a helper
that reads the player's active weapon state byte; it is **not evidence of a
simple HasNamedPlayerItem check**. Gift flags, the base grant and removal path
still need independent execution before implementing pickup. Native schedule
tables at Linux `0x00b1fca4`, `0x00b1fcb8`, `0x00b1fce0` name SRThrowDie,
SRDetonate and SRRangeAttack1. Their 0.1/0.6-second waits and primed death
virtuals are research evidence, not completed portable behavior. The local
class saves its 20-second deadline but does not yet consume it in selection.
Neither its factory nor a full weapon_shockrifle is registered. This avoids
exposing an ordinary headcrab alias or silently deleting a failed pickup.

SevenKewp eff00a72 was inspected only as a structural reference. Its 4-unit
bounds, initial FLY movement, first-seconds policy and different yaw speed
must not replace the independently observed native values. It cannot supply
the complete original shockrifle/roach state machine unchanged.

## F122 — Shockroach death schedules and enum translation (2026-12-10)

Pinned original hashes are unchanged. Paired native base selector bodies
Linux `0x0034632a` / Windows `0x101387e0` return schedule names **Range Attack1**
for native type **25**, and **Die** for native type **34**. These values must
not be copied into the local SCHEDULE_TYPE enum. In particular the 34 branch
in the roach selector is a death branch, not another ranged-attack request.
The F121 normal attack schedule was staged; it did not yet implement this
death selection. Task numbers and schedule-type numbers are separate enums.

The roach selectors `0x004db776` / `0x10247380` were executed across 72
cases per binary: three types, primed/unprimed, grounded/airborne, presence
or absence of the groundentity pointer, and before/at/after the deadline.
The actual native base selector is first executed to identify enum meanings;
its later calls are controlled boundaries for checking the delegated type.
Native tables and task lists are read independently in both binaries:

| Schedule | Linux / Windows table | Tasks |
| --- | --- | --- |
| SRRangeAttack1 | `0x00b1fce0` / `0x104eb818` | stop, face, ranged attack, idle, face, random wait 0.5 |
| SRThrowDie | `0x00b1fca4` / `0x104eb8a4` | stop, wait 0.1, die |
| SRDetonate | `0x00b1fcb8` / `0x104eb878` | stop, wait 0.6, native custom task 115 |

Range Attack1 always selects the custom range schedule. Die while primed
selects SRDetonate. Nonprimed Die while airborne and with no groundentity
selects SRThrowDie. Remaining requests at now >= spawn+20 delegate to base
Die; earlier requests delegate unchanged. This is selection-time expiry,
not an unconditional Think that interrupts every running task at exactly
20 seconds. The groundentity pointer is distinct from the owner pointer;
owner attribution was independently observed in the weapon conversion and
roach detonation paths.

The portable class now uses local SCHED_*/TASK_* names and a custom task at
LAST_COMMON_TASK+1. Primed task startup selects ACT_RANGE_ATTACK1 and the
detonation touch; the falling phase invokes Killed with GIB_NEVER. The raw
native task value 115 does not appear in the portable implementation. The
normal, thrown-death and detonation schedules all participate in the local
custom-schedule table for save lookup. Full scheduler/save-load playback
still needs live validation; extracted-method tests are not that playback.

## F123 — Primed detonation and pickup boundaries (2026-12-10)

**Detonation:** paired complete bodies Linux `0x004dbe08` / Windows
`0x10247180` are executed with explicit engine, classification, direct/radius
damage and base-Killed boundaries. First entry marks an explosion latch,
clears modelindex/touch/takedamage, schedules SUB_Remove for now+0.1, applies
direct damage to a damageable different-class target, performs radius
damage, sends SRDetonate to PVS, then calls base Killed with GIB_NEVER.
Direct and radius attackers come from the roach's owner edict vars; the
attacker passed to base Killed is the explicit caller argument instead.
Owner private C++ data is not required merely to retain an edict's vars.

Both damage calls use **0x1100 = SHOCK | NEVERGIB**, not BLAST and not the
weapon-depletion path's 0x08001100. Skill sources are
`sk_shockroach_dmg_xpl_touch` / `sk_shockroach_dmg_xpl_splash`; radius is
2.5*splash damage. The native message is 13 bytes: raw float32 origin x/y/z
and charge byte 64. Tests compare all bytes for a fractional/negative/large
origin, different-class and same-class targets, non-damageable targets and
repeated entry. The repeated native entry skips effects but calls base Killed
again. The local safety policy makes the entire transaction idempotent,
including base death, to avoid duplicate callbacks through reentry.

Portable changes register SRDetonate at runtime with size 13 and register
the two unsuffixed damage cvars with the existing server skill-config path.
The class saves its primed/exploded flags and deadline, checks participant
identity around callbacks, and rejects nonfinite/negative damage and an
overflowed radius. A readonly generation query reuses the already existing
shockrifle lifecycle reset in ServerActivate/Deactivate. A changed generation
stops work before dereferencing EHANDLE memory from a freed old map. The
sanitizer fixture actually frees the old roach and its edict in that case.

The native roach precache names `weapons/shock_discharge.wav` and
`sprites/blueflare1.spr` at Linux `0x008fa0de` / `0x008fa0fa`. The portable
precache also includes `weapons/shock_discharge2.wav` and `sprites/lgtning.spr`
used by the existing local SRDetonate reader. These are client-contract
resources, not a claim that the native roach directly precaches every one
of them. Resources are precached once through entity Precache, not scanned
or loaded on each think. No client reader/rendering code changed.

**Pickup research:** complete native Use bodies `0x004db6f6` / `0x102470f0`
and the actual active-item query `0x004a6d3e` / `0x10205e10` run together.
Dead roaches, airborne roaches, non-player activators, and a valid active
weapon with its use-block byte set do not grant. Missing/stale/free active
weapon handles yield an unblocked query. Accepted calls invoke native grant
with weapon_shockrifle, flags **0x5000**, and final argument zero, then remove
the roach even when a mocked grant returns zero. This confirms it is not a
HasNamedPlayerItem ownership test; the broader native meaning of that byte
and all grant-flag semantics are still open.

The local void GiveNamedItem API does not expose a successful attachment
transaction and can leave an unaccepted item in the world. Blindly calling
it repeatedly from Use or deleting the roach on that assumption would create
duplication/loss risks. A reusable success-aware grant adapter, active-item
contract and the actual local shockrifle are therefore required before the
roach factory is registered. No placeholder factory, guessed weapon flag or
new client ownership heuristic was introduced.

Limits: the common RadiusDamage and base monster Killed implementations are
controlled test boundaries, not fully executed here. Their own arbitrary
callback/reentry safety, live physics/model animation, saved scheduler
restoration and ARMv7/iOS device parity are not proven by this slice.
The full shockrifle and other remaining Sven weapons are not completed.

## F124 — success-aware new-weapon grant foundation

References remain the pinned server hashes listed above. Native execution
now covers the **post-touch tail**, Linux `0x004a0750` and Windows
`0x102020ff`, with the remove helper as a controlled boundary at
`0x0054b12c` / `0x1026a8c0`. Six owner/item states per binary verify removal
for a missing, stale, free or private-data-less owner, retention for a valid
owner, and no removal for a null item query result. This test begins after
the actual spawn/touch calls; it does not execute the full grant method or
establish a returned success code. An EAX value mocked in the previous Use
test is not evidence that the original grant API returns a boolean.

The portable `SvenTryGiveNewWeapon` has a deliberately narrower contract:
canonical registered weapon names only, and **new ownership only**. Existing
ownership is rejected before creating a gift; duplicate ammo conversion and
the native grant flags are not guessed. It runs the existing factory,
DispatchSpawn and DispatchTouch paths, then requires the exact created item
in the existing player inventory with owner/aiment attachment intact. No
weapon bit, ammo increase or matching classname alone can report success.
No downcast of an unknown factory object or new item virtual/ABI slot is
needed. Legacy GiveNamedItem, AddPlayerItem and DefaultTouch are unchanged.

A rejected unattached gift is removed only if its serial/private identity is
still the one created by this call. Linked, foreign-attached, replaced or
reused entities are conservatively retained, not rolled back. This is not
an atomic rollback API: arbitrary game callbacks can have their own effects.
Inventory traversal is bounded by the map entity budget and assumes list
nodes obey the existing SDK lifetime invariant; it cannot safely repair an
arbitrary dangling C++ pointer already stored in that list. A malformed
cycle/owner link rejects the grant rather than claiming success.

The eight-entry synchronous scope excludes same-player reentry, including
when other nested players occupy earlier slots. Lifecycle generation reset
at ServerActivate/Deactivate prevents old transactions touching a freed map
or clearing new-map scope entries. Work happens only on an explicit grant,
not every frame; there is no filesystem scan or new network message.

This foundation is intentionally not wired into the staged roach until its
active-item policy and real shockrifle dependency are implemented. The
unregistered factory remains unregistered; live pickup/save/load and device
parity are still open. No existing client or GitLab behavior was changed.

## F125 — named exclusive-hold field and staged roach Use

The unknown active-item byte is now named by independent native property
metadata, not a string-only inference. Linux property-registration slices
`0x002396ec` / `0x00263c8a` associate offset 0x1e4 with the declaration
`bool m_bExclusiveHold` at `0x008b8045`. Windows slices `0x103060eb` /
`0x103067ab` associate the same declaration (`0x1047d7c8`) with offset 0x1d4.
These are exactly the offsets read by the already executed active-item query.
Windows' adjacent property description says the held item must remain
selected and no more than one such item may be carried. The local field is
a portable saved BOOL, not a copied byte offset or a new wire field.

The staged PickupUse now checks the original live/grounded/player gate and
the active item's exclusive-hold property before calling the F124 adapter.
It removes the roach only on a proven new attachment. Unlike the native
unconditional removal after the grant boundary, this conservative local
policy preserves the roach if allocation, game rules or pickup fails. Same
roach reentry is excluded; deletion/replacement of the roach or activator
stops later state access. A deleted player cannot permanently latch the
roach's pickup-in-progress state; another user can retry.

Installation follows MonsterInit. The actual local base MonsterInit sets
MonsterUse, and native spawn `0x004db440–0x004db44f` installs the roach handler
after its base initialization. The fixture models that overwrite rather
than hiding it behind a no-op base initializer. Installing before it would
silently disable pickup. Map-generation checks protect the post-init write.

No complete exclusive-hold selection/drop subsystem or script VM was added.
No factory is registered yet: the full server shockrifle remains absent,
so the registry-gated grant correctly fails rather than spawning a fake
weapon. Full native grant-flag meanings, live pickup, model/physics and
save/load comparisons are not established by these tests.

## F126 — shockroach schedule boundary, landing and persistence

Both native ChangeSchedule bodies (`server.so 0x004dc0c6`, `server.dll
0x10247320`, same pinned hashes) run with controlled base-selector boundaries
at `0x004c7cf6` / `0x10221480`. Selection of the detonation table sets the
primed flag **before** dispatching to the base; other schedules preserve it.
The previous local task-start priming left an unprimed window during the
schedule's wait. Making ChangeSchedule virtual only in the local server
declaration allows the override to run through real base-class dispatch;
native offsets are not used in local code. A null local request is rejected
instead of reaching the base ASSERT. This changes the local server C++
vtable, not a network structure; native binary-plugin ABI is not claimed.

Native StartTask/RunTask (`0x004db812` / `0x004db57e` and `0x10246900` /
`0x102467b0`) contain a separate landing branch, numeric task 114: StartTask
waits, and RunTask completes on either groundentity or FL_ONGROUND, unless
the task-failed condition is set. The paired RunTask execution tests all
eight ground/failure combinations per binary. The local task receives its
own LAST_COMMON_TASK-relative ID; it is not raw native 114. It is not added
to the three verified tables because none contains it.

The other native special branch, task 90, is **TASK_WAIT_FOR_MOVEMENT_AP**,
not stock TASK_WAIT_FOR_MOVEMENT (native 89). Windows enum registration at
`0x1030ea88` names it via `0x10474b6c`; it treats waterlevel/airborne movement
before falling back to base RunTask. That common Sven AI task is not yet a
local shared-AI feature and must not be silently mapped to stock task 89.
None of the three verified roach tables uses it. Its full engine/AI role
remains P8 work, rather than a guessed extra roach schedule.

Portable Save/Restore now executes the real local method bodies in the
sanitizer harness, with typed field-copy/time-rebase boundaries instead of
a no-op save macro. The same three own fields are retained; the transient
pickup latch is not persisted and is cleared after a valid ReadFields return.
Base/field failures propagate, nonfinite restored deadlines fail, and deleted
or old-map objects do not receive subsequent writes. Tests cover a rebased
20-second deadline, primed state, no replay of an already-exploded roach,
and deletion in base/own save/restore callbacks. This is not original binary
save compatibility or a test of the actual engine serializer.

Ambient sound selection now guards both RNG callbacks before issuing a sound,
and bite damage rejects nonfinite/nonpositive skill values. The combined
pickup fixture executes the actual PickupUse and actual checked grant bodies
together with a test-only weapon factory/Spawn/Touch boundary. It checks
rejection/cleanup, retry/success, exact inventory attachment, duplicate,
exclusive hold, absent registration and failed Spawn. No production dummy
weapon, enabled incomplete factory, client or GitLab edits were introduced.

Completion limit: the concrete server weapon_shockrifle class and its complete
grant/drop/priming path remain necessary for real roach pickup and return.
The roach-specific tested subset is not advertised as fully playable while
that dependency and common NPC live/save/physics validation remain open.

## F128 — shockrifle postframe, idle and depletion integration

Pinned original hashes are unchanged. Existing paired body tests execute
postframe `0x004df802` / `0x102456a0` and depletion `0x004ddfe4` /
`0x10245ff0`. F128 connects those contracts to the staged class, not an enabled
factory. Postframe marks primed before sending owner BYTE/time float bits at
<=30 charges; the flag remains sticky. Empty weapons deplete instead of
continuing into base attack dispatch. This early return is a local lifetime
safeguard; the isolated native test replaces depletion with a returning stub
and therefore observes subsequent effects/base dispatch, not real removal.

Depletion sends SRDetonate at gun+forward*16-up*12+right*8, then owner direct
damage and weapon-origin radius damage with flags 0x08001100. Valid positive
skill damage is used; nonfinite/negative damage is rejected. Local gameplay
adapts the native switch/detach boundary to GetNextBestWeapon and checked
RemovePlayerItem(this,true). The local player API does not itself clear the
ownership bit: a bounded remaining-item scan preserves a replacement ID 28,
otherwise clears it. Removal is scheduled at current time, then primed-off
is sent before owner references are cleared. A saved depletion latch prevents
double damage/reentry; engine save/load is still not live-tested.

New paired idle execution at `0x004defac` / `0x10245810` proves stop -> decay
-> deadline -> random -> animation. The random comparison constant is **0.75**
(ELF `0x0089551c`, PE `0x103f2e58`), not the assumed 0.8. Above it the native
animation is 0 for 3.75 seconds; otherwise 4 for 2.5. The oracle covers both
beam states, three deadlines and six random samples, including the boundary.
The portable class test checks the same threshold plus depletion during decay
even when the idle animation deadline has not expired. Stable client prediction
is intentionally unchanged pending a separate original-client comparison.

**Correction to earlier discharge wording:** primary's underwater branch first
consumes 20 charges, then calls the secondary virtual slot. ELF call
`0x004df45d` uses slot 0x264, which resolves in vtable `0x00ae3fb0` to
`0x004df488`. PE call `0x10243eb0` uses slot 0x260 of `0x1043ac34`, resolving
to `0x102442d0`. The earlier primary oracle controlled this boundary under
the name discharge. It proves the first cost and dispatch, not the combined
cost or effects of the actual nested secondary. This is now named secondary
in that oracle; full primary/secondary integration remains the next work.

## F127 — staged concrete shockrifle world/ownership/charge/holster core

The new CSvenShockRifle is compiled but deliberately has no entity factory.
It is a partial concrete implementation, not a fully playable weapon with
inherited no-op attacks exposed to maps. Existing pinned metadata/world and
holster tests remain the reference: world Spawn `0x004dcb0a` / `0x102438c0`,
metadata `0x004dc710` / `0x102434d0`, holster `0x004dd6e4` / `0x10243b20`,
beam stop `0x004dd5fe` / `0x102451b0`. The complete local class is compiled
in a sanitizer fixture, rather than only testing a copied arithmetic model.

World setup uses ID 28, exclusive hold, 100 default charges, no magazine,
HUD slot 9/position 0 versus internal bucket 4, flags 6 and weight 25.
Native model paths and all fourteen directly listed native sounds are covered
through the new precache list plus the existing spark helper. The extra
shock_discharge.wav is already required by the local roach path. Existing
map model overrides are precached/preserved; generic replacement tables are
not newly implemented. Entity precache requests remain roach then projectile,
and the two runtime events keep their original names. A precache callback
cannot publish event handles into an already destroyed old-map weapon.

**Recharge is armor, not ammo:** native Spawn stores the clamped 0..20
sk_plr_shockrifle_recharge value at `+0x270` / `+0x264`. The independently
executed four-arc helper reads that same field as the armor increment; it
does not regenerate shock charges. The local name m_flArmorRecharge reflects
that consumer. The cvar and sk_plr_shockrifle_beam are now registered for the
existing skill-config loader, without adding an ammo-regeneration loop.

SpendCharges is a pure counter/depletion-transition kernel: positive charges
are reduced with zero saturation; only a positive-to-zero transition returns
true. It does **not** substitute a no-op for native depletion: callers must
later connect that result to the still-unimplemented explosion. DecayCharge
uses the native <=30 gate, strict now>deadline, one decrement per invocation,
and next deadline now+0.05+remaining/60. No catch-up loop or reload is added.
The fixture exercises the same reserve/cost/deadline matrices as the paired
native charge/decay tests, with invalid owner/index and nonpositive cost guards.

Deploy `server.dll 0x102439a0` sends SRPrimed(owner, zero float bits) if empty,
then resolves models and uses DefaultDeploy animation 2 with extension bow.
The local subset uses the verified default model paths. Holster preserves
the native off-message even for skiplocal=1, owner next-attack +0.5 and viewmodel
clearing; an active beam is stopped, its four muzzle handles cleaned and its
attack/idle deadlines set to +0.5/+2. Muzzle cleanup uses the existing tested
helper; its boundary is controlled in the new whole-class fixture.

Identity checks are static methods. Calling a nonstatic member on a deleted
polymorphic object just to validate its lifetime would itself be invalid
before reaching the guard. Owner/weapon deletion, serial/private identity,
map reset and actual old-edict deallocation are tested around these boundaries.
Own Save/Restore fields include owner/muzzles, priming/beam state, damage and
armor override, consume/decay deadlines and server absolute attack/idle timers.
The fixture checks result/invalid-state handling and field round trips; actual
engine handle/time serialization and live save/load remain untested.

SRPrimed(5) and SRPrimedOff(1) registrations now exist; no message ID is fixed.
The full primed postframe sender, both attacks, depletion/detach, living drop,
complete pickup presentation and prediction remain open. No original remote
client behavior or GitLab checkout was modified. Do not register this class
or the roach factory until those missing behaviors are actually connected.

## Next research and validation

### Optional client follow-up: scoreboard badges (2026-12-09)

Initial status on December 9: investigated, not implemented. The user prefers
leaving this optional feature absent over risking the stable client. The
December 10 follow-up below supersedes that initial implementation status.

Reference client.dll SHA-256:
`f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6`.
Verified static call paths in that image:

- `0x10030958..0x10030962` hooks ClExtrasInfo to `0x10032930`.
- The handler reads an encrypted record through `0x10076ee0`, obtains the
  connection-dependent context through `0x10031530` (selector 1), and calls
  the decrypt/validation path at `0x100766a0`.
- The envelope reader `0x10076ee0` reads three positive LONG lengths and
  their associated data buffers; one length must equal the digester size.
  These lengths must not be trusted for unbounded allocation in a port.
- `0x10076869..0x100768f5` recalculates and compares the encrypted-data
  digest before authenticated decryption. `0x10076a41..0x10076a59` requires
  the decryption filter's integrity result. Neither check may be bypassed.
- Only after successful decoding does `0x10032b3b..0x10032b7a` accept five
  text fields, validate player index 1..32 and role -1..6, then store the role
  at native extra-player-info offset 0x54 (stride 0x5c). These native offsets
  describe evidence, not portable C++ struct layout.
- ScoreInfo's show-privilege byte is a visibility gate, not the role itself.
  Drawing at `0x10068a3b..0x10068a9e` requires that gate and role 1..6, then
  selects donor 1/2/3, contributor, artist or developer respectively.

The December 9 local HUD had icons and a visibility gate but a consume-only
ClExtrasInfo handler. This was a real client implementation gap, not evidence
that a particular server had no donors. Server-local donation ranks need not
be official Sven badges.

The rendering cost is small; this was not rejected as an FPS optimization.
The remaining work is independently identifying/testing the complete key
derivation, cipher and authenticated envelope, providing a portable bounded
backend, and checking disconnect/changelevel/player-slot reuse. Do not infer
roles from the visibility byte, hardcode SteamIDs or accept arbitrary
plaintext in place of the envelope.

### December 10 follow-up: isolated badge decoder

Implemented a bounded, optional decoder using the engine's existing Mbed TLS
library. No additional crypto dependency or Steam login/TLS initialization
was added. GetNativeObject("SvenBadgeDecoder001") provides a versioned
read-only interface; old engines or builds without Mbed TLS simply lack it.
No engine/client callback table was enlarged. The normal usermessage parser,
signon, authentication, retries and disconnect paths are unchanged.

New independent evidence in the same pinned client.dll:

- Constructor `0x1000a680` installs SHA256 at context+0x200 (vtable
  `0x1011d47c`) and GCM_Final<Rijndael,...,false> at context+0x140
  (vtable `0x1011dbcc`). Their MSVC RTTI identifies the algorithms.
- Selector 1 in `0x10031530` hashes the exact text
  `serverByte\nserverName\nserverLong\nmapBasename\nserverString` with SHA-256.
  The map helper strips the extension/path from a 42-byte buffer; the
  ClServerInfo string has a 44-byte buffer. The SHA-256 output is a raw
  32-byte AES key, not hex or a Steam login key.
  The original hostname buffer is 128 bytes; a separate bounded ServerName
  capture avoids using the local UI's shorter 64-byte display buffer as key
  material. This does not change UI layout or the normal hostname display.
- The actual `0x10076ee0` reader is emulated in the regression suite. It
  establishes the field order: plaintext length LONG; plaintext-digest
  length LONG and digest; ciphertext length LONG and ciphertext; encrypted
  digest length LONG and digest. Both digest lengths are 32. The earlier
  generic description of three buffer lengths did not establish this order.
- `0x10076832..0x1007683c` passes the plaintext digest as the 32-byte GCM IV.
  `0x100769bc..0x100769d3` constructs AuthenticatedDecryptionFilter with
  flags 16, truncated digest size 12, padding 5. Crypto++'s public
  [filter declaration](https://github.com/weidai11/cryptopp/blob/master/filters.h)
  identifies flags 16 as THROW_EXCEPTION with MAC_AT_END. The first 12 bytes
  are supplied separately to the same default channel, not used as a nonce.
  The message is ciphertext followed by a 12-byte authentication tag.
- The encrypted digest is SHA-256 of ciphertext plus tag. Integrity must
  pass before accepting the decoded five-field player/role text.

The implementation limits packet/context/plaintext lengths to 2048/511/512
bytes, uses bytewise little-endian LONG reads, authenticates the GCM tag and
never commits a partial record. Unknown roles, lengths, missing metadata,
unsupported API versions and authentication failures return without commands,
disconnects or default console output. No entropy gathering or network work
is started by the badge decoder. Decryption runs only on received records,
not every rendered frame.

The HUD stores the role against the current slot's name and unique-ID snapshot;
it discards the badge when that identity changes or the HUD player table is
reset. Repeated identical ClServerInfo does not erase existing badges. HUD
reset retains the context header because it may arrive before InitHUD during
signon; a changed header clears role caches and subsequent decoding uses the
current server name/map. Rendering still requires ScoreInfo's visibility gate.

Validation: the original reader and key-format function are emulated with
explicit allocation/crypto/engine boundaries. The actual bundled GCM/SHA256
decoder passes independently generated OpenSSL messages under ASan/UBSan,
including every player/role, wrong keys, altered digests/tags, truncation,
oversized fields and 10,000 malformed packets. A separate actual-client-source
fixture covers API absence/version mismatch, slot reuse, context changes and
InitHUD ordering without gameplay-state mutation. Original full crypto execution
and live sbmesh badge appearance remain unverified; these tests are not a claim
of on-device/end-to-end parity.

First close the MP5 modern/classic synchronization gap exposed by local tests.
For shockrifle, continue low-charge effects, internal item bucket and world/drop
policy before assembling the full weapon state machine. Retain stable remote
client behavior.
Do not register an incomplete no-op weapon or claim native prediction support.

General unfinished areas also include complete config/replacement/save behavior,
all entity/AI families, remaining weapons, extended ownership, arbitrary nested
damage isolation, and live/mobile regression coverage. AngelScript and optional
Steam/P2P hosting remain later phases. See progress.md and validation.md.
