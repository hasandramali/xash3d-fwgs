# Sven server scope inventory

The server rewrite is partial. Completed historical work is summarized here;
machine-readable evidence remains in `reference-inventory.json`.

## Reproduce the snapshot

```sh
python scripts/sven_server_inventory.py
python scripts/tests/test_sven_server_foundations.py -v
```

The inventory tool uses the Python standard library, `llvm-nm` and
`llvm-objdump`; it does not execute the reference binaries. Hash mismatches
are rejected rather than silently reusing addresses from another build.
Use `--hlsdk-dir` for a checkout whose SDK path differs.

The snapshot includes binary identities/exports, local entity registrations,
50 callback slots, 85 message registrations, bounded disassembly and individual
weapon/rule/config contracts. Message registration entries are not universal
runtime message IDs.

## Initial entity counts

F136 adds the server-only extra prediction-timer callback with bounded
PostThink dispatch, fixes the staged shockrifle owner holster gate and
executes both native common snapshots/countdown slices. Factory counts and
wire messages remain unchanged. Four player.cpp registration lines move by
-36; source positions are not new entity registrations. Complete per-weapon
timer/prediction migration is still pending.

F135 verifies both manual callers through the actual shockrifle conversion,
adds the paired native named-drop policy to local DropPlayerItem and records
the per-weapon prediction writer/reader fields. Metadata and entity counts
are unchanged; four player.cpp registration source lines shift by 12.
The Windows common snapshot executes, but auxiliary/timer semantics and Linux
common snapshot execution remain open. No factory or stable-client change.

F134 connects the staged shockrifle standalone commit and tests the native
detach/finalize helpers on both binaries. Checked rollback, reentry and
replacement ownership are local safety policies. The new bounded analysis
manifest/cache accelerates repeated research without registering factories
or changing the entity count. Native caller/prediction and live tests remain open.

F133 adds the local server-only standalone manual-drop dispatch contract,
without a shockrifle override or factory activation. Actual caller tests cover
fallback, terminal success/failure, reentry and participant invalidation.
Strip/destruction and death packing remain separate. Ownership commit and
original manual-caller policy are still pending; entity counts do not change.

F132 adds private living-drop preparation and tests native view-direction
math plus portable creation/cleanup/cancellation. The helper is deliberately
not connected to the inherited destruction-oriented Drop method. Inventory
commit, drop caller policy and full factory activation are still pending;
entity/factory counts do not change.

F131 connects staged secondary startup/continuation and primary-to-secondary
underwater discharge to the F130 beam core. Paired entry boundaries and actual
portable lifecycle/reentry scenarios have regression coverage. Living drop,
native prediction/empty-sound presentation and complete save/load remain open;
neither shock-family factory is enabled and factory counts do not change.

F130 adds the staged four-trace beam core and paired native/portable damage,
armor, area, selection and timing comparisons. Secondary entry/state/water
integration remains pending; neither shock-family factory is enabled.

F129 adds the staged primary event/projectile/animation/timer/charge path and
checked underwater secondary dispatch. Both native primary bodies now have
execution coverage at controlled boundaries. Secondary discharge and arc
damage/armor, living drop and prediction remain unfinished; neither factory
is enabled. See findings.md and validation.md for safety deviations and limits.

F128 connects priming/postframe presentation, idle decay/animation and guarded
depletion/detachment to the staged class. New paired idle and virtual dispatch
tests correct the random threshold and underwater secondary follow-up.
Primary/secondary firing, living conversion/drop and prediction remain open;
neither shock-family factory is enabled and entity counts are unchanged.

F127 adds a concrete staged shockrifle world/ownership/charge/deploy/holster
core and two verified usermessage registrations, but no entity factory.
At that slice combat/depletion/return-to-roach and prediction were unfinished.
The new source is deliberately not exposed as a weapon with inherited no-op
attacks. `shockrifle_contract.local_core` lists the exact implemented subset.

F126 fixes the native schedule-installation priming window, adds the verified
landing branch, and tests explicit local persistence and the combined actual
pickup/grant path. The full weapon dependency is still absent; factory count
is unchanged. Typed fixture saves are not live engine save/load parity.

