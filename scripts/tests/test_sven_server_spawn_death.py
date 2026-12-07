import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class SpawnDeath(unittest.TestCase):
    def test_reference_respawn_messages_and_death_clock(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["respawn_contract"]
        self.assertEqual(contract["countdown_singular"], "Respawn allowed in 1 second")
        self.assertEqual(contract["countdown_plural"], "Respawn allowed in %d seconds")
        self.assertEqual(contract["ready_message"], "You can respawn now!")
        self.assertEqual(contract["last_death_property"], "float m_flTimeOfLastDeath")
        writers = data["wire_writers"]
        countdown = "\n".join(writers["DeathRespawnCountdown"]["instructions"])
        self.assertIn("calll\t0x1026b260", countdown)
        self.assertIn("pushl\t$0x4", countdown)
        self.assertIn("0x624(%esi)", countdown)
        ready = "\n".join(writers["DeathRespawnReadyMessage"]["instructions"])
        self.assertIn("cmpb\t$0x0, 0x620(%esi)", ready)
        self.assertIn("calll\t0x1026b260", ready)
        clock = "\n".join(writers["KilledDeathTime"]["instructions"])
        self.assertIn("movl\t%eax, 0x634(%esi)", clock)
        player = (SOURCE / "dlls/player.cpp").read_text()
        self.assertIn("DEFINE_FIELD( CBasePlayer, m_flTimeOfLastDeath, FIELD_TIME )", player)
        death = function(player, "void CBasePlayer::PlayerDeathThink(")
        self.assertNotIn("gpGlobals->frametime", death)

    def test_respawn_delay_contract_and_registration(self):
        data = json.loads(SNAPSHOT.read_text())
        contract = data["respawn_contract"]
        self.assertEqual(contract["extra_delay_property"], "float m_flRespawnDelayTime")
        self.assertIn("reset in spawn to 0.0", contract["extra_delay_description"])
        self.assertEqual(contract["minimum_standard_delay"], 0.1)
        ready = "\n".join(data["wire_writers"]["DeathRespawnReady"]["instructions"])
        self.assertIn("movl\t%eax, 0x854(%esi)", ready)
        self.assertIn("$0x3, 0x170(%eax)", ready)
        game = (SOURCE / "dlls/game.cpp").read_text()
        self.assertRegex(game, r'cvar_t respawndelay\s*=\s*\{ "mp_respawndelay","6", FCVAR_SERVER \}')
        self.assertEqual(game.count("CVAR_REGISTER( &respawndelay )"), 1)
        player = (SOURCE / "dlls/player.cpp").read_text()
        self.assertIn("DEFINE_FIELD( CBasePlayer, m_fDeadTime, FIELD_TIME )", player)
        self.assertIn("DEFINE_FIELD( CBasePlayer, m_flRespawnDelayTime, FIELD_FLOAT )", player)

    def test_reference_spawn_and_health_evidence(self):
        data = json.loads(SNAPSHOT.read_text())
        writers = data["wire_writers"]
        self.assertEqual(data["player_entrypoints"]["Spawn"], "0x101f7d60")
        self.assertEqual(data["player_entrypoints"]["Killed"], "0x101fb6a0")
        self.assertIn("calll\t*0x4(%eax)", "\n".join(writers["DispatchSpawn"]["instructions"]))
        spawn = "\n".join(writers["PlayerSpawn"]["instructions"])
        self.assertIn("calll\t0x10207950", spawn)
        self.assertIn("0x104f9e40", spawn)
        self.assertIn("$0x0, 0x28(%edi)", spawn)
        exit_observer = "\n".join(writers["ObserverExit"]["instructions"])
        self.assertIn("$0x0, 0x244(%eax)", exit_observer)
        self.assertIn("$0x0, 0x248(%eax)", exit_observer)
        killed = "\n".join(writers["PlayerKilledHealth"]["instructions"])
        self.assertIn("$0x0, 0x160(%eax)", killed)
        player = (SOURCE / "dlls/player.cpp").read_text()
        spawn = function(player, "void CBasePlayer::Spawn(")
        self.assertLess(spawn.index("pev->iuser1 ="), spawn.index("g_pGameRules->GetPlayerSpawnSpot"))
        self.assertLess(spawn.index("g_pGameRules->PlayerSpawn"), spawn.index("SET_VIEW"))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for lifecycle fixture")
    def test_actual_spawn_killed_control_and_respawn(self):
        player = (SOURCE / "dlls/player.cpp").read_text()
        client = (SOURCE / "dlls/client.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <math.h>
#include <float.h>
#include <functional>
#include <memory>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_AMMO_SLOTS 32
#define FL_PROXY 8192
#define FL_CLIENT 8
#define FL_FROZEN 4096
#define FL_ONGROUND 512
#define FL_DUCKING 16384
#define FL_KILLME 1073741824
#define TRAIN_NEW 192
#define TRAIN_OFF 0
#define DAMAGE_AIM 2
#define SOLID_SLIDEBOX 3
#define SOLID_NOT 0
#define MOVETYPE_WALK 3
#define MOVETYPE_TOSS 6
#define DEAD_NO 0
#define DEAD_DYING 1
#define DEAD_DEAD 2
#define DEAD_RESPAWNABLE 3
#define MOVETYPE_NONE 0
#define IN_SCORE 32768
#define IN_ATTACK 1
#define PFLAG_OBSERVER 16
#define EF_NOINTERP 32
#define BLOOD_COLOR_RED 247
#define SOUNDLIST_EMPTY -1
#define ACT_IDLE 0
#define PLAYER_DIE 1
#define USE_OFF 0
#define GIB_NEVER 0
#define GIB_ALWAYS 2
#define EF_NODRAW 128
#define at_console 0
#define MSG_ONE 1
#define HUD_PRINTCENTER 4
#define MAKE_STRING(value) (value)
#define FBitSet(value,bits) ((value)&(bits))
#define ClearBits(value,bits) ((value)&=~(bits))
#define VEC_VIEW Vector(0,0,28)
#define VEC_DUCK_HULL_MIN Vector(-16,-16,-18)
#define VEC_DUCK_HULL_MAX Vector(16,16,18)
#define VEC_HULL_MIN Vector(-16,-16,-36)
#define VEC_HULL_MAX Vector(16,16,36)
struct Vector {
    float x,y,z; Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third) {}
    float Length() const { return sqrtf(x*x+y*y+z*z); }
    Vector Normalize() const { float length=Length(); return length ? Vector(x/length,y/length,z/length):Vector(); }
};
static Vector operator*(float scale,Vector value) { return Vector(scale*value.x,scale*value.y,scale*value.z); }
static Vector g_vecZero;
struct CBasePlayer;
struct edict_t;
struct entvars_t {
    CBasePlayer *player=nullptr; edict_t *entity=nullptr;
    const char *classname=nullptr;
    float health=100, armorvalue=0, armortype=0, max_health=100, maxspeed=0, air_finished=0, dmg=0;
    float dmg_take=0, dmg_save=0, friction=0, gravity=0, fov=0, nextthink=0,fuser4=0;
    int takedamage=0, solid=0, movetype=0, flags=0, effects=0, deadflag=0, sequence=0, modelindex=1;
    int iuser1=0, iuser2=0, iuser3=0;
    int button=0; float framerate=0;
    Vector view_ofs,velocity,angles;
};
struct edict_t { entvars_t v; int serialnumber=1; bool free=false; void *pvPrivateData=nullptr; };
static std::vector<std::unique_ptr<edict_t>> slots;
static edict_t &AllocateSlot() {
    slots.emplace_back(new edict_t); return *slots.back();
}
struct CBaseEntity {
    edict_t &entity; entvars_t *pev;
    CBaseEntity(edict_t *slot=nullptr) : entity(slot ? *slot : AllocateSlot()),pev(&entity.v) {
        pev->entity=&entity; entity.free=false; entity.pvPrivateData=this;
    }
    virtual ~CBaseEntity() {
        if(entity.pvPrivateData==this) { entity.pvPrivateData=nullptr; entity.free=true; entity.serialnumber++; }
    }
};
static int spawnCalls, deathCalls, views, bodies, reloads, sounds, gibs, packetCount;
static float deathHealth;
static edict_t *viewTarget;
static struct { float time=10, coop=1, deathmatch=0, frametime=0.1f; } globals;
static auto gpGlobals=&globals;
static int respawnMessages=0;
static char lastRespawnMessage[96];
static entvars_t *lastRespawnRecipient=nullptr;
static void ClientPrint(entvars_t *recipient,int destination,const char *text) {
    assert(destination==HUD_PRINTCENTER);
    assert(strlen(text)<sizeof(lastRespawnMessage));
    strcpy(lastRespawnMessage,text); lastRespawnRecipient=recipient; respawnMessages++;
}
static struct { float value=0; } bhopcap;
static struct { float value=0; } forcerespawn;
static struct { float value=0; } respawndelay;
static int g_ulModelIndexPlayer=1, gmsgHealth=1, gmsgSetFOV=2;
static entvars_t *g_pevLastInflictor=nullptr;
static int identifier, size;
static unsigned char bytes[16];
static void Begin(int id) { identifier=id; size=0; }
static void Write(int value,int width) {
    uint32_t bits=(uint32_t)value;
    for(int offset=0;offset<width;offset++) bytes[size++]=(bits>>(offset*8))&255;
}
static void End() {
    if(identifier==gmsgHealth) assert(size==4 && bytes[0]==0 && bytes[1]==0 && bytes[2]==0 && bytes[3]==0);
    else assert(identifier==gmsgSetFOV && size==1 && bytes[0]==0);
    packetCount++;
}
#define MESSAGE_BEGIN(destination,id,origin,recipient) Begin(id)
#define WRITE_LONG(value) Write(value,4)
#define WRITE_BYTE(value) Write(value,1)
#define MESSAGE_END() End()
struct Item { int holsters=0; void Holster() { holsters++; } };
struct Tank { int uses=0; void Use(CBasePlayer *,CBasePlayer *,int,float) { uses++; } };
struct CSound { void Reset() {} };
struct CSoundEnt {
    static int ClientSoundIndex(edict_t *) { return 1; }
    static CSound *SoundPointerForIndex(int) { static CSound sound; return &sound; }
};
struct CBasePlayer : CBaseEntity {
    CBasePlayer(edict_t *slot=nullptr) : CBaseEntity(slot) { pev->player=this; }
    int m_iMaxHealth=0;
    void CaptureMaxHealth() {m_iMaxHealth=(int)pev->max_health;}
    float m_flStartCharge=0,m_flNextDecalTime=0,m_flgeigerDelay=0,m_flTimeStepSound=0,m_flFieldOfView=0;
    float m_flNextAttack=0,m_flFlashLightTime=0,m_flFallVelocity=0,m_flNextChatTime=0,m_flNextObserverInput=0;
    float m_flRespawnTimer=0,m_fDeadTime=0,m_flRespawnDelayTime=0;
    float m_flTimeOfLastDeath=0;
    float m_flWeaponBaseSpeed=0,m_flWeaponAppliedSpeed=0,m_flWeaponBaseJump=0;
    BOOL m_fWeaponSpeedApplied=FALSE,m_fWeaponJumpApplied=FALSE;
    double m_flNextRespawnMessage=0;
    BOOL m_fRespawnReadyMessage=FALSE;
    BOOL m_fRevivePending=FALSE;
    BOOL m_fDeathInventoryProcessed=FALSE;
    int inventoryClears=0;
    void RemoveAllItems(BOOL) {inventoryClears++;}
    float m_flReviveStarted=0;
    float m_flNextReviveAttempt=0;
    bool ProcessRevival() {return false;}
    double GetRespawnTime();
    void UpdateRespawnMessage(double);
    int m_bitsHUDDamage=0,m_bitsDamageType=0,m_afPhysicsFlags=0,m_iFOV=0,m_iClientFOV=0,m_iHideHUD=0;
    int m_iObserverWeapon=0,m_iTrain=0,m_iStepLeft=0,m_bloodColor=0,m_iFlashBattery=0,m_iPlayerSound=0;
    int m_iClientHideHUD=0,m_iClientBattery=0,m_lastx=0,m_lasty=0,m_iClientHealth=0;
    int m_rgAmmo[MAX_AMMO_SLOTS]={},m_rgAmmoLast[MAX_AMMO_SLOTS]={};
    bool m_fLongJump=false,m_fNoPlayerSound=false,m_fInitHUD=false,m_fWeapon=false,m_fSequenceFinished=false;
    bool m_fGameHUDInitialized=true;
    CBasePlayer *m_hObserverTarget=nullptr;
    Item *m_pActiveItem=nullptr,*m_pLastItem=nullptr,*m_pClientActiveItem=nullptr;
    Tank *m_pTank=nullptr;
    Vector m_HackedGunPos;
    void (CBasePlayer::*think)()=nullptr;
    edict_t *edict() { return &entity; }
    void SetThink(void (CBasePlayer::*callback)()) { think=callback; }
    void PlayerDeathThink();
    bool HasWeapons() { return false; }
    void PackDeadPlayerItems() {}
    void StudioFrameAdvance() {}
    void StopAnimation() {}
    void StartDeathCam() { m_afPhysicsFlags|=PFLAG_OBSERVER; }
    void StartSneaking() {}
    void Precache() { m_iTrain|=TRAIN_NEW; }
    int LookupActivity(int) { return 0; }
    void SetSuitUpdate(const char *,int,int) {}
    void SetAnimation(int) {}
    void DeathSound() { sounds++; }
    void GibMonster() { gibs++; pev->modelindex=0; }
    void Spawn();
    void Killed(entvars_t *,int);
    void EnableControl(BOOL);
};
static std::function<void(CBasePlayer *)> spawnHook;
static struct Rules {
    bool canRespawn=true;
    float spawnTime=0;
    void SetDefaultPlayerTeam(CBasePlayer *) {}
    void GetPlayerSpawnSpot(CBasePlayer *player) {
        assert(player->pev->iuser1==0 && player->pev->iuser2==0 && player->pev->iuser3==0);
        assert(!player->m_hObserverTarget && player->m_iHideHUD==0);
    }
    void PlayerSpawn(CBasePlayer *player) {
        assert(!player->think && player->pev->nextthink==-1);
        assert(player->pev->deadflag==DEAD_NO && player->pev->health==100);
        assert(player->m_iTrain==TRAIN_NEW); spawnCalls++;
        if(spawnHook) spawnHook(player);
    }
    void PlayerKilled(CBasePlayer *player,entvars_t *,entvars_t *) { deathCalls++; deathHealth=player->pev->health; }
    bool IsMultiplayer() { return true; }
    bool IsCoOp() { return globals.coop!=0; }
    bool FPlayerCanRespawn(CBasePlayer *) { return canRespawn; }
    float FlPlayerSpawnTime(CBasePlayer *) { return spawnTime; }
} rules;
static auto g_pGameRules=&rules;
static struct { void pfnSetPhysicsKeyValue(edict_t *,const char *,const char *) {} } g_engfuncs;
static float CVAR_GET_FLOAT(const char *) { return 270; }
static float UTIL_WeaponTimeBase() { return gpGlobals->time; }
static float RANDOM_FLOAT(float,float) { return 10; }
static void ALERT(int,const char *,...) {}
static void UTIL_SetSize(entvars_t *,Vector,Vector) {}
static void SetView(edict_t *player,edict_t *target) {
    assert(player==target && player && !player->free && player->pvPrivateData && !(player->v.flags&FL_KILLME));
    viewTarget=target; views++;
}
static void SetModel(edict_t *entity,const char *) { entity->v.modelindex=1; }
static void UTIL_ClearCurrentWeapon(entvars_t *) {}
static void CopyToBodyQue(entvars_t *) { bodies++; }
static void Command(const char *command) { assert(!strcmp(command,"reload\n")); reloads++; }
static CBasePlayer *GetClassPtr(CBasePlayer *variables) { return reinterpret_cast<entvars_t *>(variables)->player; }
#define ENT(variables) ((variables)->entity)
#define GET_PRIVATE(entity) ((entity) ? (entity)->pvPrivateData : nullptr)
#define SET_MODEL(entity,model) SetModel(entity,model)
#define SET_VIEW(player,target) SetView(player,target)
#define SERVER_COMMAND(command) Command(command)
void respawn(entvars_t *,BOOL);
'''
        header = (SOURCE / "dlls/cbase.h").read_text()
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        start = header.index("class EHANDLE\n")
        fixture += header[start:header.index("\n};", start) + 3] + "\n"
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            fixture += function(base, signature) + "\n"
        fixture += function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        fixture += "\n".join([
            function(player, "void CBasePlayer::Spawn("),
            function(player, "void CBasePlayer::Killed("),
            function(player, "void CBasePlayer::EnableControl("),
            function(player, "double CBasePlayer::GetRespawnTime("),
            function(player, "void CBasePlayer::UpdateRespawnMessage("),
            function(player, "void CBasePlayer::PlayerDeathThink("),
            function(client, "void respawn( entvars_t *pev,"),
        ])
        fixture += r'''
int main() {
    {
        CBasePlayer fresh;
        fresh.pev->deadflag=DEAD_DEAD;fresh.m_fDeathInventoryProcessed=TRUE;
        fresh.Spawn();
        assert(fresh.inventoryClears==1 && !fresh.m_fDeathInventoryProcessed);
        fresh.m_fDeathInventoryProcessed=TRUE;
        fresh.Spawn();assert(fresh.inventoryClears==1);
    }
    spawnCalls=views=0;
    CBasePlayer player,target;
    player.pev->flags=FL_PROXY|FL_FROZEN|FL_ONGROUND;
    player.pev->iuser1=4; player.pev->iuser2=2; player.pev->iuser3=9;
    player.m_hObserverTarget=&target; player.m_iHideHUD=255; player.m_iTrain=195;
    player.m_iFOV=40; player.m_flNextObserverInput=1000;
    player.SetThink(&CBasePlayer::PlayerDeathThink); player.pev->nextthink=100;
    player.m_rgAmmo[3]=player.m_rgAmmoLast[3]=10000;
    player.pev->armortype=250;
    player.m_fWeaponSpeedApplied=player.m_fWeaponJumpApplied=TRUE;
    player.m_flWeaponBaseSpeed=270;player.m_flWeaponAppliedSpeed=3;player.m_flWeaponBaseJump=0.5f;
    player.pev->maxspeed=3;player.pev->fuser4=1;
    player.Spawn();
    assert(player.pev->maxspeed==270 && player.pev->fuser4==0);
    assert(!player.m_fWeaponSpeedApplied && !player.m_fWeaponJumpApplied);
    assert(!player.m_flWeaponBaseSpeed && !player.m_flWeaponAppliedSpeed && !player.m_flWeaponBaseJump);
    assert(player.pev->armortype==100 && player.pev->armorvalue==0);
    assert(player.pev->flags==(FL_CLIENT|FL_PROXY) && player.pev->movetype==MOVETYPE_WALK);
    assert(player.m_iFOV==0 && player.pev->fov==0 && player.m_iClientFOV==-1);
    assert(player.m_fInitHUD && !player.m_fWeapon && player.m_fGameHUDInitialized);
    assert(player.m_rgAmmo[3]==0 && player.m_rgAmmoLast[3]==0);
    assert(player.m_iObserverWeapon==0 && player.m_flNextObserverInput==0 && viewTarget==player.edict());
    player.EnableControl(FALSE); assert(player.pev->flags&FL_FROZEN);
    player.EnableControl(TRUE); assert(!(player.pev->flags&FL_FROZEN) && (player.pev->flags&FL_PROXY));
    Item item; Tank tank;
    player.m_pActiveItem=&item; player.m_pTank=&tank;
    player.Killed(player.pev,GIB_NEVER);
    assert(deathCalls==1 && deathHealth==0 && player.pev->health==0);
    assert(item.holsters==1 && tank.uses==1 && packetCount==2);
    assert(player.pev->deadflag==DEAD_DYING && player.pev->movetype==MOVETYPE_TOSS);
    assert(player.m_iClientHealth==0 && player.m_iFOV==0 && sounds==1 && !gibs);
    assert(player.think==&CBasePlayer::PlayerDeathThink && player.pev->nextthink>gpGlobals->time);
    respawn(player.pev,TRUE);
    assert(bodies==1 && spawnCalls==2 && !player.think && player.pev->nextthink==-1);
    CBasePlayer overkill;
    overkill.pev->health=-80; overkill.Killed(player.pev,GIB_ALWAYS);
    assert(overkill.pev->health==-80 && deathHealth==-80 && gibs==1 && (overkill.pev->effects&EF_NODRAW));
    globals.coop=0; globals.deathmatch=1; respawn(player.pev,FALSE);
    assert(bodies==1 && spawnCalls==3);
    globals.deathmatch=0; respawn(player.pev,TRUE);
    assert(reloads==1 && spawnCalls==3 && bodies==1);
    globals.coop=1; globals.time=20; rules.spawnTime=25; respawndelay.value=5;
    player.pev->modelindex=0; player.pev->deadflag=DEAD_DEAD; player.pev->button=0;
    player.PlayerDeathThink();
    assert(player.pev->deadflag==DEAD_RESPAWNABLE && player.m_fDeadTime==20);
    player.pev->button=IN_ATTACK; globals.time=21; rules.canRespawn=false;
    player.PlayerDeathThink(); assert(spawnCalls==3 && player.pev->button==IN_ATTACK);
    rules.canRespawn=true; globals.time=24.99f;
    player.PlayerDeathThink(); assert(spawnCalls==3);
    globals.time=25; player.PlayerDeathThink();
    assert(spawnCalls==4 && bodies==2 && player.pev->button==0 && player.pev->health==100);
    player.pev->deadflag=DEAD_RESPAWNABLE; player.pev->modelindex=0;
    player.m_fDeadTime=30; globals.time=36; rules.spawnTime=0; forcerespawn.value=1;
    rules.canRespawn=false; player.PlayerDeathThink(); assert(spawnCalls==4);
    rules.canRespawn=true; player.PlayerDeathThink(); assert(spawnCalls==5);
    int before=spawnCalls;
    respawndelay.value=6; forcerespawn.value=0; globals.time=100;
    player.pev->deadflag=DEAD_DEAD; player.pev->modelindex=0;
    player.pev->button=IN_ATTACK; player.m_flRespawnDelayTime=2;
    player.PlayerDeathThink();
    assert(player.pev->deadflag==DEAD_RESPAWNABLE && player.m_fDeadTime==100);
    assert(player.GetRespawnTime()==108);
    globals.time=107.99f; player.PlayerDeathThink(); assert(spawnCalls==before);
    globals.time=108; rules.canRespawn=false;
    player.PlayerDeathThink(); assert(spawnCalls==before && player.pev->button==IN_ATTACK);
    rules.canRespawn=true; player.PlayerDeathThink();
    assert(spawnCalls==++before && player.m_flRespawnDelayTime==0 && player.m_fDeadTime==0);
    globals.time=120; player.pev->deadflag=DEAD_DEAD; player.pev->modelindex=0;
    player.pev->button=0; forcerespawn.value=1;
    player.PlayerDeathThink(); assert(player.m_fDeadTime==120);
    globals.time=125.99f; player.PlayerDeathThink(); assert(spawnCalls==before);
    globals.time=126; player.PlayerDeathThink(); assert(spawnCalls==++before);
    player.m_fDeadTime=200; player.m_flRespawnDelayTime=-10;
    assert(player.GetRespawnTime()==206);
    respawndelay.value=0.09f; assert(player.GetRespawnTime()==200);
    respawndelay.value=0.1f; assert(player.GetRespawnTime()>200);
    respawndelay.value=-1; assert(player.GetRespawnTime()==200);
    respawndelay.value=INFINITY; assert(player.GetRespawnTime()==200);
    respawndelay.value=NAN; player.m_flRespawnDelayTime=NAN;
    assert(player.GetRespawnTime()==200);
    respawndelay.value=FLT_MAX; player.m_flRespawnDelayTime=FLT_MAX;
    assert(player.GetRespawnTime()>FLT_MAX && isfinite(player.GetRespawnTime()));
    player.m_flRespawnDelayTime=-1;
    player.Killed(target.pev,GIB_NEVER); assert(player.m_flRespawnDelayTime==0);
    globals.coop=0; globals.deathmatch=1; player.m_fDeadTime=300;
    assert(player.GetRespawnTime()==300);
    player.pev->deadflag=DEAD_DEAD; player.pev->modelindex=0; player.pev->button=IN_ATTACK;
    globals.time=301; player.PlayerDeathThink(); assert(player.pev->deadflag==DEAD_DEAD);
    player.pev->button=0; player.PlayerDeathThink();
    assert(player.pev->deadflag==DEAD_RESPAWNABLE && player.m_fDeadTime==301);
    globals.time=306; player.PlayerDeathThink(); assert(spawnCalls==before);
    globals.time=306.01f; player.PlayerDeathThink(); assert(spawnCalls==++before);
    globals.coop=1; forcerespawn.value=0; respawndelay.value=6;
    globals.time=400; player.Killed(target.pev,GIB_NEVER);
    assert(player.m_flTimeOfLastDeath==400 && !player.m_fRespawnReadyMessage);
    player.pev->modelindex=0; player.pev->button=0;
    player.PlayerDeathThink(); assert(player.m_fDeadTime==400);
    int messages=respawnMessages;
    player.PlayerDeathThink();
    assert(respawnMessages==messages+1 && lastRespawnRecipient==player.pev);
    assert(!strcmp(lastRespawnMessage,"Respawn allowed in 6 seconds"));
    for(int repeat=0;repeat<200;repeat++) player.PlayerDeathThink();
    assert(respawnMessages==messages+1);
    globals.time=400.99f; player.PlayerDeathThink(); assert(respawnMessages==messages+1);
    globals.time=401; player.PlayerDeathThink(); assert(respawnMessages==messages+2);
    assert(!strcmp(lastRespawnMessage,"Respawn allowed in 5 seconds"));
    globals.time=405; player.PlayerDeathThink(); assert(respawnMessages==messages+3);
    assert(!strcmp(lastRespawnMessage,"Respawn allowed in 1 second"));
    globals.time=406; rules.canRespawn=false;
    player.PlayerDeathThink(); assert(respawnMessages==messages+3);
    rules.canRespawn=true; rules.spawnTime=407;
    player.PlayerDeathThink(); assert(respawnMessages==messages+3);
    globals.time=407; player.PlayerDeathThink(); assert(respawnMessages==messages+4);
    assert(!strcmp(lastRespawnMessage,"You can respawn now!"));
    for(int repeat=0;repeat<100;repeat++) player.PlayerDeathThink();
    assert(respawnMessages==messages+4 && spawnCalls==before);
    respawndelay.value=10;
    player.PlayerDeathThink(); assert(respawnMessages==messages+5 && !player.m_fRespawnReadyMessage);
    assert(!strcmp(lastRespawnMessage,"Respawn allowed in 3 seconds"));
    globals.time=410; player.PlayerDeathThink(); assert(respawnMessages==messages+6);
    assert(player.m_fRespawnReadyMessage);
    player.pev->button=IN_ATTACK; player.PlayerDeathThink();
    assert(spawnCalls==++before && !player.m_fRespawnReadyMessage && player.m_flNextRespawnMessage==0);
    messages=respawnMessages; player.pev->iuser1=4;
    player.UpdateRespawnMessage(500); assert(respawnMessages==messages);
    player.pev->iuser1=0; globals.coop=0;
    player.UpdateRespawnMessage(500); assert(respawnMessages==messages);
    globals.coop=1; player.UpdateRespawnMessage((double)FLT_MAX*2);
    assert(respawnMessages==messages+1 && strlen(lastRespawnMessage)<96);
    globals.time=500; player.Killed(target.pev,GIB_NEVER);
    player.pev->button=0; player.m_fSequenceFinished=false;
    for(int repeat=0;repeat<300;repeat++) player.PlayerDeathThink();
    assert(player.pev->deadflag==DEAD_DYING && player.m_flRespawnTimer==0);
    globals.time=503.99f; player.PlayerDeathThink();
    assert(player.pev->deadflag==DEAD_DYING && player.m_flRespawnTimer<4);
    globals.time=504; player.PlayerDeathThink();
    assert(player.pev->deadflag==DEAD_RESPAWNABLE && player.m_fDeadTime==504);
    player.pev->deadflag=DEAD_DYING; globals.time=499;
    player.PlayerDeathThink(); assert(player.m_flRespawnTimer==0);
    assert(spawnCalls==views);
    {
        CBasePlayer configured;
        spawnHook=[](CBasePlayer *current){current->pev->max_health=250;};
        configured.Spawn();assert(configured.m_iMaxHealth==250);
        spawnHook=nullptr;
    }
    for(int invalid=0;invalid<8;invalid++) {
        CBasePlayer *transient=new CBasePlayer;
        CBasePlayer *replacement=nullptr;
        int oldViews=views;
        spawnHook=[&](CBasePlayer *current) {
            if(invalid==0) { delete transient; transient=nullptr; }
            if(invalid==1) current->entity.serialnumber++;
            if(invalid==2) current->entity.free=true;
            if(invalid==3) current->entity.pvPrivateData=nullptr;
            if(invalid==4) current->pev->flags|=FL_KILLME;
            if(invalid==5) current->entity.pvPrivateData=&target;
            if(invalid==6) {
                edict_t *slot=current->edict(); delete transient; transient=nullptr;
                slot->v=entvars_t{}; replacement=new CBasePlayer(slot);
            }
            if(invalid==7) current->pev->flags|=FL_FROZEN;
        };
        transient->Spawn();
        assert(views==oldViews+(invalid==7 ? 1 : 0));
        if(invalid==7) assert(viewTarget==transient->edict());
        if(replacement) assert(replacement->entity.pvPrivateData==replacement && !replacement->entity.free);
        spawnHook=nullptr;
        delete transient; delete replacement;
    }
    puts("Spawn/death/control: real lifecycle, callback deletion/reuse guards and valid camera return passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "spawn.cpp"
            executable = Path(directory) / "spawn"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-parameter", "-fsanitize=undefined,address",
                            str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
