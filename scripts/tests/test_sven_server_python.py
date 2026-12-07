import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class PythonControl(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_primary_attack_and_real_handle_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        actual += function((SOURCE / "dlls/python.cpp").read_text(), "void CPython::PrimaryAttack(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_python_primary.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_METHODS", actual))
            for client in (0, 1):
                for prediction in (0, 1):
                    subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                    "-fno-sanitize-recover=all", f"-DCLIENT_DLL={client}",
                                    f"-DCLIENT_WEAPONS={prediction}", str(path / "test.cpp"),
                                    "-o", str(path / "test")], check=True)
                    subprocess.run([str(path / "test")], check=True)

    def test_reference_control_contract(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["python_control_contract"]
        self.assertEqual(contract["entrypoints"]["SecondaryAttack"], "0x10228790")
        self.assertEqual(contract["linux_entrypoints"]["SecondaryAttack"], "0x004b5036")
        self.assertEqual(contract["secondary_delay"], 0.6)
        self.assertEqual(contract["holster_delay"], 1)
        self.assertEqual(contract["reload_seconds"], 2.5)
        self.assertEqual(contract["reload_sound_delay"], 1.5)
        self.assertEqual(contract["primary_delay"], 0.75)
        self.assertEqual(contract["fire_event"], "events/python.sc")
        self.assertEqual(contract["entrypoints"]["PrimaryAttack"], "0x10228360")
        self.assertEqual(contract["linux_entrypoints"]["PrimaryAttack"], "0x004b530e")
        self.assertEqual(contract["primary_weapon_volume"], 1536)
        self.assertEqual(contract["native_bullet_enum"], 5)
        self.assertEqual(contract["entrypoints"]["WeaponIdle"], "0x10228960")
        self.assertEqual(contract["linux_entrypoints"]["WeaponIdle"], "0x004b50f6")
        literals = contract["idle_literals"]
        self.assertEqual(literals["server.dll"], literals["server.so"])
        idle = literals["server.dll"]
        self.assertEqual([idle[name] for name in ("threshold1", "threshold2", "threshold3")], [0.4, 0.75, 0.9])
        self.assertEqual([idle[name] for name in ("scale1", "scale2", "scale3", "scale4")], [10, 20, 60, 70])
        self.assertEqual(idle["short_base"], 71 / 30)
        self.assertEqual(idle["long_base"], 170 / 30)
        self.assertEqual(contract["primary_cones"], contract["linux_primary_cones"])
        for name, expected in (("moving", 0.0349), ("standing", 0.02618), ("crouched", 0.01745)):
            self.assertAlmostEqual(contract["primary_cones"][name], expected, places=7)
        windows = "\n".join(data["wire_writers"]["PythonSecondaryWindows"]["instructions"])
        linux = "\n".join(data["wire_writers"]["PythonSecondaryLinux"]["instructions"])
        self.assertIn("fstps\t0x1e0(%esi)", windows)
        self.assertIn("fstps\t0x1ec(%eax)", linux)
        self.assertNotIn("0x4(", windows)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_methods_for_both_timer_models_and_client_regression(self):
        source = (SOURCE / "dlls/python.cpp").read_text()
        actual = function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultReload(")
        actual += "\n" + function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::StartReload(")
        for signature in ("static BOOL PythonClassicModels(", "void CPython::Precache(",
                          "void CPython::Spawn(", "BOOL CPython::Deploy(", "void CPython::Holster(",
                          "void CPython::SecondaryAttack(", "void CPython::Reload(",
                          "void CPython::WeaponIdle("):
            actual += "\n" + function(source, signature)
        fixture = (ROOT / "scripts/tests/fixtures/sven_python_control.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "test.cpp").write_text(fixture.replace("ACTUAL_METHODS", actual))
            for client in (0, 1):
                for prediction in (0, 1):
                    subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                    "-fno-sanitize-recover=all", f"-DCLIENT_DLL={client}",
                                    f"-DCLIENT_WEAPONS={prediction}", str(path / "test.cpp"),
                                    "-o", str(path / "test")], check=True)
                    subprocess.run([str(path / "test")], check=True)
