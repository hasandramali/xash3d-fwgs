#include <cassert>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <algorithm>
#include <array>
#include <vector>

using byte=unsigned char;
using qboolean=bool;
using rgba_t=byte[4];
#include "platform/unicode.h"
#include "../common/sven_text_api.h"
struct convar_t { float value; const char *def_string; };
#define CVAR_DEFINE_AUTO(name, defaultValue, flags, description) convar_t name={(float)atof(defaultValue),defaultValue}
#define FCVAR_ARCHIVE 1
#define FBitSet(value, flags) ((value)&(flags))
#define Q_strcmp strcmp
#define Q_strchr strchr
#define Q_strlen strlen
#define Q_snprintf snprintf
#define Q_strncpy(destination, source, size) snprintf(destination, size, "%s", source)
#define Q_max(first, second) ((first)>(second)?(first):(second))
#define Q_min(first, second) ((first)<(second)?(first):(second))
#define Q_rint(value) ((int)std::lround(value))
#define bound(low, value, high) std::max(low, std::min(value, high))
#define Mem_Free free
#define Mem_Calloc(pool,size) ((byte *)calloc(1,size))
enum { FONT_DRAW_UTF8=2,FONT_DRAW_FORCECOL=4,FONT_DRAW_NOLF=16,
       FONT_DRAW_RESETCOLORONLF=32,FONT_DRAW_HUD=1,FONT_DRAW_SAYTEXT=128,FONT_DRAW_VGUI=256,FONT_DRAW_NOCOLOR=64,FONT_DRAW_NORENDERMODE=8 };
