#include <cassert>
#include <functional>
#include <memory>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME (1<<30)
#define EF_NODRAW 128
#define GR_WEAPON_RESPAWN_YES 1
#define GR_WEAPON_RESPAWN_NO 0
#define STRING(value) (value)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
#define ENT(vars) ((vars)->home)
#define ALERT(...) do { errors++; } while(0)
#define at_console 0
using string_t = const char *;
struct Vector { float x=1,y=2,z=3; };
class CBaseEntity;
struct edict_t;
struct Vars {
    int flags=0,effects=0;
    float nextthink=0;
    string_t classname="weapon_uzi";
    Vector angles;
    edict_t *home=nullptr,*owner=nullptr;
};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
class CBaseEntity {
public:
    edict_t *entry;Vars *pev;
    bool touch=true,think=false;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->pvPrivateData=nullptr;entry->serialnumber++;}
    virtual CBaseEntity *Respawn(){return nullptr;}
    edict_t *edict(){return entry;}
    void SetTouch(std::nullptr_t){touch=false;}
    template<class Callback> void SetThink(Callback){think=true;}
    static CBaseEntity *Create(const char *,const Vector &,const Vector &,edict_t *);
};
ACTUAL_HANDLES
class CBasePlayerItem : public CBaseEntity {
public:
    CBaseEntity *Respawn();
    void CheckRespawn();
    void AttemptToMaterialize(){}
};
struct Rules {
    int policy=GR_WEAPON_RESPAWN_YES;
    std::function<void()> policyHook,spotHook,timeHook;
    int WeaponShouldRespawn(CBasePlayerItem *){if(policyHook)policyHook();return policy;}
    Vector VecWeaponRespawnSpot(CBasePlayerItem *){if(spotHook)spotHook();return Vector();}
    float FlWeaponRespawnTime(CBasePlayerItem *){if(timeHook)timeHook();return 123;}
} rules,*g_pGameRules=&rules;
std::function<void()> createHook,floorHook;
CBasePlayerItem *created=nullptr;
bool failCreate=false;
int errors=0,createCalls=0,floorCalls=0;
CBaseEntity *CBaseEntity::Create(const char *,const Vector &,const Vector &,edict_t *){
    createCalls++;
    if(failCreate)return nullptr;
    created=new CBasePlayerItem;
    if(createHook)createHook();
    return created;
}
void UTIL_Remove(CBaseEntity *entity){entity->pev->flags|=FL_KILLME;}
void DropToFloor(edict_t *){floorCalls++;if(floorHook)floorHook();}
#define DROP_TO_FLOOR(entry) DropToFloor(entry)
ACTUAL_METHODS
class Variant : public CBasePlayerItem {
public:
    int calls=0;
    CBaseEntity *Respawn(){calls++;return nullptr;}
};
int main(){
    Variant variant;
    CBasePlayerItem *base=&variant;
    base->CheckRespawn();assert(variant.calls==1);
    rules.policy=GR_WEAPON_RESPAWN_NO;base->CheckRespawn();assert(variant.calls==1);
    rules.policy=GR_WEAPON_RESPAWN_YES;
    CBasePlayerItem original;
    CBaseEntity *replacement=original.Respawn();
    assert(replacement==created && !replacement->touch && replacement->think);
    assert(replacement->pev->effects==EF_NODRAW && replacement->pev->nextthink==123);
    assert(floorCalls==1);delete created;created=nullptr;
    failCreate=true;assert(!original.Respawn() && errors==1);failCreate=false;
    for(int stage=0;stage<5;stage++){
        CBasePlayerItem *weapon=new CBasePlayerItem;
        auto destroy=[&](){delete weapon;weapon=nullptr;};
        if(stage==0)rules.policyHook=destroy;
        if(stage==1)rules.spotHook=destroy;
        if(stage==2)createHook=destroy;
        if(stage==3)floorHook=destroy;
        if(stage==4)rules.timeHook=destroy;
        int before=createCalls;
        if(stage==0)weapon->CheckRespawn();else assert(!weapon->Respawn());
        assert(!weapon);
        if(stage<2)assert(createCalls==before);
        else {assert(created->pev->flags&FL_KILLME);delete created;created=nullptr;}
        rules.policyHook=rules.spotHook=rules.timeHook=createHook=floorHook=nullptr;
    }
    for(int stage=0;stage<2;stage++){
        auto destroy=[](){delete created;created=nullptr;};
        if(stage==0)floorHook=destroy;else rules.timeHook=destroy;
        assert(!original.Respawn() && !created);
        floorHook=rules.timeHook=nullptr;
    }
    floorHook=[](){created->pev->flags|=FL_KILLME;};
    assert(!original.Respawn());delete created;created=nullptr;floorHook=nullptr;
    rules.timeHook=[](){created->entry->serialnumber++;};
    assert(!original.Respawn());
    assert(!(created->pev->flags&FL_KILLME));
    delete created;created=nullptr;rules.timeHook=nullptr;
    CBasePlayerItem recycled;
    createHook=[&](){recycled.entry->serialnumber++;};
    assert(!recycled.Respawn() && (created->pev->flags&FL_KILLME));
    delete created;created=nullptr;createHook=nullptr;
}
