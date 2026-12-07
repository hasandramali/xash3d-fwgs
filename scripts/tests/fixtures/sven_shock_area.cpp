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
    float scale=0,renderamt=0,framerate=1;
    int effects=4,rendermode=0,renderfx=0,skin=0,body=0,movetype=0;
    Vector rendercolor;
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
class CBasePlayerWeapon;
class CBasePlayer:public CBaseEntity {public:CBasePlayerWeapon *m_pActiveItem=nullptr;};
class CBasePlayerWeapon:public CBaseEntity {public:CBasePlayer *m_pPlayer=nullptr;};
std::function<void()> spriteHook;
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
    spriteRemoves++;entity->pev->flags|=FL_KILLME;
}
ACTUAL_HANDLES
ACTUAL_VALID
struct Globals {int maxEntities=10000;} globals,*gpGlobals=&globals;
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
        spriteHook=indexHook=nullptr;failSprite=false;spriteCreates=spriteRemoves=0;sprites.clear();
        owner->m_pActiveItem=weapon.get();weapon->m_pPlayer=owner.get();
        expectedOwner=owner->pev;expectedIgnore=target->edict();candidates={target->edict()};
    }
    void Run(float strength=12,int sprite=77){
        SvenShockRifleAreaHit(weapon.get(),origin,expectedIgnore,strength,sprite);
    }
};
int main(){
    for(int attachment=1;attachment<=4;attachment++){
        Scene scene;auto *sprite=SvenCreateShockRifleMuzzleSprite(scene.weapon.get(),attachment);
        assert(sprite&&spriteCreates==1&&!spriteRemoves);
        assert(sprite->pev->scale==0.5f&&sprite->pev->renderamt==255&&sprite->pev->framerate==0);
        assert(sprite->pev->rendermode==3&&sprite->pev->renderfx==14);
        assert(sprite->pev->rendercolor==Vector(96,180,255)&&sprite->pev->effects==0x8004);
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
        assert(spriteRemoves==(loss==7?0:1));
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
