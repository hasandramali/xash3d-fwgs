from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class UnicodeChat(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_engine_cache_validation_and_draw_measurement(self):
        actual = (ROOT / "engine/client/cl_unicode.c").read_text()
        actual = "\n".join(line for line in actual.splitlines() if not line.startswith("#include"))
        fixture = (ROOT / "scripts/tests/fixtures/sven_unicode_chat.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / "unicode.cpp"
            source.write_text(fixture.replace("ACTUAL_UNICODE", actual))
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
        android = (ROOT / "engine/platform/android/android.c").read_text()
        self.assertIn('"([BIZ)[I"', android)
        self.assertIn("NewByteArray", function(android, "qboolean Platform_RenderUTF8Text("))
        self.assertNotIn("NewStringUTF", function(android, "qboolean Platform_RenderUTF8Text("))
        self.assertIn("int[] renderUnicodeText(byte[], int, boolean);",
                      (ROOT / "android/app/proguard-rules.pro").read_text())
        self.assertIn("CoreText", (ROOT / "engine/wscript").read_text())
