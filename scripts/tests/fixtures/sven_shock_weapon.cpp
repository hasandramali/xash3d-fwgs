#include <cassert>
#include <cmath>
#include <cstddef>
#include <cstdint>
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
#define FL_INWATER 16
#define CHAN_WEAPON 1
#define CHAN_STATIC 6
#define ATTN_NORM 0.8f
#define MSG_ONE 1
#define MSG_PVS 4
#define DMG_SHOCK 256
#define DMG_NEVERGIB 4096
#define DAMAGE_NO 0
#define CLASS_NONE 0
#define MAX_ITEM_TYPES 6
#define FEV_NOTHOST 1
#define PLAYER_ATTACK1 5
#define ACT_LEAP 8
#define MOVETYPE_STEP 4
#define MOVETYPE_FLY 5
#define dont_ignore_monsters 0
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
    operator float*(){return &x;}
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
    float nextthink=0,takedamage=1,dmgtime=0,armorvalue=90,armortype=100;
    int movetype=4,spawnflags=0;
    Vector origin={1.25f,-123.5f,70000},v_angle={10,20,30},punchangle={1,2,3},angles,velocity;
    edict_t *owner=nullptr;
    int waterlevel=0;
};
typedef Vars entvars_t;
struct edict_t{int free=0,serialnumber=1;Vars v;void *pvPrivateData=nullptr;};
struct TraceResult{
    int fAllSolid=0,fStartSolid=0;
    float flFraction=1;
    Vector vecEndPos;
    edict_t *pHit=nullptr;
};
std::vector<std::unique_ptr<edict_t>> arena;
struct CBaseEntity{
    Vars *pev;edict_t *entry;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;
        pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;}
    bool targetPlayer=false,targetAlive=true;
    virtual BOOL IsPlayer();
    virtual BOOL IsAlive(){return targetAlive;}
    virtual Vector Center();
    virtual void TraceAttack(Vars*,float,Vector,TraceResult*,int);
    edict_t *edict(){return entry;}
    int entindex(){return 7;}
    void SUB_Remove(){}
    void DropTouch(CBaseEntity*){}
    void (CBaseEntity::*think)()=nullptr;
    void (CBaseEntity::*touch)(CBaseEntity*)=nullptr;
    void SetThink(void (CBaseEntity::*callback)()){think=callback;}
    void SetTouch(void (CBaseEntity::*callback)(CBaseEntity*)){touch=callback;}
    static CBaseEntity *Instance(edict_t *entry){return entry&&!entry->free?(CBaseEntity*)entry->pvPrivateData:nullptr;}
};
#define FNullEnt(entry) (!(entry))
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
std::function<void()> makeHook,eventHook,createHook,spawnHook,attackAnimationHook,muzzleHook;
std::function<void()> traceHook,queryHook,centerHook,traceAttackHook,applyHook,areaHook,relationHook;
int relationship=-1,clearCalls=0,applyCalls=0,beamEvents=0;
std::vector<TraceResult> beamResults(4);
std::vector<Vector> beamEnds;
std::vector<float> beamDamage,areaStrengths;
std::vector<CBaseEntity*> beamVictims;
struct { CBaseEntity *pEntity=nullptr; } gMultiDamage;
BOOL CBaseEntity::IsPlayer(){BOOL result=targetPlayer;if(queryHook)queryHook();return result;}
Vector CBaseEntity::Center(){if(centerHook)centerHook();return {10,20,30};}
void CBaseEntity::TraceAttack(Vars *attacker,float damage,Vector,TraceResult*,int flags){
    assert(attacker&&flags==0x08000100);beamDamage.push_back(damage);beamVictims.push_back(this);gMultiDamage.pEntity=this;
    if(traceAttackHook)traceAttackHook();
}
void ClearMultiDamage(){clearCalls++;gMultiDamage.pEntity=nullptr;}
void ApplyMultiDamage(Vars *inflictor,Vars *attacker){assert(inflictor==attacker);applyCalls++;if(applyHook)applyHook();}
int attackAnimations=0,emptySounds=0,muzzleStarts=0,spawnResult=0;
std::vector<std::string> beamSounds;
bool muzzleSuccess=true;
bool failCreate=false;
bool detachSuccess=true;
std::vector<std::unique_ptr<CBaseEntity>> projectiles;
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
    int m_iWeaponVolume=0,m_iWeaponFlash=0;
    CBasePlayerItem *m_pActiveItem=nullptr,*m_rgpPlayerItems[6]={};
    unsigned random_seed=17;
    bool alive=true;
    BOOL IsAlive(){return alive;}
    int IRelationship(CBaseEntity*){if(relationHook)relationHook();return relationship;}
    Vector GetGunPosition(){if(gunHook)gunHook();return {100,200,300};}
    void SetAnimation(int animation){assert(animation==5);attackAnimations++;if(attackAnimationHook)attackAnimationHook();}
    int TakeDamage(Vars *source,Vars *attacker,float damage,int flags){
        assert(source!=pev&&attacker==pev&&damage==33&&flags==0x08001100);
        combat.push_back("direct");if(damageHook)damageHook();return 1;
    }
    BOOL RemovePlayerItem(CBasePlayerItem *item,bool holster);
};
struct CBasePlayerWeapon:CBaseEntity{
    enum StandaloneDropResult { DROP_NOT_HANDLED, DROP_FAILED, DROP_SUCCEEDED };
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
    int PlayEmptySound(){emptySounds++;return 1;}
};
BOOL CBasePlayer::RemovePlayerItem(CBasePlayerItem *item,bool holster){
    assert(holster);
    combat.push_back("detach");
    if(!detachSuccess)return FALSE;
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
ACTUAL_TIMEBASE
std::function<void()> dropAllocateHook,dropConstructHook,dropSpawnHook,dropDirectionHook,dropActivityHook;
std::vector<std::string> dropCalls;
bool failDropAllocate=false;
struct CSvenShockRoach:CBaseEntity{
    bool primed=false;
    int activity=0;
    void Spawn(){
        assert(std::string(pev->classname)=="monster_shockroach"&&pev->owner);
        assert(uint32_t(pev->spawnflags)==0x80000000u);
        assert(pev->angles.x==0&&pev->angles.z==0);
        touch=&CBaseEntity::DropTouch;
        dropCalls.push_back("spawn");if(dropSpawnHook)dropSpawnHook();
    }
    void SetActivity(int value){assert(value==8);activity=value;dropCalls.push_back("activity");if(dropActivityHook)dropActivityHook();}
    void Prime(){primed=true;dropCalls.push_back("prime");}
};
std::vector<std::unique_ptr<CSvenShockRoach>> roaches;
edict_t *CREATE_ENTITY(){
    dropCalls.push_back("allocate");
    edict_t *result=nullptr;
    if(!failDropAllocate){arena.emplace_back(new edict_t);result=arena.back().get();result->v.home=result;}
    if(dropAllocateHook)dropAllocateHook();
    return result;
}
template<class T>T *GetClassPtr(T *input){
    Vars *variables=reinterpret_cast<Vars*>(input);
    auto *created=new T;
    created->entry->free=1;created->entry->pvPrivateData=nullptr;
    created->entry=variables->home;created->pev=variables;created->entry->pvPrivateData=created;
    roaches.emplace_back(created);dropCalls.push_back("construct");
    if(dropConstructHook)dropConstructHook();return created;
}
void UTIL_MakeVectorsPrivate(const Vector &angles,float *forward,float *right,float *up){
    assert(!right&&!up);const float scale=0.01745329238474369f;
    float yaw=angles.y*scale,pitch=angles.x*scale;
    forward[0]=std::cos(pitch)*std::cos(yaw);forward[1]=std::cos(pitch)*std::sin(yaw);forward[2]=-std::sin(pitch);
    dropCalls.push_back("direction");if(dropDirectionHook)dropDirectionHook();
}
unsigned generation=1;
unsigned SvenShockRifleEffectsGeneration(){return generation;}
float armorRecharge=5;
float CVAR_GET_FLOAT(const char *name){
    if(std::string(name)=="sk_plr_shockrifle_beam")return 2;
    if(std::string(name)=="sk_shockroach_dmg_xpl_touch")return directDamage;
    if(std::string(name)=="sk_shockroach_dmg_xpl_splash")return splashDamage;
    assert(std::string(name)=="sk_plr_shockrifle_recharge");return armorRecharge;
}
float UTIL_SharedRandomFloat(unsigned seed,float minimum,float maximum){
    assert(seed==17);
    if(minimum==10&&maximum==15)return 12;
    assert(minimum==0&&maximum==1);return randomValue;
}
Vector madeAngles;
void UTIL_MakeVectors(const Vector &angles){
    madeAngles=angles;gpGlobals->v_forward={1,0,0};gpGlobals->v_right={0,-1,0};gpGlobals->v_up={0,0,1};
    if(makeHook)makeHook();
}
Vector g_vecZero;
int fireEvents=0;
void PLAYBACK_EVENT_FULL(int flags,edict_t *owner,unsigned short event,float delay,const Vector &origin,
                        const Vector &angles,float first,float second,int third,int fourth,int fifth,int sixth){
    assert(flags==1&&owner&&event&&delay==0);
    if(origin.x==0&&origin.y==0&&origin.z==0)beamEvents++;
    else {assert(origin.x==116&&origin.y==192&&origin.z==288);fireEvents++;}
    assert(angles.x==0&&angles.y==0&&angles.z==0&&first==0&&second==0&&third==0&&fourth==0&&fifth==0&&sixth==0);
    if(eventHook)eventHook();
}
edict_t *CREATE_NAMED_ENTITY(const char *name){
    assert(std::string(name)=="shock_beam");
    if(createHook)createHook();
    if(failCreate)return nullptr;
    projectiles.emplace_back(new CBaseEntity);
    return projectiles.back()->edict();
}
int DispatchSpawn(edict_t *entry){
    assert(entry->v.owner&&entry->v.origin.x==116&&entry->v.origin.y==192&&entry->v.origin.z==288);
    assert(entry->v.angles.x==-11&&entry->v.angles.y==22&&entry->v.angles.z==33);
    if(spawnHook)spawnHook();return spawnResult;
}
void UTIL_Remove(CBaseEntity *entity){if(entity)entity->pev->flags|=FL_KILLME;}
void REMOVE_ENTITY(edict_t *entry){entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;}
void SvenShockRifleLowChargeEffects(CBasePlayerWeapon*){lowEffects++;if(lowHook)lowHook();}
std::vector<std::string> models,sounds,entities,events;
int PrecacheModel(const char *name){models.push_back(name);if(precacheHook)precacheHook();return models.size();}
int PrecacheSound(const char *name){sounds.push_back(name);return sounds.size();}
#define PRECACHE_MODEL(name) PrecacheModel(name)
#define PRECACHE_SOUND(name) PrecacheSound(name)
int PRECACHE_EVENT(int flags,const char *name){assert(flags==1);events.push_back(name);return events.size();}
void UTIL_PrecacheOther(const char *name){entities.push_back(name);}
int SvenPrecacheShockRifleEffects(){models.push_back("spark-models");return 42;}
void UTIL_TraceLine(const Vector &source,const Vector &end,int flags,edict_t *ignored,TraceResult *trace){
    assert(source.x==100&&source.y==200&&source.z==300&&flags==0&&ignored);
    assert(beamEnds.size()<4);*trace=beamResults[beamEnds.size()];beamEnds.push_back(end);
    if(traceHook)traceHook();
}
edict_t *INDEXENT(int index){assert(index==0);return nullptr;}
void SvenShockRifleAreaHit(CBasePlayerWeapon*,const Vector &center,edict_t *ignored,float damage,int sprite){
    assert(center.x==10&&center.y==20&&center.z==30&&ignored&&sprite==42);
    areaStrengths.push_back(damage);if(areaHook)areaHook();
}
void SET_MODEL(edict_t *entry,const char *name){entry->v.model=name;}
void SvenRemoveShockRifleMuzzleSprites(EHANDLE (&handles)[4]){
    muzzleRemovals++;for(auto &handle:handles)handle.Set(nullptr);if(removeHook)removeHook();
}
BOOL SvenEnsureShockRifleMuzzleSprites(CBasePlayerWeapon*,EHANDLE (&)[4]){
    muzzleStarts++;if(muzzleHook)muzzleHook();return muzzleSuccess;
}
void EMIT_SOUND_DYN(edict_t*,int channel,const char *name,float volume,float attenuation,int flags,int pitch){
    assert(volume==1&&attenuation==0.8f&&flags==0&&pitch==100);
    if(std::string(name)=="debris/beamstart15.wav")assert(channel==1);
    else {assert(channel==6);assert(std::string(name)=="weapons/lhit.wav"||std::string(name)=="weapons/lhit_end.wav");}
    beamSounds.push_back(name);
    if(soundHook)soundHook();
}
int gmsgSRPrimed=51,gmsgSRPrimedOff=52,gmsgSRDetonate=53;
std::vector<std::vector<int>> messages;
void Begin(int destination,int message,const void*,Vars *target){assert(destination==1&&target);messages.push_back({message});}
void Begin(int destination,int message,const Vector &origin){
    Vector expected=Vector(100,200,300)+gpGlobals->v_forward*16-gpGlobals->v_up*12+gpGlobals->v_right*8;
    assert(destination==4&&message==53&&origin.x==expected.x&&origin.y==expected.y&&origin.z==expected.z);
    messages.push_back({message});combat.push_back("visual");
}
#define MESSAGE_BEGIN(...) Begin(__VA_ARGS__)
#define WRITE_BYTE(value) messages.back().push_back(value)
#define WRITE_LONG(value) messages.back().push_back(value)
void MessageEnd(){if(messageHook)messageHook();}
#define MESSAGE_END() MessageEnd()
ACTUAL_CORE
void bind(CSvenShockRifle &weapon,CBasePlayer &player){assert(weapon.AddToPlayer(&player));}
void setupBeam(CSvenShockRifle &weapon,CBasePlayer &owner){
    weapon.Spawn();bind(weapon,owner);owner.m_pActiveItem=&weapon;owner.m_rgAmmo[3]=100;
    weapon.m_flNextConsume=101;weapon.pev->dmgtime=99;weapon.m_flArmorRecharge=3.5f;weapon.m_iBeamState=1;
    gpGlobals->time=100;gpGlobals->v_forward={1,0,0};gpGlobals->v_up={0,1,0};gpGlobals->v_right={0,0,1};
    beamResults.assign(4,TraceResult{});beamEnds.clear();beamDamage.clear();beamVictims.clear();areaStrengths.clear();
    clearCalls=applyCalls=0;relationship=-1;
}
void hitBeam(int index,CBaseEntity &target,float fraction=0.25f){
    beamResults[index].pHit=target.edict();beamResults[index].flFraction=fraction;
}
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
    assert(player.m_flNextAttack==UTIL_WeaponTimeBase()+0.5f&&player.pev->viewmodel==0);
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
    for(int reserve:{0,1,2,3,20,100})for(bool beam:{false,true}){
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=reserve;candidate.m_iBeamState=beam;
        candidate.m_flNextPrimaryAttack=candidate.m_flTimeWeaponIdle=0;
        int beforeEvents=fireEvents,beforeAnimations=attackAnimations;
        size_t beforeProjectiles=projectiles.size();
        candidate.PrimaryAttack();
        assert(!candidate.m_fPrimaryActive&&candidate.m_iBeamState==0);
        assert(fireEvents==beforeEvents+(reserve>0)&&attackAnimations==beforeAnimations+(reserve>0));
        assert(projectiles.size()==beforeProjectiles+(reserve>0));
        assert(owner.m_rgAmmo[3]==Q_max(0,reserve-2));
        if(reserve>0){
            assert(owner.m_iWeaponVolume==200&&owner.m_iWeaponFlash==512);
            assert(projectiles.back()->pev->velocity.x==2000&&projectiles.back()->pev->velocity.y==0);
            assert(madeAngles.x==10&&madeAngles.y==20&&madeAngles.z==30);
            if(reserve>2){assert(std::fabs(candidate.m_flNextPrimaryAttack-100.2f)<0.0001f);assert(candidate.m_flTimeWeaponIdle==112);}
            else assert(candidate.m_fDepleted&&candidate.Owner()==nullptr);
        }
    }
    for(int reserve:{0,1,20,21,100}){
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=reserve;owner.pev->waterlevel=3;
        int beforeEvents=fireEvents,beforeMuzzles=muzzleStarts;
        candidate.PrimaryAttack();
        assert(owner.m_rgAmmo[3]==Q_max(0,reserve-20)&&fireEvents==beforeEvents);
        assert(muzzleStarts==beforeMuzzles+(reserve>20));
        if(reserve==0||reserve>20)assert(candidate.m_flNextPrimaryAttack==100.5f);
    }
    for(int stage=0;stage<7;stage++){
        auto *victim=new CSvenShockRifle;victim->Spawn();CBasePlayer owner;bind(*victim,owner);
        owner.m_pActiveItem=victim;owner.m_rgAmmo[3]=100;
        auto destroy=[&](){delete victim;};
        if(stage==0)makeHook=destroy;
        if(stage==1)gunHook=destroy;
        if(stage==2)eventHook=destroy;
        if(stage==3)createHook=destroy;
        if(stage==4)spawnHook=destroy;
        if(stage==5)attackAnimationHook=destroy;
        if(stage==6){owner.pev->waterlevel=3;muzzleHook=destroy;}
        victim->PrimaryAttack();
        makeHook=gunHook=eventHook=createHook=spawnHook=attackAnimationHook=muzzleHook=nullptr;
    }
    for(int stage=0;stage<8;stage++){
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=100;
        int beforeEvents=fireEvents;
        if(stage==0)failCreate=true;
        if(stage==1)spawnResult=-1;
        if(stage==2)spawnHook=[&](){projectiles.back().reset();};
        if(stage==3)eventHook=[&](){candidate.PrimaryAttack();};
        if(stage==4)spawnHook=[&](){++generation;projectiles.back().reset();};
        if(stage==5)eventHook=[&](){owner.m_pActiveItem=nullptr;};
        if(stage==6)spawnHook=[&](){projectiles.back()->edict()->serialnumber++;};
        if(stage==7)spawnHook=[&](){projectiles.back()->edict()->pvPrivateData=&owner;};
        candidate.PrimaryAttack();
        failCreate=false;spawnResult=0;spawnHook=eventHook=nullptr;
        assert(fireEvents==beforeEvents+1);
        assert(owner.m_rgAmmo[3]==((stage==4||stage==5)?100:98));
        if(stage!=4)assert(!candidate.m_fPrimaryActive);
        if(stage==6||stage==7)assert(projectiles.back()->pev->velocity.x==0);
    }
    for(int stage=0;stage<6;stage++){
        CSvenShockRifle candidate;candidate.Spawn();auto *owner=new CBasePlayer;bind(candidate,*owner);
        owner->m_pActiveItem=&candidate;owner->m_rgAmmo[3]=100;
        auto destroy=[&](){delete owner;};
        if(stage==0)makeHook=destroy;
        if(stage==1)gunHook=destroy;
        if(stage==2)eventHook=destroy;
        if(stage==3)createHook=destroy;
        if(stage==4)spawnHook=destroy;
        if(stage==5)attackAnimationHook=destroy;
        candidate.PrimaryAttack();
        makeHook=gunHook=eventHook=createHook=spawnHook=attackAnimationHook=nullptr;
        assert(!candidate.m_fPrimaryActive&&candidate.Owner()==nullptr);
    }
    {
        CSvenShockRifle candidate;candidate.Spawn();CSave save;CRestore restore;
        assert(candidate.Save(save));candidate.m_fPrimaryActive=candidate.m_fBeamActive=TRUE;
        assert(candidate.Restore(restore)&&!candidate.m_fPrimaryActive&&!candidate.m_fBeamActive);
    }
    for(int stage=0;stage<6;stage++){
        CSvenShockRifle candidate;candidate.Spawn();CBasePlayer owner;bind(candidate,owner);
        owner.m_pActiveItem=&candidate;owner.m_rgAmmo[3]=100;
        int beforeEvents=fireEvents;
        if(stage==0)owner.alive=false;
        if(stage==1)owner.m_pActiveItem=nullptr;
        if(stage==2)candidate.m_iPrimaryAmmoType=MAX_AMMO_SLOTS;
        if(stage==3)owner.pev->v_angle.x=std::numeric_limits<float>::quiet_NaN();
        if(stage==4)candidate.m_usFire=0;
        if(stage==5)gpGlobals->time=std::numeric_limits<float>::infinity();
        candidate.PrimaryAttack();
        gpGlobals->time=100;
        assert(fireEvents==beforeEvents&&owner.m_rgAmmo[3]==100&&!candidate.m_fPrimaryActive);
    }
    for(float deadline:{99.0f,100.0f,101.0f}){
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        candidate.m_flNextConsume=deadline;int beforeEvents=beamEvents;
        candidate.FireBeam({100,200,300});
        assert(beamEnds.size()==4&&beamDamage.empty()&&areaStrengths.empty()&&candidate.pev->dmgtime==99);
        const Vector expected[4]={{1124,200,300},{1118.88f,200,198.112f},{1118.88f,200,401.888f},{1118.88f,301.888f,300}};
        for(unsigned index=0;index<4;index++)for(unsigned axis=0;axis<3;axis++)
            assert(std::fabs(beamEnds[index][axis]-expected[index][axis])<0.001f);
        assert(owner.m_rgAmmo[3]==(deadline<=100?99:100));
        assert(std::fabs(candidate.m_flNextConsume-(deadline<=100?100.08f:deadline))<0.0001f);
        assert(beamEvents==beforeEvents+1&&!candidate.m_fBeamActive);
    }
    for(int count:{1,2,4}){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);
        for(int index=0;index<count;index++)hitBeam(index,target);
        candidate.FireBeam({100,200,300});
        assert(beamDamage.size()==(size_t)count&&applyCalls==count&&clearCalls==count);
        assert(beamDamage[0]==(count==1?8:count==2?6:2));
        assert(areaStrengths==std::vector<float>({count==2?12.0f:8.0f}));
        assert(std::fabs(candidate.pev->dmgtime-100.2f)<0.0001f);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity targets[4];setupBeam(candidate,owner);
        candidate.m_flDamageOverride=100;
        for(int index=0;index<4;index++)hitBeam(index,targets[index]);
        candidate.FireBeam({100,200,300});
        assert(beamDamage==std::vector<float>({10,10,10,10}));
        assert(areaStrengths==std::vector<float>({10,10,10,10}));
    }
    for(int firstMovement:{0,4})for(int secondMovement:{0,4,5}){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity first,second;setupBeam(candidate,owner);
        first.pev->movetype=firstMovement;second.pev->movetype=secondMovement;
        hitBeam(0,first,0.1f);hitBeam(1,second,0.5f);
        candidate.FireBeam({100,200,300});
        if(firstMovement==0)assert(beamDamage==std::vector<float>({8}));
        else assert(beamDamage==(secondMovement==0?std::vector<float>({8}):std::vector<float>({6,2})));
    }
    for(float deadline:{100.0f,101.0f}){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);
        for(int index=0;index<4;index++)hitBeam(index,target);
        candidate.pev->dmgtime=deadline;candidate.m_flNextConsume=100;
        candidate.FireBeam({100,200,300});
        assert(beamDamage.empty()&&areaStrengths.empty()&&owner.m_rgAmmo[3]==99&&candidate.pev->dmgtime==deadline);
    }
    for(float armor:{90.0f,99.0f,100.0f,101.0f})for(int count:{1,4}){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);
        target.targetPlayer=true;target.pev->armorvalue=armor;
        for(int index=0;index<count;index++)hitBeam(index,target);
        candidate.FireBeam({100,200,300});
        assert(beamDamage.empty()&&applyCalls==0&&clearCalls==count);
        assert(target.pev->armorvalue==(armor<100?Q_min(armor+3.5f*count,100.0f):armor));
        assert(areaStrengths==std::vector<float>({8}));
    }
    for(int relation:{-1,0,1})for(bool alive:{false,true}){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);
        target.targetPlayer=true;target.targetAlive=alive;relationship=relation;hitBeam(0,target);
        candidate.FireBeam({100,200,300});
        assert(beamDamage.size()==(size_t)(!alive||relation>=0));
    }
    for(int stage=0;stage<7;stage++){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);hitBeam(0,target);
        if(stage==0)target.pev->takedamage=0;
        if(stage==1)beamResults[0].fAllSolid=1;
        if(stage==2)beamResults[0].flFraction=std::numeric_limits<float>::quiet_NaN();
        if(stage==3)beamResults[0].flFraction=-1;
        if(stage==4)beamResults[0].flFraction=2;
        if(stage==5)beamResults[0].vecEndPos.x=std::numeric_limits<float>::infinity();
        if(stage==6)candidate.m_flDamageOverride=std::numeric_limits<float>::infinity();
        candidate.FireBeam({100,200,300});
        assert(beamDamage.empty()&&areaStrengths.empty());
        assert(candidate.pev->dmgtime==((stage==0||stage==6)?100.2f:99));
    }
    for(int stage=0;stage<6;stage++){
        auto *victim=new CSvenShockRifle;CBasePlayer owner;CBaseEntity target;setupBeam(*victim,owner);
        hitBeam(0,target);target.targetPlayer=stage==2;
        auto destroy=[&](){delete victim;};
        if(stage==0)traceHook=destroy;
        if(stage==1)queryHook=destroy;
        if(stage==2)relationHook=destroy;
        if(stage==3)traceAttackHook=destroy;
        if(stage==4)applyHook=destroy;
        if(stage==5)areaHook=destroy;
        victim->FireBeam({100,200,300});
        traceHook=queryHook=relationHook=traceAttackHook=applyHook=areaHook=nullptr;
    }
    for(int stage=0;stage<4;stage++){
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        auto *target=new CBaseEntity;hitBeam(0,*target);
        if(stage==0)queryHook=[&](){delete target;};
        if(stage==1)traceAttackHook=[&](){delete target;};
        if(stage==2)applyHook=[&](){delete target;};
        if(stage==3)centerHook=[&](){delete target;};
        candidate.FireBeam({100,200,300});
        queryHook=traceAttackHook=applyHook=centerHook=nullptr;
        assert(areaStrengths.empty()&&!candidate.m_fBeamActive);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);hitBeam(0,target);
        traceAttackHook=[&](){candidate.FireBeam({100,200,300});candidate.PrimaryAttack();};
        candidate.FireBeam({100,200,300});traceAttackHook=nullptr;
        assert(beamEnds.size()==4&&beamDamage==std::vector<float>({8})&&!candidate.m_fBeamActive);
    }
    {
        auto *victim=new CSvenShockRifle;CBasePlayer owner;CBaseEntity target;setupBeam(*victim,owner);hitBeam(0,target);
        traceHook=[&](){++generation;delete victim;arena[arena.size()-3].reset();};
        victim->FireBeam({100,200,300});traceHook=nullptr;
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        owner.m_rgAmmo[3]=1;candidate.m_flNextConsume=100;
        int beforeEvents=beamEvents;candidate.FireBeam({100,200,300});
        assert(candidate.m_fDepleted&&candidate.Owner()==nullptr&&owner.m_rgAmmo[3]==0&&beamEvents==beforeEvents);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target,other;setupBeam(candidate,owner);hitBeam(0,target);
        traceAttackHook=[&](){gMultiDamage.pEntity=&other;};candidate.FireBeam({100,200,300});traceAttackHook=nullptr;
        assert(applyCalls==0&&beamDamage==std::vector<float>({8}));
    }
    for(int stage=0;stage<5;stage++){
        CSvenShockRifle candidate;auto *owner=new CBasePlayer;CBaseEntity target;setupBeam(candidate,*owner);hitBeam(0,target);
        target.targetPlayer=stage==2;
        auto destroy=[&](){delete owner;};
        if(stage==0)traceHook=destroy;
        if(stage==1)queryHook=destroy;
        if(stage==2)relationHook=destroy;
        if(stage==3)traceAttackHook=destroy;
        if(stage==4)applyHook=destroy;
        candidate.FireBeam({100,200,300});
        traceHook=queryHook=relationHook=traceAttackHook=applyHook=nullptr;
        assert(!candidate.m_fBeamActive&&candidate.Owner()==nullptr);
    }
    for(int stage=0;stage<9;stage++){
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);hitBeam(0,target);
        int beforeEvents=beamEvents;
        if(stage==0)owner.alive=false;
        if(stage==1)owner.m_pActiveItem=nullptr;
        if(stage==2)candidate.m_iPrimaryAmmoType=MAX_AMMO_SLOTS;
        if(stage==3)candidate.m_usBeam=0;
        if(stage==4)candidate.pev->dmgtime=std::numeric_limits<float>::quiet_NaN();
        if(stage==5)candidate.m_flNextConsume=std::numeric_limits<float>::infinity();
        if(stage==6)gpGlobals->v_right.x=std::numeric_limits<float>::quiet_NaN();
        if(stage==8)candidate.m_iBeamState=0;
        candidate.FireBeam(stage==7?Vector(std::numeric_limits<float>::infinity(),0,0):Vector(100,200,300));
        assert(beamEnds.empty()&&beamDamage.empty()&&beamEvents==beforeEvents&&!candidate.m_fBeamActive);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;CBaseEntity target;setupBeam(candidate,owner);hitBeam(0,target);
        int beforeEvents=beamEvents;
        traceHook=[&](){candidate.Holster();};candidate.FireBeam({100,200,300});traceHook=nullptr;
        assert(beamEnds.size()==1&&beamDamage.empty()&&beamEvents==beforeEvents&&!candidate.m_fBeamActive);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        candidate.m_iBeamState=0;beamSounds.clear();int beforeMuzzles=muzzleStarts,beforeEvents=beamEvents;
        candidate.SecondaryAttack();
        assert(candidate.m_iBeamState==1&&owner.m_rgAmmo[3]==100&&owner.m_iWeaponVolume==450);
        assert(muzzleStarts==beforeMuzzles+1&&beamEvents==beforeEvents&&beamEnds.empty());
        assert(beamSounds==std::vector<std::string>({"debris/beamstart15.wav","weapons/lhit.wav"}));
        assert(candidate.m_flNextConsume==100&&std::fabs(candidate.pev->dmgtime-100.2f)<0.0001f);
        candidate.SecondaryAttack();assert(owner.m_rgAmmo[3]==99&&beamEvents==beforeEvents+1&&beamEnds.size()==4);
        beamEnds.clear();gpGlobals->time=100.04f;candidate.SecondaryAttack();assert(owner.m_rgAmmo[3]==99);
        beamEnds.clear();gpGlobals->time=candidate.m_flNextConsume;candidate.SecondaryAttack();assert(owner.m_rgAmmo[3]==98);
        assert(muzzleStarts==beforeMuzzles+1&&beamSounds.size()==2);
        candidate.WeaponIdle();assert(candidate.m_iBeamState==0&&beamSounds.back()=="weapons/lhit_end.wav");
        assert(!candidate.m_fSecondaryActive&&!candidate.m_fBeamActive);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        candidate.m_iBeamState=0;owner.pev->flags=FL_INWATER;
        candidate.SecondaryAttack();assert(owner.m_rgAmmo[3]==95);
        candidate.SecondaryAttack();assert(owner.m_rgAmmo[3]==89);
        beamEnds.clear();candidate.SecondaryAttack();assert(owner.m_rgAmmo[3]==84);
    }
    for(int reserve:{1,5,20,21,25,26,100}){
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        candidate.m_iBeamState=0;owner.m_rgAmmo[3]=reserve;owner.pev->flags=FL_INWATER;owner.pev->waterlevel=3;
        int beforeMuzzles=muzzleStarts;
        candidate.PrimaryAttack();
        assert(owner.m_rgAmmo[3]==Q_max(0,reserve-25));
        assert(muzzleStarts==beforeMuzzles+(reserve>25));
        assert(!candidate.m_fPrimaryActive&&!candidate.m_fSecondaryActive);
        if(reserve<=25)assert(candidate.m_fDepleted&&candidate.Owner()==nullptr);
        else assert(candidate.m_flNextPrimaryAttack==100.5f&&candidate.m_iBeamState==1);
    }
    for(int state:{0,1})for(int reserve:{1,5}){
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);
        candidate.m_iBeamState=state;owner.m_rgAmmo[3]=reserve;owner.pev->flags=FL_INWATER;
        int beforeMuzzles=muzzleStarts,beforeEvents=beamEvents;
        candidate.SecondaryAttack();
        assert(candidate.m_fDepleted&&candidate.Owner()==nullptr&&!candidate.m_fSecondaryActive);
        assert(beamEvents==beforeEvents&&muzzleStarts==beforeMuzzles&&beamEnds.empty());
    }
    for(int stage=0;stage<6;stage++){
        auto *victim=new CSvenShockRifle;CBasePlayer owner;setupBeam(*victim,owner);
        victim->m_iBeamState=stage<4?0:1;
        auto destroy=[&](){delete victim;};
        if(stage==0)gunHook=destroy;
        if(stage==1)makeHook=destroy;
        if(stage==2)soundHook=destroy;
        if(stage==3)muzzleHook=destroy;
        if(stage==4)traceHook=destroy;
        if(stage==5)eventHook=destroy;
        victim->SecondaryAttack();
        gunHook=makeHook=soundHook=muzzleHook=traceHook=eventHook=nullptr;
    }
    for(int stage=0;stage<5;stage++){
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
        beamSounds.clear();int beforeMuzzles=muzzleStarts;
        soundHook=[&](){
            if(stage==0)owner.m_pActiveItem=nullptr;
            if(stage==1)owner.entry->serialnumber++;
            if(stage==2)generation++;
            if(stage==3)candidate.Holster();
            if(stage==4)gpGlobals->time=std::numeric_limits<float>::quiet_NaN();
        };
        candidate.SecondaryAttack();soundHook=nullptr;gpGlobals->time=100;
        assert(beamSounds.size()==1&&muzzleStarts==beforeMuzzles&&candidate.m_iBeamState==0);
        if(stage!=2)assert(!candidate.m_fSecondaryActive);
    }
    {
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
        int beforeMuzzles=muzzleStarts,beforeEvents=fireEvents;
        soundHook=[&](){candidate.SecondaryAttack();candidate.PrimaryAttack();};
        muzzleHook=[&](){candidate.SecondaryAttack();candidate.PrimaryAttack();};
        candidate.SecondaryAttack();soundHook=muzzleHook=nullptr;
        assert(muzzleStarts==beforeMuzzles+1&&fireEvents==beforeEvents&&owner.m_rgAmmo[3]==100);
        muzzleSuccess=false;candidate.Holster();candidate.SecondaryAttack();muzzleSuccess=true;
        assert(candidate.m_iBeamState==1&&!candidate.m_fSecondaryActive);
    }
    for(int stage=0;stage<10;stage++){
        CSvenShockRifle candidate;CBasePlayer owner;setupBeam(candidate,owner);candidate.m_iBeamState=0;
        int beforeMuzzles=muzzleStarts,beforeEvents=beamEvents;beamSounds.clear();
        if(stage==0)owner.alive=false;
        if(stage==1)owner.m_pActiveItem=nullptr;
        if(stage==2)candidate.m_iPrimaryAmmoType=MAX_AMMO_SLOTS;
        if(stage==3)owner.pev->v_angle.x=std::numeric_limits<float>::quiet_NaN();
        if(stage==4)candidate.m_usBeam=0;
        if(stage==5)gpGlobals->time=std::numeric_limits<float>::infinity();
        if(stage==6)candidate.pev->dmgtime=std::numeric_limits<float>::quiet_NaN();
        if(stage==7)candidate.m_flNextConsume=std::numeric_limits<float>::quiet_NaN();
        if(stage==8)candidate.m_iBeamState=2;
        if(stage==9)candidate.m_fPrimaryActive=TRUE;
        candidate.SecondaryAttack();gpGlobals->time=100;
        assert(muzzleStarts==beforeMuzzles&&beamEvents==beforeEvents&&beamSounds.empty());
        assert(owner.m_rgAmmo[3]==100&&!candidate.m_fSecondaryActive);
    }
    ACTUAL_BEAM_CASES
}
