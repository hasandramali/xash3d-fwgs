from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class UnicodeChat(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_scoreboard_uses_native_metrics_and_panel_clipping(self):
        source = (SOURCE / "cl_dll/vgui_ScorePanel.h").read_text()
        actual = source[source.index("class CScoreTextImage :"):source.index("class CTextImage2 :")]
        fixture = (ROOT / "scripts/tests/fixtures/sven_unicode_scoreboard.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            path = folder / "score.cpp"
            path.write_text(fixture.replace("ACTUAL_SCORE_TEXT", actual))
            subprocess.run(["clang++", "-std=c++14", "-I", str(SOURCE / "engine"),
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all", str(path),
                            "-o", str(folder / "score")], check=True)
            subprocess.run([str(folder / "score")], check=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_message_input_preserves_utf8(self):
        source = (ROOT / "engine/client/console.c").read_text()
        actual = "\n".join(function(source, signature) for signature in (
            "static void Con_ClearField( field_t *edit )\n{",
            "static void Field_Paste( field_t *edit )\n{",
            "static void Field_GoTo( field_t *edit, int pos )\n{",
            "static void Field_KeyDownEvent( field_t *edit, int key )\n{",
            "static void Field_InsertBytes(",
            "static void Field_CharEvent( field_t *edit, int ch )\n{",
            "void Key_Message( int key )\n{"))
        fixture = (ROOT / "scripts/tests/fixtures/sven_unicode_input.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            path = folder / "input.cpp"
            path.write_text(fixture.replace("ACTUAL_INPUT", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(path), "-o", str(folder / "input")], check=True)
            subprocess.run([str(folder / "input")], check=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_engine_cache_validation_and_draw_measurement(self):
        actual = (ROOT / "engine/client/cl_unicode.c").read_text()
        actual = "\n".join(line for line in actual.splitlines() if not line.startswith("#include"))
        font = (ROOT / "engine/client/cl_font.c").read_text()
        font_functions = "static rgba_t fontColor = { 255, 255, 255, 255 };\n" + "\n".join(
            function(font, signature) for signature in (
                "static int CL_FontRenderMode(", "void CL_SetFontRendermode(",
                "void CL_GetFontColor(", "void CL_SetFontColor("))
        fixture = (ROOT / "scripts/tests/fixtures/sven_unicode_chat.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / "unicode.cpp"
            source.write_text(fixture.replace("ACTUAL_UNICODE", actual).replace("ACTUAL_FONT", font_functions))
            subprocess.run(["clang++", "-std=c++14", "-DXASH_ANDROID=1", "-I", str(ROOT / "engine"),
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all", str(source),
                            "-o", str(folder / "unicode")], check=True)
            subprocess.run([str(folder / "unicode")], check=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_chat_wrap_never_splits_utf8_or_overflows(self):
        source = (SOURCE / "cl_dll/saytext.cpp").read_text()
        actual = "\n".join(function(source, signature) for signature in (
            "static int SayTextCharBytes(", "static void SayTextCopy(",
            "int ScrollTextUp(",
            "void CHudSayText::EnsureTextFitsInOneLineAndWrapIfHaveTo("))
        fixture = (ROOT / "scripts/tests/fixtures/sven_unicode_wrap.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            path = folder / "wrap.cpp"
            path.write_text(fixture.replace("ACTUAL_WRAP", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(path), "-o", str(folder / "wrap")], check=True)
            subprocess.run([str(folder / "wrap")], check=True)

    def test_platform_and_lifecycle_wiring(self):
        font = (ROOT / "engine/client/cl_font.c").read_text()
        self.assertIn("CL_UnicodeClear();", function(font, "void CL_FreeFont("))
        self.assertIn("CL_UnicodeText(", function(font, "int CL_DrawString("))
        self.assertIn("CL_UnicodeText(", function(font, "void CL_DrawStringLen("))
        hud = function((SOURCE / "cl_dll/hud_redraw.cpp").read_text(), "int CHud::DrawString(")
        self.assertLess(hud.index("hud_textmode->value == 2"), hud.index("SvenNativeText("))
        android = (ROOT / "engine/platform/android/android.c").read_text()
        self.assertIn('"([BIZ)[I"', android)
        self.assertIn("NewByteArray", function(android, "qboolean Platform_RenderUTF8Text("))
        self.assertNotIn("NewStringUTF", function(android, "qboolean Platform_RenderUTF8Text("))
        self.assertIn("int[] renderUnicodeText(byte[], int, boolean);",
                      (ROOT / "android/app/proguard-rules.pro").read_text())
        self.assertIn("CoreText", (ROOT / "engine/wscript").read_text())
        self.assertEqual((ROOT / "common/sven_text_api.h").read_bytes(),
                         (SOURCE / "engine/sven_text_api.h").read_bytes())
        self.assertIn('"SvenText001"', (ROOT / "engine/common/system.c").read_text())
        preferences = (ROOT / "android/app/src/main/res/xml/app_preferences.xml").read_text()
        self.assertNotIn('app:key="fix_font"', preferences)
        self.assertIn('app:key="use_device_font"', preferences)
        activity = (ROOT / "android/app/src/main/java/su/xash/svencoop/XashActivity.java").read_text()
        self.assertNotIn('getBooleanPreference("fix_font"', activity)
        self.assertIn('getBooleanPreference("use_device_font", false)', activity)
        self.assertIn('nativeSetenv("XASH3D_DEVICE_FONT"', activity)

    @unittest.skipUnless(shutil.which("clang"), "clang required")
    def test_ios_bitmap_flags_with_strict_enum_warnings(self):
        source = (ROOT / "engine/platform/ios/unicode.m").read_text()
        start = source.index("CGContextRef context =")
        actual = source[start:source.index(";", start) + 1]
        fixture = """
typedef enum CGBitmapInfo { kCGBitmapByteOrder32Big = 4 << 12 } CGBitmapInfo;
typedef enum CGImageAlphaInfo { kCGImageAlphaPremultipliedLast = 1 } CGImageAlphaInfo;
typedef void *CGContextRef;
typedef void *CGColorSpaceRef;
#define NULL ((void *)0)
struct image { void *pixels; int width; };
extern CGContextRef CGBitmapContextCreate(void *, unsigned long, unsigned long,
    unsigned long, unsigned long, CGColorSpaceRef, CGBitmapInfo);
void check(struct image *output, int height, CGColorSpaceRef colors) {
ACTUAL_CONTEXT
    (void)context;
}
""".replace("ACTUAL_CONTEXT", actual)
        command = ["clang", "-x", "objective-c", "--target=arm64-apple-ios13.0",
                   "-nostdinc", "-fsyntax-only", "-Werror=enum-enum-conversion", "-"]
        subprocess.run(command, input=fixture, text=True, check=True)
        original = fixture.replace("(CGBitmapInfo)kCGImageAlphaPremultipliedLast",
                                   "kCGImageAlphaPremultipliedLast")
        regression = subprocess.run(command, input=original, text=True, capture_output=True)
        self.assertNotEqual(regression.returncode, 0)
        self.assertIn("enum-enum-conversion", regression.stderr)

    def test_ios_device_font_launch_setting(self):
        sheet = (ROOT / "ios/Xash3D-iOS/view/LaunchOptionsViewController.inc").read_text()
        launcher = (ROOT / "ios/Xash3D-iOS/view/FileBrowserViewController.mm").read_text()
        self.assertIn('deviceFontLabel.text = @"Use device font";', sheet)
        self.assertLess(sheet.index("[stack addArrangedSubview:immersiveRow]"),
                        sheet.index("[stack addArrangedSubview:deviceFontRow]"))
        self.assertLess(sheet.index("[stack addArrangedSubview:deviceFontRow]"),
                        sheet.index("[stack addArrangedSubview:microphoneRow]"))
        self.assertIn("_deviceFontSwitch.on = self.useDeviceFont", sheet)
        self.assertIn("BOOL useDeviceFont = _deviceFontSwitch.on;", sheet)
        self.assertIn("launch(arguments, immersive, microphone, allowEventResources, useDeviceFont)", sheet)
        self.assertIn('"use_device_font": @NO', launcher)
        self.assertIn('launch.useDeviceFont = [[NSUserDefaults standardUserDefaults] boolForKey:@"use_device_font"]', launcher)
        self.assertIn('setBool:useDeviceFont forKey:@"use_device_font"', launcher)
        self.assertIn('setenv("XASH3D_DEVICE_FONT", useDeviceFont ? "1" : "0", 1)', launcher)
