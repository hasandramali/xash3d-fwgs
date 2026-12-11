import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class Equipment(unittest.TestCase):
    def test_reference_medkit_metadata_and_registry(self):
        data = json.loads(SNAPSHOT.read_text())
        medkit = data["medkit_contract"]
        self.assertEqual(medkit["ammo_name"], "health")
        self.assertEqual(medkit["ammo_entity"], "ammo_medkit")
        self.assertEqual(medkit["entrypoints"]["PrimaryAttack"], "0x101c5990")
        self.assertEqual(medkit["entrypoints"]["SecondaryAttack"], "0x101c5f90")
        factory = "\n".join(data["wire_writers"]["MedkitFactory"]["instructions"])
        self.assertIn("movl\t$0x10428fd0, (%edi)", factory)
        info = "\n".join(data["wire_writers"]["MedkitItemInfo"]["instructions"])
        self.assertIn("movl\t$0x10429290, 0x8(%eax)", info)
        self.assertIn("movl\t$0x64, 0xc(%eax)", info)
        self.assertIn("movl\t$0x12, 0x30(%eax)", info)
        self.assertIn("movl\t$0x2, 0x4(%eax)", info)
        ammo = "\n".join(data["wire_writers"]["MedkitAmmoFactory"]["instructions"])
        self.assertIn("movl\t$0xa, 0x1a4(%esi)", ammo)
        self.assertIn("movl\t$0x64, 0x1ac(%esi)", ammo)

    def test_reference_server_skill_settings(self):
        data = json.loads(SNAPSHOT.read_text())
        config = data["map_config_contract"]
        self.assertEqual(config["skill_file_cvar"], {"name": "skillcfgfile", "default": "skill.cfg", "flags": 260})
        self.assertEqual(config["classic_mode_cvar"], "mp_classic_mode")
        source = (SOURCE / "dlls/sven_mapconfig.cpp").read_text()
        names = re.findall(r'"(\w+)"', function(source, "static const char *MapConfigServerName("))
        for name in names:
            self.assertIn(name, config["server_writer_strings"])
        writer = "\n".join(data["wire_writers"]["MapServerSettings"]["instructions"])
        self.assertIn("cmpl\t$0x7fff, %eax", writer)
        self.assertIn("cmpl\t$0x1, %eax", writer)
        skill = "\n".join(data["wire_writers"]["MapSkillSettings"]["instructions"])
        self.assertIn("movl\t$0x40000000, (%esp)", skill)
        self.assertIn("calll\t*%esi", skill)
        self.assertIn("cmpl\t0x104f9c8c, %eax", skill)
        self.assertIn("calll\t0x103a860a", skill)
        self.assertNotIn("SERVER_COMMAND", source)

    def test_config_initialization_order_and_cvar_registration(self):
        source = (SOURCE / "dlls/sven_mapconfig.cpp").read_text()
        initialize = function(source, "void CSvenMapConfig::Initialize(")
        self.assertLess(initialize.index('"default_map_settings.cfg"'), initialize.index("LoadMap( mapName )"))
        self.assertLess(initialize.index("LoadMap( mapName )"), initialize.index("InitializeSkillSettings( mapName )"))
        skills = function(source, "void CSvenMapConfig::InitializeSkillSettings(")
        self.assertLess(skills.index('"skillcfgfile"'), skills.index('"_skl.cfg"'))
        rules = function((SOURCE / "dlls/multiplay_gamerules.cpp").read_text(), "CHalfLifeMultiplay::CHalfLifeMultiplay(")
        self.assertLess(rules.index("m_MapConfig.Initialize"), rules.index("RefreshSkillData()"))
        singleplayer = function((SOURCE / "dlls/singleplay_gamerules.cpp").read_text(),
                                "CHalfLifeRules::CHalfLifeRules(")
        self.assertLess(singleplayer.index("InitializeSkillSettings"), singleplayer.index("RefreshSkillData()"))
        game = (SOURCE / "dlls/game.cpp").read_text()
        self.assertIn('"skillcfgfile", "skill.cfg", FCVAR_SERVER | FCVAR_UNLOGGED', game)
        self.assertIn("CVAR_REGISTER( &skillcfgfile )", game)

    def test_reference_ammo_and_player_dispatch_subset(self):
        data = json.loads(SNAPSHOT.read_text())
        source = (SOURCE / "dlls/sven_mapconfig.cpp").read_text()
        local = {command.lower(): (name.lower(), int(amount), int(maximum))
                 for command, name, amount, maximum in re.findall(
                     r'\{ "(ammo_\w+)", "(\w+)", (\d+), (\d+) \}', source)}
        dispatch = data["map_config_contract"]["ammo_dispatch"]
        self.assertEqual(len(local), len(dispatch))
        for entry in dispatch:
            self.assertEqual(local[entry["command"].lower()],
                             (entry["ammo"].lower(), entry["amount"], entry["maximum"]))
            operations = "\n".join(data["wire_writers"][entry["evidence"]]["instructions"])
            self.assertIn(f"pushl\t${entry['maximum']:#x}", operations)
            if "classic_amount" in entry:
                self.assertIn("movl\t$0x1e, %ecx", operations)
                self.assertIn("cmovnel\t%ebp, %ecx", operations)
                self.assertIn("calll\t0x10339b50", operations)
            else:
                self.assertIn(f"pushl\t${entry['amount']:#x}", operations)
            self.assertIn("calll\t0x10118a60", operations)
        aliases = "\n".join(data["wire_writers"]["LoadoutAliases"]["instructions"])
        self.assertIn("pushl\t$0x103f49bc", aliases)
        self.assertEqual(aliases.count("pushl\t$0x103f8d00"), 2)
        unknown = "\n".join(data["wire_writers"]["LoadoutUnknownItem"]["instructions"])
        self.assertIn("pushl\t$0x5000", unknown)
        self.assertIn("pushl\t$0x4000", unknown)

    def test_config_build_and_world_preparation(self):
        source = (SOURCE / "dlls/multiplay_gamerules.cpp").read_text()
        self.assertIn("m_MapConfig.Initialize( STRING( gpGlobals->mapname ) )",
                      function(source, "CHalfLifeMultiplay::CHalfLifeMultiplay("))
        self.assertIn("m_MapConfig.Precache()", function(source, "void CHalfLifeMultiplay::PrecacheMapEquipment("))
        world = function((SOURCE / "dlls/world.cpp").read_text(), "void CWorld::Precache(")
        self.assertLess(world.index("W_Precache();"), world.index("g_pGameRules->PrecacheMapEquipment();"))
        self.assertIn("sven_mapconfig.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        self.assertIn("g_pGameRules->ClearMapEquipment()",
                      function((SOURCE / "dlls/client.cpp").read_text(), "void ServerDeactivate("))

    def test_reference_map_config_context_and_record_format(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["map_config_contract"]
        self.assertEqual(contract["paths"], {"map": "maps/%s.cfg", "defaults": "default_map_settings.cfg",
                                            "skill": "maps/%s_skl.cfg"})
        self.assertEqual(contract["record_fields"], 6)
        self.assertEqual(contract["record_field_bytes"], 64)
        self.assertEqual(contract["line_buffer_bytes"], 512)
        self.assertEqual(len(contract["player_record_names"]), 49)
        self.assertEqual(len(contract["server_record_names"]), 48)
        self.assertIn("starthealth", contract["player_record_names"])
        self.assertIn("nosuit", contract["player_record_names"])
        self.assertIn("mp_respawndelay", contract["server_record_names"])
        writers = data["wire_writers"]
        context = "\n".join(writers["MapConfigLoadContext"]["instructions"])
        self.assertIn("pushl\t$0x103fe4cc", context)
        self.assertIn("calll\t0x101188c0", context)
        self.assertIn("movl\t%esi, 0x40c(%edi)", context)
        read = "\n".join(writers["MapConfigReadRecords"]["instructions"])
        self.assertIn("pushl\t$0x200", read)
        self.assertIn("calll\t0x101186b0", read)
        record = "\n".join(writers["MapConfigParseRecord"]["instructions"])
        self.assertIn("cmpb\t$0x22, %cl", record)
        self.assertIn("addl\t$0x40, %edi", record)
        order = "\n".join(writers["MapConfigInitOrder"]["instructions"])
        self.assertLess(order.index("calll\t0x1012dcd0"), order.index("calll\t0x1012dc00"))

    def test_reference_loadout_empty_and_item_dispatch(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(data["equipment_contract"]["spawn_default_gate"]["empty_list_weapons"],
                         ["weapon_crowbar", "weapon_9mmhandgun"])
        empty = "\n".join(data["wire_writers"]["LoadoutEmptyList"]["instructions"])
        self.assertEqual(empty.count("calll\t0x10201f50"), 2)
        self.assertIn("movl\t(%ebx), %esi", empty)
        direct = "\n".join(data["wire_writers"]["LoadoutItemDispatch"]["instructions"])
        self.assertIn("pushl\t$0x5000", direct)
        self.assertIn("pushl\t0xc(%esi)", direct)
        self.assertIn("calll\t0x10201f50", direct)
        factory = "\n".join(data["wire_writers"]["GiveNamedItemCreate"]["instructions"])
        self.assertIn("je\t0x10202147", factory)
        self.assertIn("calll\t0x100fc1b0", factory)
        touch = "\n".join(data["wire_writers"]["GiveNamedItemTouch"]["instructions"])
        self.assertIn("calll\t0x100fc3a0", touch)

    def test_reference_spawn_default_gate(self):
        data = json.loads(SNAPSHOT.read_text())
        gate = data["equipment_contract"]["spawn_default_gate"]
        self.assertEqual(gate["medkit_disable_cvar"], "mp_nomedkit")
        self.assertEqual(gate["medkit_classname"], "weapon_medkit")
        listing = "\n".join(data["wire_writers"]["RulesSpawnDefault"]["instructions"])
        self.assertIn("calll\t0x10118ae0", listing)
        self.assertIn("pushl\t$0x103f93c0", listing)
        self.assertIn("pushl\t$0x103f9314", listing)
        self.assertIn("calll\t0x10201f50", listing)
        equip = "\n".join(data["wire_writers"]["RulesSpawnEquip"]["instructions"])
        self.assertLess(equip.index("calll\t*0x100(%eax)"), equip.index("andb\t$0x8, %al"))

    def test_reference_equipment_contract(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(data["equipment_contract"]["keyvalues"], ["equipmode", "inventorymode"])
        self.assertEqual(data["equipment_contract"]["capacity"], 32)
        writers = data["wire_writers"]
        self.assertIn("$0x8", "\n".join(writers["RulesSpawnEquip"]["instructions"]))
        self.assertIn("$0x2", "\n".join(writers["EquipPlayer"]["instructions"]))
        self.assertIn("calll\t0x101fc210", "\n".join(writers["EquipPlayer"]["instructions"]))
        self.assertIn("$0x2, %eax", "\n".join(writers["EquipUseDispatch"]["instructions"]))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for equipment fixture")
    def test_actual_equipment_spawn_target_replace_and_restore(self):
        maprules = (SOURCE / "dlls/maprules.cpp").read_text()
        util = (SOURCE / "dlls/util.cpp").read_text()
        rules = (SOURCE / "dlls/multiplay_gamerules.cpp").read_text()
        save = (SOURCE / "dlls/saverestore.h").read_text()
        fixture = r'''
#include <assert.h>
#include <stddef.h>
#include <string.h>
#include <strings.h>
#include <stdlib.h>
#include <errno.h>
#include <limits.h>
#include <ctype.h>
#include <algorithm>
#include <string>
#include <vector>
#include <functional>
#include <memory>
#include <map>
#include <stdio.h>
#include <fstream>
#include <iterator>
#include <cmath>
#include <float.h>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define at_aiconsole 0
#define MAX_EQUIP 32
#define WEAPON_SUIT 31
#define FL_KILLME 1073741824
#define _9MM_MAX_CARRY 250
#define MAX_AMMO_SLOTS 32
typedef unsigned char byte;
#define ARRAYSIZE(value) (sizeof(value)/sizeof((value)[0]))
#define Q_max(first,second) std::max(first,second)
#define Q_min(first,second) std::min(first,second)
typedef int string_t;
typedef int USE_TYPE;
static char strings[65536]; static int stringEnd=1,warnings=0;
static int Alloc(const char *value) {
    int offset=stringEnd; stringEnd+=strlen(value)+1; assert(stringEnd<(int)sizeof(strings));
    strcpy(strings+offset,value); return offset;
}
#define ALLOC_STRING(value) Alloc(value)
#define STRING(offset) (const char *)(strings+(int)offset)
#define FStrEq(first,second) (!strcmp(first,second))
#define stricmp strcasecmp
#define strnicmp strncasecmp
static void ALERT(int,const char *,...) { warnings++; }
static std::map<std::string,std::string> files;
static int fileReads=0,fileFrees=0;
struct FixtureCvar { float value=0; std::string text; };
typedef FixtureCvar cvar_t;
static std::map<std::string,FixtureCvar> cvars;
static std::vector<std::string> writes;
static FixtureCvar *CvarPointer(const char *name) {
    auto found=cvars.find(name); return found==cvars.end() ? nullptr : &found->second;
}
static void SetFloat(const char *name,float value) {
    assert(cvars.count(name)); cvars[name].value=value; writes.emplace_back(name);
}
static const char *CvarString(const char *name) {
    auto found=cvars.find(name); return found==cvars.end() ? "" : found->second.text.c_str();
}
#define CVAR_GET_POINTER CvarPointer
#define CVAR_GET_FLOAT(name) (CvarPointer(name) ? CvarPointer(name)->value : 0)
#define CVAR_GET_STRING CvarString
#define CVAR_SET_FLOAT SetFloat
static std::vector<std::string> precached;
static void UTIL_PrecacheOther(const char *name) { precached.emplace_back(name); }
static void UTIL_PrecacheOtherWeapon(const char *name) { precached.emplace_back(name); }
static byte *LoadFixtureFile(const char *path,int *length) {
    fileReads++; auto found=files.find(path); if(found==files.end()) return nullptr;
    *length=(int)found->second.size(); auto data=new byte[*length+1];
    memcpy(data,found->second.data(),*length); data[*length]=0; return data;
}
#define LOAD_FILE_FOR_ME LoadFixtureFile
#define FREE_FILE(data) (fileFrees++,delete[] (data))
MAPCONFIG_HEADER
struct TYPEDESCRIPTION { size_t offset; int count; };
#define FIELD_STRING 1
#define FIELD_INTEGER 2
#define DEFINE_ARRAY(type,field,kind,count) {__builtin_offsetof(type,field),count}
#define DEFINE_FIELD(type,field,kind) {__builtin_offsetof(type,field),1}
static std::vector<std::vector<unsigned char>> saved;
struct CSave {
    int result=1;
    int WriteFields(const char *name,void *object,TYPEDESCRIPTION *fields,int count) {
        assert(!strcmp(name,"CGamePlayerEquip") && count==4); saved.clear();
        for(int index=0;index<count;index++) {
            auto data=static_cast<unsigned char *>(object)+fields[index].offset;
            saved.emplace_back(data,data+fields[index].count*sizeof(int));
        }
        return result;
    }
};
struct CRestore {
    int result=1;
    int ReadFields(const char *name,void *object,TYPEDESCRIPTION *fields,int count) {
        assert(!strcmp(name,"CGamePlayerEquip") && count==(int)saved.size());
        if(!result) return 0;
        for(int index=0;index<count;index++)
            memcpy(static_cast<unsigned char *>(object)+fields[index].offset,saved[index].data(),saved[index].size());
        return 1;
    }
};
struct CBaseEntity;
struct CBasePlayer;
struct edict_t { int serialnumber=1; bool free=false; CBaseEntity *privateData=nullptr; };
static std::vector<std::unique_ptr<edict_t>> fixtureEdicts;
static edict_t &NewFixtureEdict() {
    fixtureEdicts.emplace_back(new edict_t); return *fixtureEdicts.back();
}
struct Vars {
    edict_t *owner=nullptr; int spawnflags=0,target=0,targetname=0,weapons=0,flags=0;
    float health=100,max_health=100,armorvalue=0,armortype=100;
};
struct KeyValueData { const char *szKeyName,*szValue; int fHandled=0; };
struct CBaseEntity {
    edict_t &entity;
    Vars vars; Vars *pev=&vars;
    CBaseEntity() : entity(NewFixtureEdict()) { vars.owner=&entity; entity.privateData=this; }
    virtual ~CBaseEntity() { entity.privateData=nullptr; entity.free=true; entity.serialnumber++; }
    static CBaseEntity *Instance(edict_t *entity) { return entity ? entity->privateData : nullptr; }
    virtual BOOL IsPlayer() { return FALSE; }
    virtual void Touch(CBaseEntity *) {}
    edict_t *edict() { return &entity; }
};
static int longJumpSets=0;
static void SetPhysics(edict_t *,const char *name,const char *value) {
    assert(!strcmp(name,"slj") && !strcmp(value,"1")); longJumpSets++;
}
static int FileSize(const char *path) {
    auto found=files.find(path); return found==files.end() ? -1 : (int)found->second.size();
}
static struct {
    void (*pfnSetPhysicsKeyValue)(edict_t *,const char *,const char *)=SetPhysics;
    int (*pfnGetFileSize)(const char *)=FileSize;
} g_engfuncs;
static std::function<void(CBasePlayer *,const char *)> giveHook;
static std::function<void(CBasePlayer *)> stripHook,ammoHook;
struct CBasePlayer : CBaseEntity {
    int strips=0,ammo=0,m_iAutoWepSwitch=7;
    int m_rgAmmo[MAX_AMMO_SLOTS]={};
    bool m_fLongJump=false;
    std::vector<std::string> items;
    BOOL IsPlayer() override { return TRUE; }
    void GiveNamedItem(const char *name) { items.emplace_back(name); if(giveHook) giveHook(this,name); }
    void RemoveAllItems(BOOL suit) { assert(!suit); strips++; items.clear(); if(stripHook) stripHook(this); }
    int GetAmmoIndex(const char *name) {
        const char *names[]={"9mm","357","buckshot","bolts","ARgrenades","rockets","uranium"};
        for(int index=0;index<7;index++) if(!strcasecmp(name,names[index])) return index;
        return -1;
    }
    int GiveAmmo(int count,const char *name,int capacity) {
        const int slot=GetAmmoIndex(name); assert(slot>=0);
        const int added=std::min(count,capacity-m_rgAmmo[slot]); m_rgAmmo[slot]+=added; ammo+=added;
        if(ammoHook) ammoHook(this); return slot;
    }
};
struct CRulePointEntity : CBaseEntity {
    BOOL master=TRUE,saveOK=TRUE;
    void KeyValue(KeyValueData *key) { if(!strcmp(key->szKeyName,"master")) key->fHandled=TRUE; }
    BOOL CanFireForActivator(CBaseEntity *) { return master; }
    int Save(CSave &) { return saveOK; }
    int Restore(CRestore &) { return saveOK; }
};
static struct { int maxClients=3; bool coop=true; } globals;
static auto gpGlobals=&globals;
struct CHalfLifeMultiplay {
    CSvenMapConfig m_MapConfig;
    BOOL IsCoOp() { return globals.coop; }
    BOOL IsBustingGame() { return FALSE; }
    void PlayerSpawn(CBasePlayer *);
};
static CHalfLifeMultiplay rules;
static auto g_pGameRules=&rules;
static std::vector<CBaseEntity *> equipment;
static CBaseEntity *players[4];
static CBaseEntity *UTIL_PlayerByIndex(int index) { assert(index>=1 && index<=3); return players[index]; }
static CBaseEntity *UTIL_FindEntityByClassname(CBaseEntity *previous,const char *name) {
    assert(!strcmp(name,"game_player_equip")); bool found=previous==nullptr;
    for(auto entity : equipment) { if(found) return entity; if(previous==entity) found=true; }
    return nullptr;
}
#define LINK_ENTITY_TO_CLASS(name,type)
#define ENT(variables) ((variables)->owner)
#define GET_PRIVATE(entity) ((entity) ? (entity)->privateData : nullptr)
static BOOL UTIL_IsValidEntity(edict_t *entity) {
    return entity && !entity->free && entity->privateData && !(entity->privateData->pev->flags&FL_KILLME);
}
'''
        fixture = fixture.replace("MAPCONFIG_HEADER", (SOURCE / "dlls/sven_mapconfig.h").read_text())
        base_header = (SOURCE / "dlls/cbase.h").read_text()
        base_source = (SOURCE / "dlls/cbase.cpp").read_text()
        start = base_header.index("class EHANDLE\n")
        fixture += base_header[start:base_header.index("\n};", start) + 3] + "\n"
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            fixture += function(base_source, signature) + "\n"
        fixture += function(maprules, "static CBaseEntity *RuleHandleEntity(") + "\n"
        fixture += function(maprules, "static BOOL RuleHandleAvailable(") + "\n"
        fixture += (SOURCE / "dlls/maprules.h").read_text().split("class CBasePlayer;", 1)[1].split("#endif", 1)[0]
        start = save.index("#define IMPLEMENT_SAVERESTORE(")
        fixture += save[start:save.index("\n\n", start)] + "\n"
        start = maprules.index("class CGamePlayerEquip :")
        fixture += "#define private public\n" + maprules[start:maprules.index("\n};", start) + 3] + "\n#undef private\n"
        start = maprules.index("TYPEDESCRIPTION CGamePlayerEquip::m_SaveData[]")
        fixture += maprules[start:maprules.index("\n};", start) + 3]
        fixture += "\nIMPLEMENT_SAVERESTORE(CGamePlayerEquip,CRulePointEntity)\n"
        for text, signature in (
            (util, "void UTIL_StripToken("), (util, "BOOL UTIL_ParseInteger("),
            (maprules, "void CGamePlayerEquip::KeyValue("), (maprules, "void CGamePlayerEquip::Touch("),
            (maprules, "void CGamePlayerEquip::EquipPlayer("), (maprules, "void CGamePlayerEquip::Use("),
            (maprules, "BOOL UTIL_ApplySpawnEquipment("), (rules, "void CHalfLifeMultiplay::PlayerSpawn("),
        ):
            fixture += function(text, signature) + "\n"
        config = (SOURCE / "dlls/sven_mapconfig.cpp").read_text()
        fixture += "\n".join(line for line in config.splitlines() if not line.startswith("#include")) + "\n"
        fixture += r'''
static void Key(CGamePlayerEquip &equip,const char *name,const char *value) {
    KeyValueData key{name,value,0}; equip.KeyValue(&key); assert(key.fHandled);
}
int main(int argc,char **argv) {
    assert(argc==2);
    cvars["mp_nomedkit"].value=1;
    if(!strcmp(argv[1],"medkit")) {
        globals.coop=true; equipment.clear(); cvars["mp_nomedkit"].value=0;
        CBasePlayer enabled; rules.PlayerSpawn(&enabled);
        assert(enabled.items==std::vector<std::string>({"weapon_crowbar","weapon_9mmhandgun","weapon_medkit"}));
        assert(enabled.m_iAutoWepSwitch==7);
        cvars["mp_nomedkit"].value=1; CBasePlayer disabled; rules.PlayerSpawn(&disabled);
        assert(disabled.items.size()==2);
        cvars["mp_nomedkit"].value=0; CGamePlayerEquip equip{};
        Key(equip,"weapon_custom","1"); equipment={&equip}; CBasePlayer custom;
        rules.PlayerSpawn(&custom); assert(custom.items==std::vector<std::string>({"weapon_custom"}));
        equipment.clear(); globals.coop=false; CBasePlayer deathmatch; rules.PlayerSpawn(&deathmatch);
        assert(deathmatch.items.size()==2);
        return 0;
    }
    if(!strcmp(argv[1],"settings")) {
        for(const char *name: {"sv_allowdownload","sv_send_resources","mp_flashlight","sv_gravity",
                "sv_maxspeed","mp_respawndelay","mp_timelimit","skill","r_fullbright",
                "sk_agrunt_health1","sk_agrunt_health2","sk_agrunt_health3","sk_direct","sk_direct12",
                "sk_healthkit1","sk_healthkit2"})
            cvars[name].value=17;
        cvars["skillcfgfile"].text="skills/global.cfg";
        files["default_map_settings.cfg"]="mp_flashlight 1\nsv_gravity 400\nweapon_default\nstarthealth 900\n";
        files["maps/fixture.cfg"]="MP_FLASHLIGHT 0\nsv_gravity 90000\nsv_maxspeed 256\nmp_respawndelay 6\n"
                "mp_timelimit 10\nr_fullbright 1\nexec quit\nsv_maxspeed \"128;quit\"\nweapon_config\n";
        files["skills/global.cfg"]="sk_agrunt_health1 111\nsk_agrunt_health2 222\nsk_agrunt_health3 333\n"
                "sk_direct 1.25\nsk_direct122 12.5\nsk_healthkit 25\n";
        files["maps/fixture_skl.cfg"]="sk_agrunt_health 444.5\nsk_direct nan\nsk_direct inf\n"
                "sk_direct 1e500\nsk_direct \"7;quit\"\nmp_flashlight 1\nweapon_wrong\nsk_healthkit 40\n";
        CSvenMapConfig config; config.Initialize("fixture");
        assert(cvars["mp_flashlight"].value==0 && cvars["sv_gravity"].value==32767);
        assert(cvars["sv_maxspeed"].value==256 && cvars["mp_respawndelay"].value==6 && cvars["mp_timelimit"].value==10);
        assert(cvars["r_fullbright"].value==17 && !cvars.count("exec"));
        assert(cvars["skill"].value==2 && cvars["sk_agrunt_health1"].value==17);
        assert(cvars["sk_agrunt_health2"].value==444.5 && cvars["sk_agrunt_health3"].value==17);
        assert(cvars["sk_direct"].value==1.25 && cvars["sk_direct12"].value==12.5);
        assert(writes[0]=="sv_allowdownload" && writes[1]=="sv_send_resources");
        CBasePlayer player; config.Apply(&player);
        assert(player.items==std::vector<std::string>({"weapon_config"}) && player.pev->health==100);
        cvars["skill"].value=1; cvars["sk_healthkit2"].value=0;
        cvars["mp_flashlight"].value=99; writes.clear();
        CSvenMapConfig::InitializeSkillSettings("fixture");
        assert(cvars["skill"].value==2 && cvars["sk_healthkit2"].value==40);
        assert(cvars["sk_healthkit1"].value==17 && cvars["mp_flashlight"].value==99);
        assert(std::find(writes.begin(),writes.end(),"mp_flashlight")==writes.end());
        CBasePlayer retained; config.Apply(&retained);
        assert(retained.items==std::vector<std::string>({"weapon_config"}));
        files["maps/fixture.cfg"]="sv_gravity -50\nmp_timelimit 6.5\nmp_respawndelay 2147483648\n";
        config.Initialize("fixture");
        assert(cvars["sv_gravity"].value==1 && cvars["mp_timelimit"].value==10 && cvars["mp_respawndelay"].value==6);
        files.erase("maps/fixture.cfg"); files.erase("maps/fixture_skl.cfg");
        cvars["skillcfgfile"].text="../outside.cfg";
        files["../outside.cfg"]="sk_direct 999\n";
        config.Initialize("fixture"); assert(cvars["sk_direct"].value==1.25);
        CBasePlayer fallback; config.Apply(&fallback); assert(fallback.items.size()==2 && fallback.pev->health==100);
        files.clear(); writes.clear(); cvars["skillcfgfile"].text="";
        config.Initialize("fixture"); assert(writes.empty());
        files["maps/fixture_skl.cfg"]=""; cvars["skill"].value=1;
        config.Initialize("fixture"); assert(cvars["skill"].value==2);
        float numeric;
        for(const char *bad: {"nan","inf","-inf","1e500","1e-500","3x","  "})
            assert(!MapConfigFloat(bad,numeric));
        assert(MapConfigFloat("",numeric) && numeric==0);
        assert(MapConfigFloat(" -2.5 ",numeric) && numeric==-2.5);
        return 0;
    }
    if(!strcmp(argv[1],"config")) {
        CSvenMapConfig config;
        const char *path="maps/fixture.cfg";
        std::ifstream input(FIXTURE_PATH);
        assert(input.good()); files[path]=std::string(std::istreambuf_iterator<char>(input),{});
        CBasePlayer smoke; assert(config.LoadMap("fixture")); config.Apply(&smoke);
        assert(smoke.pev->health==200 && smoke.pev->max_health==250 && smoke.pev->armorvalue==50);
        assert(smoke.items==std::vector<std::string>({"weapon_9mmhandgun","weapon_9mmAR"}));
        assert(smoke.m_rgAmmo[0]==34 && smoke.m_rgAmmo[4]==6 && smoke.m_fLongJump);
        precached.clear(); longJumpSets=0;
        CBasePlayer player;
        assert(!config.LoadMap("missing")); config.Apply(&player); assert(player.items.size()==2);
        player.items.clear();
        files[path]="# comment\nstarthealth \"250\"\r\nstartarmor 50\nmaxhealth 500\nweapon_glock 99\nweapon_mp5\nammo_9mm 2\nammo_357 -1\nitem_longjump\nnosuit\n";
        assert(config.LoadMap("fixture")); config.Precache(); config.Apply(&player);
        assert(player.items==std::vector<std::string>({"weapon_9mmhandgun","weapon_9mmAR"}));
        assert(player.pev->health==250 && player.pev->max_health==500 && player.pev->armorvalue==50);
        assert(player.m_rgAmmo[0]==34 && player.m_rgAmmo[1]==6 && player.m_fLongJump && longJumpSets==1);
        assert(!(player.pev->weapons&(1u<<WEAPON_SUIT)));
        assert(precached==std::vector<std::string>({"weapon_9mmhandgun","weapon_9mmAR","item_longjump"}));
        for(const auto &entry : std::vector<std::pair<std::string,float>>{
            {"startarmor 250\n",250}, {"maxarmor 50\nstartarmor 20\n",50},
            {"startarmor 250\nmaxarmor 200\n",200}, {"maxarmor 200\nstartarmor 250\n",250},
            {"maxarmor 32767\nstartarmor 32767\n",32767},
            {"maxarmor 0\nstartarmor -1\n",100},
            {"maxarmor 200;quit\nstartarmor nan\n",100},
            {"maxarmor 32768\nstartarmor 2147483647\n",100}}) {
            CBasePlayer armored;
            files[path]=entry.first; assert(config.LoadMap("fixture")); config.Apply(&armored);
            assert(armored.pev->armortype==entry.second);
            if(entry.second==100) assert(armored.pev->armorvalue==0);
        }
        SvenMapConfigRecord record;
        auto parse=[&](const std::string &text) { return ParseMapConfigRecord(text.data(),text.size(),record); };
        assert(parse("one two three four five six") && !strcmp(record.fields[5],"six"));
        assert(!parse("one two three four five six seven"));
        assert(parse(std::string(63,'x')) && !parse(std::string(64,'x')));
        assert(parse("weapon_custom\t\"hello world\" 1") && !strcmp(record.fields[1],"hello world"));
        assert(parse("one \"two\tthree\"") && !strcmp(record.fields[1],"two\tthree"));
        assert(!parse("one \"unterminated"));
        assert(parse("weapon_glock //comment") && !record.fields[1][0]);
        assert(!parse("one \"inside#comment\""));
        assert(!parse(std::string("one \x7f")));
        const char *invalidNames[]={"../outside","a/b","a\\b","",nullptr};
        for(const char *bad: invalidNames) {
            int before=fileReads; assert(!config.LoadMap(bad) && fileReads==before);
        }
        files[path]=""; assert(config.LoadMap("fixture"));
        CBasePlayer empty; config.Apply(&empty); assert(empty.items.size()==2);
        files[path]="mp_respawndelay 5\nsk_health 42\n";
        assert(config.LoadMap("fixture")); CBasePlayer settings; config.Apply(&settings);
        assert(settings.items.empty() && settings.pev->health==100);
        files[path]="weapon_custom\nweapon_custom\nweapon_uziakimbo\nweapon_uzi\n";
        assert(config.LoadMap("fixture")); precached.clear(); config.Precache();
        assert(precached==std::vector<std::string>({"weapon_custom","weapon_uzi"}));
        CBasePlayer custom; config.Apply(&custom);
        assert(custom.items==std::vector<std::string>({"weapon_custom","weapon_custom","weapon_uzi","weapon_uzi","weapon_uzi"}));
        files[path]=std::string(600,'x')+"\nweapon_crowbar\nweapon_glock \"bad\n";
        assert(config.LoadMap("fixture")); CBasePlayer malformed; config.Apply(&malformed);
        assert(malformed.items==std::vector<std::string>({"weapon_crowbar"}));
        files[path]=std::string(MAX_MAP_CONFIG_BYTES+1,'x'); assert(!config.LoadMap("fixture"));
        files[path]=std::string("weapon_glock\0junk",17); assert(!config.LoadMap("fixture"));
        files[path]=""; for(int index=0;index<=MAX_MAP_CONFIG_RECORDS;index++) files[path]+="weapon_crowbar\n";
        assert(!config.LoadMap("fixture"));
        files[path]="ammo_9mm 2147483647\nammo_357 invalid\nammo_556 1\nstarthealth 0\n";
        assert(config.LoadMap("fixture")); CBasePlayer saturated; config.Apply(&saturated);
        assert(saturated.m_rgAmmo[0]==250 && !saturated.m_rgAmmo[1] && saturated.pev->health==100);
        files[path]="ammo_9mmAR 2\n"; assert(config.LoadMap("fixture"));
        CBasePlayer modern; config.Apply(&modern); assert(modern.m_rgAmmo[0]==60);
        cvars["mp_classic_mode"].value=1; CBasePlayer classic; config.Apply(&classic);
        assert(classic.m_rgAmmo[0]==100); cvars.erase("mp_classic_mode");
        files[path]="weapon_first\nweapon_second\n"; assert(config.LoadMap("fixture"));
        CBasePlayer reload;
        giveHook=[&](CBasePlayer *,const char *) { files[path]="weapon_new\n"; assert(config.LoadMap("fixture")); };
        config.Apply(&reload); giveHook=nullptr;
        assert(reload.items==std::vector<std::string>({"weapon_first","weapon_second"}));
        CSvenMapConfig *transient=new CSvenMapConfig; files[path]="weapon_first\nweapon_second\n";
        assert(transient->LoadMap("fixture")); CBasePlayer ownerDeleted;
        giveHook=[&](CBasePlayer *,const char *) { delete transient; transient=nullptr; };
        transient->Apply(&ownerDeleted); giveHook=nullptr;
        assert(!transient && ownerDeleted.items.size()==2);
        assert(config.LoadMap("fixture")); CBasePlayer *deleted=new CBasePlayer;
        int grants=0; giveHook=[&](CBasePlayer *,const char *) { grants++; delete deleted; deleted=nullptr; };
        config.Apply(deleted); giveHook=nullptr; assert(!deleted && grants==1);
        files[path]="ammo_9mm 2\nweapon_crowbar\n"; assert(config.LoadMap("fixture")); deleted=new CBasePlayer;
        ammoHook=[&](CBasePlayer *) { delete deleted; deleted=nullptr; };
        config.Apply(deleted); ammoHook=nullptr; assert(!deleted);
        files[path]="weapon_config\n"; assert(rules.m_MapConfig.LoadMap("fixture"));
        CGamePlayerEquip equip{}; Key(equip,"weapon_entity","1"); equipment={&equip};
        CBasePlayer gated; rules.PlayerSpawn(&gated); assert(gated.items==std::vector<std::string>({"weapon_entity"}));
        equip.pev->spawnflags=SF_PLAYEREQUIP_ALLOWDEFAULT; gated.items.clear(); rules.PlayerSpawn(&gated);
        assert(gated.items==std::vector<std::string>({"weapon_entity","weapon_config"}));
        globals.coop=false; equipment.clear(); CBasePlayer legacy; rules.PlayerSpawn(&legacy);
        assert(legacy.items==std::vector<std::string>({"weapon_crowbar","weapon_9mmhandgun"}) && legacy.ammo==68);
        config.Clear(); CBasePlayer cleared; config.Apply(&cleared); assert(cleared.items.size()==2);
        assert(fileFrees==fileReads-1);
        return 0;
    }
    if(!strcmp(argv[1],"defaults")) {
        for(int coop=0;coop<2;coop++) {
            globals.coop=coop;
            CBasePlayer player;
            equipment.clear();
            rules.PlayerSpawn(&player);
            assert(player.items==std::vector<std::string>({"weapon_crowbar","weapon_9mmhandgun"}));
            assert(player.ammo==(coop ? 0 : 68) && player.m_iAutoWepSwitch==7);
            assert(player.pev->weapons==(1u<<WEAPON_SUIT));
        }
        return 0;
    }
    if(!strcmp(argv[1],"safety")) {
        {
            CBasePlayer player; CGamePlayerEquip *equip=new CGamePlayerEquip{};
            Key(*equip,"weapon_first","2"); equip->pev->spawnflags=SF_PLAYEREQUIP_REPLACE;
            stripHook=[&](CBasePlayer *) { delete equip; equip=nullptr; };
            equip->Use(&player,nullptr,0,0);
            assert(!equip && player.strips==1 && player.items.empty());
            stripHook=nullptr;
        }
        for(int invalid=0;invalid<5;invalid++) {
            CBasePlayer first,second; CBaseEntity relay;
            players[1]=&first; players[2]=&second; players[3]=nullptr;
            CGamePlayerEquip *equip=new CGamePlayerEquip{};
            Key(*equip,"weapon_first","3");
            equip->pev->spawnflags=SF_PLAYEREQUIP_REPLACE;
            int grants=0;
            giveHook=[&](CBasePlayer *,const char *) {
                grants++;
                if(invalid==0) { delete equip; equip=nullptr; }
                if(invalid==1) equip->entity.free=true;
                if(invalid==2) equip->entity.serialnumber++;
                if(invalid==3) equip->entity.privateData=nullptr;
                if(invalid==4) equip->pev->flags|=FL_KILLME;
            };
            equip->Use(&relay,nullptr,0,0);
            assert(grants==1 && first.items.size()==1 && second.items.empty() && !second.strips);
            giveHook=nullptr; delete equip;
        }
        for(int stage=0;stage<2;stage++) {
            for(int invalid=0;invalid<5;invalid++) {
                CGamePlayerEquip equip{}; Key(equip,"weapon_first","3");
                equip.pev->spawnflags=SF_PLAYEREQUIP_REPLACE;
                CBasePlayer *player=new CBasePlayer;
                int grants=0;
                auto invalidate=[&](CBasePlayer *current) {
                    if(invalid==0) { delete player; player=nullptr; }
                    if(invalid==1) current->entity.free=true;
                    if(invalid==2) current->entity.serialnumber++;
                    if(invalid==3) current->entity.privateData=nullptr;
                    if(invalid==4) current->pev->flags|=FL_KILLME;
                };
                stripHook=[&](CBasePlayer *current) { if(stage==0) invalidate(current); };
                giveHook=[&](CBasePlayer *current,const char *) { grants++; if(stage==1) invalidate(current); };
                equip.Use(player,nullptr,0,0);
                assert(grants==stage);
                stripHook=nullptr; giveHook=nullptr; delete player;
            }
        }
        for(int stage=0;stage<4;stage++) {
            globals.coop=stage!=3;
            CBasePlayer *player=new CBasePlayer;
            equipment.clear();
            CGamePlayerEquip equip{}; Key(equip,"weapon_first","2");
            if(stage==0) equipment={&equip};
            int grants=0,ammunition=0;
            giveHook=[&](CBasePlayer *,const char *) {
                grants++;
                if((stage==0 || stage==1) || (stage==2 && grants==2)) { delete player; player=nullptr; }
            };
            ammoHook=[&](CBasePlayer *) { ammunition++; if(stage==3) { delete player; player=nullptr; } };
            rules.PlayerSpawn(player);
            assert(!player && grants==(stage<2 ? 1 : 2) && ammunition==(stage==3 ? 1 : 0));
            giveHook=nullptr; ammoHook=nullptr;
        }
        for(int legacy=0;legacy<2;legacy++) {
            globals.coop=!legacy;
            CBasePlayer player; CGamePlayerEquip *equip=new CGamePlayerEquip{};
            CGamePlayerEquip next{}; Key(next,"weapon_next","1");
            Key(*equip,"weapon_first","2"); equipment={equip,&next};
            giveHook=[&](CBasePlayer *,const char *) { delete equip; equip=nullptr; };
            rules.PlayerSpawn(&player);
            assert(!equip && player.items.size()==1 && player.m_iAutoWepSwitch==7);
            giveHook=nullptr; equipment.clear();
        }
        globals.coop=true;
        CBasePlayer player; CGamePlayerEquip changing{}; Key(changing,"weapon_first","1");
        equipment={&changing};
        giveHook=[&](CBasePlayer *,const char *) { changing.pev->spawnflags|=SF_PLAYEREQUIP_ALLOWDEFAULT; };
        assert(UTIL_ApplySpawnEquipment(&player));
        giveHook=[&](CBasePlayer *,const char *) { changing.pev->spawnflags&=~SF_PLAYEREQUIP_ALLOWDEFAULT; };
        assert(!UTIL_ApplySpawnEquipment(&player));
        giveHook=nullptr;
        rules.PlayerSpawn(nullptr);
        return 0;
    }
    assert(!strcmp(argv[1],"normal"));
    CBasePlayer player,other;
    CBaseEntity relay,npc;
    players[1]=&player; players[2]=&other; players[3]=&npc;
    CGamePlayerEquip equip{};
    Key(equip,"EquipMode","0"); Key(equip,"InventoryMode","3");
    Key(equip,"weapon_example#1","2"); Key(equip,"weapon_second","-1");
    equip.Touch(&player);
    assert(player.items.size()==3 && player.items[0]=="weapon_example" && player.items[2]=="weapon_second");
    equip.Touch(nullptr); equip.Touch(&npc);
    equip.master=FALSE; equip.Touch(&player); assert(player.items.size()==3);
    equip.Use(&player,nullptr,0,0); assert(player.items.size()==6);
    equip.master=TRUE; equip.pev->spawnflags=SF_PLAYEREQUIP_USEONLY;
    equip.Touch(&player); assert(player.items.size()==6);
    equip.Use(&player,nullptr,0,0); assert(player.items.size()==9);
    equip.pev->spawnflags=SF_PLAYEREQUIP_TARGETCHECK|SF_PLAYEREQUIP_REPLACE;
    equip.pev->target=ALLOC_STRING("selected");
    player.pev->targetname=ALLOC_STRING("SELECTED");
    equip.Use(&player,nullptr,0,0); assert(player.strips==0);
    player.pev->targetname=ALLOC_STRING("selected");
    equip.Touch(&player); assert(player.strips==0);
    equip.Use(&player,nullptr,0,0); assert(player.strips==1 && player.items.size()==3);
    equip.Use(&relay,nullptr,0,0); assert(player.strips==2 && other.strips==0);
    equip.pev->target=0; equip.Use(&relay,nullptr,0,0);
    assert(player.strips==3 && other.strips==1 && other.items.size()==3);
    equip.Use(nullptr,nullptr,0,0);
    equipment={&equip}; equip.pev->spawnflags=SF_PLAYEREQUIP_USEONLY;
    player.items.clear(); rules.PlayerSpawn(&player);
    assert(player.items.size()==2 && player.items[0]=="weapon_crowbar" && player.ammo==0 && player.m_iAutoWepSwitch==7);
    equip.pev->spawnflags=0; equip.master=FALSE;
    assert(UTIL_ApplySpawnEquipment(&player)); equip.master=TRUE;
    player.items.clear(); rules.PlayerSpawn(&player);
    assert(player.items.size()==3 && player.items[0]=="weapon_example");
    equip.pev->spawnflags=SF_PLAYEREQUIP_ALLOWDEFAULT;
    player.items.clear(); rules.PlayerSpawn(&player); assert(player.items.size()==5);
    CGamePlayerEquip second{}; Key(second,"weapon_other","1");
    equipment.push_back(&second); assert(!UTIL_ApplySpawnEquipment(&player));
    second.pev->spawnflags=SF_PLAYEREQUIP_ALLOWDEFAULT;
    assert(UTIL_ApplySpawnEquipment(&player));
    Key(equip,"equipmode","1"); assert(warnings==1);
    player.items.clear(); equip.Touch(&player); equip.Use(&player,nullptr,0,0); assert(player.items.empty());
    equipment={&equip}; assert(UTIL_ApplySpawnEquipment(&player));
    Key(equip,"equipmode","0");
    CSave save; assert(equip.Save(save));
    Key(equip,"equipmode","1"); equip.m_weaponNames[0]=0;
    CRestore restore; assert(equip.Restore(restore));
    assert(equip.m_iEquipMode==0 && equip.m_iInventoryMode==3 && equip.m_weaponCount[0]==2 && equip.m_weaponNames[0]);
    save.result=0; assert(!equip.Save(save)); restore.result=0; assert(!equip.Restore(restore));
    equip.saveOK=FALSE; assert(!equip.Save(save) && !equip.Restore(restore));
    CGamePlayerEquip bounded{};
    Key(bounded,"bad_overflow","9999999999999999999999999");
    Key(bounded,"bad_suffix","2abc"); assert(!bounded.m_weaponNames[0]);
    for(int index=0;index<32;index++) Key(bounded,"weapon_bounded","0");
    KeyValueData overflow{"weapon_33","1",0}; bounded.KeyValue(&overflow); assert(!overflow.fHandled);
    assert(bounded.m_weaponCount[31]==1);
    assert(UTIL_ApplySpawnEquipment(nullptr));
    globals.coop=false; equip.pev->spawnflags=SF_PLAYEREQUIP_USEONLY;
    player.items.clear(); rules.PlayerSpawn(&player); assert(player.items.empty());
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "equipment.cpp"
            executable = Path(directory) / "equipment"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-Wno-invalid-offsetof", "-fsanitize=address,undefined",
                            '-DFIXTURE_PATH="' + str(Path(__file__).parent / "fixtures/sven-mapconfig.cfg") + '"',
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable), "normal"], check=True)
            subprocess.run([str(executable), "safety"], check=True)
            subprocess.run([str(executable), "defaults"], check=True)
            subprocess.run([str(executable), "config"], check=True)
            subprocess.run([str(executable), "settings"], check=True)
            subprocess.run([str(executable), "medkit"], check=True)
