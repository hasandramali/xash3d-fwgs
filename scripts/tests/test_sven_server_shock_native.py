import importlib.util
import json
import struct
import unittest

from test_sven_server_foundations import ROOT, SNAPSHOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file()
                         for name in ("server.so", "server.dll")),
                     "Optional pinned originals and Unicorn required")
class ShockNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_inventory_does_not_claim_completed_weapon(self):
        contract = json.loads(SNAPSHOT.read_text())["shockrifle_contract"]
        self.assertTrue(contract["status"].startswith("research:"))
        self.assertEqual(contract["ammo_name"], "shock charges")
        self.assertEqual((contract["id"], contract["maximum"], contract["flags"]), (28, 100, 6))
        decay = contract["low_charge_decay"]
        self.assertEqual(decay["threshold_inclusive"], 30)
        self.assertEqual(decay["base_interval"], 0.05)
        self.assertEqual(decay["remaining_divisor"], 60)
        self.assertEqual(contract["projectile"]["impact_decals"], ["{ofscorch1", "{ofscorch2", "{ofscorch3"])
        depletion = contract["depletion_contract"]
        self.assertEqual(depletion["direct_damage_cvar"], "sk_shockroach_dmg_xpl_touch")
        self.assertEqual(depletion["radius_damage_cvar"], "sk_shockroach_dmg_xpl_splash")
        self.assertEqual(depletion["radius_multiplier"], 2.5)
        self.assertEqual([message["bytes"] for message in depletion["messages"]], [13, 1])
        secondary = contract["secondary_contract"]
        self.assertEqual(secondary["trace_count"], 4)
        self.assertEqual(secondary["trace_length"], 1024)
        self.assertEqual(secondary["damage_cvar"], "sk_plr_shockrifle_beam")
        self.assertEqual(secondary["damage_interval"], 0.2)
        self.assertEqual(secondary["consume_interval"], 0.08)
        self.assertEqual(secondary["water_entry_cost"], 5)
        area = contract["area_hit_contract"]
        self.assertEqual((area["radius"], area["damage_divisor"]), (256, 1.5))
        self.assertEqual(area["beam"]["bytes_after_sprite"], [0, 0, 1, 20, 100, 96, 180, 255, 255, 50])
        self.assertEqual(contract["holster_contract"]["beam_handles_removed"], 4)
        muzzle = contract["muzzle_contract"]
        self.assertEqual(muzzle["sprite"], "sprites/blueflare1.spr")
        self.assertEqual(muzzle["attachments"], [1, 2, 3, 4])
        self.assertEqual((muzzle["scale"], muzzle["rendermode"], muzzle["renderfx"]), (0.5, 3, 14))
        self.assertEqual(muzzle["rendercolor"], [96, 180, 255])
        prime = contract["priming_contract"]
        self.assertEqual(prime["threshold_inclusive"], 30)
        self.assertEqual((prime["message"]["name"], prime["message"]["bytes"]), ("SRPrimed", 5))

    def test_metadata_both_binaries(self):
        from unicorn import x86_const

        for binary, address, globals_pointer, id_offset in (
                ("server.so", 0x4dc710, 0xb27e60, 0x1c4),
                ("server.dll", 0x102434d0, 0x104f9ccc, 0x1b4)):
            machine, image = self.machine(binary)
            weapon, variables, output = 0x20001000, 0x20002000, 0x20003000
            globals_address, strings = 0x20004000, 0x20005000
            stack, stop = 0x2001e000, 0x2001f000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            write(weapon + 4, variables)
            write(variables, 0x42)
            write(globals_pointer, globals_address)
            write(globals_address + 0x98, strings)
            write(stack, stop, output) if binary.endswith("dll") else write(stack, stop, weapon, output)
            machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(address, stop, count=100)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255, 1)
            fields = struct.unpack("<15i", machine.mem_read(output, 60))
            self.assertEqual(fields[:2], (9, 0))
            self.assertEqual(image.text(fields[2]), "shock charges")
            self.assertEqual(fields[3:10], (100, 0, -1, 0, -1, 0, -1))
            self.assertEqual(fields[10:], (strings + 0x42, -1, 28, 6, 25))
            self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + id_offset, 4))[0], 28)

    def test_projectile_spawn_both_binaries(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, globals_pointer, model, size, origin, think in (
                ("server.so", 0x4dff26, 0xb27e60, 0x566b20, 0x548402, 0x548462, 0x4e4d18),
                ("server.dll", 0x10242b60, 0x104f9ccc, 0x102a4470, 0x10265c70, 0x10266e30, 0x10242c20)):
            machine, image = self.machine(binary)
            projectile, variables, edict, globals_address = 0x20001000, 0x20002000, 0x20003000, 0x20004000
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<III", instance.mem_read(current + 4, 12))
                if address == model:
                    self.assertEqual(arguments[0], edict)
                    self.assertEqual(image.text(arguments[1]), "models/shock_effect.mdl")
                elif address == size:
                    self.assertEqual(arguments[0], variables)
                    for pointer in arguments[1:]:
                        self.assertEqual(bytes(instance.mem_read(pointer, 12)), bytes(12))
                else:
                    self.assertEqual(arguments[:2], (variables, variables + 8))
                calls.append(address)
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            write(projectile + 4, variables)
            write(variables + 0x208, edict)
            write(globals_pointer, globals_address)
            for address in (model, size, origin):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for now in (0, 100):
                calls.clear()
                machine.mem_write(globals_address, struct.pack("<f", now))
                write(stack, stop) if binary.endswith("dll") else write(stack, stop, projectile)
                machine.reg_write(x86_const.UC_X86_REG_ECX, projectile)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(entry, stop, count=500)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(calls, [model, size, origin])
                self.assertEqual(struct.unpack("<II", machine.mem_read(variables + 0x108, 8)), (11, 2))
                self.assertEqual(image.text(struct.unpack("<I", machine.mem_read(variables, 4))[0]), "shock_beam")
                self.assertEqual(struct.unpack("<I", machine.mem_read(projectile + 0x40, 4))[0], think)
                self.assertEqual(struct.unpack("<f", machine.mem_read(variables + 0x104, 4))[0], now)

    def test_linux_projectile_damage_sources_and_flash_payload(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        projectile, variables, target, target_vars = 0x20001000, 0x20002000, 0x20003000, 0x20004000
        owner_edict, table, callback = 0x20005000, 0x20006000, 0x20007000
        globals_address, stack, stop = 0x20008000, 0x2001e000, 0x2001f000
        calls, coordinates = [], []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def boundary(instance, address, length, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<5I", instance.mem_read(current + 4, 20))
            if address == callback:
                self.assertEqual(arguments[:3], (target, variables, owner_edict + 0x80))
                calls.append(("damage", struct.unpack("<f", struct.pack("<I", arguments[3]))[0], arguments[4]))
            elif address == callback + 16:
                instance.reg_write(x86_const.UC_X86_REG_EAX, 247)
            elif address == callback + 32:
                coordinates.append(struct.unpack("<f", struct.pack("<I", arguments[0]))[0])
            elif address == callback + 48:
                self.assertEqual(arguments[0], 1)
                calls.append("byte")
            elif address == callback + 64:
                calls.append("end")
            elif address == callback + 80:
                self.assertEqual(arguments[0], owner_edict)
                instance.reg_write(x86_const.UC_X86_REG_EAX, 1)
            elif address == callback + 96:
                self.assertEqual(arguments[:2], (4, 99))
                calls.append("begin")
            elif address == 0x55ebfc:
                self.assertEqual(arguments[1:3], (247, 0x41700000))
                self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[0], 12)), (1.25, -123.5, 70000))
                calls.append("blood")
            else:
                self.assertEqual(address, 0x54836e)
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + (8 if address == 0x54836e else 4))

        write(projectile + 4, variables)
        write(variables + 0x198, owner_edict)
        machine.mem_write(variables + 8, struct.pack("<fff", 1.25, -123.5, 70000))
        write(target, table)
        write(target + 4, target_vars)
        machine.mem_write(target_vars + 0x160, struct.pack("<ff", 100, 0))
        machine.mem_write(target_vars + 0x16c, struct.pack("<f", 1))
        write(table + 0x54, callback)
        write(table + 0x64, callback + 16)
        write(0xb27e80 + 0xd4, callback + 32)
        write(0xb27e80 + 0xc0, callback + 48)
        write(0xb27e80 + 0xbc, callback + 64)
        write(0xb27e80 + 0x118, callback + 80)
        write(0xb27e80 + 0xb8, callback + 96)
        write(0xb2b534, 99)
        write(0xb27e60, globals_address)
        machine.mem_write(globals_address, struct.pack("<f", 100))
        machine.mem_write(0xb18624 + 12, struct.pack("<f", 40))
        machine.mem_write(0xb182dc + 12, struct.pack("<f", 20))
        for address in (callback, callback + 16, callback + 32, callback + 48, callback + 64,
                        callback + 80, callback + 96, 0x54836e, 0x55ebfc, 0x32085a):
            if address == 0x32085a:
                machine.mem_write(address, b"\xc3")
            else:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        for player in (False, True):
            calls.clear()
            coordinates.clear()
            write(owner_edict + 0x224, 8 if player else 0)
            write(stack, stop, projectile, target)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
            machine.emu_start(0x4e0b32, stop, count=1000)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(calls, [("damage", 20 if player else 40, 0x08000100), "blood", "begin", "byte", "end"])
            self.assertEqual(coordinates, [1.25, -123.5, 70000])
            self.assertEqual(struct.unpack("<I", machine.mem_read(projectile + 0x40, 4))[0], 0x508956)

    def test_depletion_messages_damage_and_removal_both_binaries(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, owner_offset, globals_pointer, engine, rules_pointer, radius, validate, remove in (
                ("server.so", 0x4ddfe4, 0x1b4, 0xb27e60, 0xb27e80, 0xb27dd8, 0x326672, 0x32085a, 0x508956),
                ("server.dll", 0x10245ff0, 0x1a4, 0x104f9ccc, 0x104f9cd0, 0x104f9c90, 0x10124130, 0x1011e180, 0x10250ff0)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, variables, owner, owner_vars, owner_edict = (0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000)
            table, callbacks, globals_address, rules, rules_table = (0x20006000, 0x20007000, 0x20008000, 0x20009000, 0x2000a000)
            stack, stop = 0x2001e000, 0x2001f000
            calls, messages = [], []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floats(address, *values):
                machine.mem_write(address, struct.pack("<" + "f" * len(values), *values))

            def boundary(instance, address, length, data):
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = struct.unpack("<9I", instance.mem_read(current + 4, 36))
                popped = 0
                if address == callbacks:
                    output = arguments[0]
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[1], owner)
                    floats(output, 100, 200, 300)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, output)
                    popped = 4
                elif address == callbacks + 16:
                    self.assertEqual(arguments[:2], (4, 51) if not messages else (1, 52))
                    if messages:
                        self.assertEqual(arguments[2:4], (0, owner_edict))
                    else:
                        self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[2], 12)), (116, 208, 288))
                    messages.append(bytearray())
                    calls.append("begin")
                elif address == callbacks + 32:
                    messages[-1].extend(struct.pack("<I", arguments[0]))
                elif address == callbacks + 48:
                    messages[-1].append(arguments[0])
                elif address == callbacks + 64:
                    calls.append("end")
                elif address == callbacks + 80:
                    self.assertEqual(arguments[0], owner_edict)
                    instance.reg_write(x86_const.UC_X86_REG_EAX, 7)
                elif address == callbacks + 96:
                    values = arguments[:4] if windows else arguments[1:5]
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], owner)
                    self.assertEqual(values[:2], (variables, owner_vars))
                    self.assertEqual(struct.unpack("<f", struct.pack("<I", values[2]))[0], 33)
                    self.assertEqual(values[3], 0x08001100)
                    calls.append("direct")
                    popped = 16 if windows else 0
                elif address == radius:
                    position = struct.unpack("<fff", instance.mem_read(current + 4, 12)) if windows else struct.unpack("<fff", instance.mem_read(arguments[0], 12))
                    self.assertEqual(position, (1.25, -123.5, 70000))
                    values = arguments[3:9] if windows else arguments[1:7]
                    self.assertEqual(values[:2], (variables, owner_vars))
                    self.assertEqual(struct.unpack("<ff", struct.pack("<II", *values[2:4])), (40, 100))
                    self.assertEqual(values[4:], (0, 0x08001100))
                    calls.append("radius")
                elif address == callbacks + 112:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], rules)
                    self.assertEqual(arguments[:2] if windows else arguments[1:3], (owner, weapon))
                    calls.append("switch")
                    popped = 8 if windows else 0
                elif address == callbacks + 128:
                    self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX) if windows else arguments[0], owner)
                    self.assertEqual(arguments[0] if windows else arguments[1], weapon)
                    calls.append("detach")
                    popped = 4 if windows else 0
                else:
                    self.assertEqual(address, validate)
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + popped)

            write(weapon + 4, variables)
            floats(variables + 8, 1.25, -123.5, 70000)
            write(weapon + owner_offset, owner_edict, 9)
            write(owner_edict, 0, 9)
            write(owner_edict + 0x7c, owner)
            write(owner, table)
            write(owner + 4, owner_vars)
            write(owner_vars + 0x208, owner_edict)
            write(table + (0x2e8 if windows else 0x2ec), callbacks)
            write(table + 0x54, callbacks + 96)
            write(table + 0x94, callbacks + 128)
            write(globals_pointer, globals_address)
            floats(globals_address, 100)
            floats(globals_address + 0x28, 1, 0, 0, 0, 0, 1, 0, 1, 0)
            write(rules_pointer, rules)
            write(rules, rules_table)
            write(rules_table + (0x14 if windows else 0x18), callbacks + 112)
            for offset, callback in ((0xb8, 16), (0xd4, 32), (0xc0, 48), (0xbc, 64), (0x11c, 80)):
                write(engine + offset, callbacks + callback)
            for pointer, value in ((0x104fa3b8 if windows else 0xb2b4ec, 51),
                                   (0x104fa3c0 if windows else 0xb2b4e4, 52)):
                write(pointer, value)
            floats(0x104e382c if windows else 0xb18554, 33)
            floats(0x104e3840 if windows else 0xb18540, 40)
            for address in [callbacks + offset for offset in range(0, 144, 16)] + [radius, validate]:
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for takedamage in (0, 1, 2):
                calls.clear()
                messages.clear()
                floats(owner_vars + 0x16c, takedamage)
                write(stack, stop) if windows else write(stack, stop, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.emu_start(entry, stop, count=2000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(calls, ["begin", "end"] + (["direct"] if takedamage else []) +
                                 ["radius", "switch", "detach", "begin", "end"])
                self.assertEqual(messages, [struct.pack("<fffB", 116, 208, 288, 64), b"\x07"])
                self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + 0x40, 4))[0], remove)
                self.assertEqual(struct.unpack("<f", machine.mem_read(variables + 0x104, 4))[0], 100)

    def test_charge_consumption_and_depletion_boundary(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, depleted, owner_offset, ammo_offset, ammo_base in (
                ("server.so", 0x4de468, 0x4ddfe4, 0x1b4, 0x1f8, 0x924),
                ("server.dll", 0x102455d0, 0x10245ff0, 0x1a4, 0x1ec, 0x918)):
            machine, image = self.machine(binary)
            weapon, owner, edict = 0x20001000, 0x20003000, 0x20005000
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "i" * len(values), *values))

            def callback(instance, address, size, data):
                calls.append(address)
                instance.emu_stop()

            machine.hook_add(unicorn.UC_HOOK_CODE, callback, begin=depleted, end=depleted)
            write(weapon + owner_offset, edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(weapon + ammo_offset, 3)
            for reserve in (0, 1, 2, 3, 5, 30, 31, 100):
                for cost in (1, 2, 5, 20):
                    with self.subTest(binary=binary, reserve=reserve, cost=cost):
                        calls.clear()
                        write(owner + ammo_base + 12, reserve)
                        write(stack, stop, cost) if binary.endswith("dll") else write(stack, stop, weapon, cost)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.emu_start(entry, stop, count=200)
                        self.assertEqual(struct.unpack("<i", machine.mem_read(owner + ammo_base + 12, 4))[0],
                                         max(0, reserve - cost))
                        self.assertEqual(calls, [depleted] if 0 < reserve <= cost else [])
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), depleted if calls else stop)

    def test_low_charge_decay_is_not_recharge_or_catchup(self):
        import unicorn
        from unicorn import x86_const

        for binary, entry, clock, depleted, globals_pointer, owner_offset, ammo_offset, ammo_base, timer in (
                ("server.so", 0x4deeae, 0x544680, 0x4ddfe4, 0xb27e60, 0x1b4, 0x1f8, 0x924, 0x238),
                ("server.dll", 0x10245500, 0x1026c880, 0x10245ff0, 0x104f9ccc, 0x1a4, 0x1ec, 0x918, 0x22c)):
            machine, image = self.machine(binary)
            weapon, owner, edict = 0x20001000, 0x20003000, 0x20005000
            globals_address = 0x20006000
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floating(address, value):
                machine.mem_write(address, struct.pack("<f", value))

            def callback(instance, address, size, data):
                calls.append(address)
                current = instance.reg_read(x86_const.UC_X86_REG_ESP)
                instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
                instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

            machine.mem_write(clock, b"\xd9\x05" + struct.pack("<I", globals_address) + b"\xc3")
            machine.hook_add(unicorn.UC_HOOK_CODE, callback, begin=depleted, end=depleted)
            write(globals_pointer, globals_address)
            floating(globals_address, 100)
            write(weapon + owner_offset, edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(weapon + ammo_offset, 3)
            for reserve in (1, 2, 29, 30, 31, 100):
                for deadline in (0, 99.999, 100, 100.001, 101):
                    with self.subTest(binary=binary, reserve=reserve, deadline=deadline):
                        calls.clear()
                        write(owner + ammo_base + 12, reserve)
                        floating(weapon + timer, deadline)
                        write(stack, stop) if binary.endswith("dll") else write(stack, stop, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                        machine.emu_start(entry, stop, count=300)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        decayed = reserve <= 30 and deadline < 100
                        expected = reserve - int(decayed)
                        self.assertEqual(struct.unpack("<I", machine.mem_read(owner + ammo_base + 12, 4))[0], expected)
                        self.assertEqual(calls, [depleted] if decayed and expected == 0 else [])
                        self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + timer, 4))[0],
                                               100.05 + expected / 60 if decayed else deadline, places=4)

    def test_linux_precache_paths_and_event_registration(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        weapon, table, callback = 0x20001000, 0x20002000, 0x20007000
        stack, stop = 0x2001e000, 0x2001f000
        models, sounds, entities, events = [], [], [], []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def boundary(instance, address, size, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<II", instance.mem_read(current + 4, 8))
            if address == 0x566c3e:
                self.assertEqual(arguments[0], weapon)
                models.append(image.text(arguments[1]))
            elif address == 0x4ea446:
                self.assertEqual(arguments[0], weapon)
                sounds.append(image.text(arguments[1]))
            elif address == 0x54b1de:
                entities.append(image.text(arguments[0]))
            elif address == callback:
                self.assertEqual(arguments[0], 1)
                events.append(image.text(arguments[1]))
                instance.reg_write(x86_const.UC_X86_REG_EAX, 400 + len(events))
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

        write(weapon, table)
        write(table + 0x298, callback + 16)
        machine.mem_write(callback + 16, b"\xc3")
        write(0xb27e80 + 0x1e8, callback)
        for address in (0x566c3e, 0x4ea446, 0x54b1de, callback):
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        write(stack, stop, weapon)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.emu_start(0x4dc970, stop, count=1500)
        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
        self.assertEqual(models, ["models/v_shock.mdl", "models/w_shock_rifle.mdl", "models/p_shock.mdl",
                                  "sprites/lgtning.spr", "sprites/blueflare1.spr"])
        self.assertEqual(sounds[:10], ["weapons/shock_discharge2.wav", "weapons/shock_draw.wav",
                                      "weapons/shock_fire.wav", "weapons/shock_impact.wav",
                                      "weapons/shock_recharge.wav", "debris/beamstart15.wav",
                                      "weapons/lhit.wav", "weapons/lhit_end.wav",
                                      "buttons/spark1.wav", "buttons/spark2.wav"])
        self.assertEqual(sounds[10:], ["buttons/spark3.wav", "buttons/spark4.wav",
                                      "buttons/spark5.wav", "buttons/spark6.wav"])
        self.assertEqual(entities, ["monster_shockroach", "shock_beam"])
        self.assertEqual(events, ["events/shockrifle.sc", "events/shockriflebeam.sc"])
        self.assertEqual(struct.unpack("<HH", machine.mem_read(weapon + 0x23e, 4)), (401, 402))

    def test_linux_primary_projectile_cost_and_special_exits(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        weapon, variables, owner, owner_vars = 0x20001000, 0x20002000, 0x20003000, 0x20005000
        edict, globals_address, table, gun_position = 0x20006000, 0x20007000, 0x20008000, 0x20009000
        projectile, projectile_vars, event, secondary = 0x2000a000, 0x2000b000, 0x2000c000, 0x2000c010
        stack, stop = 0x2001e000, 0x2001f000
        calls = []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def scalar(address):
            return struct.unpack("<f", machine.mem_read(address, 4))[0]

        def boundary(instance, address, size, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<12I", instance.mem_read(current + 4, 48))
            if address == 0x4dd5fe:
                self.assertEqual(arguments[0], weapon)
                calls.append("stop")
            elif address == secondary:
                self.assertEqual(arguments[0], weapon)
                calls.append("secondary")
            elif address == 0x4ddfe4:
                self.assertEqual(arguments[0], weapon)
                calls.append("depleted")
            elif address == gun_position:
                self.assertEqual(arguments[1], owner)
                instance.mem_write(arguments[0], struct.pack("<fff", 100, 200, 300))
                instance.reg_write(x86_const.UC_X86_REG_EAX, arguments[0])
            elif address == event:
                self.assertEqual(arguments[:3], (1, edict, 123))
                self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[4], 12)), (116, 212, 308))
                self.assertEqual(arguments[6:], (0, 0, 0, 0, 0, 0))
                calls.append("event")
            elif address == 0x2fd202:
                self.assertEqual(image.text(arguments[0]), "shock_beam")
                self.assertEqual(arguments[4], edict)
                self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[1], 12)), (116, 212, 308))
                instance.reg_write(x86_const.UC_X86_REG_EAX, projectile)
                calls.append("projectile")
            elif address == 0x49c50c:
                self.assertEqual(arguments[:3], (owner, 5, 0))
                calls.append("animation")
            elif address == 0x544742:
                self.assertEqual(arguments[:3], (17, 0x41200000, 0x41700000))
                instance.mem_write(0x2000d000, struct.pack("<f", 12))
                instance.reg_write(x86_const.UC_X86_REG_EIP, 0x2000d010)
                instance.mem_write(0x2000d010, b"\xd9\x05" + struct.pack("<I", 0x2000d000) + b"\xc3")
                return
            else:
                self.assertEqual(address, 0x5461ba)
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + (8 if address == gun_position else 4))

        write(weapon + 4, variables)
        write(weapon, table + 0x400)
        write(table + 0x400 + 0x264, secondary)
        write(weapon + 0x1b4, edict, 9)
        write(weapon + 0x1f8, 3)
        machine.mem_write(weapon + 0x23e, struct.pack("<H", 123))
        write(edict, 0, 9)
        write(edict + 0x7c, owner)
        write(owner, table)
        write(owner + 4, owner_vars)
        write(owner + 0x62c, 17)
        write(owner_vars + 0x208, edict)
        write(table + 0x2ec, gun_position)
        write(projectile + 4, projectile_vars)
        write(0xb27e60, globals_address)
        machine.mem_write(globals_address, struct.pack("<f", 100))
        machine.mem_write(globals_address + 0x28, struct.pack("<9f", 1, 0, 0, 0, -1, 0, 0, 0, 1))
        write(0xb27e80 + 0x1ec, event)
        machine.mem_write(0x544680, b"\xd9\x05" + struct.pack("<I", globals_address) + b"\xc3")
        for address in (0x4dd5fe, 0x4ddfe4, gun_position, event, secondary, 0x2fd202, 0x49c50c, 0x544742, 0x5461ba):
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        for reserve, water, beam in ((100, 0, 0), (3, 0, 0), (2, 0, 0), (1, 0, 0),
                                     (0, 0, 0), (100, 3, 0), (100, 0, 1)):
            with self.subTest(reserve=reserve, water=water, beam=beam):
                calls.clear()
                write(owner + 0x930, reserve)
                write(owner_vars + 0x1c0, water)
                write(weapon + 0x268, beam)
                write(weapon + 0x1e8, 0)
                write(stack, stop, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                machine.emu_start(0x4df0a8, stop, count=2000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                fired = reserve > 0 and water != 3
                cost = 20 if water == 3 else 2 if fired else 0
                self.assertEqual(struct.unpack("<I", machine.mem_read(owner + 0x930, 4))[0], max(0, reserve - cost))
                expected = (["stop"] if beam else []) + (["event", "projectile", "animation"] if fired else [])
                if 0 < reserve <= cost:
                    expected.append("depleted")
                if water == 3:
                    expected.append("secondary")
                self.assertEqual(calls, expected)
                self.assertAlmostEqual(scalar(weapon + 0x1e8), 100.5 if water == 3 else 100.2 if fired else 0, places=4)
                if fired:
                    self.assertEqual(struct.unpack("<fff", machine.mem_read(projectile_vars + 0x20, 12)), (2000, 0, 0))
                    self.assertAlmostEqual(scalar(weapon + 0x1f4), 112)


if __name__ == "__main__":
    unittest.main()
