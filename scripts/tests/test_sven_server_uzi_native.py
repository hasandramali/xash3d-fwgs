import hashlib
import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                     "Optional pinned originals and Unicorn required")
class UziNative(unittest.TestCase):
    def test_native_windows_split_clip_prefix(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.dll")
        weapon, variables, owner, owner_edict, dropped = 0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000
        stack = 0x2001e000

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def create(instance, address, size, data):
            current_stack = instance.reg_read(x86_const.UC_X86_REG_ESP)
            self.assertEqual(image.text(integer(current_stack + 4)), "weapon_uzi")
            instance.reg_write(x86_const.UC_X86_REG_EAX, dropped)
            instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current_stack))
            instance.reg_write(x86_const.UC_X86_REG_ESP, current_stack + 4)

        machine.hook_add(unicorn.UC_HOOK_CODE, create, begin=0x100fe580, end=0x100fe580)
        write(weapon + 4, variables)
        write(weapon + 0x1a4, owner_edict, 9)
        write(owner_edict, 0, 9)
        write(owner_edict + 0x7c, owner)
        write(weapon + 0x1ec, 1)
        for right in (0, 1, 16, 32):
            for left in (0, 1, 17, 32):
                for reserve in (0, 1, 9, 250):
                    write(weapon + 0x1f4, right, left)
                    machine.mem_write(weapon + 0x234, b"\x01")
                    write(owner + 0x91c, reserve)
                    write(dropped + 0x220, 32)
                    write(stack, 0x2001f000)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.emu_start(0x10275070, 0x102750d8, count=200)
                    normalized = not right and left > 0 and not reserve
                    self.assertEqual(integer(weapon + 0x1f4), left if normalized else right)
                    self.assertEqual(integer(weapon + 0x1f8), 0)
                    self.assertEqual(integer(dropped + 0x1f4), 0 if normalized else left)
                    self.assertEqual(integer(dropped + 0x220), 0)
                    self.assertEqual(bytes(machine.mem_read(weapon + 0x234, 1)), b"\x00")

    def test_native_linux_split_drop_clips_and_active_animation(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        weapon, variables, owner, owner_edict, weapon_edict = (0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000)
        dropped, dropped_vars, table = 0x20006000, 0x20007000, 0x20008000
        stack, stop, holster = 0x2001e000, 0x2001f000, 0x2000a000
        calls = []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def callback(instance, address, size, data):
            current_stack = instance.reg_read(x86_const.UC_X86_REG_ESP)
            if address == 0x2fd202:
                self.assertEqual(image.text(integer(current_stack + 4)), "weapon_uzi")
                instance.reg_write(x86_const.UC_X86_REG_EAX, dropped)
                calls.append("create")
            elif address == 0x553710:
                self.assertEqual(tuple(integer(current_stack + offset) for offset in (4, 8, 12)), (weapon, 0, 0))
                machine.mem_write(weapon + 0x21c, b"\x00")
                calls.append("mode")
            elif address == holster:
                self.assertEqual(integer(current_stack + 4), weapon)
                calls.append("holster")
            elif address == 0x5530da:
                self.assertEqual(tuple(integer(current_stack + offset) for offset in (4, 8, 12)), (weapon, 6, 0))
                calls.append("deploy")
            instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current_stack))
            instance.reg_write(x86_const.UC_X86_REG_ESP, current_stack + 4)

        for boundary in (0x2fd202, 0x553710, 0x56061c, 0x5530da, holster):
            machine.mem_write(holster, b"\x90")
            machine.hook_add(unicorn.UC_HOOK_CODE, callback, begin=boundary, end=boundary)
        write(weapon, table, variables)
        write(weapon + 0x1b4, owner_edict, 9)
        write(owner_edict, 0, 9)
        write(owner_edict + 0x7c, owner)
        write(weapon_edict, 0, 9)
        write(weapon_edict + 0x7c, weapon)
        write(dropped, table, dropped_vars)
        write(table + 0x1f4, holster)
        write(weapon + 0x1f8, 1)
        for right in (0, 1, 16, 32):
            for left in (0, 1, 17, 32):
                for reserve in (0, 1, 9, 250):
                    for active in (False, True):
                        calls.clear()
                        write(weapon + 0x200, right, left)
                        machine.mem_write(weapon + 0x21c, b"\x01")
                        machine.mem_write(weapon + 0x240, b"\x01")
                        write(owner + 0x928, reserve)
                        write(owner + 0x90c, weapon_edict if active else 0, 9)
                        write(dropped + 0x22c, 32)
                        write(stack, stop, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.emu_start(0x553c22, stop, count=500)
                        normalized = not right and left > 0 and not reserve
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), dropped)
                        self.assertEqual(integer(weapon + 0x200), left if normalized else right)
                        self.assertEqual(integer(weapon + 0x204), 0)
                        self.assertEqual(integer(dropped + 0x200), 0 if normalized else left)
                        self.assertEqual(integer(dropped + 0x22c), 0)
                        self.assertEqual(bytes(machine.mem_read(weapon + 0x240, 1)), b"\x00")
                        self.assertEqual(calls, ["create", "mode"] + (["holster", "deploy"] if active else []))
                        self.assertEqual(integer(owner + 0x928), reserve)

    def test_native_linux_drop_caller_reserve_and_detach(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        player, weapon, dropped, table = 0x20001000, 0x20003000, 0x20004000, 0x20005000
        stack, stop = 0x2001e000, 0x2001f000
        get_weapon, split, detach = 0x2000a000, 0x2000a020, 0x2000a040
        returned, ammo_index = dropped, 1
        calls = []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def callback(instance, address, size, data):
            current_stack = instance.reg_read(x86_const.UC_X86_REG_ESP)
            result = 1
            if address in (0x4a3ca6, get_weapon):
                result = weapon
            elif address == split:
                result = returned
                calls.append("split")
            elif address == 0xce6f0:
                result = returned
            elif address == 0x4a0d1e:
                result = ammo_index & 0xffffffff
            elif address == detach:
                calls.append("detach")
            elif address == 0x4a4018:
                calls.append(tuple(integer(current_stack + offset) for offset in (4, 8, 12, 16, 20, 24)))
            instance.reg_write(x86_const.UC_X86_REG_EAX, result)
            instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current_stack))
            instance.reg_write(x86_const.UC_X86_REG_ESP, current_stack + 4)

        for boundary in (0x4a3ca6, get_weapon, split, detach, 0xce6f0, 0x4a0d1e, 0x4a4018):
            if boundary >= 0x20000000:
                machine.mem_write(boundary, b"\x90")
            machine.hook_add(unicorn.UC_HOOK_CODE, callback, begin=boundary, end=boundary)
        for item in (weapon, dropped):
            write(item, table)
            write(item + 0x1c4, 17)
        write(table + 0x220, get_weapon)
        write(table + 0x22c, split)
        write(table + 0x210, detach)
        write(table + 0x228, 0x2000a060)
        machine.mem_write(0x2000a060, b"\xd9\xee\xc3")
        write(0xb27e60, 0x20009000)
        machine.mem_write(0x20009000, struct.pack("<f", 100.0))
        write(0xb2d6c0 + 17 * 60 + 0x34, 32)
        for returned in (weapon, dropped):
            for reserve in (0, 1, 9, 32, 249, 250):
                for ammo_index in (-1, 1):
                    calls.clear()
                    write(player + 0x928, reserve)
                    write(stack, stop, player, 0)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(0x4a41e2, stop, count=500)
                    transferred = reserve // 2 if ammo_index == 1 else 0
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), returned)
                    self.assertEqual(integer(player + 0x928), reserve - transferred)
                    self.assertEqual(calls, ["split"] + (["detach"] if returned == weapon else []) +
                                     [(player, returned, transferred, 0, 1, 1)])

    def test_native_linux_respawn_variant_and_default_drop(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        weapon, replacement = 0x20001000, 0x20002000
        stack, stop = 0x2001e000, 0x2001f000
        mode_calls = []

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        result = replacement

        def callback(instance, address, size, data):
            current_stack = instance.reg_read(x86_const.UC_X86_REG_ESP)
            if address == 0x55b4c0:
                self.assertEqual(integer(current_stack + 4), weapon)
                instance.reg_write(x86_const.UC_X86_REG_EAX, result)
            else:
                arguments = tuple(integer(current_stack + offset) for offset in (4, 8, 12))
                mode_calls.append(arguments)
                self.assertEqual(arguments[0], replacement)
                machine.mem_write(replacement + 0x21c, bytes([arguments[1]]))
            instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current_stack))
            instance.reg_write(x86_const.UC_X86_REG_ESP, current_stack + 4)

        for boundary in (0x55b4c0, 0x553710):
            machine.hook_add(unicorn.UC_HOOK_CODE, callback, begin=boundary, end=boundary)
        for dual in (False, True):
            for created_dual in (False, True):
                mode_calls.clear()
                machine.mem_write(weapon + 0x21c, bytes([dual]))
                machine.mem_write(replacement + 0x21c, bytes([created_dual]))
                write(replacement + 0x204, 7)
                write(stack, stop, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.emu_start(0x5538ea, stop, count=200)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), replacement)
                self.assertEqual(mode_calls, [(replacement, int(dual), 1)] if dual != created_dual else [])
                self.assertEqual(integer(replacement + 0x204), 32 if dual and not created_dual else 7)
        result = 0
        write(stack, stop, weapon)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.emu_start(0x5538ea, stop, count=200)
        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 0)
        write(stack, stop, weapon)
        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
        machine.emu_start(0x55acac, stop, count=20)
        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), weapon)

    def machine(self, binary):
        import unicorn

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        path = ROOT / "steam-refs/sven" / binary
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES[binary])
        image = module.Image(path)
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        base = 0x10000000 if binary.endswith("dll") else 0x10000
        machine.mem_map(base, 0x1000000)
        for address, raw, size in image.regions:
            if size and address >= base:
                machine.mem_write(address, image.data[raw:raw + size])
        machine.mem_map(0x20000000, 0x20000)
        return machine, image

    def test_native_hud_bit_four_is_dual_not_reload(self):
        from unicorn import x86_const

        for binary in ("server.dll", "server.so"):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, edict, stack = 0x20001000, 0x20002000, 0x20004000, 0x2001e000
            for active in (False, True):
                for target in (False, True):
                    for dual in (False, True):
                        for reload in (False, True):
                            machine.mem_write(owner + (0xb24 if windows else 0xb30), bytes([int(target)]))
                            machine.mem_write(weapon + (0x210 if windows else 0x21c), bytes([int(dual)]))
                            machine.mem_write(weapon + (0x208 if windows else 0x214), bytes([int(reload)]))
                            if not windows:
                                machine.mem_write(owner + 0x90c, struct.pack("<II", edict, 9))
                                machine.mem_write(edict + 4, struct.pack("<I", 9))
                                machine.mem_write(edict + 0x7c, struct.pack("<I", weapon if active else weapon + 0x800))
                                machine.mem_write(weapon + 0x200, struct.pack("<I", 1))
                                machine.mem_write(stack, struct.pack("<III", 0x2001f000, weapon, owner))
                            for register, value in ((x86_const.UC_X86_REG_ESI, weapon), (x86_const.UC_X86_REG_EDI, owner),
                                                    (x86_const.UC_X86_REG_EAX, weapon if active else 0),
                                                    (x86_const.UC_X86_REG_EBX, 0), (x86_const.UC_X86_REG_ESP, stack)):
                                machine.reg_write(register, value)
                            machine.emu_start(0x102aacbd if windows else 0x55c094,
                                              0x102aace5 if windows else 0x55c121, count=200)
                            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EBP),
                                             ((3 if target else 1) if active else 0) | (4 if dual else 0))

    def test_native_duplicate_conditional_ammo_gate(self):
        import unicorn
        from unicorn import x86_const

        for binary in ("server.dll", "server.so"):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, variables, existing, table = 0x20001000, 0x20002000, 0x20003000, 0x20004000
            stack, stop, extraction = 0x2001e000, 0x2001f000, 0x2000a100

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def halt(instance, address, size, data):
                instance.emu_stop()

            write(weapon, table, variables)
            write(weapon + (0x1b4 if windows else 0x1c4), 17)
            write(table + (0x230 if windows else 0x234), extraction)
            for boundary in (stop, extraction):
                machine.mem_write(boundary, b"\x90")
                machine.hook_add(unicorn.UC_HOOK_CODE, halt, begin=boundary, end=boundary)
            for spawnflags in (0, 4096):
                for metadata_flags in (32, 48):
                    write(variables + 0x1a0, spawnflags)
                    write((0x1050acdc if windows else 0xb14000 + 0x196f4) + 17 * 60, metadata_flags)
                    write(stack, stop, existing) if windows else write(stack, stop, weapon, existing)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.emu_start(0x102a9590 if windows else 0x55d00a, 0, count=200)
                    expected = extraction if spawnflags and not metadata_flags & 16 else stop
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), expected)

    def test_native_linux_primary_damage_event_and_clip_selection(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        weapon, variables, owner, player_variables, edict = 0x20001000, 0x20002000, 0x20003000, 0x20005000, 0x20006000
        table, player_table, clock, deadline = 0x20007000, 0x20008000, 0x20009000, 0x20009010
        event, gun, aim, cone, empty = 0x2000a000, 0x2000a020, 0x2000a040, 0x2000a060, 0x2000a080
        stack, stop = 0x2001e000, 0x2001f000
        events, shots, cones = [], [], []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def floating(address, value):
            machine.mem_write(address, struct.pack("<f", value))

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def scalar(address):
            return struct.unpack("<f", machine.mem_read(address, 4))[0]

        def capture(instance, address, size, data):
            pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
            if address == event:
                events.append((integer(pointer + 4), integer(pointer + 12), integer(pointer + 36)))
            elif address == 0x327584:
                shots.append((integer(pointer + 8), scalar(pointer + 24), integer(pointer + 28),
                              integer(pointer + 32), integer(pointer + 36)))
            else:
                output = integer(pointer + 4)
                if address == cone:
                    values = [scalar(integer(pointer + offset)) for offset in (12, 16, 20)]
                    cones.append(values)
                    machine.mem_write(output, struct.pack("<fff", *([values[1]] * 3)))
                else:
                    machine.mem_write(output, struct.pack("<fff", 1, 0, 0))

        write(weapon, table, variables)
        write(weapon + 0x1b4, edict, 9)
        write(edict + 4, 9)
        write(edict + 0x7c, owner)
        write(owner, player_table, player_variables)
        write(weapon + 0x1f8, 1)
        machine.mem_write(weapon + 0x23c, struct.pack("<HH", 42, 43))
        write(table + 0x24c, empty)
        write(table + 0x258, cone)
        write(table + 0x278, empty)
        write(player_table + 0x2ec, gun)
        write(0xb2806c, event)
        floating(clock, 100)
        floating(clock + 4, 10)
        floating(0xb18310, 13.75)
        floating(weapon + 0x218, 2.25)
        for address in (event, empty, 0x49c50c, 0x49f4c6, 0x327584):
            machine.mem_write(address, b"\xc3")
        machine.mem_write(0x4acbdc, b"\x31\xc0\xc3")
        for address in (gun, aim, cone):
            machine.mem_write(address, b"\xc2\x04\x00")
        machine.mem_write(0x4a3044, b"\xc2\x04\x00")
        machine.mem_write(0x544680, b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
        machine.mem_write(0x544742, b"\xd9\x05" + struct.pack("<I", clock + 4) + b"\xc3")
        for address in (event, gun, 0x4a3044, cone, 0x327584):
            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=address, end=address)
        for dual, right, left, expected_mode in ((False, 32, 0, 1), (True, 32, 32, 4), (True, 0, 32, 3), (True, 32, 0, 2)):
            write(weapon + 0x200, right, left)
            write(owner + 0x924 + 4, 100)
            machine.mem_write(weapon + 0x21c, bytes([int(dual)]))
            write(stack, stop, weapon)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
            machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
            machine.emu_start(0x55302c, stop, count=3000)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(shots[-1], (2 if expected_mode == 4 else 1, 8192, 9, 0, 15))
            self.assertEqual(events[-1], (1, 43 if dual else 42, {1: 5, 2: 14, 3: 13, 4: 15}[expected_mode]))
            self.assertEqual((integer(weapon + 0x200), integer(weapon + 0x204)),
                             (right - (expected_mode != 3), left - (expected_mode in (3, 4))))
            self.assertAlmostEqual(scalar(weapon + 0x1e8), 100.07, places=4)
            self.assertAlmostEqual(scalar(weapon + 0x1f4), 110, places=4)
            expected_cone = [0.08716, 0.06976, 0.06105] if dual else [0.05234, 0.0349, 0.02618]
            for found, expected in zip(cones[-1], expected_cone):
                self.assertAlmostEqual(found, expected, places=5)
