from pathlib import Path
import hashlib
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class M249Weapon(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_weapon_methods_with_both_timer_models(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/sven_m249.cpp").read_text()
        start = source.index("class CSvenM249 :")
        weapon_class = source[start:source.index("\n};", start) + 3].replace("private:", "public:")
        start = source.index("class CSven556Ammo :")
        ammo_class = source[start:source.index("BOOL CSven556Ammo::AddAmmo(", start)]
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::StartReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "int CBasePlayerWeapon::TransferReloadAmmo(") + "\n"
        actual += function(source, "static BOOL M249StillOwned(") + "\n"
        fields = source.index("TYPEDESCRIPTION CSvenM249::m_SaveData[]")
        actual += source[fields:source.index("\n};", fields) + 3] + "\n"
        for signature in ("int CSvenM249::Save(", "int CSvenM249::Restore(",
                          "void CSvenM249::Precache(", "void CSvenM249::Spawn(",
                          "int CSvenM249::GetItemInfo(", "int CSvenM249::AddToPlayer(",
                          "CBasePlayer *CSvenM249::Owner(", "BOOL CSvenM249::Deploy(",
                          "void CSvenM249::Holster(",
                          "void CSvenM249::PrimaryAttack(", "void CSvenM249::SecondaryAttack(",
                          "void CSvenM249::Reload(", "void CSvenM249::WeaponIdle(",
                          "void CSvenM249::FinishReload(", "void CSvenM249::ItemPostFrame(", "int CSvenM249::Body(", "BOOL CSven556Ammo::AddAmmo(" ):
            actual += function(source, signature) + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_m249_weapon.cpp").read_text()
        fixture = fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_CLASS", weapon_class)
        fixture = fixture.replace("ACTUAL_AMMO_CLASS", ammo_class).replace("ACTUAL_METHODS", actual)
        fixture = fixture.replace("ACTUAL_HELPERS", source[source.index("struct M249ModelMode"):source.index("class CSvenM249 :")])
        postframe = function((SOURCE / "dlls/weapons.cpp").read_text(), "void CBasePlayerWeapon::ItemPostFrame(")
        reload_completion = postframe[postframe.index("\n\tif( ( m_fInReload )"):postframe.index("\n\tif( !(m_pPlayer->pev->button")]
        fixture = fixture.replace("ACTUAL_RELOAD_COMPLETION", reload_completion)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-I", str(SOURCE / "engine"), "-I", str(SOURCE / "common"), "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)


    def test_registration(self):
        source = (SOURCE / "dlls/sven_m249.cpp").read_text()
        for name in ("weapon_m249", "weapon_saw", "ammo_556", "ammo_556clip"):
            self.assertIn(f"LINK_ENTITY_TO_CLASS( {name},", source)
        weapons = (SOURCE / "dlls/weapons.cpp").read_text()
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_m249" )', weapons)
        self.assertIn("SvenM249ResetModelCache();", function(weapons, "void W_Precache("))
        self.assertIn('CVAR_REGISTER( &sk_556_bullet )', (SOURCE / "dlls/game.cpp").read_text())
        self.assertIn("sven_m249.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_metadata_and_body_on_both_binaries(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for binary in ("server.dll", "server.so"):
            windows = binary.endswith("dll")
            path = ROOT / "steam-refs/sven" / binary
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES[binary])
            image = module.Image(path)
            for entry in ((0x101be990, 0x101be9a0) if windows else (0x3f44dc, 0x3f44e2)):
                self.assertEqual(image.read(entry, 1), b"\xe9")
                self.assertEqual(entry + 5 + struct.unpack("<i", image.read(entry + 1, 4))[0],
                                 0x101c7030 if windows else 0x3f4556)
            machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
            image_base = 0x10000000 if windows else 0x10000
            machine.mem_map(image_base, 0x1000000)
            for address, raw, size in image.regions:
                if size and address >= image_base:
                    machine.mem_write(address, image.data[raw:raw + size])
            machine.mem_map(0x20000000, 0x10000)
            weapon, variables, info, globals_address, stack, stop = (0x20001000, 0x20002000, 0x20003000,
                                                                   0x20004000, 0x20008000, 0x2000f000)
            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))
            write(weapon + 4, variables)
            classname = 0x1040fd50 if windows else 0x8d5000
            write(variables, classname)
            write(0x104f9ccc if windows else 0xb27e60, globals_address)
            write(globals_address + 0x98, 0)
            write(stack, stop, info) if windows else write(stack, stop, weapon, info)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
            machine.emu_start(0x101b37c0 if windows else 0x3f32ac, stop, count=500)
            result = struct.unpack("<15I", machine.mem_read(info, 60))
            self.assertEqual([result[index] for index in (0, 1, 3, 5, 6, 7, 11, 12, 13, 14)],
                             [5, 1, 600, 200, 0, 0xffffffff, 200, 24, 0, 20])
            self.assertEqual(image.text(result[2]), "556")
            self.assertEqual(image.text(result[4]), "ammo_556")

            if not windows:
                for legacy in (False, True):
                    for clip in range(201):
                        machine.mem_write(weapon + 0x23c, bytes([int(legacy)]))
                        write(weapon + 0x200, clip)
                        write(stack, stop, weapon)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.emu_start(0x3f40fe, stop, count=100)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX),
                                         max((8 if legacy else 15) - clip, 0))
            owner, edict, table, clock, animation = 0x20005000, 0x20006000, 0x20007000, 0x20009000, 0x2000a000
            write(weapon, table)
            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict + 4, 9)
            write(edict + 0x7c, owner)
            write(weapon + (0x1ec if windows else 0x1f8), 1)
            write(table + (0x250 if windows else 0x254), animation)
            machine.mem_write(animation, b"\xc2\x0c\x00" if windows else b"\xc3")
            machine.mem_write(0x102aa980 if windows else 0x55bbde, b"\xc3")
            machine.mem_write(0x10204750 if windows else 0x4a3044,
                              b"\xc2\x08\x00" if windows else b"\xc2\x04\x00")
            write(table + (0x24c if windows else 0x250), animation + 256)
            machine.mem_write(animation + 256, b"\xc3")
            machine.mem_write(0x1026c880 if windows else 0x544680,
                              b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
            captured = []

            def capture(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                captured.append(struct.unpack("<I", instance.mem_read(pointer + (4 if windows else 8), 4))[0])

            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=animation, end=animation)
            for legacy in (False, True):
                machine.mem_write(clock, struct.pack("<f", 100))
                machine.mem_write(weapon + (0x230 if windows else 0x23c), bytes([int(legacy)]))
                write(owner + (0x918 if windows else 0x924) + 4, 600)
                write(weapon + (0x1f4 if windows else 0x200), 10)
                delay = struct.unpack("<I", struct.pack("<f", 1.5 if legacy else 3.5))[0]
                arguments = (200, 2, delay, 1)
                write(stack, stop, *arguments) if windows else write(stack, stop, weapon, *arguments)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                captured.clear()
                machine.emu_start(0x101b3880 if windows else 0x3f3f46, stop, count=1000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255, 1)
                self.assertEqual(captured, [2])
                self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(owner + (0x490 if windows else 0x4a4), 4))[0],
                                       101.5 if legacy else 103.5, places=4)
                self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + (0x1e8 if windows else 0x1f4), 4))[0],
                                       101.5 if legacy else 102.5, places=4)
                self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + (0x214 if windows else 0x220), 4))[0], 3)
                finish_time = 101.5 if legacy else 102.5
                machine.mem_write(clock, struct.pack("<f", finish_time))
                write(stack, stop) if windows else write(stack, stop, weapon)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.emu_start(0x101b4170 if windows else 0x3f3d6e, stop, count=1000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(captured, [2, 3])
                self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + (0x214 if windows else 0x220), 4))[0], 0)
                idle_time = finish_time + (2.5 if legacy else 3)
                for offset, expected in (((0x1e8 if windows else 0x1f4), idle_time),
                                         ((0x1dc if windows else 0x1e8), idle_time + 0.1),
                                         ((0x1e0 if windows else 0x1ec), idle_time + 0.1)):
                    self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + offset, 4))[0], expected, places=4)
