# Mobile Unicode chat and console strings

## Finding and scope

Input and outgoing `say`/`say_team` already preserve UTF-8 bytes when
`cl_charset` is `utf-8` (the default). No extra chat prefix or protocol extension
is needed. Previously, engine string drawing converted decoded characters to
CP1251/CP1252 and indexed a 256-glyph atlas. Characters outside that mapping
could become question marks even when the network text was intact.

Android and iOS now have a native-font fallback for valid UTF-8 console/chat
strings containing non-ASCII characters. ASCII-only strings normally retain the
existing font. Explicit legacy charset configurations, malformed UTF-8, unavailable
native rendering, and unsupported platforms retain the previous path.

Scoreboard text images and the client's general HUD string functions now use a
versioned, optional `SvenText001` engine interface. Older engines retain their
existing drawing path. Panel clipping, HUD scaling, VGUI paint offsets and
inverted VGUI alpha are preserved. No public engine/client ABI is enlarged.

This does not replace every VGUI label, sprite font, localization file, or
third-party menu. In particular, MainUI's independently generated glyph atlases
remain unchanged without editing that submodule. Existing byte-length chat
limits are unchanged. A server or plugin that already replaces characters with
literal `?` cannot be repaired by the receiving client.

## Rendering and lifetime

- `con_unicode 1` is the default; `0` restores the previous rendering path.
- Android's old `Fix font` switch is removed; `-fixfont` is always supplied.
  `Use device font` defaults off and exports `XASH3D_DEVICE_FONT` at launch.
  When enabled, supported ASCII strings also use the native style. Per-character
  ASCII HUD draws preserve their existing cell widths. Sprite artwork is not text.
  The environment setting overrides saved `con_devicefont` values; without that
  environment variable, `con_devicefont 1` enables the same engine option.
- iOS exposes the same default-off `Use device font` switch immediately below
  `Immersive mode` in the launch sheet. Launch saves it in `NSUserDefaults` and
  explicitly exports `XASH3D_DEVICE_FONT=0/1` before engine startup. Cancel does
  not save or apply changes.
- Android uses `TextPaint` and `StaticLayout`, with system font fallback and
  shaping. UTF-8 crosses JNI as a byte array, not JNI modified UTF-8.
- iOS uses CoreText with the system font and a top-down RGBA alpha mask. Its
  Objective-C objects follow the existing non-ARC `.m` build rule.
- Arabic shaping and bidirectional layout are delegated to the OS for each
  run. Color changes, separately colored names, and line breaks delimit runs;
  this is not a full bidirectional rich-text paragraph implementation.
- Glyph availability depends on installed system fonts. Emoji become tinted
  alpha silhouettes rather than color emoji. Universal Unicode glyph coverage
  is not promised.
- Native text has a one-raster-pixel black outline at 194/255 opacity
  (approximately 0.76). Alpha-blended fonts use the outline baked into their
  cached RGBA texture. Additive fonts also cache an exterior-only outline mask
  in a second tile of the same texture and draw that tile with alpha blending
  before the unchanged additive foreground.
  The outline is exterior-only: foreground pixels retain their original white
  RGB and antialiased alpha instead of mixing black into the glyph edges.
  Padding shifts the quad but not its logical advance or
  baseline; existing panel clipping still applies. Maximum-width runs keep
  their width limit and clip the outer horizontal padding instead of expanding
  beyond 4096 pixels. Outlined raster height can reach 130 pixels, while native
  font requests remain capped at 128; the texture budget is unchanged.
- HUD native text follows `hud_fontrender`, including its default additive
  blend. Console/chat text follows its own font render mode; VGUI stays alpha
  blended. The additional outline pass restores the font's additive mode and
  original color before drawing the foreground. This preserves HUD
  messages' RGB-driven fades: zero intensity adds nothing instead of drawing
  opaque dark letters. Outline opacity follows both caller alpha and the largest
  RGB component, so faded-out HUD messages do not leave black outlines behind.
  The mask excludes foreground coverage instead of placing black underneath
  antialiased letters. Color escapes preserve caller alpha.
  `hud_textmode 2` retains its existing console-font rendering path.
- With `Use device font` enabled, HUD glyph coverage receives a modest opacity
  lift: `alpha + round(alpha * (255 - alpha) / 510)`. Half-covered pixels rise
  from 128 to 160 (previously 144); fully opaque and transparent pixels stay unchanged. This
  makes thin colored HUD text brighter without changing RGB tint, caller alpha,
  fade timing, glyph dimensions or the 0.76 outline. The adjustment is baked
  once into a separate HUD cache variant; console/chat and VGUI text are not
  brightened, and no extra drawing passes or texture-budget increase is added.
- Glyph textures are padded to power-of-two storage without resizing their
  pixels; drawing uses cropped UVs. This avoids an additional resampling pass
  on GLES1/limited-NPOT devices, keeping the native antialiasing sharper without
  increasing font weight, turning off filtering, or changing the memory budget.
