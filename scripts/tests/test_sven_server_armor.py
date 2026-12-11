import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class Armor(unittest.TestCase):
    def test_reference_capacity_and_consumers(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(data["armor_contract"]["config_names"], ["startarmor", "maxarmor"])
        self.assertEqual(data["armor_contract"]["battery_touch"], "0x101c7720")
        self.assertEqual(data["armor_contract"]["player_take_armor"], "0x101fae20")
        writers = data["wire_writers"]
        stats = "\n".join(writers["LoadoutPlayerStats"]["instructions"])
        self.assertIn("movss\t%xmm0, 0x1b8(%eax)", stats)
        spawn = "\n".join(writers["PlayerSpawn"]["instructions"])
        self.assertIn("movl\t$0x42c80000, 0x1b8(%eax)", spawn)
        battery = "\n".join(writers["BatteryTouch"]["instructions"])
        self.assertIn("ucomiss\t0x1b8(%eax), %xmm0", battery)
        self.assertIn("movl\t0x5c(%eax), %edx", battery)
        grant = "\n".join(writers["EntityTakeArmor"]["instructions"])
        self.assertIn("comiss\t0x1b8(%edx), %xmm0", grant)
        self.assertIn("movss\t%xmm1, 0x1bc(%eax)", grant)
        charger = "\n".join(writers["ArmorChargerDeny"]["instructions"])
        self.assertIn("comiss\t0x1b8(%eax), %xmm0", charger)
        self.assertIn("jae\t0x102a1fff", charger)
        self.assertEqual(next(entry["size"] for entry in data["messages"]
                              if entry["name"] == "Battery"), 2)
        client = function((SOURCE / "cl_dll/battery.cpp").read_text(), "int CHudBattery::MsgFunc_Battery(")
        self.assertIn("READ_SHORT()", client)
        source = (SOURCE / "dlls/player.cpp").read_text()
        self.assertIn("pev->armortype = 100;", function(source, "void CBasePlayer::Spawn("))
        self.assertIn("DEFINE_ENTITY_FIELD( armortype, FIELD_FLOAT )",
                      (SOURCE / "dlls/util.cpp").read_text())

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for armor fixture")
    def test_actual_battery_and_charger_capacity(self):
        capacity = function((SOURCE / "dlls/player.cpp").read_text(), "float CBasePlayer::GetArmorCapacity(")
        grant = function((SOURCE / "dlls/player.cpp").read_text(), "int CBasePlayer::GiveArmor(")
        heal = function((SOURCE / "dlls/player.cpp").read_text(), "int CBasePlayer::TakeHealthWithLimit(")
        health = function((SOURCE / "dlls/healthkit.cpp").read_text(), "BOOL CHealthKit::MyTouch(")
        items = (SOURCE / "dlls/items.cpp").read_text().split("class CItemBattery :", 1)[1]
        start = items.index("BOOL MyTouch(")
        battery = items[start:items.index("\n\t}", start) + 3]
        charger = function((SOURCE / "dlls/h_battery.cpp").read_text(), "void CRecharge::Use(")
        fixture = r'''
#include <cassert>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <limits>
#include <string>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define DEAD_NO 0
#define WEAPON_SUIT 31
#define MAX_NORMAL_BATTERY 100
#define Q_min(first,second) std::min(first,second)
#define STRING(value) (value)
#define ENT(value) (value)
#define EMIT_SOUND(...) (++sounds)
#define MESSAGE_BEGIN(...) (++messages)
#define WRITE_STRING(...) ((void)0)
#define MESSAGE_END() ((void)0)
#define SUIT_NEXT_IN_30SEC 30
typedef int USE_TYPE;
struct Vars {
    float armorvalue=0,armortype=100,frame=0,nextthink=0,ltime=0;
    float health=0,max_health=100;
    unsigned weapons=1u<<31;
    int deadflag=0,takedamage=1;
    const char *classname="item_battery";
};
static int sounds=0,messages=0;
struct CBaseEntity {
    Vars vars; Vars *pev=&vars;
    bool player=false;
    bool IsPlayer() const { return player; }
};
struct CBasePlayer : CBaseEntity {
    CBasePlayer() { player=true; pev->health=100; }
    float GetArmorCapacity() const;
    int GiveArmor(float,int=0);
    int TakeHealthWithLimit(float,int=0);
    void *edict() { return this; }
    std::string report;
    void SetSuitUpdate(const char *text,int,int) { report=text; }
};
struct { float batteryCapacity=15,healthkitCapacity=25; } gSkillData;
struct { float time=1; } globals;
static auto gpGlobals=&globals;
struct { float value=1; } chargerfix;
struct CItemBattery : CBaseEntity { int m_iHealthCap=0; BOOL MyTouch(CBasePlayer *); };
struct CHealthKit : CBaseEntity { int m_iHealthCap=0; BOOL MyTouch(CBasePlayer *); };
struct CRecharge : CBaseEntity {
    int m_iJuice=20,m_iOn=0;
    float m_flSoundTime=0,m_flNextCharge=0;
    CBaseEntity *m_hActivator=nullptr;
    void Off() { m_iOn=0; }
    template<typename Callback> void SetThink(Callback) {}
    void Use(CBaseEntity *,CBaseEntity *,USE_TYPE,float);
};
'''
        fixture += capacity + "\n" + grant + "\n" + heal + "\n" + health + "\n"
        fixture += battery.replace("BOOL MyTouch(", "BOOL CItemBattery::MyTouch(", 1) + "\n" + charger
        fixture += r'''
int main() {
    CBasePlayer player;
    CItemBattery battery;
    assert(player.GetArmorCapacity()==100);
    player.pev->armorvalue=95;
    assert(battery.MyTouch(&player) && player.pev->armorvalue==100);
    assert(!battery.MyTouch(&player));
    player.pev->armortype=250;
    assert(battery.MyTouch(&player) && player.pev->armorvalue==115);
    player.pev->armorvalue=248;
    assert(battery.MyTouch(&player) && player.pev->armorvalue==250);
    assert(!battery.MyTouch(&player));
    player.pev->armorvalue=300;
    assert(!battery.MyTouch(&player) && player.pev->armorvalue==300);
    player.pev->armorvalue=0; player.pev->deadflag=1;
    assert(!battery.MyTouch(&player));
    player.pev->deadflag=0; player.pev->weapons=0;
    assert(!battery.MyTouch(&player));
    player.pev->weapons=1u<<31;
    player.pev->armortype=32767; player.pev->armorvalue=32760;
    assert(battery.MyTouch(&player) && player.pev->armorvalue==32767);
    for(float invalid : {0.0f,-1.0f,32768.0f,std::numeric_limits<float>::infinity(),
                         std::numeric_limits<float>::quiet_NaN()}) {
        player.pev->armortype=invalid;
        assert(player.GetArmorCapacity()==100);
    }
    CRecharge charger;
    CBaseEntity npc;
    charger.Use(nullptr,nullptr,0,0); charger.Use(&npc,nullptr,0,0);
    assert(charger.m_iJuice==20);
    player.pev->armortype=250; player.pev->armorvalue=249.5f;
    charger.Use(&player,nullptr,0,0);
    assert(charger.m_iJuice==19 && player.pev->armorvalue==250);
    gpGlobals->time+=1;
    charger.Use(&player,nullptr,0,0); assert(charger.m_iJuice==19);
    player.pev->armorvalue=300; charger.Use(&player,nullptr,0,0);
    assert(charger.m_iJuice==19 && player.pev->armorvalue==300);
    chargerfix.value=0; charger.Use(&player,nullptr,0,0);
    assert(charger.m_iJuice==19 && player.pev->armorvalue==300);
    gpGlobals->time+=1; player.pev->armorvalue=100;
    charger.Use(&player,nullptr,0,0);
    assert(charger.m_iJuice==18 && player.pev->armorvalue==101);
    charger.Use(&player,nullptr,0,0); assert(charger.m_iJuice==18);
    gpGlobals->time+=1; player.pev->weapons=0;
    charger.Use(&player,nullptr,0,0); assert(charger.m_iJuice==18);
    player.pev->weapons=1u<<31; charger.m_iJuice=0;
    charger.Use(&player,nullptr,0,0); assert(player.pev->armorvalue==101);
    battery.m_iHealthCap=200; battery.pev->health=75;
    player.pev->armorvalue=150; player.pev->armortype=100;
    assert(battery.MyTouch(&player) && player.pev->armorvalue==200 && player.pev->armortype==100);
    assert(!battery.MyTouch(&player));
    battery.m_iHealthCap=-1; player.pev->armorvalue=0;
    assert(!battery.MyTouch(&player));
    battery.m_iHealthCap=32768; assert(!battery.MyTouch(&player));
    battery.m_iHealthCap=0; player.pev->takedamage=0; assert(!battery.MyTouch(&player));
    player.pev->takedamage=1;
    assert(player.GiveArmor(0) && player.pev->armorvalue==0);
    player.pev->health=50;
    assert(player.TakeHealthWithLimit(0) && player.pev->health==50);
    for(float amount : {-1.0f,std::numeric_limits<float>::infinity(),
                        std::numeric_limits<float>::quiet_NaN()}) {
        assert(!player.GiveArmor(amount));
        assert(!player.TakeHealthWithLimit(amount));
    }
    CHealthKit kit;
    player.pev->health=50;
    for(float amount : {0.0f,-1.0f,std::numeric_limits<float>::infinity(),
                        std::numeric_limits<float>::quiet_NaN()}) {
        gSkillData.healthkitCapacity=amount;
        const int beforeMessages=messages,beforeSounds=sounds;
        assert(!kit.MyTouch(&player) && player.pev->health==50);
        assert(messages==beforeMessages && sounds==beforeSounds);
    }
    gSkillData.healthkitCapacity=25;
    player.pev->health=90;
    assert(kit.MyTouch(&player) && player.pev->health==100);
    assert(!kit.MyTouch(&player));
    kit.pev->health=70; kit.m_iHealthCap=200;
    assert(kit.MyTouch(&player) && player.pev->health==170 && player.pev->max_health==100);
    assert(kit.MyTouch(&player) && player.pev->health==200);
    assert(!kit.MyTouch(&player));
    kit.m_iHealthCap=-1; assert(!kit.MyTouch(&player));
    kit.m_iHealthCap=0; player.pev->health=50; player.pev->takedamage=0;
    assert(kit.MyTouch(&player) && player.pev->health==100);
    player.pev->deadflag=1; assert(!kit.MyTouch(&player));
    player.pev->deadflag=0; player.pev->health=0; assert(!kit.MyTouch(&player));
    player.pev->health=std::numeric_limits<float>::quiet_NaN(); assert(!kit.MyTouch(&player));
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "armor.cpp"
            executable = Path(directory) / "armor"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
