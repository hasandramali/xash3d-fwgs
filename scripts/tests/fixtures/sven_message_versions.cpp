#include <algorithm>
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <strings.h>
#include <vector>

using byte = unsigned char;
using qboolean = bool;
using connprotocol_t = int;
constexpr int PROTO_GOLDSRC = 1, MAX_USER_MESSAGES = 192, svc_lastmsg = 63;
constexpr int MAX_USERMSG_LENGTH = 2048;
#define ARRAYSIZE(array) (int(sizeof(array) / sizeof(array[0])))
#define Q_strcmp strcmp
#define Q_stricmp strcasecmp
#define Q_strncmp strncmp
#define Q_strncpy(destination, source, capacity) snprintf(destination, capacity, "%s", source)
#define S_WARN ""
#define bound(low, value, high) std::max(low, std::min(value, high))
const char *svc_strings[64] = {};
struct Message { char name[32]; int number, size; int (*func)(const char *, int, void *); };
struct { Message msg[MAX_USER_MESSAGES]; int maxEntities = 8192; } clgame;
struct { int viewentity; } cl;
struct { double realtime; } host;
[[noreturn]] void Host_Error(const char *, ...) { throw std::runtime_error("Host_Error"); }
void Con_Printf(const char *, ...) {}
struct sizebuf_t { std::vector<byte> data; size_t cursor = 0; bool overflow = false; };
int MSG_ReadByte(sizebuf_t *message)
{
    if(message->cursor == message->data.size()) { message->overflow = true; return -1; }
    return message->data[message->cursor++];
}
int MSG_ReadWord(sizebuf_t *message)
{
    int low = MSG_ReadByte(message), high = MSG_ReadByte(message);
    return low < 0 || high < 0 ? -1 : low | high << 8;
}
bool MSG_CheckOverflow(sizebuf_t *message) { return message->overflow; }
int MSG_GetNumBitsLeft(sizebuf_t *message) { return int(message->data.size() - message->cursor) * 8; }
void MSG_SeekToBit(sizebuf_t *message, int, int) { message->cursor = message->data.size(); }
void MSG_ReadBytes(sizebuf_t *message, void *target, size_t capacity, int count)
{
    assert(count >= 0 && size_t(count) <= capacity);
    auto output = static_cast<byte *>(target);
    for(int index = 0; index < count; ++index) output[index] = byte(MSG_ReadByte(message));
}
char *MSG_ReadString(sizebuf_t *) { return nullptr; }
struct wrect_t { int left, right, top, bottom; };
struct Weapon { int hCrosshair; wrect_t rcCrosshair; };
Weapon *gpActiveSel;
struct { int m_iHideHUDDisplay; } gHUD;
constexpr int HIDEHUD_WEAPONS = 1, HIDEHUD_ALL = 4;
struct EngineFunctions {
    float pfnGetCvarFloat(const char *) { return 0; }
    void Con_Printf(const char *, ...) {}
    bool IsSpectateOnly() { return false; }
} gEngfuncs;
void SetCrosshair(int, wrect_t, int, int, int) {}
struct CHudAmmo {
    Weapon *m_pWeapon = nullptr;
    int MsgFunc_HideHUD(const char *, int, void *);
};
byte *readPointer;
void BeginRead(void *data, int) { readPointer = static_cast<byte *>(data); }
int ReadByte() { return *readPointer++; }
int ReadShort() { int low = ReadByte(), high = ReadByte(); return int16_t(low | high << 8); }
#define BEGIN_READ BeginRead
#define READ_BYTE ReadByte
#define READ_SHORT ReadShort

ACTUAL_METHODS

