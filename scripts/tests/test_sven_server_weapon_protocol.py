import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import SOURCE, SNAPSHOT, function


class WeaponProtocol(unittest.TestCase):
    def test_registration_and_reference_writers(self):
        player = (SOURCE / "dlls/player.cpp").read_text()
        data = json.loads(SNAPSHOT.read_text())
        for name in ("CurWeapon", "WeapPickup", "WeaponList"):
            size = next(entry["size"] for entry in data["messages"] if entry["name"] == name)
            self.assertRegex(player, r'REG_USER_MSG\(\s*"' + name + r'",\s*' + str(size) + r'\s*\)')
        handles = {entry["name"]: entry["result_global"] for entry in data["messages"]}
        self.assertEqual(handles["CurWeapon"], "0x104fa300")
        self.assertEqual(handles["WeapPickup"], "0x104fa2dc")
        writer = "\n".join(data["wire_writers"]["CurWeapon"]["instructions"])
        targets = re.findall(r'calll\s+\*(0x104f9d(?:90|98|9c))', writer)
        self.assertEqual(targets, ["0x104f9d90", "0x104f9d98", "0x104f9d9c", "0x104f9d9c"])

    def test_no_legacy_current_weapon_writers(self):
        senders = []
        for path in (SOURCE / "dlls").glob("*.cpp"):
            text = path.read_text()
            for match in re.finditer(r'MESSAGE_BEGIN\(\s*MSG_ONE,\s*gmsgCurWeapon,.*?MESSAGE_END\(\);', text, re.S):
                senders.append((path.name, match.group()))
        self.assertEqual(len(senders), 1)
        self.assertEqual(senders[0][0], "weapons.cpp")
        self.assertEqual(re.findall(r'WRITE_(\w+)\(', senders[0][1]), ["BYTE", "SHORT", "LONG", "LONG"])
        player = (SOURCE / "dlls/player.cpp").read_text()
        self.assertEqual(player.count("UTIL_ClearCurrentWeapon( pev );"), 3)
        self.assertIn("UTIL_SendWeaponList( pev, II,", player)
        observer = (SOURCE / "dlls/observer.cpp").read_text()
        self.assertEqual(observer.count("UTIL_SendCurrentWeapon( pev, 1, m_iObserverWeapon, 0, 0 );"), 2)
        reader = function((SOURCE / "cl_dll/ammo.cpp").read_text(), "int CHudAmmo::MsgFunc_WeaponList(")
        self.assertEqual(re.findall(r'READ_(STRING|CHAR|LONG|SHORT|BYTE)\(', reader),
                         ["STRING", "CHAR", "LONG", "CHAR", "LONG", "CHAR", "CHAR", "SHORT", "BYTE"])

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required for wire fixtures")
    def test_actual_weapon_writers_and_client_clear(self):
        weapons = (SOURCE / "dlls/weapons.cpp").read_text()
        header = (SOURCE / "dlls/weapons.h").read_text()
        ammo = (SOURCE / "cl_dll/ammo.cpp").read_text()
        pickups = []
        for path in sorted((SOURCE / "dlls").glob("*.cpp")):
            text = path.read_text()
            if "MESSAGE_BEGIN( MSG_ONE, gmsgWeapPickup," not in text:
                continue
            signatures = re.findall(r'int (\w+)::AddToPlayer\( CBasePlayer \*\w+ \)', text)
            self.assertEqual(len(signatures), 1, path)
            classname = signatures[0]
            pickups.append((classname, function(text, f"int {classname}::AddToPlayer(")))
        self.assertGreaterEqual(len(pickups), 12)
        self.assertIn("CSvenEagle", [classname for classname, body in pickups])
        self.assertIn("CSvenSniperRifle", [classname for classname, body in pickups])
        self.assertIn("CSvenM16", [classname for classname, body in pickups])
        fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#define TRUE 1
