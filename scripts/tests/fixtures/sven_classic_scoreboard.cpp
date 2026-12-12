#include <cassert>
#include <cstring>
#include <cstdint>
#include <initializer_list>
#define USE_VGUI 1
#define MAX_PLAYERS 32
#define MAX_TEAM_NAME 32
#define HUD_ACTIVE 1
ACTUAL_EXTRA
extra_player_info_t g_PlayerExtraInfo[MAX_PLAYERS + 1];
int updates;
struct TeamFortressViewport
{
    void UpdateOnPlayerInfo() { ++updates; }
    int MsgFunc_ScoreInfo(const char *, int, void *);
} viewport;
TeamFortressViewport *gViewPort = &viewport;
struct CHudScoreboard
{
    int m_iFlags = 0;
    int MsgFunc_ScoreInfo(const char *, int, void *);
};
struct CHudAmmo { int MsgFunc_ClExtrasInfo(const char *, int, void *); };
const unsigned char *cursor, *end;
int ReadByte() { assert(cursor < end); return *cursor++; }
int ReadShort()
{
    int low = ReadByte();
    return static_cast<int16_t>(low | ReadByte() << 8);
}
int ReadLong()
{
    uint32_t value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8)
        value |= static_cast<uint32_t>(ReadByte()) << shift;
    int result;
    std::memcpy(&result, &value, sizeof(result));
    return result;
}
float ReadFloat()
{
    int bits = ReadLong();
    float result;
    std::memcpy(&result, &bits, sizeof(result));
    return result;
}
#define BEGIN_READ(data, size) cursor = static_cast<const unsigned char *>(data); end = cursor + size
#define READ_BYTE ReadByte
#define READ_SHORT ReadShort
#define READ_LONG ReadLong
#define READ_FLOAT ReadFloat
ACTUAL_METHODS
void WriteLong(unsigned char *target, uint32_t value)
{
    for (unsigned shift = 0; shift < 32; shift += 8)
        *target++ = static_cast<unsigned char>(value >> shift);
}
void WriteFloat(unsigned char *target, float value)
{
    uint32_t bits;
    std::memcpy(&bits, &value, sizeof(bits));
    WriteLong(target, bits);
}
int main()
{
    unsigned char message[22] = {7};
    WriteFloat(message + 1, 123.5f);
    WriteLong(message + 5, 9);
    WriteFloat(message + 9, 100.0f);
    WriteFloat(message + 13, 75.0f);
    message[17] = 18;
    message[18] = 255;
    message[19] = 255;
    CHudScoreboard classic;
    for (int reader = 0; reader < 2; ++reader)
    {
        for (int length : {20, 22})
        {
            if (length == 22)
            {
                message[18] = 4;
                message[19] = 0;
                message[20] = 2;
                message[21] = 0;
            }
            else
            {
                message[18] = message[19] = 255;
            }
            int previous = updates;
            if (reader == 0)
                viewport.MsgFunc_ScoreInfo("ScoreInfo", length, message);
            else
                classic.MsgFunc_ScoreInfo("ScoreInfo", length, message);
            assert(cursor == end && updates == previous + 1);
            const auto &player = g_PlayerExtraInfo[7];
            assert(player.score == 123.5f && player.deaths == 9);
            assert(player.health == 100.0f && player.armor == 75.0f);
            assert(player.playerclass == (length == 20 ? 18 : 4));
            assert(player.teamnumber == (length == 20 ? 3 : 2));
        }
    }
    int previous = updates;
    viewport.MsgFunc_ScoreInfo("ScoreInfo", 19, message);
    classic.MsgFunc_ScoreInfo("ScoreInfo", 23, message);
    viewport.MsgFunc_ScoreInfo("ScoreInfo", 20, nullptr);
    classic.MsgFunc_ScoreInfo("ScoreInfo", 22, nullptr);
    assert(updates == previous);
    CHudAmmo ammo;
    assert(ammo.MsgFunc_ClExtrasInfo("ClExtrasInfo", 2048, nullptr) == 1);
    assert(ammo.MsgFunc_ClExtrasInfo("ClExtrasInfo", 22, message) == 1);
    assert(updates == previous);
    return 0;
}