int Find(const char *name)
{
    for(int index = 0; index < MAX_USER_MESSAGES; ++index)
        if(!strcmp(clgame.msg[index].name, name)) return index;
    assert(false);
    return 0;
}
int Hook(const char *, int, void *) { return 1; }
sizebuf_t Registration(int number, int size, const char *name)
{
    sizebuf_t message;
    message.data.resize(18);
    message.data[0] = byte(number);
    message.data[1] = byte(size);
    memcpy(message.data.data() + 2, name, strlen(name));
    return message;
}
void CameraPacket(bool legacy)
{
    CL_ResetSvenMessageProfile();
    CL_SetSvenServerBanner(legacy ? "Sven Co-op 5.25\n" : "Sven Co-op 5.26\n");
    CL_RestoreSvenUserMessages();
    sizebuf_t packet;
    packet.data = {127, 1, 0, 0, 91, 2};
    if(!legacy) packet.data.push_back(0);
    packet.data.insert(packet.data.end(), {5, 0x16, 3, 127, 1, 0, 0, 7, 0xbb, 0x22, 0xdb, 0x43});
    byte payload[MAX_USERMSG_LENGTH] = {};
    CHudAmmo ammo;
    int cameraMessages = 0, views = 0;
    while(packet.cursor < packet.data.size())
    {
        int command = MSG_ReadByte(&packet);
        if(command == 5) { CL_ParseViewEntity(&packet); ++views; }
        else if(command == 7) { assert(packet.data.size() - packet.cursor == 4); packet.cursor += 4; }
        else
        {
            assert(command == 127 || command == 91);
            int index = Find(command == 91 ? "HideHUD" : "CameraMouse");
            ReadPayload(&packet, index, payload);
            if(command == 91) ammo.MsgFunc_HideHUD("HideHUD", clgame.msg[index].size, payload);
            else { assert(payload[0] == 0); ++cameraMessages; }
        }
    }
    assert(!packet.overflow && cameraMessages == 2 && views == 1);
    assert(cl.viewentity == 790 && gHUD.m_iHideHUDDisplay == 2);
}
int main()
{
    CL_ResetSvenMessageProfile();
    assert(CL_SvenUserMessageSize("HideHUD", 2) == 2);
    CL_SetSvenServerBanner("\r\nSven Co-op 5.25\n");
    assert(CL_SvenUserMessageSize("HideHUD", 2) == 1);
    assert(CL_SvenUserMessageSize("ScoreInfo", 20) == 22);
    assert(CL_SvenUserMessageSize("CameraMouse", -1) == -1);
    for(const char *invalid : {"chat Sven Co-op 5.26", "Sven Co-op 5.260", "Sven Co-op 5.26evil", "Sven Co-op 5.24", ""})
    {
        CL_SetSvenServerBanner(invalid);
        assert(CL_SvenUserMessageSize("HideHUD", 2) == 1);
    }
    CL_SetSvenServerBanner(nullptr);
    CL_SetSvenServerBanner("Sven Co-op 5.26\n");
    assert(CL_SvenUserMessageSize("HideHUD", 2) == 2);
    assert(CL_SvenUserMessageSize("ScoreInfo", 20) == 20);
    CameraPacket(true);
    CameraPacket(false);
    CL_SetSvenServerBanner("Sven Co-op 5.25\n");
    CL_RestoreSvenUserMessages();
    int hide = Find("HideHUD"), score = Find("ScoreInfo");
    clgame.msg[hide].func = Hook;
    CL_RestoreSvenUserMessages();
    assert(clgame.msg[hide].func == Hook && clgame.msg[hide].size == 1);
    sizebuf_t snapshot;
    snapshot.data.resize(22);
    snapshot.data.insert(snapshot.data.end(), {84, 2, 0, 1, 0});
    byte payload[MAX_USERMSG_LENGTH] = {};
    ReadPayload(&snapshot, score, payload);
    assert(MSG_ReadByte(&snapshot) == 84);
    auto registration = Registration(201, 2, "HideHUD");
    for(size_t length = 0; length < registration.data.size(); ++length)
    {
        auto truncated = registration;
        truncated.data.resize(length);
        CL_RegisterUserMessage(&truncated, PROTO_GOLDSRC);
        assert(truncated.overflow);
        assert(clgame.msg[hide].number == 91 && clgame.msg[hide].size == 1);
    }
    CL_RegisterUserMessage(&registration, PROTO_GOLDSRC);
    assert(clgame.msg[hide].number == 201 && clgame.msg[hide].size == 2 && clgame.msg[hide].func == Hook);
    auto camera = Registration(202, -1, "CameraMouse");
    CL_RegisterUserMessage(&camera, PROTO_GOLDSRC);
    assert(clgame.msg[Find("CameraMouse")].size == -1);
    CHudAmmo ammo;
    byte flags[] = {1, 2};
    ammo.MsgFunc_HideHUD("HideHUD", 2, flags);
    assert(gHUD.m_iHideHUDDisplay == 513);
    ammo.MsgFunc_HideHUD("HideHUD", 1, flags);
    assert(gHUD.m_iHideHUDDisplay == 1);
    ammo.MsgFunc_HideHUD("HideHUD", 0, flags);
    ammo.MsgFunc_HideHUD("HideHUD", 3, flags);
    ammo.MsgFunc_HideHUD("HideHUD", 1, nullptr);
    assert(gHUD.m_iHideHUDDisplay == 1);
    CL_ResetSvenMessageProfile();
    CL_RestoreSvenUserMessages();
    assert(clgame.msg[hide].number == 91 && clgame.msg[hide].size == 2);
    assert(clgame.msg[hide].func == Hook);
    return 0;
}
