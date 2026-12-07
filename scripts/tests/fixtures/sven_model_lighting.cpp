#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <limits>
#include <random>

using byte = unsigned char;
using uint = unsigned int;
using qboolean = bool;
using vec3_t = float[3];
using vec4_t = float[4];
constexpr int MAX_DLIGHTS = 32, MAX_LOCALLIGHTS = 4, MAXSTUDIOVERTS = 128;
constexpr int EF_FULLBRIGHT = 1, EF_INVLIGHT = 2, ENGINE_WRITE_LARGE_COORD = 1;
constexpr int STUDIO_FORCE_SKYLIGHT = 1, STUDIO_AMBIENT_LIGHT = 2, SURF_DRAWSKY = 1;
constexpr int mod_alias = 1, mod_studio = 2, kRenderFxLightMultiplier = 7, PM_WORLD_ONLY = 1;
#define FBitSet(value, bits) ((value) & (bits))
#define Q_max(first, second) ((first) > (second) ? (first) : (second))
#define Q_min(first, second) ((first) < (second) ? (first) : (second))
#define bound(low, value, high) Q_min(Q_max(value, low), high)
#define VectorSet(out, first, second, third) ((out)[0]=(first), (out)[1]=(second), (out)[2]=(third))
#define VectorCopy(in, out) VectorSet(out, (in)[0], (in)[1], (in)[2])
#define VectorSubtract(first, second, out) VectorSet(out, (first)[0]-(second)[0], (first)[1]-(second)[1], (first)[2]-(second)[2])
#define VectorAdd(first, second, out) VectorSet(out, (first)[0]+(second)[0], (first)[1]+(second)[1], (first)[2]+(second)[2])
#define VectorAddScalar(in, value, out) VectorSet(out, (in)[0]+(value), (in)[1]+(value), (in)[2]+(value))
#define VectorScale(in, value, out) VectorSet(out, (in)[0]*(value), (in)[1]*(value), (in)[2]*(value))
#define DotProduct(first, second) ((first)[0]*(second)[0]+(first)[1]*(second)[1]+(first)[2]*(second)[2])
#define VectorLength(in) sqrt(DotProduct(in, in))
#define VectorIsNull(in) ((in)[0]==0 && (in)[1]==0 && (in)[2]==0)
#define Vec3(in) {(in)[0], (in)[1], (in)[2]}
#define likely(value) (value)
static int squareRoots;
static double CountedSqrt(double value) { squareRoots++; return std::sqrt(value); }
#define sqrt CountedSqrt
static void VectorNormalize2(const vec3_t in, vec3_t out) {
    float length = VectorLength(in);
    if(length != 0) { float inverse = 1.0f/length; VectorScale(in, inverse, out); }
    else VectorSet(out, 0, 0, 0);
}
static void VectorNormalize(vec3_t vector) { VectorNormalize2(vector, vector); }
struct colorVec { unsigned r, g, b, a; };
struct model_t { int type = mod_studio, flags = 0; };
struct cl_entity_t {
    vec3_t origin = {};
    struct { int effects = 0, renderfx = 0, iuser4 = 10; } curstate;
    model_t *model;
    colorVec cvFloorColor = {};
};
struct alight_t { int ambientlight = 0, shadelight = 0; vec3_t color = {}; float *plightvec = nullptr; };
struct movevars_t { vec3_t skycolor = {}, skyvec = {0, 0, -1}; } movevars, *gp_movevars = &movevars;
struct { int features = 0; } host, *gp_host = &host;
struct Cvar { float value = 0; } fullbright, dynamic, direct, *r_fullbright = &fullbright, *r_dynamic = &dynamic, *v_direct = &direct;
struct dlight_t { float die = 0, radius = 0; vec3_t origin = {}; struct { byte r, g, b; } color = {}; } gp_dlights[MAX_DLIGHTS];
struct pmtrace_t { int ent = 0; };
struct msurface_t { int flags = SURF_DRAWSKY; } skySurface;
static bool traceSky, directional;
static int lightSamples;
struct {
    pmtrace_t CL_TraceLine(const vec3_t, const vec3_t, int) { return {}; }
    msurface_t *EV_TraceSurface(int, const vec3_t, const vec3_t) { return traceSky ? &skySurface : nullptr; }
} gEngfuncs;
static colorVec R_LightVec(const vec3_t start, const vec3_t, vec3_t spot, vec3_t direction) {
    lightSamples++;
    if(spot) VectorCopy(start, spot);
    if(direction) VectorSet(direction, directional ? 0.2f : 0, 0, directional ? -0.5f : 0);
    return {unsigned(std::fabs(start[0]))%100+30, unsigned(std::fabs(start[1]))%100+20, 40, 0};
}
ACTUAL_ENTITY

