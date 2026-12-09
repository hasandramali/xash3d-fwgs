# SvenUI camera touch controls

The `svenui.json` layout is implemented in `cl_dll/sven_ui_controls.h` and
`cl_dll/sven_ui.cpp` using physical screen dimensions; `hud_scale` does not
affect layout calculations. The external JSON is not read at runtime.

- INPT toggles the WASD directional pad and Ctrl, Space and E buttons.
  INPT appears pressed while enabled; each new camera session starts disabled.
- The directional pad selects a single direction. A center dead zone and
  axis-switch tolerance prevent small finger movements from producing
  diagonal or unintended input.
- Buttons use the existing `cam_key 1 <VGUI keycode>` /
  `cam_key 0 <VGUI keycode>` protocol; holding a button does not repeatedly
  generate commands.
- Multi-touch and a physical keyboard can be used together. Releasing one
  input source does not release a key still held by another source.
- Disabling INPT releases the additional touch buttons. Camera exit requests,
  server camera-close messages, reset, video refresh and suspension for voting
  also clear held input. Exiting still requires server approval.
- Control labels are approximately 11% transparent (VGUI inverse alpha 28).

## Validation

`python -m unittest discover -s scripts/tests -p test_sven_ui_controls.py -v`
runs the actual touch callback and key senders under ASan/UBSan. Coverage includes
toggling, all four directions, axis tolerance, multi-touch, physical/touch input
overlap, suspension and different screen sizes.

The ARM64 no-VGUI client build and a `USE_VGUI=1` syntax check against the actual
VGUI headers passed. Visual layout and real-map interaction have not yet been
tested on Android/iOS devices. Device smoke test: enable INPT; hold W together
with Space/Ctrl/E; disable INPT; verify that no keys remain stuck after voting
or leaving the camera. The map's response to these keys depends on its own
camera/script behavior.
