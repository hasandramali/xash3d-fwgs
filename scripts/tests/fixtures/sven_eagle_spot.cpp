#include <cassert>
#include <cmath>
#include <limits>
#include <string>
#define EXPORT
#define MOVETYPE_NONE 0
#define SOLID_NOT 0
#define kRenderGlow 3
#define kRenderFxNoDissipation 14
#define EF_NODRAW 128
#define FCAP_DONT_SAVE 0x80000000u
struct Vector {float x=1,y=2,z=3;};
struct Vars {
    int movetype=1,solid=1,rendermode=0,renderfx=0,effects=2;
    float scale=1,renderamt=0,nextthink=5;
    const char *classname=nullptr;
    Vector origin;
};
struct Globals {float time=100;} globals,*gpGlobals=&globals;
int precaches=0,models=0,origins=0;
std::string precached,model;
void PRECACHE_MODEL(const char *path){precaches++;precached=path;}
void SET_MODEL(Vars *,const char *path){models++;model=path;}
void UTIL_SetOrigin(Vars *vars,Vector origin){origins++;vars->origin=origin;}
#define ENT(vars) (vars)
#define MAKE_STRING(text) (text)
class CSvenEagleSpot {
public:
    Vars vars,*pev=&vars;
    using Think=void(CSvenEagleSpot::*)();
    Think think=nullptr;
    void SetThink(Think callback){think=callback;}
    void Spawn();void Precache();void Suspend(float);void Revive();
    static CSvenEagleSpot *CreateSpot();
};
bool failAllocation=false;
CSvenEagleSpot *GetClassPtr(CSvenEagleSpot *){return failAllocation?nullptr:new CSvenEagleSpot;}
ACTUAL_METHODS
int main(){
    CSvenEagleSpot *spot=CSvenEagleSpot::CreateSpot();
    assert(spot && std::string(spot->pev->classname)=="desert_eagle_spot");
    assert(precaches==1 && models==1 && origins==1);
    assert(model=="sprites/laserdot.spr" && model==precached);
    assert(spot->pev->movetype==MOVETYPE_NONE && spot->pev->solid==SOLID_NOT);
    assert(spot->pev->scale==0.35f && spot->pev->renderamt==255);
    assert(spot->pev->rendermode==kRenderGlow && spot->pev->renderfx==kRenderFxNoDissipation);
    assert(spot->pev->effects==2 && !spot->think && spot->pev->nextthink==0);
    for(float duration:{0.0f,0.1f,1.6f,2.4f,30.0f}){
        spot->Suspend(duration);
        assert(spot->pev->effects==(2|EF_NODRAW));
        assert(spot->pev->nextthink==gpGlobals->time+duration && spot->think);
        spot->Suspend(duration+1);
        assert(spot->pev->nextthink==gpGlobals->time+duration+1);
        (spot->*spot->think)();
        assert(spot->pev->effects==2 && !spot->think && spot->pev->nextthink==0);
    }
    for(float duration:{-1.0f,NAN,INFINITY,-INFINITY}){
        spot->Suspend(duration);assert(spot->pev->nextthink==gpGlobals->time);spot->Revive();
    }
    gpGlobals->time=std::numeric_limits<float>::max();
    spot->Suspend(gpGlobals->time);assert(std::isfinite(spot->pev->nextthink));
    spot->Spawn();assert(!spot->think && spot->pev->nextthink==0);
    delete spot;
    failAllocation=true;assert(!CSvenEagleSpot::CreateSpot());
}