struct {
    int numlocallights = 0;
    vec3_t lightvalues[MAXSTUDIOVERTS] = {};
    byte normalcolors[MAXSTUDIOVERTS][3] = {};
    vec4_t lightpos[MAXSTUDIOVERTS][MAX_LOCALLIGHTS] = {};
    float locallightR2[MAX_LOCALLIGHTS] = {};
    int locallightcolor[MAX_LOCALLIGHTS][3] = {};
} g_studio;
struct { bool fFlipViewModel = false; float blend = 1; } tr;
static int LinearGammaTable(float value) { return bound(0, int(value), 1023); }
static int ScreenGammaTable(float value) { return bound(0, int(value), 1023); }
ACTUAL_STUDIO

static void CompareFloatVector(const vec3_t actual, const vec3_t expected, float tolerance) {
    if(TEST_FP_CONTRACTION) {
        for(int channel = 0; channel < 3; channel++) {
            if(!(std::fabs(actual[channel] - expected[channel]) <= tolerance))
                std::fprintf(stderr, "Vector discrepancy: %.9g %.9g %.9g / %.9g %.9g %.9g\n", actual[0], actual[1], actual[2], expected[0], expected[1], expected[2]);
            assert(std::fabs(actual[channel] - expected[channel]) <= tolerance);
        }
    } else assert(!std::memcmp(actual, expected, sizeof(vec3_t)));
}

static void CompareEntity(cl_entity_t entity, bool drawWorld = true) {
    alight_t expected, actual;
    vec3_t oldSpot = {}, newSpot = {}, oldDirection = {}, newDirection = {};
    vec3_t oldShading = {}, newShading = {};
    expected.plightvec = oldShading;
    actual.plightvec = newShading;
    OriginalEntityLight(&entity, &expected, drawWorld, 10, oldSpot, oldDirection);
    colorVec oldFloor = entity.cvFloorColor;
    R_EntityDynamicLight(&entity, &actual, drawWorld, 10, newSpot, newDirection);
    assert(actual.ambientlight == expected.ambientlight);
    assert(actual.shadelight == expected.shadelight);
    CompareFloatVector(actual.color, expected.color, 0.000001f);
    CompareFloatVector(newShading, oldShading, 0.00001f);
    assert(!std::memcmp(oldSpot, newSpot, sizeof(oldSpot)));
    assert(!std::memcmp(oldDirection, newDirection, sizeof(oldDirection)));
    assert(!std::memcmp(&oldFloor, &entity.cvFloorColor, sizeof(oldFloor)));
}

