#include <cassert>
#include <cstring>
#include <cstdio>
#include <algorithm>
#include <string>
#define Q_max(a,b) std::max(a,b)
static size_t testCopy(char *destination,const char *source,size_t capacity) {
    size_t length=strlen(source);
    if(capacity) { size_t copied=std::min(length,capacity-1);memcpy(destination,source,copied);destination[copied]=0; }
    return length;
}
#define strlcpy testCopy
#include "sven_text_api.h"
static bool nativeEnabled=false;
static int paints,legacyPaints,lastX,lastY;
static unsigned char lastAlpha;
static std::string lastText;
static bool SvenNativeText(const char *text,int x,int y,int height,const unsigned char *color,
    const int *clip,int mode,int *width,int *tall) {
    if(!nativeEnabled)return false;
    int glyphs=0;
    for(const unsigned char *cursor=(const unsigned char *)text;*cursor;++cursor)if((*cursor&0xc0)!=0x80)++glyphs;
    if(width)*width=glyphs*10;if(tall)*tall=height;
    if(mode==SVEN_TEXT_VGUI) {
        assert(clip && clip[0]==100 && clip[1]==200 && clip[2]==150 && clip[3]==220);
        ++paints;lastX=x;lastY=y;lastAlpha=color[3];lastText=text;
    }
    return true;
}
struct Font { int getTall() { return 20; } } font;
struct Color { int value[4]={12,34,56,100};int operator[](int index) { return value[index]; } };
struct Panel {
    void localToScreen(int &x,int &y) { x+=100;y+=200; }
    void getClipRect(int &left,int &top,int &right,int &bottom) { left=100;top=200;right=150;bottom=220; }
};
struct TextImage {
    std::string legacy;
    TextImage(const char *text):legacy(text) {}
    virtual ~TextImage() {}
    virtual void setText(int capacity,const char *text) { assert(capacity>(int)strlen(text));legacy=text; }
    virtual void setText(const char *text) { setText(strlen(text)+1,text); }
    virtual void getTextSize(int &width,int &tall) { width=legacy.size()*8;tall=20; }
    Font *getFont() { return &font; }
    void getPos(int &x,int &y) { x=4;y=6; }
    void getColor(Color &) {}
    void doPaint(Panel *panel) { paint(panel); }
protected:
    virtual void paint(Panel *) { ++legacyPaints; }
};
ACTUAL_SCORE_TEXT
int main() {
    CScoreTextImage image;
    int width,tall;Panel panel;
    image.setText("Regular name");image.getTextSize(width,tall);
    assert(image.legacy=="Regular name" && width==96);
    image.doPaint(&panel);assert(legacyPaints==1);
    nativeEnabled=true;
    image.setText(u8"İğüş Привет العربية");image.getTextSize(width,tall);
    assert(width==190 && tall==20);
    image.doPaint(&panel);
    assert(paints==1 && lastText==u8"İğüş Привет العربية");
    assert(lastX==104 && lastY==206 && lastAlpha==155);
    image.setText(0,"A");assert(image.legacy=="A");
    image.setText(std::string(4096,'x').c_str());assert(image.legacy.size()==511);
}
