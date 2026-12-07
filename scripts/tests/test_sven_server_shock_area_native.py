import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockAreaNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_holster_runs_stop_removes_four_beams_and_clears_priming(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, stop_beam, remove_beam, sound, clock, validate, engine, owner_offset, state_offset, handles_offset, next_attack, primary, secondary, idle, message_global in (
                ("server.so", 0x4dd6e4, 0x4dd5fe, 0x54b12c, 0x4eb726, 0x544680, 0x32085a, 0xb27e80, 0x1b4, 0x268, 0x244, 0x4a4, 0x1e8, 0x1ec, 0x1f4, 0xb2b4e4),
                ("server.dll", 0x10243b20, 0x102451b0, 0x1026a8c0, 0x1023ede0, 0x1026c880, 0x1011e180, 0x104f9cd0, 0x1a4, 0x25c, 0x238, 0x490, 0x1dc, 0x1e0, 0x1e8, 0x104fa3c0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, owner_vars, owner_edict, callbacks, now = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20009000, 0x2000a000)
            stack, stop = 0x2001e000, 0x2001f000
            calls, removed = [], []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def scalar(address):
                return struct.unpack("<f", machine.mem_read(address, 4))[0]

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<4I", instance.mem_read(current + 4, 16))
                if address == stop_beam:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                    calls.append("stop")
                    return
                if address == sound:
                    self.assertEqual(arguments[:2], (owner_edict, 6))
                    self.assertEqual(image.text(arguments[2]), "weapons/lhit_end.wav")
                    calls.append("sound")
                elif address == remove_beam:
                    self.assertIn(arguments[0], [0x2000c000 + index * 0x100 for index in range(4)])
                    removed.append(arguments[0])
                elif address in (validate, callbacks):
                    self.assertEqual(arguments[:4], (1, 99, 0, owner_edict))
                    if address == callbacks:
                        calls.append("begin")
                elif address == callbacks + 16:
                    self.assertEqual(arguments[0], owner_edict)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 7)
                elif address == callbacks + 32:
                    self.assertEqual(arguments[0], 7)
                    calls.append("byte")
                elif address == callbacks + 48:
                    calls.append("end")
                else:
                    self.fail(f"Unexpected boundary {address:#x}")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            write(weapon + owner_offset, owner_edict, 9)
            write(owner_edict, 0, 9)
            write(owner_edict + 0x7c, owner)
            write(owner + 4, owner_vars)
            write(owner_vars + 0x208, owner_edict)
            write(message_global, 99)
            machine.mem_write(now, struct.pack("<f", 100))
            machine.mem_write(clock, b"\xd9\x05" + struct.pack("<I", now) + b"\xc3")
            for offset, callback in ((0xb8, 0), (0x11c, 16), (0xc0, 32), (0xbc, 48)):
                write(engine + offset, callbacks + callback)
            for address in [callbacks + offset for offset in range(0, 64, 16)] + [stop_beam, remove_beam, sound, validate]:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for state in (0, 1, 2):
                for skiplocal in (0, 1):
                    with self.subTest(binary=binary, state=state, skiplocal=skiplocal):
                        calls.clear()
                        removed.clear()
                        write(weapon + state_offset, state)
                        for offset in (primary, secondary, idle):
                            write(weapon + offset, 0)
                        for index in range(4):
                            edict = 0x2000b000 + index * 0x100
                            write(edict, 0, 9)
                            write(edict + 0x7c, 0x2000c000 + index * 0x100)
                            write(weapon + handles_offset + index * 8, edict if state else 0, 9 if state else 0)
                        write(owner_vars + 0xbc, 1234)
                        write(stack, stop, skiplocal) if windows else write(stack, stop, weapon, skiplocal)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                        machine.emu_start(entry, stop, count=3000)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        self.assertEqual(calls, (["stop", "sound"] if state else []) + ["begin", "byte", "end"])
                        self.assertEqual(set(removed), {0x2000c000 + index * 0x100 for index in range(4)} if state else set())
                        self.assertEqual(len(removed), 4 if state else 0)
                        self.assertEqual(bytes(machine.mem_read(weapon + handles_offset, 32)), bytes(32))
                        self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + state_offset, 4))[0], 0)
                        self.assertEqual(scalar(owner + next_attack), 100.5)
                        self.assertEqual(scalar(weapon + primary), 100.5 if state else 0)
                        self.assertEqual(scalar(weapon + secondary), 100.5 if state else 0)
                        self.assertEqual(scalar(weapon + idle), 102 if state else 0)
                        self.assertEqual(struct.unpack("<I", machine.mem_read(owner_vars + 0xbc, 4))[0], 0)

    def test_area_filters_occlusion_damage_and_beam_both_binaries(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, sphere, trace, clear, apply, validate, owner_offset, sprite_offset, engine in (
                ("server.so", 0x4dcde2, 0x545c92, 0x548312, 0x55eafe, 0x55eb28, 0x32085a, 0x1b4, 0x264, 0xb27e80),
                ("server.dll", 0x10244d30, 0x10265df0, 0x10268250, 0x102abbe0, 0x102abc00, 0x1011e180, 0x1a4, 0x258, 0x104f9cd0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, owner_vars, owner_edict, target, target_vars, target_edict = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000, 0x20006000, 0x20007000)
            table, callbacks, source, blocker = 0x20008000, 0x20009000, 0x2000a000, 0x2000b000
            stack, stop = 0x2001e000, 0x2001f000
            calls, payload = [], []
            found = []
            scenario = ""

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floats(address, *values):
                machine.mem_write(address, struct.pack("<" + "f" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<8I", instance.mem_read(current + 4, 32))
                popped = 0
                if address == sphere:
                    self.assertEqual(arguments[1:4], (source, 0x43800000, 0))
                    self.assertEqual(image.text(arguments[4]), "targetname")
                    self.assertEqual(arguments[0], found[-1] if found else 0)
                    candidate = owner if scenario == "owner" else target
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 0 if found else candidate)
                    found.append(candidate)
                elif address == callbacks:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[1], target)
                    self.assertEqual(arguments[1] if windows else arguments[2], source)
                    floats(arguments[0], 200, 200, 300)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, arguments[0])
                    popped = 8 if windows else 4
                    calls.append("body")
                elif address == trace:
                    self.assertEqual(arguments[0], source)
                    self.assertEqual(arguments[2:4], (0, target_edict))
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[1], 12)), (200, 200, 300))
                    output = arguments[4]
                    instance.mem_write(output, bytes(56))
                    write(output + 4, int(scenario == "startsolid"))
                    fraction = 0.5 if scenario in ("trace", "blocked") else 1
                    floats(output + 0x10, fraction, 100 + 100 * fraction, 200, 300)
                    write(output + 0x30, blocker if scenario == "blocked" else target_edict)
                    calls.append("trace")
                elif address in (callbacks + 16, callbacks + 32):
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], target)
                    values = arguments if windows else arguments[1:]
                    traced = address == callbacks + 16
                    self.assertEqual(values[:1 if traced else 2], (owner_vars,) if traced else (owner_vars, owner_vars))
                    damage = values[1] if traced else values[2]
                    self.assertEqual(struct.unpack("<f", struct.pack("<I", damage))[0], 8)
                    self.assertEqual(values[6 if windows else 4] if traced else values[3], 0x08000100)
                    if traced:
                        direction = struct.unpack("<fff", struct.pack("<III", *values[2:5])) if windows else struct.unpack("<fff", instance.mem_read(values[2], 12))
                        self.assertEqual(direction, (0, 0, 1) if scenario == "startsolid" else (1, 0, 0))
                        trace_pointer = values[5] if windows else values[3]
                        self.assertEqual(struct.unpack("<f", instance.mem_read(trace_pointer + 0x10, 4))[0],
                                         0 if scenario == "startsolid" else 0.5)
                    calls.append("attack" if traced else "damage")
                    popped = (28 if traced else 16) if windows else 0
                elif address == clear:
                    calls.append("clear")
                elif address == apply:
                    self.assertEqual(arguments[:2], (owner_vars, owner_vars))
                    calls.append("apply")
                elif address == validate:
                    self.assertEqual(arguments[:4], (0, 23, 0, 0))
                elif address == callbacks + 48:
                    self.assertEqual(arguments[:4], (0, 23, 0, 0))
                    calls.append("begin")
                elif address == callbacks + 64:
                    payload.append(("byte", arguments[0]))
                elif address == callbacks + 80:
                    payload.append(("coord", struct.unpack("<f", struct.pack("<I", arguments[0]))[0]))
                elif address == callbacks + 96:
                    payload.append(("short", arguments[0]))
                elif address == callbacks + 112:
                    calls.append("end")
                else:
                    self.fail(f"Unexpected boundary {address:#x}")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + popped)

            write(weapon + owner_offset, owner_edict, 9)
            write(weapon + sprite_offset, 77)
            write(owner_edict, 0, 9)
            write(owner_edict + 0x7c, owner)
            write(owner + 4, owner_vars)
            write(target, table)
            write(target + 4, target_vars)
            write(target_edict, 0, 9)
            write(target_edict + 0x7c, target)
            write(target_vars + 0x208, target_edict)
            floats(source, 100, 200, 300)
            floats(owner_vars + 0x16c, 1)
            write(table + 0x130, callbacks)
            write(table + 0x50, callbacks + 16)
            write(table + 0x54, callbacks + 32)
            for offset, callback in ((0xb8, 48), (0xc0, 64), (0xd4, 80), (0xc8, 96), (0xbc, 112)):
                write(engine + offset, callbacks + callback)
            for address in [callbacks + offset for offset in range(0, 128, 16)] + [sphere, trace, clear, apply, validate]:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for scenario in ("clear", "trace", "startsolid", "blocked", "no_damage", "dead", "dying", "owner"):
                with self.subTest(binary=binary, scenario=scenario):
                    calls.clear()
                    payload.clear()
                    found.clear()
                    floats(target_vars + 0x16c, 0 if scenario == "no_damage" else 1)
                    write(target_vars + 0x170, 2 if scenario == "dead" else 1 if scenario == "dying" else 0)
                    write(stack, stop, source, target_edict, 0x41400000) if windows else write(stack, stop, weapon, source, target_edict, 0x41400000)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.emu_start(entry, stop, count=3000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    self.assertEqual(len(found), 2)
                    if scenario in ("no_damage", "dead", "owner"):
                        self.assertEqual(calls, [])
                    elif scenario == "blocked":
                        self.assertEqual(calls, ["body", "trace"])
                    else:
                        traced = scenario in ("trace", "startsolid")
                        self.assertEqual(calls, ["body", "trace"] + (["clear", "attack", "apply"] if traced else ["damage"]) + ["begin", "end"])
                        endpoint = 100 if scenario == "startsolid" else 150 if traced else 200
                        expected = [("byte", 0)] + [("coord", value) for value in (100, 200, 300, endpoint, 200, 300)]
                        expected += [("short", 77)] + [("byte", value) for value in (0, 0, 1, 20, 100, 96, 180, 255, 255, 50)]
                        self.assertEqual(payload, expected)


if __name__ == "__main__":
    unittest.main()
