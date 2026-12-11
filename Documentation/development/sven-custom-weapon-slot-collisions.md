# Predicted HUD custom-weapon slot collisions

## Report and evidence

The supplied engine.log registers weapon_hl2_stunstick as ID 112, bucket 0,
position 2 (lines 12508 and 31475), alongside weapon_medkit in bucket 0,
position 3 or 1. Its primary/secondary ammo types are 255 with maximum -1,
which our HasAmmo already accepts as an ammo-independent weapon. After the
logged `cl_lw 0` command, weaponlistfix selects ID 112 at lines 35146/35452.
Thus registration is present; a hardcoded extra weapon definition is neither
needed nor appropriate.

The provided hl2wpns/scripts/maps/hl2/weapon_hl2_stunstick.as registers a
custom melee weapon. weapon_base.as supplies ItemInfo from its statistics
and registry ID, and writes the actual weapon ID as a LONG in WeapPickup.
Those files are references only and were not modified.

Our cl_lw 1 HUD overrides the medkit's server position to canonical bucket 0,
position 2. That creates a collision with the stunstick which did not exist
in the server's final layout. HUD_SvenWeaponData visits IDs in ascending
order, so medkit 18 claims that cell first. PickupWeapon previously searched
another position only for pinned stock weapons; custom 112 was left with
iGridPos=-1 and could not be selected. The engine's cl_lw 0 weaponlistfix
uses a separate layout and does not have this particular loss.

Pinned original client.dll SHA-256:
f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6.
Static disassembly of the native inventory pass at 0x10003be0 shows an
owned-record test followed by the raw bucket/position lookup. At 0x10003c2c
an occupied cell is skipped, rather than inventing another weapon record.
Our canonical stock remapping is an existing local policy; it must not
silently hide a server-owned custom weapon as a side effect. Complete native
layout parity is not claimed for that customization.

## Correction

- PickupWeapon tries the requested cell first. On collision, either stock or
  custom weapons can use a free position in the same bucket, within the
  existing 26-position limit. No name or ID of a modded weapon is hardcoded.
- AddWeapon preserves an existing actual grid position when refreshing the
  same bucket/position metadata. Previously it erased that bookkeeping even
  though the grid still contained the weapon, allowing a folded entry to be
  inserted twice on subsequent updates. Changed coordinates still detach the
  old entry and await authoritative insertion in the new bucket.
- Ownership, prediction state, weapon selection commands and server parsing
  are unchanged. Metadata alone does not grant a weapon, and an absent
  authoritative record still removes it. No speculative partial ownership
  table, parser size adjustment or server-side script change was introduced.

## Regression coverage

The new fixture extracts the actual WeaponsResource class, canonical slot
mapper, HUD_SvenWeaponData, HasAmmo and slot-navigation methods. It first
failed on the old implementation for the observed medkit/custom collision.
Under ASan/UBSan it now checks both entries are selectable, 100 repeated
prediction/metadata refreshes produce no duplicate references, custom/custom
collisions, reverse pickup order, removal/reacquisition, coordinate changes,
empty authoritative snapshots and full-bucket limits/recovery.

No live server, ARMv7 or iOS device test has been performed for this fix.

Validation: all 250 Sven regressions passed in 179.860 seconds. The Android
ARM64 client linked successfully in 4.119 seconds. Git whitespace checks
passed in both working trees; no engine or server code was changed.