#define FALSE 0
#define BOOL int
#define MAX_HUD_WEAPONS 1024
#define OBS_IN_EYE 4
#define HUD_ACTIVE 1
#define WEAPON_IS_ONTARGET 3
#define HORNET_MAX_CARRY 8
struct entvars_t {};
struct Packet { int identifier, size; unsigned char data[256]; };
static Packet packets[128];
static int count;
static int gmsgCurWeapon = 21, gmsgWeaponList = 22, gmsgWeapPickup = 23;
static void Begin(int identifier) { assert(count < 128); packets[count] = {}; packets[count].identifier = identifier; }
static void Write(int value, int size) {
    Packet &packet = packets[count]; assert(packet.size + size <= 256);
    uint32_t bits = (uint32_t)value;
    for(int offset = 0; offset < size; offset++) packet.data[packet.size++] = (bits >> (offset * 8)) & 255;
}
static void WriteString(const char *text) { do { Write(*text, 1); } while(*text++); }
#define MESSAGE_BEGIN(destination, identifier, origin, recipient) Begin(identifier)
#define MESSAGE_END() (++count)
#define WRITE_BYTE(value) Write(value, 1)
#define WRITE_SHORT(value) Write(value, 2)
#define WRITE_LONG(value) Write(value, 4)
#define WRITE_STRING(value) WriteString(value)
struct ItemInfo {
    int iSlot = 10, iPosition = 63;
    const char *pszAmmo1 = nullptr; int iMaxAmmo1 = 20000;
    const char *pszAmmo2 = nullptr; int iMaxAmmo2 = -1;
    const char *pszName = "weapon_protocol_test";
    int iMaxClip = 10, iId = 300, iFlags = 255, iWeight = 0;
};
struct CBasePlayer;
struct CBasePlayerItem {
    virtual ~CBasePlayerItem() {}
    virtual int UpdateClientData(CBasePlayer *) { return 0; }
    CBasePlayerItem *m_pNext = nullptr;
    int m_iId = 300;
};
struct CBasePlayerWeapon : CBasePlayerItem {
    CBasePlayer *m_hOwner = nullptr;
    int m_iBurst = 0;
    int UpdateClientData(CBasePlayer *player);
    virtual int GetSecondaryClip() const { return -1; }
    int hudFlags = 0;
    virtual int GetWeaponHUDFlags() const { return hudFlags; }
    int AddToPlayer(CBasePlayer *) { return pickupAllowed; }
    int PrimaryAmmoIndex() const { return 0; }
    static bool pickupAllowed;
    int m_iClip = 10000, m_iClientClip = 0, m_iClientClip2 = -1;
    int m_iClientWeaponState = 0, m_fInReload = 0;
};
bool CBasePlayerWeapon::pickupAllowed = true;
struct DualClip : CBasePlayerWeapon { int secondary = 7; int GetSecondaryClip() const override { return secondary; } };
struct CBasePlayer {
    entvars_t storage, *pev = &storage;
    CBasePlayerItem *m_pActiveItem = nullptr, *m_pClientActiveItem = nullptr;
    bool m_fWeapon = false, m_fOnTarget = false;
    int m_iFOV = 0, m_iClientFOV = 0;
    int m_rgAmmo[32] = {};
};
static struct { bool IsMultiplayer() const { return false; } } rules;
static auto g_pGameRules = &rules;
struct wrect_t { int left, right, top, bottom; };
struct WEAPON { int iId = 0, iClip = 0, iClip2 = 0, iState = 0; };
static WEAPON *gpActiveSel;
static int g_iUser1 = 0;
#define HISTSLOT_WEAP 1
static bool localWeapons;
static bool LocalWeaponsEnabled() { return localWeapons; }
static struct { int last = 0; void AddToHistory(int kind, int identifier) { assert(kind == HISTSLOT_WEAP); last = identifier; } } gHR;
static struct { bool m_fPlayerDead = false; } gHUD;
static struct { WEAPON records[MAX_HUD_WEAPONS]; WEAPON *GetWeapon(int index) { return &records[index]; } } gWR;
static int crosshairClears;
static void SetCrosshair(int, wrect_t, int, int, int) { crosshairClears++; }
static const unsigned char *reading;
static int remaining;
static void StartRead(void *data, int length) { reading = (const unsigned char *)data; remaining = length; }
static int Read(int width) {
    assert(width <= remaining); uint32_t value = 0;
    for(int offset = 0; offset < width; offset++) value |= (uint32_t)*reading++ << (offset * 8);
    remaining -= width;
    return width == 2 ? (int16_t)value : (int32_t)value;
}
#define BEGIN_READ(data, length) StartRead(data, length)
#define READ_BYTE() Read(1)
#define READ_SHORT() Read(2)
#define READ_LONG() Read(4)
struct CHudAmmo {
    WEAPON *m_pWeapon = nullptr;
    bool m_fOnTarget = false;
    int m_fFade = 0, m_iFlags = 0;
    int lastPickup = 0, lastPredictedPickup = 0;
    int MsgFunc_CurWeapon(const char *, int, void *);
    int MsgFunc_WeapPickup(const char *, int, void *);
    void UpdateCrosshair() {}
    void OnWeaponPickup(int identifier) { lastPickup = identifier; }
    void RememberNewPickup(int identifier) { lastPredictedPickup = identifier; }
};
static void Deliver(CHudAmmo &hud, int index) {
    assert(packets[index].identifier == gmsgCurWeapon && packets[index].size == 11);
    hud.MsgFunc_CurWeapon("CurWeapon", packets[index].size, packets[index].data);
    assert(remaining == 0);
}
'''
        flag = re.search(r'^#define WEAPON_IS_ONTARGET\s+\S+', header, re.M).group()
        fixture = fixture.replace("#define WEAPON_IS_ONTARGET 3", flag)
        for signature in ("void UTIL_SendCurrentWeapon(", "void UTIL_ClearCurrentWeapon(",
                          "void UTIL_SendWeaponList(", "int CBasePlayerWeapon::UpdateClientData("):
            fixture += function(weapons, signature) + "\n"
        fixture += function(ammo, "int CHudAmmo::MsgFunc_CurWeapon(") + "\n"
        fixture += function(ammo, "int CHudAmmo::MsgFunc_WeapPickup(") + "\n"
        for classname, body in pickups:
            fixture += f"struct {classname} : CBasePlayerWeapon {{ int AddToPlayer(CBasePlayer *pPlayer); }};\n{body}\n"
        fixture += r'''
