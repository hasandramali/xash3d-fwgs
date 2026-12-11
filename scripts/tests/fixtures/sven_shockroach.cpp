#include <cassert>
#include <cmath>
#include <cstring>
#include <cstddef>
#include <functional>
#include <limits>
#include <memory>
#include <string>
#include <vector>
typedef float vec_t;
#include "vector.h"
#define BOOL int
#define TRUE 1
#define FALSE 0
#define EXPORT
#define FL_ONGROUND 512
#define FL_KILLME (1<<30)
#define FCAP_IMPULSE_USE 8
#define FCAP_ACROSS_TRANSITION 2
#define CLASS_ALIEN_PREY 8
#define CLASS_NONE 0
#define SOLID_SLIDEBOX 3
#define MOVETYPE_STEP 4
#define BLOOD_COLOR_YELLOW 195
#define MONSTERSTATE_NONE 0
#define MONSTERSTATE_COMBAT 2
#define ACT_IDLE 1
#define ACT_RANGE_ATTACK1 28
#define TASK_STOP_MOVING 84
#define TASK_FACE_IDEAL 28
#define TASK_RANGE_ATTACK1 34
#define TASK_RANGE_ATTACK2 35
#define TASK_SET_ACTIVITY 57
#define TASK_WAIT_RANDOM 82
#define TASK_WAIT 1
#define TASK_DIE 76
#define LAST_COMMON_TASK 1000
#define SCHED_RANGE_ATTACK1 24
#define SCHED_DIE 33
#define bits_COND_ENEMY_OCCLUDED 1
#define bits_COND_NO_AMMO_LOADED 32
#define CHAN_WEAPON 1
#define CHAN_VOICE 2
#define DMG_SLASH 4
#define DMG_SHOCK 256
#define DMG_NEVERGIB 4096
#define DAMAGE_NO 0
#define DEAD_NO 0
#define GIB_NEVER 1
#define FIELD_TIME 2
#define FIELD_BOOLEAN 3
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
#define Q_max(first,second) ((first)>(second)?(first):(second))
#define GET_PRIVATE(entry) ((entry)?(entry)->pvPrivateData:nullptr)
#define ENT(variables) ((variables)->home)
#define VARS(entry) (&(entry)->v)
#define FNullEnt(entry) (!(entry)||!(entry)->index)
#define CUSTOM_SCHEDULES
#define DEFINE_CUSTOM_SCHEDULES(name) static Schedule_t *name##Schedules[] =
#define IMPLEMENT_CUSTOM_SCHEDULES(name,base)
#define DEFINE_FIELD(type,field,kind) {offsetof(type,field),kind}
#define IMPLEMENT_SAVERESTORE(type,base) int type::Save(CSave&){return 1;} int type::Restore(CRestore&){return 1;}
#define SetTouch(method) m_pfnTouch=static_cast<void(CBaseEntity::*)(CBaseEntity*)>(method)
#define SetUse(method) (m_pfnUse=static_cast<void(CBaseEntity::*)(CBaseEntity*,CBaseEntity*,USE_TYPE,float)>(method),m_fUse=m_pfnUse!=nullptr)
#define SetThink(method) m_pfnThink=static_cast<void(CBaseEntity::*)()>(method)
#define RANDOM_SOUND_ARRAY(array) array[RANDOM_LONG(0,ARRAYSIZE(array)-1)]
#define STRING(value) (value)
#define MAKE_STRING(value) (value)
struct TYPEDESCRIPTION{size_t offset;int kind;};
class CSave{public:int WriteFields(const char*,void*,TYPEDESCRIPTION*,int);};
typedef int USE_TYPE;
class CRestore{public:int ReadFields(const char*,void*,TYPEDESCRIPTION*,int);};
struct Task_t{int iTask;float flData;};
struct Schedule_t{Task_t *tasks;int count,conditions,sounds;const char *name;};
struct MonsterEvent_t{int event;};
struct edict_t;
struct Vars{
    Vector origin=Vector(0,0,0),angles=Vector(0,0,0),velocity=Vector(0,0,0),view_ofs=Vector(0,0,0);
    Vector mins,maxs;
    float health=0,yaw_speed=0,nextthink=0;
    int modelindex=3,deadflag=0;
    int flags=FL_ONGROUND,takedamage=1,effects=99,solid=0,movetype=0;
    const char *model=nullptr;
    edict_t *home=nullptr;
    edict_t *owner=nullptr,*groundentity=nullptr;
};
typedef Vars entvars_t;
class CBaseEntity;
struct edict_t{
    int free=0,serialnumber=1,index=0;
    CBaseEntity *pvPrivateData=nullptr;
    Vars v;
};
std::vector<std::unique_ptr<edict_t>> arena;
std::function<void()> originHook,vectorHook,gravityHook,randomHook,soundHook,damageHook,radiusHook,messageHook;
std::function<void()> grantHook,playerQueryHook;
std::function<void()> saveHook,restoreHook,baseSaveHook,baseRestoreHook;
std::function<void()> randomFloatHook;
int baseSaveResult=1,baseRestoreResult=1,saveResult=1,restoreResult=1;
int grantCalls=0,removeCalls=0;
bool grantResult=false;
int damageCalls=0,events=0,baseStarts=0,baseRuns=0,completed=0;
int killedCalls=0,lastGib=0,lastSchedule=-1,radiusCalls=0;
Vars *lastAttacker=nullptr;
float lastDamage=0,gravity=800;
unsigned effectGeneration=1;
unsigned SvenShockRifleEffectsGeneration(){return effectGeneration;}
struct CBaseEntity{
    Vars *pev;
    edict_t *entry;
    void(CBaseEntity::*m_pfnTouch)(CBaseEntity*)=nullptr;
    void(CBaseEntity::*m_pfnThink)()=nullptr;
    void(CBaseEntity::*m_pfnUse)(CBaseEntity*,CBaseEntity*,USE_TYPE,float)=nullptr;
    bool m_fUse=true;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->index=arena.size();
        entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;}
    edict_t *edict(){return entry;}
    static CBaseEntity *Instance(edict_t *entry){return entry&&!entry->free?entry->pvPrivateData:nullptr;}
    virtual int Classify(){return 1;}
    virtual BOOL IsPlayer(){if(playerQueryHook)playerQueryHook();return FALSE;}
    virtual int TakeDamage(Vars*,Vars *attacker,float damage,int flags){
        assert(flags==DMG_SLASH||flags==0x1100);damageCalls++;lastDamage=damage;lastAttacker=attacker;
        if(damageHook)damageHook();return 1;}
    virtual void Killed(Vars *attacker,int gib){killedCalls++;lastAttacker=attacker;lastGib=gib;}
    void SUB_Remove(){entry->free=1;}
};
ACTUAL_HANDLES
ACTUAL_VALID
struct CBasePlayerItem:CBaseEntity{BOOL m_bExclusiveHold=FALSE;};
struct CBasePlayer:CBaseEntity{
    CBasePlayerItem *m_pActiveItem=nullptr;
    BOOL IsPlayer(){if(playerQueryHook)playerQueryHook();return TRUE;}
};
BOOL SvenTryGiveNewWeapon(CBasePlayer *player,const char *name){
    assert(player&&std::string(name)=="weapon_shockrifle");grantCalls++;
    if(grantHook)grantHook();return grantResult;
}
void UTIL_Remove(CBaseEntity *entity){removeCalls++;entity->pev->flags|=FL_KILLME;}
struct Globals{
    float time=100;
    Vector v_forward=Vector(0.6f,0.8f,0),v_up=Vector(0,0,1);
} globals,*gpGlobals=&globals;
struct Skill{float headcrabHealth=17,headcrabDmgBite=12;} gSkillData;
struct CBaseMonster:CBaseEntity{
    EHANDLE m_hEnemy={};
    float m_flNextAttack=0,m_flFieldOfView=0;
    int m_bloodColor=0,m_MonsterState=0,m_IdealActivity=0,m_fSequenceFinished=0;
    Schedule_t *m_pSchedule=nullptr;
    int Save(CSave&){if(baseSaveHook)baseSaveHook();return baseSaveResult;}
    int Restore(CRestore&){m_pSchedule=nullptr;if(baseRestoreHook)baseRestoreHook();return baseRestoreResult;}
    virtual void ChangeSchedule(Schedule_t *schedule){m_pSchedule=schedule;}
    virtual void HandleAnimEvent(MonsterEvent_t*){events++;}
    virtual void StartTask(Task_t*){baseStarts++;}
    virtual void RunTask(Task_t*){baseRuns++;}
    virtual Schedule_t *GetScheduleOfType(int kind){lastSchedule=kind;return nullptr;}
    void TaskComplete(){completed++;}
    void MonsterInit(){m_fUse=false;m_pfnUse=nullptr;}
};
float savedAt=0;
std::vector<int> savedValues;
int CSave::WriteFields(const char *name,void *object,TYPEDESCRIPTION *fields,int count){
    assert(std::string(name)=="CSvenShockRoach"&&count==3);
    savedAt=gpGlobals->time;savedValues.clear();
    for(int index=0;index<count;index++){
        int bits;memcpy(&bits,(char*)object+fields[index].offset,4);savedValues.push_back(bits);
    }
    if(saveHook)saveHook();return saveResult;
}
int CRestore::ReadFields(const char *name,void *object,TYPEDESCRIPTION *fields,int count){
    assert(std::string(name)=="CSvenShockRoach"&&count==3&&savedValues.size()==3);
    for(int index=0;index<count;index++){
        int bits=savedValues[index];
        if(fields[index].kind==FIELD_TIME){
            float value;memcpy(&value,&bits,4);value+=gpGlobals->time-savedAt;memcpy(&bits,&value,4);
        }
        memcpy((char*)object+fields[index].offset,&bits,4);
    }
    if(restoreHook)restoreHook();return restoreResult;
}
ACTUAL_HEADER
std::vector<std::string> models,sounds,played;
int PrecacheModel(const char *name){models.push_back(name);return models.size();}
int PrecacheSound(const char *name){sounds.push_back(name);return sounds.size();}
#define PRECACHE_MODEL(name) PrecacheModel(name)
#define PRECACHE_SOUND(name) PrecacheSound(name)
void SET_MODEL(edict_t *entry,const char *name){entry->v.model=name;}
void UTIL_SetSize(Vars *variables,Vector mins,Vector maxs){variables->mins=mins;variables->maxs=maxs;}
void UTIL_SetOrigin(Vars *variables,Vector origin){variables->origin=origin;if(originHook)originHook();}
void UTIL_MakeVectors(Vector){if(vectorHook)vectorHook();}
float directDamage=33,splashDamage=40;
float CVAR_GET_FLOAT(const char *name){
    if(std::string(name)=="sk_shockroach_dmg_xpl_touch")return directDamage;
    if(std::string(name)=="sk_shockroach_dmg_xpl_splash")return splashDamage;
    assert(std::string(name)=="sv_gravity");if(gravityHook)gravityHook();return gravity;}
