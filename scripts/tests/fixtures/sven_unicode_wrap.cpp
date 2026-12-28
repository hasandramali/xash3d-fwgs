#include <cassert>
#include <cstring>
#include <string>

#define MAX_LINES 5
#define MAX_CHARS_PER_LINE 256
#define MAX_LINE_WIDTH (ScreenWidth-40)
#define LINE_START 10
static int ScreenWidth=120,line_height;
static char g_szLineBuffer[MAX_LINES+1][MAX_CHARS_PER_LINE];
static float *g_pflNameColors[MAX_LINES+1];
static int g_iNameLengths[MAX_LINES+1];
static void ConsolePrint(const char *) {}
struct CHudSayText { void EnsureTextFitsInOneLineAndWrapIfHaveTo(int); } hud;
static int SayTextCharBytes(const char *);
struct {
    void pfnDrawConsoleStringLen(const char *text,int *width,int *height) {
        *width=0;*height=16;
        while(*text) {
            int count=SayTextCharBytes(text);
            if((unsigned char)*text>=0x80)assert(count>1);
            text+=count;*width+=10;
        }
    }
} gEngfuncs;
ACTUAL_WRAP
static void Validate() {
    for(const auto &line:g_szLineBuffer) {
        const char *cursor=line;
        while(*cursor) {
            int bytes=SayTextCharBytes(cursor);
            if((unsigned char)*cursor>=0x80)assert(bytes>1);
            cursor+=bytes;
        }
    }
}
int main() {
    for(const char *text:{u8"öçüğşı İĞŞ",u8"Привет мир",u8"العربية مرحبا",u8"🚀🚀🚀🚀🚀🚀🚀🚀🚀🚀"}) {
        for(int capacity=1;capacity<24;++capacity) {
            char buffer[32];memset(buffer,0x55,sizeof(buffer));SayTextCopy(buffer,text,capacity);
            assert(buffer[capacity]==0x55);
            for(const char *cursor=buffer;*cursor;cursor+=SayTextCharBytes(cursor))
                if((unsigned char)*cursor>=0x80)assert(SayTextCharBytes(cursor)>1);
        }
        memset(g_szLineBuffer,0,sizeof(g_szLineBuffer));SayTextCopy(g_szLineBuffer[0],text,256);
        hud.EnsureTextFitsInOneLineAndWrapIfHaveTo(0);Validate();
        for(int line=1;line<MAX_LINES;++line)SayTextCopy(g_szLineBuffer[line],text,256);
        hud.EnsureTextFitsInOneLineAndWrapIfHaveTo(0);Validate();
    }
    ScreenWidth=51;memset(g_szLineBuffer,0,sizeof(g_szLineBuffer));
    SayTextCopy(g_szLineBuffer[0],u8"şşşşşşşşşşşşşşşş",256);
    hud.EnsureTextFitsInOneLineAndWrapIfHaveTo(0);Validate();
}
