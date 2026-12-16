import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockWorldNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def throw_directions(self, binary, angles):
        import math
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine(binary)
        source, output, stack, stop = 0x20001000, 0x20002000, 0x2001e000, 0x2001f000

        def sincos(instance, address, length, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            radians, sine, cosine = struct.unpack("<fII", instance.mem_read(current + 4, 12))
            instance.mem_write(sine, struct.pack("<f", math.sin(radians)))
            instance.mem_write(cosine, struct.pack("<f", math.cos(radians)))
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

        windows = binary.endswith("dll")
        if not windows:
            machine.hook_add(unicorn.UC_HOOK_CODE, sincos, begin=0xcd710, end=0xcd710)
        results = []
        for value in angles:
            machine.mem_write(source, struct.pack("<3f", *value))
            machine.mem_write(stack, struct.pack("<3I", stop, source, output))
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
            machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
            machine.emu_start(0x100d6770 if windows else 0x186970, stop, count=500)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            results.append(struct.unpack("<3f", machine.mem_read(output, 12)))
        return results

    def test_throw_direction_uses_pitch_yaw_and_ignores_roll(self):
        import math

        angles = [(0, 0, 0), (0, 0, 75), (-10, 42, 3), (30, -90, -15), (90, 180, 90), (-45, -270, 10)]
        for binary in ("server.so", "server.dll"):
            for value, actual in zip(angles, self.throw_directions(binary, angles)):
                pitch, yaw = map(math.radians, value[:2])
                expected = (math.cos(pitch) * math.cos(yaw), math.cos(pitch) * math.sin(yaw), -math.sin(pitch))
                for component, reference in zip(actual, expected):
                    self.assertAlmostEqual(component, reference, places=6)

    def test_spawn_model_charge_recharge_and_internal_bucket(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, model, fall, globals_pointer, recharge, item_slot in (
                ("server.so", 0x4dcb0a, 0x566b20, 0x4894b0, 0xb27e60, 0xb182c0, 0x4dfac6),
                ("server.dll", 0x102438c0, 0x102a4470, 0x101ee9c0,
                 0x104f9ccc, 0x104e3ac0, 0x1014a650)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            native_table = 0x1043ac34 if windows else 0xae3fb0
            native_slot = 136 if windows else 137
            self.assertEqual(struct.unpack("<I", image.read(native_table + native_slot * 4, 4))[0], item_slot)
            weapon, variables, edict, globals_address, table, callbacks = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20008000, 0x20009000)
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<3I", instance.mem_read(current + 4, 12))
                cleanup = 0
                if address == callbacks:
                    calls.append("precache")
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                elif address == callbacks + 16:
                    calls.append("model-map")
                    pointer = arguments[0] if windows else arguments[1]
                    self.assertEqual(image.text(pointer), "models/w_shock_rifle.mdl")
                    instance.reg_write(x86_const.UC_X86_REG_EAX, pointer)
                    cleanup = 4 if windows else 0
                elif address == model:
                    calls.append("model")
                    self.assertEqual(arguments[0], edict)
                    self.assertEqual(image.text(arguments[1]), "models/w_shock_rifle.mdl")
                elif address == fall:
                    calls.append("fall")
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                else:
                    self.fail(hex(address))
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(weapon, table, variables)
            write(variables + 0x208, edict)
            machine.mem_write(variables + 0x1e0, struct.pack("<f", 12.5))
            write(globals_pointer, globals_address)
            write(table + 0xc, callbacks)
            write(table + (0x28c if windows else 0x290), callbacks + 16)
            for address in (callbacks, callbacks + 16, model, fall):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for value, expected in ((-1, 0), (0, 0), (1, 1), (12.5, 12.5), (20, 20), (100, 20)):
                calls.clear()
                machine.mem_write(recharge, struct.pack("<f", value))
                write(stack, stop) if windows else write(stack, stop, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(entry, stop, count=500)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(calls, ["precache", "model-map", "model", "fall"])
                classname = struct.unpack("<I", machine.mem_read(variables, 4))[0]
                self.assertEqual(image.text(classname), "weapon_shockrifle")
                self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + (0x1b4 if windows else 0x1c4), 4))[0], 28)
                self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + (0x220 if windows else 0x22c), 4))[0], 100)
                self.assertEqual(struct.unpack("<f", machine.mem_read(weapon + (0x20c if windows else 0x218), 4))[0], 12.5)
                self.assertEqual(struct.unpack("<f", machine.mem_read(weapon + (0x264 if windows else 0x270), 4))[0], expected)
            write(stack, stop) if windows else write(stack, stop, weapon)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(item_slot, stop, count=10)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 4)
            caps = struct.unpack("<I", image.read(native_table + 9 * 4, 4))[0]
            write(stack, stop) if windows else write(stack, stop, weapon)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(caps, stop, count=10)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 8)

    def test_roach_conversion_spawn_throw_priming_and_failure(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, factory, vector, activity, detach, validate, engine, message_global in (
                ("server.so", 0x4df8b4, 0x4dc184, 0x186970, 0x41d100,
                 0x560184, 0x32085a, 0xb27e80, 0xb2b4e4),
                ("server.dll", 0x10243c50, 0x10250750, 0x100d6770, 0x101cd660,
                 0x102a8b30, 0x1011e180, 0x104f9cd0, 0x104fa3c0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            native_table = 0x1043ac34 if windows else 0xae3fb0
            self.assertEqual(struct.unpack("<I", image.read(native_table + (138 if windows else 139) * 4, 4))[0], entry)
            export = 0x10247420 if windows else 0x4dc116
            branch = image.read(export, 5)
            self.assertEqual(branch[0], 0xe9)
            self.assertEqual(export + 5 + struct.unpack("<i", branch[1:])[0], factory)
            weapon, owner, owner_vars, edict, roach, variables, table, callbacks = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000,
                0x20005000, 0x20006000, 0x20008000, 0x20009000)
            stack, stop = 0x2001e000, 0x2001f000
            calls, payload = [], []
            scenario = {}

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<4I", instance.mem_read(current + 4, 16))
                cleanup = 0
                if address == factory:
                    self.assertEqual(arguments[0], 0)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 0 if scenario["fail"] else roach)
                    calls.append("create")
                elif address == callbacks:
                    calls.append("spawn")
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], roach)
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(variables + 8, 12)), (10, 20, 30))
                    self.assertEqual(struct.unpack("<I", instance.mem_read(variables + 0x198, 4))[0], edict)
                    self.assertEqual(struct.unpack("<f", instance.mem_read(variables + 0x54, 4))[0], 42)
                    self.assertEqual(struct.unpack("<I", instance.mem_read(variables + 0x1a0, 4))[0], 0x80000000)
                elif address == vector:
                    calls.append("direction")
                    self.assertEqual(arguments[:2], (owner_vars + 0x74, variables + 0x20))
                    instance.mem_write(arguments[1], struct.pack("<fff", 1, -2, 0.25))
                elif address == activity:
                    calls.append("activity")
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], roach)
                    self.assertEqual(arguments[0] if windows else arguments[1], 8)
                    cleanup = 4 if windows else 0
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(variables + 0x20, 12)), (400, -800, 100))
                elif address == detach:
                    calls.append("detach")
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                elif address in (validate, callbacks + 16):
                    self.assertEqual(arguments, (1, 52, 0, edict))
                    if address == callbacks + 16:
                        calls.append("message")
                elif address == callbacks + 32:
                    payload.append(arguments[0])
                elif address == callbacks + 48:
                    self.assertEqual(payload, [7])
                elif address == callbacks + 64:
                    self.assertEqual(arguments[0], edict)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 7)
                else:
                    self.fail(hex(address))
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(owner + 4, owner_vars)
            write(owner_vars + 0x208, edict)
            machine.mem_write(owner_vars + 8, struct.pack("<fff", 10, 20, 30))
            machine.mem_write(owner_vars + 0x74, struct.pack("<fff", -10, 42, 3))
            write(roach, table, variables)
            write(table + 4, callbacks)
            write(message_global, 52)
            for offset, callback in ((0xb8, 16), (0xc0, 32), (0xbc, 48), (0x11c, 64)):
                write(engine + offset, callbacks + callback)
            for address in [factory, vector, activity, detach, validate] + [callbacks + offset for offset in range(0, 80, 16)]:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for primed in (False, True):
                for fail in (False, True):
                    calls.clear()
                    payload.clear()
                    scenario["fail"] = fail
                    machine.mem_write(variables, bytes(0x300))
                    machine.mem_write(roach + (0x610 if windows else 0x624), b"\x00")
                    machine.mem_write(weapon + (0x230 if windows else 0x23c), bytes([primed]))
                    write(stack, stop) if windows else write(stack, stop, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(entry, stop, count=2000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    expected = ["create"] + ([] if fail else ["spawn", "direction", "activity"] + (["message"] if primed else [])) + ["detach"]
                    self.assertEqual(calls, expected)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 0)
                    self.assertEqual(payload, [7] if primed and not fail else [])
                    self.assertEqual(bytes(machine.mem_read(roach + (0x610 if windows else 0x624), 1)), bytes([primed and not fail]))
