#include <cassert>
#include <cmath>
#include <climits>
#include <cstring>
#include <functional>
#include <memory>
#include <vector>
#include <algorithm>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_AMMO_SLOTS 32
#define FL_KILLME (1<<30)
#define FL_DUCKING 16384
#define PLAYER_ATTACK1 5
#define PLAYER_RELOAD 6
#define CHAN_ITEM 3
#define CHAN_WEAPON 1
#define MSG_ONE 1
#define ATTN_NORM 1
#define BULLET_PLAYER_556 11
#define bits_SOUND_DANGER 32
#define LINK_ENTITY_TO_CLASS(...)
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
const float AUTOAIM_5DEGREES=0.0871557427f;
class CBaseEntity;
struct edict_t;
struct Vars {
    int flags=0,effects=0,waterlevel=0,body=0;
    const char *viewmodel=nullptr,*classname="weapon_m16";
    float dmg=0,nextthink=0,gravity=0;
    Vector origin,velocity,v_angle,punchangle,view_ofs=Vector(0,0,28),angles,avelocity;
    edict_t *owner=nullptr,*home=nullptr;
};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
using entvars_t=Vars;
std::vector<std::unique_ptr<edict_t>> arena;
#define ENT(vars) ((vars)->home)
class CBaseEntity {
public:
    edict_t *entry;Vars *pev;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    edict_t *edict(){return entry;}
    template<class Owner> void SetThink(void (Owner::*)()){}
    template<class Owner> void SetTouch(void (Owner::*)(CBaseEntity *)){}
};
ACTUAL_HANDLES
struct Globals {float time=100;Vector v_forward=Vector(1,0,0),v_right=Vector(0,1,0);} globals,*gpGlobals=&globals;
float UTIL_WeaponTimeBase(){return CLIENT_WEAPONS?0:gpGlobals->time;}
float UTIL_SharedRandomFloat(int,float low,float){return low;}
int randomInteger=0;
int UTIL_SharedRandomLong(unsigned,int,int){return randomInteger;}
float RANDOM_FLOAT(float low,float){return low;}
void UTIL_MakeVectors(Vector){}
void UTIL_SetOrigin(Vars *vars,Vector origin){vars->origin=origin;}
Vector UTIL_VecToAngles(Vector){return Vector();}
int shots=0,events=0,dry=0,lastAnimation=0,reloadPoses=0,pickups=0,overrideDamage=0;
int eventIndex=0,eventClip=0,eventFirst=0,grenades=0;
Vector lastCone;
std::function<void()> eventHook,bulletHook,soundHook;
void PRECACHE_MODEL(const char *){}
void PRECACHE_SOUND(const char *){}
int PRECACHE_EVENT(int,const char *name){return std::strcmp(name,"events/m16a2.sc")==0?42:43;}
void SET_MODEL(edict_t *,const char *){}
int gmsgWeapPickup=12;
#define MESSAGE_BEGIN(...) do {} while(0)
#define WRITE_SHORT(value) do {assert((value)==25);pickups++;} while(0)
#define MESSAGE_END() do {} while(0)
void EMIT_SOUND(edict_t *,int,const char *name,float,int){assert(!std::strcmp(name,"weapons/gl_reload.wav"));if(soundHook)soundHook();}
void CaptureEvent(int flags,edict_t *,int index,float delay,Vector,Vector,float first,float second,int firstInt,int secondInt,int firstBool,int lastBool){
    assert(!flags && !delay && !lastBool);events++;eventIndex=index;eventClip=firstInt;eventFirst=firstBool;
    if(index==42)assert(!first && !second && !secondInt);
    else assert(index==43 && first>=2 && first<=3 && second==0.8f && firstInt==2 && secondInt==CHAN_WEAPON && firstBool==1);
    if(eventHook)eventHook();
}
#define PLAYBACK_EVENT_FULL(...) CaptureEvent(__VA_ARGS__)
class CBasePlayerWeapon;
class CBasePlayer : public CBaseEntity {
public:
    bool alive=true;
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    int m_iWeaponVolume=0,m_iWeaponFlash=0,m_rgAmmo[MAX_AMMO_SLOTS]={},random_seed=57,m_iExtraSoundTypes=0;
    float m_flNextAttack=0,m_flStopExtraSoundTime=0;
    BOOL IsAlive(){return alive;}
    void TabulateAmmo(){}
    Vector GetGunPosition(){return pev->origin+pev->view_ofs;}
    Vector GetAutoaimVector(float angle){assert(angle==AUTOAIM_5DEGREES);return Vector(1,0,0);}
    void SetAnimation(int value){assert(value==PLAYER_ATTACK1 || value==PLAYER_RELOAD);if(value==PLAYER_RELOAD)reloadPoses++;}
    void SetSuitUpdate(const char *,int,int){}
    Vector FireBulletsPlayer(int count,Vector,Vector,Vector cone,float distance,int bullet,int tracer,int damage,Vars *,int seed){
        assert(count==1 && distance==8192 && bullet==BULLET_PLAYER_556 && tracer==2 && seed==random_seed);
        shots++;lastCone=cone;overrideDamage=damage;if(bulletHook)bulletHook();return Vector();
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
    int m_iId=0,m_iClip=0,m_iDefaultAmmo=0,m_iPrimaryAmmoType=1,m_iSecondaryAmmoType=2,m_fInReload=0;
    float m_flTimeWeaponIdle=0,m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0;
    virtual int Save(CSave &){return 1;}
    virtual int Restore(CRestore &){return 1;}
    virtual BOOL UseDecrement(){return FALSE;}
    virtual int SecondaryAmmoIndex(){return -1;}
    virtual int GetSecondaryClip()const{return -1;}
    void SendWeaponAnim(int animation,int=1,int=0){lastAnimation=animation;}
    void FallInit(){}
    void ItemPostFrame(){ACTUAL_RELOAD_COMPLETION}
    int iMaxClip(){return 30;}
    int AddToPlayer(CBasePlayer *owner){m_pPlayer=owner;owner->m_pActiveItem=this;return 1;}
    BOOL DefaultDeploy(const char *model,const char *,int animation,const char *){
        m_pPlayer->pev->viewmodel=model;SendWeaponAnim(animation);m_pPlayer->m_flNextAttack=UTIL_WeaponTimeBase()+0.5f;
        m_flTimeWeaponIdle=UTIL_WeaponTimeBase()+1;return TRUE;
    }
    BOOL DefaultReload(int,int,float,int=0);
    BOOL StartReload(int,int,float,int,int,int);
    int TransferReloadAmmo(int,int &,int);
    BOOL CanDeploy(){return m_iClip>0 || m_pPlayer->m_rgAmmo[1]>0 || m_pPlayer->m_rgAmmo[2]>0;}
    BOOL IsUseable(){return CanDeploy();}
    void PlayEmptySound(){dry++;}
    void ResetEmptySound(){}
};
struct cvar_t {float value;};
cvar_t sk_plr_9mmAR_grenade={90};
struct {float plrDmgM203Grenade=25;} gSkillData;
class CGrenade : public CBaseEntity {
public:
    void Spawn(){grenades++;}
    void DangerSoundThink(){}
    void ExplodeTouch(CBaseEntity *){}
    static CGrenade *ShootContact(Vars *,Vector,Vector);
};
std::unique_ptr<CGrenade> projectile;
CGrenade *GetClassPtr(CGrenade *){projectile.reset(new CGrenade);return projectile.get();}
ACTUAL_CLASS
ACTUAL_METHODS
void Setup(CSvenM16 &weapon,CBasePlayer &owner){
    gpGlobals->time=100;weapon.Spawn();weapon.AddToPlayer(&owner);weapon.m_iClip=30;
    owner.m_rgAmmo[1]=100;owner.m_rgAmmo[2]=10;weapon.m_flNextPrimaryAttack=0;weapon.m_flNextSecondaryAttack=0;
}
bool Near(float first,float second){return std::fabs(first-second)<0.0001f;}
int main(){
    {
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);ItemInfo info={};weapon.GetItemInfo(&info);
        assert(info.iId==25 && info.iMaxClip==30 && info.iMaxAmmo1==600 && info.iMaxAmmo2==10);
        assert(info.iSlot==2 && info.iPosition==3 && info.iWeight==15 && weapon.m_iDefaultAmmo==60);
        assert(!std::strcmp(info.pszAmmo1,"556") && !std::strcmp(info.pszAmmo2,"ARgrenades"));
        assert(!weapon.UseDecrement() && weapon.SecondaryAmmoIndex()==2 && weapon.GetSecondaryClip()==0);
        assert(weapon.Deploy() && weapon.m_flTimeWeaponIdle==101);
        CSave save;CRestore restore;assert(weapon.Save(save) && weapon.Restore(restore));
    }
    for(float frame:{0.005f,0.033333f,0.2f,1.0f}){
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);int before=shots;weapon.PrimaryAttack();
        assert(weapon.m_iBurst==3 && weapon.m_flNextPrimaryAttack==100.5f);
        for(int count=0;count<200 && weapon.m_iBurst;++count){
            weapon.PrimaryAttack();weapon.Reload();weapon.SecondaryAttack();
            int clip=weapon.m_iClip;weapon.ItemPostFrame();assert(clip-weapon.m_iClip<=1);
            gpGlobals->time+=frame;
        }
        assert(shots-before==3 && weapon.m_iClip==27 && !weapon.m_iBurst && owner.m_rgAmmo[1]==100);
    }
    {
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);weapon.PrimaryAttack();weapon.WeaponIdle();
        assert(eventClip==30 && eventFirst==1 && weapon.m_iClip==29 && Near(weapon.m_flNextSecondaryAttack,100.07f));
        gpGlobals->time=100.07f;weapon.WeaponIdle();assert(eventClip==29 && !eventFirst && Near(lastCone.x,0.0349f));
        owner.pev->flags|=FL_DUCKING;gpGlobals->time=100.14f;weapon.WeaponIdle();assert(Near(lastCone.x,0.02618f));
        gpGlobals->time=101;owner.pev->velocity=Vector(1,0,0);weapon.PrimaryAttack();weapon.WeaponIdle();assert(Near(lastCone.x,0.05234f));
        weapon.Holster();assert(!weapon.m_iBurst);int before=shots;gpGlobals->time=110;weapon.ItemPostFrame();assert(shots==before);
        weapon.m_iClip=1;weapon.PrimaryAttack();weapon.WeaponIdle();assert(!weapon.m_iClip && !weapon.m_iBurst);
    }
    for(bool ducking:{false,true}){
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);if(ducking)owner.pev->flags|=FL_DUCKING;
        owner.pev->origin=Vector(10,20,30);weapon.SecondaryAttack();
        assert(weapon.GetSecondaryClip()==1 && owner.m_rgAmmo[2]==9 && lastAnimation==8);
        CBasePlayerWeapon *base=&weapon;assert(base->GetSecondaryClip()==1 && base->SecondaryAmmoIndex()==2);
        assert(owner.m_flNextAttack==UTIL_WeaponTimeBase()+1.5f);
        int before=grenades;for(int count=0;count<100;++count)weapon.SecondaryAttack();assert(grenades==before && owner.m_rgAmmo[2]==9);
        gpGlobals->time=101.5f;weapon.SecondaryAttack();assert(grenades==before+1 && !weapon.GetSecondaryClip() && lastAnimation==7);
        assert(owner.m_rgAmmo[2]==9 && Near(weapon.m_flNextPrimaryAttack,102.3f));
        assert(projectile && projectile->pev->owner==owner.edict() && projectile->pev->velocity.x==1000);
        assert(projectile->pev->origin.x==26 && projectile->pev->origin.y==26 && projectile->pev->origin.z==(ducking?30:44));
        assert(projectile->pev->gravity==0.7f && projectile->pev->avelocity.x==2000 && projectile->pev->dmg==90);
        assert(Near(projectile->pev->nextthink,101.6f));
    }
    {
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);owner.m_rgAmmo[2]=1;weapon.SecondaryAttack();
        owner.m_rgAmmo[1]=0;weapon.m_iClip=0;assert(weapon.CanDeploy() && weapon.IsUseable());
        weapon.Holster();assert(weapon.GetSecondaryClip()==1);assert(weapon.Deploy());
        gpGlobals->time=102;weapon.SecondaryAttack();assert(!weapon.GetSecondaryClip() && owner.m_rgAmmo[2]==0 && !weapon.IsUseable());
        int before=grenades;gpGlobals->time=104;weapon.SecondaryAttack();assert(grenades==before);
        owner.pev->waterlevel=3;owner.m_rgAmmo[2]=10;weapon.SecondaryAttack();assert(!weapon.GetSecondaryClip() && owner.m_rgAmmo[2]==10);
        owner.pev->waterlevel=0;weapon.m_iSecondaryAmmoType=-1;weapon.SecondaryAttack();
        weapon.m_iSecondaryAmmoType=MAX_AMMO_SLOTS;weapon.SecondaryAttack();assert(owner.m_rgAmmo[2]==10);
    }
    {
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);weapon.m_iClip=5;weapon.Reload();
        assert(weapon.m_fInReload && lastAnimation==6 && owner.m_flNextAttack==UTIL_WeaponTimeBase()+3);
        int before=shots;for(int count=0;count<100;++count){weapon.Reload();weapon.PrimaryAttack();weapon.SecondaryAttack();}
        assert(shots==before && owner.m_rgAmmo[1]==100 && weapon.m_iClip==5);
        gpGlobals->time=103;owner.m_flNextAttack=UTIL_WeaponTimeBase();weapon.ItemPostFrame();
        assert(!weapon.m_fInReload && weapon.m_iClip==30 && owner.m_rgAmmo[1]==75);
        weapon.ItemPostFrame();assert(owner.m_rgAmmo[1]==75);
        weapon.m_iClip=2;weapon.Reload();weapon.Holster();assert(!weapon.m_fInReload);
    }
    for(bool event:{false,true}){
        CBasePlayer owner;CSvenM16 *weapon=new CSvenM16;Setup(*weapon,owner);weapon->PrimaryAttack();
        auto destroy=[&](){delete weapon;weapon=nullptr;};if(event)eventHook=destroy;else bulletHook=destroy;
        weapon->FireBurstShot();assert(!weapon);eventHook=nullptr;bulletHook=nullptr;
    }
    {
        CBasePlayer owner;CSvenM16 *weapon=new CSvenM16;Setup(*weapon,owner);
        soundHook=[&](){delete weapon;weapon=nullptr;};weapon->SecondaryAttack();assert(!weapon);soundHook=nullptr;
    }
    {
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);weapon.PrimaryAttack();owner.entry->serialnumber++;
        int before=shots;weapon.ItemPostFrame();assert(!weapon.m_iBurst && shots==before);
    }
    for(float damage:{-1.0f,0.0f,25.9f,INFINITY,NAN,2147483648.0f}){
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);weapon.m_flDamageOverride=damage;
        weapon.PrimaryAttack();weapon.WeaponIdle();assert(overrideDamage==(damage==25.9f?25:0));
    }
    {
        CSvenM16 weapon;CBasePlayer owner;Setup(weapon,owner);weapon.PrimaryAttack();owner.alive=false;
        int before=shots;weapon.ItemPostFrame();assert(!weapon.m_iBurst && shots==before);
        owner.alive=true;owner.m_pActiveItem=nullptr;weapon.PrimaryAttack();assert(!weapon.m_iBurst);
    }
    projectile.reset();
}
