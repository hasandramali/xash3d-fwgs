# Mobile Unicode chat and console strings

## Finding and scope

Input and outgoing `say`/`say_team` already preserve UTF-8 bytes when
`cl_charset` is `utf-8` (the default). No extra chat prefix or protocol extension
is needed. Previously, engine string drawing converted decoded characters to
CP1251/CP1252 and indexed a 256-glyph atlas. Characters outside that mapping
could become question marks even when the network text was intact.

Android and iOS now have a native-font fallback for valid UTF-8 console/chat
strings containing non-ASCII characters. ASCII-only strings retain the existing
font. Explicit legacy charset configurations, malformed UTF-8, unavailable
native rendering, and unsupported platforms retain the previous path.

This changes engine string drawing, not every VGUI label, scoreboard name,
sprite font, localization file, or third-party menu. Existing byte-length chat
limits are unchanged. A server or plugin that already replaces characters with
literal `?` cannot be repaired by the receiving client.

## Rendering and lifetime

- `con_unicode 1` is the default; `0` restores the previous rendering path.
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
- The cache has 64 entries and a conservative 4 MiB texture budget. Measurement
  does not upload textures. Raster buffers are released after upload; cached
  textures are released on eviction or font teardown/reload.
- Native requests are limited to 1024 UTF-8 bytes, 4096 raster pixels wide, and
  128 pixels high. Strict decoding rejects overlong encodings, surrogates,
  out-of-range values and incomplete sequences.
- HUD chat wrapping measures complete prefixes and copies only complete UTF-8
  code points. Copy/append capacities and narrow-line progress are checked.
  Grapheme clusters spanning multiple code points can still wrap separately.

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

## Validation

- `test_sven_unicode_chat`: ASan/UBSan tests of actual engine cache code and
  actual chat copy/wrap/scroll functions. Cases include Turkish, Cyrillic,
  Arabic, combining marks, four-byte characters, malformed input, cache
  pressure, color runs, narrow screens and cleanup.
- Ten focused Unicode/spore/sprite/message/WAD regression tests pass together.
- Changed engine C translation units compile for Android ARMv7 and ARM64,
  including the SDL2 JNI initialization path.
- The ARM64 client links; chat code also compiles with the VGUI configuration
  for ARMv7 and ARM64. The Java rasterizer compiles against the Android SDK.
- A standalone `app_process` font probe could not initialize this device's
  framework typefaces. This is not a successful native rendering test. Full
  APK and iOS device/SDK validation remain required.

Device checks: send/receive `öçüğşı İĞŞ`, `Привет мир`, and `مرحبا بالعالم`
between clients; test long lines, colored names, chat input, console history,
font reload, background/resume, and `con_unicode 0/1`. Check the server's
received bytes separately if text arrives as question marks.
