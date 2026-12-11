from pathlib import Path
import hashlib
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE


class Badges(unittest.TestCase):
    def test_api_copies_match(self):
        self.assertEqual((ROOT / "common/sven_badges.h").read_bytes(),
                         (SOURCE / "common/sven_badges.h").read_bytes())

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         (ROOT / "steam-refs/sven/client.dll").is_file(), "Optional original client and Unicorn required")
    def test_native_envelope_and_connection_key_boundaries(self):
        import sys
        import unicorn
        from unicorn import x86_const

        sys.path.insert(0, str(ROOT / "scripts"))
        from sven_server_inventory import Image

        path = ROOT / "steam-refs/sven/client.dll"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6")
        image = Image(path)
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        machine.mem_map(0, 0x1000)
        machine.mem_map(0x10000000, 0x1000000)
        for address, raw, size in image.regions:
            if size:
                machine.mem_write(address, image.data[raw:raw + size])
        machine.mem_map(0x20000000, 0x40000)
        machine.mem_map(0x30000000, 0x20000)
        hud, viewport, table = 0x20001000, 0x20004000, 0x20006000
        stack, stop, digest_call, level_call = 0x2003e000, 0x2003f000, 0x2003f020, 0x2003f040
        expected = b"1\nFixture server\n123456\nstadium4\nfixture"
        iv, ciphertext, encrypted_digest = bytes(range(32)), bytes(range(80)), bytes(reversed(range(32)))
        packet = struct.pack("<II", 68, 32) + iv + struct.pack("<I", 80) + ciphertext
        packet += struct.pack("<I", 32) + encrypted_digest
        cursor, heap, decoded, calls = 0, 0x30000000, [], []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def string(address):
            return bytes(machine.mem_read(address, 1024)).split(b"\0", 1)[0]

        def boundary(instance, address, size, data):
            nonlocal cursor, heap
            calls.append(hex(address))
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<8I", instance.mem_read(current + 4, 32))
            result, popped = 0, 0
            if address == 0x10045790:
                result = struct.unpack_from("<I", packet, cursor)[0]
                cursor += 4
            elif address == 0x100456c0:
                result = packet[cursor]
                cursor += 1
            elif address == 0x100e8493:
                self.assertLessEqual(arguments[0], 2048)
                result = heap
                heap += (arguments[0] + 31) & ~15
            elif address == 0x100e9bb0:
                instance.mem_write(arguments[0], bytes([arguments[1] & 255]) * arguments[2])
                result = arguments[0]
            elif address == digest_call:
                result = 32
            elif address == level_call:
                result = 0x20009000
            elif address == 0x10076030:
                self.assertEqual(arguments[1:2], (68,))
                self.assertEqual(arguments[3:4], (32,))
                self.assertEqual(arguments[5:6], (80,))
                self.assertEqual(bytes(instance.mem_read(arguments[2], 32)), iv)
                self.assertEqual(bytes(instance.mem_read(arguments[4], 80)), ciphertext)
                self.assertEqual(bytes(instance.mem_read(arguments[6], 32)), encrypted_digest)
                decoded.append(True)
                result, popped = 1, 28
            elif address == 0x1005cd30:
                self.assertEqual(string(arguments[0]), b"maps/stadium4.bsp")
                instance.mem_write(arguments[1], b"stadium4\0")
            elif address == 0x10032ee0:
                self.assertEqual(string(arguments[1]), b"%u\n%s\n%u\n%s\n%s")
                output = b"%d\n%s\n%d\n%s\n%s" % (arguments[2], string(arguments[3]),
                           arguments[4], string(arguments[5]), string(arguments[6]))
                self.assertEqual(output, expected)
                instance.mem_write(arguments[0], output + b"\0")
                result = len(output)
            elif address == 0x10075d20:
                self.assertEqual(string(arguments[1]), expected)
                self.assertEqual(arguments[2], len(expected))
                destination = struct.unpack("<I", instance.mem_read(arguments[0], 4))[0]
                instance.mem_write(destination, hashlib.sha256(expected).digest())
                result, popped = 1, 12
            elif address == 0x100e84a1:
                result = instance.reg_read(x86_const.UC_X86_REG_EAX)
            elif address not in (0x100e849c, 0x100e84a1, 0x100fbffb):
                self.fail(f"Unexpected native boundary {address:#x}")
            instance.reg_write(x86_const.UC_X86_REG_EAX, result)
            instance.reg_write(x86_const.UC_X86_REG_EDX, 0)
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + popped)

        addresses = (0x10045790, 0x100456c0, 0x100e8493, 0x100e849c, 0x100e9bb0,
                     0x100e84a1, 0x10076030, 0x100fbffb, 0x1005cd30,
                     0x10032ee0, 0x10075d20, digest_call, level_call)
        for address in addresses:
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        write(hud + 0x22c8 + 0x200, table)
        write(table + 0x20, digest_call)
        write(stack, stop, 0x20008000)
        machine.reg_write(x86_const.UC_X86_REG_ECX, hud + 0x22c8)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.emu_start(0x10076ee0, stop, count=20000)
        self.assertEqual(cursor, len(packet))
        self.assertEqual(decoded, [True])
        write(hud + 0x20, 1, 123456)
        machine.mem_write(hud + 0x28, b"fixture\0")
        write(0x101f8990, viewport)
        machine.mem_write(viewport + 0x1434, b"Fixture server\0")
        machine.mem_write(0x20009000, b"maps/stadium4.bsp\0")
        write(0x101f8ac0, level_call)
        write(stack, stop, 1, 0)
        calls.clear()
        machine.reg_write(x86_const.UC_X86_REG_ECX, hud)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.emu_start(0x10031530, stop, count=20000)
        result = machine.reg_read(x86_const.UC_X86_REG_EAX)
        self.assertEqual(bytes(machine.mem_read(result, 32)), hashlib.sha256(expected).digest(), calls)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_client_failure_and_lifecycle_isolation(self):
        source = (SOURCE / "cl_dll/sven_badges.cpp").read_text()
        source = "\n".join(line for line in source.splitlines() if not line.startswith("#include"))
        fixture = r'''
#include <cassert>
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <string>
#include "sven_badges.h"
#define USE_VGUI 1
#define MAX_PLAYERS 32
struct Extra { unsigned char privilege=0; int health=100,armor=25; };
static Extra g_PlayerExtraInfo[33];
static const char *names[33]={};
static char identities[33][16]={};
struct hud_player_info_t { const char *name=nullptr; };
static void GetPlayerInfo(int player,hud_player_info_t *info) { info->name=names[player]; }
static bool Unique(int player,const char *output) { memcpy((void *)output,identities[player],16); return true; }
static const char *Level() { return "maps/stadium4.bsp"; }
static struct { bool (*GetPlayerUniqueID)(int,const char *)=Unique; const char *(*pfnGetLevelName)()=Level; } gEngfuncs;
static struct Viewport {
    char m_szServerName[64]="Fixture server";
    int updates=0;
    void UpdateOnPlayerInfo() { updates++; }
} viewport;
static Viewport *gViewPort=&viewport;
static int decodeCalls;
static int mode;
static std::string expectedContext="1\nFixture server\n123456\nstadium4\nfixture";
static int Decode(const char *context,const void *,int,sven_badge_record_t *record) {
    decodeCalls++;
    assert(context==expectedContext);
    record->player=mode==2 ? 99 : 7; record->role=mode==3 ? 9 : 3;
    return mode!=1;
}
static sven_badge_api_t api={sizeof(api),1,Decode};
static bool supported=true;
static void *NativeObject(const char *name) { assert(!strcmp(name,SVEN_BADGE_API_NAME)); return supported ? &api : nullptr; }
static struct Mobile { void *(*pfnGetNativeObject)(const char *)=NativeObject; } mobile;
static Mobile *gMobileEngfuncs=&mobile;
'''
        fixture += source
        fixture += r'''
int main() {
    unsigned char info[]={1,64,226,1,0,'f','i','x','t','u','r','e',0};
    unsigned char message[]={1};
    names[7]="Donor"; identities[7][0]=1;
    SvenBadges_Reset(); SvenBadges_Receive(message,1); assert(decodeCalls==0);
    SvenBadges_ServerInfo(info,sizeof(info)); SvenBadges_Receive(message,1);
    assert(g_PlayerExtraInfo[7].privilege==3 && viewport.updates==1);
    SvenBadges_ServerInfo(info,sizeof(info)); SvenBadges_Validate(7);
    assert(g_PlayerExtraInfo[7].privilege==3);
    for(mode=1;mode<=3;mode++) {
        SvenBadges_Receive(message,1); assert(g_PlayerExtraInfo[7].privilege==3);
    }
    supported=false; int before=decodeCalls;
    SvenBadges_Receive(message,1); assert(decodeCalls==before);
    supported=true; api.version=2; SvenBadges_Receive(message,1); assert(decodeCalls==before);
    api.version=1; api.size=0; SvenBadges_Receive(message,1); assert(decodeCalls==before);
    api.size=sizeof(api); mode=0;
    SvenBadges_Receive(nullptr,1); SvenBadges_Receive(message,-1);
    SvenBadges_Receive(message,2049); assert(decodeCalls==before);
    names[7]="Replacement"; SvenBadges_Validate(7); assert(!g_PlayerExtraInfo[7].privilege);
    SvenBadges_Receive(message,1); assert(g_PlayerExtraInfo[7].privilege==3);
    identities[7][0]=2; SvenBadges_Validate(7); assert(!g_PlayerExtraInfo[7].privilege);
    SvenBadges_Receive(message,1); assert(g_PlayerExtraInfo[7].privilege==3);
    names[7]=nullptr; SvenBadges_Validate(7); assert(!g_PlayerExtraInfo[7].privilege);
    names[7]="Donor"; SvenBadges_Receive(message,1);
    info[1]++; SvenBadges_ServerInfo(info,sizeof(info)); assert(!g_PlayerExtraInfo[7].privilege);
    SvenBadges_Reset(); assert(!g_PlayerExtraInfo[7].privilege);
    info[1]--; SvenBadges_ServerInfo(info,sizeof(info)); SvenBadges_Reset();
    SvenBadges_Receive(message,1); assert(g_PlayerExtraInfo[7].privilege==3);
    char longName[128]; memset(longName,'N',127); longName[127]=0;
    expectedContext="1\n"+std::string(longName)+"\n123456\nstadium4\nfixture";
    SvenBadges_ServerName(longName,sizeof(longName)); SvenBadges_Reset();
    SvenBadges_Receive(message,1); assert(g_PlayerExtraInfo[7].privilege==3);
    SvenBadges_ServerName(nullptr,128); SvenBadges_ServerName(longName,127);
    SvenBadges_Receive(message,1); assert(g_PlayerExtraInfo[7].privilege==3);
    unsigned char empty[]={0,0,0,0,0,0}; SvenBadges_ServerInfo(empty,sizeof(empty));
    before=decodeCalls; SvenBadges_Receive(message,1); assert(decodeCalls==before);
    for(int length=0;length<6;length++) SvenBadges_ServerInfo(info,length);
    SvenBadges_ServerInfo(nullptr,10); SvenBadges_Validate(-1); SvenBadges_Validate(33);
    for(auto &extra:g_PlayerExtraInfo) assert(extra.health==100 && extra.armor==25);
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "client.cpp"
            executable = Path(directory) / "client"
            path.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I" + str(ROOT / "common"),
                            str(path), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)

    @unittest.skipUnless(shutil.which("clang") and shutil.which("pkg-config"), "clang/OpenSSL development files required")
    def test_actual_bundled_crypto_decoder(self):
        crypto = ROOT / "3rdparty/mbedtls/mbedtls/tf-psa-crypto"
        if not crypto.is_dir():
            self.skipTest("Bundled crypto submodule not available")
        probe = subprocess.run(["pkg-config", "--cflags", "--libs", "openssl"],
                               capture_output=True, text=True)
        if probe.returncode:
            self.skipTest("OpenSSL development files are an optional independent reference")
        include_dirs = [ROOT / "common", ROOT / "3rdparty/mbedtls", crypto / "include",
                        crypto / "drivers/builtin/include", crypto / "drivers/builtin/src",
                        crypto / "core", crypto / "utilities", crypto / "platform",
                        crypto / "extras", crypto / "dispatch"]
        sources = [ROOT / "engine/common/sven_badges.c",
                   ROOT / "scripts/tests/fixtures/sven_badges.c"]
        sources += [crypto / "drivers/builtin/src" / name for name in
                    ("gcm.c", "aes.c", "aesce.c", "aesni.c", "sha256.c", "block_cipher.c",
                     "cipher.c", "cipher_wrap.c", "aria.c", "camellia.c", "chacha20.c",
                     "chacha20_neon.c", "chachapoly.c", "poly1305.c", "ccm.c")]
        sources += [crypto / "utilities/constant_time.c", crypto / "platform/platform_util.c"]
        with tempfile.TemporaryDirectory() as directory:
            executable = Path(directory) / "badges"
            command = ["clang", "-std=c11", "-DXASH_MBEDTLS=1", "-ffunction-sections",
                       "-fdata-sections", "-Wl,--gc-sections", "-fsanitize=address,undefined",
                       "-fno-sanitize-recover=all",
                       '-DTF_PSA_CRYPTO_USER_CONFIG_FILE="xash_psa_config.h"']
            command += ["-I" + str(path) for path in include_dirs]
            subprocess.run(command + list(map(str, sources)) + probe.stdout.split() +
                           ["-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
