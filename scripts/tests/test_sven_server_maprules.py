import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


@unittest.skipUnless(shutil.which("clang++"), "clang++ required for maprules fixture")
class MapRuleContracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        maprules = (SOURCE / "dlls/maprules.cpp").read_text()
        util = (SOURCE / "dlls/util.cpp").read_text()
        save = (SOURCE / "dlls/saverestore.h").read_text()
        fixture = r'''
#include <assert.h>
#include <string.h>
#include <strings.h>
#include <stdlib.h>
#include <stdio.h>
#include <math.h>
#include <errno.h>
#include <limits.h>
#include <float.h>
#include <ctype.h>
#include <algorithm>
#include <string>
#include <vector>
#include <functional>
#include <memory>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FCAP_ACROSS_TRANSITION 2
#define FCAP_MASTER 128
#define FL_DUCKING 16384
#define FL_KILLME 1073741824
#define SOLID_NOT 0
#define MOVETYPE_NONE 0
#define EF_NODRAW 128
#define DMG_GENERIC 0
#define HUD_PRINTCONSOLE 2
#define FIELD_STRING 0
#define FIELD_CHARACTER 0
#define DEFINE_FIELD(type,field,kind) 0
#define DEFINE_ARRAY(type,field,kind,count) 0
#define ARRAYSIZE(value) (sizeof(value)/sizeof((value)[0]))
#define LINK_ENTITY_TO_CLASS(name,type)
#define Q_max(first,second) std::max(first,second)
#define Q_min(first,second) std::min(first,second)
typedef int string_t;
typedef unsigned char byte;
typedef int TYPEDESCRIPTION;
enum USE_TYPE { USE_OFF=0,USE_ON=1,USE_SET=2,USE_TOGGLE=3 };
struct CBaseEntity;
struct edict_t { int serialnumber=1; bool free=false; CBaseEntity *privateData=nullptr; };
static std::vector<std::unique_ptr<edict_t>> fixtureEdicts;
static edict_t &NewFixtureEdict() {
    fixtureEdicts.emplace_back(new edict_t); return *fixtureEdicts.back();
}
struct KeyValueData { const char *szKeyName,*szValue; int fHandled=0; };
struct Vector { float x=0,y=0,z=0; };
struct Vars {
    edict_t *owner=nullptr;
    int spawnflags=0,flags=0,target=0,targetname=0,classname=0,message=0;
    int solid=1,movetype=1,effects=0,model=0,deadflag=0;
    float health=100,frags=0,dmg=0,frame=0;
    Vector origin,velocity;
};
struct CSave { int WriteFields(const char *,void *,TYPEDESCRIPTION *,int) { return 1; } };
struct CRestore { int ReadFields(const char *,void *,TYPEDESCRIPTION *,int) { return 1; } };
static char strings[65536]; static int stringEnd=1;
static int Alloc(const char *text) {
    int offset=stringEnd; stringEnd+=strlen(text)+1; assert(stringEnd<(int)sizeof(strings));
    strcpy(strings+offset,text); return offset;
}
#define ALLOC_STRING(text) Alloc(text)
#define STRING(offset) (const char *)(strings+(int)offset)
#define FStrEq(first,second) (!strcmp(first,second))
#define FClassnameIs(variables,name) (!strcmp(STRING((variables)->classname),name))
static size_t FixtureCopy(char *destination,const char *source,size_t size) {
    if(size) snprintf(destination,size,"%s",source); return strlen(source);
}
#define strlcpy FixtureCopy
#define stricmp strcasecmp
struct Event { std::string target; CBaseEntity *activator,*caller; USE_TYPE type; float value; };
static std::vector<Event> events;
static std::function<void(Event)> fireHook;
static void FireTargets(const char *name,CBaseEntity *activator,CBaseEntity *caller,USE_TYPE type,float value) {
    Event event{name,activator,caller,type,value}; events.push_back(event);
    if(fireHook) fireHook(event);
}
struct CBaseEntity {
    edict_t &entity;
    Vars vars; Vars *pev=&vars; bool removed=false; std::string team;
    CBaseEntity() : entity(NewFixtureEdict()) { vars.owner=&entity; entity.privateData=this; }
    int points=0,teamPoints=0,heals=0,damages=0; bool allowNegative=false;
    virtual ~CBaseEntity() { entity.privateData=nullptr; entity.free=true; entity.serialnumber++; }
    virtual BOOL IsPlayer() { return FALSE; }
    virtual BOOL IsNetClient() { return FALSE; }
    virtual BOOL IsAlive() { return pev->health>0 && !pev->deadflag; }
    virtual const char *TeamID() { return team.c_str(); }
    virtual int ObjectCaps() { return FCAP_ACROSS_TRANSITION; }
    virtual void KeyValue(KeyValueData *key) { key->fHandled=FALSE; }
    virtual int Save(CSave &) { return 1; }
    virtual int Restore(CRestore &) { return 1; }
    BOOL IsInWorld();
    edict_t *edict() { return &entity; }
    static CBaseEntity *Instance(edict_t *entity) { return entity ? entity->privateData : nullptr; }
    void SUB_UseTargets(CBaseEntity *activator,USE_TYPE type,float value) {
        if(pev->target) FireTargets(STRING(pev->target),activator,this,type,value);
    }
    void AddPoints(int value,BOOL negative) { points+=value; allowNegative=negative; }
    void AddPointsToTeam(int value,BOOL negative) { teamPoints+=value; allowNegative=negative; }
    int TakeHealth(float value,int type) { assert(type==0); heals++; pev->health+=value; return 1; }
    int TakeDamage(Vars *inflictor,Vars *attacker,float value,int type) {
        assert(inflictor==attacker && type==0); damages++; pev->health-=value; return 1;
    }
};
#define ENT(variables) ((variables)->owner)
#define GET_PRIVATE(entity) ((entity) ? (entity)->privateData : nullptr)
'''
        base_header = (SOURCE / "dlls/cbase.h").read_text()
        base_source = (SOURCE / "dlls/cbase.cpp").read_text()
        start = base_header.index("class EHANDLE\n")
        fixture += base_header[start:base_header.index("\n};", start) + 3] + "\n"
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            fixture += function(base_source, signature) + "\n"
        fixture += r'''
struct CBasePlayer : CBaseEntity {
    BOOL IsPlayer() override { return TRUE; }
    BOOL IsNetClient() override { return TRUE; }
};
static struct { int maxClients=3; } globals;
static auto gpGlobals=&globals;
static CBaseEntity *players[4];
static std::vector<CBaseEntity *> named;
static bool masterTriggered=true;
static BOOL UTIL_IsMasterTriggered(int,CBaseEntity *) { return masterTriggered; }
static void UTIL_Remove(CBaseEntity *entity) { entity->removed=true; }
#define SET_MODEL(entity,model) ((void)0)
static CBaseEntity *UTIL_PlayerByIndex(int index) { assert(index>=1 && index<=3); return players[index]; }
static CBaseEntity *UTIL_FindEntityByTargetname(CBaseEntity *previous,const char *target) {
    bool after=previous==nullptr;
    for(auto entity : named) {
        if(after && !strcmp(STRING(entity->pev->targetname),target)) return entity;
        if(entity==previous) after=true;
    }
    return nullptr;
}
static struct Rules {
    int ended=0,changes=0; bool kill=false,gib=false;
    bool teamplay=true;
    BOOL IsTeamplay() { return teamplay; }
    void EndMultiplayerGame() { ended++; }
    int GetTeamIndex(const char *team) { return !strcmp(team,"alpha") ? 0 : !strcmp(team,"bravo") ? 1 : -1; }
    const char *GetIndexedTeamName(int index) { return index==0 ? "alpha" : index==1 ? "bravo" : ""; }
    void ChangePlayerTeam(CBasePlayer *player,const char *name,BOOL shouldKill,BOOL shouldGib) {
        changes++; player->team=name; kill=shouldKill; gib=shouldGib;
    }
} rules;
static auto g_pGameRules=&rules;
struct TraceResult { int fStartSolid=0; };
enum { human_hull=1,head_hull=3 };
static std::vector<int> hulls;
static void UTIL_TraceModel(Vector start,Vector end,int hull,void *,TraceResult *trace) {
    assert(start.x==end.x); hulls.push_back(hull); trace->fStartSolid=start.x==1;
}
'''
        util_header = (SOURCE / "dlls/util.h").read_text()
        hud_start = util_header.index("typedef struct hudtextparms_s")
        fixture += util_header[hud_start:util_header.index("} hudtextparms_t;", hud_start) + len("} hudtextparms_t;")]
        fixture += r'''
static int hudAll=0,hudOne=0,consoleAll=0,consoleOne=0;
static hudtextparms_t hudParms;
static std::string hudText;
static void UTIL_HudMessageAll(const hudtextparms_t &parameters,const char *text) {
    hudAll++; hudParms=parameters; hudText=text;
}
static void UTIL_HudMessage(CBaseEntity *player,const hudtextparms_t &parameters,const char *text) {
    assert(player && player->IsNetClient()); hudOne++; hudParms=parameters; hudText=text;
}
static void UTIL_ClientPrintAll(int destination,const char *format,const char *text) {
    assert(destination==2 && !strcmp(format,"HUD-MSG: \"%s\"\n") && text); consoleAll++;
}
static void ClientPrint(Vars *player,int destination,const char *format,const char *text) {
    assert(player && destination==2 && !strcmp(format,"HUD-MSG: \"%s\"\n") && text); consoleOne++;
}
'''
        fixture += "\n".join(re.findall(r"^#define SF_.*$", maprules, re.M)) + "\n"
        start = save.index("#define IMPLEMENT_SAVERESTORE(")
        fixture += save[start:save.index("\n\n", start)] + "\n"
        fixture += function(util, "BOOL UTIL_ParseInteger(") + "\n"
        fixture += function(maprules, "static BOOL RuleFloatToInteger(") + "\n"
        fixture += function(maprules, "static CBaseEntity *RuleHandleEntity(") + "\n"
        fixture += function(util, "void UTIL_StringToIntArray(") + "\n"
        fixture += function(util, "BOOL UTIL_TeamsMatch(") + "\n"
        fixture += function((SOURCE / "dlls/cbase.cpp").read_text(), "BOOL CBaseEntity::IsInWorld(") + "\n"
        classes = ("CRuleEntity", "CRulePointEntity", "CRuleBrushEntity", "CGameScore", "CGameEnd",
                   "CGameText", "CGameTeamMaster", "CGameTeamSet", "CGamePlayerZone", "CGamePlayerHurt",
                   "CGameCounter", "CGameCounterSet", "CGamePlayerTeam")
        for name in classes:
            start = maprules.index(f"class {name} :")
            fixture += maprules[start:maprules.index("\n};", start) + 3] + "\n"
            table_match = re.search(r"TYPEDESCRIPTION\s+" + name + r"::m_SaveData\[\]", maprules)
            if table_match:
                start = table_match.start()
                fixture += maprules[start:maprules.index("\n};", start) + 3] + "\n"
                base = re.search(r"class " + name + r" : public (\w+)", maprules)[1]
                fixture += f"IMPLEMENT_SAVERESTORE({name},{base})\n"
            signatures = re.findall(r"^(?:void\s+|BOOL\s+|const char\s*\*\s*)" + name + r"::\w+\([^\n]*", maprules, re.M)
            for signature in signatures:
                fixture += function(maprules, signature) + "\n"
        fixture += r'''
static void Key(CBaseEntity &entity,const char *name,const char *value) {
    KeyValueData key{name,value,0}; entity.KeyValue(&key); assert(key.fHandled);
}
static void Target(CBaseEntity &entity) { entity.pev->target=ALLOC_STRING("next"); }
int main(int argc,char **argv) {
    assert(argc==2); std::string which=argv[1];
    CBasePlayer player,other; CBaseEntity npc;
    player.team="alpha"; other.team="bravo";
    players[1]=&player; players[2]=&other; players[3]=&npc;
    if(which=="counter") {
        CGameCounter counter{}; Target(counter); counter.pev->health=2; counter.pev->frags=0;
        counter.Spawn(); counter.Use(&player,nullptr,USE_ON,0); assert(events.empty());
        counter.Use(&player,nullptr,USE_TOGGLE,0); assert(events.size()==1 && events[0].type==USE_TOGGLE && events[0].value==0);
        counter.Use(&player,nullptr,USE_SET,3); assert(events.size()==1);
        counter.pev->spawnflags=4; counter.Use(&player,nullptr,USE_SET,3.8f); assert(events.size()==2 && counter.pev->frags==3);
        counter.pev->spawnflags=2|4; counter.Use(&player,nullptr,USE_ON,0); assert(events.size()==3 && counter.pev->frags==0);
        counter.Use(&player,nullptr,USE_OFF,0); assert(counter.pev->frags==-1 && events.size()==3);
        counter.pev->spawnflags=1; counter.Use(&player,nullptr,USE_SET,2); assert(counter.removed);
        size_t fired=events.size(); counter.Use(&player,nullptr,USE_SET,NAN); counter.Use(&player,nullptr,USE_SET,INFINITY);
        counter.Use(&player,nullptr,USE_SET,2147483648.0f); assert(events.size()==fired);
        counter.pev->frags=NAN; assert(!counter.HitLimit());
        counter.pev->health=NAN; counter.pev->frags=0; assert(!counter.HitLimit());
        Key(counter,"master","locked"); masterTriggered=false; counter.Use(&player,nullptr,USE_ON,0); assert(counter.pev->frags==0);
    } else if(which=="counter_set") {
        CGameCounterSet setter{}; Target(setter); setter.pev->frags=3.75f; setter.pev->spawnflags=1;
        setter.Use(&player,&npc,USE_OFF,99); assert(events.size()==1 && events[0].type==USE_SET && events[0].value==3.75f && setter.removed);
        Key(setter,"master","locked"); masterTriggered=false; setter.Use(nullptr,nullptr,USE_ON,0); assert(events.size()==1);
    } else if(which=="score") {
        CGameScore score{}; Key(score,"points","9"); score.Use(&player,nullptr,USE_ON,0); assert(player.points==9 && !player.allowNegative);
        score.pev->spawnflags=3; Key(score,"points","-4"); score.Use(&player,nullptr,USE_SET,999); assert(player.teamPoints==-4 && player.allowNegative);
        score.Use(nullptr,nullptr,USE_ON,0); score.Use(&npc,nullptr,USE_ON,0); assert(player.points==9);
        score.pev->frags=NAN; assert(score.Points()==0);
        Key(score,"points","9999999999999999999999"); assert(isnan(score.pev->frags));
        Key(score,"master","locked"); masterTriggered=false; score.Use(&player,nullptr,USE_ON,0); assert(player.points==9);
    } else if(which=="end") {
        CGameEnd end{}; end.Use(nullptr,nullptr,USE_OFF,1); assert(rules.ended==1);
        Key(end,"master","locked"); masterTriggered=false; end.Use(&player,nullptr,USE_ON,0); assert(rules.ended==1);
    } else if(which=="hurt") {
        CGamePlayerHurt hurt{}; Target(hurt); hurt.pev->dmg=7;
        hurt.Use(nullptr,nullptr,USE_ON,0); assert(events.empty());
        hurt.Use(&player,nullptr,USE_OFF,3); assert(player.damages==1 && player.pev->health==93 && events.back().type==USE_OFF && events.back().value==3);
        hurt.pev->dmg=-5; hurt.pev->spawnflags=1; hurt.Use(&player,nullptr,USE_ON,1);
        assert(player.heals==1 && player.pev->health==98 && hurt.removed);
        hurt.Use(&npc,nullptr,USE_ON,1); assert(events.size()==3 && !npc.damages);
        Key(hurt,"master","locked"); masterTriggered=false; hurt.Use(&player,nullptr,USE_ON,0); assert(events.size()==3);
    } else if(which=="text") {
        CGameText text{}; Target(text); text.MessageSet("test message");
        int channels[]={4,4,5,6,7,4,5,6,7};
        for(int index=0;index<=8;index++) {
            char value[8]; snprintf(value,sizeof(value),"%d",index); Key(text,"channel",value);
            text.Use(&player,nullptr,USE_OFF,99); assert(hudParms.channel==channels[index]);
        }
        assert(hudOne==9 && consoleOne==9 && hudText=="test message");
        Key(text,"channel","-99"); text.Use(&player,nullptr,USE_ON,0); assert(hudParms.channel==4);
        Key(text,"channel","999"); text.Use(&player,nullptr,USE_ON,0); assert(hudParms.channel==7);
        Key(text,"channel","999999999999999999999"); text.Use(&player,nullptr,USE_ON,0); assert(hudParms.channel==7);
        Key(text,"effect","2"); Key(text,"color","1 2 3 4"); Key(text,"color2","5 6 7 8");
        Key(text,"x","-1"); Key(text,"y","0.5"); Key(text,"fadein","0.2"); Key(text,"fadeout","0.3");
        Key(text,"holdtime","2"); Key(text,"fxtime","0.1");
        text.pev->spawnflags=3; text.Use(nullptr,nullptr,USE_SET,42);
        assert(hudAll==1 && consoleAll==0 && hudParms.r1==1 && hudParms.a2==8 && hudParms.effect==2 && hudParms.x==-1);
        assert(events.back().type==USE_TOGGLE && events.back().value==0);
        text.pev->spawnflags=1; text.Use(nullptr,nullptr,USE_ON,0); assert(consoleAll==1);
        int displayed=hudAll; size_t fired=events.size(); Key(text,"master","locked"); masterTriggered=false;
        text.Use(nullptr,nullptr,USE_ON,0); assert(hudAll==displayed && events.size()==fired+1);
    } else if(which=="team_master") {
        CGameTeamMaster master{}; Target(master); Key(master,"teamindex","0"); Key(master,"triggerstate","2");
        master.Use(&other,nullptr,USE_ON,5); assert(events.empty());
        master.Use(&player,nullptr,USE_ON,5); assert(events.size()==1 && events[0].type==USE_TOGGLE && events[0].value==5);
        master.Use(nullptr,nullptr,USE_SET,0); assert(!strcmp(master.TeamID(),"alpha"));
        master.Use(&other,nullptr,USE_SET,0); assert(!strcmp(master.TeamID(),"bravo"));
        master.Use(&player,nullptr,USE_SET,-1); master.pev->spawnflags=3;
        assert(master.IsTriggered(nullptr)); master.Use(nullptr,nullptr,USE_ON,0); assert(events.size()==1);
        master.Use(&player,nullptr,USE_ON,1); assert(events.size()==2 && master.removed);
    } else if(which=="team_set") {
        CGameTeamSet set{}; Target(set); set.Use(&player,nullptr,USE_ON,8);
        assert(events.size()==1 && events[0].type==USE_SET && events[0].value==0);
        set.pev->spawnflags=3; set.Use(&player,nullptr,USE_OFF,5);
        assert(events.size()==2 && events[1].value==-1 && set.removed);
    } else if(which=="player_team") {
        CGamePlayerTeam change{}; CGameTeamMaster master{};
        Key(master,"teamindex","1"); master.pev->classname=ALLOC_STRING("game_team_master");
        master.pev->targetname=ALLOC_STRING("dest"); named={&npc,&master};
        change.pev->target=ALLOC_STRING("dest"); change.pev->spawnflags=7;
        change.Use(nullptr,nullptr,USE_ON,0); assert(!rules.changes && !change.removed);
        change.Use(&npc,nullptr,USE_ON,0); assert(!rules.changes && change.removed); change.removed=false;
        change.Use(&player,nullptr,USE_ON,0); assert(rules.changes==1 && player.team=="bravo" && rules.kill && rules.gib && change.removed);
    } else if(which=="zone") {
        CGamePlayerZone zone{}; Key(zone,"intarget","inside"); Key(zone,"outtarget","outside");
        Key(zone,"incount","in_count"); Key(zone,"outcount","out_count");
        player.pev->origin.x=1; player.pev->flags=FL_DUCKING; other.pev->origin.x=2;
        zone.Use(&npc,nullptr,USE_OFF,6);
        assert(hulls.size()==2 && hulls[0]==head_hull && hulls[1]==human_hull && events.size()==4);
        assert(events[0].activator==&player && events[0].caller==&npc && events[0].type==USE_OFF && events[0].value==6);
        assert(events[2].value==1 && events[3].value==1 && events[2].type==USE_SET && events[2].caller==&zone);
        other.pev->deadflag=1; zone.pev->spawnflags=1; events.clear(); hulls.clear();
        zone.Use(&npc,nullptr,USE_ON,0); assert(hulls.size()==1 && events.back().value==0);
        zone.pev->spawnflags=0; player.pev->origin.x=65536; events.clear(); hulls.clear();
        zone.Use(&npc,nullptr,USE_ON,0); assert(hulls.size()==1 && events.back().value==1);
    } else if(which=="zone_callbacks") {
        CGamePlayerZone zone{};
        Key(zone,"intarget","inside"); Key(zone,"outtarget","outside");
        Key(zone,"incount","in_count"); Key(zone,"outcount","out_count");
        player.pev->origin.x=1; other.pev->origin.x=2;
        bool nested=false;
        fireHook=[&](Event event) {
            if(event.target=="inside" && !nested) {
                nested=true;
                Key(zone,"outtarget","new_outside");
                zone.Use(nullptr,nullptr,USE_ON,9);
                npc.entity.serialnumber++;
            }
        };
        zone.Use(&npc,nullptr,USE_OFF,6);
        assert(events.size()==8);
        assert(events[2].target=="new_outside" && events[2].type==USE_ON);
        assert(events[5].target=="outside" && events[5].type==USE_OFF && events[5].value==6);
        assert(events[5].caller==nullptr && events[6].activator==nullptr && events[7].activator==nullptr);
        for(int invalid=0;invalid<2;invalid++) {
            events.clear(); Key(zone,"outtarget","outside");
            npc.entity.free=false; npc.entity.privateData=&npc;
            fireHook=[&](Event event) {
                if(event.target=="inside") {
                    if(invalid==0) npc.entity.free=true;
                    else npc.entity.privateData=nullptr;
                }
            };
            zone.Use(&npc,nullptr,USE_ON,0);
            assert(events.size()==4 && events[1].caller==nullptr && events[2].activator==nullptr);
        }
        fireHook=nullptr;
        zone.Use(nullptr,nullptr,USE_ON,0);
        assert(events.back().activator==nullptr);
        CBaseEntity *transient=new CBaseEntity;
        events.clear();
        fireHook=[&](Event event) {
            if(event.target=="inside") { delete transient; transient=nullptr; }
        };
        zone.Use(transient,nullptr,USE_ON,0);
        assert(!transient && events.size()==4 && events[1].caller==nullptr && events[2].activator==nullptr);
        fireHook=nullptr;
    } else if(which=="zone_removed") {
        for(int invalid=0;invalid<4;invalid++) {
            CGamePlayerZone zone{};
            Key(zone,"intarget","inside"); Key(zone,"incount","in_count"); Key(zone,"outcount","out_count");
            player.pev->origin.x=1; other.pev->origin.x=2;
            events.clear(); hulls.clear();
            fireHook=[&](Event event) {
                if(event.target==(invalid==3 ? "in_count" : "inside")) {
                    if(invalid==0) zone.entity.serialnumber++;
                    if(invalid==1) zone.entity.free=true;
                    if(invalid==2) zone.entity.privateData=nullptr;
                    if(invalid==3) zone.pev->flags|=FL_KILLME;
                }
            };
            zone.Use(&npc,nullptr,USE_ON,0);
            assert(events.size()==(invalid==3 ? 2u : 1u));
            assert(hulls.size()==(invalid==3 ? 2u : 1u));
        }
        fireHook=nullptr;
        CGamePlayerZone *transient=new CGamePlayerZone{};
        Key(*transient,"intarget","inside"); Key(*transient,"incount","in_count");
        events.clear(); hulls.clear();
        fireHook=[&](Event event) {
            if(event.target=="inside") { delete transient; transient=nullptr; }
        };
        transient->Use(&npc,nullptr,USE_ON,0);
        assert(!transient && events.size()==1 && hulls.size()==1);
        fireHook=nullptr;
    } else if(which=="world") {
        player.pev->origin={60000,-60000,65535}; player.pev->velocity={5000,-5000,9000}; assert(player.IsInWorld());
        player.pev->origin={0,0,0};
        float *coordinates[]={&player.pev->origin.x,&player.pev->origin.y,&player.pev->origin.z};
        for(float *coordinate : coordinates) {
            *coordinate=65536; assert(!player.IsInWorld()); *coordinate=-65536; assert(!player.IsInWorld());
            *coordinate=65535.9f; assert(player.IsInWorld()); *coordinate=0;
        }
        player.pev->origin.x=65536; assert(!player.IsInWorld()); player.pev->origin.x=-65536; assert(!player.IsInWorld());
        player.pev->origin.x=NAN; assert(!player.IsInWorld()); player.pev->origin.x=INFINITY; assert(!player.IsInWorld());
    } else assert(false);
}
'''
        cls.directory = tempfile.TemporaryDirectory()
        source = Path(cls.directory.name) / "maprules.cpp"
        cls.executable = Path(cls.directory.name) / "maprules"
        source.write_text(fixture)
        subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                        str(source), "-o", str(cls.executable)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.directory.cleanup()

    def run_case(self, name):
        subprocess.run([str(self.executable), name], check=True)

    def test_counter(self): self.run_case("counter")
    def test_counter_set(self): self.run_case("counter_set")
    def test_score(self): self.run_case("score")
    def test_end(self): self.run_case("end")
    def test_hurt(self): self.run_case("hurt")
    def test_text(self): self.run_case("text")
    def test_team_master(self): self.run_case("team_master")
    def test_team_set(self): self.run_case("team_set")
    def test_player_team(self): self.run_case("player_team")
    def test_zone(self): self.run_case("zone")
    def test_zone_callbacks(self): self.run_case("zone_callbacks")
    def test_zone_removed(self): self.run_case("zone_removed")
    def test_world(self): self.run_case("world")


