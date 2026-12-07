import importlib.util
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hlsdk-portable"
if not SOURCE.is_dir():
    SOURCE = ROOT / "3rdparty/hlsdk-portable"
SNAPSHOT = ROOT / "Documentation/development/sven-server/reference-inventory.json"


def function(text, signature):
    start = text.index(signature)
    return text[start:text.index("\n}", start) + 2]


class ServerFoundations(unittest.TestCase):
    def test_reference_snapshot(self):
        data = json.loads(SNAPSHOT.read_text())
        self.assertEqual(len(data["callbacks"]), 50)
        self.assertEqual(len({entry["name"] for entry in data["entities"]}), len(data["entities"]))
        messages = {entry["name"]: entry["size"] for entry in data["messages"]}
        self.assertEqual(messages["AmmoX"], 5)
        self.assertEqual(messages["AmmoPickup"], 5)
        self.assertEqual(messages["Health"], 4)
        self.assertEqual(messages["ScoreInfo"], 20)
        self.assertEqual(messages["CurWeapon"], -1)
        self.assertEqual(data["callbacks"][0]["windows_address"], "0x101724b0")
        self.assertEqual(data["callbacks"][38]["linux_address"], "0x0030a414")

    def test_ammo_registration_matches_reference(self):
        text = (SOURCE / "dlls/player.cpp").read_text()
        messages = {entry["name"]: entry["size"] for entry in json.loads(SNAPSHOT.read_text())["messages"]}
        for name in ("AmmoX", "AmmoPickup"):
            registration = re.search(r'REG_USER_MSG\(\s*"' + name + r'",\s*(\d+)\s*\)', text)
            self.assertIsNotNone(registration)
            self.assertEqual(int(registration[1]), messages[name])

    @unittest.skipUnless((ROOT / "steam-refs/sven/server.so").is_file() and
                         (ROOT / "steam-refs/sven/server.dll").is_file() and
                         shutil.which("llvm-nm") and shutil.which("llvm-objdump"),
                         "Pinned original binaries and LLVM tools are optional local references")
    def test_reference_inventory_is_reproducible(self):
        spec = importlib.util.spec_from_file_location("sven_server_inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(module.inventory(ROOT / "steam-refs/sven", SOURCE), json.loads(SNAPSHOT.read_text()))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ is needed for the actual server method fixture")
    def test_actual_ammo_writers(self):
        text = (SOURCE / "dlls/player.cpp").read_text()
        fixture = r'''
#include <assert.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <limits.h>
#define MAX_AMMO_SLOTS 32
#define Q_min(first, second) ((first) < (second) ? (first) : (second))
#define Q_max(first, second) ((first) > (second) ? (first) : (second))
#define ASSERT assert
#define MESSAGE_BEGIN(destination, identifier, origin, recipient) Begin(identifier)
#define MESSAGE_END() End()
#define WRITE_BYTE(value) Write(value, 1)
#define WRITE_LONG(value) Write(value, 4)
struct Packet { int identifier, size; unsigned char bytes[8]; };
static Packet packets[128];
static int count;
static int gmsgAmmoX = 11, gmsgAmmoPickup = 12;
static void Begin(int identifier) { assert(count < 128); packets[count] = {}; packets[count].identifier = identifier; }
static void Write(int value, int width) {
    Packet &packet = packets[count]; assert(packet.size + width <= 8);
    uint32_t bits = (uint32_t)value;
    for(int offset = 0; offset < width; offset++) packet.bytes[packet.size++] = (bits >> (offset * 8)) & 255;
}
static void End() { assert(packets[count].size == 5); count++; }
struct CBasePlayer {
    int m_rgAmmo[32] = {}, m_rgAmmoLast[32] = {};
    void SendAmmoUpdate();
    int GiveAmmo(int amount, const char *name, int maximum);
    int GetAmmoIndex(const char *name) { return strcmp(name, "bad") ? 3 : -1; }
    void TabulateAmmo() {}
};
struct Rules {
    bool allowed = true;
    bool CanHaveAmmo(CBasePlayer *, const char *, int) { return allowed; }
} rules;
static Rules *g_pGameRules = &rules;
static int Read(const Packet &packet) {
    uint32_t bits = 0;
    for(int offset = 0; offset < 4; offset++) bits |= (uint32_t)packet.bytes[offset + 1] << (offset * 8);
    return (int32_t)bits;
}
'''
        fixture += function(text, "void CBasePlayer::SendAmmoUpdate(") + "\n"
        fixture += function(text, "int CBasePlayer::GiveAmmo(") + "\n"
        fixture += r'''
int main() {
    CBasePlayer player;
    player.SendAmmoUpdate(); assert(count == 0);
    player.m_rgAmmo[3] = 10000; player.SendAmmoUpdate();
    assert(count == 1 && packets[0].identifier == gmsgAmmoX && packets[0].bytes[0] == 3 && Read(packets[0]) == 10000);
    player.SendAmmoUpdate(); assert(count == 1);
    player.m_rgAmmo[3] = 0; player.SendAmmoUpdate(); assert(count == 2 && Read(packets[1]) == 0);
    player.m_rgAmmo[31] = INT_MAX; player.SendAmmoUpdate();
    assert(count == 3 && packets[2].bytes[0] == 31 && Read(packets[2]) == INT_MAX);
    assert(player.GiveAmmo(10000, "9mm", 20000) == 3);
    assert(count == 4 && packets[3].identifier == gmsgAmmoPickup && Read(packets[3]) == 10000);
    assert(player.m_rgAmmo[3] == 10000);
    assert(player.GiveAmmo(10000, "9mm", 10005) == 3);
    assert(count == 5 && Read(packets[4]) == 5 && player.m_rgAmmo[3] == 10005);
    assert(player.GiveAmmo(10000, "9mm", 10005) == 3 && count == 5);
    assert(player.GiveAmmo(1, nullptr, 10005) == -1);
    assert(player.GiveAmmo(1, "bad", 10005) == -1);
    rules.allowed = false; assert(player.GiveAmmo(1, "9mm", 20000) == -1 && count == 5);
    rules.allowed = true; gmsgAmmoPickup = 0;
    assert(player.GiveAmmo(1, "9mm", 20000) == 3 && player.m_rgAmmo[3] == 10006 && count == 5);
    player.SendAmmoUpdate(); assert(count == 6 && Read(packets[5]) == 10006);
    puts("Ammo writers: 5-byte payload, full LONG counts, delta suppression, capacity and rejection paths passed.");
}
'''
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "ammo.cpp"
            executable = Path(directory) / "ammo"
            source.write_text(fixture)
            subprocess.run(["clang++", "-std=c++11", "-Wall", "-Wextra", "-Werror",
                            "-fsanitize=undefined", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
