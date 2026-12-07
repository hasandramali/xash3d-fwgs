from pathlib import Path
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class EagleWeapon(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_weapon_methods_with_callback_lifetimes_and_timer_models(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/sven_eagle.cpp").read_text()
        start = source.index("class CSvenEagle :")
        weapon_class = source[start:source.index("\n};", start) + 3].replace("private:", "public:")
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::StartReload(") + "\n"
        actual += function(source, "static BOOL EagleStillOwned(") + "\n"
        fields = source.index("TYPEDESCRIPTION CSvenEagle::m_SaveData[]")
        actual += source[fields:source.index("\n};", fields) + 3] + "\n"
        for signature in ("int CSvenEagle::Save(", "int CSvenEagle::Restore(",
                          "void CSvenEagle::Precache(", "void CSvenEagle::Spawn(",
                          "int CSvenEagle::GetItemInfo(", "int CSvenEagle::AddToPlayer(",
                          "CBasePlayer *CSvenEagle::Owner(", "BOOL CSvenEagle::Deploy(",
                          "void CSvenEagle::RemoveSpot(", "void CSvenEagle::UpdateOnRemove(",
                          "void CSvenEagle::Holster(", "BOOL CSvenEagle::UpdateSpot(",
                          "void CSvenEagle::PrimaryAttack(", "void CSvenEagle::SecondaryAttack(",
                          "void CSvenEagle::Reload(", "void CSvenEagle::WeaponIdle("):
            actual += function(source, signature) + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_eagle_weapon.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                            .replace("ACTUAL_CLASS", weapon_class).replace("ACTUAL_METHODS", actual))
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)
                if prediction and importlib.util.find_spec("unicorn") and (ROOT / "steam-refs/sven/server.dll").is_file():
                    from test_sven_eagle_reference import compare_eagle_idle
                    compare_eagle_idle(self, folder / "test")

    def test_registration_and_damage_do_not_repurpose_existing_bullet_ids(self):
        source = (SOURCE / "dlls/sven_eagle.cpp").read_text()
        self.assertIn("LINK_ENTITY_TO_CLASS( weapon_eagle, CSvenEagle )", source)
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_eagle" )', (SOURCE / "dlls/weapons.cpp").read_text())
        enum = (SOURCE / "dlls/weapons.h").read_text().split("// bullet types", 1)[1].split("} Bullet;", 1)[0]
        self.assertLess(enum.index("BULLET_MONSTER_12MM"), enum.index("BULLET_PLAYER_EAGLE"))
        combat = (SOURCE / "dlls/combat.cpp").read_text()
        self.assertIn("(gSkillData.plrDmg357 / 3.0f) * 2.0f", combat)
        contract = json.loads(SNAPSHOT.read_text())["eagle_contract"]["bullet_contract"]
        self.assertEqual(contract["native_enum"], 6)
        self.assertEqual(contract["damage_source"], "sk_plr_357_bullet")
        self.assertEqual(contract["damage_divisor"], 3)
        self.assertEqual(contract["damage_multiplier"], 2)
        eagle = json.loads(SNAPSHOT.read_text())["eagle_contract"]
        self.assertAlmostEqual(eagle["fast_moving_cone"], 0.04362, places=7)
        self.assertAlmostEqual(eagle["fast_autoaim_sine"], 0.139173101, places=7)
        self.assertIn("AUTOAIM_8DEGREES", function(source, "void CSvenEagle::PrimaryAttack("))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_fractional_damage_uses_actual_bullet_case(self):
        combat = (SOURCE / "dlls/combat.cpp").read_text()
        start = combat.index("case BULLET_PLAYER_EAGLE:")
        branch = combat[start:combat.index("break;", start) + len("break;")]
        fixture = '''
#include <cassert>
#include <cmath>
struct Skill {float plrDmg357;} gSkillData;
struct Entity {float result;void TraceAttack(int,float amount,int,int *,int){result=amount;}} target,*pEntity=&target;
int main(){
    for(float skill:{66.0f,50.0f,0.0f,1.0f}){
        gSkillData.plrDmg357=skill;
        int pevAttacker=0,vecDir=0,tr=0;
        enum {BULLET_PLAYER_EAGLE=9,DMG_BULLET=2};
        switch(BULLET_PLAYER_EAGLE){ACTUAL_BRANCH}
        assert(std::fabs(target.result-skill*(2.0f/3.0f))<0.00001f);
    }
}
'''.replace("ACTUAL_BRANCH", branch).replace("#include <cassert>", "#include <cassert>\n#include <initializer_list>")
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=undefined",
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)