enum { PF_RGBA_32,IMAGE_HAS_ALPHA,TF_IMAGE,kRenderTransTexture,IMAGE_HAS_COLOR=4,kRenderTransAdd,kRenderTransAlpha };
static convar_t fontRender={2,"2"},hud_fontrender={0,"0"};
struct cl_font_t { bool valid=true; int charHeight=20; byte charWidths[256]={}; convar_t *rendermode=&fontRender; } font;
struct rgbdata_t { int width,height,depth,type,flags; size_t size; byte *buffer; };
static struct { double realtime=1; } host;
static struct { bool accept_utf8=true; } cls;
static rgba_t g_color_table[10]={};
static bool IsColorString(const char *text) { return text[0]=='^' && text[1]>='0' && text[1]<='9'; }
static int ColorIndex(char value) { return value-'0'; }
static void Cvar_RegisterVariable(void *) {}
static void Cvar_DirectSet(convar_t *variable,const char *value) { variable->value=atof(value); }
static int measured,rasterized,uploaded,freed,draws,colors,nextTexture=1;
static int oversizedWidth;
static bool unavailable;
static float lastQuad[8];
static int currentMode=kRenderTransTexture, lastDrawMode=kRenderTransTexture;
static rgba_t currentColor={255,255,255,255},lastDrawColor;
static rgba_t previousDrawColor;
static float previousQuad[8];
static int previousDrawMode;
static int uploadedWidth,uploadedHeight;
static std::vector<byte> uploadedPixels;
static void CL_SetFontColor(cl_font_t *,const byte *);
static void CL_SetFontRendermode(cl_font_t *);
static void SPR_AdjustSize(float *,float *,float *,float *) {}
static void SayText_AdjustSize(float *,float *,float *,float *) {}
static void VGui_AdjustUnicodeQuad(float *,float *,float *,float *) {}
struct {
    struct {
        void GL_FreeTexture(int texture) { assert(texture>0);++freed; }
        int GL_LoadTextureFromBuffer(const char *,rgbdata_t *image,int,bool) {
            assert(image->buffer && image->size==(size_t)image->width*image->height*4);
            assert((image->flags&(IMAGE_HAS_COLOR|IMAGE_HAS_ALPHA))==(IMAGE_HAS_COLOR|IMAGE_HAS_ALPHA));
            assert((image->width&(image->width-1))==0 && (image->height&(image->height-1))==0);
            uploadedWidth=image->width;uploadedHeight=image->height;
            uploadedPixels.assign(image->buffer,image->buffer+image->size);
            ++uploaded;return nextTexture++;
        }
        void GL_SetRenderMode(int mode) { currentMode=mode; }
        void Color4ub(byte red,byte green,byte blue,byte alpha) {
            ++colors;rgba_t values={red,green,blue,alpha};memcpy(currentColor,values,sizeof(values));
        }
        void R_DrawStretchPic(float x,float y,float width,float height,float s1,float t1,float s2,float t2,int texture) {
            assert(texture>0);++draws;
            previousDrawMode=lastDrawMode;
            memcpy(previousDrawColor,lastDrawColor,sizeof(lastDrawColor));
            memcpy(previousQuad,lastQuad,sizeof(lastQuad));
            float values[]={x,y,width,height,s1,t1,s2,t2};memcpy(lastQuad,values,sizeof(values));
            lastDrawMode=currentMode;memcpy(lastDrawColor,currentColor,sizeof(currentColor));
        }
    } dllFuncs;
} ref;
ACTUAL_FONT
qboolean Platform_RenderUTF8Text(const char *text,int height,qboolean rasterize,platform_text_t *output) {
    if(unavailable)return false;
    int count=0;
    for(const byte *cursor=(const byte *)text;*cursor;++cursor)if((*cursor&0xc0)!=0x80)++count;
    output->advance=count*10;
    output->width=oversizedWidth?oversizedWidth:output->advance+2;
    output->height=height;
    if(rasterize) {
        ++rasterized;
        output->pixels=(byte *)calloc(output->width*height,4);
        output->pixels[3]=255;
        if(output->width>1)output->pixels[7]=128;
    } else ++measured;
    return true;
}
ACTUAL_UNICODE
static void checkOutline() {
    platform_text_t image={3,3,11,(byte *)calloc(9,4)};
    image.pixels[(1*3+1)*4+3]=255;
    int paddingX,paddingY;
    CL_OutlineUnicodeImage(&image,&paddingX,&paddingY);
    assert(image.width==5 && image.height==5 && image.advance==11 && paddingX==1 && paddingY==1);
    for(int row=0;row<5;++row)for(int column=0;column<5;++column) {
        const byte *pixel=image.pixels+(row*5+column)*4;
        if(row==2 && column==2) {
            assert(pixel[0]==255 && pixel[1]==255 && pixel[2]==255 && pixel[3]==255);
        } else if(row>=1 && row<=3 && column>=1 && column<=3) {
            assert(pixel[0]==0 && pixel[1]==0 && pixel[2]==0 && pixel[3]==194);
            assert(255-pixel[3]==61);
        } else assert(pixel[3]==0);
    }
    free(image.pixels);
    image={1,1,7,(byte *)calloc(1,4)};image.pixels[3]=128;
    CL_OutlineUnicodeImage(&image,&paddingX,&paddingY);
    const byte *center=image.pixels+(1*3+1)*4;
    assert(center[0]==255 && center[1]==255 && center[2]==255 && center[3]==128);
    assert(image.pixels[0]==0 && image.pixels[3]==97);
    double red=(center[0]/255.0)*(center[3]/255.0)*0.5;
    assert(std::fabs(red-128.0/255.0*0.5)<0.002);
    free(image.pixels);
    image={255,1,255,(byte *)calloc(255,4)};
    for(int column=0;column<255;++column)image.pixels[column*4+3]=column+1;
    CL_OutlineUnicodeImage(&image,&paddingX,&paddingY);
    for(int column=0;column<255;++column) {
        const byte *pixel=image.pixels+(image.width+column+1)*4;
        assert(pixel[0]==255 && pixel[1]==255 && pixel[2]==255 && pixel[3]==column+1);
    }
    free(image.pixels);
    image={UNICODE_TEXT_MAX_WIDTH,1,4096,(byte *)calloc(UNICODE_TEXT_MAX_WIDTH,4)};
    image.pixels[(UNICODE_TEXT_MAX_WIDTH-1)*4+3]=255;
    CL_OutlineUnicodeImage(&image,&paddingX,&paddingY);
    assert(image.width==UNICODE_TEXT_MAX_WIDTH && image.height==3 && paddingX==0 && paddingY==1);
    assert(image.pixels[(2*UNICODE_TEXT_MAX_WIDTH-1)*4+3]==255);
    assert(image.pixels[(2*UNICODE_TEXT_MAX_WIDTH-2)*4+3]==194);
    free(image.pixels);
}
static std::array<double,3> blendLastDraw(const byte *pixel,const std::array<double,3> &background) {
    std::array<double,3> result;
    double alpha=pixel[3]/255.0*lastDrawColor[3]/255.0;
    for(size_t channel=0;channel<result.size();++channel) {
        double source=pixel[channel]/255.0*lastDrawColor[channel]/255.0*alpha;
        result[channel]=std::min(1.0,source+background[channel]*(lastDrawMode==kRenderTransAdd?1.0:1.0-alpha));
    }
    return result;
}
static void checkFontBlending(const sven_text_api_t *api) {
    rgba_t fadedRed={128,0,0,255},clearRed={0,0,0,255},softRed={128,0,0,64};
    const byte foreground[4]={255,255,255,255},border[4]={0,0,0,194};
    const std::array<double,3> background={0.2,0.4,0.6};
    int before=draws;
    assert(api->text("R",0,0,20,fadedRed,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(draws==before+2 && previousDrawMode==kRenderTransTexture);
    assert(previousDrawColor[0]==0 && previousDrawColor[1]==0 && previousDrawColor[2]==0 && previousDrawColor[3]==128);
    assert(uploadedWidth==16 && uploadedHeight==64);
    assert(uploadedPixels[(32*16)*4+3]==194);
    assert(uploadedPixels[(33*16+1)*4+3]==0 && uploadedPixels[(33*16+2)*4+3]==0);
    assert(uploadedPixels[(1*16+1)*4]==255 && uploadedPixels[(1*16+1)*4+3]==255);
    assert(uploadedPixels[(1*16+2)*4]==255 && uploadedPixels[(1*16+2)*4+3]==160);
    assert(previousQuad[5]==lastQuad[5]+0.5f && previousQuad[7]==lastQuad[7]+0.5f);
    assert(lastDrawMode==kRenderTransAdd && !memcmp(lastDrawColor,fadedRed,sizeof(fadedRed)));
    auto blended=blendLastDraw(foreground,background);
    assert(std::fabs(blended[0]-(background[0]+128.0/255))<0.00001);
    assert(blended[1]==background[1] && blended[2]==background[2]);
    assert(blendLastDraw(border,background)==background);
    const std::array<std::array<byte,3>,4> tints={{{255,0,0},{0,255,0},{0,0,255},{255,192,64}}};
    for(const auto &tint:tints)for(int fade:{0,64,128,255}) {
        rgba_t faded={(byte)(tint[0]*fade/255),(byte)(tint[1]*fade/255),(byte)(tint[2]*fade/255),255};
        before=draws;
        assert(api->text("R",0,0,20,faded,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
        assert(draws==before+(fade?2:1));
        if(fade)assert(previousDrawMode==kRenderTransTexture && previousDrawColor[3]==fade);
        assert(lastDrawMode==kRenderTransAdd);
        auto actual=blendLastDraw(foreground,background);
        for(size_t channel=0;channel<actual.size();++channel)
            assert(std::fabs(actual[channel]-std::min(1.0,background[channel]+faded[channel]/255.0))<0.00001);
    }
    assert(api->text("R",0,0,20,clearRed,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(blendLastDraw(foreground,background)==background);
    rgba_t white={255,255,255,255};
    before=draws;
    assert(api->text("R",0,0,20,white,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(draws==before+2 && previousDrawColor[3]==255);
    double whiteBackgroundAfterOutline=1.0-border[3]/255.0*previousDrawColor[3]/255.0;
    assert(std::fabs(whiteBackgroundAfterOutline-61.0/255.0)<0.00001);
    int clipped[]={0,0,6,10};
    assert(api->text("R",0,0,20,white,clipped,SVEN_TEXT_HUD,nullptr,nullptr));
    for(int index=0;index<4;++index)assert(previousQuad[index]==lastQuad[index]);
    assert(previousQuad[4]==lastQuad[4] && previousQuad[6]==lastQuad[6]);
    assert(previousQuad[5]==lastQuad[5]+0.5f && previousQuad[7]==lastQuad[7]+0.5f);
    int uploadsBefore=uploaded;
    assert(api->text("R",0,0,20,white,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(uploaded==uploadsBefore);
    assert(api->text("R",0,0,20,softRed,nullptr,SVEN_TEXT_VGUI,nullptr,nullptr));
    assert(lastDrawMode==kRenderTransTexture && !memcmp(lastDrawColor,softRed,sizeof(softRed)));
    blended=blendLastDraw(foreground,background);
    assert(std::fabs(blended[1]-background[1]*(1-64.0/255))<0.00001);
    g_color_table[1][0]=255;g_color_table[1][3]=255;
    assert(api->text("^1R",0,0,20,softRed,nullptr,SVEN_TEXT_VGUI,nullptr,nullptr));
    assert(lastDrawColor[0]==255 && lastDrawColor[1]==0 && lastDrawColor[2]==0 && lastDrawColor[3]==64);
    assert(CL_UnicodeText(&font,"^1R",0,0,softRed,FONT_DRAW_UTF8|FONT_DRAW_FORCECOL,true,nullptr,nullptr));
    assert(!memcmp(lastDrawColor,softRed,sizeof(softRed)));
    hud_fontrender.value=2;
    assert(api->text("R",0,0,20,fadedRed,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(lastDrawMode==kRenderTransTexture);hud_fontrender.value=0;
    font.charWidths['R']=12;fontRender.value=0;
    assert(CL_UnicodeCharacter(&font,0,0,'R',fadedRed,0));
    assert(lastDrawMode==kRenderTransAdd);
    CL_SetFontColor(&font,softRed);
    before=draws;
    assert(CL_UnicodeCharacter(&font,0,0,'R',nullptr,FONT_DRAW_NOCOLOR|FONT_DRAW_NORENDERMODE));
    assert(draws==before+2 && previousDrawColor[3]==32 && !memcmp(lastDrawColor,softRed,sizeof(softRed)));
    assert(currentMode==kRenderTransAdd && !memcmp(currentColor,softRed,sizeof(softRed)));
    fontRender.value=1;
    assert(CL_UnicodeCharacter(&font,0,0,'R',fadedRed,0));
    assert(lastDrawMode==kRenderTransAlpha);
    fontRender.value=2;currentMode=kRenderTransAdd;
    int colorsBefore=colors;
    assert(CL_UnicodeCharacter(&font,0,0,'R',nullptr,FONT_DRAW_NOCOLOR|FONT_DRAW_NORENDERMODE));
    assert(lastDrawMode==kRenderTransAdd && colors==colorsBefore);
    CL_SetFontColor(&font,white);
}
static void checkHudBrightness(const sven_text_api_t *api) {
    CL_UnicodeClear();
    rgba_t red={255,0,0,255},blue={0,0,255,255},softBlue={0,0,255,64},clearBlue={0,0,255,0};
    assert(api->text("B",0,0,20,red,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    const byte *edge=uploadedPixels.data()+(uploadedWidth+2)*4;
    assert(edge[0]==255 && edge[1]==255 && edge[2]==255 && edge[3]==160);
    assert(uploadedPixels[(uploadedWidth+1)*4+3]==255);
    assert(uploadedPixels[3]==194);
    const std::array<double,3> dark={0,0,0};
    auto blended=blendLastDraw(edge,dark);
    assert(blended[0]>128.0/255 && blended[1]==0 && blended[2]==0);
    int before=uploaded;
    assert(api->text("B",0,0,20,blue,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(uploaded==before);
    blended=blendLastDraw(edge,dark);
    assert(blended[0]==0 && blended[1]==0 && blended[2]>128.0/255);
    assert(api->text("B",0,0,20,softBlue,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(lastDrawColor[3]==64 && previousDrawColor[3]==64);
    blended=blendLastDraw(edge,dark);
    assert(std::fabs(blended[2]-160.0/255*64.0/255)<0.00001);
    int drawsBefore=draws;
    assert(api->text("B",0,0,20,clearBlue,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(draws==drawsBefore+1 && lastDrawColor[3]==0);
    assert(blendLastDraw(edge,dark)==dark);
    fontRender.value=0;
    assert(CL_UnicodeText(&font,"B",0,0,red,FONT_DRAW_UTF8,true,nullptr,nullptr));
    assert(uploadedPixels[(uploadedWidth+2)*4+3]==128);
    assert(api->text("B",0,0,20,red,nullptr,SVEN_TEXT_VGUI,nullptr,nullptr));
    assert(uploadedPixels[(uploadedWidth+2)*4+3]==128);
    font.charWidths['H']=12;
    assert(CL_UnicodeCharacter(&font,0,0,'H',red,FONT_DRAW_HUD));
    assert(uploadedPixels[(uploadedWidth+2)*4+3]==160);
    fontRender.value=2;
    hud_fontrender.value=2;
    assert(api->text("B",0,0,20,red,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(lastDrawMode==kRenderTransTexture && uploadedPixels[(uploadedWidth+2)*4+3]==160);
    hud_fontrender.value=0;
    con_devicefont.value=0;
    assert(api->text(u8"ş",0,0,20,red,nullptr,SVEN_TEXT_HUD,nullptr,nullptr));
    assert(uploadedPixels[(uploadedWidth+2)*4+3]==128);
    con_devicefont.value=1;
}
static void checkAdditiveBudget() {
    CL_UnicodeClear();
    rgba_t white={255,255,255,255};
    fontRender.value=0;font.charHeight=30;
    assert(CL_UnicodeText(&font,u8"ş",0,0,white,FONT_DRAW_UTF8,true,nullptr,nullptr));
    assert(uploadedHeight==128 && lastQuad[7]==32.0f/128);
    for(int row=32;row<64;++row)for(int column=0;column<uploadedWidth;++column)
        assert(uploadedPixels[(row*uploadedWidth+column)*4+3]==0);
    font.charHeight=128;oversizedWidth=2049;
    int before=draws;
    assert(CL_UnicodeText(&font,u8"ş",0,0,white,FONT_DRAW_UTF8,true,nullptr,nullptr));
    assert(draws==before+1 && unicodeBytes==UNICODE_CACHE_BUDGET);
    oversizedWidth=1000;
    for(int index=0;index<10;++index) {
        ++host.realtime;std::string value=u8"ş"+std::to_string(index);
        before=draws;
        assert(CL_UnicodeText(&font,value.c_str(),0,0,white,FONT_DRAW_UTF8,true,nullptr,nullptr));
        assert(draws==before+2 && unicodeBytes<=UNICODE_CACHE_BUDGET);
    }
    CL_UnicodeClear();assert(unicodeBytes==0 && freed==uploaded);
    fontRender.value=2;font.charHeight=20;oversizedWidth=0;
}
int main() {
    checkOutline();
    checkAdditiveBudget();
    measured=rasterized=uploaded=freed=draws=0;
    font.charWidths['0']=10;
    assert(CL_UnicodeString(u8"öçüğşı İĞŞ Русский العربية é 🚀"));
    for(const char *invalid:{"\xc0\xaf","\xe0\x80\xaf","\xed\xa0\x80","\xf4\x90\x80\x80","\xe2\x82","\xff","\x80","\xcf\xf0\xe8"})
        assert(!CL_UnicodeString(invalid));
    int width=0,height=0;
    assert(!CL_UnicodeText(&font,"ASCII",0,0,nullptr,FONT_DRAW_UTF8,false,&width,&height));
    assert(measured==0);
    assert(CL_UnicodeText(&font,u8"öçüğşı",0,0,nullptr,FONT_DRAW_UTF8,false,&width,&height));
    assert(width==60 && height==20 && measured==1 && uploaded==0);
    rgba_t color={255,255,255,255};
    assert(CL_UnicodeText(&font,u8"öçüğşı",0,0,color,FONT_DRAW_UTF8,true,&width,&height));
    assert(width==60 && uploaded==1 && draws==1 && rasterized==1);
    assert(lastQuad[0]==-1 && lastQuad[1]==-1 && lastQuad[2]==64 && lastQuad[3]==22);
    assert(lastDrawMode==kRenderTransTexture && !memcmp(lastDrawColor,color,sizeof(color)));
    assert(uploadedWidth==64 && uploadedHeight==32 && lastQuad[6]==1 && lastQuad[7]==22.0f/32);
    assert(uploadedPixels[(1*64+1)*4]==255 && uploadedPixels[(1*64+1)*4+3]==255);
    assert(uploadedPixels[(1*64+2)*4]==255 && uploadedPixels[(1*64+2)*4+3]==128);
    for(size_t index=22*64*4;index<uploadedPixels.size();++index)assert(uploadedPixels[index]==0);
    for(int frame=0;frame<100;++frame) {
        ++host.realtime;assert(CL_UnicodeText(&font,u8"öçüğşı",0,0,color,FONT_DRAW_UTF8,true,&width,&height));
    }
    assert(uploaded==1 && rasterized==1);
    assert(CL_UnicodeText(&font,u8"^1Русский\nالعربية",0,0,color,FONT_DRAW_UTF8,false,&width,&height));
    assert(width==70 && height==40);
    cls.accept_utf8=false;assert(!CL_UnicodeText(&font,u8"ş",0,0,color,FONT_DRAW_UTF8,true,&width,&height));cls.accept_utf8=true;
    con_unicode.value=0;assert(!CL_UnicodeText(&font,u8"ş",0,0,color,FONT_DRAW_UTF8,true,&width,&height));con_unicode.value=1;
    CL_UnicodeClear();assert(unicodeBytes==0 && freed==uploaded);
    oversizedWidth=2049;font.charHeight=128;
    for(int index=0;index<100;++index) {
        ++host.realtime;std::string value=u8"ş"+std::to_string(index);
        assert(CL_UnicodeText(&font,value.c_str(),0,0,color,FONT_DRAW_UTF8,true,&width,&height));
        assert(unicodeBytes<=UNICODE_CACHE_BUDGET);
    }
    assert(freed>90);CL_UnicodeClear();assert(unicodeBytes==0 && freed==uploaded);
    oversizedWidth=0;font.charHeight=20;
    const sven_text_api_t *api=(const sven_text_api_t *)CL_GetUnicodeAPI();
    assert(api->size==sizeof(*api) && api->version==1);
    assert(!api->text("Hello",0,0,20,color,nullptr,SVEN_TEXT_MEASURE,&width,&height));
    con_devicefont.value=1;
    checkFontBlending(api);
    checkHudBrightness(api);
	font.charWidths['A']=12;
	int colorsBefore=colors;
	assert(CL_UnicodeCharacter(&font,0,0,'A',nullptr,FONT_DRAW_NOCOLOR));
	assert(colors==colorsBefore && lastQuad[0]==-1 && lastQuad[1]==-1 && lastQuad[2]==14 && lastQuad[3]==22);
	assert(lastQuad[6]==14.0f/16 && lastQuad[7]==22.0f/32);
	assert(!CL_UnicodeCharacter(&font,0,0,128,color,0));
    assert(api->text("Hello",0,0,20,color,nullptr,SVEN_TEXT_MEASURE,&width,&height));
    assert(width==50 && height==20);
    assert(api->text("A\nB",0,0,20,color,nullptr,SVEN_TEXT_MEASURE,&width,&height));
    assert(width==10 && height==20);
    assert(!api->text("A\nB",0,0,20,color,nullptr,SVEN_TEXT_VGUI,&width,&height));
    int clip[]={10,5,30,15};
    assert(api->text("Hello",0,0,20,color,clip,SVEN_TEXT_VGUI,&width,&height));
    assert(lastQuad[0]==10 && lastQuad[1]==5 && lastQuad[2]==20 && lastQuad[3]==10);
    assert(lastQuad[4]>0 && lastQuad[5]>0 && lastQuad[6]<1 && lastQuad[7]<1);
    int before=draws;int hidden[]={100,100,200,200};
    assert(api->text("Hello",0,0,20,color,hidden,SVEN_TEXT_HUD,&width,&height));
    assert(draws==before);
    assert(!api->text("Hello",0,0,129,color,nullptr,SVEN_TEXT_HUD,&width,&height));
    assert(!api->text("Hello",0,0,20,color,nullptr,77,&width,&height));
    int uploadedBefore=uploaded;
    for(int index=0;index<300;++index) {
        std::string prefix="measure "+std::to_string(index);
        assert(api->text(prefix.c_str(),0,0,20,color,nullptr,SVEN_TEXT_MEASURE,&width,&height));
    }
    assert(api->text("Hello",0,0,20,color,nullptr,SVEN_TEXT_HUD,&width,&height));
    assert(uploadedBefore==uploaded);
    setenv("XASH3D_DEVICE_FONT","0",1);CL_UnicodeInit();assert(!CL_UseDeviceFont());
    setenv("XASH3D_DEVICE_FONT","1",1);CL_UnicodeInit();assert(CL_UseDeviceFont());
    unsetenv("XASH3D_DEVICE_FONT");CL_UnicodeInit();con_devicefont.value=0;
    CL_UnicodeClear();assert(unicodeBytes==0 && freed==uploaded);
    unavailable=true;
    assert(!CL_UnicodeText(&font,u8"العربية",0,0,color,FONT_DRAW_UTF8,true,&width,&height));
}
