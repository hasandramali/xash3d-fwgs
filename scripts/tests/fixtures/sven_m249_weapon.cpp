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
#define BULLET_PLAYER_556 11
#define LINK_ENTITY_TO_CLASS(...)
using vec3_t=float[3];
using byte=unsigned char;
#include "studio.h"
#include <cstdint>
#include <cstddef>
#include <strings.h>
#define stricmp strcasecmp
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
    int flags=0,effects=0,waterlevel=0,body=0;
    const char *viewmodel=nullptr;
    float dmg=0,nextthink=0,fov=0;
    const char *classname="weapon_eagle";
    Vector origin,velocity,v_angle,punchangle;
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
std::function<void()> bulletHook,traceHook,eventHook,animationHook;
int traces=0,shots=0,events=0,dry=0,animations=0,suits=0,precaches=0;
int reloadPoses=0;
int fireStep=0,eventStep=0,sequence=0,overrideDamage=0,lastAnimation=0;
float lastAutoaim=0;
Vector lastCone;
int eventIndex=0,eventLast=0,eventEmpty=0,eventSound=0,lastBody=0;
void UTIL_TraceLine(Vector,Vector end,int,edict_t *,TraceResult *trace){traces++;trace->vecEndPos=end;if(traceHook)traceHook();}
void UTIL_SetOrigin(Vars *vars,Vector origin){vars->origin=origin;}
void UTIL_Remove(CBaseEntity *entity){entity->UpdateOnRemove();delete entity;}
void PRECACHE_MODEL(const char *){precaches++;}
void PRECACHE_SOUND(const char *){precaches++;}
int PRECACHE_EVENT(int,const char *name){return std::string(name)=="events/m249_LEGACY.sc"?42:43;}
void SET_MODEL(edict_t *,const char *){}
int gmsgWeapPickup=12,pickups=0;
#define MESSAGE_BEGIN(...) do {} while(0)
#define WRITE_SHORT(value) do {assert((value)==24);pickups++;} while(0)
#define MESSAGE_END() do {} while(0)
void CaptureEvent(int flags,edict_t *,int index,float delay,Vector,Vector,float first,float second,int firstInt,int secondInt,int empty,int last){
    assert(!flags && !delay);events++;eventIndex=index;eventStep=++sequence;eventEmpty=empty;eventLast=last;eventSound=(int)first;
    assert((index==42 || index==43) && !first && !second && !secondInt && !last && !empty);eventEmpty=firstInt;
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
    int GiveAmmo(int count,const char *name,int maximum){assert(std::string(name)=="556" && (count==100 || count==30) && maximum==600);if(m_rgAmmo[1]>=maximum)return -1;m_rgAmmo[1]=std::min(maximum,m_rgAmmo[1]+count);return 1;}
    int m_Activity=3;
    BOOL m_fSequenceFinished=FALSE;
    BOOL IsAlive(){return alive;}
    void TabulateAmmo(){}
    Vector GetGunPosition(){return Vector(10,20,30);}
    Vector GetAutoaimVector(float angle){lastAutoaim=angle;return Vector(1,0,0);}
    void SetAnimation(int value){assert(value==PLAYER_ATTACK1 || value==PLAYER_RELOAD);if(value==PLAYER_RELOAD){reloadPoses++;m_Activity=ACT_RELOAD;m_fSequenceFinished=FALSE;}}
    void SetSuitUpdate(const char *,int,int){suits++;}
    Vector FireBulletsPlayer(int count,Vector,Vector,Vector cone,float distance,int bullet,int tracer,int damage,Vars *,int seed){
        assert(count==1 && distance==2048 && bullet==BULLET_PLAYER_556 && tracer==2 && seed==random_seed);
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
    virtual void SendWeaponAnim(int animation,int=1,int body=0){lastAnimation=animation;lastBody=body;animations++;if(animationHook)animationHook();}
    void FallInit(){}
    void ItemPostFrame(){
        ACTUAL_RELOAD_COMPLETION
    }
    int iMaxClip(){return 200;}
    int AddToPlayer(CBasePlayer *owner){m_pPlayer=owner;owner->m_pActiveItem=this;return 1;}
    BOOL DefaultDeploy(const char *model,const char *,int animation,const char *,int=0,int body=0){
        m_pPlayer->pev->viewmodel=model;lastBody=body;
        SendWeaponAnim(animation,0,body);m_pPlayer->m_flNextAttack=UTIL_WeaponTimeBase()+0.5f;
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

int randomInteger=0;
int UTIL_SharedRandomLong(unsigned,int,int){return randomInteger;}
std::vector<byte> modelData;
int loads=0,frees=0;
byte *LOAD_FILE_FOR_ME(const char *,int *size){
    loads++;*size=modelData.size();if(modelData.empty())return nullptr;
    auto data=(byte *)std::malloc(modelData.size());std::memcpy(data,modelData.data(),modelData.size());return data;
}
void FREE_FILE(byte *data){frees++;std::free(data);}
ACTUAL_HELPERS
ACTUAL_CLASS
ACTUAL_AMMO_CLASS
ACTUAL_METHODS
void SetModel(bool legacy){
    modelData.assign(sizeof(studiohdr_t)+sizeof(mstudiobodyparts_t),0);
    auto write=[](size_t offset,uint32_t value){for(unsigned index=0;index<4;++index)modelData[offset+index]=(value>>(8*index))&255;};
    write(0,IDSTUDIOHEADER);write(offsetof(studiohdr_t,version),STUDIO_VERSION);
    write(offsetof(studiohdr_t,length),modelData.size());
    write(offsetof(studiohdr_t,numbodyparts),1);write(offsetof(studiohdr_t,bodypartindex),sizeof(studiohdr_t));
    std::strcpy((char *)modelData.data()+sizeof(studiohdr_t),legacy?"ammo":"DePlOy");
    SvenM249ResetModelCache();
}
void Setup(CSvenM249 &weapon,CBasePlayer &owner,bool legacy=true){
    gpGlobals->time=100;SetModel(legacy);weapon.Spawn();weapon.AddToPlayer(&owner);
    owner.m_rgAmmo[1]=600;weapon.m_iClip=200;assert(weapon.Deploy());
    assert(weapon.m_fLegacyModel==legacy && weapon.m_flTimeWeaponIdle==101);
}
int main(){
    {
        SetModel(false);assert(!M249LegacyModelData(modelData.data(),modelData.size()));
        std::vector<byte> unaligned(1,0);unaligned.insert(unaligned.end(),modelData.begin(),modelData.end());
        assert(!M249LegacyModelData(unaligned.data()+1,modelData.size()));
        for(int size=0;size<(int)sizeof(studiohdr_t);++size)assert(M249LegacyModelData(modelData.data(),size));
        auto valid=modelData;
        for(size_t offset:{size_t(0),offsetof(studiohdr_t,version),offsetof(studiohdr_t,length),
                           offsetof(studiohdr_t,numbodyparts),offsetof(studiohdr_t,bodypartindex)}){
            modelData=valid;std::memset(modelData.data()+offset,255,4);assert(M249LegacyModelData(modelData.data(),modelData.size()));
        }
        modelData=valid;std::memset(modelData.data()+sizeof(studiohdr_t),'a',64);
        assert(M249LegacyModelData(modelData.data(),modelData.size()));
        SetModel(false);int before=loads;
        for(int count=0;count<100;++count)assert(!M249LegacyModel("models/v_saw.mdl"));
        assert(loads==before+1);
        for(int count=0;count<20;++count)assert(!M249LegacyModel(("models/test"+std::to_string(count)+".mdl").c_str()));
        assert(frees==loads);
        SetModel(true);assert(M249LegacyModel("models/v_saw.mdl"));
        modelData.clear();SvenM249ResetModelCache();assert(M249LegacyModel("models/v_saw.mdl"));
    }
    for(bool legacy:{false,true}){
        CBasePlayer owner;CSvenM249 weapon;Setup(weapon,owner,legacy);
        ItemInfo info={};weapon.GetItemInfo(&info);
        assert(info.iId==24 && info.iMaxClip==200 && info.iSlot==5 && info.iPosition==1 && info.iWeight==20);
        assert(std::string(info.pszAmmo1)=="556" && info.iMaxAmmo1==600 && !info.pszAmmo2 && !weapon.UseDecrement());
        for(int clip=0;clip<=200;++clip){weapon.m_iClip=clip;assert(weapon.Body()==(clip>=(legacy?8:15)?0:(legacy?8:15)-clip));}
        for(bool moving:{false,true})for(bool crouched:{false,true}){
            weapon.m_iClip=20;owner.pev->velocity=moving?Vector(1,0,0):Vector();owner.pev->flags=crouched?FL_DUCKING:0;
            randomRoll=0.5f;owner.pev->punchangle=Vector();weapon.PrimaryAttack();
            float expected=moving?0.06105f:crouched?0.02618f:0.0349f;
            assert(lastCone.x==expected && lastCone.y==expected && eventEmpty==19 && eventIndex==(legacy?42:43));
            assert(owner.pev->punchangle.x==-1 && owner.pev->punchangle.y==0);
            assert(weapon.m_flNextPrimaryAttack==100.08f && weapon.m_flNextSecondaryAttack==100.08f);
        }
        for(float damage:{0.0f,20.9f,NAN,INFINITY,2147483648.0f}){
            weapon.m_iClip=1;weapon.m_flDamageOverride=damage;weapon.PrimaryAttack();
            assert(overrideDamage==(damage==20.9f?20:0));
        }
        for(int underwater:{0,3}){
            owner.pev->waterlevel=underwater;weapon.m_iClip=underwater?2:0;
            int before=shots;weapon.PrimaryAttack();assert(shots==before && weapon.m_flNextPrimaryAttack==100.15f);
        }
        owner.pev->waterlevel=0;weapon.m_flNextPrimaryAttack=100;weapon.m_iClip=10;
        weapon.Reload();assert(weapon.m_fInReload && weapon.m_iReloadStage==3 && lastAnimation==2);
        assert(owner.m_flNextAttack==UTIL_WeaponTimeBase()+(legacy?1.5f:3.5f));
        assert(weapon.pev->nextthink==100+(legacy?1.5f:2.5f));
        int before=animations;for(int count=0;count<100;++count){weapon.Reload();weapon.PrimaryAttack();}
        assert(animations==before && weapon.m_iClip==10 && owner.m_rgAmmo[1]==600);
        gpGlobals->time=weapon.pev->nextthink;auto pending=weapon.think;pending();
        assert(!weapon.think && !weapon.m_iReloadStage && lastAnimation==3 && lastBody==0);
        assert(std::fabs(weapon.m_flNextPrimaryAttack-(gpGlobals->time+(legacy?2.5f:3)+0.1f))<0.0001f);
        gpGlobals->time=106;owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.ItemPostFrame();
        assert(!weapon.m_fInReload && weapon.m_iClip==200 && owner.m_rgAmmo[1]==410);
        CSave save;CRestore restore;assert(weapon.Save(save) && weapon.Restore(restore));
        weapon.Holster();assert(!weapon.think && !weapon.m_iReloadStage && owner.pev->viewmodel==nullptr);
    }
    {
        CBasePlayer owner;CSvenM249 weapon;Setup(weapon,owner);
        weapon.m_iClip=0;weapon.Reload();weapon.Holster();
        assert(!weapon.m_fInReload && !weapon.m_iReloadStage && !weapon.think && owner.m_rgAmmo[1]==600);
        owner.entry->serialnumber++;assert(!weapon.Owner());int before=shots;weapon.PrimaryAttack();assert(shots==before);
    }
    for(bool event:{false,true}){
        CBasePlayer owner;CSvenM249 *weapon=new CSvenM249;Setup(*weapon,owner);
        auto destroy=[&](){delete weapon;weapon=nullptr;};
        if(event)eventHook=destroy;else bulletHook=destroy;
        weapon->PrimaryAttack();assert(!weapon);eventHook=nullptr;bulletHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenM249 *weapon=new CSvenM249;Setup(*weapon,owner);
        weapon->m_iClip=0;weapon->Reload();gpGlobals->time=104;
        animationHook=[&](){delete weapon;weapon=nullptr;};
        weapon->ItemPostFrame();assert(!weapon);animationHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenM249 weapon;Setup(weapon,owner);
        weapon.m_iClip=0;weapon.Reload();gpGlobals->time=104;
        owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.CBasePlayerWeapon::ItemPostFrame();
        assert(weapon.m_iClip==200 && owner.m_rgAmmo[1]==400);
        weapon.PrimaryAttack();assert(!weapon.m_iReloadStage && !weapon.m_fInReload && owner.m_rgAmmo[1]==400);
    }
    {
        CBasePlayer owner;CSvenM249 weapon;Setup(weapon,owner);
        for(int choice:{0,1,2,3,4}){randomInteger=choice;weapon.m_flTimeWeaponIdle=100;weapon.WeaponIdle();
            assert(lastAnimation==(choice==1?0:1) && weapon.m_flTimeWeaponIdle==100+(choice==1?9:13));}
        weapon.m_iPrimaryAmmoType=-1;weapon.m_iClip=0;weapon.Reload();assert(!weapon.m_fInReload);
        weapon.m_iPrimaryAmmoType=MAX_AMMO_SLOTS;weapon.Reload();assert(!weapon.m_fInReload);
    }
    {
        CSven556Ammo box;CSven556Clip clip;CBasePlayer owner;CBaseEntity other;
        box.Spawn();clip.Spawn();assert(box.Amount()==100 && clip.Amount()==30);
        assert(!box.AddAmmo(nullptr) && !clip.AddAmmo(&other));
        assert(clip.AddAmmo(&owner) && owner.m_rgAmmo[1]==30);
        assert(box.AddAmmo(&owner) && owner.m_rgAmmo[1]==130);
        owner.m_rgAmmo[1]=599;assert(box.AddAmmo(&owner) && owner.m_rgAmmo[1]==600);
        assert(!clip.AddAmmo(&owner));
    }
}
