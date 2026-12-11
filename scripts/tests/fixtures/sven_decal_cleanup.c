#include <assert.h>
#include <stdlib.h>
#define GAME_EXPORT
#define MAX_TEXTURES 32
#define MAX_RENDER_DECALS 16
#define FDECAL_PERMANENT 1
#define FBitSet(value, flags) ((value) & (flags))
typedef struct decal_s decal_t;
typedef struct { decal_t *pdecals; } msurface_t;
struct decal_s
{
    msurface_t *psurface;
    decal_t *pnext;
    void *polys;
    int texture, flags;
};
decal_t gDecalPool[MAX_RENDER_DECALS];
int gDecalCount = 1;
int frees;
void Mem_Free(void *pointer) { ++frees; free(pointer); }
void HostError(const char *format, ...) { (void)format; abort(); }
struct { void (*Host_Error)(const char *, ...); } gEngfuncs = { HostError };
ACTUAL_METHODS
int main(void)
{
    msurface_t surface = { &gDecalPool[10] };
    gDecalPool[10] = (decal_t){ &surface, &gDecalPool[11], malloc(16), 5, 0 };
    gDecalPool[11] = (decal_t){ &surface, &gDecalPool[12], NULL, 5, FDECAL_PERMANENT };
    gDecalPool[12] = (decal_t){ &surface, NULL, NULL, 7, 0 };
    R_DecalRemoveAll(-1);
    R_DecalRemoveAll(MAX_TEXTURES);
    assert(surface.pdecals == &gDecalPool[10] && frees == 0);
    R_DecalRemoveAll(5);
    assert(surface.pdecals == &gDecalPool[11] && frees == 1);
    assert(!gDecalPool[10].psurface && !gDecalPool[10].polys);
    assert(gDecalPool[11].pnext == &gDecalPool[12]);
    assert(gDecalPool[12].psurface == &surface);
    gDecalCount = 0;
    R_DecalRemoveAll(0);
    assert(surface.pdecals == &gDecalPool[11]);
    assert(!gDecalPool[11].pnext && !gDecalPool[12].psurface);
    assert(gDecalPool[11].psurface == &surface && frees == 1);
    R_DecalRemoveAll(0);
    assert(surface.pdecals == &gDecalPool[11] && frees == 1);
    return 0;
}
