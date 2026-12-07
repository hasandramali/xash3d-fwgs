import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class SkillBackend(unittest.TestCase):
    def test_reference_charger_skill_backend(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(data["armor_contract"]["charger_skill_cvar"], "sk_suitcharger")
        self.assertEqual(data["armor_contract"]["battery_skill_cvar"], "sk_battery")
        reader = "\n".join(data["wire_writers"]["ArmorChargerCapacity"]["instructions"])
        self.assertIn("cvttss2si\t0x104e3bd8, %eax", reader)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for skill fixture")
    def test_actual_coop_skill_survives_deathmatch_overrides(self):
        base = function((SOURCE / "dlls/gamerules.cpp").read_text(), "void CGameRules::RefreshSkillData (")
        multiplayer = function((SOURCE / "dlls/multiplay_gamerules.cpp").read_text(),
                               "void CHalfLifeMultiplay::RefreshSkillData(")
        lookup = function((SOURCE / "dlls/skill.cpp").read_text(), "float GetSkillCvar(")
        fields = re.findall(r'gSkillData\.(\w+) = GetSkillCvar\s*\(\s*"(\w+)"\s*\)', base)
        self.assertGreater(len(fields), 60)
        fixture = r'''
#include <cassert>
#include <cstdio>
#include <map>
#include <string>
#include <vector>
#define DLL_GLOBAL
#define at_console 0
#define ALERT(...) ((void)0)
#include "skill.h"
skilldata_t gSkillData{};
int g_iSkillLevel=0;
static std::map<std::string,float> cvars;
#define CVAR_GET_FLOAT(name) cvars[name]
struct CGameRules { virtual void RefreshSkillData(); };
struct CHalfLifeMultiplay : CGameRules {
    bool coop=true;
    bool IsCoOp() const { return coop; }
    void RefreshSkillData() override;
};
'''
        fixture += lookup + "\n" + base + "\n" + multiplayer
        fixture += '\nint main() {\nCHalfLifeMultiplay rules;\ncvars["skill"]=2;\n'
        for index, (_, cvar) in enumerate(fields):
            fixture += f'cvars["{cvar}2"]={index + 200}.25f;\n'
        fixture += "rules.RefreshSkillData();\nassert(gSkillData.iSkillLevel==2 && g_iSkillLevel==2);\n"
        for field, cvar in fields:
            fixture += f'assert(gSkillData.{field}==cvars["{cvar}2"]);\n'
        overrides = re.findall(r'gSkillData\.(\w+) = (\d+);', multiplayer)
        fixture += "rules.coop=false; rules.RefreshSkillData();\n"
        for field, value in overrides:
            fixture += f"assert(gSkillData.{field}=={value});\n"
        fixture += 'rules.coop=true; cvars["sk_suitcharger2"]=175; cvars["sk_plr_9mm_bullet2"]=31;\n'
        fixture += "rules.RefreshSkillData(); assert(gSkillData.suitchargerCapacity==175 && gSkillData.plrDmg9MM==31);\n"
        fixture += 'cvars["skill"]=0; cvars["sk_suitcharger1"]=50; rules.RefreshSkillData();\n'
        fixture += "assert(gSkillData.iSkillLevel==1 && gSkillData.suitchargerCapacity==50);\n"
        fixture += 'cvars["skill"]=4; cvars["sk_suitcharger3"]=75; rules.RefreshSkillData();\n'
        fixture += "assert(gSkillData.iSkillLevel==3 && gSkillData.suitchargerCapacity==75);\n}\n"
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "skill.cpp"
            executable = Path(directory) / "skill"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "dlls"),
                            str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
