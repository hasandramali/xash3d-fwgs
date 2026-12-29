#include <cassert>
#include <cstring>
#include "prediction_reset.h"
#define DLLEXPORT
#define MAX_WEAPONS 64
#define MAX_AMMO_SLOTS 32
#define BOOL int
#define TRUE 1
#define FALSE 0
#define Q_min(first,second) ((first)<(second)?(first):(second))
enum { GLOCK_MAX_CLIP=17,GLOCK_RELOAD=5,GLOCK_RELOAD_NOT_EMPTY=6 };
float UTIL_WeaponTimeBase() { return 0; }
float UTIL_SharedRandomFloat(unsigned,float,float) { return 12; }
int lastAnim=-1;
struct entvars_t { int state; };
struct ItemInfo { int iId,iMaxClip; };
struct CBaseEntity {
    entvars_t *pev=nullptr;
    virtual void Precache() {}
    virtual void Spawn() {}
};
struct CBasePlayer: CBaseEntity {
    CBaseEntity *m_pActiveItem=nullptr;
    int ammo[32]={};
    int m_rgAmmo[32]={};
    float m_flNextAttack=0;
    unsigned random_seed=0;
};
struct CBasePlayerItem: CBaseEntity { static ItemInfo ItemInfoArray[64]; };
ItemInfo CBasePlayerItem::ItemInfoArray[64];
int precaches=0;
struct CBasePlayerWeapon: CBasePlayerItem {
    CBasePlayer *m_pPlayer=nullptr;
    int m_iId=0,m_fInReload=0,pending=0,loaded=1;
    float timer=0;
    int m_iClip=0,m_iPrimaryAmmoType=0;
    float m_flTimeWeaponIdle=0;
    virtual int GetItemInfo(ItemInfo *info) { info->iId=m_iId;return 1; }
    void Precache() { precaches++; }
    BOOL DefaultReload(int,int,float,int=0);
    BOOL UseDecrement() { return TRUE; }
    void SendWeaponAnim(int animation,int,int) { lastAnim=animation; }
};
using CSvenWeapon=CBasePlayerWeapon;
#define WEAPON(type,name,id) struct type:CBasePlayerWeapon { type(){m_iId=id;} } name
struct CGlock:CBasePlayerWeapon { CGlock(){m_iId=2;} void Reload(); } g_Glock;
WEAPON(CCrowbar,g_Crowbar,1);
WEAPON(CPython,g_Python,3);
WEAPON(CMP5,g_Mp5,4);
WEAPON(CCrossbow,g_Crossbow,6);
WEAPON(CShotgun,g_Shotgun,7);
WEAPON(CRpg,g_Rpg,8);
WEAPON(CGauss,g_Gauss,9);
WEAPON(CEgon,g_Egon,10);
WEAPON(CHgun,g_HGun,11);
WEAPON(CHandGrenade,g_HandGren,12);
WEAPON(CSatchel,g_Satchel,14);
WEAPON(CTripmine,g_Tripmine,13);
WEAPON(CSqueak,g_Snark,15);
WEAPON(CSvenEagle,g_Eagle,17);
WEAPON(CSvenM249,g_M249,23);
WEAPON(CSvenSniper,g_Sniper,24);
struct CSvenM16:CBasePlayerWeapon { CSvenM16(){m_iId=25;pending=8;loaded=0;} } g_M16;
WEAPON(CSvenUzi,g_Uzi,26);
WEAPON(CSvenMinigun,g_Minigun,21);
WEAPON(CSvenSporeLauncher,g_Spore,22);
WEAPON(CSvenShockRifle,g_Shock,28);
WEAPON(CSvenDisplacer,g_Displacer,29);
CBasePlayerWeapon *const g_SvenWeapons[]={
    &g_Uzi,&g_Minigun,&g_Sniper,&g_M249,&g_M16,&g_Spore,&g_Eagle,&g_Shock,&g_Displacer
};
static entvars_t ev[MAX_WEAPONS];
static CBasePlayerWeapon *g_pWpns[MAX_WEAPONS];
static CBasePlayer player;
static int num_ents=0,s_bEventsBound=0,s_bPredictionReset=1,s_iLastWeaponHealth;
static float s_flSvenCommandEnd=0,g_flApplyVel=0;
static int g_bSvenLocalWeapons=0,g_irunninggausspred=0,previousorigin=0;
const int g_vecZero=0;
struct GlobalVars { float time; } Globals,*gpGlobals;
void stub_PrecacheModel() {}
void stub_PrecacheSound() {}
void stub_PrecacheEvent() {}
void stub_NameForFunction() {}
void stub_SetModel() {}
void HUD_SetMaxSpeed() {}
void HUD_PlaybackEvent() {}
void AlertMessage() {}
float ClientTime() { return 100; }
struct Engine {
    void (*pfnPrecacheModel)();
    void (*pfnPrecacheSound)();
    void (*pfnPrecacheEvent)();
    void (*pfnNameForFunction)();
    void (*pfnSetModel)();
    void (*pfnSetClientMaxspeed)();
    void (*pfnPlaybackEvent)();
    void (*pfnAlertMessage)();
    void (*pfnRandomFloat)();
    void (*pfnRandomLong)();
    float (*GetClientTime)()=ClientTime;
} g_engfuncs,gEngfuncs;
int animationResets=0;
void HUD_ResetWeaponAnimation() { animationResets++; }
int resourceResets=0;
void HUD_ResetWeaponResources() { resourceResets++; }
void SvenWeapons_Prepare(CBasePlayer *owner);
ACTUAL_METHODS
int main() {
    HUD_InitClientWeapons();
    assert(num_ents==24&&gpGlobals==&Globals);
    auto *glockAddress=&g_Glock;
    auto *m16Address=&g_M16;
    auto *playerAddress=&player;
    for(int session=0;session<20;session++) {
        g_bSvenLocalWeapons=1;
        player.m_pActiveItem=&g_Glock;player.ammo[0]=300;
        g_Glock.m_fInReload=1;g_Glock.timer=999;
        g_M16.pending=7;g_M16.loaded=1;g_M16.timer=999;
        s_iLastWeaponHealth=100;s_flSvenCommandEnd=1000;
        g_flApplyVel=100;g_irunninggausspred=1;previousorigin=7;
        int bound=num_ents,oldPrecache=precaches;
        HUD_ClientWeaponsVidInit();
        assert(!s_bPredictionReset&&g_bSvenLocalWeapons);
        HUD_InitClientWeapons();
        assert(num_ents==bound&&precaches>oldPrecache);
        assert(g_Glock.m_fInReload==1&&g_M16.pending==7&&g_M16.loaded==1);
        HUD_ResetWeaponPrediction();
        assert(s_bPredictionReset&&!g_bSvenLocalWeapons&&player.m_pActiveItem==nullptr);
        g_bSvenLocalWeapons=1;
        HUD_InitClientWeapons();
        assert(!s_bPredictionReset&&g_bSvenLocalWeapons&&num_ents==24);
        assert(&g_Glock==glockAddress && &g_M16==m16Address && &player==playerAddress);
        assert(!g_Glock.m_fInReload&&g_Glock.timer==0);
        assert(g_M16.pending==8&&g_M16.loaded==0&&g_M16.timer==0);
        assert(player.ammo[0]==0&&player.m_pActiveItem==nullptr);
        assert(s_iLastWeaponHealth==0&&s_flSvenCommandEnd==0);
        assert(g_flApplyVel==0&&!g_irunninggausspred&&!previousorigin);
        for(auto *weapon:g_pWpns)if(weapon)assert(weapon->m_pPlayer==&player);
        g_Glock.m_iClip=16;player.m_rgAmmo[0]=10;lastAnim=-1;
        g_Glock.Reload();
        assert(lastAnim==GLOCK_RELOAD_NOT_EMPTY&&g_Glock.m_fInReload);
        assert(player.m_flNextAttack==1.5f&&g_Glock.m_flTimeWeaponIdle==12);
        oldPrecache=precaches;HUD_InitClientWeapons();
        assert(precaches==oldPrecache&&num_ents==24);
    }
    assert(animationResets==20);
    assert(resourceResets==20);
}
