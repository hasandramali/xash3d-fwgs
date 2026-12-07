import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class MonsterRevive(unittest.TestCase):
    def test_reference_and_death_hooks(self):
        contract = json.loads(SNAPSHOT.read_text())["medkit_contract"]["monster_revive"]
        self.assertEqual(contract["eligibility"], "0x101dc260")
        self.assertEqual(contract["schedule"], "0x101dc2d0")
        self.assertEqual(contract["completion"], "0x101ca800")
        self.assertEqual(contract["generic_vtable"], "0x10417c1c")
        self.assertEqual(contract["scientist_vtable"], "0x10438334")
        self.assertEqual(contract["health_fraction"], 0.5)
        self.assertEqual(contract["delay_seconds"], 0.5)
        self.assertEqual(contract["timeout_seconds"], 4)
        self.assertEqual(contract["eligibility_key"], "is_not_revivable")
        self.assertEqual(contract["not_revivable_field_i386"], "0x604")
        instructions = "\n".join(json.loads(SNAPSHOT.read_text())["wire_writers"]["MonsterReviveKeyValue"]["instructions"])
        self.assertIn("movb\t%al, 0x604(%ebx)", instructions)
        writer = "\n".join(json.loads(SNAPSHOT.read_text())["wire_writers"]["MonsterReviveComplete"]["instructions"])
        self.assertIn("calll\t*0x4(%eax)", writer)
        combat = (SOURCE / "dlls/combat.cpp").read_text()
        killed = function(combat, "void CBaseMonster::Killed(")
        self.assertLess(killed.index("CaptureMonsterRevivalState()"), killed.index("Remember( bits_MEMORY_KILLED"))
        monsters = (SOURCE / "dlls/monsters.cpp").read_text()
        self.assertIn("ResetMonsterRevival()", function(monsters, "void CBaseMonster::MonsterInit("))
        for field in ("m_fMonsterReviveSnapshot, FIELD_BOOLEAN", "m_fNotRevivable, FIELD_BOOLEAN",
                      "m_pfnMonsterCorpseThink, FIELD_FUNCTION",
                      "m_flMonsterReviveHealth, FIELD_FLOAT", "m_flMonsterReviveStarted, FIELD_TIME"):
            self.assertIn(field, monsters)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_monster_revival(self):
        source = (SOURCE / "dlls/sven_monster_revive.cpp").read_text()
        source = "\n".join(line for line in source.splitlines() if not line.startswith("#include"))
        source = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_ParseInteger(") + "\n" + \
            function((SOURCE / "dlls/monsters.cpp").read_text(), "void CBaseMonster::KeyValue(") + "\n" + source
        fixture = (ROOT / "scripts/tests/fixtures/sven_monster_revive.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "test.cpp").write_text(fixture.replace("ACTUAL_METHODS", source))
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=undefined", "-fno-sanitize-recover=all",
                            str(path / "test.cpp"), "-o", str(path / "test")],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(path / "test")], check=True, capture_output=True, text=True)
