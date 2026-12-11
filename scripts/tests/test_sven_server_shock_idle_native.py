import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockIdleNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_idle_stop_decay_deadline_random_animation_both_binaries(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, stop_beam, decay, clock, random_float, owner_offset, seed_offset, beam_offset, idle_offset in (
                ("server.so", 0x4defac, 0x4dd5fe, 0x4deeae, 0x544680, 0x544742,
                 0x1b4, 0x62c, 0x268, 0x1f4),
                ("server.dll", 0x10245810, 0x102451b0, 0x10245500, 0x1026c880, 0x1026c7d0,
                 0x1a4, 0x61c, 0x25c, 0x1e8)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, edict, table, callback, now_address, random_address = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000,
                0x20005000, 0x20006000, 0x20006010)
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floating(address, value):
                machine.mem_write(address, struct.pack("<f", value))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<4I", instance.mem_read(current + 4, 16))
                if address == random_float:
                    self.assertEqual(arguments[:3], (17, 0, 0x3f800000))
                    calls.append("random")
                    return
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                cleanup = 0
                if address == stop_beam:
                    calls.append("stop")
                    floating(weapon + idle_offset, 102)
                elif address == decay:
                    calls.append("decay")
                else:
                    self.assertEqual(address, callback)
                    values = arguments[:3] if windows else arguments[1:4]
                    calls.append(("animation", *values))
                    cleanup = 12 if windows else 0
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(weapon, table)
            write(weapon + owner_offset, edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(owner + seed_offset, 17)
            write(table + (0x250 if windows else 0x254), callback)
            floating(now_address, 100)
            for address, source in ((clock, now_address), (random_float, random_address)):
                machine.mem_write(address, b"\xd9\x05" + struct.pack("<I", source) + b"\xc3")
            for address in (stop_beam, decay, random_float, callback):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for beam in (0, 1):
                for deadline in (99, 100, 101):
                    for sample in (0, 0.74999, 0.75, 0.75001, 0.8, 1):
                        with self.subTest(binary=binary, beam=beam, deadline=deadline, random=sample):
                            calls.clear()
                            write(weapon + beam_offset, beam)
                            floating(weapon + idle_offset, deadline)
                            floating(random_address, sample)
                            write(stack, stop) if windows else write(stack, stop, weapon)
                            machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                            machine.emu_start(entry, stop, count=1000)
                            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                            expected = (["stop"] if beam else []) + ["decay"]
                            due = not beam and deadline <= 100
                            if due:
                                expected += ["random", ("animation", 0 if sample > 0.75 else 4, 0, 0)]
                            self.assertEqual(calls, expected)
                            expected_deadline = 102 if beam else (103.75 if sample > 0.75 else 102.5) if due else deadline
                            self.assertEqual(struct.unpack("<f", machine.mem_read(weapon + idle_offset, 4))[0], expected_deadline)

    def test_underwater_primary_dispatch_resolves_to_secondary(self):
        for binary, table, offset, call, opcode, target in (
                ("server.so", 0xae3fb0, 0x264, 0x4df45d, b"\xff\x97\x64\x02\x00\x00", 0x4df488),
                ("server.dll", 0x1043ac34, 0x260, 0x10243eb0, b"\xff\x90\x60\x02\x00\x00", 0x102442d0)):
            machine, image = self.machine(binary)
            self.assertEqual(image.read(call, len(opcode)), opcode)
            self.assertEqual(struct.unpack("<I", image.read(table + offset, 4))[0], target)
