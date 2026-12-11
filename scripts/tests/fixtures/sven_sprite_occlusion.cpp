#include <array>
#include <cassert>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <strings.h>

using vec3_t = float[3];
using qboolean = bool;
constexpr int kRenderNormal=0, kRenderTransColor=1, kRenderTransTexture=2;
constexpr int kRenderGlow=3, kRenderTransAlpha=4, kRenderTransAdd=5;
constexpr int SPR_FWD_PARALLEL=0, SPR_FACING_UPRIGHT=1, SPR_FWD_PARALLEL_UPRIGHT=2;
constexpr int SPR_ORIENTED=3, SPR_FWD_PARALLEL_ORIENTED=4, SPR_CULL_NONE=0;
constexpr int RF_DRAW_CUBEMAP=1, ENGINE_QUAKE_COMPATIBLE=2;
constexpr int MOVETYPE_FOLLOW=12, MAXSTUDIOATTACHMENTS=4, mod_studio=3;
constexpr int GL_DEPTH_TEST=1, GL_BLEND=2, GL_ALPHA_TEST=3, GL_QUADS=4;
constexpr int GL_SRC_ALPHA=5, GL_ONE_MINUS_SRC_ALPHA=6, GL_ONE=7, GL_FALSE=0, GL_TRUE=1;
constexpr int GL_TEXTURE_ENV=8, GL_TEXTURE_ENV_MODE=9, GL_MODULATE=10, GL_GREATER=11;
constexpr int GL_NONE=12, GL_FRONT=13, GL_EQUAL=14, GL_ZERO=15, GL_SRC_COLOR=16;
constexpr int GL_LEQUAL=17, GL_REPLACE=18, XASH_TEXTURE0=0, ROLL=2, YAW=1;
constexpr int PM_GLASS_IGNORE=1, PM_STUDIO_IGNORE=2;
constexpr float DEFAULT_ALPHATEST=0.5f, M_PI2=6.28318530718f;
constexpr float SPRITE_WALL_PROTECT_RADIUS=256, SPRITE_WALL_PULL_MAX=128;
#define FBitSet(value, flags) ((value)&(flags))
#define Q_min(first, second) ((first)<(second)?(first):(second))
#define Q_max(first, second) ((first)>(second)?(first):(second))
#define bound(low, value, high) Q_min(Q_max(value, low), high)
#define VectorSet(out, first, second, third) ((out)[0]=(first), (out)[1]=(second), (out)[2]=(third))
#define VectorCopy(in, out) VectorSet(out, (in)[0], (in)[1], (in)[2])
#define VectorSubtract(first, second, out) VectorSet(out, (first)[0]-(second)[0], (first)[1]-(second)[1], (first)[2]-(second)[2])
#define VectorScale(in, value, out) VectorSet(out, (in)[0]*(value), (in)[1]*(value), (in)[2]*(value))
#define VectorMA(in, value, direction, out) VectorSet(out, (in)[0]+(value)*(direction)[0], (in)[1]+(value)*(direction)[1], (in)[2]+(value)*(direction)[2])
#define DotProduct(first, second) ((first)[0]*(second)[0]+(first)[1]*(second)[1]+(first)[2]*(second)[2])
#define VectorLength(in) sqrt(DotProduct(in, in))
#define Vec3(in) {(in)[0],(in)[1],(in)[2]}
#define Q_stricmp strcasecmp
static void VectorNormalize(vec3_t vector) {
    float length=VectorLength(vector);
    if(length>0) VectorScale(vector, 1.0f/length, vector);
}
static void SinCos(float angle, float *sine, float *cosine) { *sine=std::sin(angle); *cosine=std::cos(angle); }
static void AngleVectors(const vec3_t, vec3_t forward, vec3_t right, vec3_t up) {
    VectorSet(forward,0,0,1); VectorSet(right,1,0,0); VectorSet(up,0,1,0);
}
struct mspriteframe_t { float down=-32, up=32, left=-32, right=32; int gl_texturenum=1; } spriteFrame, oldSpriteFrame;
struct msprite_t { int type=SPR_FWD_PARALLEL, facecull=SPR_CULL_NONE, texFormat=0; } sprite;
struct model_t {
    const char *name="sprites/test_effect.spr";
    int type=0;
    struct { void *data=&sprite; } cache;
    vec3_t mins={-32,-32,-32}, maxs={32,32,32};
} model;
struct cl_entity_t {
    model_t *model=nullptr;
    vec3_t origin={}, angles={}, attachment[MAXSTUDIOATTACHMENTS]={};
    struct {
        int aiment=0, movetype=0, body=0, rendermode=kRenderGlow;
        int effects=0, sequence=0;
        float frame=0, scale=1, renderamt=255;
        struct { unsigned char r=255,g=255,b=255; } rendercolor;
    } curstate;
} parent;
struct {
    struct { int flags=0; vec3_t vieworigin={}; } rvp;
    vec3_t vforward={0,0,1}, vright={1,0,0}, vup={0,1,0};
    bool fogEnabled=false, fogCustom=false;
    int cached_waterlevel=0;
    float fogEnd=1000, fogStart=0, fogDensity=0;
} RI;
struct { int features=0; } host, *gp_host=&host;
struct Cvar { float value=0; } gl_fog, lightmap, *r_lightmap=&lightmap;
struct { int c_sprite_polys=0,c_sprite_models_drawn=0; } r_stats;
struct { float blend=1; int whiteTexture=1; } tr;
struct colorVec { unsigned r,g,b,a; };
struct pmtrace_t { float fraction=1; } trace;
struct {
    mspriteframe_t *R_GetSpriteFrame(model_t *, float, float) { return &spriteFrame; }
    pmtrace_t *EV_VisTraceLine(const vec3_t, const vec3_t, int) { return &trace; }
} gEngfuncs;
static bool culled, lerping, depthTest, depthWrite, fogAllowed;
static int vertexCount, drawCalls;
static std::array<std::array<float,3>,4> vertices;
static std::array<float,64> depthBuffer;
static std::array<int,64> visible;
static cl_entity_t *CL_GetEntityByIndex(int index) { return index==1 ? &parent : nullptr; }
static bool R_SpriteOccluded(cl_entity_t *, vec3_t, float *) { return culled; }
static bool R_SpriteHasLightmap(cl_entity_t *,int) { return false; }
static colorVec R_LightPoint(const vec3_t) { return {255,255,255,0}; }
static bool R_SpriteAllowLerping(cl_entity_t *,msprite_t *) { return lerping; }
static float R_GetSpriteFrameInterpolant(cl_entity_t *,mspriteframe_t **oldFrame,mspriteframe_t **frame) {
    *oldFrame=&oldSpriteFrame; *frame=&spriteFrame; return 0.5f;
}
static void R_AllowFog(bool enabled) { fogAllowed=enabled; }
static void GL_Cull(int) {}
static void GL_Bind(int,int) {}
static void pglEnable(int capability) { if(capability==GL_DEPTH_TEST) depthTest=true; }
static void pglDisable(int capability) { if(capability==GL_DEPTH_TEST) depthTest=false; }
static void pglDepthMask(int enabled) { depthWrite=enabled; }
static void pglBlendFunc(int,int) {}
static void pglTexEnvi(int,int,int) {}
static void pglAlphaFunc(int,float) {}
static void pglDepthFunc(int) {}
static void pglColor4f(float,float,float,float) {}
static void pglTexCoord2f(float,float) {}
static void pglBegin(int mode) { assert(mode==GL_QUADS); vertexCount=0; }
static void pglVertex3fv(const vec3_t vertex) {
    assert(vertexCount<4);
    for(int axis=0;axis<3;axis++) vertices[vertexCount][axis]=vertex[axis];
    vertexCount++;
}
static void pglEnd() {
    assert(vertexCount==4);
    drawCalls++;
    float minX=1e10f,minY=1e10f,maxX=-1e10f,maxY=-1e10f;
    for(const auto &vertex:vertices) {
        assert(vertex[2]>0);
        minX=Q_min(minX,vertex[0]/vertex[2]); maxX=Q_max(maxX,vertex[0]/vertex[2]);
        minY=Q_min(minY,vertex[1]/vertex[2]); maxY=Q_max(maxY,vertex[1]/vertex[2]);
    }
    for(int row=0;row<8;row++) for(int column=0;column<8;column++) {
        int index=row*8+column;
        float screenX=(column+0.5f)/16.0f-0.25f,screenY=(row+0.5f)/16.0f-0.25f;
        if(screenX<minX || screenX>maxX || screenY<minY || screenY>maxY) continue;
        if(depthTest && vertices[0][2]>depthBuffer[index]) continue;
        visible[index]++;
        if(depthWrite) depthBuffer[index]=vertices[0][2];
    }
}
ACTUAL_SPRITE

