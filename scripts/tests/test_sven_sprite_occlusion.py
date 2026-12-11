from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


def sprite_fixture(source):
    actual = function(source, "static void R_DrawSpriteQuad(")
    actual += "\n" + function(source, "void R_DrawSpriteModel(")
    fixture = (ROOT / "scripts/tests/fixtures/sven_sprite_occlusion.cpp").read_text()
    return fixture.replace("ACTUAL_SPRITE", actual)


class SpriteOcclusion(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_sprite_draw_preserves_depth_and_partial_coverage(self):
        source = (ROOT / "ref/gl/gl_sprite.c").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(sprite_fixture(source))
            subprocess.run(["clang++", "-std=c++14", "-O2", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
