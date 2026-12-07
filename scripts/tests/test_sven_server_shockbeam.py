from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ShockBeam(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_projectile_methods_and_callback_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        actual = (SOURCE / "dlls/sven_shockbeam.cpp").read_text()
        actual = actual[actual.index("extern int gmsgShkFlash;"):]
        fixture = (ROOT / "scripts/tests/fixtures/sven_shockbeam.cpp").read_text()
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_VALID", valid)
                                              .replace("ACTUAL_PROJECTILE", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    def test_message_build_and_skill_registration(self):
        player = (SOURCE / "dlls/player.cpp").read_text()
        self.assertIn('gmsgShkFlash = REG_USER_MSG( "ShkFlash", 13 )', player)
        self.assertIn("sven_shockbeam.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        game = (SOURCE / "dlls/game.cpp").read_text()
        for name in ("sk_plr_shockrifle", "sk_shocktrooper_maxcharge"):
            self.assertIn('"' + name + '", "0", FCVAR_SERVER', game)
            self.assertIn("CVAR_REGISTER( &" + name + " )", game)
        source = (SOURCE / "dlls/sven_shockbeam.cpp").read_text()
        self.assertIn("DECAL_OFSCORCH1 + RANDOM_LONG( 0, 2 )", source)
        world = (SOURCE / "dlls/world.cpp").read_text()
        for index in range(1, 4):
            self.assertIn('"{ofscorch' + str(index) + '"', world)


if __name__ == "__main__":
    unittest.main()
