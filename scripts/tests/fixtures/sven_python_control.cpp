#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <initializer_list>
#include <string>
#include <vector>
#define Q_min(left,right) ((left)<(right)?(left):(right))
#define ENT(entity) (entity)
#define RANDOM_FLOAT(low,high) (low)
#define EMIT_SOUND(...) (++sounds)
#define MAKE_STRING(value) (value)
#define SET_MODEL(entity,model) (worldModel=(model))
#define PRECACHE_MODEL(model) models.push_back(model)
#define PRECACHE_SOUND(sample) samples.push_back(sample)
#define PRECACHE_EVENT(type,path) PrecacheEvent(path)
#define PLAYBACK_EVENT_FULL(...) Playback(__VA_ARGS__)
#define MAX_AMMO_SLOTS 2
typedef int BOOL;
enum { FALSE=0, TRUE=1, PYTHON_MAX_CLIP=6, PYTHON_DRAW=5, PYTHON_HOLSTER=4,
       PYTHON_RELOAD=3, PYTHON_IDLE1=0, PYTHON_IDLE2=6, PYTHON_IDLE3=7,
       PYTHON_FIDGET=1, CHAN_WEAPON=1, WEAPON_PYTHON=3, PYTHON_DEFAULT_GIVE=6,
       PLAYER_RELOAD=6, ACT_RELOAD=32 };
