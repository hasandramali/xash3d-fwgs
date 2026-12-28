#include <cassert>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <algorithm>
#include <cstdarg>
using byte = unsigned char;
using qboolean = bool;
enum { K_INS=1000, K_KP_INS, K_SHIFT, K_DEL, K_BACKSPACE, K_X_BUTTON,
    K_RIGHTARROW, K_DPAD_RIGHT, K_LEFTARROW, K_DPAD_LEFT, K_HOME, K_CTRL, K_END,
    K_BACK_BUTTON, K_KP_ENTER, K_A_BUTTON, K_ESCAPE=27, K_ENTER=13 };
enum { key_console, key_message, key_game, ca_active };
struct field_t {
    char buffer[256] = {};
    int cursor=0, scroll=0, widthInChars=12;
    byte utf8Pending[4]={};
    int utf8Length=0, utf8Expected=0;
};
static struct { field_t input, chat; char chat_cmd[32]="say"; } con;
static struct { bool accept_utf8=true; int state=ca_active; } cls;
static struct { bool key_overstrike=false; } host;
static bool g_messagemode_privileged=true;
static std::string clipboard, sent;
static int destination;
#define MAX_SYSPATH 1024
#define Q_strlen strlen
#define Q_max(a,b) std::max(a,b)
#define Q_tolower(a) (a)
#define Q_snprintf snprintf
#define COM_StringEmpty(a) (!(a)[0])
static bool Key_IsDown(int) { return false; }
static char *Sys_GetClipboardData() { return const_cast<char *>(clipboard.c_str()); }
static void Key_Console(int) {}
static void Key_SetKeyDest(int value) { destination=value; }
static void Cbuf_AddText(const char *text) { sent=text; }
static void Cbuf_AddFilteredText(const char *text) { sent=text; }
static int Con_UtfMoveRight(char *text,int pos,int length) {
    if(!cls.accept_utf8)return pos+1;
    int next=pos+1;
    while(next<length && ((byte)text[next]&0xc0)==0x80)++next;
    return next;
}
static int Con_UtfMoveLeft(char *text,int pos) {
    if(!cls.accept_utf8)return pos-1;
    --pos;
    while(pos>0 && ((byte)text[pos]&0xc0)==0x80)--pos;
    return pos;
}
static void Field_CharEvent(field_t *,int);
ACTUAL_INPUT
static void type(field_t &field,const char *text,bool signedBytes=false) {
    for(;*text;++text)Field_CharEvent(&field,signedBytes?(signed char)*text:(byte)*text);
}
int main() {
    field_t field;
    type(field,u8"öçüğşı Привет مرحبا 🚀");
    assert(!strcmp(field.buffer,u8"öçüğşı Привет مرحبا 🚀"));
    assert(field.cursor==(int)strlen(field.buffer));
    assert(((byte)field.buffer[field.scroll]&0xc0)!=0x80);
    Con_ClearField(&field);
    type(field,u8"ğ",true);assert(!strcmp(field.buffer,u8"ğ"));
    Con_ClearField(&field);
    clipboard=u8"şİı العربية";Field_Paste(&field);assert(clipboard==field.buffer);
    Con_ClearField(&field);type(field,u8"AğB");Field_GoTo(&field,1);
    Field_KeyDownEvent(&field,K_DEL);assert(!strcmp(field.buffer,"AB"));
    Con_ClearField(&field);type(field,u8"AğB");Field_GoTo(&field,3);
    Field_KeyDownEvent(&field,K_BACKSPACE);assert(!strcmp(field.buffer,"AB"));
    Con_ClearField(&field);type(field,u8"AğB");Field_GoTo(&field,1);
    host.key_overstrike=true;type(field,u8"🚀");host.key_overstrike=false;
    assert(!strcmp(field.buffer,u8"A🚀B"));
    Con_ClearField(&field);type(field,"12345678901234567890");type(field,u8"şB");
    Field_GoTo(&field,20);Field_KeyDownEvent(&field,K_RIGHTARROW);
    assert(field.cursor==22);
    Con_ClearField(&field);type(field,std::string(254,'x').c_str());type(field,u8"ş");
    assert(strlen(field.buffer)==254 && field.utf8Length==0);
    type(field,"y");assert(strlen(field.buffer)==255);
    Con_ClearField(&field);Field_CharEvent(&field,0xe2);
    assert(!field.buffer[0]);type(field,"X");assert(!strcmp(field.buffer,"X"));
    for(const char *invalid:{"\xc0\xaf","\xed\xa0\x80","\xf4\x90\x80\x80"}) {
        Con_ClearField(&field);type(field,invalid);assert(!field.buffer[0]);
    }
    for(bool privileged:{false,true}) {
        g_messagemode_privileged=privileged;
        Con_ClearField(&con.chat);type(con.chat,u8"öçüğşı Привет مرحبا");
        Key_Message(K_ENTER);
        assert(sent==u8"say \"öçüğşı Привет مرحبا\"\n");
        assert(destination==key_game && !con.chat.buffer[0]);
    }
    cls.accept_utf8=false;Con_ClearField(&field);Field_CharEvent(&field,0xe7);
    assert((byte)field.buffer[0]==0xe7);
}
