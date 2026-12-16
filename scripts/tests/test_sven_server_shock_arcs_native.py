import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockArcsNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def run_arcs(self, hits, fractions=None, movement=None, damage_deadline=99,
                 consume_deadline=101, override=0, friendly=False, armor=90,
                 binary="server.so", damageable=None, allsolid=None,
                 alive=True, relationship=-1):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine(binary)
        windows = binary.endswith("dll")
        entry = 0x10244600 if windows else 0x4de4dc
        trace_call = 0x10268250 if windows else 0x548312
        consume_call = 0x102455d0 if windows else 0x4de468
        clear_call = 0x102abbe0 if windows else 0x55eafe
        apply_call = 0x102abc00 if windows else 0x55eb28
        effects_call = 0x10244d30 if windows else 0x4dcde2
        owner_offset, consume_offset, override_offset, armor_offset, event_offset = (
            (0x1a4, 0x260, 0x20c, 0x264, 0x234) if windows else
            (0x1b4, 0x26c, 0x218, 0x270, 0x240))
        weapon, variables, owner, owner_vars, owner_edict = (0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000)
        table, callbacks, globals_address, source = (0x20006000, 0x20007000, 0x20008000, 0x20009000)
        stack, stop = 0x2001e000, 0x2001f000
        fractions = fractions or [0.25 if hit is not None else 1 for hit in hits]
        movement = movement or [4] * 4
        damageable = damageable or [1] * 4
        allsolid = allsolid or [False] * 4
        traces, damage, effects, calls = [], [], [], []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def floats(address, *values):
            machine.mem_write(address, struct.pack("<" + "f" * len(values), *values))

        def scalar(address):
            return struct.unpack("<f", machine.mem_read(address, 4))[0]

        def target(index):
            return 0x20010000 + index * 0x600

        def boundary(instance, address, length, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<12I", instance.mem_read(current + 4, 48))
            popped = 0
            if address == trace_call:
                self.assertEqual(arguments[2:4], (0, owner_edict))
                start = struct.unpack("<fff", instance.mem_read(arguments[0], 12))
                end = struct.unpack("<fff", instance.mem_read(arguments[1], 12))
                self.assertEqual(start, (100, 200, 300))
                index = len(traces)
                self.assertLess(index, 4)
                traces.append(end)
                output = arguments[4]
                instance.mem_write(output, bytes(56))
                write(output, int(allsolid[index]))
                floats(output + 0x10, fractions[index])
                floats(output + 0x14, *(start[axis] + (end[axis] - start[axis]) * fractions[index]
                                       for axis in range(3)))
                if hits[index] is not None:
                    write(output + 0x30, target(hits[index]) + 0x200)
            elif address == callbacks:
                self.assertEqual(arguments[:3], (1, owner_edict, 123))
                self.assertEqual(arguments[3], 0)
                for pointer in arguments[4:6]:
                    self.assertEqual(bytes(instance.mem_read(pointer, 12)), bytes(12))
                self.assertEqual(arguments[6:], (0, 0, 0, 0, 0, 0))
                calls.append("event")
            elif address == consume_call:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                self.assertEqual(arguments[0] if windows else arguments[1], 1)
                calls.append("consume")
                popped = 4 if windows else 0
            elif address == clear_call:
                calls.append("clear")
            elif address == callbacks + 16:
                instance.reg_write(x86_const.UC_X86_REG_EAX, int(friendly))
            elif address == callbacks + 32:
                instance.reg_write(x86_const.UC_X86_REG_EAX, int(alive))
            elif address == callbacks + 48:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], owner)
                self.assertEqual(arguments[1] if windows else arguments[2], 0)
                instance.reg_write(x86_const.UC_X86_REG_EAX, relationship & 0xffffffff)
                popped = 8 if windows else 0
            elif address == callbacks + 64:
                entity = instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0]
                index = (entity - target(0)) // 0x600
                self.assertIn(index, range(4))
                self.assertEqual(arguments[0] if windows else arguments[1], owner_vars)
                self.assertEqual(arguments[6] if windows else arguments[5], 0x08000100)
                damage.append((index, struct.unpack("<f", struct.pack("<I", arguments[1] if windows else arguments[2]))[0]))
                calls.append("trace_attack")
                popped = 28 if windows else 0
            elif address == apply_call:
                self.assertEqual(arguments[:2], (owner_vars, owner_vars))
                calls.append("apply")
            elif address == callbacks + 80:
                floats(arguments[0], 10, 20, 30)
                instance.reg_write(x86_const.UC_X86_REG_EAX, arguments[0])
                popped = 4
            elif address == effects_call:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                self.assertIn(arguments[1] if windows else arguments[2], [target(index) + 0x200 for index in range(4)])
                effects.append(struct.unpack("<f", struct.pack("<I", arguments[2] if windows else arguments[3]))[0])
                popped = 12 if windows else 0
            elif windows and address == 0x1038edf9:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX),
                                 struct.unpack("<I", instance.mem_read(0x104ef180, 4))[0])
            else:
                self.fail(f"Unexpected boundary {address:#x}")
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + popped)

        write(weapon + 4, variables)
        write(weapon + owner_offset, owner_edict, 9)
        write(owner_edict, 0, 9)
        write(owner_edict + 0x7c, owner)
        write(owner, table)
        write(owner + 4, owner_vars)
        write(owner_vars + 0x208, owner_edict)
        write(table + 0x44, callbacks + 48)
        write(0x104f9ccc if windows else 0xb27e60, globals_address)
        floats(globals_address, 100)
        floats(globals_address + 0x28, 1, 0, 0, 0, 1, 0, 0, 0, 1)
        floats(source, 100, 200, 300)
        floats(source + 16, 0, 0, 1)
        floats(variables + 0x1e4, damage_deadline)
        floats(weapon + consume_offset, consume_deadline)
        floats(weapon + override_offset, override)
        floats(weapon + armor_offset, 3.5)
        floats(0x104e3aac if windows else 0xb182c8 + 12, 2)
        machine.mem_write(weapon + event_offset, struct.pack("<H", 123))
        write(0x104f9ebc if windows else 0xb27e80 + 0x1ec, callbacks)
        for index in range(4):
            entity = target(index)
            write(entity, table + 0x400)
            write(entity + 4, entity + 0x300)
            write(entity + 0x200, 0, 9)
            write(entity + 0x27c, entity)
            floats(entity + 0x300 + 0x16c, damageable[index])
            write(entity + 0x300 + 0x108, movement[index])
            write(entity + 0x300 + 0x208, entity + 0x200)
            floats(entity + 0x300 + 0x1b8, 100, armor)
        for offset, callback in ((0xdc, 16), (0xc0, 32), (0x50, 64), (0x124, 80)):
            write(table + 0x400 + offset, callbacks + callback)
        boundaries = [callbacks + offset for offset in range(0, 96, 16)] + [trace_call, consume_call, clear_call, apply_call, effects_call]
        if windows:
            boundaries.append(0x1038edf9)
        for address in boundaries:
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        write(stack, stop, source, source + 16) if windows else write(stack, stop, weapon, source, source + 16)
        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
        machine.emu_start(entry, stop, count=10000)
        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
        self.assertEqual(len(traces), 4)
        self.assertEqual(calls[-1], "event")
        return {
            "traces": traces, "damage": damage, "effects": effects, "calls": calls,
            "damage_deadline": scalar(variables + 0x1e4),
            "consume_deadline": scalar(weapon + consume_offset),
            "armor": [scalar(target(index) + 0x300 + 0x1bc) for index in range(4)],
        }

    def test_four_directions_and_independent_consume_gate(self):
        for deadline, consumed in ((99, True), (100, True), (101, False)):
            result = self.run_arcs([None] * 4, consume_deadline=deadline)
            expected = [(1124, 200, 300), (1118.88, 200, 198.112),
                        (1118.88, 200, 401.888), (1118.88, 301.888, 300)]
            for actual, position in zip(result["traces"], expected):
                for coordinate, value in zip(actual, position):
                    self.assertAlmostEqual(coordinate, value, places=3)
            self.assertEqual(result["calls"], ["consume", "event"] if consumed else ["event"])
            self.assertAlmostEqual(result["consume_deadline"], 100.08 if consumed else deadline, places=4)
            self.assertEqual(result["damage"], [])
            self.assertEqual(result["damage_deadline"], 99)

    def test_missed_arcs_transfer_to_selected_target(self):
        result = self.run_arcs([0, None, None, None])
        self.assertEqual(result["damage"], [(0, 8)])
        self.assertEqual(result["effects"], [8])
        self.assertAlmostEqual(result["damage_deadline"], 100.2, places=4)

    def test_duplicate_hits_are_not_divided_and_effects_are_coalesced(self):
        result = self.run_arcs([0, 0, 0, 0])
        self.assertEqual(result["damage"], [(0, 2)] * 4)
        self.assertEqual(result["effects"], [8])
        self.assertEqual(result["calls"].count("apply"), 4)
        result = self.run_arcs([0, 1, 2, 3], override=100)
        self.assertEqual(result["damage"], [(index, 10) for index in range(4)])
        result = self.run_arcs([0, 0, None, None])
        self.assertEqual(result["damage"], [(0, 6), (0, 2)])
        self.assertEqual(result["effects"], [12])

    def test_mobile_target_priority_then_nearest_trace(self):
        cases = [
            ([0, 4, 0, 0], [(1, 8)]),
            ([0, 5, 0, 0], [(1, 8)]),
            ([4, 4, 0, 0], [(0, 6), (1, 2)]),
            ([0, 0, 0, 0], [(0, 8)]),
        ]
        for movement, damage in cases:
            for binary in ("server.so", "server.dll"):
                result = self.run_arcs([0, 1, None, None], fractions=[0.1, 0.5, 1, 1],
                                       movement=movement, binary=binary)
                self.assertEqual(result["damage"], damage)

    def test_undamageable_and_allsolid_traces(self):
        for binary in ("server.so", "server.dll"):
            result = self.run_arcs([0, None, None, None], damageable=[0, 1, 1, 1], binary=binary)
            self.assertEqual(result["damage"], [])
            self.assertEqual(result["effects"], [])
            self.assertAlmostEqual(result["damage_deadline"], 100.2, places=4)
            result = self.run_arcs([0, None, None, None], allsolid=[True, False, False, False], binary=binary)
            self.assertEqual(result["damage"], [])
            self.assertEqual(result["damage_deadline"], 99)

    def test_damage_gate_is_strict_but_consumption_is_inclusive(self):
        for deadline in (100, 101):
            result = self.run_arcs([0, 0, 0, 0], damage_deadline=deadline, consume_deadline=100)
            self.assertEqual(result["damage"], [])
            self.assertEqual(result["effects"], [])
            self.assertEqual(result["calls"], ["consume", "event"])
            self.assertEqual(result["damage_deadline"], deadline)

    def test_friendly_branch_charges_armor_without_trace_damage(self):
        result = self.run_arcs([0, 0, 0, 0], friendly=True)
        self.assertEqual(result["damage"], [])
        self.assertEqual(result["armor"], [100, 90, 90, 90])
        self.assertEqual(result["effects"], [8])
        result = self.run_arcs([0, None, None, None], friendly=True, armor=99)
        self.assertEqual(result["armor"][0], 100)
        result = self.run_arcs([0, None, None, None], friendly=True, armor=101)
        self.assertEqual(result["armor"][0], 101)
        for case in ({"alive": False}, {"relationship": 0}, {"relationship": 1}):
            result = self.run_arcs([0, None, None, None], friendly=True, **case)
            self.assertEqual(result["damage"], [(0, 8)])
            self.assertEqual(result["armor"][0], 90)

    def test_windows_matches_linux_secondary_boundaries(self):
        cases = [
            {"hits": [None] * 4, "consume_deadline": 100},
            {"hits": [0, None, None, None]},
            {"hits": [0, 0, 0, 0]},
            {"hits": [0, 1, 2, 3], "override": 100},
            {"hits": [0, 0, 0, 0], "friendly": True},
            {"hits": [0, None, None, None], "friendly": True, "armor": 101},
            {"hits": [0, 0, 0, 0], "damage_deadline": 100},
        ]
        for case in cases:
            with self.subTest(case=case):
                linux = self.run_arcs(**case)
                windows = self.run_arcs(binary="server.dll", **case)
                for key in ("damage", "effects", "calls", "damage_deadline", "consume_deadline", "armor"):
                    self.assertEqual(windows[key], linux[key], key)
                for first, second in zip(windows["traces"], linux["traces"]):
                    for actual, expected in zip(first, second):
                        self.assertAlmostEqual(actual, expected, places=3)

    def run_entries(self, consume_deadline=0):
        import unicorn
        from unicorn import x86_const

        observations = []
        for binary, entry, owner_offset, ammo_offset, ammo_base, state_offset, timer_offset, volume_offset, gun_slot, empty_slot, vectors, create, arcs, stop_beam, depletion, sound in (
                ("server.so", 0x4df488, 0x1b4, 0x1f8, 0x924, 0x268, 0x26c, 0x674, 0x2ec, 0x24c, 0x5461ba, 0x4dd2fc, 0x4de4dc, 0x4dd5fe, 0x4ddfe4, 0x4eb726),
                ("server.dll", 0x102442d0, 0x1a4, 0x1ec, 0x918, 0x25c, 0x260, 0x664, 0x2e8, 0x248, 0x10266430, 0x102452c0, 0x10244600, 0x102451b0, 0x10245ff0, 0x1023ede0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, variables, owner, owner_vars, owner_edict = (0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000)
            table, callbacks, globals_address = 0x20006000, 0x20007000, 0x20008000
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floats(address, *values):
                machine.mem_write(address, struct.pack("<" + "f" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<10I", instance.mem_read(current + 4, 40))
                popped = 0
                if address == callbacks:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[1], owner)
                    floats(arguments[0], 100, 200, 300)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, arguments[0])
                    popped = 4
                elif address == vectors:
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[0], 12)), (11, 22, 33))
                elif address == arcs:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                    position, direction = arguments[:2] if windows else arguments[1:3]
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(position, 12)), (100, 200, 300))
                    self.assertEqual(struct.unpack("<fff", instance.mem_read(direction, 12)), (11, 22, 33) if windows else (1, 0, 0))
                    calls.append("arcs")
                    popped = 8 if windows else 0
                elif address == sound:
                    self.assertEqual(arguments[0], owner_edict)
                    self.assertEqual(arguments[1], 1 if not calls else 6)
                    self.assertEqual(arguments[3:9], (0x3f800000, 0x3f4ccccd, 0, 100, 0, 0))
                    calls.append(image.text(arguments[2]))
                elif address in (create, stop_beam, depletion, callbacks + 16):
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], weapon)
                    calls.append({create: "create", stop_beam: "stop", depletion: "depleted", callbacks + 16: "empty"}[address])
                else:
                    self.fail(f"Unexpected boundary {address:#x}")
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + popped)

            write(weapon, table + 0x400)
            write(weapon + 4, variables)
            write(weapon + owner_offset, owner_edict, 9)
            write(weapon + ammo_offset, 3)
            write(owner_edict, 0, 9)
            write(owner_edict + 0x7c, owner)
            write(owner, table)
            write(owner + 4, owner_vars)
            write(owner_vars + 0x208, owner_edict)
            floats(owner_vars + 0x68, 1, 2, 3, 10, 20, 30)
            write(table + gun_slot, callbacks)
            write(table + 0x400 + empty_slot, callbacks + 16)
            write(0x104f9ccc if windows else 0xb27e60, globals_address)
            floats(globals_address, 100)
            floats(globals_address + 0x28, 1, 0, 0)
            for address in (callbacks, callbacks + 16, vectors, create, arcs, stop_beam, depletion, sound):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for state, reserve, water in ((0, 100, False), (1, 100, False), (2, 100, False),
                                          (0, 0, False), (1, 0, False), (0, 100, True),
                                          (1, 100, True), (0, 3, True), (1, 3, True)):
                with self.subTest(binary=binary, state=state, reserve=reserve, water=water):
                    calls.clear()
                    write(weapon + state_offset, state)
                    floats(weapon + timer_offset, consume_deadline)
                    floats(variables + 0x1e4, 0)
                    write(owner + ammo_base + 12, reserve)
                    write(owner + volume_offset, 0)
                    write(owner_vars + 0x1a4, 16 if water else 0)
                    write(stack, stop) if windows else write(stack, stop, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.emu_start(entry, stop, count=2000)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    remaining = max(0, reserve - (5 if water else 0))
                    expected = ["depleted"] if water and 0 < reserve <= 5 else []
                    if state == 0:
                        expected += ["debris/beamstart15.wav", "weapons/lhit.wav", "create"] if remaining else ["empty"]
                    elif state == 1:
                        expected += ["arcs"] + ([] if remaining else ["stop"])
                    self.assertEqual(calls, expected)
                    self.assertEqual(struct.unpack("<I", machine.mem_read(owner + ammo_base + 12, 4))[0], remaining)
                    started = state == 0 and remaining > 0
                    self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + state_offset, 4))[0],
                                     1 if started else 0 if state == 1 and not remaining else state)
                    self.assertEqual(struct.unpack("<f", machine.mem_read(weapon + timer_offset, 4))[0], 100 if started else consume_deadline)
                    self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(variables + 0x1e4, 4))[0],
                                           100.2 if started else 0, places=4)
                    self.assertEqual(struct.unpack("<I", machine.mem_read(owner + volume_offset, 4))[0],
                                     450 if started or state == 1 else 0)
                    observations.append({
                        "binary": binary, "state": state, "reserve": reserve, "water": water,
                        "calls": list(calls), "remaining": remaining,
                        "state_after": struct.unpack("<I", machine.mem_read(weapon + state_offset, 4))[0],
                        "volume": struct.unpack("<I", machine.mem_read(owner + volume_offset, 4))[0],
                        "consume_deadline": struct.unpack("<f", machine.mem_read(weapon + timer_offset, 4))[0],
                        "damage_deadline": struct.unpack("<f", machine.mem_read(variables + 0x1e4, 4))[0],
                    })
        return observations

    def test_secondary_entry_start_continue_empty_and_water_cost(self):
        self.run_entries()


if __name__ == "__main__":
    unittest.main()
