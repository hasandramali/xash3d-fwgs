#include <cassert>
#include <cmath>
#include <cstring>
#include <climits>
#include <algorithm>
#include <functional>
#include <memory>
#include <string>
#include <vector>
#include "weaponinfo.h"
#define MAX_WEAPONS 64
#define MAX_ITEM_TYPES 6
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME 1
#define Q_min std::min
#define Q_max std::max
class CBaseEntity;
struct edict_s;
using edict_t=edict_s;
struct Vars {edict_t *home=nullptr;int flags=0;float fuser1=0;};
struct edict_s {bool free=false;int serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
struct Globals {int maxEntities=8192;} globals,*gpGlobals=&globals;
class CBaseEntity {
public:
    edict_t *entity;
    Vars *pev;
    bool player=false;
    CBaseEntity(){
        arena.emplace_back(new edict_t);entity=arena.back().get();
        entity->pvPrivateData=this;pev=&entity->v;pev->home=entity;
    }
    virtual ~CBaseEntity(){entity->pvPrivateData=nullptr;entity->free=true;entity->serialnumber++;}
    virtual BOOL IsPlayer(){return player;}
    static CBaseEntity *Instance(edict_t *slot){return slot?slot->pvPrivateData:nullptr;}
    static CBaseEntity *Instance(Vars *vars){return Instance(vars->home);}
};
#define ENT(vars) ((vars)->home)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
class CBasePlayer;
class CBasePlayerItem : public CBaseEntity {
public:
    CBasePlayer *m_pPlayer=nullptr;
    CBasePlayerItem *m_pNext=nullptr;
    int m_iId=0;
    virtual CBasePlayerItem *GetWeaponPtr(){return nullptr;}
};
struct ItemInfo {int iId=0;};
std::function<void(const std::string &,CBasePlayerItem *)> hook;
int callbacks=0;
std::function<void(weapon_data_t *)> snapshotHook;
void Notify(const char *stage,CBasePlayerItem *item){callbacks++;if(hook)hook(stage,item);}
class CBasePlayerWeapon : public CBasePlayerItem {
public:
    int reportedId;
    bool predicted=true,registered=true;
    CBasePlayerItem *alias=nullptr;
    int m_iClip=8,m_fInReload=1,m_fInSpecialReload=2,m_fInZoom=1;
    int m_chargeReady=4,m_fInAttack=5,m_fireState=6;
    float m_flTimeWeaponIdle=2,m_flNextPrimaryAttack=3,m_flNextSecondaryAttack=4;
    float m_flStartThrow=7,m_flReleaseThrow=-1;
    explicit CBasePlayerWeapon(int identifier):reportedId(identifier){m_iId=identifier;pev->fuser1=9;}
    CBasePlayerItem *GetWeaponPtr() override{CBasePlayerItem *result=alias?alias:this;Notify("weapon",this);return result;}
    BOOL UseDecrement(){const BOOL result=predicted;Notify("decrement",this);return result;}
    int GetWeaponZoomState(){const int result=m_fInZoom;Notify("zoom",this);return result;}
    int GetItemInfo(ItemInfo *info){const int result=registered;info->iId=reportedId;Notify("info",this);return result;}
    void DefaultPredictionData(weapon_data_t *data) const;
    virtual void GetWeaponPredictionData(weapon_data_t *data) const {
        DefaultPredictionData(data);
        if(snapshotHook)snapshotHook(data);
        Notify("prediction",const_cast<CBasePlayerWeapon *>(this));
    }
};
class CBasePlayer : public CBaseEntity {
public:
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    CBasePlayer(){player=true;}
    void Add(CBasePlayerItem &item,int slot=0){
        item.m_pPlayer=this;item.m_pNext=m_rgpPlayerItems[slot];m_rgpPlayerItems[slot]=&item;
    }
};
ACTUAL_METHODS
bool Empty(const weapon_data_t *data){
    const unsigned char *bytes=(const unsigned char *)data;
    for(unsigned index=0;index<MAX_WEAPONS*sizeof(weapon_data_t);index++)if(bytes[index])return false;
    return true;
}
int main(){
    static_assert(sizeof(weapon_data_t)==88,"weapondata record layout");
    weapon_data_t data[MAX_WEAPONS];
    memset(data,0xff,sizeof(data));assert(GetWeaponData(nullptr,data)==1 && Empty(data));
    assert(GetWeaponData(nullptr,nullptr)==0);
    {
        CBaseEntity notPlayer;assert(GetWeaponData(notPlayer.entity,data)==1 && Empty(data));
    }
    {
        CBasePlayer owner;CBasePlayerWeapon first(2),second(45);owner.Add(first,1);owner.Add(second,5);
        assert(GetWeaponData(owner.entity,data)==1);
#if CLIENT_WEAPONS
        assert(data[2].m_iId==2 && data[45].m_iId==45 && !data[0].m_iId && !data[3].m_iId);
        assert(data[2].m_iClip==8 && data[2].m_fInZoom==1 && data[2].m_fInReload==1);
        assert(data[2].m_fInSpecialReload==2 && data[2].m_flNextPrimaryAttack==3);
        assert(data[2].fuser1==9 && data[2].fuser2==7 && data[2].fuser3==-1);
        assert(data[2].iuser1==4 && data[2].iuser2==5 && data[2].iuser3==6);
        first.m_flTimeWeaponIdle=NAN;first.m_flNextPrimaryAttack=INFINITY;
        first.m_flNextSecondaryAttack=-99;first.pev->fuser1=-INFINITY;
        GetWeaponData(owner.entity,data);
        assert(data[2].m_flTimeWeaponIdle==-0.001f && data[2].m_flNextPrimaryAttack==-0.001f);
        assert(data[2].m_flNextSecondaryAttack==-0.001f && data[2].fuser1==-0.001f);
#else
        assert(Empty(data) && !callbacks);
#endif
    }
#if CLIENT_WEAPONS
    for(int identifier:{-1,0,64,INT_MAX}){
        CBasePlayer owner;CBasePlayerWeapon gun(identifier);owner.Add(gun);
        assert(GetWeaponData(owner.entity,data)==1 && Empty(data));
    }
    {
        CBasePlayer owner;CBasePlayerWeapon gun(2);owner.Add(gun);gun.reportedId=3;
        GetWeaponData(owner.entity,data);assert(Empty(data));
        gun.reportedId=2;gun.registered=false;GetWeaponData(owner.entity,data);assert(Empty(data));
        gun.registered=true;gun.predicted=false;GetWeaponData(owner.entity,data);assert(Empty(data));
    }
    for(const std::string stage:{"weapon","decrement","info","zoom","prediction"}){
        for(int variant=0;variant<7;variant++){
            if(variant==5 && stage!="prediction")continue;
            std::unique_ptr<CBasePlayer> owner(new CBasePlayer);
            std::unique_ptr<CBasePlayerWeapon> current(new CBasePlayerWeapon(2)),next(new CBasePlayerWeapon(3));
            owner->Add(*next);owner->Add(*current);
            edict_t *player=owner->entity;
            hook=[&](const std::string &name,CBasePlayerItem *item){
                if(name!=stage || item!=current.get())return;
                if(variant==0)owner.reset();
                if(variant==1)current.reset();
                if(variant==2)current->entity->serialnumber++;
                if(variant==3)next.reset();
                if(variant==4)current->m_pPlayer=nullptr;
                if(variant==5)current->m_iId=5;
                if(variant==6)current->pev->flags|=FL_KILLME;
            };
            assert(GetWeaponData(player,data)==1 && Empty(data));hook=nullptr;
        }
    }
    {
        CBasePlayer owner;CBasePlayerWeapon gun(27);owner.Add(gun);
        snapshotHook=[](weapon_data_t *item){
            item->iuser1=7;item->iuser2=36;item->iuser3=1;
            item->iuser4=12;item->fuser1=NAN;item->fuser4=3.5f;
            item->m_flNextPrimaryAttack=INFINITY;
            item->m_flNextSecondaryAttack=-99;item->m_flTimeWeaponIdle=NAN;
        };
        GetWeaponData(owner.entity,data);
        assert(data[27].m_iId==27 && data[27].m_iClip==8);
        assert(data[27].iuser1==7 && data[27].iuser2==36 && data[27].iuser3==1);
        assert(data[27].iuser4==12 && data[27].fuser4==3.5f && data[27].fuser1==-0.001f);
        assert(data[27].m_flNextPrimaryAttack==-0.001f && data[27].m_flNextSecondaryAttack==-0.001f);
        assert(data[27].m_flTimeWeaponIdle==-0.001f);
        snapshotHook=[](weapon_data_t *item){item->m_iId=63;};
        GetWeaponData(owner.entity,data);assert(Empty(data));snapshotHook=nullptr;
    }
    {
        CBasePlayer owner;CBasePlayerWeapon first(2),second(3);owner.Add(second);owner.Add(first);
        hook=[&](const std::string &stage,CBasePlayerItem *item){
            if(stage=="info" && item==&second)owner.m_rgpPlayerItems[0]=&second;
        };
        GetWeaponData(owner.entity,data);assert(!data[2].m_iId && data[3].m_iId==3);hook=nullptr;
    }
    {
        CBasePlayer owner;CBasePlayerWeapon first(2),added(3);owner.Add(first);
        hook=[&](const std::string &stage,CBasePlayerItem *){
            if(stage=="info"){added.m_pPlayer=&owner;first.m_pNext=&added;}
        };
        GetWeaponData(owner.entity,data);assert(Empty(data));hook=nullptr;
        GetWeaponData(owner.entity,data);assert(data[2].m_iId==2 && data[3].m_iId==3);
    }
    {
        CBasePlayer owner;std::unique_ptr<CBasePlayerWeapon> first(new CBasePlayerWeapon(2));
        CBasePlayerWeapon second(3);owner.Add(second);owner.Add(*first);
        hook=[&](const std::string &stage,CBasePlayerItem *item){
            if(stage=="info" && item==&second)first.reset();
        };
        GetWeaponData(owner.entity,data);assert(Empty(data));hook=nullptr;
    }
    for(bool predicted:{false,true}){
        CBasePlayer owner;CBasePlayerWeapon gun(2);owner.Add(gun);gun.predicted=predicted;gun.m_pNext=&gun;
        callbacks=0;GetWeaponData(owner.entity,data);assert(Empty(data) && callbacks<=MAX_WEAPONS*4);
    }
    {
        CBasePlayer owner;CBasePlayerWeapon first(2),duplicate(2);owner.Add(duplicate);owner.Add(first);
        GetWeaponData(owner.entity,data);assert(Empty(data));
    }
    {
        CBasePlayer owner;CBasePlayerWeapon first(2),proxy(3);owner.Add(first);first.alias=&proxy;
        GetWeaponData(owner.entity,data);assert(Empty(data));
        first.alias=nullptr;first.m_pPlayer=nullptr;GetWeaponData(owner.entity,data);assert(Empty(data));
    }
    {
        CBasePlayer owner;CBasePlayerWeapon gun(63);owner.Add(gun);
        owner.pev->flags=FL_KILLME;GetWeaponData(owner.entity,data);assert(Empty(data));
        owner.pev->flags=0;globals.maxEntities=0;GetWeaponData(owner.entity,data);assert(Empty(data));
        globals.maxEntities=8192;
    }
#endif
}
