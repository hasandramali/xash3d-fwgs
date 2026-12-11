from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ShockWeapon(unittest.TestCase):
    def test_registration_waits_for_complete_weapon(self):
        source = (SOURCE / "dlls/sven_shockrifle.cpp").read_text()
        self.assertNotIn("LINK_ENTITY_TO_CLASS", source)
        self.assertIn("sven_shockrifle.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        player = (SOURCE / "dlls/player.cpp").read_text()
        for name, length in (("SRPrimed", 5), ("SRPrimedOff", 1)):
            self.assertIn(f'REG_USER_MSG( "{name}", {length} )', player)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_core_charge_metadata_holster_and_callback_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        core = (SOURCE / "dlls/sven_shockrifle.cpp").read_text()
        core = "\n".join(line for line in core.splitlines() if not line.startswith("#include"))
        actual_header = (SOURCE / "dlls/sven_shockrifle.h").read_text()
        fixture = (ROOT / "scripts/tests/fixtures/sven_shock_weapon.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_VALID", valid)
                                              .replace("ACTUAL_HEADER", actual_header)
                                              .replace("ACTUAL_CORE", core))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-Wno-invalid-offsetof",
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)
