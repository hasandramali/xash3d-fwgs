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


class MultiDamage(unittest.TestCase):
    def test_recorded_native_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["multidamage_contract"]
        self.assertFalse(contract["native_apply_consumes_state"])
        self.assertTrue(contract["native_flags_union_before_target_switch"])
        self.assertEqual(contract["native_switch_flush_attacker"], "inflictor")
        self.assertEqual(contract["entrypoints"]["server.so"]["clear"], "0x0055eafe")

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_accumulator_with_real_handles_and_callback_deletion(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "CBaseEntity *EHANDLE::operator = ("):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/weapons.cpp").read_text()
        start = source.index("MULTIDAMAGE gMultiDamage;")
        actual = source[start:source.index("\n#define TRACER_FREQ", start)] + "\n"
        actual += function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        for signature in ("void ClearMultiDamage(", "void ApplyMultiDamage(", "void AddMultiDamage("):
            actual += function(source, signature) + "\n"
        client = (SOURCE / "dlls/client.cpp").read_text()
        actual += function(client, "void ServerDeactivate(") + "\n"
        actual += function(client, "void ServerActivate(") + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_multidamage.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary)
            (path / "damage.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_METHODS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(path / "damage.cpp"),
                            "-o", str(path / "damage")], check=True)
            subprocess.run([str(path / "damage")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_clear_merge_flush_and_repeat_apply_on_both_binaries(self):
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
            stack, first, second, table, boundary, stop = (0x20008000, 0x20000000, 0x20000100,
                                                         0x20001000, 0x20002000, 0x20003000)
            accumulator = 0x1050eccc if windows else 0xb2d2a8
            entries = (0x102abbe0, 0x102abc00, 0x102abc30) if windows else (0x55eafe, 0x55eb28, 0x55eb76)
            calls = []

            def integer(address, value):
                machine.mem_write(address, struct.pack("<I", value))

            integer(first, table)
            integer(second, table)
            integer(table + 0x54, boundary)
            machine.mem_write(boundary, b"\xc2\x10\x00" if windows else b"\xc3")

            def capture(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                if windows:
                    target = instance.reg_read(x86_const.UC_X86_REG_ECX)
                    inflictor, attacker, amount, flags = struct.unpack("<IIfI", instance.mem_read(pointer + 4, 16))
                else:
                    target, inflictor, attacker, amount, flags = struct.unpack("<IIIfI", instance.mem_read(pointer + 4, 20))
                calls.append((target, inflictor, attacker, amount, flags))

            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=boundary, end=boundary)

            def run(entry, data=b""):
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                integer(stack, stop)
                machine.mem_write(stack + 4, data)
                machine.emu_start(entry, stop, count=1000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

            clear, apply, add = entries
            run(clear)
            self.assertEqual(bytes(machine.mem_read(accumulator, 12)), bytes(12))
            run(apply, struct.pack("<II", 11, 22))
            run(add, struct.pack("<IIfI", 11, 0, 7.0, 4))
            self.assertEqual(calls, [])
            self.assertEqual(bytes(machine.mem_read(accumulator, 12)), bytes(12))
            run(add, struct.pack("<IIfI", 11, first, 4.0, 2))
            run(add, struct.pack("<IIfI", 11, first, 7.0, 8192))
            self.assertEqual(calls, [])
            run(add, struct.pack("<IIfI", 11, second, 3.0, 1))
            self.assertEqual(calls, [(first, 11, 11, 11.0, 8195)])
            run(apply, struct.pack("<II", 11, 22))
            run(apply, struct.pack("<II", 11, 22))
            self.assertEqual(calls[1:], [(second, 11, 22, 3.0, 8195)] * 2)
            self.assertEqual(struct.unpack("<IfI", machine.mem_read(accumulator, 12)), (second, 3.0, 8195))
            run(clear)
            self.assertEqual(bytes(machine.mem_read(accumulator, 12)), bytes(12))


if __name__ == "__main__":
    unittest.main()
