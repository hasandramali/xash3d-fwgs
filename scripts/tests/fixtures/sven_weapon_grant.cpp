#include <cassert>
#include <cmath>
#include <cstring>
#include <functional>
#include <limits>
#include <memory>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define DEAD_NO 0
#define MAX_WEAPONS 64
#define MAX_ITEM_TYPES 6
#define FL_KILLME (1<<30)
#define FL_ONGROUND 512
#define SF_NORESPAWN (1<<30)
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
#define FNullEnt(entry) (!(entry)||!(entry)->index)
#define VARS(entry) (&(entry)->v)
#define ENT(variables) ((variables)->home)
#define GET_PRIVATE(entry) ((entry)?(entry)->pvPrivateData:nullptr)
#define MAKE_STRING(value) (value)
struct Vector{float x=0,y=0,z=0;};
typedef int USE_TYPE;
struct edict_t;
struct entvars_t{
    Vector origin;
    float health=100;
    int deadflag=0,flags=0,spawnflags=0;
    edict_t *owner=nullptr,*aiment=nullptr,*home=nullptr;
    const char *classname="player";
};
class CBaseEntity;
struct edict_t{
    int free=0,serialnumber=1,index=0;
    entvars_t v;
    void *pvPrivateData=nullptr;
};
std::vector<std::unique_ptr<edict_t>> arena;
class CBaseEntity{
public:
    entvars_t *pev;
    edict_t *entry;
    CBaseEntity(){arena.emplace_back(new edict_t);entry=arena.back().get();entry->index=arena.size();
        entry->pvPrivateData=this;pev=&entry->v;pev->home=entry;}
    virtual ~CBaseEntity(){entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;}
    virtual BOOL IsPlayer(){return FALSE;}
    edict_t *edict(){return entry;}
    static CBaseEntity *Instance(edict_t *entry){return entry&&!entry->free?(CBaseEntity*)entry->pvPrivateData:nullptr;}
};
ACTUAL_HANDLES
ACTUAL_VALID
struct ItemInfo{int iId=0;const char *pszName=nullptr;};
class CBasePlayer;
class CBasePlayerItem:public CBaseEntity{
public:
    static ItemInfo ItemInfoArray[MAX_WEAPONS];
    CBasePlayer *m_pPlayer=nullptr;
    CBasePlayerItem *m_pNext=nullptr;
    BOOL m_bExclusiveHold=FALSE;
};
ItemInfo CBasePlayerItem::ItemInfoArray[MAX_WEAPONS];
class CBasePlayer:public CBaseEntity{
public:
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    CBasePlayerItem *m_pActiveItem=nullptr;
    BOOL IsPlayer(){return TRUE;}
};
struct Globals{int maxEntities=128;} globals,*gpGlobals=&globals;
BOOL FClassnameIs(entvars_t *variables,const char *name){return !strcmp(variables->classname,name);}
std::vector<std::unique_ptr<CBasePlayerItem>> gifts;
std::function<void()> factoryHook,spawnHook,touchHook,removeHook;
int factories=0,spawns=0,touches=0,removes=0,spawnResult=0;
bool failFactory=false,attach=true;
edict_t *lastGift=nullptr;
edict_t *CREATE_NAMED_ENTITY(const char *name){
    factories++;if(failFactory)return nullptr;
    gifts.emplace_back(new CBasePlayerItem);
    lastGift=gifts.back()->edict();lastGift->v.classname=name;
    if(factoryHook)factoryHook();return lastGift;
}
int DispatchSpawn(edict_t *entry){
    spawns++;assert(entry==lastGift);assert(entry->v.spawnflags&SF_NORESPAWN);
    if(spawnHook)spawnHook();return spawnResult;
}
void DispatchTouch(edict_t *item,edict_t *owner){
    touches++;
    if(attach){
        auto *weapon=(CBasePlayerItem*)item->pvPrivateData;
        auto *player=(CBasePlayer*)owner->pvPrivateData;
        weapon->m_pPlayer=player;weapon->m_pNext=player->m_rgpPlayerItems[4];
        player->m_rgpPlayerItems[4]=weapon;
        item->v.owner=owner;item->v.aiment=owner;
    }
    if(touchHook)touchHook();
}
void REMOVE_ENTITY(edict_t *entry){
    removes++;entry->free=1;entry->serialnumber++;entry->pvPrivateData=nullptr;
    if(removeHook)removeHook();
}
ACTUAL_CORE
unsigned pickupGeneration=0;
unsigned SvenShockRifleEffectsGeneration(){return pickupGeneration;}
int roachRemoves=0;
void UTIL_Remove(CBaseEntity *entity){roachRemoves++;entity->pev->flags|=FL_KILLME;}
class CSvenShockRoach:public CBaseEntity{
public:
    BOOL m_fPickupInProgress=FALSE,m_fDetonated=FALSE;
    bool useDisabled=false;
    CSvenShockRoach(){pev->flags=FL_ONGROUND;}
    void PickupUse(CBaseEntity*,CBaseEntity*,USE_TYPE,float);
};
#define SetUse(method) useDisabled=true
ACTUAL_ROACH_PICKUP
void reset(){
    factoryHook=spawnHook=touchHook=removeHook=nullptr;
    factories=spawns=touches=removes=spawnResult=roachRemoves=0;
    failFactory=false;attach=true;lastGift=nullptr;
    SvenResetWeaponGrants();
    for(auto &info:CBasePlayerItem::ItemInfoArray)info=ItemInfo{};
    CBasePlayerItem::ItemInfoArray[28]={28,"weapon_test"};
}
int main(){
    reset();{
        CBasePlayerItem::ItemInfoArray[28].pszName="weapon_shockrifle";
        CBasePlayer player;CSvenShockRoach roach;
        attach=false;roach.PickupUse(&player,nullptr,3,0);
        assert(removes==1&&roachRemoves==0&&!roach.useDisabled&&factories==1);
        attach=true;roach.PickupUse(&player,nullptr,3,0);
        assert(roachRemoves==1&&roach.useDisabled&&factories==2);
        assert(player.m_rgpPlayerItems[4]&&player.m_rgpPlayerItems[4]->m_pPlayer==&player);
        roach.PickupUse(&player,nullptr,3,0);assert(roachRemoves==1&&factories==2);
        CSvenShockRoach duplicate;duplicate.PickupUse(&player,nullptr,3,0);
        assert(roachRemoves==1&&factories==2&&!duplicate.useDisabled);
        CBasePlayer other;other.m_pActiveItem=player.m_rgpPlayerItems[4];
        other.m_pActiveItem->m_bExclusiveHold=TRUE;
        CSvenShockRoach blocked;blocked.PickupUse(&other,nullptr,3,0);
        assert(roachRemoves==1&&factories==2&&!blocked.useDisabled);
    }
    reset();{
        CBasePlayer player;CSvenShockRoach roach;
        roach.PickupUse(&player,nullptr,3,0);
        assert(factories==0&&roachRemoves==0&&!roach.useDisabled);
        CBasePlayerItem::ItemInfoArray[28].pszName="weapon_shockrifle";spawnResult=-1;
        roach.PickupUse(&player,nullptr,3,0);assert(factories==1&&removes==1&&roachRemoves==0);
        spawnResult=0;roach.PickupUse(&player,nullptr,3,0);assert(roachRemoves==1);
    }
    reset();{
        CBasePlayer player;player.pev->origin={1,2,3};
        assert(SvenTryGiveNewWeapon(&player,"weapon_test"));
        assert(factories==1&&spawns==1&&touches==1&&removes==0);
        assert(lastGift->v.origin.z==3&&player.m_rgpPlayerItems[4]);
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(factories==1);
    }
    reset();{
        CBasePlayer player;
        assert(!SvenTryGiveNewWeapon(nullptr,"weapon_test"));
        assert(!SvenTryGiveNewWeapon(&player,nullptr));
        assert(!SvenTryGiveNewWeapon(&player,""));
        assert(!SvenTryGiveNewWeapon(&player,"weapon_unknown"));
        CBasePlayerItem::ItemInfoArray[28].iId=9;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(factories==0);
    }
    reset();{
        CBasePlayer player;player.pev->deadflag=1;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));player.pev->deadflag=0;
        player.pev->health=std::numeric_limits<float>::quiet_NaN();
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));player.pev->health=100;
        player.pev->origin.x=std::numeric_limits<float>::infinity();
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(factories==0);
    }
    reset();{
        CBasePlayer player;failFactory=true;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(spawns==0&&removes==0);
    }
    reset();{
        CBasePlayer player;spawnResult=-1;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(touches==0&&removes==1);
    }
    reset();{
        CBasePlayer player;attach=false;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(touches==1&&removes==1);
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==2);
    }
    reset();{
        CBasePlayer player;spawnHook=[](){lastGift->v.classname="changed";};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(touches==0&&removes==1);
    }
    reset();{
        CBasePlayer player;factoryHook=[](){lastGift->pvPrivateData=nullptr;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(spawns==0&&removes==1);
    }
    reset();{
        CBasePlayer player;factoryHook=[](){lastGift->free=1;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(spawns==0&&removes==0);
    }
    reset();{
        CBasePlayer player;spawnHook=[](){lastGift->free=1;lastGift->serialnumber++;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0&&touches==0);
    }
    reset();{
        CBasePlayer player;attach=false;
        touchHook=[](){lastGift->free=1;lastGift->serialnumber++;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player;CBasePlayerItem replacement;attach=false;
        touchHook=[&](){lastGift->pvPrivateData=&replacement;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player;CBasePlayerItem replacement;
        spawnHook=[&](){lastGift->pvPrivateData=&replacement;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0&&touches==0);
    }
    reset();{
        CBasePlayer player;attach=false;
        touchHook=[](){lastGift->serialnumber++;};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player;
        touchHook=[](){lastGift->v.classname="changed";};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player,other;attach=false;
        touchHook=[&](){lastGift->v.owner=other.edict();};
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player;attach=false;
        touchHook=[&](){
            auto *weapon=(CBasePlayerItem*)lastGift->pvPrivateData;
            weapon->m_pPlayer=&player;player.m_rgpPlayerItems[4]=weapon;
        };
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player;CBasePlayerItem item;
        item.m_pPlayer=&player;item.m_pNext=&item;player.m_rgpPlayerItems[0]=&item;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(factories==0);
    }
    reset();{
        CBasePlayer player;
        factoryHook=[&](){assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));};
        spawnHook=[&](){assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));};
        touchHook=[&](){assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));};
        assert(SvenTryGiveNewWeapon(&player,"weapon_test"));assert(factories==1);
    }
    reset();{
        CBasePlayer players[9];
        int depth=0;
        spawnHook=[&](){
            int current=++depth;
            bool granted=SvenTryGiveNewWeapon(&players[current],"weapon_test");
            assert(granted==(current<8));
            --depth;
        };
        assert(SvenTryGiveNewWeapon(&players[0],"weapon_test"));assert(factories==8);
        spawnHook=nullptr;
        assert(SvenTryGiveNewWeapon(&players[8],"weapon_test"));assert(factories==9);
    }
    reset();{
        auto player=std::unique_ptr<CBasePlayer>(new CBasePlayer);
        factoryHook=[&](){player.reset();};
        assert(!SvenTryGiveNewWeapon(player.get(),"weapon_test"));assert(removes==1&&spawns==0);
    }
    reset();{
        auto player=std::unique_ptr<CBasePlayer>(new CBasePlayer);
        spawnHook=[&](){player.reset();};
        assert(!SvenTryGiveNewWeapon(player.get(),"weapon_test"));assert(removes==1&&touches==0);
    }
    reset();{
        auto player=std::unique_ptr<CBasePlayer>(new CBasePlayer);attach=false;
        touchHook=[&](){player.reset();};
        assert(!SvenTryGiveNewWeapon(player.get(),"weapon_test"));assert(removes==1);
    }
    for(int stage=0;stage<3;stage++){
        reset();CBasePlayer player;
        auto unload=[&](){
            SvenResetWeaponGrants();gifts.pop_back();arena.back().reset();
        };
        attach=false;
        if(stage==0)factoryHook=unload;
        if(stage==1)spawnHook=unload;
        if(stage==2)touchHook=unload;
        assert(!SvenTryGiveNewWeapon(&player,"weapon_test"));assert(removes==0);
    }
    reset();{
        CBasePlayer player;
        assert(SvenTryGiveNewWeapon(&player,"weapon_test"));
    }
}
