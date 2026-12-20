#include <cassert>
#include <cmath>
#include <cstring>
#include <algorithm>
#include <functional>
#include <limits>
#include <memory>
#include <string>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define MAX_WEAPONS 64
#define MAX_ITEM_TYPES 6
#define FL_KILLME 1
#define Q_min std::min
#define Q_max std::max
class CBaseEntity;
struct edict_t;
struct Vars {edict_t *home=nullptr;int flags=0;float fuser1=0;};
struct edict_t {int free=0,serialnumber=1;CBaseEntity *pvPrivateData=nullptr;Vars v;};
std::vector<std::unique_ptr<edict_t>> arena;
struct Globals {int maxEntities=8192;float frametime=0.1f;} globals,*gpGlobals=&globals;
class CBaseEntity {
public:
    edict_t *entity;
    Vars *pev;
    CBaseEntity(){arena.emplace_back(new edict_t);entity=arena.back().get();entity->pvPrivateData=this;pev=&entity->v;pev->home=entity;}
    virtual ~CBaseEntity(){entity->pvPrivateData=nullptr;entity->free=1;entity->serialnumber++;}
    static CBaseEntity *Instance(edict_t *entry){return entry?entry->pvPrivateData:nullptr;}
};
#define ENT(variables) ((variables)->home)
#define GET_PRIVATE(entry) ((entry)->pvPrivateData)
ACTUAL_HANDLES
ACTUAL_VALID
class CBasePlayer;
class CBasePlayerItem : public CBaseEntity {
public:
    CBasePlayer *m_pPlayer=nullptr;
    CBasePlayerItem *m_pNext=nullptr;
    virtual CBasePlayerItem *GetWeaponPtr(){return nullptr;}
};
std::function<void(const std::string &,CBasePlayerItem *)> hook;
int callbacks=0;
void Notify(const char *stage,CBasePlayerItem *item){callbacks++;if(hook)hook(stage,item);}
class CBasePlayerWeapon : public CBasePlayerItem {
public:
    float m_flNextPrimaryAttack=0.2f,m_flNextSecondaryAttack=0.4f,m_flNextTertiaryAttack=0.6f,m_flTimeWeaponIdle=2;
    bool predicted=true;
    CBasePlayerItem *alias=nullptr;
    CBasePlayerItem *GetWeaponPtr() override{auto *result=alias?alias:this;Notify("weapon",this);return result;}
    BOOL UseDecrement(){BOOL result=predicted;Notify("decrement",this);return result;}
    virtual void DecrementPredictionTimers(float elapsed);
};
class TimerWeapon : public CBasePlayerWeapon {
public:
    int updates=0;
    float auxiliary=0.5f;
    void DecrementPredictionTimers(float elapsed) override{
        CBasePlayerWeapon::DecrementPredictionTimers(elapsed);
        auxiliary=std::max(auxiliary-elapsed,-0.01f);updates++;
        Notify("timers",this);
    }
};
class CBasePlayer : public CBaseEntity {
public:
    BOOL m_fWeaponTimerUpdateInProgress=FALSE;
    float m_flNextAttack=0.5f;
    CBasePlayerItem *m_rgpPlayerItems[MAX_ITEM_TYPES]={};
    void Add(CBasePlayerItem &item,int slot=0){item.m_pPlayer=this;item.m_pNext=m_rgpPlayerItems[slot];m_rgpPlayerItems[slot]=&item;}
    void PostThinkTimerFixture();
};
ACTUAL_TIMERS
void CBasePlayer::PostThinkTimerFixture(){
ACTUAL_CALLSITE
    m_flNextAttack-=gpGlobals->frametime;
}
bool Near(float first,float second){return std::fabs(first-second)<0.00001f;}
int main(){
    for(float elapsed:{0.0f,0.001f,1.0f/30,1.0f/200,0.5f,2.0f,100.0f}){
        CBasePlayer owner;TimerWeapon weapon,unpredicted;owner.Add(weapon);owner.Add(unpredicted,5);
        unpredicted.predicted=false;weapon.pev->fuser1=0.3f;
        SvenAdvanceWeaponTimers(&owner,elapsed);
#if CLIENT_WEAPONS
        assert(Near(weapon.m_flNextPrimaryAttack,std::max(0.2f-elapsed,-1.0f)));
        assert(Near(weapon.m_flNextSecondaryAttack,std::max(0.4f-elapsed,-0.001f)));
        assert(Near(weapon.m_flNextTertiaryAttack,std::max(0.6f-elapsed,-0.001f)));
        assert(Near(weapon.m_flTimeWeaponIdle,std::max(2.0f-elapsed,-0.001f)));
        assert(Near(weapon.pev->fuser1,std::max(0.3f-elapsed,-0.001f)));
        assert(Near(weapon.auxiliary,std::max(0.5f-elapsed,-0.01f))&&weapon.updates==1);
#else
        assert(weapon.m_flNextPrimaryAttack==0.2f&&!weapon.updates);
#endif
        assert(unpredicted.m_flNextPrimaryAttack==0.2f&&!unpredicted.updates&&!owner.m_fWeaponTimerUpdateInProgress);
    }
    for(float elapsed:{-1.0f,std::numeric_limits<float>::quiet_NaN(),std::numeric_limits<float>::infinity()}){
        CBasePlayer owner;TimerWeapon weapon;owner.Add(weapon);int before=callbacks;
        SvenAdvanceWeaponTimers(&owner,elapsed);
        assert(callbacks==before&&!weapon.updates&&!owner.m_fWeaponTimerUpdateInProgress);
    }
#if CLIENT_WEAPONS
    {
        CBasePlayer owner;TimerWeapon weapon;owner.Add(weapon);
        weapon.m_flTimeWeaponIdle=weapon.pev->fuser1=1000;
        SvenAdvanceWeaponTimers(&owner,2);
        assert(weapon.m_flTimeWeaponIdle==1000&&weapon.pev->fuser1==1000);
        weapon.m_flNextPrimaryAttack=weapon.m_flNextSecondaryAttack=weapon.pev->fuser1=std::numeric_limits<float>::quiet_NaN();
        SvenAdvanceWeaponTimers(&owner,0.1f);
        assert(weapon.m_flNextPrimaryAttack==-1&&weapon.m_flNextSecondaryAttack==-0.001f&&weapon.pev->fuser1==-0.001f);
    }
    for(const std::string stage:{"weapon","decrement","timers"})for(int variant=0;variant<7;variant++){
        std::unique_ptr<CBasePlayer> owner(new CBasePlayer);
        std::unique_ptr<TimerWeapon> current(new TimerWeapon),next(new TimerWeapon);
        owner->Add(*next);owner->Add(*current);
        hook=[&](const std::string &name,CBasePlayerItem *item){
            if(name!=stage||item!=current.get())return;
            if(variant==0)owner.reset();
            if(variant==1)current.reset();
            if(variant==2)current->entity->serialnumber++;
            if(variant==3)next.reset();
            if(variant==4)current->m_pPlayer=nullptr;
            if(variant==5)current->m_pNext=nullptr;
            if(variant==6)current->pev->flags|=FL_KILLME;
        };
        SvenAdvanceWeaponTimers(owner.get(),0.1f);hook=nullptr;
        if(owner)assert(!owner->m_fWeaponTimerUpdateInProgress);
        if(next)assert(!next->updates);
    }
    {
        CBasePlayer owner;TimerWeapon weapon;owner.Add(weapon);int before=callbacks;
        hook=[&](const std::string &,CBasePlayerItem *){SvenAdvanceWeaponTimers(&owner,0.2f);};
        SvenAdvanceWeaponTimers(&owner,0.1f);hook=nullptr;
        assert(Near(weapon.m_flNextPrimaryAttack,0.1f)&&weapon.updates==1&&callbacks-before==3);
    }
    {
        CBasePlayer owner;TimerWeapon first,second;owner.Add(second);owner.Add(first);second.m_pNext=&first;
        SvenAdvanceWeaponTimers(&owner,0.1f);assert(first.updates==1&&second.updates==1);
        second.m_pNext=nullptr;owner.m_rgpPlayerItems[5]=&first;
        SvenAdvanceWeaponTimers(&owner,0.1f);assert(first.updates==2&&second.updates==2);
    }
    {
        CBasePlayer owner;TimerWeapon first,foreign;owner.Add(first);first.alias=&foreign;
        SvenAdvanceWeaponTimers(&owner,0.1f);assert(!first.updates&&!foreign.updates);
    }
    {
        CBasePlayer owner;TimerWeapon first,inserted;owner.Add(first);
        hook=[&](const std::string &stage,CBasePlayerItem *){
            if(stage=="timers"){inserted.m_pPlayer=&owner;first.m_pNext=&inserted;}
        };
        SvenAdvanceWeaponTimers(&owner,0.1f);hook=nullptr;
        assert(first.updates==1&&!inserted.updates);
        SvenAdvanceWeaponTimers(&owner,0.1f);assert(first.updates==2&&inserted.updates==1);
    }
    for(const std::string stage:{"weapon","decrement","timers"}){
        std::unique_ptr<CBasePlayer> owner(new CBasePlayer);TimerWeapon weapon;owner->Add(weapon);
        hook=[&](const std::string &name,CBasePlayerItem *){if(name==stage)owner.reset();};
        owner->PostThinkTimerFixture();hook=nullptr;assert(!owner);
    }
    {
        CBasePlayer owner;TimerWeapon weapon;owner.Add(weapon);globals.maxEntities=0;
        SvenAdvanceWeaponTimers(&owner,0.1f);globals.maxEntities=8192;assert(!weapon.updates&&!owner.m_fWeaponTimerUpdateInProgress);
    }
    {
        CBasePlayer owner;std::vector<std::unique_ptr<TimerWeapon>> weapons;
        for(int index=0;index<MAX_WEAPONS+1;index++){weapons.emplace_back(new TimerWeapon);owner.Add(*weapons.back());}
        SvenAdvanceWeaponTimers(&owner,0.1f);
        int updates=0;for(auto &weapon:weapons)updates+=weapon->updates;
        assert(updates==MAX_WEAPONS&&!owner.m_fWeaponTimerUpdateInProgress);
    }
#endif
}
