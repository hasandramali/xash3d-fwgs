from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class WeaponRespawn(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_callbacks_and_entity_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        weapons = (SOURCE / "dlls/weapons.cpp").read_text()
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        for signature in ("void CBasePlayerItem::CheckRespawn(", "CBaseEntity* CBasePlayerItem::Respawn("):
            actual += function(weapons, signature) + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_weapon_respawn.cpp").read_text()
        fixture = fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_METHODS", actual)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

