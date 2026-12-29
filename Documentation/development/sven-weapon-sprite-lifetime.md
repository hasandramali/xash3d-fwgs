# Predicted weapon-menu sprite lifetime and missing icons

## Report and supplied assets

The report concerns invisible/overlapping weapon icons with `cl_lw 1`.
The supplied `de_dust/` folder contains `The_Dust`, seven AngelScript weapon
registrations and seven `sprites/dust_weapons/*.txt` records. The icon names
inside those records are rooted separately under `sprites/Dust/`, not under
the weapon-list directory. The supplied icon rectangles fit their sprite
frames, including the 170-by-45 selected and unselected weapon images.

No error-time engine log or live original-client comparison was available for
this investigation. The static faults below are established; they are not
proof that every invisible icon on the reported server has the same cause.

## Reference check

`steam-refs/sven/client.dll`, SHA-256
`f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6`:

- `0x10003d10` clears the weapon's sprite handles and rectangles, constructs
  the list path from its record at `+0xb0` and optional directory at `+0x1b5`,
  and calls the engine list loader at `0x10003dc0`.
- `0x10003df0` builds the image path separately from a selected list entry's
  sprite name. A list directory is not an implicit image directory.
- `0x10004610` matches record names and checks resolution 640 at
  `0x10004659`; records have stride `0x98` in this i386 reference. This offset
  is evidence only, not a local structure layout requirement.
- `0x100047d0` handles the custom directory and reloads the affected weapon's
  sprite list at `0x10004814`.

The local loader already follows these two namespaces. No Dust weapon-name
mapping, guessed ownership or sprite substitution from an unrelated weapon is
needed. Missing server files still cannot be reconstructed by this change.

## Local faults and correction

The custom-directory and sprite-record tables were cleared only by
`CHudAmmo::Init`. The engine initializes the loaded DLL once, then calls its
video initializer on serverdata. Consequently, a reused weapon ID could keep
another map's nonempty sprite record or directory. Video initialization
reloaded those stale records; the next WeaponList also preferred the retained
record. Normal respawn ResetHUD must not clear these registration tables.

The existing optional `HUD_ResetWeaponPrediction` callback is invoked by this
engine at the start of serverdata, before video initialization and the new
connection's weapon registrations. It now also clears weapon-resource tables,
HUD weapon records, selection pointers, retry timers and ownership-grid state.
No new engine ABI entry is added. Normal respawn and video/background refresh
retain the current connection's records. CustWeapon/WeaponSpr arriving before
WeaponList remain supported.

Separately, DrawWList used only the first entry's selected rectangle for column
width and each selected rectangle for row height. A missing list leaves zero
rectangles: columns and rows then advance only five pixels. The active column
now accommodates all its entries; rows have nonzero minimum dimensions. A
missing icon displays the registered weapon name while leaving selection and
ownership intact. One available selected/unselected image can temporarily
serve both states, but does not suppress retries for a declared image that is
still missing. The existing one-second sprite retry interval is unchanged.

## Validation and remaining live checks

- ASan/UBSan fixtures execute the actual registration handlers, loader,
  ownership synchronization, resource reset and menu drawing. Cases cover
  reused IDs across connections, both CustWeapon/WeaponList orders, respawn
  retention, root-relative image paths, missing lists, late image arrival,
  selected/unselected fallback and nonoverlapping labels/bucket columns.
- An optional fixture loads all seven supplied Dust records and checks their
  icon rectangles against the supplied sprite headers. It does not execute
  AngelScript or prove server behavior.
- The existing prediction lifecycle and inventory collision tests cover the
  new callback dependency and unchanged `cl_lw 0/1` ownership separation.
- Sixteen focused sprite, prediction, inventory, Unicode and extended-ammo
  tests pass. The ARM64 non-VGUI client links. Both changed client translation
  units pass ARMv7/ARM64 syntax checks with and without VGUI. A full iOS build
  and real multiplayer comparison were not performed here.

Live checks: connect directly to The_Dust with `cl_lw 1`, select each custom
weapon, respawn, reconnect, and change from a different custom-weapon map to
The_Dust. Repeat with `cl_lw 0`. Switch away from and back to the app without
losing the current icons. If the original symptom remains, capture the failing
connection's WeaponList/CustWeapon/WeaponSpr names and missing-file diagnostics
instead of assuming the server sent the same metadata as the supplied pack.