F122–F123 add shockroach timed/thrown/primed schedule selection, detonation,
owner attribution, damage-cvar and 13-byte SRDetonate registration. Status:
**implemented subset, sanitizer regression passed and ARM64 linked**.
Native Use/grant gating is now executed in both binaries, but the portable
full shockrifle and pickup integration are unfinished. F124 adds a tested
new-ownership grant foundation, not a complete native grant replacement.
F125 names the exclusive-hold field from native property metadata and hooks
the checked grant into staged roach Use; the full weapon is still required.
The staged roach factory remains unregistered; no additional entity is counted.

F121 stages an unregistered CSvenShockRoach normal spawn/leap/bite core.
Status: **implemented subset, sanitizer regression passed and ARM64 linked**.
Paired-original controlled execution verifies spawn, range gates, leap and
bite. Native use/pickup, primed/thrown schedules and explosion remain open;
no new factory or message registration is counted. See roach_contract in
the snapshot and findings.md for the SevenKewp/native differences.

F120 adds native world-spawn/conversion tests and local four-slot muzzle
ensure/reuse/removal. World/caps/bucket/conversion status: **contract verified
within controlled native boundaries**. Muzzle lifecycle: **implemented and
local sanitizer regression passed**. No weapon_shockrifle or shockroach
factory is added locally; the living drop dependency is still unimplemented.

F119 implements the low-charge spark and resource-precache helpers in the
existing shockrifle effects module. Status: **implemented, local sanitizer
regression passed**; no registered shockrifle weapon or live gameplay parity
is claimed. This adds no entity candidate or usermessage registration.

F118 adds a tested low-charge shockrifle presentation contract, not another
entity factory. Both pinned function bodies now have controlled execution
coverage for charge gates, geometry, attachment encoding, lifetime and sound
selection. Status: **contract verified at the stated native boundaries**;
local weapon/effect hookup remains pending. Save-table metadata identifies
native `+0x1a0` as spawnflags; the existing muzzle helper now sets the local
temporary-sprite spawnflag instead of corrupting the effects field.
See findings.md and `test_sven_server_shock_lowcharge_native.py`.

| Measurement | Count | Interpretation |
| --- | ---: | --- |
| Combined reference candidates and local names | 397 | Export names are not verified mechanics |
| Lowercase factory candidates in both binaries | 391 | May include helpers or aliases |
| Unique locally registered names | 250 | Build conditions and behavior still require checking |
| Reference candidates without a local registration | 147 | Not necessarily separate mechanics or script APIs |
| Local-only names | 6 | Compatibility decisions remain open |

Missing-name groups include 44 `monster_*`, 29 `trigger_*`, 15 `weapon_*`,
9 `info_*`, and 7 each of `func_*`, `env_*` and `ammo_*`.
Other names remain in the snapshot; do not limit scope to familiar prefixes.
Automatic entity statuses remain `not reviewed`: a name match is not proof
of implementation, regression coverage or live compatibility.

## Implemented non-weapon subsets

F117 adds shared single-player/co-op skill-file initialization, invalid heal
amount rejection and protocol-aware local HUD ownership selection. Classic
controller/MP5 synchronization, extended ownership and missing NPC/entity
families remain unfinished; SevenKewp is now an additional source reference.

| Area | Evidence | Limits |
| --- | --- | --- |
| HUD, player state, rules and respawn | F001–F021 | Full observer/team/privilege and runtime behavior remain open |
| Equipment and basic map rules | F022–F040 | Equipment inventory modes, remaining keys/flags and complete entity families |
| Loadout, Give, strip and item removal | F041–F055 | Extended ownership and fully atomic reentrant pickup/strip |
| Server/skill config and armor capacity | F056–F062 | Special config/classic policies; local armor support is 1..32767 due to the client SHORT reader |
| Vital pickups | F064–F069 | Full native grant APIs, negative grants, spawnflags and script hooks |
| Revival/death inventory | F074–F081 | Native maker/boss/cinematic/squad state, unstuck and world-drop parity |
| Weapondata, damage and callback safety | F082–F097 | Native per-weapon prediction, full bullet/effect backend and live/save tests |

