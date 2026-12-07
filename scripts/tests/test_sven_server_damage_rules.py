import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class DamageRules(unittest.TestCase):
    def test_reference_rule_entries(self):
        data = json.loads(SNAPSHOT.read_text())
        methods = data["rules_entrypoints"]["methods"]
        self.assertEqual(methods["IsDeathmatch"], "0x101df7a0")
        self.assertEqual(methods["FlPlayerFallDamage"], "0x101e00d0")
        self.assertEqual(methods["FPlayerCanTakeDamage"], "0x101e0150")
        self.assertEqual(methods["PlayerRelationship"], "0x101e13f0")
        queries = "\n".join(data["wire_writers"]["GameRulesModeQueries"]["instructions"])
        self.assertIn("0x101df7a0: movb\t$0x1, %al", queries)
        relation = "\n".join(data["wire_writers"]["GameRulesRelationship"]["instructions"])
        self.assertIn("cmpl\t$-0x2, %eax", relation)
        self.assertIn("calll\t*0x48(%eax)", relation)
        self.assertEqual(data["rules_contract"]["fall_cvar"], "mp_falldamage")
        self.assertEqual(data["rules_contract"]["fall_constants"], {
            "safe_speed": 580, "damage_scale": 100, "speed_range": 444, "fixed_damage": 10,
        })
        self.assertEqual(data["rules_contract"]["player_virtual_methods"]["IsBSPModel"], "0x100fb090")

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for damage fixture")
    def test_actual_damage_and_relationship_rules(self):
        multiplayer = (SOURCE / "dlls/multiplay_gamerules.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <math.h>
#include <limits>
#include <stdio.h>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_GODMODE 64
#define FL_NOTARGET 128
#define CLASS_NONE 0
#define CLASS_ALIEN_BIOWEAPON 13
#define R_AL -2
#define GR_TEAMMATE 1
#define GR_NOTTEAMMATE 0
#define PLAYER_MAX_SAFE_FALL_SPEED 580
#define DAMAGE_FOR_FALL_SPEED (100.0f / 444)
#define STRING(value) (const char *)(value)
struct Vars { int flags=0; const char *model=nullptr; };
struct CBaseMonster;
struct CBaseEntity {
    Vars vars; Vars *pev=&vars;
    int classification=0; bool brush=false;
    virtual ~CBaseEntity() {}
    virtual int Classify() { return classification; }
    virtual BOOL IsBSPModel() { return brush; }
    virtual CBaseMonster *MyMonsterPointer() { return nullptr; }
};
struct CBaseMonster : CBaseEntity {
    int relationship=0, queries=0;
    CBaseMonster *MyMonsterPointer() override { return this; }
    virtual int IRelationship(CBaseEntity *target) {
        assert(classification>=0 && classification<=13);
        assert(target->Classify()>=0 && target->Classify()<=13);
        queries++; return relationship;
    }
};
struct CBasePlayer : CBaseMonster { float m_flFallVelocity=0; };
static struct { float value=0; } falldamage;
static struct { float coop=1; } globals;
static auto gpGlobals=&globals;
struct CHalfLifeMultiplay {
    BOOL IsCoOp();
    float FlPlayerFallDamage(CBasePlayer *player);
    int PlayerRelationship(CBaseEntity *player,CBaseEntity *target);
    BOOL FPlayerCanTakeDamage(CBasePlayer *player,CBaseEntity *attacker);
};
'''
        for signature in (
            "BOOL CHalfLifeMultiplay::IsCoOp(",
            "float CHalfLifeMultiplay::FlPlayerFallDamage(",
            "int CHalfLifeMultiplay::PlayerRelationship(",
            "BOOL CHalfLifeMultiplay::FPlayerCanTakeDamage(",
        ):
            fixture += function(multiplayer, signature) + "\n"
        fixture += r'''
int main() {
    CHalfLifeMultiplay rules;
    CBasePlayer player,other;
    player.classification=other.classification=2;
    assert(rules.PlayerRelationship(&player,&other)==GR_TEAMMATE);
    assert(!rules.PlayerRelationship(nullptr,&other));
    assert(!rules.PlayerRelationship(&player,nullptr));
    assert(!rules.FPlayerCanTakeDamage(&player,&other));
    assert(rules.FPlayerCanTakeDamage(&player,&player));
    assert(rules.FPlayerCanTakeDamage(&player,nullptr));
    CBaseEntity hostile,brush;
    hostile.classification=4;
    assert(rules.FPlayerCanTakeDamage(&player,&hostile));
    player.relationship=-2;
    assert(rules.PlayerRelationship(&player,&hostile)==GR_TEAMMATE);
    assert(!rules.FPlayerCanTakeDamage(&player,&hostile));
    hostile.pev->flags=FL_NOTARGET;
    int beforeNotarget=player.queries;
    assert(!rules.PlayerRelationship(&player,&hostile));
    assert(beforeNotarget==player.queries);
    assert(rules.FPlayerCanTakeDamage(&player,&hostile));
    other.pev->flags=FL_NOTARGET;
    assert(rules.PlayerRelationship(&player,&other)==GR_TEAMMATE);
    other.pev->flags=0; hostile.pev->flags=0;
    player.relationship=-3;
    assert(!rules.FPlayerCanTakeDamage(&player,&hostile));
    player.relationship=-1;
    assert(rules.FPlayerCanTakeDamage(&player,&hostile));
    player.relationship=0;
    brush.classification=2; brush.brush=true;
    assert(rules.FPlayerCanTakeDamage(&player,&brush));
    brush.brush=false; brush.pev->model="*12";
    assert(rules.FPlayerCanTakeDamage(&player,&brush));
    brush.pev->model="";
    assert(!rules.FPlayerCanTakeDamage(&player,&brush));
    player.pev->flags=FL_GODMODE;
    assert(!rules.FPlayerCanTakeDamage(&player,&brush));
    assert(!rules.FPlayerCanTakeDamage(&player,&hostile));
    assert(!rules.FPlayerCanTakeDamage(&player,&player));
    assert(rules.FPlayerCanTakeDamage(&player,nullptr));
    assert(!rules.FPlayerCanTakeDamage(nullptr,&other));
    player.pev->flags=0;
    player.relationship=-2;
    int queries=player.queries;
    for(int classification : {-1,14,99,2000000}) {
        hostile.classification=classification;
        assert(!rules.PlayerRelationship(&player,&hostile));
    }
    assert(queries==player.queries);
    player.classification=99;
    assert(!rules.PlayerRelationship(&player,&other));
    assert(queries==player.queries);
    globals.coop=0;
    assert(!rules.PlayerRelationship(&other,&other));
    assert(rules.FPlayerCanTakeDamage(&other,&other));
    assert(rules.FPlayerCanTakeDamage(&other,&player));
    player.pev->flags=FL_GODMODE;
    assert(rules.FPlayerCanTakeDamage(&player,&other));
    for(float mode : {-1.0f,-1.5f}) {
        falldamage.value=mode; player.m_flFallVelocity=1024;
        assert(rules.FlPlayerFallDamage(&player)==0);
        assert(player.m_flFallVelocity==1024);
    }
    for(float mode : {0.0f,-0.9f,-2.0f,2.0f,999.0f,
                     std::numeric_limits<float>::infinity(),
                     std::numeric_limits<float>::quiet_NaN()}) {
        falldamage.value=mode; player.m_flFallVelocity=1024;
        assert(rules.FlPlayerFallDamage(&player)==10);
        assert(player.m_flFallVelocity==1024);
    }
    for(float mode : {1.0f,1.9f}) {
        falldamage.value=mode; player.m_flFallVelocity=1024;
        assert(fabsf(rules.FlPlayerFallDamage(&player)-100)<0.001f);
        assert(player.m_flFallVelocity==444);
        player.m_flFallVelocity=580;
        assert(rules.FlPlayerFallDamage(&player)==0);
    }
    puts("Rules damage, ally classification, brush exception and fall modes passed.");
}
'''
        fixture = "#include <initializer_list>\n" + fixture
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "damage.cpp"
            executable = Path(directory) / "damage"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
