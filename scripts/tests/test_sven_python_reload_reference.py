import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class PythonReloadReference(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_existing_client_reader_resolves_reload_without_shell_effects(self):
        actual = function((SOURCE / "cl_dll/ev_hldm.cpp").read_text(), "void EV_ClCheck( event_args_t *args )")
        fixture = r'''
#include <cassert>
#include <cstdio>
#include <string>
typedef float vec3_t[3];
struct event_args_t {int entindex=3,iparam1=2,iparam2=1,bparam2=0;
    float fparam1=4,fparam2=0.85f; vec3_t angles={},origin={},velocity={};};
enum {YAW=1,TE_BOUNCE_SHOTSHELL=1};
struct HUD {bool m_bClassicMode=false;} gHUD;
int sounds=0,shells=0;
std::string sample;
struct API {
    int EV_FindModelIndex(const char *) {++shells;return 0;}
    void EV_PlaySound(int player,float *,int channel,const char *path,float volume,
                      float attenuation,int flags,int pitch) {
        assert(player==3 && channel==1 && volume==0.85f && attenuation==0.8f);
        assert(flags==0 && pitch==94); ++sounds; sample=path;
    }
} api;
struct Engine {API *pEventAPI=&api;int pfnRandomLong(int low,int){return low;}} gEngfuncs;
void AngleVectors(float *,float *,float *,float *) {}
template<typename... Args> void EV_GetDefaultShellInfo(Args...) {++shells;}
template<typename... Args> void EV_EjectBrass(Args...) {++shells;}
ACTUAL_METHOD
int main() {
    event_args_t args;
    EV_ClCheck(&args); assert(sounds==1 && shells==0 && sample=="weapons/357_reload1.wav");
    gHUD.m_bClassicMode=true;
    EV_ClCheck(&args); assert(sounds==2 && shells==0 && sample=="hlclassic/weapons/357_reload1.wav");
}
'''.replace("ACTUAL_METHOD", actual)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    def test_classic_paths_and_reload_event_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["python_control_contract"]
        self.assertEqual(contract["models"]["server.dll"], contract["models"]["server.so"])
        self.assertEqual(contract["models"]["server.dll"], {
            "world": "models/w_357.mdl", "classic_world": "models/hlclassic/w_357.mdl",
            "view": "models/v_357.mdl", "classic_view": "models/hlclassic/v_357.mdl",
            "player": "models/p_357.mdl", "classic_player": "models/hlclassic/p_357.mdl"})
        self.assertEqual(contract["reload_event"], "events/clcheck.sc")
        self.assertEqual(contract["reload_pose_helper"], "0x102aa980")

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_reload_event_after_success_only_on_both_binaries(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for binary in ("server.dll", "server.so"):
            windows = binary.endswith("dll")
            path = ROOT / "steam-refs/sven" / binary
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES[binary])
            image = module.Image(path)
            machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
            start = 0x10000000 if windows else 0x10000
            machine.mem_map(start, 0x1000000)
            for address, raw, size in image.regions:
                if size and address >= start:
                    machine.mem_write(address, image.data[raw:raw + size])
            machine.mem_map(0x20000000, 0x10000)
            weapon, owner, edict, variables = 0x20000000, 0x20001000, 0x20002000, 0x20003000
            random, playback, volume = 0x20004000, 0x20004010, 0x20004020
            stop, stack = 0x20004030, 0x2000f000

            def integer(address, value):
                machine.mem_write(address, struct.pack("<I", value))

            owner_offset = 0x1a4 if windows else 0x1b4
            integer(weapon + owner_offset, edict)
            integer(weapon + owner_offset + 4, 9)
            integer(edict + 4, 9)
            integer(edict + 0x7c, owner)
            integer(owner + 4, variables)
            integer(variables + 0x208, edict)
            reload = 0x102aa4d0 if windows else 0x560dc6
            pose = 0x102aa980 if windows else 0x55bbde
            integer(0x104f9e3c if windows else 0xb27fec, random)
            integer(0x104f9ebc if windows else 0xb2806c, playback)
            machine.mem_write(0x1050ac98 if windows else 0xb2d2a0, struct.pack("<H", 23))
            machine.mem_write(random, b"\xd9\x05" + struct.pack("<I", volume) + b"\xc3")
            machine.mem_write(playback, b"\xc3")
            machine.mem_write(pose, b"\xc3")
            machine.mem_write(reload, b"\xc2\x10\x00" if windows else b"\xc3")
            calls = []

            def capture(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                if address == reload:
                    offset = 4 if windows else 8
                    args = struct.unpack("<IIfI", instance.mem_read(pointer + offset, 16))
                    self.assertEqual(args, (6, 3, 2.5, 0))
                    instance.reg_write(x86_const.UC_X86_REG_EAX, success)
                    calls.append("reload")
                elif address == playback:
                    args = struct.unpack("<IIIfIIffIIII", instance.mem_read(pointer + 4, 48))
                    self.assertEqual(args[:4], (1, edict, 23, 1.5))
                    self.assertEqual(args[6], 4)
                    self.assertAlmostEqual(args[7], current_volume, places=6)
                    self.assertEqual(args[8:], (2, 1, 0, 0))
                    calls.append("sound")
                elif address == pose:
                    calls.append("pose")

            for address in (reload, playback, pose):
                machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=address, end=address)
            for success in (0, 1):
                for current_volume in (0.8, 0.85, 0.9):
                    calls.clear()
                    integer(stack, stop)
                    integer(stack + 4, weapon)
                    machine.mem_write(volume, struct.pack("<f", current_volume))
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                    machine.emu_start(0x10228890 if windows else 0x4b5762, stop, count=2000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    self.assertEqual(calls, ["reload", "sound", "pose"] if success else ["reload"])
