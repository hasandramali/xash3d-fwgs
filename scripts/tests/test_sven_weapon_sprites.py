from pathlib import Path
import json
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class WeaponSprites(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_metadata_lifetime_sprite_paths_and_menu_layout(self):
        self.run_fixture(False)

    @unittest.skipUnless(shutil.which("clang++") and (ROOT / "de_dust/sprites").is_dir(),
                         "Optional supplied Dust assets and clang++ required")
    def test_supplied_dust_weapon_records(self):
        self.run_fixture(True)

    def run_fixture(self, dust):
        ammo = (SOURCE / "cl_dll/ammo.cpp").read_text()
        header = (SOURCE / "cl_dll/ammohistory.h").read_text()
        resource = header[header.index("#define MAX_WEAPON_POSITIONS"):header.index("\nstruct WEAPON;")]
        slots = ammo[ammo.index("typedef struct { const char *name; int row; }"):ammo.index("\n// The ammo types")]
        tables = ammo[ammo.index("static char s_szCustSprDir"):ammo.index("void HUD_ResetWeaponResources(")]
        actual = "\n".join(function(ammo, signature) for signature in (
            "static const char *NormalizeSpriteDir(", "static HSPRITE LoadWeaponSprite(",
            "client_sprite_t *GetSpriteList( client_sprite_t *pList,",
            "void WeaponsResource::LoadWeaponSprites(", "void HUD_ResetWeaponResources(",
            "int CHudAmmo::MsgFunc_WeaponList(", "int CHudAmmo::MsgFunc_CustWeapon(",
            "int CHudAmmo::MsgFunc_WeaponSpr(", 'extern "C" void DLLEXPORT HUD_SvenWeaponData(',
            "int WeaponsResource::HasAmmo(", "int WeaponsResource::CountAmmo(",
            "WEAPON *WeaponsResource::GetFirstPos(", "WEAPON* WeaponsResource::GetNextActivePos(",
            "static void WeaponMenuDimensions(", "int CHudAmmo::DrawWList("))
        assets = []
        if dust:
            folder = ROOT / "de_dust/sprites"
            for path in sorted(folder.rglob("*.txt")):
                name = "sprites/" + path.relative_to(folder).as_posix()
                assets.append("files[" + json.dumps(name) + "]=" + json.dumps(path.read_text()) + ";")
                records = []
                for line in path.read_text().splitlines():
                    records.extend(line.split("//", 1)[0].split())
                self.assertEqual(len(records), 1 + int(records[0]) * 7)
                for index in range(1, len(records), 7):
                    sprite = folder / (records[index + 2] + ".spr")
                    if sprite.exists():
                        width, height = struct.unpack_from("<ii", sprite.read_bytes(), 20)
                        left, top, wide, tall = map(int, records[index + 3:index + 7])
                        self.assertTrue(0 <= left < left + wide <= width)
                        self.assertTrue(0 <= top < top + tall <= height)
            for path in sorted(folder.rglob("*.spr")):
                assets.append("textures[" + json.dumps("sprites/" + path.relative_to(folder).as_posix()) + "]=nextTexture++;")
            for index, path in enumerate(sorted((folder / "dust_weapons").glob("*.txt"))):
                assets.append("registerWeapon(" + str(index + 40) + "," + json.dumps(path.stem) + ',"dust_weapons",' +
                              ("true" if index % 2 else "false") + ");")
                assets.append("assert(gWR.GetWeapon(" + str(index + 40) + ")->hActive && gWR.GetWeapon(" +
                              str(index + 40) + ")->hInactive);")
        fixture = (ROOT / "scripts/tests/fixtures/sven_weapon_sprites.cpp").read_text()
        fixture = (fixture.replace("ACTUAL_RESOURCE", resource).replace("ACTUAL_SLOTS", slots)
                   .replace("ACTUAL_TABLES", tables).replace("ACTUAL_METHODS", actual)
                   .replace("SUPPLIED_ASSETS", "\n".join(assets)))
        with tempfile.TemporaryDirectory() as temporary:
            source = Path(temporary) / "sprites.cpp"
            source.write_text(fixture)
            binary = Path(temporary) / "sprites"
            subprocess.run(["clang++", "-std=c++14", "-I", str(SOURCE / "cl_dll"),
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                            str(source), "-o", str(binary)], check=True)
            subprocess.run([str(binary)], check=True)
