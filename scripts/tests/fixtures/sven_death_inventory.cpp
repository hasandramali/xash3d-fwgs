#include <cassert>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <functional>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_WEAPONS 64
#define MAX_AMMO_SLOTS 8
#define MAX_ITEM_TYPES 6
#define WEAPON_SUIT 31
#define DEAD_NO 0
#define SF_NORESPAWN 1
#define MOVETYPE_NONE 0
#define SOLID_NOT 0
#define EF_NODRAW 128
#define iStringNull nullptr
#define MAKE_STRING(value) (value)
#define STRING(value) (value)
#define ALLOC_STRING(value) (value)
#define FStringNull(value) (!(value))
#define FNullEnt(value) (!(value))
#define GET_PRIVATE(value) ((value)->object)
#define Q_min std::min
#define Q_max std::max
#define stricmp strcasecmp
#define ALERT(...) ((void)0)
using string_t = const char *;
struct Vector {float x=0,y=0,z=0;};
struct edict_t;
struct Vars {
    int deadflag=1,spawnflags=0,movetype=0,solid=0,effects=0,modelindex=1;
    unsigned weapons=0;
    string_t model=nullptr,classname="weapon";
    float nextthink=0;
    Vector origin,angles,velocity;
    edict_t *owner=nullptr;
};
class CBaseEntity;
struct edict_t {bool free=false;int serial=1;Vars v;CBaseEntity *object=nullptr;};
class CBaseEntity {
public:
    edict_t entity;
    Vars *pev=&entity.v;
    CBaseEntity(){entity.object=this;}
    virtual ~CBaseEntity(){}
    edict_t *edict(){return &entity;}
    static CBaseEntity *Instance(edict_t *entry){return entry->object;}
};
bool UTIL_IsValidEntity(edict_t *entry){return entry && !entry->free && entry->object;}
class EHANDLE {
    edict_t *entry=nullptr;int serial=0;
public:
    void Set(edict_t *value){entry=value;serial=value->serial;}
    EHANDLE &operator=(CBaseEntity *value){Set(value->edict());return *this;}
    edict_t *Get(){return entry && !entry->free && entry->serial==serial ? entry : nullptr;}
    operator CBaseEntity *(){return Get()?entry->object:nullptr;}
};
struct Globals {int maxEntities=32;float time=10;} globals,*gpGlobals=&globals;
float dropEnabled=1,dropMode=1;
float CVAR_GET_FLOAT(const char *name){return !strcmp(name,"mp_dropweapons")?dropEnabled:dropMode;}
struct Rules {bool coop=true;bool IsCoOp(){return coop;}} rules,*g_pGameRules=&rules;
class CBasePlayer;
class CBasePlayerItem : public CBaseEntity {
public:
    CBasePlayer *m_pPlayer=nullptr;
    CBasePlayerItem *m_pNext=nullptr;
    int m_iId=1,slot=0,flags=0,primary=1,secondary=2;
    struct AmmoInfo {const char *pszName;};
    static AmmoInfo AmmoInfoArray[MAX_AMMO_SLOTS];
    int iItemSlot(){return slot;}
    int iFlags(){return flags;}
    CBasePlayerItem *GetWeaponPtr(){return this;}
    int PrimaryAmmoIndex(){return primary;}
    int SecondaryAmmoIndex(){return secondary;}
    template<typename Callback>void SetThink(Callback){}
    template<typename Callback>void SetTouch(Callback){}
};
CBasePlayerItem::AmmoInfo CBasePlayerItem::AmmoInfoArray[MAX_AMMO_SLOTS]={{nullptr},{"bullets"},{"grenades"},{"health"}};
using CBasePlayerWeapon=CBasePlayerItem;
std::function<void()> removeHook,spawnHook,createHook;
class CBasePlayer : public CBaseEntity {
public:
    bool m_fDeathInventoryProcessed=false;
    float m_flTimeOfLastDeath=8;
    CBasePlayerItem *m_pActiveItem=nullptr,*m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    int m_rgAmmo[MAX_AMMO_SLOTS]={};
    void PackCoopDeathItems();
    bool RemovePlayerItem(CBasePlayerItem *item,bool){
        if(removeHook)removeHook();
        if(entity.free || item->entity.free)return false;
        CBasePlayerItem **link=&m_rgpPlayerItems[item->slot];
        int remaining=32;
        while(*link && *link!=item && remaining-->0)link=&(*link)->m_pNext;
        if(*link!=item)return false;
        *link=item->m_pNext;
        if(m_pActiveItem==item)m_pActiveItem=nullptr;
        return true;
    }
    void Add(CBasePlayerItem &item,int identifier,int slot){
        item.m_iId=identifier;item.slot=slot;item.m_pPlayer=this;
        item.m_pNext=m_rgpPlayerItems[slot];m_rgpPlayerItems[slot]=&item;
        if(identifier<32)pev->weapons|=1u<<identifier;
    }
};
class CWeaponBox : public CBaseEntity {
public:
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    string_t m_rgiszAmmo[MAX_AMMO_SLOTS]={};
    int m_rgAmmo[MAX_AMMO_SLOTS]={};
    void Kill(){}
    template<typename Callback>void SetThink(Callback){}
    BOOL HasWeapon(CBasePlayerItem *);
    BOOL PackWeapon(CBasePlayerItem *);
    int PackAmmoCount(string_t,int);
    int GiveAmmo(int,const char *,int,int *index=nullptr);
};
std::vector<CWeaponBox *> boxes;
bool allocationFails=false;
edict_t *CREATE_NAMED_ENTITY(string_t){
    if(allocationFails)return nullptr;
    CWeaponBox *box=new CWeaponBox;
    boxes.push_back(box);
    if(createHook)createHook();
    return box->edict();
}
int DispatchSpawn(edict_t *){if(spawnHook)spawnHook();return 0;}
void REMOVE_ENTITY(edict_t *entry){entry->free=true;}
void UTIL_Remove(CBaseEntity *object){object->entity.free=true;}
bool FClassnameIs(Vars *vars,const char *name){return !strcmp(vars->classname,name);}
int MaxAmmoCarry(string_t name){return !strcmp(name,"health")?100:250;}
ACTUAL_METHODS
void Reset(){
    for(auto *box:boxes)delete box;
    boxes.clear();dropMode=dropEnabled=1;
    removeHook=spawnHook=createHook=nullptr;allocationFails=false;rules.coop=true;
}
int main(){
    {
        CBasePlayer player;CBasePlayerItem pistol,retained;
        player.Add(pistol,2,1);player.Add(retained,3,2);player.m_pActiveItem=&pistol;
        player.m_rgAmmo[1]=50;player.m_rgAmmo[2]=9;player.m_rgAmmo[3]=30;
        player.PackCoopDeathItems();assert(boxes.size()==1);
        assert(!pistol.m_pPlayer && retained.m_pPlayer==&player && player.m_rgpPlayerItems[2]==&retained);
        assert(!(player.pev->weapons&(1u<<2)) && (player.pev->weapons&(1u<<3)));
        assert(player.m_rgAmmo[1]==0 && player.m_rgAmmo[2]==0 && player.m_rgAmmo[3]==30);
        assert(boxes[0]->m_rgAmmo[1]==50 && boxes[0]->m_rgAmmo[2]==9);
        player.PackCoopDeathItems();assert(boxes.size()==1);
    }
    Reset();
    for(float policy:{0.f,3.f,-1.f,INFINITY,NAN}){
        dropMode=policy;CBasePlayer player;CBasePlayerItem item;
        player.Add(item,2,1);player.m_pActiveItem=&item;player.m_rgAmmo[1]=8;
        player.PackCoopDeathItems();assert(boxes.empty() && item.m_pPlayer==&player && player.m_rgAmmo[1]==8);
    }
    Reset();
    {
        dropEnabled=0;CBasePlayer player;player.PackCoopDeathItems();assert(boxes.empty());
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem medkit;medkit.flags=128;
        player.Add(medkit,18,0);player.m_pActiveItem=&medkit;
        player.PackCoopDeathItems();assert(boxes.empty() && medkit.m_pPlayer==&player);
    }
    Reset();
    {
        dropMode=2;CBasePlayer player;CBasePlayerItem first,second,medkit;
        first.pev->classname="first";second.pev->classname="second";medkit.pev->classname="medkit";medkit.flags=128;
        player.Add(first,1,1);player.Add(second,2,1);player.Add(medkit,18,0);
        player.m_rgAmmo[1]=11;player.m_rgAmmo[2]=6;player.m_rgAmmo[3]=20;
        player.PackCoopDeathItems();assert(boxes.size()==1);
        assert(!first.m_pPlayer && !second.m_pPlayer && !medkit.m_pPlayer);
        assert(player.pev->weapons==0 && player.m_rgAmmo[1]==0 && player.m_rgAmmo[3]==0);
        assert(boxes[0]->m_rgAmmo[1]==11 && boxes[0]->m_rgAmmo[3]==20);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        allocationFails=true;player.PackCoopDeathItems();assert(boxes.empty() && item.m_pPlayer==&player);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        spawnHook=[&](){boxes.back()->entity.free=true;};
        player.PackCoopDeathItems();assert(item.m_pPlayer==&player);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        createHook=[&](){player.entity.free=true;};
        player.PackCoopDeathItems();assert(boxes.back()->entity.free && item.m_pPlayer==&player);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        removeHook=[&](){boxes.back()->entity.free=true;};
        player.PackCoopDeathItems();assert(item.m_pPlayer==&player && !boxes.back()->m_rgpPlayerItems[1]);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        removeHook=[&](){player.PackCoopDeathItems();};
        player.PackCoopDeathItems();assert(boxes.size()==1 && !item.m_pPlayer);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;item.m_pNext=&item;
        player.PackCoopDeathItems();assert(boxes.empty() && item.m_pPlayer==&player);
        CWeaponBox box;box.m_rgpPlayerItems[1]=&item;CBasePlayerItem other;other.slot=1;other.pev->classname="other";
        assert(box.HasWeapon(&other));other.slot=MAX_ITEM_TYPES;assert(!box.PackWeapon(&other));
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        item.secondary=item.primary;player.m_rgAmmo[1]=40;
        player.PackCoopDeathItems();assert(player.m_rgAmmo[1]==0 && boxes[0]->m_rgAmmo[1]==40 && !boxes[0]->m_rgAmmo[2]);
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,2,1);player.m_pActiveItem=&item;
        rules.coop=false;player.PackCoopDeathItems();assert(boxes.empty() && !player.m_fDeathInventoryProcessed);
        rules.coop=true;player.pev->deadflag=DEAD_NO;player.PackCoopDeathItems();assert(boxes.empty());
    }
    Reset();
    {
        CBasePlayer player;CBasePlayerItem item;player.Add(item,45,1);player.m_pActiveItem=&item;
        player.pev->weapons=0x80000000u;
        player.PackCoopDeathItems();assert(!item.m_pPlayer && player.pev->weapons==0x80000000u);
    }
    Reset();
}
