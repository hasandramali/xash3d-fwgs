import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class DeathInventory(unittest.TestCase):
    def test_reference_and_lifecycle_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["death_inventory_contract"]
        self.assertEqual(contract["pack"], "0x101fbf10")
        self.assertEqual(contract["weapon_rule"], "0x101e12f0")
        self.assertEqual(contract["ammo_rule"], "0x101e1370")
        self.assertEqual(contract["cvars"], {"mp_weapon_droprules": "1", "mp_dropweapons": "1"})
        source = (SOURCE / "dlls/player.cpp").read_text()
        death = function(source, "void CBasePlayer::PlayerDeathThink(")
        self.assertLess(death.index("PackDeadPlayerItems()"), death.index("ProcessRevival()"))
        pack = function(source, "void CBasePlayer::PackDeadPlayerItems(")
        self.assertLess(pack.index("PackCoopDeathItems()"), pack.index("RemoveAllItems"))
        spawn = function(source, "void CBasePlayer::Spawn(")
        self.assertLess(spawn.index("RemoveAllItems"), spawn.index("m_fDeathInventoryProcessed = FALSE"))
        self.assertIn("m_fDeathInventoryProcessed, FIELD_BOOLEAN", source)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_death_transfer_and_weaponbox(self):
        source = (SOURCE / "dlls/sven_death_inventory.cpp").read_text()
        source = "\n".join(line for line in source.splitlines() if not line.startswith("#include"))
        weapons = (SOURCE / "dlls/weapons.cpp").read_text()
        methods = "\n".join(function(weapons, signature) for signature in (
            "BOOL CWeaponBox::PackWeapon(", "BOOL CWeaponBox::HasWeapon(",
            "int CWeaponBox::PackAmmoCount(", "int CWeaponBox::GiveAmmo("))
        methods = methods.replace("int CWeaponBox::PackAmmoCount( int iszName", "int CWeaponBox::PackAmmoCount( string_t iszName")
        methods = methods.replace("int *pIndex/* = NULL*/", "int *pIndex")
        fixture = (ROOT / "scripts/tests/fixtures/sven_death_inventory.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            translation = fixture.replace("ACTUAL_METHODS", methods + "\n" + source)
            (path / "test.cpp").write_text(translation)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-fsanitize=undefined",
                            "-fno-sanitize-recover=all", str(path / "test.cpp"),
                            "-o", str(path / "test")], check=True, capture_output=True, text=True)
            subprocess.run([str(path / "test")], check=True, capture_output=True, text=True)
