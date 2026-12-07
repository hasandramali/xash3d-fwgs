#include <cassert>
#include <cmath>
#include <climits>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#include <algorithm>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_AMMO_SLOTS 32
#define FL_KILLME (1<<30)
#define FL_DUCKING 16384
#define EF_MUZZLEFLASH 2
#define EF_NODRAW 128
#define PLAYER_ATTACK1 5
#define PLAYER_RELOAD 6
#define ACT_RELOAD 32
#define BULLET_PLAYER_EAGLE 9
#define CHAN_WEAPON 1
#define MSG_ONE 1
#define ARRAYSIZE(array) (int)(sizeof(array)/sizeof(array[0]))
#define Q_min std::min
#define FBitSet(value,mask) ((value)&(mask))
#define STRING(value) (value)
#define MAKE_STRING(value) (value)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
struct Vector {
    float x,y,z;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
    Vector operator+(const Vector &other)const{return Vector(x+other.x,y+other.y,z+other.z);}
    Vector operator*(float scale)const{return Vector(x*scale,y*scale,z*scale);}
    float Length()const{return std::sqrt(x*x+y*y+z*z);}
};
const Vector g_vecZero;
const float AUTOAIM_10DEGREES=0.1736481777f,AUTOAIM_5DEGREES=0.0871557427f;
const float AUTOAIM_8DEGREES=0.139173101f;
class CBaseEntity;
struct edict_t;
struct Vars {
    int flags=0,effects=0,waterlevel=0,body=0,viewmodel=7;
    float dmg=0,nextthink=0;
    const char *classname="weapon_eagle";
    Vector origin,velocity,v_angle;
    edict_t *owner=nullptr,*home=nullptr;
};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
#define ENT(vars) ((vars)->home)
class CBaseEntity {
public:
    edict_t *entry;Vars *pev;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    edict_t *edict(){return entry;}
    virtual void UpdateOnRemove(){}
};
ACTUAL_HANDLES
struct Globals {float time=100;Vector v_forward=Vector(1,0,0);} globals,*gpGlobals=&globals;
float UTIL_WeaponTimeBase(){return CLIENT_WEAPONS?0:gpGlobals->time;}
float randomRoll=0;
float UTIL_SharedRandomFloat(int,float low,float high){return low+(high-low)*randomRoll;}
void UTIL_MakeVectors(Vector){gpGlobals->v_forward=Vector(1,0,0);}
struct TraceResult {Vector vecEndPos;};
enum {dont_ignore_monsters};
std::function<void()> bulletHook,traceHook;
int traces=0,shots=0,events=0,dry=0,animations=0,suits=0,precaches=0;
int reloadPoses=0;
int fireStep=0,eventStep=0,sequence=0,overrideDamage=0,lastAnimation=0;
float lastAutoaim=0;
Vector lastCone;
int eventIndex=0,eventLast=0,eventEmpty=0,eventSound=0;
void UTIL_TraceLine(Vector,Vector end,int,edict_t *,TraceResult *trace){traces++;trace->vecEndPos=end;if(traceHook)traceHook();}
void UTIL_SetOrigin(Vars *vars,Vector origin){vars->origin=origin;}
void UTIL_Remove(CBaseEntity *entity){entity->UpdateOnRemove();delete entity;}
void PRECACHE_MODEL(const char *){precaches++;}
void PRECACHE_SOUND(const char *){precaches++;}
int PRECACHE_EVENT(int,const char *name){return std::string(name)=="events/deagle.sc"?42:43;}
void SET_MODEL(edict_t *,const char *){}
int gmsgWeapPickup=12,pickups=0;
#define MESSAGE_BEGIN(...) do {} while(0)
#define WRITE_SHORT(value) do {assert((value)==27);pickups++;} while(0)
#define MESSAGE_END() do {} while(0)
struct cvar_t {float value=0;} mode;
cvar_t *CVAR_GET_POINTER(const char *name){assert(std::string(name)=="weaponmode_eagle");return &mode;}
void CaptureEvent(int flags,edict_t *,int index,float delay,Vector,Vector,float first,float second,int firstInt,int secondInt,int empty,int last){
    assert(!flags && !delay);events++;eventIndex=index;eventStep=++sequence;eventEmpty=empty;eventLast=last;eventSound=(int)first;
    if(index==42)assert(!first && !second && !firstInt && !secondInt && last==1);
    else assert(index==43 && second==1 && firstInt==2 && secondInt==CHAN_WEAPON);
}
#define PLAYBACK_EVENT_FULL(...) CaptureEvent(__VA_ARGS__)
class CBasePlayerWeapon;
class CBasePlayer : public CBaseEntity {
public:
    bool alive=true;
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    int m_iWeaponVolume=0,m_iWeaponFlash=0,m_rgAmmo[MAX_AMMO_SLOTS]={},random_seed=57;
    float m_flNextAttack=0;
    int m_Activity=3;
    BOOL m_fSequenceFinished=FALSE;
    BOOL IsAlive(){return alive;}
    void TabulateAmmo(){}
    Vector GetGunPosition(){return Vector(10,20,30);}
    Vector GetAutoaimVector(float angle){lastAutoaim=angle;return Vector(1,0,0);}
    void SetAnimation(int value){assert(value==PLAYER_ATTACK1 || value==PLAYER_RELOAD);if(value==PLAYER_RELOAD){reloadPoses++;m_Activity=ACT_RELOAD;m_fSequenceFinished=FALSE;}}
    void SetSuitUpdate(const char *,int,int){suits++;}
    Vector FireBulletsPlayer(int count,Vector,Vector,Vector cone,float distance,int bullet,int tracer,int damage,Vars *,int seed){
        assert(count==1 && distance==8192 && bullet==BULLET_PLAYER_EAGLE && tracer==0 && seed==random_seed);
        shots++;fireStep=++sequence;lastCone=cone;overrideDamage=damage;if(bulletHook)bulletHook();return Vector();
    }
};
struct ItemInfo {const char *pszName,*pszAmmo1,*pszAmmo2;int iMaxAmmo1,iMaxAmmo2,iMaxClip,iSlot,iPosition,iId,iFlags,iWeight;};
using TYPEDESCRIPTION=int;
#define DEFINE_FIELD(...) 0
struct CSave {int WriteFields(const char *,void *,int *,int count){assert(count==8);return 1;}};
struct CRestore {int ReadFields(const char *,void *,int *,int count){assert(count==8);return 1;}};
class CBasePlayerWeapon : public CBaseEntity {
public:
    CBasePlayer *m_pPlayer=nullptr;
    int m_iId=0,m_iClip=0,m_iDefaultAmmo=0,m_iPrimaryAmmoType=1,m_fInReload=0;
    float m_flTimeWeaponIdle=0,m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0;
    virtual int Save(CSave &){return 1;}
    virtual int Restore(CRestore &){return 1;}
    virtual BOOL UseDecrement(){return FALSE;}
    virtual void SendWeaponAnim(int animation,int=1,int=0){lastAnimation=animation;animations++;}
    void FallInit(){}
    int AddToPlayer(CBasePlayer *owner){m_pPlayer=owner;owner->m_pActiveItem=this;return 1;}
    BOOL DefaultDeploy(const char *,const char *,int animation,const char *){
        SendWeaponAnim(animation);m_pPlayer->m_flNextAttack=UTIL_WeaponTimeBase()+0.5f;
        m_flTimeWeaponIdle=UTIL_WeaponTimeBase()+1;return TRUE;
    }
    BOOL DefaultReload(int,int,float,int=0);
    BOOL StartReload(int,int,float,int,int,int);
    void PlayEmptySound(){dry++;}
    void ResetEmptySound(){}
};
class CSvenEagleSpot : public CBaseEntity {
public:
    static CSvenEagleSpot *CreateSpot(){return new CSvenEagleSpot;}
    void Suspend(float duration){pev->effects|=EF_NODRAW;pev->nextthink=gpGlobals->time+duration;}
};
ACTUAL_CLASS
ACTUAL_METHODS
void Setup(CSvenEagle &weapon,CBasePlayer &owner){
    mode.value=0;randomRoll=0;weapon.Spawn();weapon.AddToPlayer(&owner);
    owner.m_rgAmmo[1]=36;weapon.m_iClip=7;
    assert(weapon.Deploy());
}
int main(int argc,char **argv){
    if(argc==3){
        gpGlobals->time=std::strtof(argv[1],nullptr);
        CBasePlayer owner;CSvenEagle weapon;Setup(weapon,owner);
        randomRoll=std::strtof(argv[2],nullptr);weapon.m_flTimeWeaponIdle=-1;
        weapon.WeaponIdle();std::printf("%d %a\n",lastAnimation,weapon.m_flTimeWeaponIdle);
        weapon.UpdateOnRemove();return 0;
    }
    {
        CBasePlayer owner;CSvenEagle weapon;Setup(weapon,owner);
        ItemInfo info={};weapon.GetItemInfo(&info);
        assert(info.iId==27 && info.iMaxClip==7 && info.iSlot==1 && info.iPosition==2 && info.iWeight==15);
        assert(std::string(info.pszAmmo1)=="357" && info.iMaxAmmo1==36 && !info.pszAmmo2);
        assert(!weapon.UseDecrement() && weapon.m_iDefaultAmmo==7 && weapon.m_fLaserInstalled);
        assert(lastAnimation==9 && weapon.m_flTimeWeaponIdle==101);
        assert(!weapon.pev->owner && weapon.Owner()==&owner);
        for(bool fast:{false,true})for(bool moving:{false,true})for(bool crouched:{false,true}){
            weapon.m_fFastMode=fast;weapon.m_iClip=2;
            owner.pev->velocity=moving?Vector(0,0,1):Vector();owner.pev->flags=crouched?FL_DUCKING:0;
            weapon.PrimaryAttack();
            const float expected=fast?(moving?0.04362f:crouched?0.02618f:0.0349f):(moving?0.02618f:crouched?0.00873f:0.01745f);
            assert(lastCone.x==expected && lastCone.y==expected && lastCone.z==expected);
            assert(lastAutoaim==(fast?AUTOAIM_8DEGREES:AUTOAIM_5DEGREES));
            assert(weapon.m_iClip==1 && eventStep<fireStep && !eventEmpty && eventLast==1);
            assert(weapon.m_flNextPrimaryAttack==100+(fast?0.3f:0.6f));
        }
        for(float damage:{0.0f,20.9f,NAN,INFINITY,2147483648.0f}){
            weapon.m_iClip=1;weapon.m_flDamageOverride=damage;weapon.PrimaryAttack();
            assert(overrideDamage==(damage==20.9f?20:0) && eventEmpty);
        }
        int before=shots;weapon.m_iClip=0;weapon.PrimaryAttack();assert(shots==before && dry);
        owner.pev->waterlevel=3;weapon.m_iClip=7;weapon.PrimaryAttack();assert(shots==before && weapon.m_iClip==7);
        owner.pev->waterlevel=0;weapon.m_fFastMode=FALSE;
        weapon.m_fLaserActive=TRUE;weapon.UpdateSpot();assert(weapon.m_hSpot.Get());
        weapon.SecondaryAttack();assert(!weapon.m_fLaserActive && weapon.m_fFastMode && !weapon.m_hSpot.Get() && eventSound==22);
        weapon.SecondaryAttack();assert(weapon.m_fLaserActive && !weapon.m_fFastMode && eventSound==21);
        weapon.UpdateSpot();assert(weapon.m_hSpot.Get());
        weapon.m_iClip=3;weapon.Reload();assert(weapon.m_fInReload && lastAnimation==8);
        assert(reloadPoses==1);
        assert(owner.m_flNextAttack==UTIL_WeaponTimeBase()+1.5f && weapon.m_flNextSecondaryAttack==101.6f);
        assert(((CBaseEntity *)weapon.m_hSpot)->pev->effects&EF_NODRAW);
        int reloadAnimations=animations;weapon.Reload();assert(animations==reloadAnimations);
        assert(reloadPoses==1);
        weapon.Holster();assert(!weapon.m_fInReload && !weapon.m_hSpot.Get() && owner.pev->viewmodel==0);
        assert(owner.m_fSequenceFinished);
        weapon.m_iClip=0;weapon.Reload();assert(lastAnimation==7);
        weapon.Holster();mode.value=1;weapon.Deploy();assert(!weapon.m_fLaserInstalled && weapon.pev->body==1);
        int eventCount=events;weapon.SecondaryAttack();assert(events==eventCount && weapon.m_flNextSecondaryAttack==101);
        assert(weapon.m_fFastMode && !weapon.m_hSpot.Get());
        weapon.UpdateOnRemove();
    }
    for(float sample:{0.0f,0.25f,0.5f,0.7f,0.95f}){
        CBasePlayer owner;CSvenEagle weapon;Setup(weapon,owner);randomRoll=sample;
        weapon.m_flTimeWeaponIdle=0;weapon.WeaponIdle();
        assert(lastAnimation==(sample==0?0:sample==0.25f?1:sample==0.5f?2:sample==0.7f?3:4));
        assert(weapon.m_flTimeWeaponIdle>gpGlobals->time);
        const int before=animations;weapon.WeaponIdle();assert(animations==before);
        weapon.UpdateOnRemove();
    }
    for(int variant=0;variant<5;variant++){
        std::unique_ptr<CBasePlayer> owner(new CBasePlayer);
        std::unique_ptr<CSvenEagle> weapon(new CSvenEagle);Setup(*weapon,*owner);
        bulletHook=[&](){
            if(variant==0)owner.reset();
            if(variant==1)weapon.reset();
            if(variant==2)owner->m_pActiveItem=nullptr;
            if(variant==3)weapon->entry->serialnumber++;
            if(variant==4)weapon->m_pPlayer=nullptr;
        };
        weapon->PrimaryAttack();bulletHook=nullptr;
        if(weapon){weapon->RemoveSpot();assert(weapon->m_flNextPrimaryAttack==0);}
    }
    {
        CBasePlayer owner;CSvenEagle weapon;Setup(weapon,owner);weapon.UpdateSpot();
        edict_t *old=weapon.m_hSpot.Get();old->serialnumber++;
        weapon.UpdateSpot();assert(weapon.m_hSpot.Get()!=old);
        delete old->pvPrivateData;weapon.UpdateOnRemove();
    }
    {
        std::unique_ptr<CBasePlayer> owner(new CBasePlayer);
        CSvenEagle weapon;Setup(weapon,*owner);
        traceHook=[&](){owner.reset();};weapon.WeaponIdle();traceHook=nullptr;
        weapon.UpdateOnRemove();
    }
    {
        CBasePlayer owner;CSvenEagle weapon;Setup(weapon,owner);
        weapon.m_pPlayer=nullptr;owner.entry->pvPrivateData=nullptr;
        assert(!weapon.Owner());weapon.Holster();owner.entry->pvPrivateData=&owner;
        weapon.m_pPlayer=&owner;owner.alive=false;assert(!weapon.Owner());
        weapon.UpdateOnRemove();
    }
    assert(precaches && pickups && traces && shots);
}
