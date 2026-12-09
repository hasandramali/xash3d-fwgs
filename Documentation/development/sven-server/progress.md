# Sven server rewrite: current progress

Updated: 2026-12-09. Historical per-step build logs have been condensed.
This is a partial server rewrite, not a declaration that P0–P11 are complete.
The most recent server work is F116 (2026-12-04); later client/engine fixes
are documented separately. Server development is currently paused.

## References and working tree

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

## Latest server slice: F111–F116, shockrifle foundations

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

1. Verify low-charge random effects and the unresolved native effect bit.
2. Resolve the internal item bucket and world/drop policy.
3. Connect existing projectile, area and muzzle helpers to the weapon state
   machine, including four-handle ownership, reuse, cleanup and save fields.
4. Test primary/secondary/depletion/holster/drop transitions before expanding
   to other unfinished weapons and entities.

## Validation status

- At F116: 203 regressions passed in 144.418 seconds; targeted 25 tests passed
  in 9.819 seconds. ARM64 server and cached client builds passed.
- A later client/engine regression run passed 208 tests in 142.479 seconds;
  this was not new server coverage.
- Native function-body emulation, extracted-method sanitizer tests and local
  builds are evidence at their stated boundaries, not live gameplay parity.
- Original-engine gameplay, full save/load, ARMv7/iOS device tests and the
  complete server compatibility matrix remain open. See `validation.md`.
