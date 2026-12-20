from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class WeaponTimers(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_timer_dispatch_and_callback_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        actual = (SOURCE / "dlls/sven_weapon_timers.cpp").read_text()
        actual = "\n".join(line for line in actual.splitlines() if not line.startswith("#include"))
        player = (SOURCE / "dlls/player.cpp").read_text()
        start = player.index("\tEHANDLE weaponTimerOwner;")
        callsite = player[start:player.index("\n\tm_flNextAttack -=", start)]
        fixture = (ROOT / "scripts/tests/fixtures/sven_weapon_timers.cpp").read_text()
        fixture = (fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_VALID", valid)
                   .replace("ACTUAL_TIMERS", actual).replace("ACTUAL_CALLSITE", callsite))
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                compiled = subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                           "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                           str(folder / "test.cpp"), "-o", str(folder / "test")],
                                          capture_output=True, text=True)
                self.assertEqual(compiled.returncode, 0, compiled.stdout + compiled.stderr)
                subprocess.run([str(folder / "test")], check=True)

    def test_hook_is_server_only_and_legacy_fuser_default_is_retained(self):
        header = (SOURCE / "dlls/weapons.h").read_text()
        self.assertIn("#if !CLIENT_DLL\n\tvirtual void DecrementPredictionTimers( float elapsed );\n#endif", header)
        self.assertIn("sven_weapon_timers.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        postthink = function((SOURCE / "dlls/player.cpp").read_text(), "void CBasePlayer::PostThink(")
        self.assertEqual(postthink.count("SvenAdvanceWeaponTimers("), 1)
        self.assertNotIn("gun->pev->fuser1 =", postthink)


if __name__ == "__main__":
    unittest.main()
