# Arcade: FL_FLY movement contract

## Evidence

The entity lump in `arcade/maps/arcade.bsp`: Pong, Tron, Snake and Pac-Man
control chains set the player's `flags` field to 1 through
`trigger_changevalue`, restoring it to 8 on exit. Directions and exit input
are read through `trigger_condition` using `button` bits
(8/16/512/1024/8192). There are no map-name-specific cases.

`steam-refs/sven/client.dll` SHA-256:
`f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6`.
The Windows movement routine at `0x100a3850` tests bit 1 in pmove flags+0xb8
at `0x100a3866`. The FL_FLY branch performs water checks, non-ladder jump
handling, basevelocity addition, FlyMove and basevelocity subtraction, then
returns; normal WALK acceleration/gravity is not applied. The Linux equivalent
is `client.so:0x0016f42c`, with the bit test at `0x0016f43b` and branch at
`0x0016f4e2`.
Linux client SHA-256:
`50580344e1c59b3c77e8e4e52ed9f185fcec7da2da936873ec122f12c735a022`.
This is static verification of the movement branch in both binaries, not an
inference based on strings.

## Implementation and limits

The missing FL_FLY path was added to the shared pmove WALK branch, using the
same helper as the existing FLY path. Movetype remains WALK. Network usercmd
and button fields are not cleared; arcade input continues to reach the server.
Clearing the flags restores normal walking in the same call. There is no
snapshot/map-scanning heuristic or prediction-error suppression.
The shared source affects both client and local server builds; the server
entity rewrite was not changed.

## Validation

`scripts/tests/test_sven_arcade_prediction.py` runs the actual helper and
movement-dispatch slice under ASan/UBSan, testing direction/reload bits,
stationary position at zero velocity over 200 commands, exit, basevelocity,
jump/ladder behavior and FLY regressions. This is not a full collision/water
simulation.
A live arcade test is also required: enter a cabinet, use directional controls,
then exit with R; the player should remain stationary while controlling the
game and be able to walk after exiting. No engine.log was available during
this work.
108 automated tests (69.798 seconds), the targeted ASan/UBSan test and Termux
ARM64 Waf client/server builds passed; ARMv7/iOS builds and live-map comparison
were not performed.

## Mobile four-direction joystick

`_move` already generates direction bits through `Touch_GetMove` → move event →
`IN_ToggleButtons`. The old thresholds are 0.7 for forward/backward and 0.9 for
right/left; both axes can activate together. These are unsuitable for small
swipes or finger drift during arcade control.

In the shared Android/iOS touch layer, the touch vector is converted to four
directions only during an active Sven game when the current snapshot identifies
a living, non-observer WALK + FL_FLY player. There is a 0.2 center dead zone;
the dominant axis is selected and the other is zeroed. Switching axes requires
the other axis to be 25% stronger than the current axis; this hysteresis
prevents jitter around diagonal boundaries. Output is 0 or ±1, exceeding the
existing client direction thresholds. These thresholds are UI choices, not
touch behavior recovered from the original Sven binary.

Normal movement, observer/noclip and look vectors are unchanged; mouse,
keyboard and physical joystick axes are not filtered. Finger release, centering,
touch reset, menu/edit mode and leaving arcade mode clear the axis lock.
No map-name or weapon mappings are used.

ASan/UBSan tests using the actual `Touch_GetMove`, helper and HLSDK
`IN_ToggleButtons` bodies passed: four directions, diagonal jitter, direction
changes, centering, NaN/Inf, menu/edit/disabled touch and normal analog movement.
Together with the earlier prediction test, two targeted tests passed. The entire
`in_touch.c` file passed a Termux clang GNU11 syntax check; a full Android/iOS
APK/IPA build and device test were not performed for this additional slice.
