from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ShockArea(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_area_muzzle_helpers_and_handle_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        actual = (SOURCE / "dlls/sven_shockrifle_effects.cpp").read_text()
        actual = actual[actual.index("static CBasePlayerWeapon *shockAreaWeapons"):]
        fixture = (ROOT / "scripts/tests/fixtures/sven_shock_area.cpp").read_text()
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_VALID", valid)
                                              .replace("ACTUAL_AREA", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "dlls"),
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)
        self.assertIn("sven_shockrifle_effects.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())


if __name__ == "__main__":
    unittest.main()
