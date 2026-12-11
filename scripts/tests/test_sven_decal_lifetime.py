from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


@unittest.skipUnless(shutil.which("clang"), "clang required")
class DecalLifetime(unittest.TestCase):
    def compile_run(self, source):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.c").write_text(source)
            subprocess.run(["clang", "-std=gnu99", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.c"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    def test_texture_removal_unlinks_attached_decals_before_slot_reuse(self):
        images = (ROOT / "ref/gl/gl_image.c").read_text()
        decals = (ROOT / "ref/gl/gl_decals.c").read_text()
        actual = function(decals, "static void R_DecalUnlink(")
        actual += "\n" + function(decals, "void R_DecalTextureRemoved(")
        actual += "\n" + function(images, "static void GL_DeleteTexture(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_decal_texture_delete.c").read_text()
        self.compile_run(fixture.replace("ACTUAL_METHODS", actual))

    def test_missing_and_reused_decal_names_include_material_replacements(self):
        source = (ROOT / "engine/client/cl_tent.c").read_text()
        actual = function(source, "int GAME_EXPORT CL_DecalIndex(")
        actual += "\n" + function(source, "void GAME_EXPORT CL_FireCustomDecal(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_decal_lookup.c").read_text()
        self.compile_run(fixture.replace("ACTUAL_METHODS", actual))

    def test_explicit_cleanup_scans_wrapped_pool_and_preserves_permanent(self):
        fixture = (ROOT / "scripts/tests/fixtures/sven_decal_cleanup.c").read_text()
        for path, signature in [
                ("ref/gl/gl_decals.c", "void R_DecalRemoveAll("),
                ("ref/soft/r_decals.c", "void GAME_EXPORT R_DecalRemoveAll(")]:
            with self.subTest(renderer=path):
                source = (ROOT / path).read_text()
                actual = function(source, "static void R_DecalUnlink(")
                actual += "\n" + function(source, signature)
                self.compile_run(fixture.replace("ACTUAL_METHODS", actual))