static void Reset(int mode) {
    sprite={}; model={}; parent={}; RI={}; tr={};
    model.cache.data=&sprite;
    culled=lerping=false;
    depthTest=false;
    depthWrite=fogAllowed=true;
    drawCalls=0;
    visible.fill(0);
    depthBuffer.fill(1000);
    spriteFrame={}; oldSpriteFrame={};
    trace.fraction=1;
    (void)mode;
}
static int VisiblePixels() {
    int count=0;
    for(int value:visible) if(value) count++;
    return count;
}
static cl_entity_t Entity(int mode) {
    cl_entity_t entity;
    entity.model=&model;
    entity.origin[2]=100;
    entity.curstate.rendermode=mode;
    return entity;
}
int main() {
    for(int mode:{kRenderGlow,kRenderTransAdd}) {
        Reset(mode);
        auto entity=Entity(mode);
        for(int row=0;row<8;row++) for(int column=0;column<4;column++) depthBuffer[row*8+column]=80;
        auto unchanged=depthBuffer;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==32);
        assert(vertices[0][2]==100);
        assert(depthBuffer==unchanged);
        assert(depthTest && depthWrite && fogAllowed);

        Reset(mode);
        entity=Entity(mode);
        depthBuffer.fill(80);
        unchanged=depthBuffer;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==0 && depthBuffer==unchanged);

        Reset(mode);
        entity=Entity(mode);
        depthBuffer.fill(120);
        unchanged=depthBuffer;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==64 && depthBuffer==unchanged);

        Reset(mode);
        entity=Entity(mode);
        for(int row=2;row<6;row++) for(int column=2;column<6;column++) depthBuffer[row*8+column]=80;
        unchanged=depthBuffer;
        lerping=true;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==48 && drawCalls==2 && depthBuffer==unchanged);

        Reset(mode);
        entity=Entity(mode);
        spriteFrame.left=spriteFrame.down=-512;
        spriteFrame.right=spriteFrame.up=512;
        for(int row=2;row<6;row++) for(int column=2;column<6;column++) depthBuffer[row*8+column]=80;
        unchanged=depthBuffer;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==48 && vertices[0][2]==100 && depthBuffer==unchanged);

        for(float distance:{10.0f,100.0f,1000.0f}) {
            Reset(mode);
            entity=Entity(mode);
            entity.origin[2]=distance;
            entity.curstate.scale=distance/100;
            for(int row=0;row<8;row++) for(int column=0;column<4;column++) depthBuffer[row*8+column]=distance*0.8f;
            unchanged=depthBuffer;
            R_DrawSpriteModel(&entity);
            assert(VisiblePixels()==32 && vertices[0][2]==distance && depthBuffer==unchanged);
        }

        Reset(mode);
        entity=Entity(mode);
        entity.curstate.movetype=MOVETYPE_FOLLOW;
        entity.curstate.aiment=1;
        entity.curstate.body=2;
        parent.model=&model;
        model.type=mod_studio;
        parent.attachment[1][2]=100;
        entity.origin[2]=500;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==64 && vertices[0][2]==100);

        Reset(mode);
        entity=Entity(mode);
        model.name="sprites/laserdot.spr";
        depthBuffer.fill(80);
        unchanged=depthBuffer;
        R_DrawSpriteModel(&entity);
        assert(VisiblePixels()==64 && depthBuffer==unchanged && depthTest);

        Reset(mode);
        entity=Entity(mode);
        RI.rvp.flags=RF_DRAW_CUBEMAP;
        R_DrawSpriteModel(&entity);
        assert(drawCalls==0);
        RI.rvp.flags=0;
        culled=true;
        R_DrawSpriteModel(&entity);
        assert(drawCalls==0);
    }
    std::puts("Actual glow/additive draws: partial/full/front/behind coverage, unchanged depth, lerp, attachment and laser behavior passed.");
}
