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

### Metadata, charge and primary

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

The trace/damage helper is Linux `0x004de4dc` /
Windows `0x10244600`; secondary entry is `0x004df488` /
`0x102442d0`.

Damage is sk_plr_shockrifle_beam multiplied by trace weight; a positive map
override uses override/10 multiplied by weight. Do not divide damage by the
number of hits. Each processed trace independently clears/applies MultiDamage.
The same entity can receive four TraceAttack calls.

The friendly living-player branch adds an increment to armor up to armortype,
without multiplying that increment by trace weight. The native increment field's
initialization/policy is unresolved; do not replace it with a guessed constant.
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
another 5 charge on entry, separately from primary's underwater discharge.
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
kRenderFxNoDissipation. Native effects ORs 0x8000. skin stores the owner index,
body the attachment, aiment the owner edict, and movetype is MOVETYPE_FOLLOW.

Valid slots are left untouched; missing/free/serial-mismatched/private-invalid
slots are recreated. The effect bit's renderer/network consumer is unresolved:
no guessed EF name or renderer behavior was added.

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

## Next research and validation

Continue low-charge effects, internal item bucket and world/drop policy before
assembling the full weapon state machine. Retain the current client behavior.
Do not register an incomplete no-op weapon or claim native prediction support.

General unfinished areas also include complete config/replacement/save behavior,
all entity/AI families, remaining weapons, extended ownership, arbitrary nested
damage isolation, and live/mobile regression coverage. AngelScript and optional
Steam/P2P hosting remain later phases. See progress.md and validation.md.
