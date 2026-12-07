import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class HudLifecycle(unittest.TestCase):
    def test_reference_registration_and_reset_order(self):
        text = (SOURCE / "dlls/player.cpp").read_text()
        data = json.loads(SNAPSHOT.read_text())
        for name in ("InitHUD", "ResetHUD", "ScoreInfo"):
            size = next(entry["size"] for entry in data["messages"] if entry["name"] == name)
            self.assertRegex(text, r'REG_USER_MSG\(\s*"' + name + r'",\s*' + str(size) + r'\s*\)')
        original = "\n".join(data["wire_writers"]["ResetHUD"]["instructions"])
        self.assertLess(original.index("*0x104f9d8c"), original.index("0xffffffff"))
        original = "\n".join(data["wire_writers"]["ScoreInfo"]["instructions"])
        self.assertIn("0x8a4(%edi)", original)
        self.assertEqual(original.count("calll\t0x10220f60"), 3)
        update = function(text, "void CBasePlayer::UpdateClientData(")
        self.assertLess(update.index("ResetClientHUD();"), update.index("gmsgInitHUD"))
        self.assertLess(update.index("gmsgInitHUD"), update.index("g_pGameRules->InitHUD"))
        self.assertLess(update.index("gmsgSetFOV"), update.index("m_iClientFOV = m_iFOV"))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for HUD wire fixtures")
    def test_actual_reset_score_and_hud_delta_prefix(self):
        text = (SOURCE / "dlls/player.cpp").read_text()
        update = function(text, "void CBasePlayer::UpdateClientData(")
        prefix = update.split("\n\tif( pev->dmg_take", 1)[0]
        cache = update.split("// Cache and client weapon change\n", 1)[1].split("// Update Status Bar", 1)[0]
        selected = "\n".join([
            function(text, "void UTIL_SendScoreInfo("),
            function(text, "void CBasePlayer::ResetClientHUD("),
            function(text, "void CBasePlayer::ForceClientDllUpdate("),
            function(text, "void CBasePlayer::SendAmmoUpdate("),
            prefix + "\n\tSendAmmoUpdate();\n" + cache + "\n}",
        ])
        fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#define TRUE 1
#define FALSE 0
#define BOOL int
#define MAX_AMMO_SLOTS 32
#define TRAIN_NEW 128
#define OBS_ROAMING 3
#define USE_TOGGLE 3
#define MSG_ONE 1
#define MSG_ALL 2
#define Q_max(first, second) ((first) > (second) ? (first) : (second))
#define ASSERT assert
enum { gmsgResetHUD=1, gmsgInitHUD, gmsgScoreInfo, gmsgHealth, gmsgBattery,
       gmsgHideWeapon, gmsgSetFOV, gmsgFlashlight, gmsgGeigerRange, gmsgShowGameTitle, gmsgAmmoX };
struct edict_t { int index = 7; };
struct entvars_t { float frags = 12.5f, health = 100.0f, armorvalue = 35.0f; };
struct Packet { int identifier, destination, size; unsigned char bytes[64]; };
static Packet packets[512];
static int count, joins, spawns, statusResets, initCalls;
static void Begin(int destination, int identifier) {
    assert(count < 512); packets[count] = {};
    packets[count].identifier = identifier; packets[count].destination = destination;
}
static void Write(int value, int width) {
    Packet &packet = packets[count]; assert(packet.size + width <= 64);
    uint32_t bits = (uint32_t)value;
    for(int offset=0; offset<width; offset++) packet.bytes[packet.size++] = (bits >> (offset*8)) & 255;
}
#define MESSAGE_BEGIN(destination, identifier, origin, recipient) Begin(destination, identifier)
#define MESSAGE_END() (++count)
#define WRITE_BYTE(value) Write(value, 1)
#define WRITE_SHORT(value) Write(value, 2)
#define WRITE_LONG(value) Write(value, 4)
#define ENTINDEX(entity) ((entity)->index)
struct CBasePlayer {
    entvars_t state, *pev = &state;
    edict_t entity;
    int m_iDeaths=2, m_iHideHUD=5, m_iClientHideHUD=5;
    int m_iFOV=40, m_iClientFOV=40, m_iClientHealth=100, m_iClientBattery=35;
    int m_iTrain=3, m_iFlashBattery=90, m_iObserverLastMode=0, m_iObserverWeapon=5;
    int m_rgAmmo[MAX_AMMO_SLOTS]={}, m_rgAmmoLast[MAX_AMMO_SLOTS]={};
    bool m_fWeapon=true, m_fKnownItem=true, m_fInitHUD=true, m_fGameHUDInitialized=false;
    void *m_pActiveItem=this, *m_pClientActiveItem=this;
    edict_t *edict() { return &entity; }
    bool FlashlightIsOn() { return true; }
    void InitStatusBar() { statusResets++; }
    void ResetClientHUD();
    void ForceClientDllUpdate();
    void SendAmmoUpdate();
    void UpdateClientData();
};
static bool gInitHUD=true;
static int gDisplayTitle=0;
static void FireTargets(const char *name, CBasePlayer *activator, CBasePlayer *caller, int, int) {
    assert(activator == caller);
    if(!strcmp(name,"game_playerjoin")) joins++;
    else { assert(!strcmp(name,"game_playerspawn")); spawns++; }
}
static struct Rules {
    bool IsMultiplayer() { return true; }
    void InitHUD(CBasePlayer *player) { initCalls++; player->m_iHideHUD=6; }
} rules;
static auto g_pGameRules=&rules;
'''
        fixture += selected
        fixture += r'''
