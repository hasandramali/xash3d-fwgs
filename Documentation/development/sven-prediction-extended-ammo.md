# Extended ammo prediction and decal lifetime hardening

## Evidence from the reported session

The supplied engine.log is build 4272, 4c5977f-dirty, Android ARM64. It contains
the automatic local background map before the remote connection. The remote
server registers handgun/Uzi ammo at 38, revolver at 39, crossbow at 41 and
M16 bullet/grenade reserves at 42/43. AmmoX reports reserve values for those
indices, including 85 handgun rounds and zero M16 grenades.

The HUD already supports 256 ammo types, but the client CBasePlayer prediction
array and reload bounds still used MAX_AMMO_SLOTS=32. SvenValidAmmo therefore
rejected these legitimate indices, DefaultReload rejected their reserves,
and the legacy vuser path could index past that old array. The server could
reload authoritatively while the predictor omitted its reload animation.
This is a concrete compatibility defect, not evidence that ping corrupts
packets. It also explains why resetting session objects alone was insufficient.
The provided log does not contain the reported invalid-decal-texture print;
there is no demonstrated common packet-corruption cause for both symptoms.

## Original-client comparison

Pinned client.so SHA-256:
50580344e1c59b3c77e8e4e52ed9f185fcec7da2da936873ec122f12c735a022.

The M16 decoder at 0x0014f33c reads iuser1 as the primary ammo index and
writes iuser2 into owner ammo[index], including indices above 31. Executing
that native function with ten byte-range indices (0,31,32,38,39,42,43,127,
254,255) independently confirms those writes, reserve and pending-state
decoding. This proves supported examples, not unbounded index safety.

Native M16 Spawn at 0x0014f3b2 writes pending grenade-load animation 8 at
0x0014f433 and clears the loaded launcher clip at 0x0014f44d. Secondary at
0x0014f844 tests decoded spare grenades at +0x23c and loaded clip at +0x204;
empty means both are nonpositive. Our constructor instead started loaded=1,
pending=0. It now matches the verified empty/load-pending initial state.
These are reference offsets, never portable class-layout assignments.

The Windows client reload helper at 0x1002b130 also looks up HUD reserves by
the weapon's ammo index; it does not impose our obsolete 32-type restriction.
No complete Windows function execution or live gameplay parity is claimed.

## Changes and bounds

- Client-only MAX_AMMO_SLOTS now follows the existing 256-type AmmoX/HUD
  range. Server-only compilation, including CLIENT_DLL=0, keeps 32 slots.
  This does not change server array layout or any wire field size.
- Legacy vuser ammo indices are range-checked before float-to-int conversion
  and array access; invalid/NaN indices become -1 rather than corrupting
  adjacent prediction fields.
- M16 starts with no fabricated loaded grenade and pending load animation 8.
  Loading the final spare still permits firing that actually loaded grenade;
  subsequent empty input does not play another load/fire animation.
- Connection-state reset from the previous fix remains separate and useful,
  but is not treated as the only cause of this report.

## Independently identified decal risks

These are code-level hardening fixes, not a claimed reproduction of the
missing log event. Cached decal texture indices were validated only without
material replacements; custom spray and lambda caches did not validate the
cached slot's current name. All three now check identity before reuse.
Replacement decal names are accepted only for the expected replacement path.
Out-of-range/unnamed decal IDs return zero instead of being clamped to an
unrelated decal. Failed loads are not submitted to R_DecalShoot as index zero.

In the GL renderer a deleted decal texture could leave attached decals
referencing a reusable texture slot. Deleting a TF_DECAL texture now unlinks
and clears every matching decal, including permanent entries and entries
above the allocator's current ring cursor. Other texture deletion does not
scan the decal pool. DrawSingleDecal validates the texture before calculating
vertices. No texture-resolution, lighting or cache-budget setting is changed.

## Validation scope

Actual client DefaultReload/handgun Reload and M16 class tests run under
ASan/UBSan, with engine boundaries controlled. They cover extended indices,
invalid legacy indices, no-ammo input, first load/fire, repeated input,
underwater input and the last spare grenade. The original ELF decode is
executed separately, with pinned hash and native initial-state assertions.

Actual decal lookup/deletion/unlink methods run under ASan/UBSan, checking
missing names, materials, freed/reused slots, invalid IDs, failed loads and
permanent/ring-wrapped surface links. Engine and GL modified C files pass
native syntax checks; client ARM64 linking is checked separately. No new
packet capture, original-engine live comparison, ARMv7 or iOS device test was
performed. If a separate animation/decal problem remains, capture the failing
session with cl_goldsrc_debug 1 and cl_decal_debug 1; current evidence does
not justify speculative delta-layout or network-limit changes.

Final complete run: 248 regressions passed in 236.868 seconds. The final
extended-ammo/M16/native-decode group passed three tests in 3.134 seconds;
decal lifetime/lookup passed two in 0.852 seconds, and lifecycle reset passed
again after aligning its fixture's M16 defaults. The ARM64 client linked in
60.541 seconds; modified engine/GL C translation units passed syntax checks.
