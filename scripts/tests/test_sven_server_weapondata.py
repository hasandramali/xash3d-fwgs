import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class WeaponData(unittest.TestCase):
    def test_reference_common_snapshot(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["weapondata_contract"]
        self.assertEqual(contract["windows_entrypoint"], "0x1012d200")
        self.assertEqual(contract["linux_entrypoint"], "0x0030a1f0")
        self.assertEqual(contract["native_record_bytes"], 88)
        self.assertEqual(contract["native_records"], 256)
        self.assertEqual(contract["local_records"], 64)
        self.assertEqual(contract["zoom_wire_offset"], "0x30")
        instructions = "\n".join(data["wire_writers"]["WeaponDataWindows"]["instructions"])
        self.assertIn("pushl\t$0x5800", instructions)
        self.assertIn("imull\t$0x58, %eax, %ecx", instructions)
        self.assertIn("movl\t%eax, 0x30(%ecx)", instructions)
        self.assertIn("calll\t*0x298(%eax)", instructions)
        linux = "\n".join(data["wire_writers"]["WeaponDataLinux"]["instructions"])
        self.assertIn("movl\t%eax, 0x30(%edi)", linux)
        self.assertIn("calll\t*0x29c(%edx)", linux)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_snapshot_and_lifetime_guards(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        writer = function((SOURCE / "dlls/weapons.h").read_text(),
                          "inline void CBasePlayerWeapon::GetWeaponPredictionData(")
        actual += writer.replace("CBasePlayerWeapon::GetWeaponPredictionData(",
                                 "CBasePlayerWeapon::DefaultPredictionData(") + "\n"
        actual += function((SOURCE / "dlls/client.cpp").read_text(), "int GetWeaponData(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_weapondata.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            translation = fixture.replace("ACTUAL_METHODS", handles + actual)
            (path / "test.cpp").write_text(translation)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                "-I", str(SOURCE / "common"), str(path / "test.cpp"),
                                "-o", str(path / "test")], check=True, capture_output=True, text=True)
                result = subprocess.run([str(path / "test")], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