std::string worldModel;
std::vector<std::string> models, samples, events;
unsigned short PrecacheEvent(const char *path) { events.push_back(path); return events.size(); }
struct cvar_t { float value=0; } classic;
cvar_t *classicPointer=&classic;
cvar_t *CVAR_GET_POINTER(const char *name) { assert(std::string(name)=="mp_classic_mode"); return classicPointer; }
struct Vector {} g_vecZero;
const float AUTOAIM_10DEGREES=0.173648f;
struct Vars { float fov=0, dmg=0; int body=0, viewmodel=99; const char *classname; };
struct Globals { float time; } globals, *gpGlobals=&globals;
int sounds=0, predictedSounds=0, idleRandomCalls=0;
float idleRoll=0;
bool multiplayer=true;
int g_bSvenLocalWeapons=0;
float UTIL_WeaponTimeBase() { return CLIENT_WEAPONS ? 0 : globals.time; }
float UTIL_SharedRandomFloat(int, float low, float high) {
    if(low==0 && high==1) { ++idleRandomCalls; return idleRoll; }
    return low;
}
bool bIsMultiplayer() { return multiplayer; }
struct CBasePlayer {
    Vars vars, *pev=&vars;
    int m_iFOV=0, random_seed=0, m_rgAmmo[2]={0,36};
    float m_flNextAttack=0;
    void *m_pActiveItem=nullptr;
    int m_Activity=0, reloadPoses=0;
    bool m_fSequenceFinished=false;
    void SetAnimation(int pose) { assert(pose==PLAYER_RELOAD); ++reloadPoses; m_Activity=ACT_RELOAD; }
    CBasePlayer *edict() { return this; }
    void GetAutoaimVector(float) {}
};
int reloadEvents=0;
void Playback(int flags,CBasePlayer *player,unsigned short event,float delay,Vector,Vector,
              float sound,float volume,int kind,int channel,int first,int second) {
    assert(flags==0 && player && event>0 && events[event-1]=="events/clcheck.sc");
    assert(delay==1.5f && sound==4 && volume>=0.8f && volume<=0.9f);
    assert(kind==2 && channel==CHAN_WEAPON && first==0 && second==0);
    ++reloadEvents;
}
#if CLIENT_DLL
void SvenPredictedSound(CBasePlayer *,int,float,int,float) { ++predictedSounds; }
#else
#define SvenPredictedSound(...)
#endif
class CBasePlayerWeapon {
public:
    Vars vars, *pev=&vars;
    CBasePlayer *m_pPlayer;
    float m_flTimeWeaponIdle=0;
    int m_iPrimaryAmmoType=1, m_iClip=1, m_fInReload=0;
    int m_iId=0, m_iDefaultAmmo=0;
    int animations=0, lastAnim=-1, lastBody=-1, lastSkip=-1;
    std::string viewModel, playerModel;
    bool UseDecrement() { return CLIENT_WEAPONS; }
    void SendWeaponAnim(int anim, int skip=0, int body=0) {
        ++animations; lastAnim=anim; lastBody=body; lastSkip=skip;
    }
    BOOL DefaultDeploy(const char *view,const char *player,int anim,const char *,int,int body) {
        viewModel=view; playerModel=player;
        SendWeaponAnim(anim,0,body); return TRUE;
    }
    BOOL DefaultReload(int,int,float,int);
    BOOL StartReload(int,int,float,int,int,int);
    void ResetEmptySound() {}
};
class CPython : public CBasePlayerWeapon {
public:
    BOOL m_fInZoom=FALSE;
    float m_flDamageOverride=0;
    float m_flSoundDelay=0, m_flNextSecondaryAttack=0;
    void Spawn();
    unsigned short m_usFirePython=0, m_usClCheck=0;
    void Precache();
    void FallInit() {}
    BOOL Deploy();
    void Holster(int=0), SecondaryAttack(), Reload(), WeaponIdle();
};
ACTUAL_METHODS
bool Near(float left,float right) { return std::fabs(left-right)<0.001f; }
int main(int argc, char **argv) {
    globals.time=1000;
    CBasePlayer player;
    CPython weapon; weapon.m_pPlayer=&player;
    player.m_pActiveItem=&weapon;
    if(argc==3) {
        globals.time=std::strtof(argv[1],nullptr);
        idleRoll=std::strtof(argv[2],nullptr);
        weapon.m_flTimeWeaponIdle=-1;
        weapon.WeaponIdle();
        std::printf("%d %a %d %d\n",weapon.lastAnim,(double)weapon.m_flTimeWeaponIdle,weapon.lastSkip,weapon.lastBody);
        return 0;
    }
#if !CLIENT_DLL
    for(float value : {0.0f,1.0f,2.0f}) {
        classic.value=value;
        weapon.Spawn();
        assert(worldModel==(value==1 ? "models/hlclassic/w_357.mdl" : "models/w_357.mdl"));
        weapon.Deploy();
        assert(weapon.viewModel==(value==1 ? "models/hlclassic/v_357.mdl" : "models/v_357.mdl"));
        assert(weapon.playerModel==(value==1 ? "models/hlclassic/p_357.mdl" : "models/p_357.mdl"));
        assert(weapon.lastBody==0);
    }
    classicPointer=nullptr;
    weapon.Spawn(); weapon.Deploy();
    assert(worldModel=="models/w_357.mdl" && weapon.viewModel=="models/v_357.mdl");
    classicPointer=&classic; classic.value=0;
    for(const char *model : {"models/hlclassic/v_357.mdl","models/hlclassic/p_357.mdl","models/hlclassic/w_357.mdl"}) {
        bool found=false; for(const auto &entry:models) found|=entry==model; assert(found);
    }
    weapon.m_fInZoom=TRUE; weapon.m_flSoundDelay=999; weapon.pev->body=1;
    weapon.Spawn();
    assert(!weapon.m_fInZoom && weapon.m_flSoundDelay==0 && weapon.pev->body==0);
    assert(weapon.m_iId==WEAPON_PYTHON && weapon.m_iDefaultAmmo==PYTHON_DEFAULT_GIVE);
    weapon.pev->dmg=37.75f; weapon.Spawn();
    weapon.pev->dmg=999;
    assert(weapon.m_flDamageOverride==37.75f);
    weapon.pev->dmg=0; weapon.Spawn();
    assert(weapon.m_flDamageOverride==0);
#endif
    for (int fov : {0,40,75,80,100}) {
        player.pev->fov=player.m_iFOV=fov;
        g_bSvenLocalWeapons=1;
        weapon.SecondaryAttack();
        assert(player.pev->fov==fov && player.m_iFOV==fov && !weapon.m_fInZoom);
        assert(Near(weapon.m_flNextSecondaryAttack,UTIL_WeaponTimeBase()+0.6f));
    }
    player.pev->fov=player.m_iFOV=80;
    g_bSvenLocalWeapons=0;
    weapon.Deploy();
    assert(weapon.lastAnim==PYTHON_DRAW);
#if CLIENT_DLL
    assert(weapon.pev->body==1 && weapon.lastBody==1);
    player.pev->fov=player.m_iFOV=0;
    weapon.SecondaryAttack(); assert(player.m_iFOV==40 && weapon.m_fInZoom);
    weapon.SecondaryAttack(); assert(player.m_iFOV==0 && !weapon.m_fInZoom);
#else
    assert(weapon.pev->body==0 && weapon.lastBody==0);
#endif
    weapon.Reload();
    assert(weapon.m_fInReload && weapon.lastAnim==PYTHON_RELOAD);
    assert(Near(player.m_flNextAttack,UTIL_WeaponTimeBase()+(CLIENT_DLL ? 2 : 2.5f)));
    assert(weapon.m_iClip==1 && player.m_rgAmmo[1]==36);
#if !CLIENT_DLL
    assert(player.pev->fov==80 && player.m_iFOV==80);
    assert(weapon.m_flSoundDelay==0 && reloadEvents==1 && player.reloadPoses==1);
    assert(predictedSounds==0);
    int beforeReload=weapon.animations;
    float deadline=player.m_flNextAttack;
    weapon.Reload(); weapon.Reload();
    assert(reloadEvents==1 && player.reloadPoses==1 && weapon.animations==beforeReload);
    assert(player.m_flNextAttack==deadline);
#endif
    int animations=weapon.animations;
    weapon.m_flSoundDelay=2000;
    weapon.m_fInReload=TRUE;
    weapon.Holster();
    assert(!weapon.m_fInReload && Near(player.m_flNextAttack,UTIL_WeaponTimeBase()+1));
#if !CLIENT_DLL
    assert(weapon.animations==animations && weapon.m_flSoundDelay==0);
    assert(player.m_fSequenceFinished && player.pev->viewmodel==0);
    assert(player.pev->fov==80 && player.m_iFOV==80);
    globals.time=3000; weapon.WeaponIdle(); assert(sounds==0 && weapon.lastBody==0);
#else
    assert(weapon.animations==animations+1 && weapon.lastAnim==PYTHON_HOLSTER);
#endif
    weapon.m_flSoundDelay=0; weapon.m_fInReload=FALSE;
    player.m_rgAmmo[1]=0;
    animations=weapon.animations;
    weapon.Reload(); assert(!weapon.m_fInReload && weapon.m_flSoundDelay==0 && weapon.animations==animations);
    player.m_rgAmmo[1]=36; weapon.m_iClip=6;
    weapon.Reload(); assert(!weapon.m_fInReload && weapon.animations==animations);
#if !CLIENT_DLL
    for(int index : {-1,MAX_AMMO_SLOTS,999}) {
        weapon.m_iPrimaryAmmoType=index; weapon.m_iClip=1;
        weapon.Reload(); assert(!weapon.m_fInReload && reloadEvents==1);
    }
    weapon.m_iPrimaryAmmoType=1;
    for(int clip : {-1,7,999}) {
        weapon.m_iClip=clip; weapon.Reload(); assert(!weapon.m_fInReload && reloadEvents==1);
    }
    weapon.m_pPlayer=nullptr; weapon.Reload(); weapon.m_pPlayer=&player;
    player.m_Activity=ACT_RELOAD; player.m_fSequenceFinished=false;
    player.m_pActiveItem=nullptr; weapon.Holster(); assert(!player.m_fSequenceFinished);
    player.m_pActiveItem=&weapon;
#endif
#if CLIENT_DLL
    g_bSvenLocalWeapons=1; weapon.m_iClip=1;
    weapon.Reload(); assert(Near(player.m_flNextAttack,UTIL_WeaponTimeBase()+2.5f));
#endif
    weapon.m_flSoundDelay=0;
    for (float sample : {0.0f,0.2f,0.39999998f,0.4f,0.5f,0.75f,0.75000006f,0.85f,0.9f,0.9000001f,1.0f}) {
        idleRoll=sample;
        weapon.m_flTimeWeaponIdle=UTIL_WeaponTimeBase()-1;
        int before=weapon.animations;
        weapon.WeaponIdle();
        assert(weapon.animations==before+1);
#if CLIENT_DLL
        int expectedAnim=sample<=0.5f ? 0 : sample<=0.7f ? 6 : sample<=0.9f ? 7 : 1;
        float duration=expectedAnim==0 ? 70.0f/30 : expectedAnim==6 ? 60.0f/30 : expectedAnim==7 ? 88.0f/30 : 170.0f/30;
        float expected=UTIL_WeaponTimeBase()+duration;
#else
        int expectedAnim=sample<=0.4 ? 0 : sample<=0.75 ? 6 : sample<=0.9 ? 7 : 1;
        float base=(float)((double)UTIL_WeaponTimeBase()+(expectedAnim==1 ? 170.0/30 : 71.0/30));
        float expected=expectedAnim==0 ? base+sample*10.0f :
            expectedAnim==6 ? (float)((double)base+((double)sample-0.4)*20.0) :
            expectedAnim==7 ? (float)((double)base+((double)sample-0.75)*60.0) :
            (float)((double)base+((double)sample-0.9)*70.0);
        assert(weapon.lastBody==0);
#endif
        assert(weapon.lastAnim==expectedAnim && Near(weapon.m_flTimeWeaponIdle,expected));
        before=weapon.animations;
        int randomBefore=idleRandomCalls;
        weapon.WeaponIdle(); assert(weapon.animations==before);
        assert(idleRandomCalls==randomBefore);
    }
}
