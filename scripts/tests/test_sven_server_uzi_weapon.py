from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class UziWeapon(unittest.TestCase):
    def test_standalone_dispatch_is_manual_only(self):
        player = (SOURCE / "dlls/player.cpp").read_text()
        drop = function(player, "void CBasePlayer::DropPlayerItem(")
        self.assertIn("boxHandle = NULL;", drop)
        self.assertLess(drop.index("DropStandalone()"), drop.index("weapon->pszAmmo1()"))
        self.assertLess(drop.index("DropStandalone()"), drop.index("CreateWeaponDropEntity("))
        self.assertIn("standalone != CBasePlayerItem::DROP_NOT_HANDLED || !weaponValid()", drop)
        strip = function(player, "void CBasePlayer::RemoveAllItems(")
        self.assertNotIn("DropStandalone", strip)
        self.assertIn("->Drop();", strip)
        destroy = function((SOURCE / "dlls/weapons.cpp").read_text(), "void CBasePlayerItem::Drop(")
        self.assertNotIn("DropStandalone", destroy)
        self.assertIn("SUB_Remove", destroy)
        header = (SOURCE / "dlls/weapons.h").read_text()
        self.assertIn("#if !CLIENT_DLL\n\tenum StandaloneDropResult", header)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_weapon_both_timer_models(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/sven_uzi.cpp").read_text()
        start = source.index("class CSvenUzi :")
        weapon_class = source[start:source.index("\n};", start) + 3].replace("private:", "public:")
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        weapons = (SOURCE / "dlls/weapons.cpp").read_text()
        for signature in ("BOOL CBasePlayerWeapon::DefaultReload(", "BOOL CBasePlayerWeapon::StartReload(",
                          "int CBasePlayerWeapon::TransferReloadAmmo(", "void CBasePlayerItem::CheckRespawn(",
                          "BOOL CBasePlayerWeapon::DefaultDeploy(",
                          "CBaseEntity *CreateWeaponDropEntity(", "BOOL CBasePlayerItem::PackDrop(",
                          "BOOL CWeaponBox::PackWeapon(", "BOOL CWeaponBox::HasWeapon(",
                          "int CWeaponBox::PackAmmoCount(", "int CWeaponBox::GiveAmmo(", "void CWeaponBox::Kill("):
            actual += function(weapons, signature) + "\n"
        actual = actual.replace("int CWeaponBox::PackAmmoCount( int iszName", "int CWeaponBox::PackAmmoCount( string_t iszName")
        actual = actual.replace("int *pIndex/* = NULL*/", "int *pIndex")
        actual = actual.replace("int skiplocal /* = 0 */", "int skiplocal")
        player = (SOURCE / "dlls/player.cpp").read_text()
        actual += function(player, "static CBasePlayerItem **FindPlayerItemLink(") + "\n"
        actual += function(player, "static BOOL SvenCanDropNamedWeapon(") + "\n"
        actual += function(player, "void CBasePlayer::DropPlayerItem(") + "\n"
        actual += source[source.index("TYPEDESCRIPTION CSvenUzi::m_SaveData[]"):]
        postframe = function(weapons, "void CBasePlayerWeapon::ItemPostFrame(")
        completion = postframe[postframe.index("\n\tif( ( m_fInReload )"):postframe.index("\n\tif( !(m_pPlayer->pev->button")]
        fixture = (ROOT / "scripts/tests/fixtures/sven_uzi_weapon.cpp").read_text()
        item_header = (SOURCE / "dlls/weapons.h").read_text()
        start = item_header.index("\tenum StandaloneDropResult")
        standalone = item_header[start:item_header.index("\n\tvirtual BOOL HasExtraDrop", start)]
        fixture = fixture.replace("ACTUAL_STANDALONE_DROP", standalone)
        fixture = fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_CLASS", weapon_class)
        fixture = fixture.replace("ACTUAL_METHODS", actual).replace("ACTUAL_RELOAD_COMPLETION", completion)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)

    def test_registration(self):
        source = (SOURCE / "dlls/sven_uzi.cpp").read_text()
        for name in ("weapon_uzi", "weapon_uziakimbo"):
            self.assertIn(f"LINK_ENTITY_TO_CLASS( {name}, CSvenUzi )", source)
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_uzi" )', (SOURCE / "dlls/weapons.cpp").read_text())
        self.assertIn("sven_uzi.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        self.assertIn('CVAR_REGISTER( &sk_plr_uzi )', (SOURCE / "dlls/game.cpp").read_text())
