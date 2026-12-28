#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <map>
#include <limits>
#include <string>
#include <vector>

struct vec3_t {
    float data[3];
    vec3_t(float first=0, float second=0, float third=0): data{first,second,third} {}
    operator float *() { return data; }
    operator const float *() const { return data; }
    float &operator[](int index) { return data[index]; }
};
#define VectorCopy(source, destination) memcpy((float *)(destination), (const float *)(source), 12)
#define VectorScale(source, factor, destination) for(int axis=0;axis<3;++axis) (destination)[axis]=(source)[axis]*(factor)
static float Length(const float *vector) { return std::sqrt(vector[0]*vector[0]+vector[1]*vector[1]+vector[2]*vector[2]); }
static void AngleVectors(const float *,float *forward,void *,void *) { forward[0]=1;forward[1]=forward[2]=0; }
enum modtype_t {mod_brush,mod_sprite,mod_studio};
struct model_t { modtype_t type=mod_sprite; } spriteModel, studioModel{mod_studio};
struct State {
    int messagenum=1, rendermode=0, renderfx=0, body=0, iuser1=0, iuser2=0, iuser3=0, iuser4=0;
    vec3_t velocity, angles;
    struct { unsigned char r=255,g=255,b=255; } rendercolor;
};
struct cl_entity_s { int index=17; model_t *model=&studioModel; vec3_t origin,angles; State curstate,baseline; };
using cl_entity_t=cl_entity_s;
static cl_entity_t projectile, local;
struct pmtrace_t {};
struct TEMPENTITY {
    int flags=0, clientIndex=0;
    float die=0,bounceFactor=0;
    cl_entity_t entity;
    void (*callback)(TEMPENTITY *,float,float)=nullptr;
    void (*hitcallback)(TEMPENTITY *,pmtrace_t *)=nullptr;
};
struct cvar_t { float value=10; } countCvar;
enum {ET_NORMAL,ET_PLAYER,ET_BEAM,ET_TEMPENTITY,ET_FRAGMENTED,OBS_IN_EYE,INSET_IN_EYE};
static int g_iUser1,g_iUser2;
struct {
    struct {
        cvar_t *m_pip=&countCvar;
        void AddOverviewEntity(int,cl_entity_t *,const char *) {}
    } m_Spectator;
} gHUD;
#define DLLEXPORT
enum {kRenderTransAdd=5,kRenderFxDistort=15,kRenderFxNoDissipation=14,
      FTENT_FADEOUT=128,FTENT_SPRANIMATE=256,FTENT_PERSIST=8192,FTENT_CLIENTCUSTOM=524288,
      FTENT_GRAVITY=2,FTENT_ROTATE=4,FTENT_COLLIDEWORLD=32};
static int cursor, enabled, messageEntity=17, gibKind=2, modelIndex=21, allocations, sprays, randomChoice;
static bool missing, missingEntity, denied, noSlots;
static modtype_t loadedType=mod_sprite;
static float now=10;
static std::vector<std::string> loaded;
static TEMPENTITY pool[256];
static int ReadByte() { return cursor++==1 ? enabled : gibKind; }
#define BEGIN_READ(buffer,size) cursor=0
#define READ_SHORT() (++cursor,messageEntity)
#define READ_BYTE() ReadByte()
static void ReadPosition(float *origin) { origin[0]=3;origin[1]=4;origin[2]=0; }
static void GibHit(TEMPENTITY *,pmtrace_t *) {}
static void UpdateElectricCrowbars() {}
static void UpdateToxicClouds() {}
static void UpdateShockPrimed() {}
struct Effects {
    TEMPENTITY *R_TempSprite(float *,const float *,float scale,int index,int mode,int fx,float alpha,float life,int flags) {
        assert(index>0 && mode==kRenderTransAdd);
        assert((scale==0.7f && fx==15 && std::fabs(alpha-150.0f/255)<0.00001f) ||
               (scale==3 && fx==14 && alpha==1));
        if(noSlots) return nullptr;
        TEMPENTITY *result=&pool[allocations++];*result={};result->die=now+life;
        result->entity.curstate.rendermode=mode;result->flags=flags;return result;
    }
    void R_Sprite_Spray(const float *,const float *,int index,int count,int speed,int spread) {
        assert(index>0 && ((count==1 && speed==35 && spread==50) || (count==100 && speed==150 && spread==200)));++sprays;
    }
    TEMPENTITY *R_TempModel(float *,const float *,float *,float life,int index,int) {
        assert(index>0 && life==15);if(noSlots)return nullptr;
        TEMPENTITY *result=&pool[allocations++];*result={};return result;
    }
} api;
struct Engine {
    Effects *pEfxAPI=&api;
    float GetClientTime() { return now; }
    cl_entity_t *GetEntityByIndex(int index) { return !missingEntity && index==17 ? &projectile : nullptr; }
    cl_entity_t *GetLocalPlayer() { return &local; }
    cvar_t *pfnGetCvarPointer(const char *name) {
        if(!strcmp(name,"cl_gibcount")) return &countCvar;
        static cvar_t violence;violence.value=denied?0:1;return &violence;
    }
    model_t *CL_LoadModel(char *name,int *index) {
        loaded.emplace_back(name);*index=missing?-1:modelIndex;
        return missing?nullptr:loadedType==mod_sprite?&spriteModel:&studioModel;
    }
    int pfnRandomLong(int low,int high) { return low==0 && high==1?randomChoice:high; }
    float pfnRandomFloat(float low,float high) { return (low+high)*0.5f; }
} gEngfuncs;
ACTUAL_EFFECTS

