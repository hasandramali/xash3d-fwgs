import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockPredictionNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_native_postthink_timer_slice_dispatches_actual_weapon_hook(self):
        from unicorn import x86_const

        for binary, start, stop, globals_pointer, callback, timer_base, auxiliary in (
                ("server.dll", 0x101fac0b, 0x101facdd, 0x104f9ccc, 0x102435c0, 0x1dc, 0x228),
                ("server.so", 0x4aa9dd, 0x4aaa91, 0xb27e60, 0x4dc7b0, 0x1e8, 0x234)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, table, globals_address, stack = 0x20001000, 0x20004000, 0x20005000, 0x2001d000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            write(weapon, table)
            write(table + (0x2b0 if windows else 0x2b4), callback)
            write(globals_pointer, globals_address)
            for elapsed in (0, 0.001, 1 / 200, 1 / 30, 0.5, 2):
                for idle in (2, 1000):
                    machine.mem_write(globals_address, struct.pack("<2f", 100, elapsed))
                    rounded_elapsed = struct.unpack("<f", machine.mem_read(globals_address + 4, 4))[0]
                    machine.mem_write(weapon + timer_base, struct.pack("<4f", 0.2, 0.4, 0.6, idle))
                    machine.mem_write(weapon + auxiliary, struct.pack("<2f", 0.5, 0.3))
                    before = bytearray(machine.mem_read(weapon, 0x400))
                    write(stack + 0x3c, globals_pointer)
                    machine.reg_write(x86_const.UC_X86_REG_EDI if windows else x86_const.UC_X86_REG_EBX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_EBP, 0xb14000)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                    machine.emu_start(start, stop, count=500)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    for offset, minimum, sentinel in ((timer_base, -1, False),
                                                       (timer_base + 4, -0.001, False),
                                                       (timer_base + 8, -0.001, False),
                                                       (timer_base + 12, -0.001, idle == 1000),
                                                       (auxiliary, -0.01, False),
                                                       (auxiliary + 4, -0.01, False)):
                        initial = struct.unpack_from("<f", before, offset)[0]
                        result = struct.unpack("<f", machine.mem_read(weapon + offset, 4))[0]
                        self.assertAlmostEqual(result, initial if sentinel else max(initial - rounded_elapsed, minimum), delta=0.00001)
                        struct.pack_into("<f", before, offset, result)
                    self.assertEqual(bytes(machine.mem_read(weapon, 0x400)), bytes(before))

    def test_native_auxiliary_and_decay_countdown_hook(self):
        from unicorn import x86_const

        for binary, table, entry, auxiliary in (
                ("server.dll", 0x1043ac34, 0x102435c0, 0x228),
                ("server.so", 0xae3fb0, 0x4dc7b0, 0x234)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            self.assertEqual(struct.unpack("<I", image.read(table + (0x2b0 if windows else 0x2b4), 4))[0], entry)
            weapon, stack, stop = 0x20001000, 0x2001e000, 0x2001f000
            for value in (-1, -0.01, 0, 0.001, 0.5, 1, 1000):
                for elapsed in (0, 0.001, 1 / 200, 1 / 30, 0.5, 2):
                    with self.subTest(binary=binary, value=value, elapsed=elapsed):
                        machine.mem_write(weapon, b"\xa5" * 0x400)
                        machine.mem_write(weapon + auxiliary, struct.pack("<2f", value, value + 1))
                        before = bytearray(machine.mem_read(weapon, 0x400))
                        elapsed_bits = struct.unpack("<I", struct.pack("<f", elapsed))[0]
                        rounded_elapsed = struct.unpack("<f", struct.pack("<I", elapsed_bits))[0]
                        arguments = (stop, elapsed_bits) if windows else (stop, weapon, elapsed_bits)
                        machine.mem_write(stack, struct.pack("<" + "I" * len(arguments), *arguments))
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                        machine.emu_start(entry, stop, count=200)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        result = struct.unpack("<2f", machine.mem_read(weapon + auxiliary, 8))
                        for offset, actual in enumerate(result):
                            initial = struct.unpack_from("<f", before, auxiliary + offset * 4)[0]
                            self.assertAlmostEqual(actual, max(initial - rounded_elapsed, -0.01), delta=0.0001)
                            struct.pack_into("<f", before, auxiliary + offset * 4, actual)
                        self.assertEqual(bytes(machine.mem_read(weapon, 0x400)), bytes(before))

    def test_writer_and_reader_fields_and_untouched_storage(self):
        from unicorn import x86_const

        for binary, writer, reader, table, owner_offset, ammo_offset, ammo_base, auxiliary in (
                ("server.dll", 0x10246390, 0x10246420, 0x1043ac34, 0x1a4, 0x1ec, 0x918, 0x228),
                ("server.so", 0x4dc82c, 0x4dc898, 0xae3fb0, 0x1b4, 0x1f8, 0x924, 0x234)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            self.assertEqual(struct.unpack("<I", image.read(table + (0x298 if windows else 0x29c), 4))[0], writer)
            self.assertEqual(struct.unpack("<I", image.read(table + (0x29c if windows else 0x2a0), 4))[0], reader)
            weapon, owner, edict, output = 0x20001000, 0x20003000, 0x20005000, 0x20008000
            stack, stop = 0x2001e000, 0x2001f000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def invoke(entry):
                write(stack, stop, output) if windows else write(stack, stop, weapon, output)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(entry, stop, count=200)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

            decrement = struct.unpack("<I", image.read(table + (0x280 if windows else 0x284), 4))[0]
            self.assertEqual(decrement, 0x100d07b0 if windows else 0x4dfacc)
            invoke(decrement)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 1)
            write(weapon + owner_offset, edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            for primary, secondary in ((0, 3), (3, -1), (31, 0)):
                for reserve in (0, 1, 100):
                    for bits in (0, 0x3f800000, 0xbf800000, 0x7fc01234):
                        write(weapon + ammo_offset, primary, secondary & 0xffffffff)
                        write(owner + ammo_base + primary * 4, reserve)
                        write(owner + ammo_base + secondary * 4, 47)
                        write(weapon + auxiliary, bits)
                        untouched = bytes([0xa5]) * 104
                        machine.mem_write(output - 8, untouched)
                        expected = bytearray(untouched)
                        struct.pack_into("<5I", expected, 8 + 0x38, primary, reserve,
                                         secondary & 0xffffffff, 47, bits)
                        invoke(writer)
                        self.assertEqual(bytes(machine.mem_read(output - 8, 104)), bytes(expected))
                        before = bytes(machine.mem_read(weapon, 0x400))
                        owner_before = bytes(machine.mem_read(owner, 0x1000))
                        write(output + 0x38, primary, 29, (secondary + 1) & 0xffffffff, 79, bits ^ 0x80000000)
                        invoke(reader)
                        expected_weapon = bytearray(before)
                        struct.pack_into("<I", expected_weapon, ammo_offset, primary)
                        struct.pack_into("<I", expected_weapon, auxiliary, bits ^ 0x80000000)
                        expected_owner = bytearray(owner_before)
                        struct.pack_into("<I", expected_owner, ammo_base + primary * 4, 29)
                        self.assertEqual(bytes(machine.mem_read(weapon, 0x400)), bytes(expected_weapon))
                        self.assertEqual(bytes(machine.mem_read(owner, 0x1000)), bytes(expected_owner))

    def test_windows_common_snapshot_invokes_actual_shock_writer(self):
        self.run_common_snapshot("server.dll")

    def test_linux_common_snapshot_invokes_actual_shock_writer(self):
        self.run_common_snapshot("server.so")

    def run_common_snapshot(self, binary):
        import unicorn
        from unicorn import x86_const

        windows = binary.endswith("dll")
        machine, image = self.machine(binary)
        memset = 0x103911b0 if windows else 0xce040
        owner_offset, ammo_offset, ammo_base = (0x1a4, 0x1ec, 0x918) if windows else (0x1b4, 0x1f8, 0x924)
        owner, edict, weapon, weapon_edict = 0x20001000, 0x20003000, 0x20004000, 0x20005000
        table, callbacks, output = 0x20006000, 0x20007000, 0x20008000
        stack, stop = 0x2001e000, 0x2001f000
        calls = []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def boundary(instance, address, length, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<3I", instance.mem_read(current + 4, 12))
            cleanup = 0
            if address == memset:
                instance.mem_write(arguments[0], bytes([arguments[1]]) * arguments[2])
                instance.reg_write(x86_const.UC_X86_REG_EAX, arguments[0])
            elif address == callbacks:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                instance.reg_write(x86_const.UC_X86_REG_EAX, weapon)
                calls.append("weapon")
            else:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                write(arguments[0 if windows else 1] + 0x30, 28)
                instance.reg_write(x86_const.UC_X86_REG_EAX, 1)
                cleanup = 4 if windows else 0
                calls.append("metadata")
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

        write(edict, 0, 9)
        write(edict + 0x7c, owner)
        write(edict + 0x288, edict)
        write(weapon_edict, 0, 9)
        write(weapon_edict + 0x7c, weapon)
        write(owner + (0x8b0 if windows else 0x8bc), weapon_edict, 9)
        write(weapon, table)
        write(weapon + owner_offset, edict, 9)
        write(weapon + ammo_offset, 3, 0xffffffff, 0xffffffff)
        write(owner + ammo_base + 12, 73)
        write(owner + ammo_base - 4, 0)
        write(weapon + (0x25c if windows else 0x268), 1)
        write(weapon + (0x228 if windows else 0x234), 0x3fc00000)
        machine.mem_write(weapon + (0x1dc if windows else 0x1e8), struct.pack("<4f", 0.5, 0.75, 0, 1.25))
        machine.mem_write(weapon + (0x208 if windows else 0x214), b"\x01")
        machine.mem_write(weapon + (0x211 if windows else 0x21d), b"\x01")
        write(table + (0x21c if windows else 0x220), callbacks)
        write(table + (0x1e0 if windows else 0x1e4), callbacks + 16)
        write(table + (0x298 if windows else 0x29c), 0x10246390 if windows else 0x4dc82c)
        for address in (memset, callbacks, callbacks + 16):
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        write(stack, stop, edict, output)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
        machine.emu_start(0x1012d200 if windows else 0x30a1f0, stop, count=2000)
        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 1)
        self.assertEqual(calls, ["weapon", "metadata"])
        expected = bytearray(0x5800)
        offset = 28 * 88
        struct.pack_into("<2i3f", expected, offset, 28, -1, 0.5, 0.75, 1.25)
        struct.pack_into("<I", expected, offset + 0x14, 1)
        struct.pack_into("<I", expected, offset + 0x30, 1)
        struct.pack_into("<5I", expected, offset + 0x38, 3, 73, 0xffffffff, 0, 0x3fc00000)
        self.assertEqual(bytes(machine.mem_read(output, 0x5800)), bytes(expected))


if __name__ == "__main__":
    unittest.main()
