import hashlib
import importlib.util
from pathlib import Path
import struct
import subprocess
import unittest

from test_sven_server_foundations import ROOT


def compare_eagle_idle(case, executable):
    import unicorn
    from unicorn import x86_const

    spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    path = ROOT / "steam-refs/sven/server.dll"
    case.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES["server.dll"])
    image = module.Image(path)
    machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
    machine.mem_map(0x10000000, 0x1000000)
    for address, raw, size in image.regions:
        if size:
            machine.mem_write(address, image.data[raw:raw + size])
    machine.mem_map(0x20000000, 0x10000)
    weapon, owner, edict, table = 0x20000000, 0x20001000, 0x20002000, 0x20003000
    clock, random, animation, stop, stack = 0x20004000, 0x20004004, 0x20005000, 0x20006000, 0x2000f000

    def integer(address, value):
        machine.mem_write(address, struct.pack("<I", value))

    integer(weapon, table)
    integer(weapon + 0x1a4, edict)
    integer(weapon + 0x1a8, 9)
    integer(edict + 4, 9)
    integer(edict + 0x7c, owner)
    integer(table + 0x24c, 0x102a9cc0)
    integer(table + 0x250, animation)
    machine.mem_write(0x1013bca0, b"\xc3")
    machine.mem_write(0x10204750, b"\xc2\x08\x00")
    machine.mem_write(0x1026c880, b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
    machine.mem_write(0x1026c7d0, b"\xd9\x05" + struct.pack("<I", random) + b"\xc3")
    machine.mem_write(animation, b"\xc2\x0c\x00")
    captured = []

    def capture(instance, address, size, data):
        pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
        captured.append(struct.unpack("<III", instance.mem_read(pointer + 4, 12)))

    machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=animation, end=animation)
    for world_time in (0.0, 1234.0):
        for sample in (0.0, 0.19999999, 0.2, 0.25, 0.29999998, 0.3, 0.45,
                       0.59999996, 0.6, 0.7, 0.79999995, 0.8, 0.9, 1.0):
            integer(stack, stop)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
            machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
            machine.mem_write(clock, struct.pack("<f", world_time))
            machine.mem_write(random, struct.pack("<f", sample))
            machine.mem_write(weapon + 0x1e8, struct.pack("<f", -1))
            captured.clear()
            machine.emu_start(0x1013b990, stop, count=2000)
            case.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            case.assertEqual(len(captured), 1)
            native_timer = struct.unpack("<f", machine.mem_read(weapon + 0x1e8, 4))[0]
            output = subprocess.check_output([str(executable), world_time.hex(), sample.hex()], text=True).split()
            case.assertEqual(int(output[0]), captured[0][0])
            case.assertAlmostEqual(float.fromhex(output[1]), native_timer, delta=0.00025)


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                     "Optional pinned binaries and Unicorn required")
class EagleReference(unittest.TestCase):
    def test_native_prediction_writers_preserve_common_fields(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for binary, entry, owner_offset, ammo_offset, reserve_offset, laser_offset in (
                ("server.dll", 0x1013bf20, 0x1a4, 0x1ec, 0x918, 0x22c),
                ("server.so", 0x346802, 0x1b4, 0x1f8, 0x924, 0x238)):
            path = ROOT / "steam-refs/sven" / binary
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES[binary])
            image = module.Image(path)
            machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
            start = 0x10000000 if binary.endswith("dll") else 0x10000
            machine.mem_map(start, 0x1000000)
            for address, raw, size in image.regions:
                if size and address >= start:
                    machine.mem_write(address, image.data[raw:raw + size])
            machine.mem_map(0x20000000, 0x10000)
            weapon, owner, edict, output = 0x20000000, 0x20001000, 0x20002000, 0x20003000
            stack, stop = 0x2000f000, 0x20004000

            def integer(address, value):
                machine.mem_write(address, struct.pack("<I", value))

            integer(weapon + owner_offset, edict)
            integer(weapon + owner_offset + 4, 9)
            integer(edict + 4, 9)
            integer(edict + 0x7c, owner)
            for ammo in (0, 7, 31):
                for installed in (0, 1):
                    integer(weapon + ammo_offset, ammo)
                    integer(owner + reserve_offset + ammo * 4, 17 + ammo)
                    machine.mem_write(weapon + laser_offset, bytes([installed]))
                    before = bytes([0xa5]) * 88
                    machine.mem_write(output, before)
                    integer(stack, stop)
                    if binary.endswith("dll"):
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        integer(stack + 4, output)
                    else:
                        integer(stack + 4, weapon)
                        integer(stack + 8, output)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(entry, stop, count=200)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    result = bytes(machine.mem_read(output, 88))
                    self.assertEqual(struct.unpack_from("<iii", result, 0x38), (ammo, 17 + ammo, installed))
                    self.assertEqual(result[:0x38], before[:0x38])
                    self.assertEqual(result[0x44:], before[0x44:])