int main() {
    std::mt19937 random(4312);
    std::uniform_real_distribution<float> position(-32768, 32768), radius(0, 8192);
    model_t model;
    cl_entity_t entity;
    entity.model = &model;
    dynamic.value = 1;
    direct.value = 0.8f;
    for(int trial = 0; trial < 12000; trial++) {
        for(int axis = 0; axis < 3; axis++) entity.origin[axis] = position(random);
        for(auto &light : gp_dlights) {
            light.radius = radius(random);
            light.die = trial%7 ? 11 : 9;
            for(int axis = 0; axis < 3; axis++) light.origin[axis] = position(random);
            light.color = {byte(random()), byte(random()), byte(random())};
        }
        directional = trial%2;
        traceSky = trial%3;
        VectorSet(movevars.skycolor, trial%4 ? 0 : 80, 0, 0);
        model.flags = trial%5 ? 0 : STUDIO_FORCE_SKYLIGHT;
        model.type = trial%9 ? mod_studio : mod_alias;
        entity.curstate.effects = trial%11 ? 0 : EF_INVLIGHT;
        entity.curstate.renderfx = trial%13 ? 0 : kRenderFxLightMultiplier;
        entity.curstate.iuser4 = trial%20;
        CompareEntity(entity);
    }
    movevars = {};
    model.flags = 0;
    entity = {};
    entity.model = &model;
    for(auto &light : gp_dlights) light = {};
    auto &light = gp_dlights[0];
    light.die = 11;
    light.color = {255, 170, 100};
    for(int exponent = -140; exponent < 20; exponent++) {
        light.radius = std::ldexp(1.125f, exponent);
        for(int offset = -5; offset <= 5; offset++) {
            float distance = light.radius;
            for(int step = 0; step < std::abs(offset); step++)
                distance = std::nextafter(distance, offset < 0 ? 0.0f : std::numeric_limits<float>::infinity());
            VectorSet(light.origin, distance, 0, 0);
            CompareEntity(entity);
        }
    }
    light.radius = -5;
    CompareEntity(entity);
    light.radius = 0;
    CompareEntity(entity);
    dynamic.value = 0;
    CompareEntity(entity);
    fullbright.value = 1;
    CompareEntity(entity);
    fullbright.value = 0;
    CompareEntity(entity, false);
    dynamic.value = 1;
    for(auto &entry : gp_dlights) {
        entry.die = 11;
        entry.radius = 64;
        VectorSet(entry.origin, 2000, 2000, 2000);
    }
    alight_t result;
    vec3_t spot, direction, shading;
    result.plightvec = shading;
    squareRoots = lightSamples = 0;
    OriginalEntityLight(&entity, &result, true, 10, spot, direction);
    int previousRoots = squareRoots, previousSamples = lightSamples;
    squareRoots = lightSamples = 0;
    R_EntityDynamicLight(&entity, &result, true, 10, spot, direction);
    assert(previousRoots - squareRoots == MAX_DLIGHTS);
    assert(previousSamples == lightSamples);
    std::printf("Outside-radius model lights: square roots %d -> %d; static samples unchanged\n", previousRoots, squareRoots);

    vec3_t normals[MAXSTUDIOVERTS];
    for(int pass = 0; pass < 24; pass++) {
        g_studio.numlocallights = pass%5;
        tr.blend = float(pass%5)/4;
        tr.fFlipViewModel = pass%2;
        for(int index = 0; index < MAXSTUDIOVERTS; index++) {
            for(int axis = 0; axis < 3; axis++) {
                g_studio.lightvalues[index][axis] = float(random()%1024)/1023;
                normals[index][axis] = float(int(random()%201)-100)/100;
            }
            for(int selected = 0; selected < MAX_LOCALLIGHTS; selected++) {
                g_studio.locallightR2[selected] = 100;
                for(int axis = 0; axis < 3; axis++) {
                    g_studio.lightpos[index][selected][axis] = float(int(random()%201)-100);
                    g_studio.locallightcolor[selected][axis] = random()%1024;
                }
                g_studio.lightpos[index][selected][3] = 0;
            }
        }
        if(!g_studio.numlocallights) CacheNormalColors(MAXSTUDIOVERTS);
        for(int corner = 0; corner < 4096; corner++) {
            short command[] = {short(random()%MAXSTUDIOVERTS), short(random()%MAXSTUDIOVERTS)};
            byte expected[4] = {}, actual[4] = {};
            OriginalSetColorArray(command, normals, expected);
            R_StudioSetColorArray(command, normals, actual);
            assert(!std::memcmp(expected, actual, sizeof(actual)));
        }
    }
}
