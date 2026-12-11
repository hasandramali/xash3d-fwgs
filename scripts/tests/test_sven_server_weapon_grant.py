from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class WeaponGrant(unittest.TestCase):
    def test_exclusive_hold_field_is_server_only_and_saved(self):
        header = (SOURCE / "dlls/weapons.h").read_text()
        self.assertIn("#if !CLIENT_DLL\n\tBOOL m_bExclusiveHold;\n#endif", header)
        source = (SOURCE / "dlls/weapons.cpp").read_text()
        self.assertIn("DEFINE_FIELD( CBasePlayerItem, m_bExclusiveHold, FIELD_BOOLEAN )", source)

    def test_build_and_lifecycle_registration(self):
        self.assertIn("sven_weapon_grant.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        source = (SOURCE / "dlls/client.cpp").read_text()
        for signature in ("void ServerActivate(", "void ServerDeactivate("):
            self.assertIn("SvenResetWeaponGrants();", function(source, signature))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_checked_grant_with_lifecycle_and_rejection_guards(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity * EHANDLE::operator -> ()",
                          "CBaseEntity *EHANDLE::operator = (", "EHANDLE::operator int ()"):
            handles += function(base, signature) + "\n"
        actual = (SOURCE / "dlls/sven_weapon_grant.cpp").read_text()
        actual = "\n".join(line for line in actual.splitlines() if not line.startswith("#include"))
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        pickup = function((SOURCE / "dlls/sven_shockroach.cpp").read_text(),
                          "void CSvenShockRoach::PickupUse(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_weapon_grant.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_VALID", valid)
                                              .replace("ACTUAL_ROACH_PICKUP", pickup)
                                              .replace("ACTUAL_CORE", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
