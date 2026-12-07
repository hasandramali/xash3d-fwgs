#include <cassert>
#include <cmath>
#include <cstring>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define EXPORT
#define FL_KILLME (1<<30)
#define FL_CLIENT 8
#define MOVETYPE_BOUNCEMISSILE 11
#define SOLID_BBOX 2
#define DAMAGE_NO 0
#define DMG_SHOCK 256
#define GIB_ALWAYS 2
#define MSG_PVS 4
#define DECAL_OFSCORCH1 42
#define BEAM_FSHADEOUT 128
#define MAKE_STRING(text) (text)
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
#define ENT(vars) ((vars)->home)
#define LINK_ENTITY_TO_CLASS(...)
#define DEFINE_ARRAY(...) {0}
#define DEFINE_FIELD(...) {0}
#define IMPLEMENT_SAVERESTORE(name,base) int name::Save(CSave&){return 1;} int name::Restore(CRestore&){return 1;}
struct CSave {};
struct CRestore {};
struct TYPEDESCRIPTION {int unused;};
struct Vector {
    float data[3];
    Vector(float first=0,float second=0,float third=0):data{first,second,third}{}
    float &operator[](unsigned axis){return data[axis];}
    float operator[](unsigned axis)const{return data[axis];}
};
Vector g_vecZero;
class CBaseEntity;
struct edict_t;
struct Vars {
    int flags=0,movetype=0,solid=0,skin=0,sequence=0,takedamage=0;
    float nextthink=0,health=100;
    Vector origin,velocity;
    const char *classname="",*model="";
    edict_t *owner=nullptr,*home=nullptr;
};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
std::function<void()> damageHook,bloodHook,removeHook,createHook;
int baseRemoves=0,damageCalls=0,kills=0,blood=0,sparks=0,decals=0,roll=0,failBeam=-1;
float playerDamage=20,npcDamage=40,lastDamage=0;
Vars *lastAttacker=nullptr;
int lastFlags=0;
class CBaseEntity {
public:
    edict_t *entry; Vars *pev;
    using Think=void(CBaseEntity::*)();
    Think think=nullptr;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    edict_t *edict(){return entry;}
    int entindex(){return int(entry->serialnumber)+10;}
    static CBaseEntity *Instance(edict_t *entry){return entry&&!entry->free?entry->pvPrivateData:nullptr;}
    virtual void UpdateOnRemove(){baseRemoves++;}
    template<typename Owner>void SetThink(void(Owner::*callback)()){think=static_cast<Think>(callback);}
    void SetThink(std::nullptr_t){think=nullptr;}
    void SetTouch(std::nullptr_t){}
    void SUB_Remove(){UpdateOnRemove();pev->flags|=FL_KILLME;}
    virtual void Killed(Vars *attacker,int mode){assert(mode==GIB_ALWAYS);kills++;lastAttacker=attacker;if(damageHook)damageHook();}
    virtual void TakeDamage(Vars *,Vars *attacker,float value,int flags){damageCalls++;lastDamage=value;lastAttacker=attacker;lastFlags=flags;if(damageHook)damageHook();}
    virtual int BloodColor(){if(bloodHook)bloodHook();return 247;}
};
ACTUAL_HANDLES
ACTUAL_VALID
struct Globals {float time=100;} globals,*gpGlobals=&globals;
std::vector<std::string> models,sounds;
void PRECACHE_MODEL(const char *path){models.push_back(path);}
void PRECACHE_SOUND(const char *path){sounds.push_back(path);}
void SET_MODEL(edict_t *entry,const char *path){entry->v.model=path;}
void UTIL_SetSize(Vars *,Vector minimum,Vector maximum){for(unsigned axis=0;axis<3;axis++)assert(!minimum[axis]&&!maximum[axis]);}
void UTIL_SetOrigin(Vars *vars,Vector origin){vars->origin=origin;}
void UTIL_Remove(CBaseEntity *entity){entity->UpdateOnRemove();entity->pev->flags|=FL_KILLME;if(removeHook)removeHook();}
class CBeam:public CBaseEntity {
public:
    int width=0,start=0,end=0,firstAttachment=0,lastAttachment=0,red=0,green=0,blue=0,brightness=0,noise=0,flags=0;
    static std::vector<std::unique_ptr<CBeam>> beams;
    static CBeam *BeamCreate(const char *path,int width){
        assert(!std::strcmp(path,"sprites/lgtning.spr"));
        if(int(beams.size())==failBeam)return nullptr;
        beams.emplace_back(new CBeam);CBeam *beam=beams.back().get();beam->width=width;
        if(createHook)createHook();return beam;
    }
    void EntsInit(int first,int last){start=first;end=last;}
    void SetStartAttachment(int value){firstAttachment=value;pev->sequence=value<<12;}
    void SetEndAttachment(int value){lastAttachment=value;pev->skin=value<<12;}
    void SetColor(int first,int second,int third){red=first;green=second;blue=third;}
    void SetBrightness(int value){brightness=value;}
    void SetNoise(int value){noise=value;}
    void SetFlags(int value){flags=value;}
};
std::vector<std::unique_ptr<CBeam>> CBeam::beams;
int gmsgShkFlash=33;
std::vector<unsigned char> payload;
int messages=0;
void Message(int destination,int message,Vector origin){
    assert(destination==MSG_PVS&&message==gmsgShkFlash);assert(origin[0]==1.25f);payload.clear();messages++;
}
#define MESSAGE_BEGIN(...) Message(__VA_ARGS__)
void WRITE_LONG(int value){auto *bytes=reinterpret_cast<unsigned char*>(&value);payload.insert(payload.end(),bytes,bytes+4);}
void WRITE_BYTE(int value){payload.push_back(value);}
#define MESSAGE_END() do{}while(0)
float CVAR_GET_FLOAT(const char *name){return !std::strcmp(name,"sk_plr_shockrifle")?playerDamage:npcDamage;}
int RANDOM_LONG(int low,int high){return low==0&&high==5?roll:low;}
void UTIL_BloodDrips(Vector,Vector,int color,int amount){assert(color==247&&amount==15);blood++;}
void UTIL_Sparks(Vector){sparks++;}
struct TraceResult {};
TraceResult UTIL_GetGlobalTrace(){return {};}
void UTIL_DecalTrace(TraceResult *,int decal){assert(decal==42);decals++;}
ACTUAL_PROJECTILE
CSvenShockBeam *Create(){
    auto *projectile=new CSvenShockBeam;
    projectile->pev->origin=Vector(1.25f,-123.5f,70000);
    projectile->pev->velocity=Vector(2000,0,0);
    projectile->Spawn();return projectile;
}
void Reset(){
    damageHook=bloodHook=removeHook=createHook=nullptr;damageCalls=kills=blood=sparks=decals=messages=0;
    roll=0;failBeam=-1;CBeam::beams.clear();models.clear();sounds.clear();playerDamage=20;npcDamage=40;
}
int main(){
    Reset();
    auto *projectile=Create();CBaseEntity wall;
    assert(projectile->pev->movetype==11&&projectile->pev->solid==2);
    assert(models.size()==3&&sounds.size()==1);
    assert(!std::strcmp(projectile->pev->model,"models/shock_effect.mdl"));
    (projectile->*projectile->think)();assert(!projectile->think);
    assert(CBeam::beams.size()==2);
    projectile->CreateBeams();assert(CBeam::beams.size()==2);
    auto &first=*CBeam::beams[0];auto &second=*CBeam::beams[1];
    assert(first.width==40&&first.firstAttachment==1&&first.noise==40&&first.flags==128);
    assert(first.red==180&&first.green==255&&first.blue==96&&first.brightness==100);
    assert(second.width==80&&second.green==200&&second.brightness==200&&second.noise==0);
    projectile->Touch(&wall);assert(sparks==1&&decals==1&&messages==1&&payload.size()==13);
    float coordinates[3];std::memcpy(coordinates,payload.data(),12);
    assert(coordinates[0]==1.25f&&coordinates[1]==-123.5f&&coordinates[2]==70000&&payload[12]==1);
    assert(!first.pev->sequence&&!first.pev->skin&&(first.pev->flags&FL_KILLME));
    assert(second.pev->flags&FL_KILLME);
    projectile->Touch(&wall);assert(messages==1);
    (projectile->*projectile->think)();delete projectile;
    for(bool player:{false,true}){
        Reset();CBaseEntity owner,target;owner.pev->flags=player?FL_CLIENT:0;target.pev->takedamage=1;
        projectile=Create();projectile->pev->owner=owner.edict();projectile->Touch(&target);
        assert(damageCalls==1&&lastDamage==(player?20:40)&&lastAttacker==owner.pev);
        assert(lastFlags==(256|(1<<27))&&blood==1&&messages==1&&!sparks);
        delete projectile;
    }
    Reset();CBaseEntity target;target.pev->takedamage=1;target.pev->flags=FL_CLIENT;target.pev->health=10;
    projectile=Create();roll=5;projectile->Touch(&target);assert(kills==1&&!damageCalls);delete projectile;
    for(float damage:{0.0f,-1.0f,INFINITY,NAN}){
        Reset();npcDamage=damage;projectile=Create();projectile->Touch(&target);assert(!damageCalls&&messages==1);delete projectile;
    }
    Reset();projectile=Create();damageHook=[&]{delete projectile;projectile=nullptr;};
    projectile->Touch(&target);assert(!projectile&&!messages);
    Reset();projectile=Create();bloodHook=[&]{delete projectile;projectile=nullptr;};
    projectile->Touch(&target);assert(!projectile&&!messages);
    Reset();projectile=Create();(projectile->*projectile->think)();
    removeHook=[&]{projectile->Touch(&target);};
    projectile->Touch(&target);assert(messages==1&&damageCalls==1);delete projectile;
    Reset();projectile=Create();(projectile->*projectile->think)();
    removeHook=[&]{projectile->Touch(&target);projectile->CreateBeams();};
    projectile->UpdateOnRemove();
    assert(!messages&&!damageCalls&&!projectile->think&&CBeam::beams.size()==2);
    for(auto &beam:CBeam::beams)assert(beam->pev->flags&FL_KILLME);
    projectile->Touch(&target);projectile->CreateBeams();
    assert(!messages&&!damageCalls&&CBeam::beams.size()==2);
    delete projectile;
    Reset();projectile=Create();(projectile->*projectile->think)();
    removeHook=[&]{if(projectile){auto *deleted=projectile;projectile=nullptr;delete deleted;}};
    auto *invoked=projectile;invoked->Touch(&target);assert(!projectile&&!messages);
    Reset();projectile=Create();createHook=[&]{delete projectile;projectile=nullptr;};
    invoked=projectile;invoked->CreateBeams();assert(!projectile&&(CBeam::beams[0]->pev->flags&FL_KILLME));
    Reset();projectile=Create();createHook=[&]{projectile->Touch(&wall);};
    projectile->CreateBeams();assert(messages==1&&CBeam::beams.size()==1&&(CBeam::beams[0]->pev->flags&FL_KILLME));
    delete projectile;
    Reset();failBeam=0;projectile=Create();projectile->CreateBeams();assert(CBeam::beams.empty());delete projectile;
    Reset();
}
