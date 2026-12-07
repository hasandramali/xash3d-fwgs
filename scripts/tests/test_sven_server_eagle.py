import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class EagleFoundation(unittest.TestCase):
    def test_reference_spot_and_prediction_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["eagle_contract"]
        self.assertEqual(contract["windows_entrypoints"]["PredictionWriter"], "0x1013bf20")
        self.assertEqual(contract["spot"]["windows_spawn"], "0x1013ab00")
        self.assertEqual(contract["spot"]["linux_spawn"], "0x00346f9a")
        self.assertEqual(contract["spot"]["sprite"], "sprites/laserdot.spr")
        self.assertAlmostEqual(contract["spot"]["scale"], 0.35, places=7)
        self.assertEqual(contract["spot"]["object_caps"], 0x80000000)
        writers = json.loads(SNAPSHOT.read_text())["wire_writers"]
        windows = "\n".join(writers["EaglePredictionWindows"]["instructions"])
        self.assertIn("movl\t%eax, 0x38(%esi)", windows)
        self.assertIn("movl\t%eax, 0x3c(%esi)", windows)
        self.assertIn("movl\t%eax, 0x40(%esi)", windows)
        header = (SOURCE / "dlls/weapons.h").read_text()
        spot = header.split("class CSvenEagleSpot :", 1)[1].split("\n};", 1)[0]
        self.assertIn("return FCAP_DONT_SAVE;", spot)
        self.assertIn("sven_eagle.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_spot_lifecycle(self):
        source = (SOURCE / "dlls/sven_eagle.cpp").read_text()
        actual = "\n".join(function(source, signature) for signature in (
            "CSvenEagleSpot *CSvenEagleSpot::CreateSpot(", "void CSvenEagleSpot::Spawn(",
            "void CSvenEagleSpot::Precache(", "void CSvenEagleSpot::Suspend(",
            "void CSvenEagleSpot::Revive("))
        fixture = (ROOT / "scripts/tests/fixtures/sven_eagle_spot.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_METHODS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)
