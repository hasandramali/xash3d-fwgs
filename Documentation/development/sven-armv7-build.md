# ARMv7 HLSDK build regression

## Cause

The 32-bit `MAKE_STRING` macro in `dlls/util.h` did not parenthesize its
argument before casting it. A conditional expression such as
`MAKE_STRING(dual ? "first" : "second")` therefore cast the condition rather
than the selected string. The expanded expression had a pointer result where
an integer engine string offset was required.

ARMv7 compilation reproduced this error in `sven_uzi.cpp` and
`sven_minigun.cpp`. ARM64 server builds did not expose it because they use the
inline-function implementation of `MAKE_STRING`, not this macro. Android
builds compile the server library as well as the client library.

The fix parenthesizes the macro argument without changing string offsets,
the engine ABI, weapon behavior, or the ARM64 server implementation.

## Regression checks

`scripts/tests/test_sven_hlsdk_string_macros.py` compiles the actual header
definitions with all four `XASH_64BIT`/`CLIENT_DLL` combinations and generates
an ARMv7 object for a conditional model-name expression. It requires Clang;
the ARM-specific test skips when its ARM backend is unavailable. The original
macro fails the conditional-expression check.

Existing Uzi and minigun fixtures also cover their weapon behavior separately
from this build regression. These checks do not replace an Android NDK APK
build or an ARMv7 device test.

Local validation:

- All 249 CMake-selected translation units, including VGUI, compiled to
  ELF32 ARM objects with Termux Clang targeting `armv7a-linux-androideabi21`
  and the installed Android headers (`-mfpu=neon -mfloat-abi=softfp -mthumb`).
- The existing isolated ARM64 server and non-VGUI client Waf builds passed.
- The macro, Uzi, and minigun suites passed (13 tests).

An Android NDK toolchain was not installed locally. The ARMv7 check therefore
verified object generation, not final shared-library linkage or APK packaging.
