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
| weapon_shockrifle | Research and helper cores, F111–F116 | Complete server weapon class and integration are absent |
| shock_beam | Projectile core, F112–F113 | Full shock-glow backend, save format and live collision comparison |
| Shockrifle area/muzzle helpers | Implemented, F115–F116 | Weapon hookup; caller owns precache and persistent muzzle handles |
| crowbar, shotgun, crossbow, rpg, gauss, egon, hornetgun | Half-Life foundations | Full Sven state/animation/damage/effect matrix |
| handgrenade, tripmine, satchel, snark | Half-Life foundations | Sven depletion, remote charge, drop/strip and prediction behavior |
| displacer, grapple, pipewrench, sporelauncher | Unreviewed or partial research | Local server weapon classes are absent |

Abbreviated weapon names use the `weapon_` prefix. Ammo and projectile
entities require their own coverage; a weapon class does not complete them.
The client's `sven_weapons.cpp` is not a server implementation.

## Infrastructure already covered by targeted regressions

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
