#include <cassert>
#include <cmath>
#include <climits>
#include <limits>
#include <cstring>
#include <strings.h>
#include <algorithm>
#include <functional>
#include <memory>
#include <vector>
#define BOOL int
#define stricmp strcasecmp
#define TRUE 1
#define FALSE 0
#define MAX_AMMO_SLOTS 32
#define MAX_ITEM_TYPES 6
#define MAX_WEAPONS 64
#define WEAPON_SUIT 31
#define ITEM_FLAG_EXHAUSTIBLE 16
#define SF_NORESPAWN 1
#define MOVETYPE_NONE 0
#define SOLID_NOT 0
#define EF_NODRAW 128
#define iStringNull nullptr
#define FStringNull(value) (!(value))
#define FNullEnt(value) (!(value))
#define ALLOC_STRING(value) (value)
#define stricmp strcasecmp
#define _9MM_MAX_CARRY 250
#define FL_KILLME (1<<30)
#define FL_DUCKING 16384
#define IN_ATTACK 1
#define IN_ATTACK2 2048
#define NORMAL_GUN_VOLUME 1024
#define NORMAL_GUN_FLASH 256
#define PLAYER_ATTACK1 5
#define PLAYER_RELOAD 6
#define MSG_ONE 1
#define CHAN_WEAPON 1
#define ATTN_NORM 0.8f
#define BULLET_PLAYER_UZI 12
#define MAKE_STRING(value) (value)
#define STRING(value) (value)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
#define ENT(vars) ((vars)->home)
#define Q_min std::min
#define Q_max std::max
#define ARRAYSIZE(array) (int)(sizeof(array)/sizeof(array[0]))
#define FBitSet(value,mask) ((value)&(mask))
#define FClassnameIs(vars,name) (!std::strcmp((vars)->classname,(name)))
#define LINK_ENTITY_TO_CLASS(...)
#define ALERT(...) ((void)0)
struct Vector {
    float x,y,z;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
    float Length()const{return std::sqrt(x*x+y*y+z*z);}
    Vector operator+(Vector value)const{return Vector(x+value.x,y+value.y,z+value.z);}
    Vector operator*(float value)const{return Vector(x*value,y*value,z*value);}
};
const Vector g_vecZero;
const float AUTOAIM_5DEGREES=0.0871557427f;
class CBaseEntity;
class CBasePlayerWeapon;
class CBasePlayerItem;
class CWeaponBox;
using string_t = const char *;
struct edict_t;
struct Vars {
    int flags=0,body=0,skin=0,waterlevel=0,button=0,spawnflags=0,movetype=0,solid=0,effects=0,modelindex=0;
    unsigned weapons=0;
    float dmg=0,nextthink=0;
    const char *classname="weapon_uzi",*model=nullptr,*weaponmodel=nullptr,*viewmodel=nullptr;
    edict_t *home=nullptr,*owner=nullptr;
    Vector velocity,origin,angles;
};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
class CBaseEntity {
public:
    edict_t *entry;Vars *pev;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    virtual CBaseEntity *Respawn(){return nullptr;}
    static CBaseEntity *Instance(edict_t *entry){return entry->pvPrivateData;}
    void SUB_Remove(){}
    template<class Callback>void SetThink(Callback){}
    template<class Callback>void SetTouch(Callback){}
    edict_t *edict(){return entry;}
};
ACTUAL_HANDLES
CBaseEntity *respawnResult=nullptr;
struct Globals {float time=100;int maxEntities=4096;Vector v_forward=Vector(1,0,0);} globals,*gpGlobals=&globals;
float UTIL_WeaponTimeBase(){return CLIENT_WEAPONS?0:gpGlobals->time;}
int randomSide=0;
int UTIL_SharedRandomLong(int,int,int){return randomSide;}
float UTIL_SharedRandomFloat(int,float low,float){return low;}
void PRECACHE_MODEL(const char *){}
void PRECACHE_SOUND(const char *){}
int PRECACHE_EVENT(int,const char *name){return !std::strcmp(name,"events/uzi.sc")?42:43;}
void SET_MODEL(edict_t *entry,const char *model){entry->v.model=model;}
int gmsgWeapPickup=12,pickups=0,shots=0,events=0,dry=0,animation=-1,poses=0;
int eventIndex=0,eventAnimation=0,damageGiven=0,bullets=0;
float coneGiven=0;
std::function<void()> eventHook,bulletHook,animationHook,grantHook,poseHook,soundHook;
std::function<void()> createHook,spawnHook,slotHook,removeHook;
void EMIT_SOUND(edict_t *,int channel,const char *name,float volume,float attenuation){
    assert(channel==CHAN_WEAPON && !std::strcmp(name,"weapons/uzi/deploy.wav") && volume==0.7f && attenuation==0.8f);
    if(soundHook)soundHook();
}
#define MESSAGE_BEGIN(...) do {} while(0)
#define WRITE_SHORT(value) do {assert((value)==17);pickups++;} while(0)
#define MESSAGE_END() do {} while(0)
void CaptureEvent(int flags,edict_t *,int index,float delay,Vector,Vector,float first,float second,int firstInt,int secondInt,int firstBool,int lastBool){
    assert(!flags && !delay && !first && !second && !secondInt && !firstBool && !lastBool);
    events++;eventIndex=index;eventAnimation=firstInt;if(eventHook)eventHook();
}
#define PLAYBACK_EVENT_FULL(...) CaptureEvent(__VA_ARGS__)
class CBasePlayerWeapon;
class CBasePlayer : public CBaseEntity {
public:
    bool alive=true;
    int m_rgAmmo[MAX_AMMO_SLOTS]={},random_seed=57,m_iWeaponVolume=0,m_iWeaponFlash=0;
    float m_flNextAttack=0;
    BOOL m_fWeaponDropInProgress=FALSE;
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    char m_szAnimExtention[32]={};
    BOOL IsAlive(){return alive;}
    void DropPlayerItem(char *);
    int GetAmmoIndex(const char *name){return name && !std::strcmp(name,"9mm")?1:-1;}
    BOOL RemovePlayerItem(CBasePlayerItem *,bool);
    void TabulateAmmo(){}
    void SetAnimation(int value){assert(value==PLAYER_ATTACK1 || value==PLAYER_RELOAD);poses++;if(poseHook)poseHook();}
    Vector GetGunPosition(){return Vector();}
    Vector GetAutoaimVector(float angle){assert(angle==AUTOAIM_5DEGREES);return Vector(1,0,0);}
    void SetSuitUpdate(const char *,int,int){}
    int GiveAmmo(int amount,const char *name,int maximum){assert(amount>=0 && !std::strcmp(name,"9mm") && maximum==250);m_rgAmmo[1]=std::min(250,m_rgAmmo[1]+amount);if(grantHook)grantHook();return 1;}
    Vector FireBulletsPlayer(int count,Vector,Vector,Vector cone,float distance,int bullet,int tracer,int damage,Vars *,int seed){
        assert((count==1 || count==2) && distance==8192 && bullet==BULLET_PLAYER_UZI && !tracer && seed==random_seed);
        shots++;bullets=count;coneGiven=cone.x;damageGiven=damage;if(bulletHook)bulletHook();return Vector();
    }
};
struct ItemInfo {const char *pszName,*pszAmmo1,*pszAmmo2;int iMaxAmmo1,iMaxAmmo2,iMaxClip,iSlot,iPosition,iId,iFlags,iWeight;};
using TYPEDESCRIPTION=int;
#define DEFINE_FIELD(...) 0
struct CSave {int WriteFields(const char *,void *,int *,int count){assert(count==10);return 1;}};
struct CRestore {int ReadFields(const char *,void *,int *,int count){assert(count==10);return 1;}};
class CBasePlayerItem : public CBaseEntity {
public:
    int m_iId=0;
    CBasePlayer *m_pPlayer=nullptr;
    CBasePlayerItem *m_pNext=nullptr;
    int itemFlags=0;
    virtual int iItemSlot(){if(slotHook)slotHook();return 2;}
    int iFlags(){return itemFlags;}
    const char *pszAmmo1(){return "9mm";}
    ACTUAL_STANDALONE_DROP
    virtual BOOL HasExtraDrop()const{return FALSE;}
    virtual BOOL PackDrop(CWeaponBox *);
    void CheckRespawn();
    virtual CBasePlayerItem *GetWeaponPtr(){return nullptr;}
};
class CBasePlayerWeapon : public CBasePlayerItem {
public:
    int m_iClip=0,m_iDefaultAmmo=0,m_iPrimaryAmmoType=1,m_fInReload=0,m_iClientWeaponState=0;
    float m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0,m_flTimeWeaponIdle=0;
    float m_flLastFireTime=0;
    virtual int Save(CSave &){return 1;}
    virtual int Restore(CRestore &){return 1;}
    CBasePlayerItem *GetWeaponPtr()override{return this;}
    virtual BOOL UseDecrement(){return FALSE;}
    void SendWeaponAnim(int value,int=1,int=0){animation=value;if(animationHook)animationHook();}
    int AddToPlayer(CBasePlayer *player){m_pPlayer=player;return 1;}
    int AddDuplicate(CBasePlayerItem *){return 1;}
    CBaseEntity *Respawn()override{return respawnResult;}
    void FallInit(){}
    void PlayEmptySound(){dry++;}
    void ResetEmptySound(){}
    int iMaxClip(){return 32;}
    void ItemPostFrame(){ACTUAL_RELOAD_COMPLETION}
    BOOL DefaultReload(int,int,float,int=0);
    BOOL StartReload(int,int,float,int,int,int);
    int TransferReloadAmmo(int,int &,int);
    virtual BOOL CanDeploy(){return m_iClip>0 || (m_iPrimaryAmmoType>=0 && m_iPrimaryAmmoType<MAX_AMMO_SLOTS && m_pPlayer && m_pPlayer->m_rgAmmo[m_iPrimaryAmmoType]>0);}
    BOOL DefaultDeploy(const char *,const char *,int,const char *,int=0,int=0);
};
struct cvar_t {float value;};
cvar_t sk_plr_uzi={12.75f};
cvar_t weaponstay={0};
float dropPolicy=1;
std::function<void()> dropPolicyHook;
float CVAR_GET_FLOAT(const char *name){
    assert(!std::strcmp(name,"mp_dropweapons"));if(dropPolicyHook)dropPolicyHook();return dropPolicy;
}
const int GR_WEAPON_RESPAWN_YES=1,GR_WEAPON_RESPAWN_NO=0;
struct Rules {
    int switches=0;bool multiplayer=true,allowSwitch=true;
    int WeaponShouldRespawn(CBasePlayerItem *){return GR_WEAPON_RESPAWN_YES;}
    BOOL IsMultiplayer(){return multiplayer;}
    BOOL GetNextBestWeapon(CBasePlayer *owner,CBasePlayerItem *){switches++;if(!allowSwitch)return FALSE;owner->m_pActiveItem=nullptr;return TRUE;}
} rules,*g_pGameRules=&rules;
class CWeaponBox : public CBaseEntity {
public:
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    string_t m_rgiszAmmo[MAX_AMMO_SLOTS]={};
    int m_rgAmmo[MAX_AMMO_SLOTS]={};
    BOOL PackWeapon(CBasePlayerItem *);
    BOOL HasWeapon(CBasePlayerItem *);
    int PackAmmoCount(string_t,int);
    int GiveAmmo(int,const char *,int,int *index=nullptr);
    void Kill();
};
CBaseEntity *CreateWeaponDropEntity(const char *,const Vector &,const Vector &,edict_t *);
int MaxAmmoCarry(string_t){return 250;}
void UTIL_Remove(CBaseEntity *entity){entity->pev->flags|=FL_KILLME;}
void REMOVE_ENTITY(edict_t *entry){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
void UTIL_MakeVectors(Vector){globals.v_forward=Vector(1,0,0);}
BOOL CBasePlayer::RemovePlayerItem(CBasePlayerItem *item,bool){
    if(removeHook)removeHook();
    CBasePlayerItem **link=&m_rgpPlayerItems[2];
    while(*link && *link!=item)link=&(*link)->m_pNext;
    if(*link!=item)return FALSE;
    *link=item->m_pNext;
    if(m_pActiveItem==item)m_pActiveItem=nullptr;
    return TRUE;
}
std::vector<std::unique_ptr<CBaseEntity>> world;
bool failAllocation=false,failSpawn=false;
CWeaponBox *lastBox=nullptr;
ACTUAL_CLASS
edict_t *CREATE_NAMED_ENTITY(const char *name){
    if(failAllocation)return nullptr;
    CBaseEntity *entity;
    if(!std::strcmp(name,"weaponbox")){lastBox=new CWeaponBox;entity=lastBox;}
    else {assert(!std::strcmp(name,"weapon_uzi"));entity=new CSvenUzi;}
    entity->pev->classname=name;world.emplace_back(entity);
    edict_t *entry=entity->edict();
    if(createHook)createHook();
    return entry;
}
int DispatchSpawn(edict_t *entry){
    if(!std::strcmp(entry->v.classname,"weapon_uzi"))((CSvenUzi *)entry->pvPrivateData)->Spawn();
    if(spawnHook)spawnHook();
    return failSpawn?-1:0;
}
ACTUAL_METHODS
bool Near(float left,float right){return std::fabs(left-right)<0.001f;}
class StandaloneItem : public CBasePlayerWeapon {
public:
    StandaloneDropResult result=DROP_FAILED;
    int calls=0;
    std::function<StandaloneDropResult()> action;
    StandaloneDropResult DropStandalone()override{
        auto callback=action;
        calls++;
        return callback?callback():result;
    }
};
void SetupStandalone(StandaloneItem &weapon,CBasePlayer &owner){
    owner.m_pActiveItem=&weapon;owner.m_rgpPlayerItems[2]=&weapon;
    weapon.m_pPlayer=&owner;weapon.m_iId=28;weapon.pev->classname="standalone_test";
    owner.pev->weapons=1u<<28;owner.m_rgAmmo[1]=7;
}
void TestStandaloneDrop(){
    assert(!lastBox);
    for(float policy:{-1.0f,0.0f,1.0f})for(const char *name:{"weapon_shockrifle","weapon_minigun","standalone_test"}){
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        weapon.pev->classname=name;dropPolicy=policy;
        char command[64];std::strcpy(command,name);owner.DropPlayerItem(command);
        bool expected=!std::strcmp(name,"weapon_shockrifle") || policy>=1 ||
            (policy==0&&!std::strcmp(name,"weapon_minigun"));
        assert(weapon.calls==int(expected)&&!lastBox&&!owner.m_fWeaponDropInProgress);
        assert(owner.m_rgpPlayerItems[2]==&weapon&&owner.m_rgAmmo[1]==7);
    }
    dropPolicy=1;
    {
        auto *owner=new CBasePlayer;StandaloneItem weapon;SetupStandalone(weapon,*owner);
        char name[]="standalone_test";dropPolicyHook=[&](){delete owner;};
        owner->DropPlayerItem(name);dropPolicyHook=nullptr;
        assert(!weapon.calls&&!lastBox);
    }
    {
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        char name[]="standalone_test";int queries=0;
        dropPolicyHook=[&](){queries++;owner.DropPlayerItem(name);};
        owner.DropPlayerItem(name);dropPolicyHook=nullptr;
        assert(queries==1&&weapon.calls==1&&!lastBox&&!owner.m_fWeaponDropInProgress);
    }
    {
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        weaponstay.value=1;owner.DropPlayerItem(nullptr);weaponstay.value=0;
        rules.multiplayer=false;owner.DropPlayerItem(nullptr);rules.multiplayer=true;
        assert(!weapon.calls&&!lastBox&&!owner.m_fWeaponDropInProgress);
    }
    for(auto result:{CBasePlayerItem::DROP_FAILED,CBasePlayerItem::DROP_SUCCEEDED}){
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        weapon.result=result;int switches=rules.switches;auto size=world.size();
        owner.DropPlayerItem(nullptr);
        assert(weapon.calls==1&&!lastBox&&world.size()==size&&rules.switches==switches);
        assert(owner.m_rgAmmo[1]==7&&owner.pev->weapons==(1u<<28));
        assert(weapon.m_pPlayer==&owner&&owner.m_rgpPlayerItems[2]==&weapon);
        assert(!owner.m_fWeaponDropInProgress);
    }
    {
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        weapon.action=[&](){owner.DropPlayerItem(nullptr);return CBasePlayerItem::DROP_FAILED;};
        owner.DropPlayerItem(nullptr);assert(weapon.calls==1&&!lastBox&&!owner.m_fWeaponDropInProgress);
    }
    for(bool handled:{false,true})for(bool deleteOwner:{false,true}){
        auto *owner=new CBasePlayer;auto *weapon=new StandaloneItem;SetupStandalone(*weapon,*owner);
        weapon->action=[&](){
            if(deleteOwner){delete owner;owner=nullptr;}else {delete weapon;weapon=nullptr;}
            return handled?CBasePlayerItem::DROP_SUCCEEDED:CBasePlayerItem::DROP_NOT_HANDLED;
        };
        owner->DropPlayerItem(nullptr);assert(!lastBox);
        if(owner){assert(!owner->m_fWeaponDropInProgress);delete owner;}
        if(weapon)delete weapon;
    }
    for(int mutation=0;mutation<4;mutation++){
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        weapon.action=[&](){
            if(mutation==0)owner.m_rgpPlayerItems[2]=nullptr;
            if(mutation==1)weapon.m_pPlayer=nullptr;
            if(mutation==2)weapon.m_iId=29;
            if(mutation==3)weapon.entry->serialnumber++;
            return CBasePlayerItem::DROP_NOT_HANDLED;
        };
        owner.DropPlayerItem(nullptr);assert(!lastBox&&!owner.m_fWeaponDropInProgress);
        assert(owner.m_rgAmmo[1]==7);
    }
    {
        CBasePlayer owner;StandaloneItem weapon;SetupStandalone(weapon,owner);
        weapon.result=CBasePlayerItem::DROP_NOT_HANDLED;
        owner.DropPlayerItem(nullptr);
        assert(weapon.calls==1&&lastBox&&lastBox->m_rgpPlayerItems[2]==&weapon);
        assert(!weapon.m_pPlayer&&owner.m_rgAmmo[1]==4&&!(owner.pev->weapons&(1u<<28)));
        assert(!owner.m_fWeaponDropInProgress);
        lastBox->m_rgpPlayerItems[2]=nullptr;
    }
    world.clear();lastBox=nullptr;
}
void Setup(CSvenUzi &weapon,CBasePlayer &owner,bool dual=false){
    globals.time=100;weapon.pev->classname=dual?"weapon_uziakimbo":"weapon_uzi";weapon.Spawn();
    assert(weapon.AddToPlayer(&owner));owner.m_pActiveItem=&weapon;owner.m_rgAmmo[1]=100;
    owner.m_rgpPlayerItems[2]=&weapon;owner.pev->weapons|=1u<<17;
    weapon.m_iClip=32;weapon.m_flNextPrimaryAttack=weapon.m_flNextSecondaryAttack=100;
}
int main(){
    TestStandaloneDrop();
    for(bool dual:{false,true}){
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,dual);ItemInfo info={};weapon.GetItemInfo(&info);
        assert(info.iId==17 && info.iSlot==1 && info.iPosition==3 && info.iMaxClip==32 && info.iMaxAmmo1==250);
        assert(info.iFlags==32 && info.iWeight==(dual?20:15) && !std::strcmp(info.pszName,"weapon_uzi"));
        assert(weapon.Deploy() && animation==(dual?16:4) && Near(weapon.m_flNextPrimaryAttack,dual?101:101.3f));
        assert(weapon.m_fOwnsSecond==dual && weapon.GetWeaponHUDFlags()==(dual?4:0));
        CSave save;CRestore restore;assert(weapon.Save(save) && weapon.Restore(restore));
        CSvenUzi replacement;replacement.Spawn();respawnResult=&replacement;
        CBasePlayerItem *base=&weapon;base->CheckRespawn();
        assert(replacement.m_fAkimbo==dual && replacement.m_fOwnsSecond==dual && replacement.m_iLeftClip==(dual?32:0));
        respawnResult=nullptr;assert(!weapon.Respawn());
        globals.time=102;weapon.PrimaryAttack();assert(weapon.m_iClip==31 && damageGiven==12);
        assert(eventIndex==(dual?43:42) && eventAnimation==(dual?15:5) && bullets==(dual?2:1));
        assert(Near(coneGiven,dual?0.06976f:0.0349f));
        int before=shots;weapon.PrimaryAttack();assert(shots==before);
        globals.time=103;owner.pev->velocity=Vector(1,0,0);weapon.PrimaryAttack();assert(Near(coneGiven,dual?0.08716f:0.05234f));
        globals.time=104;owner.pev->velocity=Vector();owner.pev->flags|=FL_DUCKING;weapon.PrimaryAttack();assert(Near(coneGiven,dual?0.06105f:0.02618f));
        globals.time=105;owner.pev->waterlevel=3;before=shots;weapon.PrimaryAttack();assert(shots==before);
        weapon.Holster();assert(!owner.pev->viewmodel && !owner.pev->weaponmodel);
    }
    for(int right:{0,1,16,31,32})for(int left:{0,1,16,31,32})for(int reserve:{1,31,32,33,64,100})
        for(int side:{0,1})for(int buttons:{0,IN_ATTACK,IN_ATTACK2}){
            CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
            weapon.m_iClip=right;weapon.m_iLeftClip=left;owner.m_rgAmmo[1]=reserve;randomSide=side;
            weapon.Reload();int expectedRight=right,expectedLeft=left,expectedReserve=reserve;
            if(right==32 && left==32){assert(!weapon.m_fInReload);continue;}
            int phase=right==32?11:left==32?10:side?11:10;
            assert(animation==phase && weapon.m_fInReload && owner.m_flNextAttack==UTIL_WeaponTimeBase()+1.8f);
            int queued=weapon.m_iQueuedPhase;
            for(int count=0;count<10;count++){weapon.Reload();weapon.PrimaryAttack();}
            assert(weapon.m_iClip==right && weapon.m_iLeftClip==left && owner.m_rgAmmo[1]==reserve);
            weapon.ItemPostFrame();assert(weapon.m_iClip==right && weapon.m_iLeftClip==left);
            globals.time=101.8f;owner.m_flNextAttack=UTIL_WeaponTimeBase();owner.pev->button=buttons;
            weapon.ItemPostFrame();
            int &first=phase==10?expectedRight:expectedLeft;int amount=std::min(32-first,expectedReserve);first+=amount;expectedReserve-=amount;
            assert(weapon.m_iClip==expectedRight && weapon.m_iLeftClip==expectedLeft && owner.m_rgAmmo[1]==expectedReserve);
            if(queued && !buttons && expectedReserve){
                assert(weapon.m_fInReload && animation==queued && weapon.m_iQueuedPhase==0);
                weapon.ItemPostFrame();assert(owner.m_rgAmmo[1]==expectedReserve);
                globals.time=103.6f;owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.ItemPostFrame();
                int &second=queued==10?expectedRight:expectedLeft;amount=std::min(32-second,expectedReserve);second+=amount;expectedReserve-=amount;
            }
            else if(queued && !buttons && !expectedReserve){
                assert(weapon.m_fInReload && !weapon.m_iQueuedPhase);weapon.ItemPostFrame();
            }
            assert(!weapon.m_fInReload && weapon.m_iClip==expectedRight && weapon.m_iLeftClip==expectedLeft && owner.m_rgAmmo[1]==expectedReserve);
            assert(weapon.m_iClip+weapon.m_iLeftClip+owner.m_rgAmmo[1]==right+left+reserve);
            weapon.ItemPostFrame();assert(owner.m_rgAmmo[1]==expectedReserve);
        }
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner);weapon.m_iClip=1;weapon.Reload();assert(animation==3);
        owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.ItemPostFrame();assert(weapon.m_iClip==32 && owner.m_rgAmmo[1]==69);
        weapon.m_iClip=0;weapon.Reload();weapon.Holster();assert(!weapon.m_fInReload && !weapon.m_iReloadPhase);
    }
    for(int first:{-1,0,1,16,31,32})for(int second:{-1,0,1,16,31,32})for(int flags:{0,4096}){
        CSvenUzi existing,incoming;CBasePlayer owner;Setup(existing,owner);incoming.Spawn();
        incoming.m_iClip=first;incoming.m_iLeftClip=second;incoming.m_iDefaultAmmo=32;incoming.pev->spawnflags=flags;
        int total=std::max(first,0)+std::max(second,0);assert(incoming.AddDuplicate(&existing));
        assert(existing.m_fOwnsSecond && existing.m_fAkimbo && existing.m_iLeftClip==(total?std::min(total,32):32));
        assert(owner.m_rgAmmo[1]==100+(flags?32+std::max(total-32,0):0));
        assert(existing.GetWeaponHUDFlags()==4 && existing.GetSecondaryClip()==existing.m_iLeftClip);
        globals.time=102;existing.SecondaryAttack();assert(!existing.m_fAkimbo && existing.m_fOwnsSecond && !existing.GetWeaponHUDFlags());
        globals.time=104;existing.m_iClip=0;existing.m_iLeftClip=7;owner.m_rgAmmo[1]=0;existing.SecondaryAttack();
        assert(existing.m_iClip==7 && existing.m_iLeftClip==0 && existing.m_fAkimbo);
    }
    for(int mode=0;mode<3;mode++){
        CBasePlayer owner;CSvenUzi *weapon=new CSvenUzi;Setup(*weapon,owner,true);
        auto destroy=[&](){delete weapon;weapon=nullptr;};
        if(mode==0)eventHook=destroy;else if(mode==1)bulletHook=destroy;else poseHook=destroy;
        weapon->PrimaryAttack();assert(!weapon);eventHook=nullptr;bulletHook=nullptr;poseHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenUzi *weapon=new CSvenUzi;Setup(*weapon,owner,true);weapon->m_iClip=weapon->m_iLeftClip=0;
        weapon->Reload();globals.time=102;owner.m_flNextAttack=UTIL_WeaponTimeBase();
        animationHook=[&](){delete weapon;weapon=nullptr;};weapon->ItemPostFrame();assert(!weapon);animationHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenUzi *weapon=new CSvenUzi;Setup(*weapon,owner);
        soundHook=[&](){delete weapon;weapon=nullptr;};weapon->Deploy();assert(!weapon);soundHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenUzi existing;Setup(existing,owner);CSvenUzi *incoming=new CSvenUzi;incoming->Spawn();incoming->pev->spawnflags=4096;
        grantHook=[&](){delete incoming;incoming=nullptr;};assert(!incoming->AddDuplicate(&existing));assert(!incoming);grantHook=nullptr;
    }
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);weapon.m_iClip=0;weapon.Reload();owner.alive=false;weapon.ItemPostFrame();assert(!weapon.m_fInReload);
        owner.alive=true;owner.entry->serialnumber++;int before=shots;weapon.PrimaryAttack();assert(shots==before);
    }
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner);CRestore restore;
        weapon.m_iLeftClip=33;assert(!weapon.Restore(restore));weapon.m_iLeftClip=0;
        weapon.m_iReloadPhase=99;assert(!weapon.Restore(restore));weapon.m_iReloadPhase=0;
        weapon.m_fAkimbo=TRUE;assert(!weapon.Restore(restore));weapon.m_fAkimbo=FALSE;
        for(int index:{-1,32,INT_MAX}){weapon.m_iPrimaryAmmoType=index;weapon.Reload();assert(!weapon.m_fInReload);}
        weapon.m_iPrimaryAmmoType=1;weapon.m_flDamageOverride=32;
        for(float value:{-1.0f,std::numeric_limits<float>::infinity(),std::numeric_limits<float>::quiet_NaN()}){
            globals.time+=1;sk_plr_uzi.value=value;weapon.PrimaryAttack();assert(damageGiven==32);
        }
        globals.time+=1;sk_plr_uzi.value=std::numeric_limits<float>::max();weapon.PrimaryAttack();assert(damageGiven==INT_MAX);
        sk_plr_uzi.value=12.75f;
    }
    for(int right:{0,1,16,32})for(int left:{0,1,17,32})for(int reserve:{0,1,9,250})
        for(bool active:{false,true})for(bool dual:{false,true}){
            world.clear();lastBox=nullptr;
            CSvenUzi weapon;CBasePlayer owner;CBasePlayerWeapon other;Setup(weapon,owner,true);
            weapon.m_iClip=right;weapon.m_iLeftClip=left;weapon.SetMode(dual);owner.m_rgAmmo[1]=reserve;
            if(!active)owner.m_pActiveItem=&other;
            int switches=rules.switches;char name[]="weapon_uzi";owner.DropPlayerItem(name);
            assert(lastBox && lastBox->m_rgpPlayerItems[2]);
            auto *dropped=(CSvenUzi *)lastBox->m_rgpPlayerItems[2];
            bool normalize=!right && left>0 && !reserve;
            assert(dropped!=&weapon && dropped->m_iClip==(normalize?0:left) && !dropped->m_iDefaultAmmo);
            assert(!dropped->m_fOwnsSecond && !dropped->m_fAkimbo && !dropped->m_pPlayer);
            assert(weapon.m_iClip==(normalize?left:right) && !weapon.m_iLeftClip && !weapon.m_fOwnsSecond && !weapon.m_fAkimbo);
            assert(owner.m_rgpPlayerItems[2]==&weapon && weapon.m_pPlayer==&owner && (owner.pev->weapons&(1u<<17)));
            assert(owner.m_rgAmmo[1]==reserve-reserve/2 && lastBox->m_rgAmmo[1]==reserve/2);
            assert(rules.switches==switches && !owner.m_fWeaponDropInProgress);
            assert(owner.m_pActiveItem==(active?&weapon:&other));
            if(active && (right || left || reserve))assert(animation==6 && Near(weapon.m_flNextPrimaryAttack,101.3f));
            owner.m_pActiveItem=&weapon;
            assert(dropped->AddDuplicate(&weapon) && weapon.m_fOwnsSecond && weapon.m_fAkimbo);
            assert(weapon.m_iClip+weapon.m_iLeftClip==right+left+((normalize || !left)?32:0));
        }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        failAllocation=true;owner.DropPlayerItem(nullptr);failAllocation=false;
        assert(!lastBox && weapon.m_fOwnsSecond && owner.m_rgAmmo[1]==100 && !owner.m_fWeaponDropInProgress);
        failSpawn=true;owner.DropPlayerItem(nullptr);failSpawn=false;
        assert(lastBox && lastBox->entry->free && weapon.m_fOwnsSecond && !owner.m_fWeaponDropInProgress);
    }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        createHook=[](){failAllocation=true;};owner.DropPlayerItem(nullptr);createHook=nullptr;failAllocation=false;
        assert(lastBox && (lastBox->pev->flags&FL_KILLME));
        assert(weapon.m_fOwnsSecond && weapon.m_iLeftClip==32 && owner.m_rgAmmo[1]==100);
    }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        createHook=[&](){owner.DropPlayerItem(nullptr);};owner.DropPlayerItem(nullptr);createHook=nullptr;
        assert(world.size()==2 && !weapon.m_fOwnsSecond && !owner.m_fWeaponDropInProgress);
    }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner);
        owner.m_rgAmmo[1]=9;owner.DropPlayerItem(nullptr);
        assert(!weapon.m_pPlayer && !owner.m_rgpPlayerItems[2] && !(owner.pev->weapons&(1u<<17)));
        assert(lastBox->m_rgpPlayerItems[2]==&weapon && lastBox->m_rgAmmo[1]==4 && owner.m_rgAmmo[1]==5);
    }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner);
        rules.allowSwitch=false;owner.DropPlayerItem(nullptr);rules.allowSwitch=true;
        assert(weapon.m_pPlayer==&owner && lastBox && (lastBox->pev->flags&FL_KILLME) && owner.m_rgAmmo[1]==100);
        weapon.m_pNext=&weapon;owner.m_pActiveItem=nullptr;char missing[]="missing";owner.DropPlayerItem(missing);
        assert(!owner.m_fWeaponDropInProgress);weapon.m_pNext=nullptr;
    }
    world.clear();lastBox=nullptr;
    for(bool killOwner:{false,true})for(bool cloning:{false,true})for(bool spawning:{false,true}){
        CBasePlayer *owner=new CBasePlayer;CSvenUzi *weapon=new CSvenUzi;Setup(*weapon,*owner,true);
        auto destroy=[&](){
            bool isClone=!std::strcmp(world.back()->pev->classname,"weapon_uzi");
            if(isClone!=cloning)return;
            if(killOwner){delete owner;owner=nullptr;}else {delete weapon;weapon=nullptr;}
        };
        if(spawning)spawnHook=destroy;else createHook=destroy;
        owner->DropPlayerItem(nullptr);createHook=spawnHook=nullptr;
        assert(lastBox && (lastBox->pev->flags&FL_KILLME));
        if(owner){assert(!owner->m_fWeaponDropInProgress && owner->m_rgAmmo[1]==100);delete owner;}
        if(weapon){assert(weapon->m_fOwnsSecond && weapon->m_iLeftClip==32);delete weapon;}
        world.clear();lastBox=nullptr;
    }
    for(bool strip:{false,true}){
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        spawnHook=[&](){
            if(std::strcmp(world.back()->pev->classname,"weapon_uzi"))return;
            if(strip)owner.m_rgpPlayerItems[2]=nullptr;
            else owner.m_rgAmmo[1]++;
        };
        owner.DropPlayerItem(nullptr);spawnHook=nullptr;
        assert(weapon.m_fOwnsSecond && weapon.m_iLeftClip==32 && !owner.m_fWeaponDropInProgress);
        assert(lastBox && (lastBox->pev->flags&FL_KILLME));
        world.clear();lastBox=nullptr;
    }
    for(bool killOwner:{false,true}){
        CBasePlayer *owner=new CBasePlayer;CSvenUzi *weapon=new CSvenUzi;Setup(*weapon,*owner,true);
        soundHook=[&](){if(killOwner){delete owner;owner=nullptr;}else {delete weapon;weapon=nullptr;}};
        owner->DropPlayerItem(nullptr);soundHook=nullptr;
        assert(lastBox && lastBox->m_rgpPlayerItems[2] && !(lastBox->pev->flags&FL_KILLME));
        if(owner){assert(!owner->m_fWeaponDropInProgress && owner->m_rgAmmo[1]==50);delete owner;}
        if(weapon){assert(!weapon->m_fOwnsSecond);delete weapon;}
        world.clear();lastBox=nullptr;
    }
    for(bool killOwner:{false,true})for(bool dropping:{false,true}){
        CBasePlayer *owner=new CBasePlayer;CSvenUzi *weapon=new CSvenUzi;Setup(*weapon,*owner,true);
        animationHook=[&](){if(killOwner){delete owner;owner=nullptr;}else {delete weapon;weapon=nullptr;}};
        if(dropping)owner->DropPlayerItem(nullptr);else assert(!weapon->Deploy());
        animationHook=nullptr;
        if(dropping)assert(lastBox && lastBox->m_rgpPlayerItems[2] && !(lastBox->pev->flags&FL_KILLME));
        if(owner){assert(!owner->m_fWeaponDropInProgress);delete owner;}
        if(weapon)delete weapon;
        world.clear();lastBox=nullptr;
    }
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        spawnHook=[](){if(!std::strcmp(world.back()->pev->classname,"weapon_uzi"))world.back().reset();};
        owner.DropPlayerItem(nullptr);spawnHook=nullptr;
        assert(weapon.m_fOwnsSecond && lastBox && (lastBox->pev->flags&FL_KILLME));
    }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        createHook=[](){
            if(std::strcmp(world.back()->pev->classname,"weaponbox"))return;
            for(int index=1;index<MAX_AMMO_SLOTS;index++){lastBox->m_rgiszAmmo[index]="other";lastBox->m_rgAmmo[index]=250;}
        };
        owner.DropPlayerItem(nullptr);createHook=nullptr;
        assert(!weapon.m_fOwnsSecond && owner.m_rgAmmo[1]==100 && !(lastBox->pev->flags&FL_KILLME));
    }
    world.clear();lastBox=nullptr;
    {
        CSvenUzi weapon;CBasePlayer owner;Setup(weapon,owner,true);
        for(int ammo:{-1,MAX_AMMO_SLOTS,INT_MAX}){
            weapon.m_iPrimaryAmmoType=ammo;owner.DropPlayerItem(nullptr);
            assert(weapon.m_fOwnsSecond && weapon.m_iLeftClip==32 && owner.m_rgAmmo[1]==100);
            world.clear();lastBox=nullptr;
        }
        weapon.m_iPrimaryAmmoType=1;weaponstay.value=1;owner.DropPlayerItem(nullptr);weaponstay.value=0;
        assert(!lastBox && weapon.m_fOwnsSecond);
        rules.multiplayer=false;owner.DropPlayerItem(nullptr);rules.multiplayer=true;assert(!lastBox);
    }
    {
        CBasePlayer owner;CBasePlayerWeapon weapon;
        owner.m_pActiveItem=&weapon;owner.m_rgpPlayerItems[2]=&weapon;weapon.m_pPlayer=&owner;weapon.m_iId=40;
        owner.m_rgAmmo[1]=7;owner.DropPlayerItem(nullptr);
        assert(!weapon.m_pPlayer && owner.m_rgAmmo[1]==4 && !owner.m_fWeaponDropInProgress);
    }
    world.clear();lastBox=nullptr;
}
