# Weapon prediction isolation between connections

Follow-up: this is not the only cause of the reported animation failures.
The next log exposed valid ammo indices 38–43 outside the predictor's old
32-slot array and incorrect M16 initial launcher state. See
`sven-prediction-extended-ammo.md` for the separate fix and native evidence.

## Observed regression

After running a local map, connecting to a remote Sven server could leave
weapon animations inconsistent until restarting the application. Reported
examples were a fast handgun fire/reload without its reload animation and
an M16 grenade-loading animation with no expected grenade reserve.

## Confirmed code-level lifetime mismatch

The client uses persistent static prediction objects. HUD_InitClientWeapons
used to initialize them once; later HUD_VidInit calls only invalidated and
rebound event indices. Reload flags, derived staged-action fields, player
scratch state and mutable ItemInfoArray entries were not reconstructed.
For example, the M16 keeps grenade-loaded/pending-animation/burst fields
outside the base weapon fields copied from each incoming snapshot. A local
session could therefore affect the initial conditions of a later connection.
This finding does not prove that every reported animation discrepancy had
that single cause; device reproduction remains necessary.

## Implementation

- Append an optional HUD_ResetWeaponPrediction callback to the engine's
  internal client export table. Older clients without it still load.
- Invoke it on serverdata for a new connection/map, before HUD_VidInit.
  Invalidate the engine's previous predicted-animation echo history there.
- Immediately clear the active prediction pointer, protocol-source marker,
  cached animation and final-state pointer. Schedule object reconstruction
  for the next weapon prediction call, after resources are available.
- Reconstruct the client-only static player and all stock/Sven prediction
  weapons, reset allocation-slot/metadata tables and scratch timers, then
  prepare their entvars and rebind events. Addresses remain stable and the
  entvars pool starts at zero rather than growing with reconnections.
- Reconstruction uses destroyed, zeroed storage followed by the actual
  constructor: the same initialization pattern as fresh static storage,
  including derived defaults. It is not a byte copy of polymorphic objects.
  This helper is only for the resource-free static client prediction objects;
  it must not be used to reset live server entities.
- A video refresh only rebinds event indices. It does not reconstruct weapon
  state or clear the native weapondata marker mid-session.

No server weapon mechanics, cvar preferences, launcher, remote wire format,
cl_lw setting or GitLab copy is changed. Engine and client should be deployed
together to obtain the connection-reset callback.

## Validation and remaining device check

The initializer regression executes the actual initialization/reset/preparation
methods with controlled entity/engine boundaries under ASan/UBSan. Twenty
local-to-remote-style transitions verify clean reload/staged fields, stable
addresses, owner rebinding, bounded pool use and preserved video-refresh state.
It also runs the actual handgun Reload and client DefaultReload methods after
each reconstruction, checking the nonempty reload animation and delay.
These are lifecycle tests, not full original weapon/prediction parity tests.

The ARM64 client Waf target linked successfully; its dynamic export table
contains HUD_ResetWeaponPrediction. Both modified engine C translation units
passed a native syntax check. Full engine/APK/iOS packaging and live ARMv7/
ARM64 device testing are not performed by those checks.

Complete regression run: 243 tests passed in 202.896 seconds. After the final
video-hook rename, the focused lifecycle tests passed again and the ARM64
client linked in 1.210 seconds. Existing unrelated memset warnings remain.

Device scenario: open a local map, return and connect to a remote server in
the same process; test handgun attack then immediate reload, M16 alternate
input with/without grenade reserve, reconnect/changelevel and video refresh.
Repeat with cl_lw 0 and 1 without changing the configured preference.