static void Message(bool active) {
    enabled=active;
    assert(SporeTrail("SporeTrail",3,nullptr)==1);
}
int main() {
    for(int frame=0;frame<100;++frame) {
        now+=0.02f;
        assert(HUD_AddEntity(ET_NORMAL,&projectile,"models/spore.mdl")==1);
        assert(allocations==0 && sprays==0);
    }
    projectile.curstate.velocity[0]=10;
    assert(EffectModel("sprite")==21);
    missing=true;assert(EffectModel("missing")==0);missing=false;
    modelIndex=0;assert(EffectModel("zero")==0);modelIndex=21;
    loadedType=mod_studio;assert(EffectModel("wrong")==0);
    assert(EffectModel("gibs",mod_studio)==21);loadedType=mod_sprite;
    Message(true);Message(true);SvenEffects_CreateEntities();
    assert(sporeTrails.size()==1 && allocations==1 && sprays==1);
    TEMPENTITY *glow=&pool[0];assert(glow->callback==SporeGlow);
    projectile.origin[0]=123;now+=0.01f;glow->callback(glow,0,now);
    assert(glow->entity.origin[0]==123 && glow->die==now+500);
    SvenEffects_CreateEntities();assert(allocations==1 && sprays==1);
    now+=0.06f;SvenEffects_CreateEntities();assert(sprays==2 && allocations==1);
    Message(false);assert(sporeTrails.empty() && allocations==2 && sprays==4);
    assert(loaded.back()=="sprites/spore_exp_01.spr");
    glow->callback(glow,0,now);assert(glow->die==now);
    Message(false);assert(allocations==2 && sprays==4);
    Message(true);SvenEffects_CreateEntities();assert(allocations==3);
    TEMPENTITY *second=&pool[2];Message(false);Message(true);
    second->callback(second,0,now);assert(second->die==now);
    noSlots=true;SvenEffects_CreateEntities();assert(!sporeTrails[17].glowStarted);
    noSlots=false;SvenEffects_CreateEntities();assert(sporeTrails[17].glowStarted);
    projectile.curstate.messagenum=0;int before=sprays;SvenEffects_CreateEntities();
    assert(sporeTrails.empty() && sprays==before);projectile.curstate.messagenum=1;
    missing=true;sporeGlowModel=sporeSprayModel=0;Message(true);before=allocations;
    SvenEffects_CreateEntities();assert(allocations==before);Message(false);assert(allocations==before);
    missing=false;randomChoice=1;SporeBurst(17);assert(loaded.back()=="sprites/spore_exp_c_01.spr");
    loadedType=mod_studio;before=allocations;assert(Gib("Gib",25,nullptr)==1);
    assert(allocations==before+10 && loaded.back()=="models/agibs.mdl");
    for(int index=before;index<allocations;++index) {
        assert(pool[index].entity.curstate.body==4);
        assert(pool[index].entity.curstate.iuser1==195 && pool[index].entity.curstate.iuser2==5);
        assert(pool[index].hitcallback==GibHit);
    }
    denied=true;before=allocations;Gib("Gib",25,nullptr);assert(allocations==before);denied=false;
    loadedType=mod_sprite;Gib("Gib",25,nullptr);assert(allocations==before);
    loadedType=mod_studio;
    for(float value:{-1.0f,0.0f,std::numeric_limits<float>::quiet_NaN(),
                     std::numeric_limits<float>::infinity()}) {
        countCvar.value=value;Gib("Gib",25,nullptr);assert(allocations==before);
    }
    countCvar.value=1e30f;Gib("Gib",25,nullptr);assert(allocations==before+32);
    assert(SporeTrail("SporeTrail",2,nullptr)==0 && Gib("Gib",24,nullptr)==0);
}