- The cache has 256 entries and a conservative 4 MiB texture budget. Measurement
  does not upload textures. Raster buffers are released after upload; cached
  textures are released on eviction or font teardown/reload. Measurement-only
  slots are preferred for reuse so long chat-prefix measurements do not evict
  already uploaded names and HUD text on every character.
- Additive and alpha-blended runs have separate cache keys. Both tiles count
  against the same 4 MiB budget. Oversized additive runs whose paired tiles
  would exceed the entire budget retain their foreground without the extra
  outline pass rather than failing to draw. Tile padding prevents filtering
  across their shared boundary; no rasterization is repeated per frame.
- Native requests are limited to 1024 UTF-8 bytes, 4096 raster pixels wide, and
  128 pixels high. Strict decoding rejects overlong encodings, surrogates,
  out-of-range values and incomplete sequences.
- HUD chat wrapping measures complete prefixes and copies only complete UTF-8
  code points. Copy/append capacities and narrow-line progress are checked.
  Grapheme clusters spanning multiple code points can still wrap separately.
- Input accepts complete UTF-8 code points atomically, including signed-char
  clipboard bytes. Delete/overstrike remove complete code points, right-arrow
  movement uses the buffer length rather than its visible width, and clipped
  input previews do not begin/end inside UTF-8 sequences. At capacity, a whole
  character is rejected rather than leaving an invalid prefix for the server.

No submodule sources, font assets, server messages, authentication, or outgoing
chat encodings are changed.

## Original Sven evidence and limits

Reference `steam-refs/sven/hw.dll`, SHA-256
`e3c7f374b70845fb6f45c05906e4b5fe3dc9f394ab37bb653501d3b6a3282596`, contains
`Info string: Keys and values must be valid UTF8 strings` at file offset
`0x16f318`, `UTF-8` at `0x19c5b0`, and `UTF-16LEUNICODE` at `0x19c5b8`.
These are encoding-related clues, not proof of chat glyph coverage or Arabic
shaping in every original Sven interface. Original-client rendering was not
live-compared during this change; no universal compatibility claim is made.

The same Windows binary registers `messagemode` at `0x1d40a0d` with handler
`0x1d40e70` and `messagemode2` at `0x1d40a1c` with handler `0x1d40ec0`.
Static disassembly of its chat-key handler at `0x1d71640` shows Enter branching
to `0x1d716e0`; at `0x1d716f8` through `0x1d7171b` it appends the message type,
` "`, raw chat buffer (`0x8449188`), and the closing quote/newline. There is no
UTF-8 mode prefix in that submission path. Backspace takes the character-count,
advance and validation path at `0x1d7168f` through `0x1d716c0`. Function naming
for those Unicode helpers is inferred from the call flow and the local GoldSrc
reference, not recovered debug types.

This identifies real local input faults; it does not prove that every report of
a missing chat echo has that cause. Message delivery still depends on the
server/plugin accepting and echoing the submitted command. No fabricated local
chat echo is added: it would make an undelivered message look delivered.

## Validation

- `test_sven_unicode_chat`: ASan/UBSan tests of actual engine cache code and
  actual chat editing, submission, copy/wrap/scroll and scoreboard text-image
  functions. Cases include Turkish, Cyrillic,
  Arabic, combining marks, four-byte characters, malformed input, cache
  pressure, color runs, narrow screens and cleanup. Outline tests check opaque
  and antialiased glyph coverage, black borders against white, unchanged tint,
  clipping, advance/cell sizing, the maximum-width edge and unchanged draw counts
  for alpha-blended fonts. Additive cases check the separate black outline pass,
  transparent mask pixels over glyph coverage, clipped tile UVs, cached reuse,
  restored render state and no extra pass at zero intensity.
  HUD brightness cases verify saturated red/blue, preserved caller alpha,
  per-character HUD drawing, alpha/additive modes and isolation from other fonts.
  Tests use the actual font render-mode/color setters and cover RGB fades,
  additive background preservation, caller alpha, color escapes, and exact
  texel copying into padded storage.
- Thirteen focused Unicode/spore/sprite/message/WAD regression tests pass together.
- Changed engine C translation units compile for Android ARMv7 and ARM64,
  including the SDL2 JNI initialization path.
- The ARM64 non-VGUI client links; changed HUD and scoreboard code also compile
  with the VGUI configuration for ARMv7 and ARM64. The Java rasterizer compiled
  against the Android SDK during the initial implementation. A full VGUI CMake
  rebuild in this follow-up is blocked by the installed Termux `cmake` executable
  failing to link against its host C++ runtime, not by a diagnosed source error.
- A standalone `app_process` font probe could not initialize this device's
  framework typefaces. This is not a successful native rendering test. Full
  APK and iOS device/SDK validation remain required.

Device checks: send/receive `öçüğşı İĞŞ`, `Привет мир`, and `مرحبا بالعالم`
between clients; test long lines, colored names, chat input, console history,
font reload, background/resume, and `con_unicode 0/1`. Check the server's
received bytes separately if text arrives as question marks.
