import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockLowChargeNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_native_save_tables_distinguish_spawnflags_from_effects(self):
        from unicorn import x86_const

        for binary, spawnflags, effects, table, caps in (
                ("server.so", 0xb234e0, 0xb23310, 0xac54a0, 0x364bf0),
                ("server.dll", 0x104eddb0, 0x104edbe0, 0x10410078, 0x101635f0)):
            machine, image = self.machine(binary)
            for record, name, offset in ((spawnflags, "spawnflags", 0x1a0),
                                         (effects, "effects", 0x118)):
                field_type, pointer, field_offset, count, flags = struct.unpack("<5I", image.read(record, 20))
                self.assertEqual(image.text(pointer), name)
                self.assertEqual((field_type, field_offset, count, flags), (10, offset, 1, 0))
            self.assertEqual(struct.unpack("<I", image.read(table + 9 * 4, 4))[0], caps)
            entity, variables, stack, stop = 0x20001000, 0x20002000, 0x2001e000, 0x2001f000
            machine.mem_write(entity + 4, struct.pack("<I", variables))
            for flags in (0, 1, 4, 0x8000, 0x8004, 0x80000000):
                for effect_flags in (0, 4, 0x8000, 0x8004):
                    machine.mem_write(variables + 0x1a0, struct.pack("<I", flags))
                    machine.mem_write(variables + 0x118, struct.pack("<I", effect_flags))
                    machine.mem_write(stack, struct.pack("<II", stop, entity))
                    machine.reg_write(x86_const.UC_X86_REG_ECX, entity)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(caps, stop, count=30)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX),
                                     0x80000000 if flags & 0x8000 else 0)

    def test_native_spark_probability_geometry_beam_and_sound(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, random_float, vectors, create, set_entity, relink, sound, engine, globals_pointer in (
                ("server.so", 0x4dd9b0, 0x544742, 0x5461ba, 0x363ea6, 0x360e72,
                 0x361024, 0x4eb726, 0xb27e80, 0xb27e60),
                ("server.dll", 0x102459f0, 0x1026c7d0, 0x10266430, 0x1014f2b0,
                 0x1014eba0, 0x1014ec70, 0x1023ede0, 0x104f9cd0, 0x104f9ccc)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, variables, edict, globals_address, callbacks = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20008000, 0x20009000)
            beam, beam_vars, vtable = 0x2000b000, 0x2000c000, 0x2000d000
            stack, stop, float_result = 0x2001e000, 0x2001f000, 0x2000e000
            observations, ranges = [], []
            scenario = {}

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floats(address, *values):
                machine.mem_write(address, struct.pack("<" + "f" * len(values), *values))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def scalar(address):
                return struct.unpack("<f", machine.mem_read(address, 4))[0]

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<10I", instance.mem_read(current + 4, 40))
                cleanup = 0
                if address == random_float:
                    seed, low, high = arguments[:3]
                    self.assertEqual(seed, 123)
                    low, high = struct.unpack("<ff", struct.pack("<II", low, high))
                    ranges.append((low, high))
                    unit = scenario["gate"] if len(ranges) == 1 else scenario["sound"] if len(ranges) == 6 else 0.1
                    floats(float_result, low + (high - low) * unit)
                    return
                if address == callbacks:
                    bounds = arguments[:2]
                    self.assertIn(bounds, ((1, 4), (0, 5)))
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 4 if bounds == (1, 4) else 5)
                elif address == vectors:
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[0], 12)), (9, 2, 3))
                    floats(globals_address + 0x28, 1, 2, 3, 0, 0, 0, 7, 8, 9)
                elif address == callbacks + 16:
                    destination = arguments[0]
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[1], owner)
                    floats(destination, 100, 200, 300)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, destination)
                    cleanup = 4
                elif address == create:
                    self.assertEqual(image.text(arguments[0]), "sprites/lgtning.spr")
                    observations.append(("beam", arguments[1]))
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 0 if scenario["fail"] else beam)
                elif address == callbacks + 32:
                    self.assertEqual(arguments[0], edict)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 7)
                elif address == set_entity:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], beam)
                    self.assertEqual(arguments[0] if windows else arguments[1], 7)
                    write(beam_vars + 0x110, 7)
                    cleanup = 4 if windows else 0
                elif address == relink:
                    observations.append(("relink",))
                elif address == sound:
                    self.assertEqual(arguments[0], edict)
                    self.assertEqual(image.text(arguments[2]), "buttons/spark6.wav")
                    self.assertEqual(arguments[1], 0)
                    self.assertEqual(arguments[3:7], (0x3f800000, 0x3f4ccccd, 0, scenario["pitch"]))
                    observations.append(("sound",))
                else:
                    self.fail(hex(address))
                instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current))
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            machine.mem_write(random_float, b"\xd9\x05" + struct.pack("<I", float_result) + b"\xc3")
            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(weapon + (0x1ec if windows else 0x1f8), 3)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(owner, vtable)
            write(owner + 4, variables)
            write(owner + (0x61c if windows else 0x62c), 123)
            write(variables + 0x208, edict)
            floats(variables + 0x50, 1, 2, 3)
            write(globals_pointer, globals_address)
            floats(globals_address, 100)
            write(vtable + (0x2e8 if windows else 0x2ec), callbacks + 16)
            write(engine + 0x168, callbacks)
            write(engine + 0x11c, callbacks + 32)
            for address in (random_float, vectors, create, set_entity, relink, sound,
                            callbacks, callbacks + 16, callbacks + 32):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for charge in (0, 1, 24, 25, 26, 29, 30, 31):
                for gate, sound_gate, fail in ((0.1, 0.8, False), (0.99, 0.6, False), (0.1, 0.8, True)):
                    with self.subTest(binary=binary, charge=charge, gate=gate, fail=fail):
                        observations.clear()
                        ranges.clear()
                        fraction = min((30 - charge) / 5.0, 1.0)
                        scenario.update(gate=gate, sound=sound_gate, fail=fail, pitch=int(100 + 20 * fraction))
                        machine.mem_write(beam_vars, bytes(0x300))
                        write(beam + 4, beam_vars)
                        write(owner + (0x918 if windows else 0x924) + 12, charge)
                        write(stack, stop) if windows else write(stack, stop, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.emu_start(entry, stop, count=5000)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        if gate >= fraction:
                            self.assertEqual(observations, [])
                            self.assertEqual(len(ranges), 1)
                            continue
                        width = int(5 + 20 * fraction)
                        self.assertEqual(observations, [("beam", int(width + 30 * fraction * 0.1))] + ([] if fail else [("relink",)]) +
                                         ([("sound",)] if sound_gate > 0.7 else []))
                        self.assertEqual(len(ranges), 6)
                        self.assertAlmostEqual(ranges[1][0], width)
                        self.assertAlmostEqual(ranges[1][1], width + 30 * fraction, places=4)
                        if fail:
                            continue
                        self.assertEqual(integer(beam_vars + 0x110), 0x4007)
                        self.assertEqual(integer(beam_vars + 0x148), 0x41)
                        self.assertEqual(integer(beam_vars + 0x1a0), 0x8000)
                        self.assertAlmostEqual(scalar(beam_vars + 0x134), 50)
                        self.assertEqual(integer(beam_vars + 0x114), 100)
                        self.assertEqual(struct.unpack("<fff", machine.mem_read(beam_vars + 0x150, 12)), (96, 180, 255))
                        self.assertAlmostEqual(scalar(beam_vars + 0x104), 100.05, places=4)
                        jitter = -0.8 * (8 + 16 * fraction)
                        expected = (152 + jitter, 280 + jitter, 408 + jitter)
                        for component, value in enumerate(expected):
                            self.assertAlmostEqual(scalar(beam_vars + 8 + component * 4), value, places=3)
