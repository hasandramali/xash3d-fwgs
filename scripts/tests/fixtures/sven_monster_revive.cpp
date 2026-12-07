#include <cassert>
#include <cmath>
#include <algorithm>
#include <functional>
#include <cstring>
#include <cstdlib>
#include <cerrno>
#include <climits>
#include <cctype>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define EXPORT
#define DLL_GLOBAL
#define FL_MONSTER 32
#define FL_KILLME 64
#define FL_FROZEN 4096
#define EF_NODRAW 128
#define DEAD_NO 0
#define DEAD_DEAD 2
#define DONT_BLEED -1
#define SF_MONSTER_FADECORPSE 512
#define bits_MEMORY_KILLED 128
#define MONSTERSTATE_NONE 0
#define FNullEnt(value) (!(value))
#define Q_max std::max
#define FStrEq(first,second) (!strcmp(first,second))
#define ALLOC_STRING(value) (value)
#define SetThink(value) m_pfnThink=static_cast<BASEPTR>(value)
struct Vector {
    float x=0,y=0,z=0;
    Vector(float first=0,float second=0,float third=0):x(first),y(second),z(third){}
};
struct Vars {
    int deadflag=DEAD_NO,flags=FL_MONSTER,effects=0,modelindex=1,spawnflags=0,rendermode=2,renderfx=4;
    float health=200,max_health=200,renderamt=123,nextthink=0;
    void *owner=nullptr;
    Vector origin={10,20,30},angles={5,90,8},mins={-16,-16,0},maxs={16,16,72},rendercolor={12,34,56};
};
class CBaseEntity;
struct KeyValueData {const char *szKeyName,*szValue;BOOL fHandled;};
typedef void(CBaseEntity::*BASEPTR)();
class CBaseEntity {
public:
    bool valid=true;unsigned serial=1;
    Vars vars,*pev=&vars;
    BASEPTR m_pfnThink=nullptr;
    virtual ~CBaseEntity(){}
    virtual void Spawn(){}
    void KeyValue(KeyValueData *value){value->fHandled=FALSE;}
    void Think(){if(m_pfnThink)(this->*m_pfnThink)();}
    CBaseEntity *edict(){return this;}
};
using CBaseToggle=CBaseEntity;
bool UTIL_IsValidEntity(CBaseEntity *entity){return entity && entity->valid;}
class EHANDLE {
    CBaseEntity *entity=nullptr;unsigned serial=0;
public:
    EHANDLE &operator=(CBaseEntity *value){entity=value;serial=value->serial;return *this;}
    CBaseEntity *Get(){return entity && entity->valid && entity->serial==serial?entity:nullptr;}
    operator CBaseEntity*(){return Get();}
};
struct Globals {float time=10;} globals,*gpGlobals=&globals;
struct Rules {bool coop=true;bool IsCoOp(){return coop;}} rules,*g_pGameRules=&rules;
BOOL g_fGameOver=FALSE;
class CBaseMonster;
std::function<void(CBaseMonster *)> spawnHook;
class CBaseMonster : public CBaseEntity {
public:
    bool player=false;
    BOOL m_fMonsterReviveSnapshot=FALSE,m_fMonsterRevivePending=FALSE;
    BOOL m_fNotRevivable=FALSE;
    const char *m_iszTriggerTarget=nullptr;
    int m_iTriggerCondition=0;
    void KeyValue(KeyValueData *);
    float m_flMonsterReviveHealth=0,m_flMonsterReviveStarted=0,m_flMonsterReviveRenderAmount=0,m_flMonsterCorpseNextThink=0;
    int m_iMonsterReviveRenderMode=0,m_iMonsterReviveRenderFx=0;
    Vector m_vecMonsterReviveRenderColor,m_vecMonsterReviveMins,m_vecMonsterReviveMaxs;
    BASEPTR m_pfnMonsterCorpseThink=nullptr;
    int memory=0,m_bloodColor=247,spawnCalls=0,corpseCalls=0,aiCalls=0;
    int m_MonsterState=9,m_IdealMonsterState=9;
    void *m_pCine=nullptr;
    bool IsPlayer(){return player;}
    bool HasMemory(int bits){return memory&bits;}
    void Forget(int bits){memory&=~bits;}
    void AIThink(){aiCalls++;}
    void CorpseThink(){corpseCalls++;}
    void Spawn() override{
        spawnCalls++;ResetMonsterRevival();
        assert(m_MonsterState==MONSTERSTATE_NONE && !HasMemory(bits_MEMORY_KILLED));
        assert(pev->rendermode==2 && pev->renderfx==4 && pev->renderamt==123 && pev->rendercolor.y==34);
        pev->deadflag=DEAD_NO;memory=0;pev->health=pev->max_health=999;
        pev->mins={-16,-16,0};pev->maxs={16,16,72};
        SetThink(&CBaseMonster::AIThink);pev->nextthink=globals.time+0.1f;
        if(spawnHook)spawnHook(this);
    }
    void ResetMonsterRevival();void CaptureMonsterRevivalState();BOOL MonsterRevivalStateValid();
    BOOL CanBeginMonsterRevival();BOOL BeginMonsterRevival();
    void CancelMonsterRevival();void MonsterReviveThink();
    void Die(){
        CaptureMonsterRevivalState();memory|=bits_MEMORY_KILLED;
        pev->health=pev->max_health/2;pev->max_health=5;
        pev->deadflag=DEAD_DEAD;pev->maxs.z=1;pev->renderamt=15;
        m_pfnThink=nullptr;pev->nextthink=0;
    }
};
struct TraceResult {bool fStartSolid=false,fAllSolid=false;};
const int dont_ignore_monsters=0;
bool blocked=false;
int traces=0,sizeCalls=0,originCalls=0;
std::function<void()> traceHook,sizeHook,originHook;
void TRACE_MONSTER_HULL(CBaseEntity *body,Vector,Vector,int,CBaseEntity *,TraceResult *trace){
    assert(body->pev->maxs.z==72);traces++;
    trace->fStartSolid=blocked;if(traceHook)traceHook();
}
void UTIL_SetSize(Vars *vars,Vector mins,Vector maxs){
    vars->mins=mins;vars->maxs=maxs;sizeCalls++;if(sizeHook)sizeHook();
}
void UTIL_SetOrigin(Vars *vars,Vector origin){vars->origin=origin;originCalls++;if(originHook)originHook();}
ACTUAL_METHODS
void Reset(){
    globals.time=10;rules.coop=true;g_fGameOver=FALSE;blocked=false;
    traces=sizeCalls=originCalls=0;traceHook=sizeHook=originHook=nullptr;spawnHook=nullptr;
}
int main(){
    {
        CBaseMonster body;body.Die();assert(body.CanBeginMonsterRevival());
        assert(body.m_flMonsterReviveHealth==200 && body.pev->max_health==5);
        assert(body.BeginMonsterRevival() && !body.BeginMonsterRevival());
        body.MonsterReviveThink();assert(traces==0 && body.pev->nextthink==10.5f);
        globals.time=10.5f;body.Think();
        assert(body.pev->health==100 && body.pev->max_health==200 && body.spawnCalls==1);
        assert(body.pev->deadflag==DEAD_NO && !body.memory && body.pev->maxs.z==72);
        assert(!body.m_fMonsterRevivePending && !body.m_fMonsterReviveSnapshot);
        assert(body.pev->angles.x==0 && body.pev->angles.y==90 && body.pev->angles.z==0);
        assert(body.pev->origin.x==10 && originCalls==1);
        body.Think();assert(body.aiCalls==1);
        body.Die();globals.time=20;assert(body.BeginMonsterRevival());globals.time=20.5f;body.Think();
        assert(body.spawnCalls==2 && body.pev->health==100);
    }
    Reset();
    for(int variant=0;variant<15;variant++){
        CBaseMonster body;body.Die();
        if(variant==0)body.m_bloodColor=DONT_BLEED;
        if(variant==1)body.pev->flags|=FL_KILLME;
        if(variant==2)body.pev->effects|=EF_NODRAW;
        if(variant==3)body.pev->modelindex=0;
        if(variant==4)body.pev->spawnflags|=SF_MONSTER_FADECORPSE;
        if(variant==5)body.pev->owner=&body;
        if(variant==6)body.m_pCine=&body;
        if(variant==7)body.player=true;
        if(variant==8)body.pev->health=0;
        if(variant==9)body.m_flMonsterReviveHealth=NAN;
        if(variant==10)body.pev->origin.z=INFINITY;
        if(variant==11)body.m_vecMonsterReviveMaxs.z=0;
        if(variant==12)rules.coop=false;
        if(variant==13)g_fGameOver=TRUE;
        if(variant==14)body.m_fNotRevivable=TRUE;
        assert(!body.BeginMonsterRevival() && !body.spawnCalls);Reset();
    }
    {
        CBaseMonster body;body.pev->max_health=INFINITY;body.Die();assert(!body.m_fMonsterReviveSnapshot);
    }
    Reset();
    for(bool oldThink:{false,true}){
        CBaseMonster body;body.Die();
        if(oldThink){body.SetThink(&CBaseMonster::CorpseThink);body.pev->nextthink=13;}
        assert(body.BeginMonsterRevival());blocked=true;globals.time=10.5f;body.Think();
        assert(!body.spawnCalls && body.pev->maxs.z==1 && body.pev->nextthink==10.6f);
        globals.time=14.01f;body.Think();
        assert(!body.m_fMonsterRevivePending && body.CanBeginMonsterRevival());
        if(oldThink){body.Think();assert(body.corpseCalls==1 && body.pev->nextthink>globals.time);}
        else assert(!body.m_pfnThink && body.pev->nextthink==0);
        Reset();
    }
    for(int variant=0;variant<4;variant++){
        CBaseMonster body;body.Die();assert(body.BeginMonsterRevival());globals.time=10.5f;
        if(variant==0)sizeHook=[&](){body.valid=false;};
        if(variant==1)traceHook=[&](){body.serial++;};
        if(variant==2)spawnHook=[](CBaseMonster *value){value->valid=false;};
        if(variant==3)spawnHook=[](CBaseMonster *value){value->pev->deadflag=DEAD_DEAD;value->memory|=bits_MEMORY_KILLED;};
        body.Think();assert(!originCalls);
        if(variant<2)assert(!body.spawnCalls);
        Reset();
    }
    {
        CBaseMonster body;body.Die();assert(body.BeginMonsterRevival());globals.time=9;body.Think();
        assert(!body.m_fMonsterRevivePending && !body.spawnCalls && !body.m_pfnThink);
    }
    Reset();
    {
        CBaseMonster body;body.Die();assert(body.BeginMonsterRevival());
        body.SetThink(&CBaseMonster::AIThink);body.CancelMonsterRevival();body.Think();assert(body.aiCalls==1);
    }
    Reset();
    {
        CBaseMonster body;body.Die();body.SetThink(&CBaseMonster::CorpseThink);body.pev->nextthink=NAN;
        assert(body.BeginMonsterRevival());globals.time=NAN;body.Think();
        assert(!body.m_fMonsterRevivePending && std::isfinite(body.pev->nextthink));
        body.Think();assert(body.corpseCalls==1);
    }
    Reset();
    {
        CBaseMonster body;KeyValueData value={"is_not_revivable","-2",FALSE};
        body.KeyValue(&value);assert(value.fHandled && body.m_fNotRevivable);
        body.ResetMonsterRevival();assert(body.m_fNotRevivable);
        body.Die();assert(!body.CanBeginMonsterRevival());
        value.szValue="0";body.KeyValue(&value);assert(!body.m_fNotRevivable && body.CanBeginMonsterRevival());
        for(const char *text:{"junk","2147483648","9999999999999999999999","1.5",""}){
            value.szValue=text;body.KeyValue(&value);assert(!body.m_fNotRevivable && value.fHandled);
        }
        value.szValue=" 1 ";body.KeyValue(&value);assert(body.m_fNotRevivable);
    }
}
