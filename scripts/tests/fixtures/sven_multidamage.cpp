#include <cassert>
#include <functional>
#include <new>
#include <vector>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define FL_KILLME (1<<30)
#define FL_DORMANT (1<<31)
#define STRING(value) (value)
#define ALERT(...) ((void)0)
struct edict_t;
struct entvars_t { int flags=0; edict_t *entity=nullptr; const char *classname="test"; };
struct edict_t {
 int serialnumber=1;
 bool free=false;
 entvars_t v;
 void *pvPrivateData=nullptr;
};
struct CBaseEntity;
struct Hit { CBaseEntity *target; entvars_t *inflictor,*attacker; float amount; int type; };
static std::vector<Hit> hits;
struct CBaseEntity {
 entvars_t *pev;
 std::function<void()> callback;
 explicit CBaseEntity(edict_t &entity):pev(&entity.v) { entity.v.entity=&entity; entity.pvPrivateData=this; }
 virtual ~CBaseEntity() {}
 static CBaseEntity *Instance(edict_t *entity) { return entity ? (CBaseEntity *)entity->pvPrivateData : nullptr; }
 void Activate();
 void TakeDamage(entvars_t *inflictor,entvars_t *attacker,float amount,int type) {
  hits.push_back({this,inflictor,attacker,amount,type});
  auto action=callback;
  if(action) action();
 }
};
#define ENT(variables) ((variables)->entity)
ACTUAL_HANDLES
struct MULTIDAMAGE { CBaseEntity *pEntity; float amount; int type; };
static int g_serveractive=1, activations=0, linkedMessages=0;
struct Rules { int clears=0; void ClearMapEquipment() { ++clears; } } rules, *g_pGameRules=&rules;
void LinkUserMessages() { ++linkedMessages; }
BOOL UTIL_IsValidEntity(edict_t *entity);
int shockEffectsResets=0;
void SvenResetShockRifleEffects(){shockEffectsResets++;}
void SvenResetWeaponGrants(){}
ACTUAL_METHODS
void CBaseEntity::Activate() { assert(!gMultiDamage.pEntity); ++activations; }
int main() {
 edict_t firstEdict,secondEdict;
 CBaseEntity first(firstEdict),second(secondEdict);
 entvars_t inflictor,attacker;
 ClearMultiDamage();
 ApplyMultiDamage(&inflictor,&attacker);
 AddMultiDamage(&inflictor,nullptr,7,4);
 assert(hits.empty() && gMultiDamage.type==0);
 AddMultiDamage(&inflictor,&first,4,2);
 AddMultiDamage(&inflictor,&first,7,8192);
 assert(hits.empty());
 AddMultiDamage(&inflictor,&second,3,1);
 assert(hits.size()==1 && hits[0].target==&first && hits[0].amount==11 && hits[0].type==8195);
 assert(hits[0].inflictor==&inflictor && hits[0].attacker==&inflictor);
 ApplyMultiDamage(&inflictor,&attacker); ApplyMultiDamage(&inflictor,&attacker);
 assert(hits.size()==3 && hits[1].target==&second && hits[2].amount==3 && hits[2].type==8195);
 assert(hits[2].inflictor==&inflictor && hits[2].attacker==&attacker);
 for(int mode=0;mode<5;++mode) {
  ClearMultiDamage(); hits.clear();
  edict_t entity; auto *target=new CBaseEntity(entity);
  AddMultiDamage(&inflictor,target,50,2);
  switch(mode) {
   case 0: entity.free=true; break;
   case 1: entity.v.flags|=FL_KILLME; break;
   case 2: ++entity.serialnumber; break;
   case 3: entity.pvPrivateData=nullptr; break;
   case 4: entity.pvPrivateData=&second; break;
  }
  delete target;
  ApplyMultiDamage(&inflictor,&attacker);
  assert(hits.empty());
  ClearMultiDamage();
 }
 for(int mode=0;mode<4;++mode) {
  ClearMultiDamage(); hits.clear();
  edict_t entity; CBaseEntity target(entity);
  if(mode==0) entity.free=true;
  if(mode==1) entity.v.flags=FL_KILLME;
  if(mode==2) entity.pvPrivateData=nullptr;
  if(mode==3) entity.pvPrivateData=&second;
  AddMultiDamage(&inflictor,&target,5,4);
  assert(!gMultiDamage.pEntity && gMultiDamage.type==0 && hits.empty());
 }
 edict_t reused;
 alignas(CBaseEntity) unsigned char storage[sizeof(CBaseEntity)];
 auto *oldTarget=new(storage) CBaseEntity(reused);
 AddMultiDamage(&inflictor,oldTarget,80,2);
 oldTarget->~CBaseEntity(); ++reused.serialnumber;
 auto *replacement=new(storage) CBaseEntity(reused);
 AddMultiDamage(&inflictor,replacement,5,2);
 ApplyMultiDamage(&inflictor,&attacker);
 assert(hits.size()==1 && hits.back().amount==5);
 ClearMultiDamage(); replacement->~CBaseEntity();
 hits.clear();
 edict_t incomingEdict;
 auto *incoming=new CBaseEntity(incomingEdict);
 AddMultiDamage(&inflictor,&first,9,2);
 first.callback=[&]() { incomingEdict.pvPrivateData=nullptr; delete incoming; incoming=nullptr; };
 AddMultiDamage(&inflictor,incoming,4,4);
 assert(hits.size()==1 && !incoming && !gMultiDamage.pEntity);
 ApplyMultiDamage(&inflictor,&attacker);
 assert(hits.size()==1);
 first.callback={};
 ClearMultiDamage(); hits.clear();
 incomingEdict={}; incoming=new CBaseEntity(incomingEdict);
 first.callback=[&]() {
  incomingEdict.pvPrivateData=nullptr; delete incoming; incoming=nullptr;
  ClearMultiDamage(); AddMultiDamage(&inflictor,&second,13,8);
 };
 AddMultiDamage(&inflictor,&first,9,2);
 AddMultiDamage(&inflictor,incoming,4,4);
 assert(!incoming && gMultiDamage.pEntity==&second);
 first.callback={}; ApplyMultiDamage(&inflictor,&attacker);
 assert(hits.size()==2 && hits.back().target==&second && hits.back().amount==13 && hits.back().type==8);
 ClearMultiDamage(); hits.clear();
 edict_t selfEdict; auto *self=new CBaseEntity(selfEdict);
 self->callback=[&]() { selfEdict.pvPrivateData=nullptr; delete self; self=nullptr; };
 AddMultiDamage(&inflictor,self,1,2);
 ApplyMultiDamage(&inflictor,&attacker); ApplyMultiDamage(&inflictor,&attacker);
 assert(!self && hits.size()==1);
 ClearMultiDamage();
 AddMultiDamage(&inflictor,&first,4,2);
 ServerDeactivate();
 assert(shockEffectsResets==1);
 assert(!gMultiDamage.pEntity && gMultiDamage.amount==0 && gMultiDamage.type==0 && g_serveractive==0 && rules.clears==1);
 AddMultiDamage(&inflictor,&first,4,2);
 ServerDeactivate();
 assert(shockEffectsResets==2);
 assert(!gMultiDamage.pEntity && rules.clears==1);
 AddMultiDamage(&inflictor,&first,4,2);
 ServerActivate(&firstEdict,1,0);
 assert(shockEffectsResets==3);
 assert(!gMultiDamage.pEntity && g_serveractive==1 && activations==1 && linkedMessages==1);
}
