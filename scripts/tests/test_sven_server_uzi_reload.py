import hashlib
import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                     "Optional pinned originals and Unicorn required")
class UziReloadReference(unittest.TestCase):
    def test_native_reload_start_and_two_phase_timeline(self):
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
            image_base = 0x10000000 if windows else 0x10000
            machine.mem_map(image_base, 0x1000000)
            for address, raw, size in image.regions:
                if size and address >= image_base:
                    machine.mem_write(address, image.data[raw:raw + size])
            machine.mem_map(0x20000000, 0x20000)
            weapon, variables, owner, edict = 0x20001000, 0x20002000, 0x20003000, 0x20005000
            player_variables, table, clock = 0x20006000, 0x20007000, 0x20008000
            animation, decrement = 0x20009000, 0x20009020
            registry, stack, stop = 0x20010000, 0x2001e000, 0x2001f000
            clip = 0x1f4 if windows else 0x200
            ammo_index = 0x1ec if windows else 0x1f8
            ammo = owner + (0x918 if windows else 0x924) + 4
            gate = owner + (0x490 if windows else 0x4a4)
            idle = weapon + (0x1e8 if windows else 0x1f4)
            queued = weapon + (0x228 if windows else 0x234)
            phase = weapon + (0x22c if windows else 0x238)
            reloading = weapon + (0x208 if windows else 0x214)
            captured = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floating(address, value):
                machine.mem_write(address, struct.pack("<f", value))

            def bits(value):
                return struct.unpack("<I", struct.pack("<f", value))[0]

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def scalar(address):
                return struct.unpack("<f", machine.mem_read(address, 4))[0]

            def call(address, *arguments):
                write(stack, stop, *arguments) if windows else write(stack, stop, weapon, *arguments)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                machine.emu_start(address, stop, count=10000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

            def capture(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                offset = 4 if windows else 8
                captured.append(struct.unpack("<III", instance.mem_read(pointer + offset, 12)))

            write(weapon, table, variables)
            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict + 4, 9)
            write(edict + 0x7c, owner)
            write(owner + 4, player_variables)
            write(weapon + ammo_index, 1)
            write(weapon + (0x1b4 if windows else 0x1c4), 17)
            machine.mem_write(weapon + (0x210 if windows else 0x21c), b"\x01")
            write(table + (0x250 if windows else 0x254), animation)
            write(table + (0x280 if windows else 0x284), decrement)
            machine.mem_write(animation, b"\xc2\x0c\x00" if windows else b"\xc3")
            machine.mem_write(decrement, b"\x31\xc0\xc3")
            machine.mem_write(0x1026c880 if windows else 0x544680,
                              b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
            machine.mem_write(0x101fe470 if windows else 0x49c50c,
                              b"\xc2\x08\x00" if windows else b"\xc3")
            if windows:
                write(0x1050acd4 + 17 * 60, 32)
                seeds = {}
                for seed in range(256):
                    multiplier = (integer(0x104ed550 + ((seed + 1) & 255) * 4) * 0x10dcd) & 0xffffffff
                    selected = 10 + ((integer(0x104ed550 + (multiplier & 255) * 4) + 1 + multiplier) & 1)
                    seeds.setdefault(selected, seed)
                self.assertEqual(set(seeds), {10, 11})
            else:
                write(0xb13eb8, registry)
                write(registry + 17 * 60 + 0x2c, 32)
                machine.mem_write(0x5446d8, b"\x31\xc0\xc3")
            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=animation, end=animation)
            now = 0.0 if windows else 100.0
            floating(clock, now)
            for stored in (0, 1, 16, 31, 32):
                for reserve in (0, 1, 32, 64):
                    write(ammo, reserve)
                    write(weapon + clip, 7, stored)
                    machine.mem_write(reloading, b"\x00")
                    captured.clear()
                    call(0x102aa390 if windows else 0x560ce8, 32, 11, bits(1.8), 3, stored, 1)
                    accepted = stored < 32 and reserve > 0
                    self.assertEqual(bool(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255), accepted)
                    self.assertEqual(captured, [(11, 0, 3)] if accepted else [])
                    self.assertEqual(integer(ammo), reserve)
                    self.assertEqual((integer(weapon + clip), integer(weapon + clip + 4)), (7, stored))
                    if accepted:
                        self.assertAlmostEqual(scalar(gate), now + 1.8, places=4)
                        self.assertAlmostEqual(scalar(idle), now + 3, places=4)
                        self.assertEqual(integer(variables + 0x114), 3)
            for first in (10, 11):
                if windows:
                    write(owner + 0x61c, seeds[first])
                else:
                    machine.mem_write(0x5446d8, b"\xb8" + struct.pack("<I", first - 10) + b"\xc3")
                    machine.ctl_remove_cache(0x5446d8, 0x5446de)
                for reserve in (1, 31, 32, 33, 64):
                    for buttons in (0, 1, 2048):
                        floating(clock, now)
                        write(weapon + clip, 0, 0)
                        write(ammo, reserve)
                        write(player_variables + 0x180, buttons)
                        write(weapon + (0x240 if windows else 0x24c), 12)
                        write(queued, 0xffffffff)
                        captured.clear()
                        call(0x10274ac0 if windows else 0x553372, 32, 12, bits(1.8), 0)
                        self.assertEqual(captured, [(first, 0, 0)])
                        self.assertEqual(integer(phase), first)
                        self.assertEqual(integer(queued), 21 - first)
                        floating(gate, 1 if windows else now + 1)
                        call(0x10274870 if windows else 0x5521fc)
                        self.assertEqual((integer(weapon + clip), integer(weapon + clip + 4)), (0, 0))
                        floating(gate, now)
                        call(0x10274870 if windows else 0x5521fc)
                        expected = [0, 0]
                        expected[first - 10] = min(32, reserve)
                        self.assertEqual((integer(weapon + clip), integer(weapon + clip + 4)), tuple(expected))
                        remaining = max(reserve - 32, 0)
                        self.assertEqual(integer(ammo), remaining)
                        if buttons:
                            self.assertEqual(machine.mem_read(reloading, 1), b"\x00")
                            self.assertEqual(len(captured), 1)
                        elif remaining:
                            self.assertEqual(captured[-1], (21 - first, 1, 0))
                            self.assertAlmostEqual(scalar(gate), now + 1.8, places=4)
                            self.assertEqual(integer(queued), 0xffffffff)
                            floating(gate, now)
                            call(0x10274870 if windows else 0x5521fc)
                            expected[11 - first] = min(32, remaining)
                            self.assertEqual((integer(weapon + clip), integer(weapon + clip + 4)), tuple(expected))
                            self.assertEqual(integer(ammo), max(remaining - 32, 0))
                            self.assertEqual(machine.mem_read(reloading, 1), b"\x00")
                        else:
                            self.assertEqual(integer(queued), 0xffffffff)
                            call(0x10274870 if windows else 0x5521fc)
                            self.assertEqual(machine.mem_read(reloading, 1), b"\x00")
                        before = (integer(weapon + clip), integer(weapon + clip + 4), integer(ammo))
                        call(0x10274870 if windows else 0x5521fc)
                        self.assertEqual((integer(weapon + clip), integer(weapon + clip + 4), integer(ammo)), before)
