#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstring>
#include <functional>
#include <limits>
#include <memory>
#include <string>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FCAP_IMPULSE_USE 8
#define WEAPON_NOCLIP -1
#define MAX_AMMO_SLOTS 32
#define ITEM_FLAG_NOAUTORELOAD 2
#define ITEM_FLAG_NOAUTOSWITCHEMPTY 4
#define FIELD_EHANDLE 1
#define FIELD_BOOLEAN 2
#define FIELD_INTEGER 3
#define FIELD_FLOAT 4
#define FIELD_TIME 5
#define FL_KILLME (1<<30)
#define CHAN_STATIC 6
#define ATTN_NORM 0.8f
#define MSG_ONE 1
#define MSG_PVS 4
#define DMG_SHOCK 256
#define DMG_NEVERGIB 4096
#define DAMAGE_NO 0
#define CLASS_NONE 0
#define MAX_ITEM_TYPES 6
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
#define Q_min(first,second) ((first)<(second)?(first):(second))
#define Q_max(first,second) ((first)>(second)?(first):(second))
#define ENT(variables) ((variables)->home)
#define GET_PRIVATE(entry) ((entry)?(entry)->pvPrivateData:nullptr)
#define STRING(value) (value)
#define MAKE_STRING(value) (value)
struct edict_t;
struct Vector{
    float x=0,y=0,z=0;
    Vector()=default;
    Vector(float first,float second,float third):x(first),y(second),z(third){}
    float operator[](unsigned axis)const{return axis==0?x:axis==1?y:z;}
    Vector operator+(const Vector &other)const{return {x+other.x,y+other.y,z+other.z};}
    Vector operator-(const Vector &other)const{return {x-other.x,y-other.y,z-other.z};}
    Vector operator*(float factor)const{return {x*factor,y*factor,z*factor};}
};
struct Vars{
    edict_t *home=nullptr;
    const char *classname="",*model=nullptr;
    float dmg=0;
    int flags=0,viewmodel=99;
    unsigned weapons=1u<<28;
    float nextthink=0,takedamage=1;
    Vector origin={1.25f,-123.5f,70000};
};
typedef Vars entvars_t;
struct edict_t{int free=0,serialnumber=1;Vars v;void *pvPrivateData=nullptr;};
std::vector<std::unique_ptr<edict_t>> arena;
struct CBaseEntity{
    Vars *pev;edict_t *entry;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;
        pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;}
    edict_t *edict(){return entry;}
    int entindex(){return 7;}
    void SUB_Remove(){}
    void (CBaseEntity::*think)()=nullptr;
    void SetThink(void (CBaseEntity::*callback)()){think=callback;}
    static CBaseEntity *Instance(edict_t *entry){return entry&&!entry->free?(CBaseEntity*)entry->pvPrivateData:nullptr;}
};
ACTUAL_HANDLES
ACTUAL_VALID
struct ItemInfo{
    const char *pszName,*pszAmmo1,*pszAmmo2;
    int iMaxAmmo1,iMaxAmmo2,iMaxClip,iSlot,iPosition,iId,iFlags,iWeight;
};
struct TYPEDESCRIPTION{size_t offset,size;int kind;};
#define DEFINE_FIELD(type,field,kind) {offsetof(type,field),sizeof(((type*)0)->field),kind}
#define DEFINE_ARRAY(type,field,kind,count) DEFINE_FIELD(type,field,kind)
std::function<void()> saveHook,restoreHook,addHook,deployHook,soundHook,removeHook,messageHook,precacheHook;
std::function<void()> gunHook,damageHook,radiusHook,switchHook,detachHook,lowHook;
std::vector<std::string> combat;
int baseFrames=0,lowEffects=0;
std::vector<int> animations;
float randomValue=0.5f,directDamage=33,splashDamage=40;
int saveResult=1,restoreResult=1,addResult=1,baseRemovals=0,deploys=0,fallCalls=0,muzzleRemovals=0;
std::vector<std::vector<unsigned char>> saved;
struct CSave{
    int WriteFields(const char*,void *object,TYPEDESCRIPTION *fields,int count){
        saved.clear();for(int index=0;index<count;index++){
            auto *source=(unsigned char*)object+fields[index].offset;
            saved.emplace_back(source,source+fields[index].size);
        }
        if(saveHook)saveHook();return saveResult;
    }
};
struct CRestore{
    int ReadFields(const char*,void *object,TYPEDESCRIPTION *fields,int count){
        assert(saved.size()==(size_t)count);
        for(int index=0;index<count;index++)memcpy((char*)object+fields[index].offset,saved[index].data(),fields[index].size);
        if(restoreHook)restoreHook();return restoreResult;
    }
};
struct CBasePlayerWeapon;
using CBasePlayerItem=CBasePlayerWeapon;
struct CBasePlayer:CBaseEntity{
    int m_rgAmmo[32]={};float m_flNextAttack=0;
    CBasePlayerItem *m_pActiveItem=nullptr,*m_rgpPlayerItems[6]={};
    unsigned random_seed=17;
    bool alive=true;
    BOOL IsAlive(){return alive;}
    Vector GetGunPosition(){if(gunHook)gunHook();return {100,200,300};}
    int TakeDamage(Vars *source,Vars *attacker,float damage,int flags){
        assert(source!=pev&&attacker==pev&&damage==33&&flags==0x08001100);
        combat.push_back("direct");if(damageHook)damageHook();return 1;
    }
    BOOL RemovePlayerItem(CBasePlayerItem *item,bool holster);
};
struct CBasePlayerWeapon:CBaseEntity{
    CBasePlayer *m_pPlayer=nullptr;
    int m_iId=0,m_iClip=0,m_iDefaultAmmo=0,m_iPrimaryAmmoType=3;
    BOOL m_bExclusiveHold=FALSE,m_fInReload=FALSE;
    float m_flNextPrimaryAttack=0,m_flNextSecondaryAttack=0,m_flTimeWeaponIdle=0;
    CBasePlayerItem *m_pNext=nullptr;
    int Save(CSave&){return 1;}
    int Restore(CRestore&){return 1;}
    int AddToPlayer(CBasePlayer *player){m_pPlayer=player;if(addHook)addHook();return addResult;}
    BOOL DefaultDeploy(const char *view,const char *world,int animation,const char *extension){
        assert(std::string(view)=="models/v_shock.mdl"&&std::string(world)=="models/p_shock.mdl");
        assert(animation==2&&std::string(extension)=="bow");deploys++;if(deployHook)deployHook();return TRUE;}
    void UpdateOnRemove(){baseRemovals++;}
    void FallInit(){fallCalls++;}
    void ItemPostFrame(){baseFrames++;}
    void SendWeaponAnim(int animation){animations.push_back(animation);}
};
BOOL CBasePlayer::RemovePlayerItem(CBasePlayerItem *item,bool holster){
    assert(holster);
    combat.push_back("detach");
    m_pActiveItem=nullptr;m_rgpPlayerItems[4]=nullptr;
    if(detachHook)detachHook();return TRUE;
}
struct Rules{
    void GetNextBestWeapon(CBasePlayer*,CBasePlayerItem*){
        combat.push_back("switch");if(switchHook)switchHook();
    }
} rules,*g_pGameRules=&rules;
void RadiusDamage(const Vector &center,Vars *source,Vars *attacker,float damage,float radius,int classification,int flags){
    assert(center.x==1.25f&&center.y==-123.5f&&center.z==70000);
    assert(source!=attacker&&damage==40&&radius==100&&classification==0&&flags==0x08001100);
    combat.push_back("radius");if(radiusHook)radiusHook();
}
#define private public
ACTUAL_HEADER
#undef private
struct Globals{
    float time=100;int maxEntities=8192;
    Vector v_forward={1,0,0},v_up={0,0,1},v_right={0,1,0};
} globals,*gpGlobals=&globals;
unsigned generation=1;
unsigned SvenShockRifleEffectsGeneration(){return generation;}
float armorRecharge=5;
float CVAR_GET_FLOAT(const char *name){
    if(std::string(name)=="sk_shockroach_dmg_xpl_touch")return directDamage;
    if(std::string(name)=="sk_shockroach_dmg_xpl_splash")return splashDamage;
    assert(std::string(name)=="sk_plr_shockrifle_recharge");return armorRecharge;
}
float UTIL_SharedRandomFloat(unsigned seed,float minimum,float maximum){
    assert(seed==17&&minimum==0&&maximum==1);return randomValue;
}
void SvenShockRifleLowChargeEffects(CBasePlayerWeapon*){lowEffects++;if(lowHook)lowHook();}
std::vector<std::string> models,sounds,entities,events;
int PrecacheModel(const char *name){models.push_back(name);if(precacheHook)precacheHook();return models.size();}
int PrecacheSound(const char *name){sounds.push_back(name);return sounds.size();}
#define PRECACHE_MODEL(name) PrecacheModel(name)
#define PRECACHE_SOUND(name) PrecacheSound(name)
int PRECACHE_EVENT(int flags,const char *name){assert(flags==1);events.push_back(name);return events.size();}
void UTIL_PrecacheOther(const char *name){entities.push_back(name);}
void SvenPrecacheShockRifleEffects(){models.push_back("spark-models");}
void SET_MODEL(edict_t *entry,const char *name){entry->v.model=name;}
void SvenRemoveShockRifleMuzzleSprites(EHANDLE (&handles)[4]){
    muzzleRemovals++;for(auto &handle:handles)handle.Set(nullptr);if(removeHook)removeHook();
}
void EMIT_SOUND_DYN(edict_t*,int channel,const char *name,float volume,float attenuation,int flags,int pitch){
    assert(channel==6&&std::string(name)=="weapons/lhit_end.wav"&&volume==1&&attenuation==0.8f&&flags==0&&pitch==100);
    if(soundHook)soundHook();
}
int gmsgSRPrimed=51,gmsgSRPrimedOff=52,gmsgSRDetonate=53;
std::vector<std::vector<int>> messages;
void Begin(int destination,int message,const void*,Vars *target){assert(destination==1&&target);messages.push_back({message});}
void Begin(int destination,int message,const Vector &origin){
    assert(destination==4&&message==53&&origin.x==116&&origin.y==208&&origin.z==288);
    messages.push_back({message});combat.push_back("visual");
}
#define MESSAGE_BEGIN(...) Begin(__VA_ARGS__)
#define WRITE_BYTE(value) messages.back().push_back(value)
#define WRITE_LONG(value) messages.back().push_back(value)
void MessageEnd(){if(messageHook)messageHook();}
#define MESSAGE_END() MessageEnd()
ACTUAL_CORE
void bind(CSvenShockRifle &weapon,CBasePlayer &player){assert(weapon.AddToPlayer(&player));}
int main(){
    CSvenShockRifle weapon;weapon.Spawn();CBasePlayer player;bind(weapon,player);
    assert(weapon.m_iId==28&&weapon.m_bExclusiveHold&&weapon.m_iDefaultAmmo==100&&weapon.m_iClip==-1);
    assert(weapon.ObjectCaps()==8&&weapon.iItemSlot()==4&&!weapon.UseDecrement());
    ItemInfo info;assert(weapon.GetItemInfo(&info));assert(!weapon.GetItemInfo(nullptr));
    assert(std::string(info.pszAmmo1)=="shock charges"&&info.iSlot==9&&info.iPosition==0&&info.iId==28);
    assert(info.iFlags==6&&info.iMaxAmmo1==100&&info.iMaxAmmo2==-1&&info.iMaxClip==-1&&info.iWeight==25);
    assert(events.size()==2&&entities.size()==2&&weapon.m_flArmorRecharge==5);
    for(int reserve:{0,1,2,3,5,30,31,100})for(int cost:{1,2,5,20}){
        player.m_rgAmmo[3]=reserve;
        assert(weapon.SpendCharges(cost)==(reserve>0&&reserve<=cost));
        assert(player.m_rgAmmo[3]==Q_max(0,reserve-cost));
    }
    for(int reserve:{1,2,29,30,31,100})for(float deadline:{0.0f,99.999f,100.0f,100.001f,101.0f}){
        player.m_rgAmmo[3]=reserve;weapon.m_flNextDecay=deadline;
        bool decay=reserve<=30&&deadline<100;
        assert(weapon.DecayCharge()==(decay&&reserve==1));
        assert(player.m_rgAmmo[3]==reserve-int(decay));
        float expected=decay?100.05f+(reserve-1)/60.0f:deadline;
        assert(std::fabs(weapon.m_flNextDecay-expected)<0.00002f);
    }
    for(float value:{-1.0f,0.0f,5.0f,20.0f,999.0f,std::numeric_limits<float>::quiet_NaN()}){
        CSvenShockRifle candidate;armorRecharge=value;candidate.Spawn();
        float expected=std::isfinite(value)?Q_min(Q_max(value,0.0f),20.0f):0;
        assert(candidate.m_flArmorRecharge==expected);
    }
    armorRecharge=5;player.m_rgAmmo[3]=30;assert(weapon.Deploy());
    player.m_rgAmmo[3]=0;assert(weapon.Deploy());assert(messages.back()==std::vector<int>({51,7,0}));
    weapon.m_iBeamState=1;int old=muzzleRemovals;weapon.Holster(1);
    assert(weapon.m_iBeamState==0&&muzzleRemovals==old+1);
    assert(player.m_flNextAttack==100.5f&&player.pev->viewmodel==0);
    assert(messages.back()==std::vector<int>({52,7}));
    assert(weapon.m_flNextPrimaryAttack==100.5f&&weapon.m_flNextSecondaryAttack==100.5f&&weapon.m_flTimeWeaponIdle==102);
    CSave save;CRestore restore;assert(weapon.Save(save));weapon.m_flArmorRecharge=999;
    assert(weapon.Restore(restore)&&weapon.m_flArmorRecharge==5);
    restoreResult=0;assert(!weapon.Restore(restore));restoreResult=1;
    auto invalid=std::numeric_limits<float>::quiet_NaN();
    weapon.m_flNextDecay=invalid;assert(weapon.Save(save));assert(!weapon.Restore(restore));weapon.m_flNextDecay=0;
    weapon.m_iPrimaryAmmoType=-1;assert(weapon.Charges()==-1&&!weapon.SpendCharges(2));
    weapon.m_iPrimaryAmmoType=32;assert(weapon.Charges()==-1);weapon.m_iPrimaryAmmoType=3;
    for(int stage=0;stage<5;stage++){
        auto *victim=new CSvenShockRifle;victim->Spawn();bind(*victim,player);victim->m_iBeamState=1;
        auto destroy=[&](){delete victim;};
        if(stage==0)soundHook=destroy;
        if(stage==1)removeHook=destroy;
        if(stage==2)messageHook=destroy;
        if(stage==3)saveHook=destroy;
        if(stage==4)restoreHook=destroy;
        if(stage<3)victim->Holster(0);
        if(stage==3)assert(!victim->Save(save));
        if(stage==4){victim->Save(save);assert(!victim->Restore(restore));}
        soundHook=removeHook=messageHook=saveHook=restoreHook=nullptr;
    }
    {
        auto *victim=new CSvenShockRifle;victim->Spawn();bind(*victim,player);victim->m_iBeamState=1;
        soundHook=[&](){++generation;delete victim;arena.back().reset();};
        victim->Holster(0);soundHook=nullptr;
    }
    {
        CSvenShockRifle unowned;unowned.Spawn();
        assert(unowned.Charges()==-1&&!unowned.SpendCharges(2)&&!unowned.Deploy());
        assert(!unowned.AddToPlayer(nullptr));
        addResult=0;assert(!unowned.AddToPlayer(&player));assert(unowned.Owner()==nullptr);addResult=1;
        unowned.Holster();int previous=baseRemovals;unowned.UpdateOnRemove();assert(baseRemovals==previous+1);
    }
    {
        auto *victim=new CSvenShockRifle;victim->Spawn();
        addHook=[&](){delete victim;};assert(!victim->AddToPlayer(&player));addHook=nullptr;
    }
    {
        auto *victim=new CSvenShockRifle;
        precacheHook=[&](){++generation;delete victim;arena.back().reset();};
        victim->Spawn();precacheHook=nullptr;
    }
    {
        CSvenShockRifle candidate;candidate.pev->model="models/custom_shock.mdl";
        candidate.Spawn();assert(std::string(candidate.pev->model)=="models/custom_shock.mdl");
        bool found=false;for(auto &name:models)if(name=="models/custom_shock.mdl")found=true;
        assert(found);
    }
    for(int reserve:{0,1,29,30,31,100})for(bool primed:{false,true}){
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgpPlayerItems[4]=&candidate;owner.m_rgAmmo[3]=reserve;
        candidate.m_fPrimed=primed;messages.clear();combat.clear();baseFrames=lowEffects=0;
        candidate.ItemPostFrame();
        assert(candidate.m_fPrimed==(primed||reserve<=30));
        if(!primed&&reserve<=30){
            int bits;float now=100;memcpy(&bits,&now,4);
            assert(messages.front()==std::vector<int>({51,7,bits}));
        }
        if(reserve==0){
            assert(candidate.m_fDepleted&&candidate.m_pPlayer==nullptr&&candidate.Owner()==nullptr);
            assert(candidate.pev->nextthink==100&&candidate.think==&CBaseEntity::SUB_Remove);
            assert(!(owner.pev->weapons&(1u<<28))&&baseFrames==0&&lowEffects==0);
            assert(combat==std::vector<std::string>({"visual","direct","radius","switch","detach"}));
            int positionBits[3];float position[3]={116,208,288};memcpy(positionBits,position,12);
            assert(messages[messages.size()-2]==std::vector<int>({53,positionBits[0],positionBits[1],positionBits[2],64}));
            assert(messages.back()==std::vector<int>({52,7}));
            auto previous=messages.size();candidate.Deplete();candidate.ItemPostFrame();candidate.WeaponIdle();
            assert(messages.size()==previous&&!candidate.Deploy()&&!candidate.AddToPlayer(&owner));
        }else{
            assert(baseFrames==1&&lowEffects==int(candidate.m_fPrimed));
            assert(owner.m_rgAmmo[3]==reserve);
        }
    }
    for(float sample:{0.0f,0.74999f,0.75f,0.75001f,0.8f,1.0f}){
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=100;
        randomValue=sample;animations.clear();candidate.WeaponIdle();
        bool longIdle=sample>0.75f;
        assert(animations==std::vector<int>({longIdle?0:4}));
        assert(candidate.m_flTimeWeaponIdle==100+(longIdle?3.75f:2.5f));
        candidate.WeaponIdle();assert(animations.size()==1);
    }
    {
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgpPlayerItems[4]=&candidate;owner.m_rgAmmo[3]=1;
        candidate.m_flTimeWeaponIdle=1000;combat.clear();candidate.WeaponIdle();
        assert(owner.m_rgAmmo[3]==0&&candidate.m_fDepleted);
        assert(combat==std::vector<std::string>({"visual","direct","radius","switch","detach"}));
    }
    {
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=30;
        messageHook=[&](){candidate.ItemPostFrame();};
        messages.clear();candidate.ItemPostFrame();messageHook=nullptr;
        assert(messages.size()==1&&candidate.m_fPrimed);
        owner.alive=false;baseFrames=0;candidate.ItemPostFrame();assert(baseFrames==0);
        owner.alive=true;owner.m_pActiveItem=nullptr;candidate.ItemPostFrame();assert(baseFrames==0);
        owner.m_pActiveItem=&candidate;candidate.m_iPrimaryAmmoType=-1;candidate.ItemPostFrame();assert(baseFrames==0);
    }
    for(int stage=0;stage<9;stage++){
        auto *victim=new CSvenShockRifle;victim->Spawn();CBasePlayer owner;bind(*victim,owner);
        owner.m_rgAmmo[3]=0;owner.m_pActiveItem=victim;owner.m_rgpPlayerItems[4]=victim;
        auto destroy=[&](){delete victim;};
        if(stage==0)gunHook=destroy;
        if(stage==1)messageHook=destroy;
        if(stage==2)damageHook=destroy;
        if(stage==3)radiusHook=destroy;
        if(stage==4)switchHook=destroy;
        if(stage==5)detachHook=destroy;
        if(stage==6){owner.m_rgAmmo[3]=1;lowHook=destroy;}
        if(stage==7)messageHook=[&](){victim->Deplete();};
        if(stage==8)messageHook=[&](){if(messages.back().front()==52)delete victim;};
        if(stage==6)victim->ItemPostFrame();else victim->Deplete();
        gunHook=messageHook=damageHook=radiusHook=switchHook=detachHook=lowHook=nullptr;
        if(stage==7)delete victim;
    }
    {
        CSvenShockRifle candidate,replacement;candidate.Spawn();replacement.Spawn();CBasePlayer owner;
        bind(candidate,owner);owner.m_pActiveItem=&candidate;owner.m_rgpPlayerItems[4]=&candidate;
        detachHook=[&](){owner.m_rgpPlayerItems[4]=&replacement;};candidate.Deplete();detachHook=nullptr;
        assert(owner.pev->weapons&(1u<<28));
    }
    {
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=0;
        damageHook=[&](){owner.alive=false;};candidate.Deplete();damageHook=nullptr;
        assert(candidate.m_fDepleted&&candidate.Owner()==nullptr);
    }
    for(int stage=0;stage<3;stage++){
        CSvenShockRifle candidate;candidate.Spawn();auto *owner=new CBasePlayer;bind(candidate,*owner);
        owner->m_pActiveItem=&candidate;owner->m_rgAmmo[3]=0;
        auto destroy=[&](){delete owner;};
        if(stage==0)messageHook=destroy;
        if(stage==1)damageHook=destroy;
        if(stage==2)radiusHook=destroy;
        candidate.Deplete();messageHook=damageHook=radiusHook=nullptr;
        assert(candidate.Owner()==nullptr);
    }
    {
        auto *victim=new CSvenShockRifle;victim->Spawn();CBasePlayer owner;bind(*victim,owner);
        owner.m_rgAmmo[3]=0;
        gunHook=[&](){++generation;delete victim;arena[arena.size()-2].reset();};
        victim->Deplete();gunHook=nullptr;
    }
}