int RANDOM_LONG(int low,int high){if(randomHook)randomHook();return high;}
float RANDOM_FLOAT(float low,float high){if(randomFloatHook)randomFloatHook();return 0.05f;}
void EMIT_SOUND_DYN(edict_t*,int channel,const char *name,float volume,float attenuation,int flags,int pitch){
    assert(volume==1&&flags==0&&pitch==100);played.push_back(name);if(soundHook)soundHook();}
void RadiusDamage(Vector origin,Vars *inflictor,Vars *attacker,float damage,float radius,int ignore,int flags){
    assert(ignore==CLASS_NONE&&flags==0x1100&&radius==damage*2.5f);
    assert(nearbyint(origin.x)==nearbyint(inflictor->origin.x));
    radiusCalls++;lastAttacker=attacker;if(radiusHook)radiusHook();}
int gmsgSRDetonate=51;
#define MSG_PVS 4
std::vector<std::vector<unsigned char>> messages;
Vector messageOrigin;
void MessageBegin(int destination,int message,Vector origin){
    assert(destination==4&&message==51);messageOrigin=origin;messages.emplace_back();}
void WriteLong(int value){const auto *bytes=reinterpret_cast<unsigned char*>(&value);
    messages.back().insert(messages.back().end(),bytes,bytes+4);}
