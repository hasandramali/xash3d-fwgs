from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, function


class RestoreLifecycle(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for restore fixture")
    def test_actual_dispatch_and_player_restore(self):
        cbase = (SOURCE / "dlls/cbase.cpp").read_text()
        player = (SOURCE / "dlls/player.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <stdio.h>
#include <string.h>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define CLIENT_WEAPONS 1
#define FCAP_MUST_SPAWN 4
#define GLOBAL_DEAD 2
#define GLOBAL_ON 1
#define BLOOD_COLOR_RED 247
#define FL_DUCKING 16384
#define at_console 0
#define at_error 1
#define STRING(value) (value)
#define FStrEq(first,second) (!strcmp(first,second))
#define FBitSet(value,bits) ((value)&(bits))
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
struct Vector {
    float x,y,z; Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third) {}
    Vector operator+(const Vector &other) const { return Vector(x+other.x,y+other.y,z+other.z); }
    Vector operator-(const Vector &other) const { return Vector(x-other.x,y-other.y,z-other.z); }
};
#define VEC_DUCK_HULL_MIN Vector(-16,-16,-18)
#define VEC_DUCK_HULL_MAX Vector(16,16,18)
#define VEC_HULL_MIN Vector(-16,-16,-36)
#define VEC_HULL_MAX Vector(16,16,36)
struct edict_t;
struct entvars_t {
    edict_t *entity=nullptr;
    const char *classname="fixture",*globalname=nullptr;
    Vector origin,mins,angles,v_angle;
    int fixangle=0,modelindex=4,flags=0;
    float health=100,armorvalue=0;
};
struct edict_t { entvars_t v; void *privateData=nullptr; };
#define GET_PRIVATE(entity) ((entity)->privateData)
#define ENT(variables) ((variables)->entity)
#define VARS(entity) (&(entity)->v)
struct ENTITYTABLE { int location=0; };
struct SAVERESTOREDATA {
    float time=20; bool fUseLandmark=true;
    const char *szLandmarkName="test",*szCurrentMapName="old";
    int size=0,bufferSize=128,currentIndex=0,tableCount=1;
    char *pBaseData=nullptr,*pCurrentData=nullptr;
    ENTITYTABLE *pTable=nullptr;
    Vector vecLandmarkOffset;
    entvars_t *source=nullptr;
    bool peekOK=true,playerReadOK=true;
};
static struct { float time=10; const char *mapname="new"; void *pSaveData=nullptr; } globals;
static auto gpGlobals=&globals;
struct CRestore {
    SAVERESTOREDATA *data;
    CRestore(SAVERESTOREDATA *save):data(save) {}
    void PrecacheMode(int) {}
    void SetGlobalMode(int) {}
    int ReadEntVars(const char *,entvars_t *variables) {
        if(!data->peekOK) return 0;
        *variables=*data->source; data->size+=8; data->pCurrentData+=8; return 1;
    }
    int ReadFields(const char *,void *,int *,int);
};
struct CBaseEntity {
    edict_t entity; entvars_t *pev=&entity.v;
    int restoreCalls=0,spawns=0,precaches=0,overrides=0,caps=0;
    bool restoreOK=true,detach=false,dormant=false;
    CBaseEntity() { entity.privateData=this; pev->entity=&entity; }
    virtual ~CBaseEntity() {}
    int ObjectCaps() { return caps; }
    virtual int Restore(CRestore &) { restoreCalls++; if(detach) entity.privateData=nullptr; return restoreOK; }
    virtual void Spawn() { spawns++; }
    virtual void Precache() { precaches++; }
    void OverrideReset() { overrides++; }
    void MakeDormant() { dormant=true; }
    edict_t *edict() { return &entity; }
};
struct CBaseMonster : CBaseEntity {};
struct CBasePlayer : CBaseMonster {
    static int m_playerSaveData[1];
    int m_bloodColor=0,m_iFOV=0,m_rgAmmo[32]={},m_nCustomSprayFrames=3;
    float m_flNextAttack=0,m_flFlashLightTime=0;
    bool m_fLongJump=false,m_fKnownItem=true,m_fInitHUD=false;
    bool m_fRespawnReadyMessage=true;
    double m_flNextRespawnMessage=123;
    int Restore(CRestore &restore) override;
    void RenewItems();
};
int CBasePlayer::m_playerSaveData[1]={};
int CRestore::ReadFields(const char *,void *object,int *,int) {
    if(!data->playerReadOK) return 0;
    auto player=static_cast<CBasePlayer *>(object);
    player->pev->health=73; player->pev->armorvalue=25;
    player->m_iFOV=42; player->m_rgAmmo[3]=9000;
    return 1;
}
struct globalentity_t { const char *levelName="old"; int state=GLOBAL_ON; };
static struct GlobalState {
    globalentity_t record;
    bool present=true;
    int updates=0,adds=0;
    const globalentity_t *EntityFromTable(const char *) { return present ? &record:nullptr; }
    void EntityUpdate(const char *,const char *) { updates++; }
    void EntityAdd(const char *,const char *,int) { adds++; }
} gGlobalState;
static CBaseEntity *globalTarget;
static CBaseEntity *FindGlobalEntity(const char *,const char *) { return globalTarget; }
static void ALERT(int,const char *,...) {}
static void UTIL_SetOrigin(entvars_t *variables,Vector origin) { variables->origin=origin; }
static int g_ulModelIndexPlayer,hullChanges;
static edict_t spawnSpot;
static edict_t *EntSelectSpawnPoint(CBasePlayer *) { return &spawnSpot; }
static void UTIL_SetSize(entvars_t *,Vector,Vector) { hullChanges++; }
static float UTIL_WeaponTimeBase() { return gpGlobals->time; }
static struct { void pfnSetPhysicsKeyValue(edict_t *,const char *,const char *) {} } g_engfuncs;
'''
        fixture += "\n".join([
            function(cbase, "int DispatchRestore("),
            function(player, "void CBasePlayer::RenewItems("),
            function(player, "int CBasePlayer::Restore("),
        ])
        fixture += r'''
int main() {
    char buffer[128]={}; ENTITYTABLE table;
    SAVERESTOREDATA save; save.pBaseData=buffer; save.pCurrentData=buffer; save.pTable=&table;
    globals.pSaveData=&save;
    CBaseEntity normal;
    assert(DispatchRestore(nullptr,&save,0)==-1);
    assert(DispatchRestore(normal.edict(),nullptr,0)==-1);
    edict_t empty; assert(DispatchRestore(&empty,&save,0)==-1);
    normal.restoreOK=false;
    assert(DispatchRestore(normal.edict(),&save,0)==-1 && normal.spawns==0 && normal.precaches==0);
    normal.restoreOK=true; normal.caps=FCAP_MUST_SPAWN;
    assert(DispatchRestore(normal.edict(),&save,0)==0 && normal.spawns==1 && normal.precaches==0);
    normal.caps=0; assert(DispatchRestore(normal.edict(),&save,0)==0 && normal.precaches==1);
    CBaseEntity removed; removed.detach=true;
    assert(DispatchRestore(removed.edict(),&save,0)==-1 && removed.spawns==0 && removed.precaches==0);
    CBaseEntity temporary,overlay; entvars_t source;
    source.globalname="persist"; source.classname="fixture"; save.source=&source;
    overlay.pev->globalname="persist"; globalTarget=&overlay;
    save.vecLandmarkOffset=Vector(10,20,30);
    save.currentIndex=-1; assert(DispatchRestore(temporary.edict(),&save,1)==-1);
    save.currentIndex=0; table.location=129; assert(DispatchRestore(temporary.edict(),&save,1)==-1);
    table.location=0; save.peekOK=false; assert(DispatchRestore(temporary.edict(),&save,1)==-1);
    save.peekOK=true; gGlobalState.present=false;
    assert(DispatchRestore(temporary.edict(),&save,1)==0 && overlay.restoreCalls==0);
    gGlobalState.present=true; overlay.restoreOK=false;
    assert(DispatchRestore(temporary.edict(),&save,1)==-1);
    assert(save.vecLandmarkOffset.x==10 && save.vecLandmarkOffset.y==20 && save.vecLandmarkOffset.z==30);
    assert(gGlobalState.updates==0 && overlay.precaches==0 && overlay.overrides==0);
    overlay.restoreOK=true;
    assert(DispatchRestore(temporary.edict(),&save,1)==0);
    assert(overlay.precaches==1 && overlay.overrides==1 && gGlobalState.updates==1);
    assert(save.vecLandmarkOffset.x==10 && save.vecLandmarkOffset.y==20 && save.vecLandmarkOffset.z==30);
    CBasePlayer player; CRestore restore(&save);
    globals.pSaveData=nullptr; assert(player.Restore(restore)==0 && player.restoreCalls==0);
    globals.pSaveData=&save; player.restoreOK=false;
    assert(player.Restore(restore)==0 && !player.m_fInitHUD);
    player.restoreOK=true; save.playerReadOK=false;
    assert(player.Restore(restore)==0 && !player.m_fInitHUD && player.m_fKnownItem);
    save.playerReadOK=true; player.pev->v_angle=Vector(1,90,45);
    player.pev->flags=FL_DUCKING;
    assert(player.Restore(restore)==1);
    assert(player.pev->health==73 && player.pev->armorvalue==25 && player.m_rgAmmo[3]==9000 && player.m_iFOV==42);
    assert(player.pev->v_angle.z==0 && player.pev->angles.y==90 && player.pev->fixangle);
    assert(player.m_fInitHUD && !player.m_fKnownItem && player.m_nCustomSprayFrames==-1);
    assert(!player.m_fRespawnReadyMessage && player.m_flNextRespawnMessage==0);
    assert(player.m_flFlashLightTime==1 && player.m_flNextAttack==gpGlobals->time && hullChanges==1);
    save.fUseLandmark=false; spawnSpot.v.origin=Vector(2,4,8);
    assert(player.Restore(restore)==1 && player.pev->origin.z==9 && hullChanges==2);
    puts("Restore: real dispatch/player methods, failure propagation, landmark rollback and deferred HUD refresh passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "restore.cpp"
            executable = Path(directory) / "restore"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-parameter", "-fsanitize=undefined,address",
                            str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
