#include <cassert>
#include <cmath>
#include <climits>
#include <cstring>
#include <functional>
#include <memory>
#include <vector>
#include <algorithm>
#define Q_min std::min
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_AMMO_SLOTS 32
#define MAX_ITEM_TYPES 6
#define MAX_WEAPONS 64
#define FL_KILLME (1<<30)
#define FL_DUCKING 16384
#define MOVETYPE_FLY 5
#define PFLAG_ONBARNACLE 4
#define IN_ATTACK 1
#define IN_ATTACK2 2048
#define IN_RELOAD 8192
#define IN_ALT1 16384
#define ITEM_FLAG_NOAUTOSWITCHEMPTY 2
#define ITEM_FLAG_NOAUTORELOAD 1
#define PLAYER_ATTACK1 5
#define WEAPON_NOCLIP -1
#define MSG_ONE 1
#define FEV_RELIABLE 2
#define FEV_UPDATE 8
#define BULLET_PLAYER_556 11
#define MAKE_STRING(value) (value)
#define STRING(value) (value)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
#define ENT(vars) ((vars)->home)
#define ARRAYSIZE(array) (int)(sizeof(array)/sizeof(array[0]))
#define FBitSet(value,mask) ((value)&(mask))
#define FClassnameIs(vars,name) (!std::strcmp((vars)->classname,(name)))
#define LINK_ENTITY_TO_CLASS(...)
struct Vector {
    float x,y,z;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
    float Length()const{return std::sqrt(x*x+y*y+z*z);}
};
const Vector g_vecZero;
const float AUTOAIM_5DEGREES=0.0871557427f;
class CBaseEntity;
class CBasePlayer;
class CBasePlayerItem;
struct edict_t;
struct Vars {
    int flags=0,body=0,waterlevel=0,movetype=3,button=0,weaponanim=0;
    float dmg=0,maxspeed=270,gravity=1,friction=1,fuser4=0;
    const char *classname="weapon_minigun",*model=nullptr,*weaponmodel=nullptr,*viewmodel=nullptr;
    edict_t *owner=nullptr,*home=nullptr;
    Vector velocity;
};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
class CBaseEntity {
public:
    edict_t *entry;Vars *pev;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    edict_t *edict(){return entry;}
};
ACTUAL_HANDLES
struct Globals {float time=100;} globals,*gpGlobals=&globals;
float UTIL_WeaponTimeBase(){return CLIENT_WEAPONS?0:gpGlobals->time;}
float UTIL_SharedRandomFloat(int,float low,float){return low;}
void PRECACHE_MODEL(const char *){}
void PRECACHE_SOUND(const char *){}
int PRECACHE_EVENT(int,const char *name){return !std::strcmp(name,"events/minigun.sc")?42:43;}
void SET_MODEL(edict_t *entry,const char *model){entry->v.model=model;}
int gmsgWeapPickup=12,pickups=0,shots=0,events=0,dry=0,animation=-1,mode=-1,flagsGiven=-1,damageGiven=-1;
float coneGiven=0;
std::function<void()> eventHook,bulletHook,animationHook,poseHook,speedHook;
struct Engine {
    void (*pfnSetClientMaxspeed)(edict_t *,float)=[](edict_t *entry,float value){entry->v.maxspeed=value;if(speedHook)speedHook();};
} g_engfuncs;
#define MESSAGE_BEGIN(...) do {} while(0)
#define WRITE_SHORT(value) do {assert((value)==21);pickups++;} while(0)
#define MESSAGE_END() do {} while(0)
void Event(int flags,edict_t *,int event,float delay,float *,float *,float first,float second,int firstInt,int secondInt,int firstBool,int lastBool){
    assert(!delay && !first && !second && !secondInt && !firstBool && !lastBool);
    assert(event==42 || event==43);events++;mode=event==42?-1:firstInt;flagsGiven=flags;if(eventHook)eventHook();
}
#define PLAYBACK_EVENT_FULL(...) Event(__VA_ARGS__)
class CBasePlayer : public CBaseEntity {
public:
    bool alive=true,observer=false;
    int m_rgAmmo[MAX_AMMO_SLOTS]={},random_seed=57,m_iWeaponVolume=0;
    unsigned int m_afPhysicsFlags=0;
    float m_flNextAttack=0;
    float m_flWeaponBaseSpeed=0,m_flWeaponAppliedSpeed=0,m_flWeaponBaseJump=0;
    BOOL m_fWeaponSpeedApplied=FALSE,m_fWeaponJumpApplied=FALSE;
    CBasePlayerItem *m_pActiveItem=nullptr,*m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    char m_szAnimExtention[32]={};
    int AddPlayerItem(CBasePlayerItem *);
    void UpdateWeaponMovement();
    BOOL FBecomeProne();
    void BarnacleVictimReleased();
    void SwitchWeapon(CBasePlayerItem *item){m_pActiveItem=item;}
    BOOL IsAlive(){return alive;}
    BOOL IsObserver(){return observer;}
    void TabulateAmmo(){}
    void SetAnimation(int value){assert(value==PLAYER_ATTACK1);if(poseHook)poseHook();}
    Vector GetGunPosition(){return Vector();}
    Vector GetAutoaimVector(float angle){assert(angle==AUTOAIM_5DEGREES);return Vector(1,0,0);}
    Vector FireBulletsPlayer(int count,Vector,Vector,Vector cone,float distance,int bullet,int tracer,int damage,Vars *,int seed){
        assert(count==2 && distance==4096 && bullet==BULLET_PLAYER_556 && !tracer && seed==random_seed);
        shots++;coneGiven=cone.x;damageGiven=damage;if(bulletHook)bulletHook();return Vector();
    }
};
struct ItemInfo {const char *pszName,*pszAmmo1,*pszAmmo2;int iMaxAmmo1,iMaxAmmo2,iMaxClip,iSlot,iPosition,iId,iFlags,iWeight;};
using TYPEDESCRIPTION=int;
#define DEFINE_FIELD(...) 0
struct CSave {int WriteFields(const char *,void *,int *,int count){assert(count==8);return 1;}};
struct CRestore {int ReadFields(const char *,void *,int *,int count){assert(count==8);return 1;}};
class CBasePlayerItem : public CBaseEntity {
public:
    int m_iId=0,slot=0;
    CBasePlayer *m_pPlayer=nullptr;
    CBasePlayerItem *m_pNext=nullptr;
    virtual int iItemSlot(){return slot;}
    virtual int AddToPlayer(CBasePlayer *player){m_pPlayer=player;return 1;}
    virtual int AddDuplicate(CBasePlayerItem *){return 0;}
    virtual float GetMovementSpeedReduction() const {return 0;}
    virtual BOOL BlocksJump() const {return FALSE;}
    void CheckRespawn(){}
    void UpdateItemInfo(){}
    void Kill(){pev->flags|=FL_KILLME;}
};
int gEvilImpulse101=0;
struct Rules {
    std::function<BOOL(CBasePlayer *,CBasePlayerItem *)> switchHook;
    void PlayerGotWeapon(CBasePlayer *,CBasePlayerItem *){}
    BOOL FShouldSwitchWeapon(CBasePlayer *,CBasePlayerItem *){return FALSE;}
    BOOL GetNextBestWeapon(CBasePlayer *owner,CBasePlayerItem *item){return switchHook?switchHook(owner,item):FALSE;}
} rules,*g_pGameRules=&rules;
class CBasePlayerWeapon : public CBasePlayerItem {
public:
    int m_iClip=0,m_iDefaultAmmo=0,m_iPrimaryAmmoType=1,m_iSecondaryAmmoType=-1,m_fInReload=0,m_fFireOnEmpty=0;
    float m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0,m_flNextTertiaryAttack=0,m_flTimeWeaponIdle=0,m_flLastFireTime=0;
    virtual int Save(CSave &){return 1;}
    virtual int Restore(CRestore &){return 1;}
    virtual BOOL CanDeploy(){return m_pPlayer && m_iPrimaryAmmoType>0 && m_iPrimaryAmmoType<MAX_AMMO_SLOTS && m_pPlayer->m_rgAmmo[m_iPrimaryAmmoType]>0;}
    virtual BOOL UseDecrement(){return FALSE;}
    virtual BOOL ShouldWeaponIdle(){return FALSE;}
    virtual BOOL IsUseable(){return CanDeploy();}
    virtual int PrimaryAmmoIndex(){return m_iPrimaryAmmoType;}
    virtual int SecondaryAmmoIndex(){return m_iSecondaryAmmoType;}
    const char *pszAmmo1(){return "556";}
    const char *secondaryName=nullptr;
    const char *pszAmmo2(){return secondaryName;}
    int iMaxClip(){return m_iId==21?WEAPON_NOCLIP:30;}
    int metadataFlags=0x46;
    int iFlags(){return metadataFlags;}
    virtual void PrimaryAttack(){}
    virtual void SecondaryAttack(){}
    virtual void TertiaryAttack(){}
    virtual void Reload(){}
    virtual void WeaponIdle(){}
    void ItemPostFrame();
    int TransferReloadAmmo(int,int &,int);
    void SendWeaponAnim(int value,int=1,int=0){animation=value;m_pPlayer->pev->weaponanim=value;if(animationHook)animationHook();}
    void FallInit(){}
    void PlayEmptySound(){dry++;}
    void ResetEmptySound(){}
    BOOL DefaultDeploy(const char *,const char *,int,const char *,int=0,int=0);
};
ACTUAL_CLASS
ACTUAL_METHODS
class DispatchProbe : public CBasePlayerWeapon {
public:
    BOOL predicted=FALSE,idleAfter=FALSE,usable=TRUE;
    char action=0;
    int observedButtons=0;
    std::function<void()> callback;
    DispatchProbe(CBasePlayer &owner){m_pPlayer=&owner;owner.m_pActiveItem=this;m_iId=1;m_iClip=1;}
    void Act(char value){action=value;observedButtons=m_pPlayer->pev->button;auto hook=callback;if(hook)hook();}
    BOOL UseDecrement(){return predicted;}
    BOOL IsUseable(){return usable;}
    BOOL ShouldWeaponIdle(){return idleAfter;}
    void PrimaryAttack(){Act('P');}
    void SecondaryAttack(){Act('S');}
    void TertiaryAttack(){Act('T');}
    void Reload(){Act('R');}
    void WeaponIdle(){Act('I');}
};
bool Near(float left,float right){return std::fabs(left-right)<0.001f;}
void Setup(CSvenMinigun &weapon,CBasePlayer &owner){
    globals.time=100;weapon.Spawn();assert(owner.AddPlayerItem(&weapon));owner.m_pActiveItem=&weapon;
    owner.m_rgAmmo[1]=100;assert(weapon.Deploy());
    globals.time=102;
}
int main(){
    for(int prediction:{0,1})for(int keys=0;keys<16;keys++)for(int ready=0;ready<8;ready++){
        CBasePlayer owner;DispatchProbe weapon(owner);globals.time=100;weapon.predicted=prediction;
        bool predicted=CLIENT_WEAPONS && prediction;
        int buttons=(keys&1?IN_ATTACK:0)|(keys&2?IN_ATTACK2:0)|(keys&4?IN_ALT1:0)|(keys&8?IN_RELOAD:0);
        owner.pev->button=buttons;
        weapon.m_flNextPrimaryAttack=(ready&1)?(predicted?-0.1f:99):(predicted?0.1f:101);
        weapon.m_flNextSecondaryAttack=(ready&2)?(predicted?-0.1f:99):(predicted?0.1f:101);
        weapon.m_flNextTertiaryAttack=(ready&4)?(predicted?-0.1f:99):(predicted?0.1f:101);
        char expected=keys&2 && ready&2?'S':keys&1 && ready&1?'P':keys&4 && ready&4?'T':keys&8?'R':!(keys&7)?'I':0;
        int expectedButtons=buttons&~(expected=='S'?IN_ATTACK2:expected=='T'?IN_ALT1:0);
        weapon.ItemPostFrame();assert(weapon.action==expected && owner.pev->button==expectedButtons);
        if(expected)assert(weapon.observedButtons==expectedButtons);
    }
    for(char action:{'P','S','T','R','I'})for(bool killOwner:{false,true}){
        CBasePlayer *owner=new CBasePlayer;DispatchProbe *weapon=new DispatchProbe(*owner);
        globals.time=100;
        owner->pev->button=action=='P'?IN_ATTACK:action=='S'?IN_ATTACK2:action=='T'?IN_ALT1:action=='R'?IN_RELOAD:0;
        weapon->callback=[&](){if(killOwner){delete owner;owner=nullptr;}else {delete weapon;weapon=nullptr;}};
        weapon->ItemPostFrame();
        if(owner)delete owner;if(weapon)delete weapon;
    }
    {
        CBasePlayer owner;DispatchProbe weapon(owner);owner.pev->button=IN_ATTACK;
        weapon.callback=[&](){owner.m_pActiveItem=nullptr;};weapon.idleAfter=TRUE;
        weapon.ItemPostFrame();assert(weapon.action=='P');
        owner.m_pActiveItem=&weapon;weapon.callback=[&](){owner.entry->serialnumber++;};
        weapon.ItemPostFrame();assert(weapon.action=='P');
    }
    {
        CBasePlayer owner;DispatchProbe weapon(owner);owner.pev->button=IN_ATTACK;
        weapon.m_iId=MAX_WEAPONS;weapon.ItemPostFrame();assert(!weapon.action);
        weapon.m_iId=1;weapon.m_pPlayer=nullptr;weapon.ItemPostFrame();assert(!weapon.action);
        weapon.m_pPlayer=&owner;owner.alive=false;weapon.ItemPostFrame();assert(!weapon.action);
    }
    for(int ammo:{-1,MAX_AMMO_SLOTS,INT_MAX}){
        CBasePlayer owner;DispatchProbe weapon(owner);owner.pev->button=IN_ATTACK2;
        weapon.secondaryName="secondary";weapon.m_iSecondaryAmmoType=ammo;weapon.ItemPostFrame();
        assert(weapon.action=='S' && weapon.m_fFireOnEmpty);
        weapon.m_fFireOnEmpty=0;weapon.m_iId=21;weapon.m_iClip=WEAPON_NOCLIP;
        weapon.m_iPrimaryAmmoType=ammo;owner.pev->button=IN_ATTACK;weapon.ItemPostFrame();
        assert(weapon.action=='P' && weapon.m_fFireOnEmpty);
    }
    for(int prediction:{0,1}){
        CBasePlayer owner;DispatchProbe weapon(owner),next(owner);owner.m_pActiveItem=&weapon;
        globals.time=100;weapon.predicted=prediction;weapon.usable=FALSE;weapon.metadataFlags=0;
        weapon.m_flNextPrimaryAttack=CLIENT_WEAPONS&&prediction?-0.1f:99;
        rules.switchHook=[&](CBasePlayer *player,CBasePlayerItem *item){assert(player==&owner && item==&weapon);owner.m_pActiveItem=&next;return TRUE;};
        weapon.ItemPostFrame();rules.switchHook=nullptr;
        assert(owner.m_pActiveItem==&next && !weapon.action);
        assert(Near(weapon.m_flNextPrimaryAttack,(CLIENT_WEAPONS&&prediction?0:100)+0.3f));
    }
    for(int prediction:{0,1})for(float delta:{0.0f,0.0005f,-0.0005f,INFINITY,NAN}){
        CBasePlayer owner;DispatchProbe weapon(owner);globals.time=100;weapon.predicted=prediction;
        owner.pev->button=IN_ALT1;float base=CLIENT_WEAPONS&&prediction?0:100;
        weapon.m_flNextTertiaryAttack=base+delta;weapon.ItemPostFrame();
        assert(weapon.action==((std::isfinite(delta)&&delta<=0)?'T':0));
    }
    {
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);
        owner.pev->button=IN_ALT1;weapon.ItemPostFrame();
        assert(!(owner.pev->button&IN_ALT1) && weapon.m_fSpinning && mode==1 && Near(weapon.m_flNextSecondaryAttack,102.9f));
        int before=events;globals.time=102.5f;owner.pev->button=IN_ALT1;weapon.ItemPostFrame();
        assert(events==before && weapon.m_fSpinning);
        globals.time=103;owner.pev->button=IN_ALT1;weapon.ItemPostFrame();assert(mode==0 && animation==8);
        globals.time=104;owner.pev->button=IN_ATTACK;int fired=shots;weapon.ItemPostFrame();assert(shots==fired+1);
        owner.pev->button=0;globals.time=105;weapon.ItemPostFrame();assert(!weapon.m_fSpinning && mode==2);
    }
    {
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);ItemInfo info={};weapon.GetItemInfo(&info);
        assert(info.iId==21 && info.iMaxClip==-1 && info.iSlot==9 && info.iPosition==1 && info.iFlags==0x46 && info.iWeight==25);
        assert(!std::strcmp(info.pszAmmo1,"556") && info.iMaxAmmo1==600 && !info.pszAmmo2);
        assert(weapon.iItemSlot()==4 && owner.m_rgpPlayerItems[4]==&weapon && weapon.m_iDefaultAmmo==400);
        assert(!weapon.UseDecrement() && !weapon.ShouldWeaponIdle());
        CSave save;CRestore restore;assert(weapon.Save(save) && weapon.Restore(restore));
        assert(animation==4 && Near(weapon.m_flNextPrimaryAttack,102));
        assert(owner.pev->maxspeed==181 && owner.pev->fuser4==1);
        weapon.PrimaryAttack();assert(weapon.m_fSpinning && mode==1 && flagsGiven==10 && animation==6 && Near(weapon.m_flNextPrimaryAttack,103));
        assert(owner.pev->maxspeed==90 && owner.pev->fuser4==1);
        int before=shots;globals.time=102.99f;weapon.PrimaryAttack();assert(shots==before);
        globals.time=103;weapon.PrimaryAttack();assert(shots==before+1 && owner.m_rgAmmo[1]==99 && animation==9 && flagsGiven==0);
        assert(owner.pev->maxspeed==3);
        assert(Near(coneGiven,0.06105f) && Near(weapon.m_flNextPrimaryAttack,103.06f));
        globals.time=103.03f;weapon.PrimaryAttack();assert(shots==before+1);
        globals.time=103.07f;owner.pev->velocity=Vector(1,0,0);weapon.PrimaryAttack();assert(Near(coneGiven,0.08716f) && Near(weapon.m_flNextPrimaryAttack,103.12f));
        globals.time=104;owner.pev->velocity=Vector();owner.pev->flags=FL_DUCKING;weapon.PrimaryAttack();assert(Near(coneGiven,0.04362f) && Near(weapon.m_flNextPrimaryAttack,104.06f));
        globals.time=104.1f;weapon.WeaponIdle();assert(!weapon.m_fSpinning && mode==2 && flagsGiven==10 && Near(weapon.m_flNextPrimaryAttack,104.6f));
        assert(owner.pev->maxspeed==181);
        globals.time=106.1f;weapon.WeaponIdle();assert(animation==0 && Near(weapon.m_flTimeWeaponIdle,116.1f));
        weapon.Holster();assert(!owner.pev->viewmodel && Near(owner.m_flNextAttack,UTIL_WeaponTimeBase()+0.5f));
        assert(owner.pev->maxspeed==270 && owner.pev->fuser4==0);
    }
    for(int reserve:{0,1,100,600}){
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);owner.m_rgAmmo[1]=reserve;
        weapon.SecondaryAttack();assert(weapon.m_fSpinning && mode==1 && flagsGiven==2 && Near(weapon.m_flNextPrimaryAttack,102.9f));
        globals.time=103;weapon.SecondaryAttack();assert(mode==0 && flagsGiven==2 && animation==8 && Near(weapon.m_flNextSecondaryAttack,103.4f));
        globals.time=104;int before=shots;weapon.PrimaryAttack();
        assert(shots==before+(reserve?1:0) && owner.m_rgAmmo[1]==(reserve?reserve-1:0));
        if(!reserve)assert(mode==0 && Near(weapon.m_flTimeWeaponIdle,104.06f));
        int ammo=owner.m_rgAmmo[1];weapon.Reload();assert(owner.m_rgAmmo[1]==ammo && !weapon.m_fInReload);
    }
    for(int unrelated:{0,64,128})for(int restriction:{1,2}){
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);
        owner.m_afPhysicsFlags=unrelated;
        if(restriction==1)owner.pev->waterlevel=3;else owner.pev->movetype=MOVETYPE_FLY;
        int before=shots;weapon.PrimaryAttack();assert(shots==before && !weapon.m_fSpinning && Near(weapon.m_flNextPrimaryAttack,102.15f));
        weapon.SecondaryAttack();assert(Near(weapon.m_flNextSecondaryAttack,102.15f));
    }
    for(bool secondary:{false,true})for(bool submerged:{false,true}){
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);
        owner.m_afPhysicsFlags=128;assert(owner.FBecomeProne());
        assert(owner.m_afPhysicsFlags==(128|PFLAG_ONBARNACLE));
        owner.pev->movetype=MOVETYPE_FLY;owner.pev->waterlevel=submerged?3:0;
        int before=events;
        if(secondary)weapon.SecondaryAttack();else weapon.PrimaryAttack();
        if(submerged){
            assert(events==before && !weapon.m_fSpinning);
            assert(Near(secondary?weapon.m_flNextSecondaryAttack:weapon.m_flNextPrimaryAttack,102.15f));
        }else{
            assert(events==before+1 && weapon.m_fSpinning && mode==1 && animation==6);
            globals.time=104;int fired=shots;weapon.PrimaryAttack();
            assert(shots==fired+1 && owner.m_rgAmmo[1]==99);
        }
        owner.BarnacleVictimReleased();assert(owner.m_afPhysicsFlags==128);
        globals.time=106;int fired=shots;weapon.PrimaryAttack();
        assert(shots==fired && !weapon.m_fSpinning && Near(weapon.m_flNextPrimaryAttack,106.15f));
        owner.pev->waterlevel=0;owner.pev->movetype=3;
        globals.time=107;weapon.PrimaryAttack();assert(weapon.m_fSpinning && mode==1);
        owner.alive=false;owner.UpdateWeaponMovement();assert(owner.pev->fuser4==0 && owner.pev->maxspeed==270);
    }
    for(bool killOwner:{false,true})for(int boundary:{0,1,2,3,4}){
        CBasePlayer *owner=new CBasePlayer;CSvenMinigun *weapon=new CSvenMinigun;Setup(*weapon,*owner);
        auto destroy=[&](){if(killOwner){delete owner;owner=nullptr;}else {delete weapon;weapon=nullptr;}};
        if(boundary==0)eventHook=destroy;
        if(boundary==1)animationHook=destroy;
        if(boundary==2)bulletHook=destroy;
        if(boundary==3)poseHook=destroy;
        if(boundary==4)speedHook=destroy;
        if(boundary==2 || boundary==3)weapon->m_fSpinning=TRUE;
        weapon->PrimaryAttack();eventHook=animationHook=bulletHook=poseHook=speedHook=nullptr;
        if(owner)delete owner;if(weapon)delete weapon;
    }
    for(int slot:{-1,6,INT_MAX}){
        CBasePlayer owner;CBasePlayerItem item;item.slot=slot;
        assert(!owner.AddPlayerItem(&item) && !item.m_pPlayer);
    }
    {
        CBasePlayer owner;assert(!owner.AddPlayerItem(nullptr));
        CBasePlayerItem first,second;first.slot=second.slot=3;first.pev->classname="first";second.pev->classname="second";
        assert(owner.AddPlayerItem(&first) && owner.AddPlayerItem(&second));
        assert(owner.m_rgpPlayerItems[3]==&second && second.m_pNext==&first);
    }
    {
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);owner.alive=false;int before=events;weapon.PrimaryAttack();assert(events==before);
        owner.UpdateWeaponMovement();assert(owner.pev->maxspeed==270 && owner.pev->fuser4==0);
        owner.alive=true;owner.entry->serialnumber++;weapon.SecondaryAttack();assert(events==before);
    }
    for(float base:{0.0f,1.0f,100.0f,270.0f,1000.0f})for(float friction:{0.5f,1.0f,2.0f,4.0f}){
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);
        owner.pev->maxspeed=base;owner.m_fWeaponSpeedApplied=FALSE;owner.pev->friction=friction;
        owner.pev->gravity=7;
        for(int state:{3,1,2,3,3,1,2}){
            assert(weapon.Movement(state));
            float expected=std::ceil(base*(1.0f-weapon.GetMovementSpeedReduction()));
            if(friction>1)expected=std::ceil(expected/friction);
            for(int repeat=0;repeat<50;repeat++){owner.UpdateWeaponMovement();assert(owner.pev->maxspeed==expected && owner.pev->fuser4==1);}
        }
        weapon.Holster();assert(owner.pev->maxspeed==base && owner.pev->fuser4==0);
    }
    {
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);
        owner.pev->maxspeed=200;owner.pev->fuser4=0.5f;owner.UpdateWeaponMovement();
        assert(owner.pev->maxspeed==134 && owner.pev->fuser4==1);
        weapon.Holster();assert(owner.pev->maxspeed==200 && owner.pev->fuser4==0.5f);
        assert(weapon.Deploy());owner.observer=true;owner.UpdateWeaponMovement();
        assert(owner.pev->maxspeed==200 && owner.pev->fuser4==0.5f);
        owner.observer=false;owner.UpdateWeaponMovement();owner.m_pActiveItem=nullptr;owner.UpdateWeaponMovement();
        assert(owner.pev->maxspeed==200 && owner.pev->fuser4==0.5f);
    }
    {
        CBasePlayer owner;CSvenMinigun weapon;Setup(weapon,owner);
        auto original=g_engfuncs.pfnSetClientMaxspeed;
        g_engfuncs.pfnSetClientMaxspeed=[](edict_t *entry,float value){entry->v.maxspeed=value>50?50:value;};
        assert(weapon.Movement(3));assert(owner.pev->maxspeed==50);
        for(int repeat=0;repeat<50;repeat++){owner.UpdateWeaponMovement();assert(owner.pev->maxspeed==50);}
        assert(owner.m_flWeaponBaseSpeed==270);
        g_engfuncs.pfnSetClientMaxspeed=original;weapon.Holster();assert(owner.pev->maxspeed==270);
    }
}
