import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class ClientDataLifecycle(unittest.TestCase):
    def test_reference_and_restore_contract(self):
        data = json.loads(SNAPSHOT.read_text())["wire_writers"]
        windows = "\n".join(data["UpdateClientData"]["instructions"])
        linux = "\n".join(data["UpdateClientDataLinux"]["instructions"])
        for listing in (windows, linux):
            for offset in ("0x18c(", "0x190(", "0x194(", "0x1a8("):
                self.assertIn(offset, listing)
        original = "\n".join(data["ObserverFOVReset"]["instructions"])
        self.assertIn("$0x0, 0x870(%eax)", original)
        player = (SOURCE / "dlls/player.cpp").read_text()
        restore = function(player, "int CBasePlayer::Restore(")
        self.assertLess(restore.index("if( !status )"), restore.index("RenewItems();"))
        reset = function(player, "void CBasePlayer::ResetClientHUD(")
        self.assertIn("m_iObserverWeapon = -1;", reset)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for clientdata fixture")
    def test_actual_clientdata_observer_and_restore_refresh(self):
        client = (SOURCE / "dlls/client.cpp").read_text()
        observer = (SOURCE / "dlls/observer.cpp").read_text()
        player = (SOURCE / "dlls/player.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <stddef.h>
#include <stdio.h>
#include <string.h>
struct Vector { float x,y,z; };
using vec3_t=Vector;
using byte=unsigned char;
using qboolean=int;
struct color24 { byte r,g,b; };
#include "entity_state.h"
static_assert(offsetof(clientdata_t,iuser1)==0x18c,"iuser1 reference ABI");
static_assert(offsetof(clientdata_t,iuser3)==0x194,"observer weapon ABI");
static_assert(offsetof(clientdata_t,fuser4)==0x1a8,"fuser4 reference ABI");
#define MAX_AMMO_SLOTS 32
#define OBS_IN_EYE 4
#define OBS_ROAMING 3
#define DEAD_DEAD 2
#define EF_NODRAW 128
#define FALSE 0
#define TRUE 1
#define WEAPON_RPG 8
#define MSG_ONE 1
#define STRING(value) (value)
#define MODEL_INDEX(value) (value)
struct CBaseEntity;
struct entvars_t {
    CBaseEntity *instance=nullptr;
    int flags=0, viewmodel=0, waterlevel=0, watertype=0, weapons=0;
    Vector origin={}, velocity={}, view_ofs={}, punchangle={};
    int bInDuck=0, flTimeStepSound=0, flDuckTime=0, flSwimTime=0, teleport_time=0;
    float health=100, maxspeed=270, fov=0, fuser4=0;
    int weaponanim=0, pushmsec=0, iuser1=0, iuser2=0, effects=0, deadflag=0;
};
struct edict_s { entvars_t v; void *pvPrivateData=nullptr; int index=1; };
using edict_t=edict_s;
struct CBaseEntity {
    edict_t entity;
    entvars_t *pev=&entity.v;
    CBaseEntity() { entity.pvPrivateData=this; pev->instance=this; }
    virtual ~CBaseEntity() {}
    virtual bool IsPlayer() const { return false; }
    edict_t *edict() { return &entity; }
    static CBaseEntity *Instance(entvars_t *variables) { return variables->instance; }
};
struct ItemInfo { int iId; };
struct CBasePlayerWeapon {
    int m_iId=17, m_iPrimaryAmmoType=3, m_iSecondaryAmmoType=-1;
    bool predict=true;
    virtual ~CBasePlayerWeapon() {}
    CBasePlayerWeapon *GetWeaponPtr() { return this; }
    bool UseDecrement() { return predict; }
    void GetItemInfo(ItemInfo *info) { info->iId=m_iId; }
};
struct CRpg : CBasePlayerWeapon { int m_fSpotActive=1, m_cActiveRockets=2; };
struct CBasePlayer : CBaseEntity {
    bool IsPlayer() const override { return true; }
    CBaseEntity *m_hObserverTarget=nullptr;
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    int m_iFOV=0, m_iClientFOV=0, m_iObserverWeapon=0;
    float m_flNextAttack=0.5f, m_flNextAmmoBurn=0.6f, m_flAmmoStartCharge=0.7f;
    int ammo_9mm=1, ammo_357=2, ammo_argrens=3, ammo_bolts=4, ammo_buckshot=5;
    int ammo_rockets=6, ammo_uranium=7, ammo_hornets=8, m_rgAmmo[MAX_AMMO_SLOTS]={};
    bool m_fKnownItem=true, m_fInitHUD=false;
    bool m_fRespawnReadyMessage=true;
    double m_flNextRespawnMessage=123;
    int m_iObserverLastMode=0;
    float m_fDeadTime=0;
    int IsObserver() { return pev->iuser1; }
    void Observer_FindNextPlayer(bool reverse);
    void Observer_CheckTarget();
    void Observer_SetMode(int mode) { pev->iuser1=mode; pev->iuser2=0; m_iObserverLastMode=mode; }
    void Observer_CheckProperties();
    void RenewItems();
};
static edict_t *expectedPhysics;
static const char *physics="\\hl\\1";
static const char *GetPhysics(const edict_t *entity) { assert(entity==expectedPhysics); return physics; }
#define ENGINE_GETPHYSINFO(entity) GetPhysics(entity)
static size_t FixtureCopy(char *destination,const char *source,size_t size) {
    size_t length=strlen(source);
    if(size) { size_t copied=length<size-1 ? length:size-1; memcpy(destination,source,copied); destination[copied]=0; }
    return length;
}
#define strlcpy FixtureCopy
static CBaseEntity *players[4];
static int lookups;
static struct { int maxClients=3; float time=10; } globals;
static auto gpGlobals=&globals;
static int gmsgSetFOV=1, messages, fovMessages, weaponMessages, lastFov, lastWeapon;
static CBaseEntity *UTIL_PlayerByIndex(int index) { lookups++; return index>0 && index<4 ? players[index]:nullptr; }
static void UTIL_SetOrigin(entvars_t *variables,Vector origin) { variables->origin=origin; }
#define ENTINDEX(entity) ((entity)->index)
#define MESSAGE_BEGIN(destination,identifier,origin,recipient) (++messages,++fovMessages)
#define WRITE_BYTE(value) (lastFov=(value))
#define MESSAGE_END() ((void)0)
static void UTIL_SendCurrentWeapon(entvars_t *,int state,int identifier,int clip,int secondary) {
    assert(state==1 && clip==0 && secondary==0); messages++; weaponMessages++; lastWeapon=identifier;
}
'''
        fixture += "\n".join([
            function(client, "void UpdateClientData( const struct edict_s *ent,"),
            function(observer, "void CBasePlayer::Observer_CheckProperties("),
            function(observer, "void CBasePlayer::Observer_FindNextPlayer("),
            function(observer, "void CBasePlayer::Observer_CheckTarget("),
            function(player, "void CBasePlayer::RenewItems("),
        ])
        fixture += r'''
int main() {
    CBasePlayer observer,target;
    CBaseEntity npc;
    CBasePlayerWeapon gun;
    clientdata_t data={};
    observer.entity.index=1; target.entity.index=2;
    players[1]=&observer; players[2]=&target;
    expectedPhysics=observer.edict();
    observer.m_pActiveItem=&gun; observer.m_rgAmmo[3]=10000;
    observer.pev->origin={1,2,3}; observer.pev->flags=16; observer.pev->weapons=32;
    observer.pev->fuser4=2.5f; observer.pev->fov=45;
    data.health=88; UpdateClientData(nullptr,1,&data); assert(data.health==88);
    edict_t empty; UpdateClientData(&empty,1,&data); assert(data.health==88);
    data={}; UpdateClientData(observer.edict(),0,&data);
    assert(data.health==100 && data.origin.z==3 && data.flags==16 && data.weapons==32);
    assert(data.fuser4==2.5f && data.fov==45 && data.iuser3==0 && data.m_iId==0);
    assert(!strcmp(data.physinfo,physics));
#if CLIENT_WEAPONS
    data={}; UpdateClientData(observer.edict(),1,&data);
    assert(data.m_iId==17 && data.vuser4.y==10000 && data.vuser4.z==0);
    gun.m_iPrimaryAmmoType=-1; gun.m_iSecondaryAmmoType=MAX_AMMO_SLOTS;
    data={}; UpdateClientData(observer.edict(),1,&data); assert(data.vuser4.y==0 && data.vuser4.z==0);
    gun.m_iPrimaryAmmoType=MAX_AMMO_SLOTS; gun.m_iSecondaryAmmoType=31;
    observer.m_rgAmmo[31]=765;
    data={}; UpdateClientData(observer.edict(),1,&data); assert(data.vuser4.y==0 && data.vuser4.z==765);
    gun.predict=false; data={}; UpdateClientData(observer.edict(),1,&data); assert(data.m_iId==0);
    gun.predict=true;
#endif
    observer.pev->iuser1=OBS_IN_EYE; observer.pev->iuser2=2; observer.m_hObserverTarget=&target;
    target.pev->health=55; target.pev->fuser4=3.5f; target.pev->iuser1=99;
    target.pev->iuser2=3; target.pev->fov=20; target.m_pActiveItem=&gun;
    data={}; UpdateClientData(observer.edict(),0,&data);
    assert(data.iuser1==OBS_IN_EYE && data.iuser2==2 && data.iuser3==17);
    assert(data.health==55 && data.fov==20 && data.fuser4==3.5f && data.m_iId==0);
    target.m_pActiveItem=nullptr; data={}; UpdateClientData(observer.edict(),0,&data); assert(data.iuser3==0);
    observer.m_hObserverTarget=&npc; npc.pev->health=1200;
    data={}; UpdateClientData(observer.edict(),1,&data);
    assert(data.health==1200 && data.iuser1==OBS_IN_EYE && data.iuser3==0 && data.m_iId==0);
    observer.m_hObserverTarget=nullptr; data={}; UpdateClientData(observer.edict(),0,&data);
    assert(data.health==100 && data.iuser1==OBS_IN_EYE && data.iuser3==0);
    char longPhysics[1024]; memset(longPhysics,'a',sizeof(longPhysics)); longPhysics[1023]=0; physics=longPhysics;
    data={}; UpdateClientData(observer.edict(),0,&data);
    assert(strlen(data.physinfo)==sizeof(data.physinfo)-1);
    physics=nullptr; data={}; UpdateClientData(observer.edict(),0,&data); assert(!data.physinfo[0]);
    target.m_pActiveItem=&gun; target.m_iFOV=20; observer.m_hObserverTarget=&target;
    observer.m_iObserverWeapon=-1;
    observer.Observer_CheckProperties();
    assert(messages==2 && lastFov==20 && lastWeapon==17 && observer.m_iClientFOV==20);
    observer.Observer_CheckProperties(); assert(messages==2);
    observer.m_iObserverWeapon=-1; observer.Observer_CheckProperties(); assert(messages==4);
    observer.pev->iuser1=3; observer.Observer_CheckProperties();
    assert(observer.m_iFOV==0 && lastWeapon==0 && messages==5);
    observer.Observer_CheckProperties(); assert(messages==5);
    observer.RenewItems(); assert(observer.m_fInitHUD && !observer.m_fKnownItem);
    assert(!observer.m_fRespawnReadyMessage && observer.m_flNextRespawnMessage==0);
    assert(observer.m_rgAmmo[3]==10000 && observer.m_pActiveItem==&gun);
    target.pev->iuser1=0;
    observer.pev->iuser1=OBS_IN_EYE;
    observer.m_hObserverTarget=nullptr;
    observer.Observer_FindNextPlayer(false);
    assert(observer.m_hObserverTarget==&target && observer.pev->iuser2==2);
    observer.Observer_FindNextPlayer(true);
    assert(observer.m_hObserverTarget==&target);
    target.pev->effects=EF_NODRAW;
    observer.Observer_CheckTarget();
    assert(observer.m_hObserverTarget==nullptr && observer.pev->iuser2==0);
    observer.Observer_CheckTarget();
    assert(observer.pev->iuser1==OBS_ROAMING && observer.m_iObserverLastMode==OBS_IN_EYE);
    npc.entity.index=100; observer.m_hObserverTarget=&npc;
    lookups=0; observer.Observer_FindNextPlayer(false);
    assert(observer.m_hObserverTarget==nullptr && lookups==3);
    players[3]=&npc; lookups=0; observer.Observer_FindNextPlayer(true);
    assert(observer.m_hObserverTarget==nullptr && lookups==3);
    observer.pev->iuser1=OBS_IN_EYE; npc.entity.index=3; observer.m_hObserverTarget=&npc;
    observer.Observer_CheckProperties();
    observer.Observer_CheckTarget(); assert(observer.m_hObserverTarget==nullptr);
    target.pev->effects=0; target.pev->iuser1=OBS_ROAMING;
    observer.Observer_FindNextPlayer(false); assert(observer.m_hObserverTarget==nullptr);
    target.pev->iuser1=0; observer.pev->iuser1=OBS_ROAMING;
    observer.Observer_FindNextPlayer(false);
    assert(observer.m_hObserverTarget==&target && observer.pev->iuser2==0);
    gpGlobals->maxClients=0; observer.pev->iuser2=99;
    observer.Observer_FindNextPlayer(false); assert(!observer.m_hObserverTarget && !observer.pev->iuser2);
    puts("Clientdata: observer routing, default FOV, bounded physinfo, ammo index guards and restore refresh passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "clientdata.cpp"
            source.write_text(fixture)
            for prediction in (0, 1):
                executable = Path(directory) / f"clientdata-{prediction}"
                subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                                "-Wno-unused-variable", "-Wno-unused-parameter", "-Wno-unused-private-field",
                                "-fsanitize=undefined,address", f"-DCLIENT_WEAPONS={prediction}",
                                "-I", str(SOURCE / "common"), "-I", str(SOURCE / "pm_shared"),
                                str(source), "-o", str(executable)], check=True)
                subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