int main() {
    CBasePlayer player;
    CHudAmmo hud;
    CBasePlayerWeapon weapon;
    player.m_pActiveItem = &weapon;
    weapon.UpdateClientData(&player); assert(count == 1);
    Deliver(hud, 0); assert(hud.m_pWeapon && hud.m_pWeapon->iId == 300 && hud.m_pWeapon->iClip == 10000 && hud.m_pWeapon->iClip2 == -1);
    player.m_pClientActiveItem = &weapon;
    weapon.UpdateClientData(&player); assert(count == 1);
    player.m_fOnTarget = true; weapon.UpdateClientData(&player); assert(count == 2);
    Deliver(hud, 1); assert(hud.m_fOnTarget && hud.m_pWeapon->iState == 3);
    weapon.m_fInReload = 1; weapon.UpdateClientData(&player); assert(count == 2);
    weapon.hudFlags = 4; weapon.UpdateClientData(&player); assert(count == 3);
    Deliver(hud, 2); assert(hud.m_pWeapon->iState == 7);
    weapon.UpdateClientData(&player); assert(count == 3);
    player.m_iFOV = 40; weapon.UpdateClientData(&player); assert(count == 4); player.m_iClientFOV = 40;
    UTIL_ClearCurrentWeapon(player.pev); assert(count == 5);
    gpActiveSel = hud.m_pWeapon; Deliver(hud, 4); assert(!hud.m_pWeapon && !gpActiveSel && crosshairClears == 1 && !gHUD.m_fPlayerDead);
    player.m_fWeapon = false; weapon.UpdateClientData(&player); assert(count == 6);
    Deliver(hud, 5); assert(hud.m_pWeapon && hud.m_pWeapon->iId == 300);
    g_iUser1 = OBS_IN_EYE; gpActiveSel = hud.m_pWeapon;
    UTIL_ClearCurrentWeapon(player.pev); Deliver(hud, 6); assert(!hud.m_pWeapon && gpActiveSel);
    g_iUser1 = 0; gpActiveSel = nullptr;
    DualClip dual; player.m_pActiveItem = &dual; player.m_pClientActiveItem = &dual;
    dual.UpdateClientData(&player); Deliver(hud, 7); assert(hud.m_pWeapon->iClip2 == 7);
    dual.secondary = 8; dual.UpdateClientData(&player); Deliver(hud, 8); assert(hud.m_pWeapon->iClip2 == 8);
    dual.UpdateClientData(&player); assert(count == 9);
    CBasePlayerWeapon next; next.m_iId = 301; dual.m_pNext = &next;
    dual.UpdateClientData(&player); assert(count == 10); Deliver(hud, 9); assert(gWR.records[301].iState == 0);
    ItemInfo info; UTIL_SendWeaponList(player.pev, info, 1, -1);
    Packet &list = packets[10]; assert(list.identifier == gmsgWeaponList);
    size_t namesize = strlen(info.pszName) + 1; assert(!strcmp((const char *)list.data, info.pszName));
    assert(list.size == (int)namesize + 15); StartRead(list.data + namesize, list.size - namesize);
    assert(Read(1) == 1 && Read(4) == 20000 && Read(1) == 255 && Read(4) == -1);
    assert(Read(1) == 10 && Read(1) == 63 && Read(2) == 300 && Read(1) == 255 && !remaining);
    info.pszName = nullptr; UTIL_SendWeaponList(player.pev, info, -1, -1);
    assert(!strcmp((const char *)packets[11].data, "Empty"));
'''
        for classname, unused in pickups:
            fixture += f"{{ {classname} picked; int before = count; assert(picked.AddToPlayer(&player)); "
            fixture += "assert(count == before + 1 && packets[before].identifier == gmsgWeapPickup && packets[before].size == 2); "
            fixture += "StartRead(packets[before].data, 2); assert(Read(2) == 300); "
            fixture += 'assert(hud.MsgFunc_WeapPickup("WeapPickup", 2, packets[before].data) == 1 && hud.lastPickup == 300 && gHR.last == 300); '
            fixture += "CBasePlayerWeapon::pickupAllowed = false; assert(!picked.AddToPlayer(&player) && count == before + 1); "
            fixture += "CBasePlayerWeapon::pickupAllowed = true; }\n"
        fixture += r'''
    localWeapons = true;
    unsigned char predicted[] = {45, 1, 0, 0};
    assert(hud.MsgFunc_WeapPickup("WeapPickup", 4, predicted) == 1 && hud.lastPredictedPickup == 301 && gHR.last == 301);
    unsigned char invalid[] = {255, 255};
    assert(hud.MsgFunc_WeapPickup("WeapPickup", 2, invalid) == 0 && gHR.last == 301);
    assert(hud.MsgFunc_WeapPickup("WeapPickup", 1, predicted) == 0);
    puts("Weapon protocol: real server writers/client readers, flags, clear/reacquire, observer, secondary clip, wide metadata and all pickup senders passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "weapon_protocol.cpp"
            executable = Path(directory) / "weapon_protocol"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
                            "-Wno-missing-field-initializers",
                            "-fsanitize=undefined", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
