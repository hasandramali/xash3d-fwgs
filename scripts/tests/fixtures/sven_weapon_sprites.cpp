#include <cassert>
#include <cstdio>
#include <cstring>
#include <strings.h>
#include <string>
#include <map>
#include <vector>
#include <sstream>
#include <algorithm>
#define DLLEXPORT
#define TRUE 1
#define FALSE 0
#define Q_max(first, second) std::max(first, second)
#define stricmp strcasecmp
#define strlcpy(destination, source, size) snprintf(destination, size, "%s", source)
#define strlcat appendString
static void appendString(char *destination, const char *source, size_t size) {
    size_t used=strlen(destination);
    if(used<size)snprintf(destination+used,size-used,"%s",source);
}
using HSPRITE=int;
using AMMO=int;
using qboolean=int;
struct wrect_t { int left,right,top,bottom; };
#include "ammo.h"
enum { MAX_AMMO_TYPES=256, MAX_WEAPON_SLOTS=10, SPR_ADDITIVE=1 };
struct weapon_data_t { int m_iId,m_iClip; };
struct client_sprite_t { char szName[64],szSprite[64]; int iRes; wrect_t rc; };
ACTUAL_RESOURCE
WeaponsResource gWR;
WEAPON *gpActiveSel,*gpLastSel;
int g_bSvenLocalWeapons;
static bool LocalWeaponsEnabled() { return true; }
ACTUAL_SLOTS
struct CHudAmmo {
    enum { MAX_NEW_PICKUPS=4 };
    int m_iNewPickupIds[MAX_NEW_PICKUPS]={};
    int m_HUD_selection=0;
    float m_fMenuCloseAt=0;
    int resets=0;
    void Reset() { ++resets;gWR.Reset(); }
    bool IsNewPickupWeapon(int) { return false; }
    bool IsNewPickupSlot(int) { return false; }
    void CloseWeaponMenu(bool) { gpActiveSel=nullptr; }
    int MsgFunc_WeaponList(const char *,int,void *);
    int MsgFunc_CustWeapon(const char *,int,void *);
    int MsgFunc_WeaponSpr(const char *,int,void *);
    int DrawWList(float);
};
struct Draw { int x,y,width,height; std::string name; };
static std::vector<Draw> pictures,labels;
static struct {
    CHudAmmo m_Ammo;
    struct { int iCharHeight=20; } m_scrinfo;
    int DrawHudStringLen(const char *text) { return strlen(text)*8; }
    int DrawString(int xpos,int ypos,int end,const char *text,int,int,int) {
        labels.push_back({xpos,ypos,end-xpos,m_scrinfo.iCharHeight,text});return end;
    }
    int DrawSprite(int xpos,int ypos,int sprite,wrect_t *rect,int,int,int,int,int) {
        if(sprite)pictures.push_back({xpos,ypos,rect->right-rect->left,rect->bottom-rect->top,std::to_string(sprite)});
        return xpos+rect->right-rect->left;
    }
    int GetSpriteIndex(const char *) { return 0; }
    int GetSprite(int) { return 1; }
    wrect_t &GetSpriteRect(int) { static wrect_t rect={0,20,0,20};return rect; }
} gHUD;
static struct { int iHistoryGap=0; } gHR;
static struct {
    float GetClientTime() { return 10; }
    float pfnGetCvarFloat(const char *) { return 0; }
    void Con_Printf(const char *,...) {}
} gEngfuncs;
int giBucketWidth=20,giBucketHeight=20,giABWidth=10,giABHeight=2;
#define RGB_BLUEISH 1
#define RGB_GREENISH 2
#define RGB_REDISH 3
#define UnpackRGB(red,green,blue,color) do { red=green=blue=255; } while(0)
static void ScaleColors(int &,int &,int &,int) {}
static void DrawAmmoBar(WEAPON *,int,int,int,int) {}
static void FillRGBA(int,int,int,int,int,int,int,int) {}
static std::map<std::string,std::string> files;
static std::map<std::string,int> textures;
static std::map<std::string,std::vector<client_sprite_t>> lists;
static int nextTexture=2;
static int SPR_Load(const char *path) {
    auto found=textures.find(path);return found==textures.end()?0:found->second;
}
static client_sprite_t *SPR_GetList(const char *path,int *count) {
    auto found=files.find(path);*count=0;
    if(found==files.end())return nullptr;
    std::istringstream input(found->second);
    std::string line,clean;
    while(std::getline(input,line))clean+=line.substr(0,line.find("//"))+"\n";
    std::istringstream rows(clean);
    int declared;rows>>declared;
    auto &list=lists[path];list.clear();
    for(int index=0;index<declared;++index) {
        client_sprite_t record={};std::string name,sprite;int width,height;
        if(!(rows>>name>>record.iRes>>sprite>>record.rc.left>>record.rc.top>>width>>height))break;
        strlcpy(record.szName,name.c_str(),sizeof(record.szName));
        strlcpy(record.szSprite,sprite.c_str(),sizeof(record.szSprite));
        record.rc.right=record.rc.left+width;record.rc.bottom=record.rc.top+height;
        list.push_back(record);
    }
    *count=list.size();return list.empty()?nullptr:list.data();
}
static const unsigned char *readData;
static int readSize,readOffset;
static void beginRead(void *data,int size) { readData=(unsigned char *)data;readSize=size;readOffset=0; }
static int readInteger(int size) {
    assert(readOffset+size<=readSize);unsigned value=0;
    for(int offset=0;offset<size;++offset)value|=(unsigned)readData[readOffset++]<<(8*offset);
    return (int)value;
}
static const char *readString() {
    int start=readOffset;while(readOffset<readSize && readData[readOffset])++readOffset;
    assert(readOffset<readSize);++readOffset;return (const char *)readData+start;
}
#define BEGIN_READ(data,size) beginRead(data,size)
#define READ_CHAR() ((signed char)readInteger(1))
#define READ_BYTE() readInteger(1)
#define READ_SHORT() readInteger(2)
#define READ_LONG() readInteger(4)
#define READ_STRING() readString()
ACTUAL_TABLES
ACTUAL_METHODS
static void integer(std::vector<unsigned char> &data,unsigned value,int size) {
    for(int offset=0;offset<size;++offset)data.push_back(value>>(offset*8));
}
static void string(std::vector<unsigned char> &data,const char *text) { data.insert(data.end(),text,text+strlen(text)+1); }
static void directory(int id,const char *name) {
    std::vector<unsigned char> data;integer(data,id,2);string(data,name);
    assert(gHUD.m_Ammo.MsgFunc_CustWeapon("CustWeapon",data.size(),data.data()));
}
static void registerWeapon(int id,const char *name,const char *dir,bool directoryFirst) {
    if(directoryFirst)directory(id,dir);
    std::vector<unsigned char> data;string(data,name);
    integer(data,1,1);integer(data,200,4);integer(data,255,1);integer(data,-1,4);
    integer(data,2,1);integer(data,id%26,1);integer(data,id,2);integer(data,1,1);
    assert(gHUD.m_Ammo.MsgFunc_WeaponList("WeaponList",data.size(),data.data()));
    if(!directoryFirst)directory(id,dir);
}
int main() {
    for(const char *name:{"640hud7","crosshairs","ofch1"})textures[std::string("sprites/")+name+".spr"]=nextTexture++;
    textures["sprites/Shared/icon.spr"]=nextTexture++;
    files["sprites/old/weapon_previous.txt"]="2\nweapon 640 Shared/icon 0 0 170 45\nweapon_s 640 Shared/icon 0 46 170 45\n";
    files["sprites/testpack/weapon_alpha.txt"]=files["sprites/old/weapon_previous.txt"];
    files["sprites/testpack/weapon_beta.txt"]=files["sprites/old/weapon_previous.txt"];
    registerWeapon(41,"weapon_previous","old",true);
    assert(gWR.GetWeapon(41)->hActive);
    gpActiveSel=gpLastSel=gWR.GetWeapon(41);gWR.PickupWeapon(gpActiveSel);
    HUD_ResetWeaponResources();
    assert(!gpActiveSel && !gpLastSel && !gWR.GetWeapon(41)->iId);
    assert(!s_szCustSprDir[41][0] && !s_szWeaponSpr[41][0] && !s_bWeaponSpritesLoaded[41]);
    registerWeapon(41,"weapon_alpha","testpack",true);
    registerWeapon(42,"weapon_beta","testpack",false);
    assert(!strcmp(gWR.GetWeapon(41)->szSpriteRecord,"weapon_alpha"));
    assert(gWR.GetWeapon(41)->hActive && gWR.GetWeapon(42)->hActive);
    weapon_data_t owned[MAX_HUD_WEAPONS]={};owned[41]={41,10};owned[42]={42,10};
    HUD_SvenWeaponData(owned,MAX_HUD_WEAPONS);
    assert(gWR.GetWeapon(41)->iGridPos>=0 && gWR.GetWeapon(42)->iGridPos>=0);
    gHUD.m_Ammo.Reset();
    assert(gWR.GetWeapon(41)->hActive && !strcmp(s_szCustSprDir[41],"testpack"));
    HUD_SvenWeaponData(owned,MAX_HUD_WEAPONS);
    std::string saved=files["sprites/testpack/weapon_alpha.txt"];
    files.erase("sprites/testpack/weapon_alpha.txt");files.erase("sprites/testpack/weapon_beta.txt");
    gWR.LoadWeaponSprites(gWR.GetWeapon(41));gWR.LoadWeaponSprites(gWR.GetWeapon(42));
    assert(!s_bWeaponSpritesLoaded[41] && !gWR.GetWeapon(41)->hActive);
    gpActiveSel=gWR.GetWeapon(41);pictures.clear();labels.clear();
    assert(gHUD.m_Ammo.DrawWList(10));
    assert(labels.size()==2 && labels[1].y>=labels[0].y+20+5);
    for(const auto &picture:pictures)if(picture.y==10 && picture.x>labels[0].x)
        assert(picture.x>=labels[0].x+labels[0].width+5);
    files["sprites/testpack/weapon_alpha.txt"]=saved;
    gWR.LoadWeaponSprites(gWR.GetWeapon(41));
    assert(s_bWeaponSpritesLoaded[41] && gWR.GetWeapon(41)->hActive);
    files["sprites/testpack/weapon_alpha.txt"]="2\nweapon 640 Shared/icon 0 0 170 45\nweapon_s 640 Shared/later 0 46 170 45\n";
    gWR.LoadWeaponSprites(gWR.GetWeapon(41));
    assert(gWR.GetWeapon(41)->hActive==gWR.GetWeapon(41)->hInactive && !s_bWeaponSpritesLoaded[41]);
    textures["sprites/Shared/later.spr"]=nextTexture++;
    gWR.LoadWeaponSprites(gWR.GetWeapon(41));
    assert(gWR.GetWeapon(41)->hActive!=gWR.GetWeapon(41)->hInactive && s_bWeaponSpritesLoaded[41]);
    int width,height;WeaponMenuDimensions(gWR.GetWeapon(41),&width,&height);
    assert(width>=170 && height>=45);
    HUD_ResetWeaponResources();
    SUPPLIED_ASSETS
}
