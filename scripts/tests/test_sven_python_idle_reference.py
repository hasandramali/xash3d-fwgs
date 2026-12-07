import hashlib
import importlib.util
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


@unittest.skipUnless(importlib.util.find_spec("unicorn") and shutil.which("clang++") and
                     (ROOT / "steam-refs/sven/server.dll").is_file(),
                     "Optional pinned binary, Unicorn and clang++ required")
class PythonIdleReference(unittest.TestCase):
    def test_idle_against_x86_reference_with_stubbed_engine_calls(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        path = ROOT / "steam-refs/sven/server.dll"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES["server.dll"])
        image = module.Image(path)
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        machine.mem_map(0x10000000, 0x1000000)
        for start, raw, size in image.regions:
            if size:
                machine.mem_write(start, image.data[raw:raw + size])
        machine.mem_map(0x20000000, 0x20000)
        weapon, player, edict, table = 0x20000000, 0x20001000, 0x20002000, 0x20004000
        clock, random, animation, stop, stack = 0x20005000, 0x20005004, 0x20006020, 0x20006080, 0x2001f000

        def integer(address, value):
            machine.mem_write(address, struct.pack("<I", value))

        integer(weapon, table)
        integer(weapon + 0x1a4, edict)
        integer(weapon + 0x1a8, 9)
        integer(edict + 4, 9)
        integer(edict + 0x7c, player)
        integer(table + 0x24c, 0x102a9cc0)
        integer(table + 0x250, animation)
        integer(stack, stop)
        machine.mem_write(0x1026c880, b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
        machine.mem_write(0x1026c7d0, b"\xd9\x05" + struct.pack("<I", random) + b"\xc3")
        machine.mem_write(0x10204750, b"\xc2\x08\x00")
        machine.mem_write(animation, b"\xc2\x0c\x00")
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
        initial = machine.context_save()
        captured = []

        def capture(instance, address, size, data):
            pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
            captured.append(struct.unpack("<III", instance.mem_read(pointer + 4, 12)))

        machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=animation, end=animation)
        source = (SOURCE / "dlls/python.cpp").read_text()
        actual = function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultReload(")
        actual += "\n" + function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::StartReload(")
        for signature in ("static BOOL PythonClassicModels(", "void CPython::Precache(",
                          "void CPython::Spawn(", "BOOL CPython::Deploy(", "void CPython::Holster(",
                          "void CPython::SecondaryAttack(", "void CPython::Reload(", "void CPython::WeaponIdle("):
            actual += "\n" + function(source, signature)
        fixture = (ROOT / "scripts/tests/fixtures/sven_python_control.cpp").read_text().replace("ACTUAL_METHODS", actual)
        samples = (0.0, 0.2, 0.39999998, 0.4, 0.5, 0.75, 0.75000006, 0.85, 0.9, 0.9000001, 1.0)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-DCLIENT_DLL=0", f"-DCLIENT_WEAPONS={prediction}", str(folder / "test.cpp"),
                                "-o", str(folder / "test")], check=True)
                for world_time in (0.0, 1234.0):
                    timebase = 0.0 if prediction else world_time
                    for sample in samples:
                        machine.context_restore(initial)
                        machine.mem_write(clock, struct.pack("<f", timebase))
                        machine.mem_write(random, struct.pack("<f", sample))
                        machine.mem_write(weapon + 0x1e8, struct.pack("<f", -1))
                        captured.clear()
                        machine.emu_start(0x10228960, stop, count=2000)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        self.assertEqual(len(captured), 1)
                        native_timer = struct.unpack("<f", machine.mem_read(weapon + 0x1e8, 4))[0]
                        output = subprocess.check_output([str(folder / "test"), world_time.hex(), sample.hex()], text=True).split()
                        self.assertEqual(int(output[0]), captured[0][0])
                        self.assertEqual(captured[0][1:], (0, 0))
                        self.assertEqual(int(output[2]), prediction)
                        self.assertEqual(int(output[3]), 0)
                        self.assertAlmostEqual(float.fromhex(output[1]), native_timer, delta=0.00025)