class RuleReferenceInventory(unittest.TestCase):
    def test_rule_factories_and_world_constants(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(len(data["maprule_contracts"]), 10)
        self.assertEqual(data["world_contract"]["minimum"], -65536)
        self.assertEqual(data["world_contract"]["maximum"], 65536)
        listing = "\n".join(data["wire_writers"]["CounterUse"]["instructions"])
        self.assertIn("testb\t$0x4, 0x1a0(%eax)", listing)
        self.assertIn("setge\t%al", listing)
        channel = "\n".join(data["wire_writers"]["TextChannelKey"]["instructions"])
        self.assertIn("cmpl\t$0x8, %eax", channel)
        self.assertIn("addl\t$0x4, %eax", channel)
        text = "\n".join(data["wire_writers"]["TextUse"]["instructions"])
        self.assertIn("je\t0x101c3367", text)
        zone = "\n".join(data["wire_writers"]["ZoneUse"]["instructions"])
        self.assertIn("movl\t%eax, -0x2c(%ebp)", zone)
        self.assertIn("movl\t%ecx, -0x28(%ebp)", zone)
        callback = "\n".join(data["wire_writers"]["ZonePlayerCallback"]["instructions"])
        self.assertIn("cmpl\t0x10(%ecx), %eax", callback)
        self.assertIn("cmpl\t$0x0, (%edx)", callback)
        self.assertIn("movl\t0x7c(%edx), %eax", callback)
