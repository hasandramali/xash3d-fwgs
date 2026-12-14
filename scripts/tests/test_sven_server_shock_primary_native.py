import importlib.util
import struct
import unittest

from test_sven_server_foundations import ROOT
import test_sven_server_uzi_native as uzi_native


@unittest.skipUnless(importlib.util.find_spec("unicorn") and
                     (ROOT / "steam-refs/sven/server.dll").is_file(),
                     "Optional pinned Windows original and Unicorn required")
class ShockPrimaryNative(unittest.TestCase):
    machine = uzi_native.UziNative.machine

    def test_windows_primary_event_projectile_cost_and_water_dispatch(self):
        import unicorn
        from unicorn import x86_const

        machine, image = self.machine("server.dll")
        weapon, variables, owner, owner_vars = 0x20001000, 0x20002000, 0x20003000, 0x20005000
        edict, globals_address, table, gun_position = 0x20006000, 0x20007000, 0x20008000, 0x20009000
        projectile, projectile_vars, event, secondary = 0x2000a000, 0x2000b000, 0x2000c000, 0x2000c010
        random_address, clock_address = 0x2000d000, 0x2000d010
        stack, stop = 0x2001e000, 0x2001f000
        calls = []

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def floating(address, value):
            machine.mem_write(address, struct.pack("<f", value))

        def scalar(address):
            return struct.unpack("<f", machine.mem_read(address, 4))[0]

        def boundary(instance, address, length, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            arguments = struct.unpack("<12I", instance.mem_read(current + 4, 48))
            cleanup = 0
            if address in (0x102451b0, 0x10245ff0, secondary):
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX), weapon)
                calls.append({0x102451b0: "stop", 0x10245ff0: "depleted", secondary: "secondary"}[address])
            elif address == gun_position:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX), owner)
                instance.mem_write(arguments[0], struct.pack("<fff", 100, 200, 300))
                instance.reg_write(x86_const.UC_X86_REG_EAX, arguments[0])
                cleanup = 4
            elif address == event:
                self.assertEqual(arguments[:3], (1, edict, 123))
                self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[4], 12)), (116, 212, 308))
                self.assertEqual(bytes(instance.mem_read(arguments[5], 12)), bytes(12))
                self.assertEqual(arguments[6:], (0, 0, 0, 0, 0, 0))
                calls.append("event")
            elif address == 0x100fe580:
                self.assertEqual(image.text(arguments[0]), "shock_beam")
                self.assertEqual(arguments[3:5], (0, edict))
                self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[1], 12)), (116, 212, 308))
                self.assertEqual(struct.unpack("<fff", instance.mem_read(arguments[2], 12)), (-11, 22, 33))
                instance.reg_write(x86_const.UC_X86_REG_EAX, projectile)
                calls.append("projectile")
            elif address == 0x101fe470:
                self.assertEqual(instance.reg_read(x86_const.UC_X86_REG_ECX), owner)
                self.assertEqual(arguments[:2], (5, 0))
                cleanup = 8
                calls.append("animation")
            elif address == 0x1026c7d0:
                self.assertEqual(arguments[:3], (17, 0x41200000, 0x41700000))
                return
            else:
                self.assertEqual(address, 0x10266430)
                self.assertEqual(arguments[0], owner_vars + 0x74)
            instance.reg_write(x86_const.UC_X86_REG_EIP, struct.unpack("<I", instance.mem_read(current, 4))[0])
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4 + cleanup)

        write(weapon + 4, variables)
        write(weapon, table + 0x400)
        write(table + 0x400 + 0x260, secondary)
        write(weapon + 0x1a4, edict, 9)
        write(weapon + 0x1ec, 3)
        machine.mem_write(weapon + 0x232, struct.pack("<H", 123))
        write(edict, 0, 9)
        write(edict + 0x7c, owner)
        write(owner, table)
        write(owner + 4, owner_vars)
        write(owner + 0x61c, 17)
        write(owner_vars + 0x208, edict)
        machine.mem_write(owner_vars + 0x68, struct.pack("<6f", 1, 2, 3, 10, 20, 30))
        write(table + 0x2e8, gun_position)
        write(projectile + 4, projectile_vars)
        write(0x104f9ccc, globals_address)
        machine.mem_write(globals_address + 0x28, struct.pack("<9f", 1, 0, 0, 0, -1, 0, 0, 0, 1))
        write(0x104f9ebc, event)
        floating(random_address, 12)
        floating(clock_address, 100)
        for address, source in ((0x1026c7d0, random_address), (0x1026c880, clock_address)):
            machine.mem_write(address, b"\xd9\x05" + struct.pack("<I", source) + b"\xc3")
        for address in (0x102451b0, 0x10245ff0, secondary, gun_position, event,
                        0x100fe580, 0x101fe470, 0x1026c7d0, 0x10266430):
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
        for reserve in (0, 1, 2, 3, 20, 100):
            for water in (0, 3):
                for beam in (0, 1):
                    with self.subTest(reserve=reserve, water=water, beam=beam):
                        calls.clear()
                        write(owner + 0x924, reserve)
                        write(owner_vars + 0x1c0, water)
                        write(weapon + 0x25c, beam)
                        floating(weapon + 0x1dc, 0)
                        floating(weapon + 0x1e8, 0)
                        write(stack, stop)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                        machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                        machine.emu_start(0x10243e60, stop, count=3000)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        fired = reserve > 0 and water != 3
                        cost = 20 if water == 3 else 2 if fired else 0
                        self.assertEqual(struct.unpack("<I", machine.mem_read(owner + 0x924, 4))[0], max(0, reserve - cost))
                        expected = (["stop"] if beam else []) + (["event", "projectile", "animation"] if fired else [])
                        if 0 < reserve <= cost:
                            expected.append("depleted")
                        if water == 3:
                            expected.append("secondary")
                        self.assertEqual(calls, expected)
                        self.assertAlmostEqual(scalar(weapon + 0x1dc), 100.5 if water == 3 else 100.2 if fired else 0, places=4)
                        if fired:
                            self.assertEqual(struct.unpack("<I", machine.mem_read(owner + 0x664, 4))[0], 200)
                            self.assertEqual(struct.unpack("<I", machine.mem_read(owner + 0x66c, 4))[0], 512)
                            self.assertEqual(struct.unpack("<fff", machine.mem_read(projectile_vars + 0x20, 12)), (2000, 0, 0))
                            self.assertEqual(scalar(weapon + 0x1e8), 112)


if __name__ == "__main__":
    unittest.main()
