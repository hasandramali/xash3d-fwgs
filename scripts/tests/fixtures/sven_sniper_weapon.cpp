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
#define BULLET_PLAYER_SNIPER 10
#define EXPORT
#define CHAN_ITEM 3
#define ATTN_NORM 1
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
    float dmg=0,nextthink=0,fov=0;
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
    virtual bool IsPlayer(){return false;}
    std::function<void()> think;
    template<class Owner> void SetThink(void (Owner::*method)()){think=[this,method](){(static_cast<Owner *>(this)->*method)();};}
    void SetThink(std::nullptr_t){think=nullptr;}
};
ACTUAL_HANDLES
struct Globals {float time=100;Vector v_forward=Vector(1,0,0);} globals,*gpGlobals=&globals;
float UTIL_WeaponTimeBase(){return CLIENT_WEAPONS?0:gpGlobals->time;}
float randomRoll=0;
float UTIL_SharedRandomFloat(int,float low,float high){return low+(high-low)*randomRoll;}
void UTIL_MakeVectors(Vector){gpGlobals->v_forward=Vector(1,0,0);}
struct TraceResult {Vector vecEndPos;};
enum {dont_ignore_monsters};
std::function<void()> bulletHook,traceHook,eventHook;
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
int PRECACHE_EVENT(int,const char *name){return std::string(name)=="events/sniperrifle.sc"?42:43;}
void SET_MODEL(edict_t *,const char *){}
int gmsgWeapPickup=12,pickups=0;
#define MESSAGE_BEGIN(...) do {} while(0)
#define WRITE_SHORT(value) do {assert((value)==23);pickups++;} while(0)
#define MESSAGE_END() do {} while(0)
void CaptureEvent(int flags,edict_t *,int index,float delay,Vector,Vector,float first,float second,int firstInt,int secondInt,int empty,int last){
    assert(!flags && !delay);events++;eventIndex=index;eventStep=++sequence;eventEmpty=empty;eventLast=last;eventSound=(int)first;
    if(index==42){assert(!first && !second && !secondInt && !last);eventEmpty=firstInt;eventLast=empty;}
    else assert(index==43 && first==20 && second==1 && firstInt==2 && secondInt==CHAN_ITEM);
    if(eventHook)eventHook();
}
#define PLAYBACK_EVENT_FULL(...) CaptureEvent(__VA_ARGS__)
class CBasePlayerWeapon;
class CBasePlayer : public CBaseEntity {
public:
    bool alive=true;
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    int m_iWeaponVolume=0,m_iWeaponFlash=0,m_rgAmmo[MAX_AMMO_SLOTS]={},random_seed=57;
    float m_flNextAttack=0;
    int m_iFOV=0;
    char m_szAnimExtention[32]={};
    bool IsPlayer() override{return true;}
    int GiveAmmo(int count,const char *name,int maximum){assert(std::string(name)=="m40a1" && count==5 && maximum==15);if(m_rgAmmo[1]>=maximum)return -1;m_rgAmmo[1]=std::min(maximum,m_rgAmmo[1]+count);return 1;}
    int m_Activity=3;
    BOOL m_fSequenceFinished=FALSE;
    BOOL IsAlive(){return alive;}
    void TabulateAmmo(){}
    Vector GetGunPosition(){return Vector(10,20,30);}
    Vector GetAutoaimVector(float angle){lastAutoaim=angle;return Vector(1,0,0);}
    void SetAnimation(int value){assert(value==PLAYER_ATTACK1 || value==PLAYER_RELOAD);if(value==PLAYER_RELOAD){reloadPoses++;m_Activity=ACT_RELOAD;m_fSequenceFinished=FALSE;}}
    void SetSuitUpdate(const char *,int,int){suits++;}
    Vector FireBulletsPlayer(int count,Vector,Vector,Vector cone,float distance,int bullet,int tracer,int damage,Vars *,int seed){
        assert(count==1 && distance==8192 && bullet==BULLET_PLAYER_SNIPER && tracer==2 && seed==random_seed);
        shots++;fireStep=++sequence;lastCone=cone;overrideDamage=damage;if(bulletHook)bulletHook();return Vector();
    }
};
struct ItemInfo {const char *pszName,*pszAmmo1,*pszAmmo2;int iMaxAmmo1,iMaxAmmo2,iMaxClip,iSlot,iPosition,iId,iFlags,iWeight;};
using TYPEDESCRIPTION=int;
#define DEFINE_FIELD(...) 0
struct CSave {int WriteFields(const char *,void *,int *,int count){assert(count==7);return 1;}};
struct CRestore {int ReadFields(const char *,void *,int *,int count){assert(count==7);return 1;}};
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
    void ItemPostFrame(){
        ACTUAL_RELOAD_COMPLETION
    }
    int iMaxClip(){return 5;}
    int AddToPlayer(CBasePlayer *owner){m_pPlayer=owner;owner->m_pActiveItem=this;return 1;}
    BOOL DefaultDeploy(const char *,const char *,int animation,const char *){
        SendWeaponAnim(animation);m_pPlayer->m_flNextAttack=UTIL_WeaponTimeBase()+0.5f;
        m_flTimeWeaponIdle=UTIL_WeaponTimeBase()+1;return TRUE;
    }
    BOOL DefaultReload(int,int,float,int=0);
    BOOL StartReload(int,int,float,int,int,int);
    int TransferReloadAmmo(int,int &,int);
    void PlayEmptySound(){dry++;}
    void ResetEmptySound(){}
};
class CBasePlayerAmmo : public CBaseEntity {public:void Spawn(){}};
void EMIT_SOUND(edict_t *,int,const char *,float,int){}
ACTUAL_CLASS
ACTUAL_AMMO_CLASS
ACTUAL_METHODS
void Setup(CSvenSniperRifle &weapon,CBasePlayer &owner){
    gpGlobals->time=100;weapon.Spawn();weapon.AddToPlayer(&owner);
    owner.m_rgAmmo[1]=15;weapon.m_iClip=5;
    assert(weapon.Deploy());
}
int main(){
    {
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        ItemInfo info={};weapon.GetItemInfo(&info);
        assert(info.iId==23 && info.iMaxClip==5 && info.iSlot==5 && info.iPosition==0 && info.iWeight==10);
        assert(std::string(info.pszAmmo1)=="m40a1" && info.iMaxAmmo1==15 && !info.pszAmmo2);
        assert(!weapon.UseDecrement() && weapon.m_iDefaultAmmo==5 && weapon.iItemSlot()==3);
        assert(lastAnimation==0 && weapon.m_flTimeWeaponIdle==101);
        int initialAnimations=animations;weapon.WeaponIdle();assert(animations==initialAnimations);
        for(bool scoped:{false,true})for(bool moving:{false,true})for(bool crouched:{false,true}){
            weapon.SetZoom(&owner,scoped);weapon.m_iClip=2;
            owner.pev->velocity=moving?Vector(0,0,1):Vector();owner.pev->flags=crouched?FL_DUCKING:0;
            weapon.PrimaryAttack();
            float expected=scoped?(moving?0.00873f:0):(moving?0.07846f:crouched?0.02618f:0.05234f);
            assert(lastCone.x==expected && lastCone.y==expected && lastCone.z==expected);
            assert(lastAutoaim==AUTOAIM_5DEGREES && weapon.m_iClip==1 && eventStep<fireStep);
            assert(!eventEmpty && eventLast==scoped && weapon.m_flNextPrimaryAttack==101.8f);
        }
        for(float damage:{0.0f,20.9f,NAN,INFINITY,2147483648.0f}){
            weapon.m_iClip=1;weapon.m_flDamageOverride=damage;weapon.PrimaryAttack();
            assert(overrideDamage==(damage==20.9f?20:0) && eventEmpty);
        }
        for(int underwater:{0,3}){
            owner.pev->waterlevel=underwater;weapon.m_iClip=underwater?2:0;
            int before=shots;weapon.PrimaryAttack();assert(shots==before && weapon.m_flNextPrimaryAttack==100.15f);
        }
        owner.pev->waterlevel=0;
        for(float defaultFov:{75.0f,80.0f,100.0f}){
            owner.pev->fov=defaultFov;weapon.SetZoom(&owner,FALSE);
            weapon.SecondaryAttack();assert(owner.m_iFOV==20 && owner.pev->fov==20);
            assert(std::string(owner.m_szAnimExtention)=="sniperscope");
            weapon.SecondaryAttack();assert(owner.m_iFOV==0 && owner.pev->fov==0);
            assert(std::string(owner.m_szAnimExtention)=="sniper");
        }
        CSave save;CRestore restore;assert(weapon.Save(save) && weapon.Restore(restore));
    }
    for(bool empty:{false,true}){
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        weapon.m_iClip=empty?0:2;weapon.SetZoom(&owner,TRUE);
        weapon.Reload();
        assert(weapon.m_fInReload && !weapon.m_fZoomed && owner.m_iFOV==0);
        assert(lastAnimation==(empty?4:6) && owner.m_flNextAttack==UTIL_WeaponTimeBase()+(empty?2.5f:2.6f));
        int before=animations,beforeShots=shots;
        for(int count=0;count<100;++count){weapon.Reload();weapon.PrimaryAttack();weapon.SecondaryAttack();}
        assert(animations==before && shots==beforeShots && weapon.m_iClip==(empty?0:2));
        if(empty){
            assert(weapon.think && weapon.pev->nextthink==102.2f);
            gpGlobals->time=102.2f;auto pending=weapon.think;pending();
            assert(!weapon.think && !weapon.m_iReloadStage && lastAnimation==5 && weapon.m_fInReload);
            assert(std::fabs(weapon.m_flNextPrimaryAttack-103.5f)<0.0001f);
            assert(weapon.m_iClip==0 && owner.m_rgAmmo[1]==15);
        }else assert(!weapon.think && weapon.m_flTimeWeaponIdle==103);
        gpGlobals->time=104;owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.ItemPostFrame();
        assert(!weapon.m_fInReload && weapon.m_iClip==5 && owner.m_rgAmmo[1]==(empty?10:12));
        weapon.Holster();assert(!weapon.think && !weapon.m_fZoomed && owner.pev->viewmodel==0);
    }
    {
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        weapon.m_iClip=0;weapon.Reload();weapon.Holster();
        assert(!weapon.think && !weapon.m_fInReload && !weapon.m_iReloadStage && owner.m_rgAmmo[1]==15);
        assert(weapon.Deploy());weapon.PrimaryAttack();assert(weapon.m_iClip==0);
        weapon.m_iPrimaryAmmoType=-1;weapon.Reload();assert(!weapon.m_fInReload);
        weapon.m_iPrimaryAmmoType=MAX_AMMO_SLOTS;weapon.Reload();assert(!weapon.m_fInReload);
    }
    {
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        weapon.m_iClip=0;weapon.Reload();
        gpGlobals->time=103;weapon.m_iClip=5;owner.m_rgAmmo[1]=10;weapon.m_fInReload=FALSE;
        weapon.FinishEmptyReload();assert(!weapon.m_iReloadStage && !weapon.m_fInReload && owner.m_rgAmmo[1]==10);
        owner.entry->serialnumber++;assert(!weapon.Owner());int before=shots;weapon.PrimaryAttack();assert(shots==before);
    }
    for(bool attacking:{false,true}){
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        weapon.m_iClip=0;weapon.Reload();
        gpGlobals->time=101;weapon.PrimaryAttack();assert(weapon.m_iReloadStage==5 && weapon.think);
        gpGlobals->time=104;owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.ItemPostFrame();
        int before=shots;
        if(attacking)weapon.PrimaryAttack();else weapon.WeaponIdle();
        assert(shots==before && !weapon.m_iReloadStage && !weapon.think && !weapon.m_fInReload);
        assert(lastAnimation==5 && weapon.m_iClip==5 && owner.m_rgAmmo[1]==10);
        assert(std::fabs(weapon.m_flNextPrimaryAttack-105.3f)<0.0001f);
    }
    {
        CBasePlayer owner;CSvenSniperRifle *weapon=new CSvenSniperRifle;Setup(*weapon,owner);
        bulletHook=[&](){delete weapon;weapon=nullptr;};
        weapon->PrimaryAttack();assert(!weapon);bulletHook=nullptr;
    }
    for(bool reload:{false,true}){
        CBasePlayer owner;CSvenSniperRifle *weapon=new CSvenSniperRifle;Setup(*weapon,owner);
        weapon->SetZoom(&owner,TRUE);weapon->m_iClip=2;
        int before=shots;eventHook=[&](){delete weapon;weapon=nullptr;};
        if(reload)weapon->Reload();else weapon->PrimaryAttack();
        assert(!weapon && shots==before);eventHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        weapon.m_iClip=0;weapon.Reload();owner.m_pActiveItem=nullptr;weapon.FinishEmptyReload();
        assert(!weapon.m_iReloadStage && !weapon.m_fInReload && !weapon.think);
    }
    {
        CBasePlayer owner;CSvenSniperRifle weapon;Setup(weapon,owner);
        weapon.SetZoom(&owner,TRUE);owner.alive=false;weapon.Holster();
        assert(!weapon.m_fZoomed && owner.m_iFOV==0 && owner.pev->fov==0);
        owner.alive=true;weapon.m_fZoomed=TRUE;assert(weapon.Deploy());
        assert(!weapon.m_fZoomed && owner.m_iFOV==0 && owner.pev->fov==0);
    }
    {
        CSvenSniperAmmo ammo;CBasePlayer owner;CBaseEntity nonplayer;
        ammo.Precache();ammo.Spawn();assert(!ammo.AddAmmo(nullptr) && !ammo.AddAmmo(&nonplayer));
        assert(ammo.AddAmmo(&owner) && owner.m_rgAmmo[1]==5);
        assert(ammo.AddAmmo(&owner) && owner.m_rgAmmo[1]==10);
        assert(ammo.AddAmmo(&owner) && owner.m_rgAmmo[1]==15);
        assert(!ammo.AddAmmo(&owner) && owner.m_rgAmmo[1]==15);
    }
}
