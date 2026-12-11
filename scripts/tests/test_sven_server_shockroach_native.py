import importlib.util
import math
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockRoachNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_native_change_schedule_primes_before_base_dispatch(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, base, detonate, flag in (
                ("server.so", 0x4dc0c6, 0x4c7cf6, 0xb1fcb8, 0x624),
                ("server.dll", 0x10247320, 0x10221480, 0x104eb878, 0x610)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, stack, stop = 0x20001000, 0x2001e000, 0x2001f000
            observed = []

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<2I", instance.mem_read(current + 4, 8))
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], roach)
                schedule = arguments[0] if windows else arguments[1]
                observed.append((schedule, instance.mem_read(roach + flag, 1)[0]))
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + (8 if windows else 4))

            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=base, end=base)
            for primed in (0, 1):
                for schedule in (detonate, 0x20002000):
                    observed.clear()
                    machine.mem_write(roach + flag, bytes([primed]))
                    values = (stop, schedule) if windows else (stop, roach, schedule)
                    machine.mem_write(stack, struct.pack("<" + "I" * len(values), *values))
                    machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(entry, stop, count=100)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    self.assertEqual(observed, [(schedule, 1 if schedule == detonate else primed)])

    def test_native_landing_task_waits_and_preserves_task_failure(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, flags, status in (
                ("server.so", 0x4db57e, 0x200, 0x298),
                ("server.dll", 0x102467b0, 0x1ec, 0x284)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, task, stack, stop = 0x20001000, 0x20002000, 0x20003000, 0x2001e000, 0x2001f000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            write(roach + 4, variables)
            write(task, 114, 0)
            for grounded in (0, 512):
                for ground in (0, 0x20004000):
                    for failed in (0, 1 << 30):
                        write(variables + 0x1a4, grounded)
                        write(variables + 0x19c, ground)
                        write(roach + flags, failed)
                        write(roach + status, 1)
                        write(stack, stop, task) if windows else write(stack, stop, roach, task)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.emu_start(entry, stop, count=100)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        actual = struct.unpack("<I", machine.mem_read(roach + status, 4))[0]
                        self.assertEqual(actual, 4 if (grounded or ground) and not failed else 1)

    def test_exclusive_hold_property_registration_names_active_item_byte(self):
        machine, linux = self.machine("server.so")
        for address in (0x2396ec, 0x263c8a):
            data = linux.read(address, 20)
            self.assertEqual(struct.unpack_from("<I", data, 4)[0], 0x1e4)
            name = 0xb14000 + struct.unpack_from("<i", data, 10)[0]
            self.assertEqual(linux.text(name), "bool m_bExclusiveHold")
        machine, image = self.machine("server.dll")
        for address in (0x103060eb, 0x103067ab):
            data = image.read(address, 20)
            self.assertEqual(data[0], 0x68)
            self.assertEqual(struct.unpack_from("<I", data, 1)[0], 0x1d4)
            self.assertEqual(data[5], 0x68)
            name = struct.unpack_from("<I", data, 6)[0]
            self.assertEqual(image.text(name), "bool m_bExclusiveHold")
            description = struct.unpack_from("<I", data, 12)[0]
            self.assertIn("must keep this weapon selected", image.text(description))

    def test_native_grant_tail_removes_only_unowned_item(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, remove, exits in (
                ("server.so", 0x4a0750, 0x54b12c, ()),
                ("server.dll", 0x102020ff, 0x1026a8c0, (0x10202133, 0x10202157))):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, owner_edict, stack, stop = 0x20001000, 0x20002000, 0x20003000, 0x2001d000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                if address in exits:
                    instance.reg_write(x86_const.UC_X86_REG_EIP, stop)
                    return
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                argument = struct.unpack("<I", instance.mem_read(current + 4, 4))[0]
                self.assertEqual(argument, weapon)
                calls.append("remove")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            for address in (remove,) + exits:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for state in ("no-item", "no-owner", "valid", "stale", "free", "no-private"):
                calls.clear()
                write(weapon + (0x1a4 if windows else 0x1b4),
                      0 if state == "no-owner" else owner_edict, 9)
                write(owner_edict, 1 if state == "free" else 0, 8 if state == "stale" else 9)
                write(owner_edict + 0x7c, 0 if state == "no-private" else owner)
                write(stack + 0x1c, 0, 0, 0, 0, stop)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_EBP, 0 if state == "no-item" else weapon)
                machine.reg_write(x86_const.UC_X86_REG_EDI, 0 if state == "no-item" else weapon)
                machine.emu_start(entry, stop, count=100)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(calls, [] if state in ("no-item", "valid") else ["remove"], (binary, state))

    def test_native_use_gate_active_weapon_flag_and_grant_failure(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, give, remove in (
                ("server.so", 0x4db6f6, 0x4a07a2, 0x508956),
                ("server.dll", 0x102470f0, 0x10201f50, 0x10250ff0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, player, table, weapon, weapon_edict, callbacks = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000,
                0x20005000, 0x20006000, 0x20007000)
            stack, stop = 0x2001e000, 0x2001f000
            scenario, calls = {}, []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<5I", instance.mem_read(current + 4, 20))
                cleanup = 0
                if address == callbacks:
                    instance.reg_write(x86_const.UC_X86_REG_EAX, scenario["player"])
                elif address == give:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], player)
                    values = arguments[:3] if windows else arguments[1:4]
                    self.assertEqual(image.text(values[0]), "weapon_shockrifle")
                    self.assertEqual(values[1:], (0x5000, 0))
                    instance.reg_write(x86_const.UC_X86_REG_EAX, scenario["grant"])
                    calls.append("grant")
                    cleanup = 12 if windows else 0
                elif address == remove:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], roach)
                    calls.append("remove")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(roach + 4, variables)
            write(player, table)
            write(table + 0xdc, callbacks)
            write(weapon_edict + 0x7c, weapon)
            for address in (callbacks, give, remove):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for dead, grounded, is_player, active, block, granted in (
                    (0, True, True, "valid", False, 0),
                    (0, True, True, "valid", False, 1),
                    (0, True, True, "valid", True, 1),
                    (0, True, True, "none", False, 1),
                    (0, True, True, "stale", True, 1),
                    (0, True, True, "free", True, 1),
                    (1, True, True, "valid", False, 1),
                    (0, False, True, "valid", False, 1),
                    (0, True, False, "valid", False, 1)):
                calls.clear()
                scenario.update(player=is_player, grant=granted)
                write(variables + 0x170, dead)
                write(variables + 0x1a4, 512 if grounded else 0)
                write(player + (0x900 if windows else 0x90c), 0 if active == "none" else weapon_edict,
                      8 if active == "stale" else 9)
                write(weapon_edict, 1 if active == "free" else 0, 9)
                machine.mem_write(weapon + (0x1d4 if windows else 0x1e4), bytes([block]))
                write(stack, stop, player, 0, 3, 0) if windows else write(stack, stop, roach, player, 0, 3, 0)
                machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(entry, stop, count=500)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                allowed = not dead and grounded and is_player and not (active == "valid" and block)
                self.assertEqual(calls, ["grant", "remove"] if allowed else [])

    def test_native_schedule_enum_meanings_and_roach_selection(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, base, globals_pointer, attack, thrown, detonate in (
                ("server.so", 0x4db776, 0x34632a, 0xb27e60, 0xb1fce0, 0xb1fca4, 0xb1fcb8),
                ("server.dll", 0x10247380, 0x101387e0, 0x104f9ccc,
                 0x104eb818, 0x104eb8a4, 0x104eb878)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, globals_address, stack, stop = 0x20001000, 0x20002000, 0x20003000, 0x2001e000, 0x2001f000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def invoke(address, kind):
                write(stack, stop, kind) if windows else write(stack, stop, roach, kind)
                machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(address, stop, count=500)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                return machine.reg_read(x86_const.UC_X86_REG_EAX)

            write(roach + 4, variables)
            write(globals_pointer, globals_address)
            for kind, name in ((25, "Range Attack1"), (34, "Die")):
                schedule = invoke(base, kind)
                pointer = struct.unpack("<I", machine.mem_read(schedule + 16, 4))[0]
                self.assertEqual(image.text(pointer), name)
            for pointer, name, tasks in (
                    (attack, "SRRangeAttack1", [(84, 0), (28, 0), (34, 0), (57, 1), (28, 0), (82, 0.5)]),
                    (thrown, "SRThrowDie", [(84, 0), (1, 0.1), (76, 0)]),
                    (detonate, "SRDetonate", [(84, 0), (1, 0.6), (115, 0)])):
                task_pointer, count, conditions, sounds, name_pointer = struct.unpack("<5I", image.read(pointer, 20))
                self.assertEqual(image.text(name_pointer), name)
                self.assertEqual(count, len(tasks))
                for index, (task, duration) in enumerate(tasks):
                    actual_task, actual_duration = struct.unpack("<If", image.read(task_pointer + 8 * index, 8))
                    self.assertEqual(actual_task, task)
                    self.assertAlmostEqual(actual_duration, duration, places=6)
            calls = []

            def fallback(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                kind = struct.unpack("<I", instance.mem_read(current + (4 if windows else 8), 4))[0]
                calls.append(kind)
                instance.reg_write(x86_const.UC_X86_REG_EAX, 0x20004000 + kind)
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + (8 if windows else 4))

            machine.hook_add(unicorn.UC_HOOK_CODE, fallback, begin=base, end=base)
            machine.ctl_remove_cache(base, base + 0x1000)
            machine.mem_write(roach + (0x60c if windows else 0x620), struct.pack("<f", 120))
            for kind in (25, 34, 11):
                for primed in (False, True):
                    for grounded in (False, True):
                        for ground_entity in (0, 0x20005000):
                            for now in (119, 120, 121):
                                calls.clear()
                                machine.mem_write(roach + (0x610 if windows else 0x624), bytes([primed]))
                                machine.mem_write(globals_address, struct.pack("<f", now))
                                write(variables + 0x1a4, 512 if grounded else 0)
                                write(variables + 0x19c, ground_entity)
                                if kind == 25:
                                    expected, expected_calls = attack, []
                                elif kind == 34 and primed:
                                    expected, expected_calls = detonate, []
                                elif kind == 34 and not grounded and not ground_entity:
                                    expected, expected_calls = thrown, []
                                else:
                                    base_kind = 34 if now >= 120 else kind
                                    expected, expected_calls = 0x20004000 + base_kind, [base_kind]
                                self.assertEqual(invoke(entry, kind), expected,
                                                 (binary, kind, primed, grounded, ground_entity, now, calls))
                                self.assertEqual(calls, expected_calls)

    def test_native_detonation_damage_message_and_repeat_gate(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, base_killed, radius, validate, engine, globals_pointer in (
                ("server.so", 0x4dbe08, 0x324a76, 0x326672, 0x32085a, 0xb27e80, 0xb27e60),
                ("server.dll", 0x10247180, 0x10120440, 0x10124130,
                 0x1011e180, 0x104f9cd0, 0x104f9ccc)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, target, target_vars, owner_edict, roach_table, target_table, callbacks, globals_address = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000,
                0x20006000, 0x20007000, 0x20008000, 0x20009000)
            stack, stop = 0x2001e000, 0x2001f000
            calls, messages, scenario = [], [], {}

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floats(address, *values):
                machine.mem_write(address, struct.pack("<" + "f" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<9I", instance.mem_read(current + 4, 36))
                cleanup = 0
                if address in (callbacks, callbacks + 16):
                    instance.reg_write(x86_const.UC_X86_REG_EAX,
                                       scenario["classification"] if address == callbacks else 8)
                elif address == callbacks + 32:
                    values = arguments[:4] if windows else arguments[1:5]
                    self.assertEqual(values[:2], (variables, owner_edict + 0x80))
                    self.assertEqual(struct.unpack("<f", struct.pack("<I", values[2]))[0], 33)
                    self.assertEqual(values[3], 0x1100)
                    calls.append("direct")
                    cleanup = 16 if windows else 0
                elif address == radius:
                    position = struct.unpack("<3f", instance.mem_read(current + 4, 12)) if windows else struct.unpack("<3f", instance.mem_read(arguments[0], 12))
                    values = arguments[3:9] if windows else arguments[1:7]
                    self.assertEqual(position, (1.25, -123.5, 70000))
                    self.assertEqual(values[:2], (variables, owner_edict + 0x80))
                    self.assertEqual(struct.unpack("<2f", struct.pack("<2I", *values[2:4])), (40, 100))
                    self.assertEqual(values[4:], (0, 0x1100))
                    calls.append("radius")
                elif address == callbacks + 48:
                    self.assertEqual(arguments[:2], (4, 51))
                    messages.append(bytearray())
                    calls.append("begin")
                elif address == callbacks + 64:
                    messages[-1].extend(struct.pack("<I", arguments[0]))
                elif address == callbacks + 80:
                    messages[-1].append(arguments[0])
                elif address == callbacks + 96:
                    calls.append("end")
                elif address == base_killed:
                    self.assertEqual(arguments[:2] if windows else arguments[1:3], (target_vars, 1))
                    calls.append("killed")
                    cleanup = 8 if windows else 0
                else:
                    self.assertEqual(address, validate)
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(roach, roach_table, variables)
            write(target, target_table, target_vars)
            write(variables + 0x198, owner_edict)
            write(roach_table + 0x48, callbacks + 16)
            write(target_table + 0x48, callbacks)
            write(target_table + 0x54, callbacks + 32)
            write(globals_pointer, globals_address)
            floats(globals_address, 100)
            floats(variables + 8, 1.25, -123.5, 70000)
            floats(0x104e382c if windows else 0xb18554, 33)
            floats(0x104e3840 if windows else 0xb18540, 40)
            write(0x104fa3b8 if windows else 0xb2b4ec, 51)
            for offset, callback in ((0xb8, 48), (0xd4, 64), (0xc0, 80), (0xbc, 96)):
                write(engine + offset, callbacks + callback)
            for address in [callbacks + offset for offset in range(0, 112, 16)] + [radius, validate, base_killed]:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for damageable, classification in ((True, 1), (False, 1), (True, 8)):
                scenario["classification"] = classification
                floats(target_vars + 0x16c, 1 if damageable else 0)
                machine.mem_write(roach + (0x611 if windows else 0x625), b"\x00")
                for repeated in (False, True):
                    calls.clear()
                    messages.clear()
                    write(stack, stop, target_vars, 1, target) if windows else write(stack, stop, roach, target_vars, 1, target)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(entry, stop, count=2000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    expected = (["direct"] if damageable and classification != 8 else []) + ["radius", "begin", "end", "killed"]
                    self.assertEqual(calls, ["killed"] if repeated else expected)
                    self.assertEqual(messages, [] if repeated else [struct.pack("<3fB", 1.25, -123.5, 70000, 64)])
                    self.assertEqual(struct.unpack("<I", machine.mem_read(variables + 0xb8, 4))[0], 0)
                    self.assertEqual(struct.unpack("<f", machine.mem_read(variables + 0x16c, 4))[0], 0)
                    self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(variables + 0x104, 4))[0], 100.1, places=4)

    def test_native_spawn_and_small_virtuals(self):
        import unicorn
        from unicorn import x86_const

        for binary, table, entry, model, model_check, size, health, globals_pointer in (
                ("server.so", 0xae3c48, 0x4db308, 0x566b20, 0x2fecb8,
                 0x548402, 0xb18aa4, 0xb27e60),
                ("server.dll", 0x1043aef8, 0x10246470, 0x102a4470, 0x100feb80,
                 0x10265c70, 0x104e32dc, 0x104f9ccc)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            self.assertEqual(struct.unpack("<I", image.read(table + 4, 4))[0], entry)
            roach, variables, edict, virtuals, callbacks, globals_address = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000, 0x20006000)
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<3I", instance.mem_read(current + 4, 12))
                if address == model_check:
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 0)
                elif address == model:
                    calls.append("model")
                    self.assertEqual(arguments[0], edict)
                    self.assertEqual(image.text(arguments[1]), "models/w_shock_rifle.mdl")
                elif address == size:
                    calls.append("size")
                    self.assertEqual(arguments[0], variables)
                    self.assertEqual(struct.unpack("<3f", instance.mem_read(arguments[1], 12)), (-12, -12, 0))
                    self.assertEqual(struct.unpack("<3f", instance.mem_read(arguments[2], 12)), (12, 12, 24))
                else:
                    calls.append("precache" if address == callbacks else "monster-init")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            write(roach, virtuals, variables)
            write(variables + 0x208, edict)
            write(virtuals + 0xc, callbacks)
            write(virtuals + (0x1c0 if windows else 0x1c4), callbacks + 16)
            write(globals_pointer, globals_address)
            machine.mem_write(globals_address, struct.pack("<f", 100))
            machine.mem_write(health, struct.pack("<f", 17))
            for address in (model, model_check, size, callbacks, callbacks + 16):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for initial_health in (0, 25):
                calls.clear()
                machine.mem_write(variables + 0x160, struct.pack("<f", initial_health))
                write(stack, stop) if windows else write(stack, stop, roach)
                machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(entry, stop, count=500)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(calls, ["precache", "model", "size", "monster-init"])
                self.assertEqual(struct.unpack("<f", machine.mem_read(variables + 0x160, 4))[0], initial_health or 17)
                self.assertEqual(struct.unpack("<II", machine.mem_read(variables + 0x108, 8)), (4, 3))
                self.assertEqual(struct.unpack("<3f", machine.mem_read(variables + 0x174, 12)), (0, 0, 20))
                self.assertEqual(struct.unpack("<I", machine.mem_read(roach + (0x470 if windows else 0x484), 4))[0], 195)
                self.assertEqual(struct.unpack("<f", machine.mem_read(roach + (0x60c if windows else 0x620), 4))[0], 120)
            address = struct.unpack("<I", image.read(table + 9 * 4, 4))[0]
            write(stack, stop) if windows else write(stack, stop, roach)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(address, stop, count=20)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 10)

    def test_native_range_boundaries_and_no_secondary(self):
        from unicorn import x86_const

        for binary, primary, secondary in (("server.so", 0x4dafca, 0x4db01a),
                                          ("server.dll", 0x102470a0, 0x102470e0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, stack, stop = 0x20001000, 0x20002000, 0x2001e000, 0x2001f000
            machine.mem_write(roach + 4, struct.pack("<I", variables))
            for grounded in (False, True):
                machine.mem_write(variables + 0x1a4, struct.pack("<I", 512 if grounded else 0))
                for dot in (0.5, 0.65, 0.650001, 1):
                    rounded_dot = struct.unpack("<f", struct.pack("<f", dot))[0]
                    for distance in (0, 256, 256.01):
                        for entry, expected in ((primary, grounded and distance <= 256 and rounded_dot >= 0.65),
                                                (secondary, False)):
                            payload = struct.pack("<Iff", stop, dot, distance) if windows else struct.pack("<IIff", stop, roach, dot, distance)
                            machine.mem_write(stack, payload)
                            machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                            machine.emu_start(entry, stop, count=100)
                            self.assertEqual(bool(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255), expected)

    def test_native_leap_velocity_event_cooldown_and_stale_enemy(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, set_origin, vectors, sound, fallback, engine, globals_pointer in (
                ("server.so", 0x4dba94, 0x548462, 0x5461ba, 0x4eb726, 0x407bb0, 0xb27e80, 0xb27e60),
                ("server.dll", 0x10246cf0, 0x10266e30, 0x10266430,
                 0x1023ede0, 0x101cb1c0, 0x104f9cd0, 0x104f9ccc)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, enemy, enemy_vars, enemy_edict, globals_address, callbacks, event = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000,
                0x20005000, 0x20006000, 0x20007000, 0x20008000)
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<4I", instance.mem_read(current + 4, 16))
                cleanup = 0
                calls.append(address)
                if address == set_origin:
                    self.assertEqual(arguments[0], variables)
                    instance.mem_write(variables + 8, bytes(instance.mem_read(arguments[1], 12)))
                elif address == vectors:
                    self.assertEqual(arguments[0], variables + 0x50)
                elif address == callbacks + 16:
                    self.assertEqual(arguments[:2], (0, 1))
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 1)
                elif address == sound:
                    self.assertEqual(image.text(arguments[2]), "shockroach/shock_jump2.wav")
                elif address == fallback:
                    cleanup = 4 if windows else 0
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(roach + 4, variables)
            write(enemy + 4, enemy_vars)
            write(enemy_edict, 0, 9)
            write(enemy_edict + 0x7c, enemy)
            write(globals_pointer, globals_address)
            machine.mem_write(globals_address, struct.pack("<f", 100))
            machine.mem_write(globals_address + 0x28, struct.pack("<6f", 0.6, 0.8, 0, 0, 0, 1))
            write(engine + 0xe4, callbacks)
            write(engine + 0x168, callbacks + 16)
            machine.mem_write(callbacks, b"\xd9\x05" + struct.pack("<I", callbacks + 64) + b"\xc3")
            for address in (set_origin, vectors, sound, fallback, callbacks + 16):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for mode in ("none", "valid", "stale"):
                for target in ((100, 40, 10), (2000, -1000, 500)):
                    calls.clear()
                    machine.mem_write(callbacks + 64, struct.pack("<f", 800))
                    write(roach + (0x1f0 if windows else 0x204), enemy_edict if mode != "none" else 0,
                          8 if mode == "stale" else 9)
                    machine.mem_write(variables + 8, struct.pack("<3f", 10, 20, 30))
                    machine.mem_write(enemy_vars + 8, struct.pack("<3f", *target))
                    machine.mem_write(enemy_vars + 0x174, struct.pack("<3f", 0, 0, 20))
                    write(variables + 0x1a4, 512)
                    write(event, 2)
                    write(stack, stop, event) if windows else write(stack, stop, roach, event)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.emu_start(entry, stop, count=2000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    velocity = struct.unpack("<3f", machine.mem_read(variables + 0x20, 12))
                    if mode == "valid":
                        vertical = math.sqrt(1600 * max(target[2] + 20 - 31, 16))
                        expected = [(target[0] - 10) * 800 / vertical,
                                    (target[1] - 20) * 800 / vertical, vertical]
                        speed = math.sqrt(sum(component * component for component in expected))
                        expected = [component * min(1, 650 / speed) for component in expected]
                    else:
                        expected = [210, 280, 350]
                    for actual, wanted in zip(velocity, expected):
                        self.assertAlmostEqual(actual, wanted, delta=0.001)
                    self.assertEqual(struct.unpack("<I", machine.mem_read(variables + 0x1a4, 4))[0] & 512, 0)
                    self.assertEqual(struct.unpack("<f", machine.mem_read(roach + (0x490 if windows else 0x4a4), 4))[0], 102)
                    self.assertEqual(calls, [set_origin, vectors, callbacks + 16, sound])

    def test_native_leap_touch_damage_and_touch_clear_gates(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, sound, bite in (("server.so", 0x4db966, 0x4eb726, 0xb18a90),
                                          ("server.dll", 0x102469e0, 0x1023ede0, 0x104e32f0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            roach, variables, target, target_vars, roach_table, target_table, callbacks = (
                0x20001000, 0x20002000, 0x20003000, 0x20004000,
                0x20005000, 0x20006000, 0x20007000)
            stack, stop = 0x2001e000, 0x2001f000
            calls, scenario = [], {}

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<5I", instance.mem_read(current + 4, 20))
                cleanup = 0
                if address in (callbacks, callbacks + 16):
                    instance.reg_write(x86_const.UC_X86_REG_EAX,
                                       scenario["classification"] if address == callbacks else 8)
                elif address == callbacks + 32:
                    args = arguments[:4] if windows else arguments[1:5]
                    self.assertEqual(args[:2], (variables, variables))
                    self.assertEqual(struct.unpack("<f", struct.pack("<I", args[2]))[0], 12)
                    self.assertEqual(args[3], 4)
                    calls.append("damage")
                    cleanup = 16 if windows else 0
                elif address == callbacks + 48:
                    self.assertEqual(arguments[:2], (0, 0))
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 0)
                elif address == sound:
                    self.assertEqual(image.text(arguments[2]), "shockroach/shock_bite.wav")
                    calls.append("sound")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

            write(roach, roach_table, variables)
            write(target, target_table, target_vars)
            write(roach_table + 0x48, callbacks + 16)
            write(target_table + 0x48, callbacks)
            write(target_table + 0x54, callbacks + 32)
            machine.mem_write(bite, struct.pack("<f", 12))
            engine = 0x104f9cd0 if windows else 0xb27e80
            write(engine + 0x168, callbacks + 48)
            for address in (callbacks, callbacks + 16, callbacks + 32, callbacks + 48, sound):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            touch = 0x44 if windows else 0x48
            for grounded, damageable, classification in ((False, True, 1), (True, True, 1),
                                                         (False, False, 1), (False, True, 8)):
                calls.clear()
                scenario["classification"] = classification
                write(variables + 0x1a4, 512 if grounded else 0)
                machine.mem_write(target_vars + 0x16c, struct.pack("<f", 1 if damageable else 0))
                write(roach + touch, 0x1234)
                if not windows:
                    write(roach + touch + 4, 0x5678)
                write(stack, stop, target) if windows else write(stack, stop, roach, target)
                machine.reg_write(x86_const.UC_X86_REG_ECX, roach)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(entry, stop, count=500)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                accepted = damageable and classification != 8
                self.assertEqual(calls, ["sound", "damage"] if accepted and not grounded else [])
                self.assertEqual(struct.unpack("<I", machine.mem_read(roach + touch, 4))[0], 0 if accepted else 0x1234)


if __name__ == "__main__":
    unittest.main()
