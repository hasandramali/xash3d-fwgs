#include <assert.h>
#include <stdio.h>
#include <string.h>
#include <strings.h>
#include <stdarg.h>
#include <stdbool.h>
#define GAME_EXPORT
#define MAX_DECALS 16
#define S_ERROR ""
#define S_GREEN ""
#define S_RED ""
#define S_YELLOW ""
#define TF_DECAL 8
#define IL_LOAD_DECAL 1
#define PARM_TEX_WIDTH 1
#define PARM_TEX_HEIGHT 2
#define REF_GET_PARM(parameter,index) 32
#define Q_stricmp strcasecmp
#define Q_snprintf snprintf
typedef int qboolean;
typedef unsigned char byte;
typedef char string[256];
typedef struct {unsigned width,height;} mip_t;
struct {char draw_decals[MAX_DECALS][64];} host;
struct {int decal_index[MAX_DECALS];} cl;
struct {float value;} cl_decal_debug,host_allow_materials;
char textureNames[64][256];
int materials=0,loads=0,fail=0,shoots=0;
int Mod_AllowMaterials(void){return materials;}
int COM_StringEmptyOrNULL(const char *name){return !name||!name[0];}
void Image_SetForceFlags(int flags){assert(flags==1);}
void Image_ClearForceFlags(void){}
void Mem_Free(void *buffer){(void)buffer;}
void Print(const char *format,...){(void)format;}
#define Con_Printf Print
#define Con_Reportf Print
const char *TextureName(unsigned index){return index<64?textureNames[index]:NULL;}
int LoadTexture(const char *name,const byte *buffer,size_t size,int flags){
    (void)buffer;(void)size;assert(flags==TF_DECAL);loads++;
    if(fail)return 0;
    snprintf(textureNames[18],sizeof(textureNames[18]),"%s",name);return 18;
}
int FileExists(const char *name,int direct){(void)name;(void)direct;return materials;}
byte *LoadFile(const char *name,void *length,int direct){(void)name;(void)length;(void)direct;return NULL;}
struct {int (*FileExists)(const char*,int);byte *(*LoadFile)(const char*,void*,int);} g_fsapi={FileExists,LoadFile};
void Override(int texture,unsigned width,unsigned height){(void)texture;(void)width;(void)height;}
void Shoot(int texture,int entity,int model,float *position,int flags,float scale){
    (void)entity;(void)model;(void)position;(void)flags;(void)scale;assert(texture>0);shoots++;
}
struct {struct {
    const char *(*GL_TextureName)(unsigned);
    int (*GL_LoadTexture)(const char*,const byte*,size_t,int);
    void (*R_OverrideTextureSourceSize)(int,unsigned,unsigned);
    void (*R_DecalShoot)(int,int,int,float*,int,float);
} dllFuncs;} ref={{TextureName,LoadTexture,Override,Shoot}};
ACTUAL_METHODS
int main(void){
    assert(!CL_DecalIndex(-1)&&!CL_DecalIndex(MAX_DECALS)&&!CL_DecalIndex(5)&&!loads);
    strcpy(host.draw_decals[1],"blood1");strcpy(textureNames[8],"blood1");cl.decal_index[1]=8;
    assert(CL_DecalIndex(1)==8&&!loads);
    textureNames[8][0]=0;assert(CL_DecalIndex(1)==18&&loads==1);
    strcpy(textureNames[18],"unrelated");assert(CL_DecalIndex(1)==18&&loads==2);
    materials=1;cl.decal_index[1]=9;strcpy(textureNames[9],"materials/decals/blood1.tga");
    assert(CL_DecalIndex(1)==9&&loads==2);
    strcpy(textureNames[9],"default_checkerboard");assert(CL_DecalIndex(1)==18&&loads==3);
    assert(!strcmp(textureNames[18],"materials/decals/blood1.tga"));
    assert(CL_DecalIndex(1)==18&&loads==3);
    cl.decal_index[1]=0;fail=1;assert(!CL_DecalIndex(1));
    CL_FireCustomDecal(0,0,0,NULL,0,1);CL_FireCustomDecal(-1,0,0,NULL,0,1);assert(!shoots);
    CL_FireCustomDecal(18,0,0,NULL,0,1);assert(shoots==1);
}
