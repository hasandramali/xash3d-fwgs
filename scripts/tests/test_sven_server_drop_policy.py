import importlib.util
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function
import test_sven_server_uzi_native as uzi_native


class NamedDropPolicy(unittest.TestCase):
    machine = uzi_native.UziNative.machine
    policies = (-2, -1, -0.5, 0, 0.9, 1, 1.9, 2147483520.0, 2147483648.0,
                float("nan"), float("inf"), -float("inf"))
    names = (None, "", "weapon_shockrifle", "WEAPON_SHOCKRIFLE", "weapon_minigun", "weapon_uzi", "custom_weapon")

    @staticmethod
    def expected(name, policy):
        import math
        return (not name or name.lower() == "weapon_shockrifle" or
                (math.isfinite(policy) and -1 < policy < 2147483648.0 and
                 (policy >= 1 or name.lower() == "weapon_minigun")))

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file()
                             for name in ("server.so", "server.dll")),
                         "Optional pinned originals and Unicorn required")
    def test_paired_native_named_drop_gate(self):
        import unicorn
        from unicorn import x86_const

        for binary in ("server.dll", "server.so"):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            owner, callbacks, text, cvar = 0x20001000, 0x20007000, 0x20008000, 0x20009000
            stack, stop = 0x2001e000, 0x2001f000
            lookup = 0x10200a20 if windows else 0x4a3ca6
            compare = 0x103a6395 if windows else 0xced48
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def string(address):
                result = bytearray()
                for offset in range(128):
                    value = bytes(machine.mem_read(address + offset, 1))
                    if value == b"\x00":
                        return result.decode("ascii")
                    result.extend(value)
                self.fail("Unterminated test string")

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<II", instance.mem_read(current + 4, 8))
                cleanup = 0
                if address == compare:
                    result = int(string(arguments[0]).lower() != string(arguments[1]).lower())
                elif address == callbacks:
                    self.assertEqual(string(arguments[0]), "mp_dropweapons")
                    calls.append("policy")
                    result = cvar
                else:
                    calls.append("lookup")
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], owner)
                    result = 0
                    cleanup = 4 if windows else 0
                instance.reg_write(x86_const.UC_X86_REG_EAX, result)
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(0x104f9ea0 if windows else 0xb27e80 + 0x1d0, callbacks)
            for address in (lookup, compare, callbacks):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for name in self.names:
                for policy in self.policies:
                    with self.subTest(binary=binary, name=name, policy=policy):
                        calls.clear()
                        machine.mem_write(text, (name or "").encode() + b"\x00")
                        machine.mem_write(cvar + 12, struct.pack("<f", policy))
                        name_pointer = 0 if name is None else text
                        write(stack, stop, name_pointer) if windows else write(stack, stop, owner, name_pointer)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, owner)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                        machine.emu_start(0x10200ca0 if windows else 0x4a41e2, stop, count=500)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        self.assertEqual("lookup" in calls, self.expected(name, policy))
                        self.assertEqual("policy" in calls, bool(name and name.lower() != "weapon_shockrifle"))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_portable_policy_under_sanitizers(self):
        actual = function((SOURCE / "dlls/player.cpp").read_text(), "static BOOL SvenCanDropNamedWeapon(")
        cases = []
        for name in self.names:
            for policy in self.policies:
                if policy != policy:
                    literal = "std::numeric_limits<float>::quiet_NaN()"
                elif policy == float("inf"):
                    literal = "std::numeric_limits<float>::infinity()"
                elif policy == -float("inf"):
                    literal = "-std::numeric_limits<float>::infinity()"
                else:
                    literal = f"{float(policy)}f"
                argument = "nullptr" if name is None else f'"{name}"'
                cases.append(f"policy={literal}; assert(bool(SvenCanDropNamedWeapon({argument}))=={str(self.expected(name, policy)).lower()});")
        translation = """
#include <cassert>
#include <cmath>
#include <cstring>
#include <strings.h>
#include <limits>
#define BOOL int
#define TRUE 1
#define FALSE 0
#define stricmp strcasecmp
float policy=1;
float CVAR_GET_FLOAT(const char *name){assert(!std::strcmp(name,"mp_dropweapons"));return policy;}
""" + actual + "\nint main(){\n" + "\n".join(cases) + "\n}\n"
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / "test.cpp"
            source.write_text(translation)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(folder / "test")],
                           check=True, capture_output=True, text=True)
            subprocess.run([str(folder / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
