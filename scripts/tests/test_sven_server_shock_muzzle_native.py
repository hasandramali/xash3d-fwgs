import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockMuzzleNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_postframe_priming_five_byte_message_and_low_charge_gates(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, effects, depleted, base, validate, engine, globals_pointer, message_global, owner_offset, ammo_offset, ammo_base, primed in (
                ("server.so", 0x4df802, 0x4dd9b0, 0x4ddfe4, 0x55dbca, 0x32085a,
                 0xb27e80, 0xb27e60, 0xb2b4e8, 0x1b4, 0x1f8, 0x924, 0x23c),
                ("server.dll", 0x102456a0, 0x102459f0, 0x10245ff0, 0x102aa500, 0x1011e180,
                 0x104f9cd0, 0x104f9ccc, 0x104fa3bc, 0x1a4, 0x1ec, 0x918, 0x230)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, owner_vars, owner_edict, globals_address, callbacks = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20008000, 0x20009000)
            stack, stop = 0x2001e000, 0x2001f000
            calls, payload = [], []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<4I", instance.mem_read(current + 4, 16))
                if address in (effects, depleted, base):
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                    calls.append({effects: "effects", depleted: "depleted", base: "base"}[address])
                elif address in (validate, callbacks):
                    self.assertEqual(arguments, (1, 99, 0, owner_edict))
                    if address == callbacks:
                        calls.append("prime")
                elif address == callbacks + 16:
                    self.assertLessEqual(arguments[0], 255)
                    payload.append(arguments[0])
                elif address == callbacks + 32:
                    self.assertEqual(len(payload), 5)
                elif address == callbacks + 48:
                    self.assertEqual(arguments[0], owner_edict)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 7)
                else:
                    self.fail(f"Unexpected boundary {address:#x}")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            write(weapon + owner_offset, owner_edict, 9)
            write(owner_edict, 0, 9)
            write(owner_edict + 0x7c, owner)
            write(owner + 4, owner_vars)
            write(owner_vars + 0x208, owner_edict)
            write(weapon + ammo_offset, 3)
            write(globals_pointer, globals_address)
            machine.mem_write(globals_address, struct.pack("<f", 100.25))
            write(message_global, 99)
            for offset, callback in ((0xb8, 0), (0xc0, 16), (0xbc, 32), (0x11c, 48)):
                write(engine + offset, callbacks + callback)
            for address in [effects, depleted, base, validate] + [callbacks + offset for offset in range(0, 64, 16)]:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for reserve in (0, 1, 29, 30, 31, 100):
                for already_primed in (False, True):
                    with self.subTest(binary=binary, reserve=reserve, primed=already_primed):
                        calls.clear()
                        payload.clear()
                        write(owner + ammo_base + 12, reserve)
                        machine.mem_write(weapon + primed, bytes([already_primed]))
                        write(stack, stop) if windows else write(stack, stop, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.emu_start(entry, stop, count=2000)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        starts = reserve <= 30 and not already_primed
                        expected = (["prime"] if starts else []) + (["depleted"] if reserve == 0 else [])
                        expected += (["effects"] if already_primed or starts else []) + ["base"]
                        self.assertEqual(calls, expected)
                        self.assertEqual(payload, [7] + list(struct.pack("<f", 100.25)) if starts else [])
                        self.assertEqual(bytes(machine.mem_read(weapon + primed, 1)), bytes([already_primed or starts]))

    def test_four_sprite_slots_attachment_properties_and_reuse(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, create, engine, owner_offset, handles_offset in (
                ("server.so", 0x4dd2fc, 0x36471c, 0xb27e80, 0x1b4, 0x244),
                ("server.dll", 0x102452c0, 0x1014e980, 0x104f9cd0, 0x1a4, 0x238)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, owner_vars, owner_edict, callback = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20009000)
            stack, stop = 0x2001e000, 0x2001f000
            created, expected = [], []
            objects = [0x2000b000 + index * 0x1000 for index in range(4)]

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def scalar(address):
                return struct.unpack("<f", machine.mem_read(address, 4))[0]

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<4I", instance.mem_read(current + 4, 16))
                if address == create:
                    self.assertEqual(image.text(arguments[0]), "sprites/blueflare1.spr")
                    self.assertEqual(bytes(instance.mem_read(arguments[1], 12)), bytes(12))
                    self.assertEqual(arguments[2:], (0, 0))
                    index = expected[len(created)]
                    created.append(index)
                    sprite = objects[index]
                    write(sprite + 4, sprite + 0x100)
                    write(sprite + 0x100 + 0x208, sprite + 0x500)
                    write(sprite + 0x500, 0, 9)
                    write(sprite + 0x500 + 0x7c, sprite)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, sprite)
                elif address == callback:
                    self.assertEqual(arguments[0], owner_edict)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 7)
                else:
                    self.fail(f"Unexpected boundary {address:#x}")
                instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current))
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            write(weapon + owner_offset, owner_edict, 9)
            write(owner_edict, 0, 9)
            write(owner_edict + 0x7c, owner)
            write(owner + 4, owner_vars)
            write(owner_vars + 0x208, owner_edict)
            write(engine + 0x11c, callback)
            for address in (create, callback):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for scenario in ("empty", "valid", "serial", "free", "private"):
                with self.subTest(binary=binary, scenario=scenario):
                    created.clear()
                    expected[:] = list(range(4)) if scenario == "empty" else [] if scenario == "valid" else [1]
                    for index, sprite in enumerate(objects):
                        machine.mem_write(sprite, bytes(0x600))
                        write(sprite + 4, sprite + 0x100)
                        write(sprite + 0x500, 0, 9)
                        write(sprite + 0x500 + 0x7c, sprite)
                        write(sprite + 0x100 + 0x208, sprite + 0x500)
                        write(sprite + 0x100 + 0x1a0, 4)
                        write(weapon + handles_offset + index * 8,
                              0 if scenario == "empty" else sprite + 0x500,
                              8 if scenario == "serial" and index == 1 else 9)
                    if scenario == "free":
                        write(objects[1] + 0x500, 1)
                    if scenario == "private":
                        write(objects[1] + 0x500 + 0x7c, 0)
                    write(stack, stop) if windows else write(stack, stop, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.emu_start(entry, stop, count=5000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    self.assertEqual(created, expected)
                    for index, sprite in enumerate(objects):
                        variables = sprite + 0x100
                        self.assertEqual(integer(weapon + handles_offset + index * 8), sprite + 0x500)
                        if index not in expected:
                            self.assertEqual(scalar(variables + 0x144), 0)
                            self.assertEqual(integer(variables + 0x1a0), 4)
                            continue
                        self.assertEqual(scalar(variables + 0x144), 0.5)
                        self.assertEqual(integer(variables + 0x148), 3)
                        self.assertEqual(scalar(variables + 0x14c), 255)
                        self.assertEqual(struct.unpack("<fff", machine.mem_read(variables + 0x150, 12)), (96, 180, 255))
                        self.assertEqual(integer(variables + 0x15c), 14)
                        self.assertEqual(integer(variables + 0x1a0), 0x8004)
                        self.assertEqual(integer(variables + 0x110), 7)
                        self.assertEqual(integer(variables + 0x114), index + 1)
                        self.assertEqual(integer(variables + 0x194), owner_edict)
                        self.assertEqual(integer(variables + 0x108), 12)


if __name__ == "__main__":
    unittest.main()
