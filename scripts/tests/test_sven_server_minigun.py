from pathlib import Path
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function
import test_sven_server_uzi_native as uzi_native


class Minigun(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_ladder_barnacle_restriction(self):
        from unicorn import x86_const

        for binary, address, flags_offset in (("server.so", 0x49e382, 0x6cc),
                                               ("server.dll", 0x101fdb00, 0x6bc)):
            machine, image = self.machine(binary)
            owner, variables, stack, stop = 0x20003000, 0x20002000, 0x2001e000, 0x2001f000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            write(owner + 4, variables)
            for flags in (0, 4, 64, 68, 128):
                for movement in (0, 3, 5, 8):
                    write(owner + flags_offset, flags)
                    write(variables + 0x108, movement)
                    write(stack, stop, owner)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, owner)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.emu_start(address, stop, count=30)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255,
                                     int(movement == 5 and not flags & 64))
            if binary.endswith("so"):
                write(owner + flags_offset, 128 | 4)
                machine.reg_write(x86_const.UC_X86_REG_EDI, owner)
                machine.emu_start(0x2d8d9c, 0x2d8da3, count=2)
                self.assertEqual(struct.unpack("<I", machine.mem_read(owner + flags_offset, 4))[0], 128 | 4 | 64)
                machine.reg_write(x86_const.UC_X86_REG_EAX, owner)
                machine.emu_start(0x2d85b9, 0x2d85c0, count=2)
                self.assertEqual(struct.unpack("<I", machine.mem_read(owner + flags_offset, 4))[0], 128 | 4)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         (ROOT / "steam-refs/sven/server.so").is_file(), "Optional original and Unicorn required")
    def test_native_player_speed_rounding_and_friction(self):
        import math
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        owner, variables, result, callback = 0x20003000, 0x20002000, 0x20009000, 0x2000a000
        stack, stop = 0x2001e000, 0x2001f000

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def floating(address, value):
            machine.mem_write(address, struct.pack("<f", value))

        def scalar(address):
            return struct.unpack("<f", machine.mem_read(address, 4))[0]

        def rounded(instance, address, size, data):
            pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
            floating(result, math.ceil(scalar(pointer + 4)))

        write(owner + 4, variables)
        write(variables + 0x208, 0x20006000)
        write(0xb27e80 + 0x198, callback)
        machine.mem_write(callback, b"\xc3")
        machine.mem_write(0xced20, b"\xd9\x05" + struct.pack("<I", result) + b"\xc3")
        machine.hook_add(unicorn.UC_HOOK_CODE, rounded, begin=0xced20, end=0xced20)
        for base in (0, 100, 270, 320):
            for override in (-1, 120):
                for reduction in (0.33, 0.67, 0.99):
                    for friction in (0.5, 1, 2):
                        floating(owner + 0x6e8, base)
                        floating(owner + 0x6ec, override)
                        factor = struct.unpack("<f", struct.pack("<f", 1 - struct.unpack("<f", struct.pack("<f", reduction))[0]))[0]
                        floating(owner + 0x608, factor)
                        floating(owner + 0x604, friction)
                        floating(owner + 0x614, 1)
                        floating(variables + 0x210, 0)
                        write(stack, stop, owner)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                        machine.emu_start(0x49ba1e, stop, count=500)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        product = struct.unpack("<f", struct.pack("<f", (base if override < 0 else override) * factor))[0]
                        expected = math.ceil(product)
                        if friction > 1:
                            expected = math.ceil(expected / friction)
                        self.assertEqual(scalar(variables + 0x210), expected)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_movement_contributions(self):
        for binary, address, owner_offset, state_offset, contribution_offset, player_offset, refresh in (
                ("server.so", 0x40022c, 0x1b4, 0x244, 0x248, 0x608, 0x418626),
                ("server.dll", 0x101b2120, 0x1a4, 0x238, 0x23c, 0x5f4, 0x101dbd00)):
            import unicorn
            from unicorn import x86_const

            machine, image = self.machine(binary)
            weapon, owner, edict, variables = 0x20001000, 0x20003000, 0x20006000, 0x20002000
            stack, stop = 0x2001e000, 0x2001f000
            calls = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def scalar(address):
                return struct.unpack("<f", machine.mem_read(address, 4))[0]

            machine.mem_write(refresh, b"\xc3")
            machine.hook_add(unicorn.UC_HOOK_CODE, lambda *args: calls.append(1), begin=refresh, end=refresh)
            write(weapon + owner_offset, edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(owner + 4, variables)
            for baseline in (0.8, 1.0, 1.3):
                machine.mem_write(owner + player_offset, struct.pack("<f", baseline))
                write(weapon + state_offset, 0)
                write(weapon + contribution_offset, 0)
                previous = 0
                for mode in (2, 3, 3, 1, 1, 2, 0, 0, 3, 0):
                    before = len(calls)
                    windows = binary.endswith("dll")
                    write(stack, stop, mode) if windows else write(stack, stop, weapon, mode)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                    machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                    machine.emu_start(address, stop, count=500)
                    self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                    expected = {0: 0, 1: 0.99, 2: 0.33, 3: 0.67}[mode]
                    self.assertAlmostEqual(scalar(weapon + contribution_offset), expected, places=6)
                    self.assertAlmostEqual(scalar(owner + player_offset), baseline - expected, places=6)
                    self.assertEqual(scalar(variables + 0x260), float(bool(mode)))
                    self.assertEqual(len(calls) - before, int(previous != mode))
                    previous = mode

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         (ROOT / "steam-refs/sven/server.so").is_file(), "Optional original and Unicorn required")
    def test_native_spin_and_idle_timing(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.so")
        weapon, variables, owner, player_variables, edict = 0x20001000, 0x20002000, 0x20003000, 0x20005000, 0x20006000
        table, player_table, clock = 0x20007000, 0x20008000, 0x20009000
        event, empty, animation = 0x2000a000, 0x2000a020, 0x2000a040
        stack, stop = 0x2001e000, 0x2001f000
        events, animations = [], []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def floating(address, value):
            machine.mem_write(address, struct.pack("<f", value))

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def capture(instance, address, size, data):
            pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
            if address == event:
                events.append((integer(pointer + 4), integer(pointer + 12), integer(pointer + 36)))
            else:
                value = integer(pointer + 8)
                animations.append(value)
                write(player_variables + 0x218, value)

        write(weapon, table, variables)
        write(weapon + 0x1b4, edict, 9)
        write(edict + 4, 9)
        write(edict + 0x7c, owner)
        write(owner, player_table, player_variables)
        write(player_variables + 0x208, edict)
        write(weapon + 0x1f8, 1)
        machine.mem_write(weapon + 0x24c, struct.pack("<HH", 42, 43))
        write(table + 0x24c, empty)
        write(table + 0x250, empty)
        write(table + 0x254, animation)
        write(0xb2806c, event)
        write(0xb27e80 + 0x168, empty)
        floating(clock, 100)
        floating(clock + 4, 10)
        for address in (event, empty, animation, 0x40022c, 0x400176, 0x4eb726):
            machine.mem_write(address, b"\xc3")
        machine.mem_write(0x544680, b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
        machine.mem_write(0x544742, b"\xd9\x05" + struct.pack("<I", clock + 4) + b"\xc3")
        for address in (event, animation):
            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=address, end=address)
        for address, spinning, expected_delay, expected_flags, expected_mode, expected_anim in (
                (0x4005c4, False, 1.0, 10, 1, 6),
                (0x400e64, False, 0.9, 2, 1, 6),
                (0x400e64, True, 0.4, 2, 0, 8),
                (0x4011e8, True, 0.5, 10, 2, None)):
            machine.mem_write(weapon + 0x23d, bytes([int(spinning)]))
            for offset in (0x1e8, 0x1ec, 0x1f4):
                floating(weapon + offset, 99)
            write(stack, stop, weapon)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
            machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
            machine.emu_start(address, stop, count=3000)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(events[-1], (expected_flags, 43, expected_mode))
            for offset in (0x1e8, 0x1ec):
                self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + offset, 4))[0],
                                       100 + expected_delay, places=4)
            self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + 0x1f4, 4))[0],
                                   102 if expected_mode == 2 else 100 + expected_delay, places=4)
            if expected_anim is not None:
                self.assertEqual(animations[-1], expected_anim)

        for address, timer, delay in ((0x4005c4, 0x1e8, 1.0), (0x400e64, 0x1ec, 0.9)):
            for flags, movement, water, denied in ((0, 5, 0, True), (64, 5, 0, False),
                                                   (4, 5, 0, True), (64, 5, 3, True), (0, 3, 0, False)):
                machine.mem_write(weapon + 0x23d, b"\x00")
                write(owner + 0x6cc, flags)
                write(player_variables + 0x108, movement)
                write(player_variables + 0x1c0, water)
                for offset in (0x1e8, 0x1ec, 0x1f4):
                    floating(weapon + offset, 99)
                before = len(events)
                write(stack, stop, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                machine.emu_start(address, stop, count=3000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(len(events) - before, int(not denied))
                self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + timer, 4))[0],
                                       100.15 if denied else 100 + delay, places=4)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_weapon_and_inventory_bounds(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/sven_minigun.cpp").read_text()
        start = source.index("class CSvenMinigun :")
        weapon_class = source[start:source.index("\n};", start) + 3].replace("private:", "public:")
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultDeploy(") + "\n"
        actual = actual.replace("int skiplocal /* = 0 */", "int skiplocal")
        actual += function((SOURCE / "dlls/player.cpp").read_text(), "int CBasePlayer::AddPlayerItem(") + "\n"
        actual += function((SOURCE / "dlls/player.cpp").read_text(), "void CBasePlayer::UpdateWeaponMovement(") + "\n"
        actual += function((SOURCE / "dlls/player.cpp").read_text(), "BOOL CBasePlayer::FBecomeProne(") + "\n"
        actual += function((SOURCE / "dlls/player.cpp").read_text(), "void CBasePlayer::BarnacleVictimReleased(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "int CBasePlayerWeapon::TransferReloadAmmo(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "void CBasePlayerWeapon::ItemPostFrame(") + "\n"
        actual += source[source.index("TYPEDESCRIPTION CSvenMinigun::m_SaveData[]"):]
        fixture = (ROOT / "scripts/tests/fixtures/sven_minigun.cpp").read_text()
        fixture = fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_CLASS", weapon_class).replace("ACTUAL_METHODS", actual)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)

    def test_registration_and_internal_buckets(self):
        for name, bucket in (("sven_sniper.cpp", 3), ("sven_m249.cpp", 3), ("sven_minigun.cpp", 4)):
            self.assertIn(f"int iItemSlot() {{ return {bucket}; }}", (SOURCE / "dlls" / name).read_text())
        self.assertIn("sven_minigun.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_minigun" )', (SOURCE / "dlls/weapons.cpp").read_text())

    def test_movement_lifecycle_wiring(self):
        source = (SOURCE / "dlls/player.cpp").read_text()
        prethink = function(source, "void CBasePlayer::PreThink(")
        self.assertLess(prethink.index("UpdateWeaponMovement();"), prethink.index("ItemPreFrame();"))
        self.assertIn("pev->fuser4 >= 1.0f", function(source, "void CBasePlayer::Jump("))
        for field in ("m_flWeaponBaseSpeed", "m_flWeaponAppliedSpeed", "m_flWeaponBaseJump",
                      "m_fWeaponSpeedApplied", "m_fWeaponJumpApplied"):
            self.assertIn(f"CBasePlayer, {field}, FIELD_", source)
            self.assertIn(field, function(source, "void CBasePlayer::Spawn("))
        self.assertIn("cd->fuser4 = pev->fuser4;", (SOURCE / "dlls/client.cpp").read_text())

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_metadata_and_bucket_functions(self):
        from unicorn import x86_const

        for binary, minigun_table, m249_table, sniper_table in (
                ("server.so", 0xad8b4c, 0xad5fc8, 0xae4c7c),
                ("server.dll", 0x10423ca8, 0x10424230, 0x1043a510)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            item, variables, info, clock, stack, stop = 0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x2001e000, 0x2001f000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def call(address, arguments):
                write(stack, stop, *arguments) if windows else write(stack, stop, item, *arguments)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, item)
                machine.emu_start(address, stop, count=200)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

            for table, expected in ((minigun_table, 4), (m249_table, 3), (sniper_table, 3)):
                address = struct.unpack("<I", image.read(table + (0x220 if windows else 0x224), 4))[0]
                call(address, ())
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), expected)
            write(item + 4, variables)
            write(variables, 0)
            write(0x104f9ccc if windows else 0xb27e60, clock)
            write(clock + 0x98, 0x103f8f00 if windows else 0x8f1050)
            address = struct.unpack("<I", image.read(minigun_table + (0x1e0 if windows else 0x1e4), 4))[0]
            call(address, (info,))
            self.assertEqual((integer(info), integer(info + 4), integer(info + 0xc), integer(info + 0x1c),
                              integer(info + 0x30), integer(info + 0x34), integer(info + 0x38)),
                             (9, 1, 600, 0xffffffff, 21, 0x46, 25))
            self.assertEqual(image.text(integer(info + 8)), "556")
            self.assertEqual(image.text(integer(info + 0x10)), "ammo_556")

