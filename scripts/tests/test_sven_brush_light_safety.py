from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


class BrushLightSafety(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang"), "clang required")
    def test_dynamic_lights_validate_bsp_roots_and_traversal(self):
        source = (ROOT / "ref/common/ref_light.c").read_text()
        methods = ""
        for signature in ("static qboolean R_LightNodeValid(",
                          "static qboolean R_LightPlaneValid(",
                          "static mnode_t *R_LightModelRoot("):
            if signature in source:
                methods += function(source, signature) + "\n"
        for signature in ("static void R_MarkLights(", "int R_PushDlights(",
                          "void R_PushDlightsForBmodel("):
            methods += function(source, signature) + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_brush_light_safety.c").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            translation = directory / "lighting.c"
            executable = directory / "lighting"
            translation.write_text(fixture.replace("ACTUAL_METHODS", methods))
            subprocess.run(["clang", "-std=gnu99", "-O2", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(translation), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