void WriteByte(int value){messages.back().push_back(value);}
void MessageEnd(){if(messageHook)messageHook();}
#define MESSAGE_BEGIN(destination,message,origin) MessageBegin(destination,message,origin)
#define WRITE_LONG(value) WriteLong(value)
#define WRITE_BYTE(value) WriteByte(value)
#define MESSAGE_END() MessageEnd()
ACTUAL_CORE
bool near(Vector first,Vector second){return (first-second).Length()<0.002f;}
int main(){
    CSvenShockRoach roach;
    CBaseEntity enemy;
    roach.Spawn();
    assert(std::string(roach.pev->model)=="models/w_shock_rifle.mdl");
    assert(roach.pev->health==17&&roach.pev->solid==3&&roach.pev->movetype==4);
    assert(roach.pev->effects==0&&roach.m_bloodColor==195&&roach.m_flFieldOfView==0.5f);
    assert(near(roach.pev->mins,Vector(-12,-12,0))&&near(roach.pev->maxs,Vector(12,12,24)));
    assert(near(roach.pev->view_ofs,Vector(0,0,20)));
    assert(models.size()==3&&sounds.size()==11);
    roach.pev->model="models/custom.mdl";roach.pev->health=31;roach.Spawn();
    assert(roach.pev->health==31&&std::string(roach.pev->model)=="models/custom.mdl");
    assert(roach.ObjectCaps()==10&&roach.Classify()==8);
    roach.pev->origin=Vector(10,20,30);roach.SetYawSpeed();
    assert(roach.pev->yaw_speed==270&&near(roach.Center(),Vector(10,20,36)));
    assert(near(roach.BodyTarget(Vector(99,99,99)),roach.Center()));
    assert(!roach.CheckRangeAttack1(0.65f,256));
    assert(roach.CheckRangeAttack1(0.650001f,256));
    assert(!roach.CheckRangeAttack1(1,256.01f));
    roach.pev->flags=0;assert(!roach.CheckRangeAttack1(1,20));roach.pev->flags=FL_ONGROUND;
    assert(!roach.CheckRangeAttack2(1,0));
    MonsterEvent_t event={2};
    for(int mode=0;mode<3;mode++)for(float configured:{0.0f,1.0f,800.0f}){
        gravity=configured;roach.m_hEnemy=mode?&enemy:nullptr;
        if(mode==2)enemy.entry->serialnumber++;
        enemy.pev->origin=Vector(100,40,10);enemy.pev->view_ofs=Vector(0,0,20);
        roach.pev->origin=Vector(10,20,30);roach.pev->flags=FL_ONGROUND;
        roach.HandleAnimEvent(&event);
        Vector wanted(210,280,350);
        if(mode==1){float vertical=std::sqrt(2*Q_max(configured,1.0f)*16);
            wanted=Vector(90*Q_max(configured,1.0f)/vertical,20*Q_max(configured,1.0f)/vertical,vertical);}
        assert(near(roach.pev->velocity,wanted)&&roach.m_flNextAttack==102&&!(roach.pev->flags&FL_ONGROUND));
    }
    roach.m_hEnemy=&enemy;gravity=800;
    enemy.pev->origin=Vector(2000,-1000,500);roach.pev->origin=Vector(10,20,30);
    roach.HandleAnimEvent(&event);assert(std::fabs(roach.pev->velocity.Length()-650)<0.001f);
    for(float invalid:{std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}){
        assert(!roach.CheckRangeAttack1(invalid,20)&&!roach.CheckRangeAttack1(1,invalid));
        roach.pev->origin=Vector(invalid,0,0);roach.pev->velocity=Vector(1,2,3);
        roach.HandleAnimEvent(&event);assert(near(roach.pev->velocity,Vector(1,2,3)));
        roach.pev->origin=Vector(0,0,0);gravity=invalid;
        roach.HandleAnimEvent(&event);assert(near(roach.pev->velocity,Vector(1,2,3)));
    }
    gravity=800;event.event=9;roach.HandleAnimEvent(&event);assert(events==1);event.event=2;
    Task_t attack={TASK_RANGE_ATTACK1,0},other={9,0};
    roach.StartTask(&attack);assert(roach.m_IdealActivity==ACT_RANGE_ATTACK1&&roach.m_pfnTouch);
    roach.RunTask(&attack);assert(!completed&&roach.m_pfnTouch);
    roach.m_fSequenceFinished=1;roach.RunTask(&attack);
    assert(completed==1&&!roach.m_pfnTouch&&roach.m_IdealActivity==ACT_IDLE);
    roach.StartTask(&other);roach.RunTask(&other);assert(baseStarts==1&&baseRuns==1);
    Schedule_t *schedule=roach.GetScheduleOfType(SCHED_RANGE_ATTACK1);
    assert(schedule&&schedule->count==6&&schedule->conditions==33&&std::string(schedule->name)=="SRRangeAttack1");
    roach.pev->flags=0;roach.LeapTouch(&enemy);assert(damageCalls==1&&lastDamage==12);
    roach.pev->flags=FL_ONGROUND;roach.LeapTouch(&enemy);assert(damageCalls==1);
    roach.LeapTouch(&roach);assert(damageCalls==1);
    for(int phase=0;phase<5;phase++){
        auto *victim=new CSvenShockRoach;victim->m_hEnemy=&enemy;
        const auto destroy=[&](){delete victim;};
        if(phase==0)originHook=destroy;
        if(phase==1)vectorHook=destroy;
        if(phase==2)gravityHook=destroy;
        if(phase==3)randomHook=destroy;
        if(phase==4)soundHook=destroy;
        victim->HandleAnimEvent(&event);
        originHook=vectorHook=gravityHook=randomHook=soundHook=nullptr;
    }
    auto *attacker=new CSvenShockRoach;attacker->pev->flags=0;
    soundHook=[&](){delete attacker;};attacker->LeapTouch(&enemy);soundHook=nullptr;
    assert(damageCalls==1);
    auto *target=new CBaseEntity;roach.pev->flags=0;
    soundHook=[&](){delete target;};roach.LeapTouch(target);soundHook=nullptr;
    assert(damageCalls==1);
    globals.time=100;
    CSvenShockRoach lifecycle;
    lifecycle.Spawn();
    assert(!lifecycle.IsPrimed());
    lifecycle.pev->flags=0;
    auto *thrown=lifecycle.GetScheduleOfType(SCHED_DIE);
    assert(std::string(thrown->name)=="SRThrowDie"&&thrown->count==3);
    assert(thrown->tasks[1].flData==0.1f&&thrown->tasks[2].iTask==TASK_DIE);
    lifecycle.pev->groundentity=enemy.edict();
    assert(!lifecycle.GetScheduleOfType(SCHED_DIE)&&lastSchedule==SCHED_DIE);
    lifecycle.pev->groundentity=nullptr;lifecycle.pev->flags=FL_ONGROUND;
    globals.time=119;assert(!lifecycle.GetScheduleOfType(5)&&lastSchedule==5);
    globals.time=120;assert(!lifecycle.GetScheduleOfType(5)&&lastSchedule==SCHED_DIE);
    assert(std::string(lifecycle.GetScheduleOfType(SCHED_RANGE_ATTACK1)->name)=="SRRangeAttack1");
    lifecycle.Prime();
    auto *detonate=lifecycle.GetScheduleOfType(SCHED_DIE);
    assert(std::string(detonate->name)=="SRDetonate"&&detonate->count==3);
    assert(detonate->tasks[1].flData==0.6f&&detonate->tasks[2].iTask==LAST_COMMON_TASK+1);
    lifecycle.StartTask(&detonate->tasks[2]);
    assert(lifecycle.IsPrimed()&&lifecycle.m_pfnTouch&&lifecycle.m_IdealActivity==ACT_RANGE_ATTACK1);
    lifecycle.pev->velocity=Vector(0,0,10);
    int beforeKilled=killedCalls;lifecycle.RunTask(&detonate->tasks[2]);assert(killedCalls==beforeKilled);
    lifecycle.pev->velocity.z=-1;lifecycle.pev->owner=enemy.edict();
    lifecycle.pev->origin=Vector(1.25f,-123.5f,70000);
    lifecycle.RunTask(&detonate->tasks[2]);
    assert(killedCalls==beforeKilled+1&&lastGib==GIB_NEVER&&radiusCalls==1);
    assert(!lifecycle.pev->modelindex&&!lifecycle.pev->takedamage&&!lifecycle.m_pfnTouch&&!lifecycle.m_fUse);
    assert(lifecycle.m_pfnThink&&std::fabs(lifecycle.pev->nextthink-120.1f)<0.0001f);
    assert(messages.size()==1&&messages.back().size()==13&&messages.back().back()==64);
    Vector decoded;std::memcpy(&decoded.x,messages.back().data(),12);
    assert(near(decoded,lifecycle.pev->origin)&&near(messageOrigin,decoded));
    lifecycle.DetonateTouch(&enemy);lifecycle.Killed(nullptr,2);
    assert(killedCalls==beforeKilled+1&&radiusCalls==1&&messages.size()==1);
    globals.time=100;
    for(int classification=0;classification<2;classification++){
        CSvenShockRoach explosive;explosive.Spawn();explosive.Prime();
        explosive.pev->owner=enemy.edict();
        int beforeDamage=damageCalls;int beforeRadius=radiusCalls;
        explosive.DetonateTouch(classification?static_cast<CBaseEntity*>(&explosive):&enemy);
        assert(damageCalls==beforeDamage+(classification?0:1)&&radiusCalls==beforeRadius+1);
        if(!classification)assert(lastDamage==33);
    }
    for(int stage=0;stage<3;stage++){
        auto *explosive=new CSvenShockRoach;explosive->Spawn();explosive->Prime();
        const auto destroy=[&](){delete explosive;};
        if(stage==0)damageHook=destroy;
        if(stage==1)radiusHook=destroy;
        if(stage==2)messageHook=destroy;
        beforeKilled=killedCalls;
        explosive->DetonateTouch(&enemy);
        assert(killedCalls==beforeKilled);
        damageHook=radiusHook=messageHook=nullptr;
    }
    CSvenShockRoach recursive;recursive.Spawn();recursive.Prime();
    damageHook=[&](){recursive.DetonateTouch(&enemy);recursive.Killed(nullptr,2);};
    beforeKilled=killedCalls;recursive.DetonateTouch(&enemy);damageHook=nullptr;
    assert(killedCalls==beforeKilled+1);
    CSvenShockRoach ordinary;ordinary.Spawn();beforeKilled=killedCalls;
    const int beforeRadius=radiusCalls;ordinary.Killed(enemy.pev,2);
    assert(killedCalls==beforeKilled+1&&lastGib==2&&radiusCalls==beforeRadius);
    for(float invalid:{-1.0f,0.0f,std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}){
        CSvenShockRoach invalidDamage;invalidDamage.Spawn();invalidDamage.Prime();
        directDamage=splashDamage=invalid;
        const int beforeDamage=damageCalls;const int oldRadius=radiusCalls;
        const auto oldMessages=messages.size();
        invalidDamage.DetonateTouch(&enemy);
        assert(damageCalls==beforeDamage&&radiusCalls==oldRadius&&messages.size()==oldMessages+1);
    }
    directDamage=33;splashDamage=40;
    CSvenShockRoach noOrigin;noOrigin.Spawn();noOrigin.Prime();
    noOrigin.pev->origin.x=std::numeric_limits<float>::quiet_NaN();
    beforeKilled=killedCalls;noOrigin.DetonateTouch(&enemy);assert(killedCalls==beforeKilled);
    noOrigin.pev->origin.x=0;noOrigin.DetonateTouch(&enemy);assert(killedCalls==beforeKilled+1);
    CSvenShockRoach noPresentation;noPresentation.Spawn();noPresentation.Prime();
    gmsgSRDetonate=0;const auto oldMessages=messages.size();
    beforeKilled=killedCalls;noPresentation.DetonateTouch(nullptr);
    assert(killedCalls==beforeKilled+1&&messages.size()==oldMessages);gmsgSRDetonate=51;
    CSvenShockRoach ownerLoss;ownerLoss.Spawn();ownerLoss.Prime();
    auto *source=new CBaseEntity;ownerLoss.pev->owner=source->edict();
    damageHook=[&](){assert(lastAttacker==source->pev);delete source;};
    radiusHook=[&](){assert(!lastAttacker);};
    ownerLoss.DetonateTouch(&enemy);damageHook=radiusHook=nullptr;
    CSvenShockRoach noPrivate;noPrivate.Spawn();noPrivate.Prime();
    CBaseEntity ownerWithoutPrivate;
    ownerWithoutPrivate.entry->pvPrivateData=nullptr;
    noPrivate.pev->owner=ownerWithoutPrivate.edict();
    radiusHook=[&](){assert(lastAttacker==ownerWithoutPrivate.pev);};
    noPrivate.DetonateTouch(&enemy);radiusHook=nullptr;
    {
        CSvenShockRoach pickup;pickup.Spawn();CBasePlayer player;CBasePlayerItem active;
        assert(pickup.m_fUse&&pickup.m_pfnUse);
        for(int gate=0;gate<5;gate++){
            pickup.pev->deadflag=gate==0?1:0;
            pickup.pev->flags=gate==1?0:FL_ONGROUND;
            player.m_pActiveItem=gate==4?&active:nullptr;active.m_bExclusiveHold=TRUE;
            int before=grantCalls;
            pickup.PickupUse(gate==2?nullptr:gate==3?&enemy:&player,nullptr,3,0);
            assert(grantCalls==before);
        }
        pickup.pev->deadflag=0;pickup.pev->flags=FL_ONGROUND;player.m_pActiveItem=nullptr;
        grantResult=false;int before=grantCalls,removed=removeCalls;
        pickup.PickupUse(&player,nullptr,3,0);
        assert(grantCalls==before+1&&removeCalls==removed&&pickup.m_fUse);
        player.m_pActiveItem=&active;active.entry->free=1;active.m_bExclusiveHold=TRUE;
        pickup.PickupUse(&player,nullptr,3,0);assert(grantCalls==before+2);
        active.entry->free=0;active.m_bExclusiveHold=FALSE;
        grantHook=[&](){pickup.PickupUse(&player,nullptr,3,0);};
        pickup.PickupUse(&player,nullptr,3,0);grantHook=nullptr;
        assert(grantCalls==before+3&&removeCalls==removed);
        grantResult=true;pickup.PickupUse(&player,nullptr,3,0);
        assert(grantCalls==before+4&&removeCalls==removed+1&&!pickup.m_fUse);
        pickup.PickupUse(&player,nullptr,3,0);assert(grantCalls==before+4);
    }
    {
        CSvenShockRoach pickup;pickup.Spawn();auto *player=new CBasePlayer;
        grantResult=true;grantHook=[&](){delete player;};int removed=removeCalls;
        pickup.PickupUse(player,nullptr,3,0);grantHook=nullptr;
        assert(removeCalls==removed&&pickup.m_fUse);
        CBasePlayer next;pickup.PickupUse(&next,nullptr,3,0);assert(removeCalls==removed+1);
    }
    {
        auto *pickup=new CSvenShockRoach;pickup->Spawn();CBasePlayer player;
        int removed=removeCalls;
        grantHook=[&](){delete pickup;};pickup->PickupUse(&player,nullptr,3,0);grantHook=nullptr;
        assert(removeCalls==removed);
    }
    {
        auto *pickup=new CSvenShockRoach;pickup->Spawn();CBasePlayer player;
        playerQueryHook=[&](){delete pickup;};int before=grantCalls;
        pickup->PickupUse(&player,nullptr,3,0);playerQueryHook=nullptr;
        assert(grantCalls==before);
    }
    {
        CBasePlayer player;auto *pickup=new CSvenShockRoach;pickup->Spawn();
        int removed=removeCalls;
        grantHook=[&](){++effectGeneration;delete pickup;arena.back().reset();};
        pickup->PickupUse(&player,nullptr,3,0);grantHook=nullptr;
        assert(removeCalls==removed);
    }
    {
        CSvenShockRoach selected;selected.Spawn();CBaseMonster *base=&selected;
        assert(!selected.IsPrimed());
        base->ChangeSchedule(shockRoachDetonateSchedule);
        assert(selected.IsPrimed()&&selected.m_pSchedule==shockRoachDetonateSchedule);
        base->ChangeSchedule(shockRoachAttackSchedule);assert(selected.IsPrimed());
        base->ChangeSchedule(nullptr);assert(selected.m_pSchedule==shockRoachAttackSchedule);
        Task_t landing={TASK_SHOCKROACH_WAIT_FOR_LANDING,0};
        int started=baseStarts,ran=baseRuns,done=completed;
        selected.StartTask(&landing);selected.pev->flags=0;selected.pev->groundentity=nullptr;
        selected.RunTask(&landing);assert(completed==done);
        selected.pev->flags=FL_ONGROUND;selected.RunTask(&landing);assert(completed==done+1);
        selected.pev->flags=0;selected.pev->groundentity=enemy.edict();
        selected.RunTask(&landing);assert(completed==done+2);
        assert(baseStarts==started&&baseRuns==ran);
    }
    {
        gpGlobals->time=100;CSvenShockRoach original;original.Spawn();original.Prime();
        CSave save;CRestore restore;assert(original.Save(save));
        gpGlobals->time=300;CSvenShockRoach restored;restored.Spawn();assert(restored.Restore(restore));
        assert(restored.IsPrimed());
        gpGlobals->time=319;restored.GetScheduleOfType(11);assert(lastSchedule==11);
        gpGlobals->time=320;restored.GetScheduleOfType(11);assert(lastSchedule==SCHED_DIE);
        baseSaveResult=0;assert(!original.Save(save));baseSaveResult=1;
        baseRestoreResult=0;assert(!restored.Restore(restore));baseRestoreResult=1;
        restoreResult=0;assert(!restored.Restore(restore));restoreResult=1;
        float invalid=std::numeric_limits<float>::quiet_NaN();memcpy(&savedValues[0],&invalid,4);
        assert(!restored.Restore(restore));gpGlobals->time=100;
    }
    {
        CSvenShockRoach source;source.Spawn();CSave save;CRestore restore;source.Save(save);
        CSvenShockRoach latched;latched.Spawn();CBasePlayer player;grantResult=true;
        latched.PickupUse(&player,nullptr,3,0);latched.pev->flags=FL_ONGROUND;
        int before=grantCalls;latched.PickupUse(&player,nullptr,3,0);assert(grantCalls==before);
        assert(latched.Restore(restore));latched.PickupUse(&player,nullptr,3,0);assert(grantCalls==before+1);
    }
    {
        CSvenShockRoach source;source.Spawn();source.Prime();source.DetonateTouch(nullptr);
        CSave save;CRestore restore;assert(source.Save(save));
        CSvenShockRoach restored;restored.Spawn();assert(restored.Restore(restore));
        int before=radiusCalls,dead=killedCalls;restored.DetonateTouch(nullptr);restored.Killed(nullptr,2);
        assert(radiusCalls==before&&killedCalls==dead);
    }
    for(int stage=0;stage<4;stage++){
        CSvenShockRoach source;source.Spawn();CSave save;CRestore restore;source.Save(save);
        auto *victim=new CSvenShockRoach;victim->Spawn();
        auto destroy=[&](){delete victim;};
        if(stage==0)baseSaveHook=destroy;
        if(stage==1)saveHook=destroy;
        if(stage==2)baseRestoreHook=destroy;
        if(stage==3)restoreHook=destroy;
        assert(!(stage<2?victim->Save(save):victim->Restore(restore)));
        baseSaveHook=saveHook=baseRestoreHook=restoreHook=nullptr;
    }
    for(int stage=0;stage<2;stage++){
        auto *victim=new CSvenShockRoach;victim->Spawn();victim->m_MonsterState=MONSTERSTATE_COMBAT;
        const auto count=played.size();auto destroy=[&](){delete victim;};
        if(stage==0)randomFloatHook=destroy;
        else randomHook=destroy;
        victim->PrescheduleThink();randomFloatHook=randomHook=nullptr;assert(played.size()==count);
    }
    auto *oldMapRoach=new CSvenShockRoach;oldMapRoach->Spawn();oldMapRoach->Prime();
    beforeKilled=killedCalls;
    radiusHook=[&](){
        ++effectGeneration;delete oldMapRoach;
        arena.back().reset();
    };
    oldMapRoach->DetonateTouch(&enemy);radiusHook=nullptr;
    assert(killedCalls==beforeKilled);
}
