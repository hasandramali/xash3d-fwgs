#include <assert.h>
#include <stdint.h>
#include <string.h>
#include <limits.h>
typedef int qboolean;
#define true 1
#define false 0
#define MAX_DLIGHTS 2
#define mod_brush 1
#define Q_max(first, second) ((first) > (second) ? (first) : (second))
#define bound(low, value, high) ((value) < (low) ? (low) : ((value) > (high) ? (high) : (value)))
typedef float vec3_t[3];
typedef float matrix4x4[4][4];
#define Vec3(value) { (value)[0], (value)[1], (value)[2] }
#define DotProduct(first, second) ((first)[0]*(second)[0]+(first)[1]*(second)[1]+(first)[2]*(second)[2])
#define VectorCopy(source, target) memcpy(target, source, sizeof(vec3_t))
#define VectorMA(start, scale, direction, result) do { for (int axis = 0; axis < 3; ++axis) (result)[axis] = (start)[axis] + (scale)*(direction)[axis]; } while (0)
typedef struct { vec3_t normal; float dist; int type; } mplane_t;
typedef struct { float lmvecs[2][4]; short lightmapmins[2], lightextents[2]; } mextrasurf_t;
typedef struct { mplane_t *plane; mextrasurf_t *info; int dlightframe, dlightbits; } msurface_t;
typedef struct mnode_s
{
    int contents;
    mplane_t *plane;
    struct mnode_s *children[2];
    int firstsurface, numsurfaces;
} mnode_t;
typedef struct
{
    int type, numnodes, numplanes, numsurfaces;
    mnode_t *nodes;
    mplane_t *planes;
    msurface_t *surfaces;
    struct { int firstclipnode; } hulls[1];
} model_t;
typedef struct { float radius, die; vec3_t origin; } dlight_t;
struct { float value; } r_dlight_virtual_radius = {1};
struct { float time; } client = {1};
#define gp_cl (&client)
dlight_t lights[MAX_DLIGHTS];
#define gp_dlights lights
float PlaneDiff(const vec3_t point, const mplane_t *plane) { return DotProduct(point, plane->normal) - plane->dist; }
mnode_t *node_child(const mnode_t *node, int side, const model_t *model) { (void)model; return node->children[side]; }
int node_firstsurface(const mnode_t *node, const model_t *model) { (void)model; return node->firstsurface; }
int node_numsurfaces(const mnode_t *node, const model_t *model) { (void)model; return node->numsurfaces; }
int transforms;
void Matrix4x4_VectorITransform(const matrix4x4 matrix, const vec3_t input, vec3_t output)
{
    ++transforms;
    for (int axis = 0; axis < 3; ++axis)
        output[axis] = input[axis] - matrix[axis][3];
}
ACTUAL_METHODS
int main(void)
{
    mnode_t nodes[2] = {0};
    mplane_t planes[2] = {{{0, 0, 1}, 0, 2}, {{1, 0, 0}, 0, 0}};
    mextrasurf_t information = {0};
    information.lightextents[0] = information.lightextents[1] = 16;
    msurface_t surfaces[2] = {{&planes[0], &information, 0, 0}, {&planes[1], &information, 0, 0}};
    model_t model = {mod_brush, 2, 2, 2, nodes, planes, surfaces, {{-1}}};
    nodes[0] = (mnode_t){0, &planes[0], {&nodes[1], NULL}, 0, 1};
    nodes[1] = (mnode_t){0, &planes[1], {NULL, NULL}, 1, 1};
    lights[0] = (dlight_t){32, 10, {0, 0, 0}};
    lights[1] = lights[0];
    matrix4x4 matrix = {{0}};
    R_PushDlightsForBmodel(&model, 7, matrix);
    assert(transforms == 0 && surfaces[0].dlightframe == 0);
    for (int root = 2; root <= 3; ++root)
    {
        model.hulls[0].firstclipnode = root;
        R_PushDlightsForBmodel(&model, 7, matrix);
    }
    model.hulls[0].firstclipnode = INT_MAX;
    R_PushDlightsForBmodel(&model, 7, matrix);
    assert(transforms == 0);
    model.hulls[0].firstclipnode = 0;
    R_PushDlightsForBmodel(&model, 7, matrix);
    assert(surfaces[0].dlightframe == 7 && surfaces[0].dlightbits == 3);
    assert(surfaces[1].dlightframe == 7 && surfaces[1].dlightbits == 3);
    assert(!lights[0].origin[0] && !lights[1].origin[0]);
    nodes[0].plane = (mplane_t *)(uintptr_t)0x632e6c65646f7dULL;
    R_PushDlights(&model, 8);
    assert(surfaces[0].dlightframe == 7);
    nodes[0].plane = &planes[0];
    nodes[0].children[0] = (mnode_t *)(uintptr_t)1;
    nodes[0].children[1] = &nodes[0];
    R_PushDlights(&model, 8);
    assert(surfaces[0].dlightframe == 8);
    nodes[0].firstsurface = INT_MAX;
    nodes[0].numsurfaces = INT_MAX;
    R_PushDlights(&model, 9);
    assert(surfaces[0].dlightframe == 8);
    model.type = 2;
    R_PushDlightsForBmodel(&model, 10, matrix);
    model.type = mod_brush;
    model.nodes = NULL;
    R_PushDlights(&model, 10);
    R_PushDlightsForBmodel(NULL, 10, matrix);
    assert(R_PushDlights(NULL, 10) == 10);
    return 0;
}
