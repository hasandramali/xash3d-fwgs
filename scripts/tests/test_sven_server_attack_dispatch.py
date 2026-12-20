import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function
import test_sven_server_uzi_native as uzi_native


class AttackDispatch(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_timer_and_client_boundary_wiring(self):
        header = (SOURCE / "dlls/weapons.h").read_text()
        self.assertIn('#if !CLIENT_DLL\n\tvirtual void TertiaryAttack( void ) {}\n\tfloat m_flNextTertiaryAttack = 0;', header)
        weapons = (SOURCE / "dlls/weapons.cpp").read_text()
        self.assertIn("m_flNextTertiaryAttack, FIELD_FLOAT", weapons)
        self.assertIn("m_flNextTertiaryAttack, FIELD_TIME", weapons)
        player = (SOURCE / "dlls/player.cpp").read_text()
        self.assertIn("SvenAdvanceWeaponTimers( this, gpGlobals->frametime );", function(player, "void CBasePlayer::PostThink("))
        timers = (SOURCE / "dlls/sven_weapon_timers.cpp").read_text()
        self.assertIn("weapon->m_flNextTertiaryAttack = decay( weapon->m_flNextTertiaryAttack, -0.001f );", timers)
        postframe = function(weapons, "void CBasePlayerWeapon::ItemPostFrame(")
        self.assertIn("#else\n\tif( ( m_pPlayer->pev->button & IN_ATTACK2 )", postframe)
        self.assertIn("void TertiaryAttack() { SecondaryAttack(); }", (SOURCE / "dlls/sven_minigun.cpp").read_text())

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_minigun_tertiary_alias(self):
        from unicorn import x86_const

        for binary, address, offset in (("server.so", 0x3ffd00, 0x264), ("server.dll", 0x101b1bd0, 0x260)):
            machine, image = self.machine(binary)
            weapon, table, stack, stop, callback = 0x20001000, 0x20007000, 0x2001e000, 0x2001f000, 0x2000a000
            machine.mem_write(weapon, struct.pack("<I", table))
            machine.mem_write(table + offset, struct.pack("<I", callback))
            machine.mem_write(callback, b"\xb8\x39\x05\x00\x00\xc3")
            machine.mem_write(stack, struct.pack("<II", stop, weapon))
            machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(address, stop, count=15)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX), 1337)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_dispatch_priority_timers_and_consumed_buttons(self):
        import unicorn
        from unicorn import x86_const

        for binary, address in (("server.so", 0x55dbca), ("server.dll", 0x102aa500)):
            windows = binary.endswith("dll")
            machine, image = self.machine(binary)
            weapon, owner, variables, edict, table, clock = (0x20001000, 0x20003000, 0x20005000,
                                                           0x20006000, 0x20007000, 0x20009000)
            stack, stop, zero, one = 0x2001e000, 0x2001f000, 0x2000a000, 0x2000a020
            actions = []

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def floating(address, value):
                machine.mem_write(address, struct.pack("<f", value))

            callbacks = {zero + 0x40: "P", zero + 0x60: "S", zero + 0x80: "T",
                         zero + 0xa0: "R", zero + 0xc0: "I"}

            def capture(instance, address, size, data):
                actions.append((callbacks[address], integer(variables + 0x180)))

            machine.mem_write(zero, b"\x31\xc0\xc3")
            machine.mem_write(one, b"\xb8\x01\x00\x00\x00\xc3")
            for callback in callbacks:
                machine.mem_write(callback, b"\xc3")
                machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=callback, end=callback)
            machine.mem_write(0x100a1460 if windows else 0x111496, b"\xc3")
            write(weapon, table)
            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict, 0, 9)
            write(edict + 0x7c, owner)
            write(owner + 4, variables)
            write(0x104f9ccc if windows else 0xb27e60, clock)
            floating(clock, 100)
            shift = 4 if windows else 0
            for offset, callback in ((0x260, zero + 0x40), (0x264, zero + 0x60),
                                     (0x268, zero + 0x80), (0x26c, zero + 0xa0),
                                     (0x278, zero + 0xc0), (0x270, zero), (0x274, zero),
                                     (0x280, zero), (0x25c, one)):
                write(table + offset - shift, callback)
            write(weapon + (0x1f4 if windows else 0x200), 1)
            write(weapon + (0x1b4 if windows else 0x1c4), 21)
            for predicted in (False, True):
                write(table + 0x284 - shift, one if predicted else zero)
                for keys in range(16):
                    buttons = (1 if keys & 1 else 0) | (2048 if keys & 2 else 0) | (16384 if keys & 4 else 0) | (8192 if keys & 8 else 0)
                    for ready in range(8):
                        deadlines = ((-0.1 if predicted else 99) if ready & (1 << index)
                                     else (0.1 if predicted else 101) for index in range(3))
                        for offset, deadline in zip((0x1e8, 0x1ec, 0x1f0), deadlines):
                            floating(weapon + offset - (12 if windows else 0), deadline)
                        write(variables + 0x180, buttons)
                        actions.clear()
                        write(stack, stop, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                        machine.emu_start(address, stop, count=3000)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        expected = "S" if keys & 2 and ready & 2 else "P" if keys & 1 and ready & 1 else "T" if keys & 4 and ready & 4 else "R" if keys & 8 else "I" if not keys & 7 else None
                        self.assertEqual([action for action, _ in actions], [expected] if expected else [],
                                         (binary, predicted, keys, ready, actions))
                        expected_buttons = buttons & ~(2048 if expected == "S" else 16384 if expected == "T" else 0)
                        self.assertEqual(integer(variables + 0x180), expected_buttons)
                        if actions:
                            self.assertEqual(actions[0][1], expected_buttons)