Local save-field tests are not original save-file ABI compatibility. The
`is_not_revivable` gate and provocation/enemy-memory cleanup are implemented;
the latter was previously mislabeled as poison handling and is not a port of
the time-based poison system.

## Weapon coverage

| Registration/group | Current status | Remaining work |
| --- | --- | --- |
| weapon_357 / weapon_python | Partial Sven adaptation, F083–F097 | Full classic controller/HUD, shared effects, prediction and live comparison |
| weapon_eagle / desert_eagle_spot | Server-authoritative subset, F086–F088 | Native prediction, full bullet/reload hooks and live/save comparison |
| weapon_medkit / ammo_medkit | Healing/regen and revival subsets, F070–F081 | Special target/death behavior and prediction |
| weapon_sniperrifle / ammo_762 | Implemented subset, F098 | Prediction bridge, zoom permission and live comparison |
| weapon_m249 / weapon_saw, ammo_556 / ammo_556clip | Implemented subset, F099 | Native prediction/replacements and live comparison |
| weapon_m16 | Burst and loaded secondary grenade, F100 | Prediction, full projectile effects and live comparison |
| weapon_9mmar | Confirmed MP5 alias | Complete underlying Sven behavior is not verified |
| weapon_9mmhandgun / weapon_glock, weapon_9mmAR / weapon_mp5 | Half-Life foundation plus selected Sven contracts | Complete reload/secondary/model/event comparison |
| weapon_uzi / weapon_uziakimbo / ammo_uziclip | Single/dual server implementation and split-drop, F101–F106 | Perk/gold selection, prediction, full native world-drop policy |
| weapon_minigun | Spin/fire/idle, heavy movement and tertiary subsets, F107–F110 | Native feature stack, prediction and world policy |
| weapon_shockrifle | Staged primary/secondary, beam core and standalone living drop, F127–F134 | Native caller/prediction, live save/load and factory activation |
| shock_beam | Projectile core, F112–F113 | Full shock-glow backend, save format and live collision comparison |
| Shockrifle area/muzzle helpers | Implemented, F115–F116 | Weapon hookup; caller owns precache and persistent muzzle handles |
| crowbar, shotgun, crossbow, rpg, gauss, egon, hornetgun | Half-Life foundations | Full Sven state/animation/damage/effect matrix |
| handgrenade, tripmine, satchel, snark | Half-Life foundations | Sven depletion, remote charge, drop/strip and prediction behavior |
| displacer, grapple, pipewrench, sporelauncher | Unreviewed or partial research | Local server weapon classes are absent |

Abbreviated weapon names use the `weapon_` prefix. Ammo and projectile
entities require their own coverage; a weapon class does not complete them.
The client's `sven_weapons.cpp` is not a server implementation.

## Infrastructure already covered by targeted regressions

- Checked canonical new-weapon grants with actual ownership/attachment checks,
  rejected-gift cleanup, bounded traversal and lifecycle/reentry guards.
  Duplicate-ammo grants and shockroach integration remain separate work.
- Shared server reload start and magazine transfer helpers; client arithmetic
  remains unchanged.
- Uzi staged reload, duplicate pickup conversion, paired ownership and split-drop.
- Respawn/drop/deploy callback lifetime checks and bounded list traversal.
- Independent tertiary timer, callback-safe button consumption and ammo bounds.
- Internal M249/sniper item bucket 3; HUD slot 5 remains unchanged. The earlier
  index-6 access into a six-element server array was fixed.
- CurWeapon bit 4 represents dual wielding, not reloading.

## Unfinished inventory work

Cvar/command/default-value coverage, resource/replacement/config loading,
save tables, per-entity KeyValue/Spawn/Think/Touch/Use contracts and dynamic
script registrations still need systematic review. P0 is not complete.
See `progress.md` for the next bounded task and `findings.md` for evidence.
