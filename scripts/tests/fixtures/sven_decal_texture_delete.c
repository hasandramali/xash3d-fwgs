#include <assert.h>
#include <stdlib.h>
#include <string.h>
#include <stdarg.h>
#define Assert assert
#define MAX_TEXTURES 32
#define MAX_RENDER_DECALS 16
#define MAX_TEXTURE_UNITS 4
#define TF_DECAL 8
#define GL_NONE 0
#define S_ERROR ""
#define FBitSet(value,flags) ((value)&(flags))
typedef struct decal_s decal_t;
typedef struct {decal_t *pdecals;} msurface_t;
struct decal_s {msurface_t *psurface;decal_t *pnext;void *polys;int texture,flags;};
decal_t gDecalPool[16];
int gDecalCount=1;
typedef struct texture_s {
    unsigned texnum,flags,hashValue;
    char name[64];
    struct texture_s *nextHash;
    void *original;
} gl_texture_t;
gl_texture_t gl_textures[MAX_TEXTURES],*gl_texturesHashTable[4];
struct {int currentTextures[4],currentTextureTargets[4],currentTexturesIndex[4];} glState;
struct {int initialized;} glw_state;
int deletes=0,frees=0;
void Print(const char *text,...){(void)text;}
void HostError(const char *text,...){(void)text;abort();}
void FreeImage(void *image){(void)image;}
struct {void (*Con_Printf)(const char*,...);void (*Host_Error)(const char*,...);void (*FS_FreeImage)(void*);} gEngfuncs={Print,HostError,FreeImage};
void Mem_Free(void *pointer){frees++;free(pointer);}
void GL_SelectTexture(int unit){(void)unit;}
void pglDisable(int target){(void)target;}
void pglDeleteTextures(int count,unsigned *texture){assert(count==1&&*texture==55);deletes++;}
ACTUAL_METHODS
int main(void){
    msurface_t surface={&gDecalPool[0]};
    gDecalPool[0]=(decal_t){&surface,&gDecalPool[1],malloc(16),5,1};
    gDecalPool[1]=(decal_t){&surface,NULL,NULL,7,0};
    msurface_t wrapped={&gDecalPool[10]};
    gDecalPool[10]=(decal_t){&wrapped,NULL,NULL,5,1};
    strcpy(gl_textures[5].name,"blood");gl_textures[5].texnum=55;
    gl_textures[5].flags=TF_DECAL;gl_textures[5].hashValue=1;
    gl_texturesHashTable[1]=&gl_textures[5];
    glState.currentTextures[0]=55;glState.currentTextureTargets[0]=1;
    glw_state.initialized=1;
    GL_DeleteTexture(&gl_textures[5]);
    assert(surface.pdecals==&gDecalPool[1]&&!gDecalPool[0].psurface&&!gDecalPool[0].polys);
    assert(gDecalPool[1].psurface==&surface&&deletes==1&&frees==1);
    assert(!wrapped.pdecals&&!gDecalPool[10].flags&&!gDecalPool[0].flags);
    assert(!gl_textures[5].texnum&&!gl_texturesHashTable[1]);
    assert(glState.currentTextures[0]==-1&&!glState.currentTextureTargets[0]);
    strcpy(gl_textures[5].name,"unrelated_model");gl_textures[5].texnum=99;
    assert(surface.pdecals->texture==7);
    R_DecalTextureRemoved(-1);R_DecalTextureRemoved(0);R_DecalTextureRemoved(MAX_TEXTURES);
    assert(surface.pdecals==&gDecalPool[1]);
    R_DecalTextureRemoved(7);assert(!surface.pdecals);
}
