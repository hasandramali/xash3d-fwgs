#include <cassert>
#include <cmath>
#include <functional>
#include <memory>
#include <utility>
#include <vector>
#include <string>
typedef float vec_t;
#include "vector.h"
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME (1<<30)
#define DAMAGE_NO 0
#define DEAD_DEAD 2
#define DEAD_NO 0
#define MAX_AMMO_SLOTS 32
#include "customentity.h"
#define CHAN_AUTO 0
#define ATTN_NORM 0.8f
#define Q_min(first,second) ((first)<(second)?(first):(second))
#define DMG_SHOCK 256
#define MSG_BROADCAST 0
#define SVC_TEMPENTITY 23
#define TE_BEAMPOINTS 0
#define kRenderGlow 3
#define kRenderFxNoDissipation 14
#define MOVETYPE_FOLLOW 12
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
#define ENT(vars) ((vars)->home)
#define ENTINDEX(entry) EntityIndex(entry)
#define FNullEnt(entry) (!(entry)||!(entry)->index)
class CBaseEntity;
struct edict_t;
struct Vars {
    int flags=0,takedamage=1,deadflag=0;
    float scale=0,renderamt=0,framerate=1,health=100,animtime=0,nextthink=0;
    int effects=4,spawnflags=4,rendermode=0,renderfx=0,skin=0,body=0,movetype=0;
    Vector rendercolor,origin,v_angle=Vector(1,2,3);
    int sequence=0;
    edict_t *aiment=nullptr;
    edict_t *home=nullptr;
};
struct edict_t {
    int free=0,serialnumber=1,index=0;
    CBaseEntity *pvPrivateData=nullptr;
    Vars v;
};
std::function<void()> indexHook;
int EntityIndex(edict_t *entry){
    const int result=entry->index;if(indexHook)indexHook();return result;
}
std::vector<std::unique_ptr<edict_t>> arena;
std::vector<edict_t*> candidates;
std::function<void()> bodyHook,traceHook,damageHook,attackHook,applyHook,findHook;
int attacks=0,damages=0,clears=0,applies=0,messages=0,finds=0;
float lastDamage=0,fraction=1;
bool startsolid=false,blocked=false,repeatCursor=false;
Vector lastDirection,lastEndpoint;
edict_t *expectedIgnore=nullptr;
Vars *expectedOwner=nullptr;
struct TraceResult {float flFraction=1;int fStartSolid=0;edict_t *pHit=nullptr;Vector vecEndPos;};
class CBaseEntity {
public:
    edict_t *entry;Vars *pev;Vector position=Vector(200,200,300);
    CBaseEntity(){
        arena.emplace_back(new edict_t);entry=arena.back().get();entry->index=arena.size();
        entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;
    }
    virtual ~CBaseEntity(){entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;}
    edict_t *edict(){return entry;}
    static CBaseEntity *Instance(edict_t *entry){return entry&&!entry->free?entry->pvPrivateData:nullptr;}
    virtual Vector BodyTarget(const Vector &source){
        assert(source==Vector(100,200,300));const Vector result=position;
        if(bodyHook)bodyHook();return result;
    }
    virtual void TakeDamage(Vars *inflictor,Vars *attacker,float value,int flags){
        assert(inflictor==expectedOwner&&attacker==expectedOwner&&flags==0x08000100);
        damages++;lastDamage=value;if(damageHook)damageHook();
    }
    virtual void TraceAttack(Vars *attacker,float value,Vector direction,TraceResult *trace,int flags){
        assert(attacker==expectedOwner&&flags==0x08000100);attacks++;lastDamage=value;
        lastDirection=direction;lastEndpoint=trace->vecEndPos;if(attackHook)attackHook();
    }
};
ACTUAL_HANDLES
class CBasePlayerWeapon;
std::function<void()> gunHook;
class CBasePlayer:public CBaseEntity {
public:
    CBasePlayerWeapon *m_pActiveItem=nullptr;
    int m_rgAmmo[MAX_AMMO_SLOTS]={};
    unsigned random_seed=123;
    Vector GetGunPosition(){if(gunHook)gunHook();return Vector(100,200,300);}
};
class CBasePlayerWeapon:public CBaseEntity {
public:
    CBasePlayer *m_pPlayer=nullptr;int m_iPrimaryAmmoType=3;
    EHANDLE muzzle[4]={};
};
std::function<void()> spriteHook,removeHook;
std::vector<std::unique_ptr<CBaseEntity>> sprites;
bool failSprite=false;
int spriteCreates=0,spriteRemoves=0;
const Vector g_vecZero=Vector(0,0,0);
class CSprite:public CBaseEntity {
public:
    static CSprite *SpriteCreate(const char *model,const Vector &origin,BOOL animate){
        assert(std::string(model)=="sprites/blueflare1.spr"&&origin==g_vecZero&&!animate);
        spriteCreates++;if(failSprite)return nullptr;
        auto *sprite=new CSprite;sprites.emplace_back(sprite);
        if(spriteHook)spriteHook();return sprite;
    }
    void SetScale(float scale){pev->scale=scale;}
    void SetTransparency(int mode,int red,int green,int blue,int amount,int effect){
        pev->rendermode=mode;pev->rendercolor=Vector(red,green,blue);
        pev->renderamt=amount;pev->renderfx=effect;
    }
};
void UTIL_Remove(CBaseEntity *entity){
    spriteRemoves++;entity->pev->flags|=FL_KILLME;if(removeHook)removeHook();
}
ACTUAL_VALID
struct Globals {int maxEntities=10000;float time=100;Vector v_forward,v_right;} globals,*gpGlobals=&globals;
std::function<void()> randomHook,vectorHook,beamHook,endEntityHook,relinkHook,soundHook;
float sparkGate=0.1f,sparkSoundGate=0.8f;
int sharedCalls=0,randomCalls=0,beamCreates=0,sparkSounds=0,lastSparkPitch=0;
int sparkAttachment=4,sparkSound=5;
bool failBeam=false;
std::vector<std::unique_ptr<CBaseEntity>> beams;
std::vector<std::string> precachedModels,precachedSounds;
int PrecacheModel(const char *name){precachedModels.push_back(name);return precachedModels.size();}
int PrecacheSound(const char *name){precachedSounds.push_back(name);return precachedSounds.size();}
#define PRECACHE_MODEL(name) PrecacheModel(name)
#define PRECACHE_SOUND(name) PrecacheSound(name)
float UTIL_SharedRandomFloat(unsigned seed,float low,float high){
    assert(seed==123);int call=sharedCalls++;
    float unit=call==0?sparkGate:call==5?sparkSoundGate:0.1f;
    float result=low+(high-low)*unit;if(randomHook)randomHook();return result;
}
int RANDOM_LONG(int low,int high){
    randomCalls++;assert((low==1&&high==4)||(low==0&&high==5));
    int result=low==1?sparkAttachment:sparkSound;if(randomHook)randomHook();return result;
}
void UTIL_MakeVectors(Vector angles){
    assert(angles==Vector(9,2,3));gpGlobals->v_forward=Vector(1,2,3);gpGlobals->v_right=Vector(7,8,9);
    if(vectorHook)vectorHook();
}
void EmitSpark(edict_t *owner,int channel,const char *name,float volume,float attenuation,int flags,int pitch){
    assert(owner==ENT(expectedOwner)&&channel==0&&volume==1&&attenuation==0.8f&&flags==0);
    assert(std::string(name)==std::string("buttons/spark")+char('1'+sparkSound)+".wav");
    assert(pitch>=100&&pitch<=120);lastSparkPitch=pitch;sparkSounds++;if(soundHook)soundHook();
}
#define EMIT_SOUND_DYN(...) EmitSpark(__VA_ARGS__)
class CBeam:public CBaseEntity {
public:
    bool removeScheduled=false;
    static CBeam *BeamCreate(const char *name,int width){
        assert(std::string(name)=="sprites/lgtning.spr"&&width>=5&&width<=55);
        beamCreates++;if(failBeam)return nullptr;
        auto *beam=new CBeam;beams.emplace_back(beam);beam->pev->scale=width;beam->pev->renderamt=255;
        if(beamHook)beamHook();return beam;
    }
    void SetType(int type){pev->rendermode=(pev->rendermode&0xf0)|type;}
    void SetStartPos(Vector point){pev->origin=point;}
    void SetEndEntity(int index){
        pev->skin=(pev->skin&0xf000)|index;pev->aiment=arena[index-1].get();if(endEntityHook)endEntityHook();
    }
    void SetStartAttachment(int attachment){pev->sequence=(pev->sequence&0xfff)|(attachment<<12);}
    void SetEndAttachment(int attachment){pev->skin=(pev->skin&0xfff)|(attachment<<12);}
    void RelinkBeam(){if(relinkHook)relinkHook();}
    void SetFlags(int flags){pev->rendermode=(pev->rendermode&0xf)|(flags&0xf0);}
    void SetScrollRate(int rate){pev->animtime=rate;}
    void SetNoise(int noise){pev->body=noise;}
    void SetColor(int red,int green,int blue){pev->rendercolor=Vector(red,green,blue);}
    void LiveForTime(float lifetime){assert(lifetime==0.05f);removeScheduled=true;pev->nextthink=gpGlobals->time+lifetime;}
};
edict_t *FindSphere(edict_t *cursor,Vector origin,float radius){
    assert(origin==Vector(100,200,300)&&radius==256);finds++;
    if(findHook)findHook();
    if(repeatCursor&&cursor)return cursor;
    const int after=cursor&&!cursor->free?cursor->index:0;
    for(auto *entry:candidates)if(!entry->free&&entry->index>after)return entry;
    return nullptr;
}
#define FIND_ENTITY_IN_SPHERE(...) FindSphere(__VA_ARGS__)
enum IGNORE_MONSTERS {dont_ignore_monsters};
void UTIL_TraceLine(Vector source,Vector destination,IGNORE_MONSTERS,edict_t *ignore,TraceResult *trace){
    assert(ignore==expectedIgnore);trace->flFraction=fraction;trace->fStartSolid=startsolid;
    trace->pHit=blocked?nullptr:(candidates.empty()?nullptr:candidates.back());
    trace->vecEndPos=source+(destination-source)*fraction;
    if(traceHook)traceHook();
}
void ClearMultiDamage(){clears++;}
void ApplyMultiDamage(Vars *inflictor,Vars *attacker){
    assert(inflictor==expectedOwner&&attacker==expectedOwner);applies++;if(applyHook)applyHook();
}
std::vector<std::pair<std::string,float>> payload;
void Message(int destination,int message){
    assert(destination==0&&message==23);messages++;payload.clear();
}
#define MESSAGE_BEGIN(...) Message(__VA_ARGS__)
#define MESSAGE_END() do{}while(0)
void WRITE_BYTE(int value){payload.emplace_back("byte",value);}
void WRITE_SHORT(int value){payload.emplace_back("short",value);}
void WRITE_COORD(float value){payload.emplace_back("coord",value);}
ACTUAL_AREA
struct Scene {
    std::unique_ptr<CBasePlayer> owner{new CBasePlayer};
    std::unique_ptr<CBasePlayerWeapon> weapon{new CBasePlayerWeapon};
    std::unique_ptr<CBaseEntity> target{new CBaseEntity};
    Vector origin=Vector(100,200,300);
    Scene(){
        bodyHook=traceHook=damageHook=attackHook=applyHook=findHook=nullptr;
        attacks=damages=clears=applies=messages=finds=0;fraction=1;
        startsolid=blocked=repeatCursor=false;payload.clear();
        spriteHook=indexHook=removeHook=nullptr;failSprite=false;spriteCreates=spriteRemoves=0;sprites.clear();
        owner->m_pActiveItem=weapon.get();weapon->m_pPlayer=owner.get();
        expectedOwner=owner->pev;expectedIgnore=target->edict();candidates={target->edict()};
        gunHook=randomHook=vectorHook=beamHook=endEntityHook=relinkHook=soundHook=nullptr;
        sharedCalls=randomCalls=beamCreates=sparkSounds=0;failBeam=false;
        sparkGate=0.1f;sparkSoundGate=0.8f;sparkAttachment=4;sparkSound=5;beams.clear();
        gpGlobals->time=100;owner->m_rgAmmo[3]=25;
    }
    void Run(float strength=12,int sprite=77){
        SvenShockRifleAreaHit(weapon.get(),origin,expectedIgnore,strength,sprite);
    }
};
int main(){
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==4);
        edict_t *first=slots[0].Get();
        first->v.scale=9;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==4&&slots[0].Get()==first);
        assert(first->v.scale==9);
        for(int index=0;index<4;index++){
            auto *sprite=static_cast<CSprite*>(CBaseEntity::Instance(slots[index].Get()));
            assert(sprite&&sprite->pev->body==index+1&&sprite->pev->skin==scene.owner->edict()->index);
            assert(sprite->pev->spawnflags==0x8004&&sprite->pev->effects==4);
        }
        SvenRemoveShockRifleMuzzleSprites(slots);
        assert(spriteRemoves==4);for(auto &slot:slots)assert(!slot.Get());
        SvenRemoveShockRifleMuzzleSprites(slots);assert(spriteRemoves==4);
    }
    for(int failure=0;failure<4;failure++){
        Scene scene;auto &slots=scene.weapon->muzzle;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        auto *stale=slots[1].Get();
        if(failure==0)stale->serialnumber++;
        if(failure==1)stale->free=1;
        if(failure==2)stale->pvPrivateData=nullptr;
        if(failure==3)stale->v.flags|=FL_KILLME;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==5);
        assert(slots[1].Get()!=stale);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;failSprite=true;
        assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==4);
        for(auto &slot:slots)assert(!slot.Get());
        failSprite=false;assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==8);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        spriteHook=[] { if(spriteCreates==2)failSprite=true; };
        assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        assert(slots[0].Get()&&slots[1].Get()&&!slots[2].Get()&&!slots[3].Get());
        spriteHook=nullptr;failSprite=false;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==6);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        spriteHook=[&]{if(spriteCreates==2)scene.owner->m_pActiveItem=nullptr;};
        assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        assert(spriteCreates==2&&spriteRemoves==2);for(auto &slot:slots)assert(!slot.Get());
    }
    {
        Scene scene;auto *weapon=scene.weapon.get();auto &slots=weapon->muzzle;
        spriteHook=[&]{if(spriteCreates==2)scene.weapon.reset();};
        assert(!SvenEnsureShockRifleMuzzleSprites(weapon,slots)&&spriteCreates==2&&spriteRemoves==2);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        spriteHook=[&]{if(spriteCreates==2)scene.owner.reset();};
        assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==2&&spriteRemoves==2);
        for(auto &slot:slots)assert(!slot.Get());
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        spriteHook=[&]{assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));};
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==4);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        spriteHook=[&]{if(spriteCreates==2)SvenResetShockRifleEffects();};
        assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots)&&spriteCreates==2);
    }
    {
        Scene scene;auto *weapon=scene.weapon.get();auto &slots=weapon->muzzle;
        spriteHook=[&]{
            if(spriteCreates!=2)return;
            SvenResetShockRifleEffects();scene.weapon.reset();sprites.clear();
        };
        assert(!SvenEnsureShockRifleMuzzleSprites(weapon,slots)&&spriteCreates==2&&!spriteRemoves);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;std::unique_ptr<CBaseEntity> replacement{new CBaseEntity};
        spriteHook=[&]{slots[0]=replacement.get();};
        assert(!SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        assert(slots[0].Get()==replacement->edict()&&spriteRemoves==1);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        bool replaced=false;
        removeHook=[&]{
            if(replaced)return;replaced=true;
            assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        };
        SvenRemoveShockRifleMuzzleSprites(slots);
        assert(spriteCreates==8&&spriteRemoves==4);for(auto &slot:slots)assert(slot.Get());
    }
    {
        Scene scene;auto *weapon=scene.weapon.get();auto &slots=weapon->muzzle;
        assert(SvenEnsureShockRifleMuzzleSprites(weapon,slots));
        removeHook=[&]{scene.weapon.reset();};
        SvenRemoveShockRifleMuzzleSprites(slots);assert(spriteRemoves==4);
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        assert(SvenEnsureShockRifleMuzzleSprites(scene.weapon.get(),slots));
        removeHook=[] { SvenResetShockRifleEffects(); };
        SvenRemoveShockRifleMuzzleSprites(slots);assert(spriteRemoves==1);
        for(auto &slot:slots)assert(!slot.Get());
    }
    {
        Scene scene;auto &slots=scene.weapon->muzzle;
        CSprite *sprite=SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1);
        for(auto &slot:slots)slot=sprite;
        SvenRemoveShockRifleMuzzleSprites(slots);assert(spriteRemoves==1);
    }
    SvenPrecacheShockRifleEffects();
    assert(precachedModels==std::vector<std::string>({"sprites/blueflare1.spr","sprites/lgtning.spr"}));
    assert(precachedSounds.size()==6&&precachedSounds.front()=="buttons/spark1.wav"&&precachedSounds.back()=="buttons/spark6.wav");
    for(int charge:{0,1,24,25,26,29,30,31}){
        Scene scene;scene.owner->m_rgAmmo[3]=charge;
        SvenShockRifleLowChargeEffects(scene.weapon.get());
        if(charge>=30){assert(!beamCreates&&!sparkSounds);continue;}
        const float fraction=Q_min((30-charge)/5.0f,1.0f);
        const int base=int(5+20*fraction);
        assert(beamCreates==1&&beams.size()==1&&sparkSounds==1&&sharedCalls==6&&randomCalls==2);
        assert(lastSparkPitch==int(100+20*fraction));
        auto *beam=static_cast<CBeam*>(beams.front().get());
        assert(beam->pev->scale==int(base+30*fraction*0.1f)&&beam->pev->renderamt==255);
        assert(beam->pev->spawnflags==0x8004&&beam->pev->effects==4&&beam->pev->rendermode==0x41);
        assert(beam->pev->skin==int(0x4000|scene.owner->edict()->index));
        assert(beam->pev->aiment==scene.owner->edict()&&beam->pev->sequence==0&&beam->pev->body==100);
        assert(beam->pev->animtime==50&&beam->pev->rendercolor==Vector(96,180,255));
        assert(beam->removeScheduled&&std::fabs(beam->pev->nextthink-100.05f)<0.0001f);
        Vector expected=Vector(152,280,408)+Vector(1,1,1)*(-0.8f*(8+16*fraction));
        assert((beam->pev->origin-expected).Length()<0.0001f);
        assert(scene.owner->m_rgAmmo[3]==charge);
    }
    for(float gate:{0.7f,0.6f}){
        Scene scene;sparkSoundGate=gate;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&!sparkSounds);
    }
    {
        Scene scene;failBeam=true;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&beams.empty()&&sparkSounds==1);
    }
    for(int attachment=1;attachment<=4;attachment++){
        for(int sound=0;sound<6;sound++){
            Scene scene;sparkAttachment=attachment;sparkSound=sound;
            SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&sparkSounds==1);
            assert((beams.front()->pev->skin>>12)==attachment);
        }
    }
    for(int attachment:{0,5}){
        Scene scene;sparkAttachment=attachment;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    for(int sound:{-1,6}){
        Scene scene;sparkSound=sound;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&!sparkSounds);
    }
    for(int ammo:{-1,MAX_AMMO_SLOTS}){
        Scene scene;scene.weapon->m_iPrimaryAmmoType=ammo;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!sharedCalls&&!beamCreates&&!sparkSounds);
    }
    for(int charge:{-1,100,2147483647}){
        Scene scene;scene.owner->m_rgAmmo[3]=charge;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!sharedCalls&&!beamCreates&&!sparkSounds);
    }
    for(int scenario=0;scenario<5;scenario++){
        Scene scene;
        if(scenario==0)scene.owner->pev->deadflag=DEAD_DEAD;
        if(scenario==1)scene.owner->pev->health=0;
        if(scenario==2)scene.owner->m_pActiveItem=nullptr;
        if(scenario==3)scene.weapon->m_pPlayer=nullptr;
        if(scenario==4)scene.owner->pev->health=NAN;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    for(float gate:{NAN,INFINITY,-1.0f,1.0f}){
        Scene scene;sparkGate=gate;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    {
        Scene scene;gunHook=[&]{scene.owner->m_rgAmmo[3]++;};
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    {
        Scene scene;vectorHook=[&]{scene.owner->m_pActiveItem=nullptr;};
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    {
        Scene scene;scene.owner->pev->v_angle.x=NAN;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    {
        Scene scene;vectorHook=[] { gpGlobals->v_forward.x=INFINITY; };
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    {
        Scene scene;scene.owner->entry->index=4096;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    {
        Scene scene;randomHook=[&]{scene.weapon.reset();};
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(!beamCreates&&!sparkSounds);
    }
    for(int phase=0;phase<3;phase++){
        Scene scene;
        auto stripped=[&]{scene.weapon.reset();};
        if(phase==0)beamHook=stripped;
        if(phase==1)endEntityHook=stripped;
        if(phase==2)relinkHook=stripped;
        SvenShockRifleLowChargeEffects(scene.weapon.get());
        assert(beamCreates==1&&!sparkSounds&&spriteRemoves==1);
        auto *beam=static_cast<CBeam*>(beams.front().get());
        assert((beam->pev->flags&FL_KILLME)&&!beam->removeScheduled);
    }
    {
        Scene scene;beamHook=[&]{scene.owner.reset();};
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&!sparkSounds&&spriteRemoves==1);
    }
    {
        Scene scene;beamHook=[] { gpGlobals->time=INFINITY; };
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&!sparkSounds&&spriteRemoves==1);
    }
    for(int phase=0;phase<2;phase++){
        Scene scene;
        auto reused=[&]{beams.front()->entry->serialnumber++;beams.front()->entry->pvPrivateData=nullptr;};
        if(phase==0)beamHook=reused;
        if(phase==1)relinkHook=reused;
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&!spriteRemoves);
        assert(!static_cast<CBeam*>(beams.front().get())->removeScheduled);
    }
    {
        Scene scene;beamHook=[&]{SvenShockRifleLowChargeEffects(scene.weapon.get());};
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&sparkSounds==1);
    }
    {
        Scene scene;beamHook=[] { SvenResetShockRifleEffects(); };
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&!sparkSounds&&!spriteRemoves);
        assert(!static_cast<CBeam*>(beams.front().get())->removeScheduled);
    }
    {
        Scene scene;soundHook=[&]{scene.weapon.reset();};
        SvenShockRifleLowChargeEffects(scene.weapon.get());assert(beamCreates==1&&sparkSounds==1);
    }
    for(int attachment=1;attachment<=4;attachment++){
        Scene scene;auto *sprite=SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),attachment);
        assert(sprite&&spriteCreates==1&&!spriteRemoves);
        assert(sprite->pev->scale==0.5f&&sprite->pev->renderamt==255&&sprite->pev->framerate==0);
        assert(sprite->pev->rendermode==3&&sprite->pev->renderfx==14);
        assert(sprite->pev->rendercolor==Vector(96,180,255)&&sprite->pev->effects==4);
        assert(sprite->pev->spawnflags==0x8004);
        assert(sprite->pev->skin==scene.owner->edict()->index&&sprite->pev->body==attachment);
        assert(sprite->pev->aiment==scene.owner->edict()&&sprite->pev->movetype==12);
    }
    for(int attachment:{-1,0,5,100}){
        Scene scene;
        assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),attachment)&&!spriteCreates);
    }
    {
        Scene scene;
        assert(!SvenCreateShockRifleMuzzleSprite(nullptr,1)&&!spriteCreates);
        scene.owner->m_pActiveItem=nullptr;
        assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1)&&!spriteCreates);
        scene.weapon->m_pPlayer=nullptr;
        assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1)&&!spriteCreates);
    }
    {
        Scene scene;failSprite=true;
        assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1)&&spriteCreates==1&&!spriteRemoves);
    }
    for(int loss=0;loss<3;loss++){
        Scene scene;
        indexHook=[&]{
            if(loss==0)scene.weapon.reset();
            if(loss==1)scene.owner.reset();
            if(loss==2)SvenResetShockRifleEffects();
        };
        assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1)&&!spriteCreates);
    }
    for(int loss=0;loss<8;loss++){
        Scene scene;
        spriteHook=[&]{
            if(loss==0)scene.weapon.reset();
            if(loss==1)scene.owner.reset();
            if(loss==2)scene.owner->m_pActiveItem=nullptr;
            if(loss==3)scene.weapon->m_pPlayer=nullptr;
            if(loss==4)SvenResetShockRifleEffects();
            if(loss==5){
                auto *entry=scene.weapon->edict();const int serial=entry->serialnumber;
                scene.weapon.reset();entry->free=0;entry->serialnumber=serial;
            }
            if(loss==6){
                auto *entry=scene.owner->edict();const int serial=entry->serialnumber;
                scene.owner.reset();entry->free=0;entry->serialnumber=serial;
            }
            if(loss==7)sprites.back()->pev->flags|=FL_KILLME;
        };
        assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1)&&spriteCreates==1);
        assert(spriteRemoves==(loss==4||loss==7?0:1));
    }
    {
        Scene scene;
        spriteHook=[&]{assert(!SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),2));};
        assert(SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),1)&&spriteCreates==1);
    }
    {
        Scene scene;scene.Run();
        assert(damages==1&&!attacks&&lastDamage==8&&messages==1&&finds==2);
        std::vector<std::pair<std::string,float>> expected={{"byte",0}};
        for(float value:{100,200,300,200,200,300})expected.emplace_back("coord",value);
        expected.emplace_back("short",77);
        for(float value:{0,0,1,20,100,96,180,255,255,50})expected.emplace_back("byte",value);
        assert(payload==expected);
    }
    {
        Scene scene;fraction=0.5f;scene.Run();
        assert(attacks==1&&!damages&&clears==1&&applies==1&&messages==1&&lastDamage==8);
        assert(lastDirection==Vector(1,0,0)&&lastEndpoint==Vector(150,200,300));
    }
    {
        Scene scene;startsolid=true;scene.Run();
        assert(attacks==1&&!damages&&lastDirection==Vector(0,0,1)&&lastEndpoint==scene.origin);
    }
    {
        Scene scene;fraction=0.5f;blocked=true;scene.Run();assert(!damages&&!attacks&&!messages);
    }
    for(int skip:{0,1,2}){
        Scene scene;
        if(skip==0)scene.target->pev->takedamage=0;
        if(skip==1)scene.target->pev->deadflag=2;
        if(skip==2)candidates={scene.owner->edict()};
        scene.Run();assert(!damages&&!attacks&&!messages);
    }
    {
        Scene scene;scene.target->pev->deadflag=1;scene.Run();assert(damages==1);
    }
    for(float invalid:{0.0f,-1.0f,INFINITY,NAN}){
        Scene scene;scene.Run(invalid);assert(!finds&&!damages&&!messages);
    }
    {
        Scene scene;scene.origin.x=NAN;scene.Run();assert(!finds&&!damages&&!messages);
    }
    {
        Scene scene;scene.target->position.x=NAN;scene.Run();assert(!damages&&!messages);
    }
    for(float invalid:{-1.0f,2.0f,INFINITY,NAN}){
        Scene scene;fraction=invalid;scene.Run();assert(!damages&&!attacks&&!messages);
    }
    for(int sprite:{0,-1,32768,65535,65536}){
        Scene scene;scene.Run(12,sprite);assert(damages==1&&!messages);
    }
    {
        Scene scene;expectedIgnore=nullptr;scene.Run();assert(damages==1);
    }
    {
        Scene scene;repeatCursor=true;scene.Run();assert(damages==1&&finds==2);
    }
    {
        Scene scene;damageHook=[&]{scene.Run();};scene.Run();assert(damages==1&&messages==1);
        damageHook=nullptr;scene.Run();assert(damages==2&&messages==2);
    }
    {
        Scene scene;bodyHook=[&]{scene.target.reset();};scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;bodyHook=[&]{scene.owner.reset();};scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;bodyHook=[&]{scene.target->edict()->serialnumber++;};
        scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;bodyHook=[&]{scene.target->edict()->pvPrivateData=nullptr;};
        scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;CBaseEntity later;
        candidates.push_back(later.edict());
        damageHook=[&]{scene.target.reset();expectedIgnore=nullptr;damageHook=nullptr;};
        scene.Run();assert(damages==2&&messages==2);
    }
    {
        Scene scene;traceHook=[&]{scene.target.reset();};scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;traceHook=[&]{scene.weapon.reset();};scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;damageHook=[&]{scene.weapon.reset();};scene.Run();assert(damages==1&&!messages);
    }
    {
        Scene scene;damageHook=[&]{scene.owner.reset();};scene.Run();assert(damages==1&&!messages);
    }
    {
        Scene scene;damageHook=[&]{
            auto *entry=scene.weapon->edict();const int serial=entry->serialnumber;
            scene.weapon.reset();entry->free=0;entry->serialnumber=serial;
        };
        scene.Run();assert(damages==1&&!messages);
    }
    {
        Scene scene;damageHook=[&]{
            auto *entry=scene.owner->edict();const int serial=entry->serialnumber;
            scene.owner.reset();entry->free=0;entry->serialnumber=serial;
        };
        scene.Run();assert(damages==1&&!messages);
    }
    {
        Scene scene;fraction=0.5f;attackHook=[&]{scene.target.reset();};
        scene.Run();assert(attacks==1&&clears==2&&!applies&&!messages);
    }
    {
        Scene scene;fraction=0.5f;applyHook=[&]{scene.weapon.reset();};
        scene.Run();assert(applies==1&&!messages);
    }
    {
        Scene scene;damageHook=[&]{scene.owner->m_pActiveItem=nullptr;};
        scene.Run();assert(damages==1&&!messages);
    }
    {
        Scene scene;findHook=[&]{scene.weapon.reset();};scene.Run();assert(!damages&&!messages);
    }
    {
        Scene scene;damageHook=[] { SvenResetShockRifleEffects(); };
        scene.Run();assert(damages==1&&!messages);
        damageHook=nullptr;scene.Run();assert(damages==2&&messages==1);
    }
    {
        Scene scene;std::unique_ptr<CBaseEntity> later{new CBaseEntity};
        candidates.push_back(later->edict());damageHook=[&]{later.reset();};
        scene.Run();assert(damages==1&&messages==1);
    }
    {
        std::vector<std::unique_ptr<CBasePlayerWeapon>> weapons;
        std::vector<std::unique_ptr<ShockAreaScope>> scopes;
        for(unsigned index=0;index<9;index++){
            weapons.emplace_back(new CBasePlayerWeapon);
            scopes.emplace_back(new ShockAreaScope(weapons.back().get()));
            assert(bool(scopes.back()->Entered())==(index<8));
        }
        while(!scopes.empty())scopes.pop_back();
        ShockAreaScope first(weapons[0].get()),duplicate(weapons[0].get());
        assert(first.Entered()&&!duplicate.Entered());
        SvenResetShockRifleEffects();assert(!first.Entered());
        ShockAreaScope nextMap(weapons[0].get());assert(nextMap.Entered());
    }
}
