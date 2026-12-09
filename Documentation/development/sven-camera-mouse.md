# Third-person mouse lock controls

- The existing `+cammousemove` / `-cammousemove` commands use the touch-orbit
  lock session instead of the old platform-dependent desktop cursor path.
- Example: `bind MOUSE3 +cammousemove`. While held in third person, the mouse
  changes camera yaw/pitch rather than the player's view direction.
- MWHEELUP zooms in and MWHEELDOWN zooms out, in steps of 10 units.
  The `cam_idealdist` range is -150 to 150, matching the existing touch controls.
  While locked, wheel input is not forwarded to weapon-switch bindings.
- Releasing the button ends the lock started by this command and starts the
  existing seven-second return timeout. If a persistent double-tap lock was
  already active, releasing the command preserves that lock.
- Both lock paths lower `cam_zoffset` from -15 to -16.
  Ending the session restores the previous pitch, distance and height; yaw
  returns to zero, matching the existing touch-orbit behavior.
- The lock square's border alpha was reduced from 128 to 100: approximately
  11 percentage points more transparent. Its size and hit area are unchanged.
- First-person mode, HUD reset and camera-state cleanup cancel the lock.
  Input-state cleanup releases the held mouse command. A new mouse lock cannot
  start during SvenUI camera control or intermission.

## Validation

`python -m unittest discover -s scripts/tests -p test_sven_touch_orbit.py -v`
tests the actual orbit methods, command callbacks and HUD keyboard callback
under ASan/UBSan. Coverage includes holding, repeated presses, normal/touch lock
overlap, wheel directions/limits, timeout, reset, first person and pinch input.

The ARM64 client build passed. Visual testing with a physical mouse on a device
has not yet been performed; FWGS relative-look and GoldSource mouse-delta paths
were both connected to camera control.