static uint32_t Read(const Packet &packet, int offset, int width) {
    assert(offset + width <= packet.size); uint32_t value=0;
    for(int index=0; index<width; index++) value |= (uint32_t)packet.bytes[offset+index] << (index*8);
    return value;
}
static float FloatAt(const Packet &packet, int offset) {
    uint32_t bits=Read(packet,offset,4); float value; memcpy(&value,&bits,4); return value;
}
static const Packet &Find(int identifier) {
    for(int index=0; index<count; index++) if(packets[index].identifier == identifier) return packets[index];
    assert(false); return packets[0];
}
int main() {
    CBasePlayer player;
    player.m_rgAmmo[3]=player.m_rgAmmoLast[3]=10000;
    player.UpdateClientData();
    assert(packets[0].identifier == gmsgResetHUD && packets[0].size == 1 && packets[0].bytes[0] == 0);
    assert(packets[1].identifier == gmsgInitHUD && packets[1].size == 0);
    assert(joins == 1 && spawns == 1 && initCalls == 1 && statusResets == 1);
    assert(!gInitHUD && !player.m_fInitHUD && !player.m_fWeapon);
    assert((player.m_iTrain & TRAIN_NEW) && player.m_iClientFOV == 40 && player.m_iObserverWeapon == -1);
    assert(Find(gmsgHideWeapon).bytes[0] == 6 && Find(gmsgSetFOV).bytes[0] == 40);
    assert(Read(Find(gmsgHealth),0,4) == 100 && Read(Find(gmsgBattery),0,2) == 35);
    assert(Find(gmsgAmmoX).bytes[0] == 3 && Read(Find(gmsgAmmoX),1,4) == 10000);
    const Packet &score=Find(gmsgScoreInfo);
    assert(score.size == 20 && score.destination == MSG_ALL && score.bytes[0] == 7);
    assert(FloatAt(score,1) == 12.5f && Read(score,5,4) == 2);
    assert(FloatAt(score,9) == 100.0f && FloatAt(score,13) == 35.0f);
    assert(score.bytes[17] == 6 && score.bytes[18] == 0 && score.bytes[19] == 0);
    count=0; player.UpdateClientData(); assert(count == 0);
    player.m_iHideHUD=9; player.UpdateClientData();
    assert(count == 2 && Find(gmsgScoreInfo).bytes[17] == 9);
    count=0;
    player.m_fInitHUD=true;
    player.UpdateClientData();
    assert(packets[0].identifier == gmsgResetHUD);
    assert(joins == 1 && spawns == 2 && initCalls == 1);
    for(int index=0; index<count; index++) assert(packets[index].identifier != gmsgInitHUD);
    assert(Read(Find(gmsgAmmoX),1,4) == 10000 && Read(Find(gmsgHealth),0,4) == 100);
    count=0; player.ForceClientDllUpdate();
    assert(!player.m_fKnownItem && !player.m_fInitHUD && spawns == 3 && initCalls == 1);
    assert(Find(gmsgSetFOV).bytes[0] == 40);
    count=0; player.state.health=0; player.UpdateClientData();
    assert(Read(Find(gmsgHealth),0,4) == 0 && FloatAt(Find(gmsgScoreInfo),9) == 0.0f);
    count=0; player.state.health=0.25f; player.UpdateClientData();
    assert(Read(Find(gmsgHealth),0,4) == 1 && FloatAt(Find(gmsgScoreInfo),9) == 0.25f);
    count=0; player.state.health=3e10f; player.UpdateClientData();
    assert(Read(Find(gmsgHealth),0,4) == INT_MAX);
    count=0; UTIL_SendScoreInfo(nullptr,MSG_ALL,nullptr); assert(count == 0);
    puts("HUD prefix/reset/force: unchanged state resend, initial-only init, ScoreInfo 20-byte floats passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "hud.cpp"
            executable = Path(directory) / "hud"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-Wno-unused-parameter", "-fsanitize=undefined",
                            str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
