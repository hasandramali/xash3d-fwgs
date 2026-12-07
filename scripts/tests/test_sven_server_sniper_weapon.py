from pathlib import Path
import hashlib
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class SniperWeapon(unittest.TestCase):
    def test_mp5_native_alias_registration(self):
        source = (SOURCE / "dlls/mp5.cpp").read_text()
        for alias in ("weapon_mp5", "weapon_9mmAR", "weapon_9mmar"):
            self.assertIn(f"LINK_ENTITY_TO_CLASS( {alias}, CMP5 )", source)
        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for binary, entries, destination in (
                ("server.dll", (0x101e70e0, 0x101e70f0, 0x101e7100), 0x101ed6f0),
                ("server.so", (0x423a56, 0x423a5c, 0x423a62), 0x423d22)):
            path = ROOT / "steam-refs/sven" / binary
            if not path.is_file():
                continue
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES[binary])
            image = module.Image(path)
            for entry in entries:
                self.assertEqual(image.read(entry, 1), b"\xe9")
                self.assertEqual(entry + 5 + struct.unpack("<i", image.read(entry + 1, 4))[0], destination)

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
        source = (SOURCE / "dlls/sven_sniper.cpp").read_text()
        start = source.index("class CSvenSniperRifle :")
        weapon_class = source[start:source.index("\n};", start) + 3].replace("private:", "public:")
        start = source.index("class CSvenSniperAmmo :")
        ammo_class = source[start:source.index("\n};", start) + 3]
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::StartReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "int CBasePlayerWeapon::TransferReloadAmmo(") + "\n"
        fields = source.index("TYPEDESCRIPTION CSvenSniperRifle::m_SaveData[]")
        actual += source[fields:source.index("\n};", fields) + 3] + "\n"
        for signature in ("int CSvenSniperRifle::Save(", "int CSvenSniperRifle::Restore(",
                          "void CSvenSniperRifle::Precache(", "void CSvenSniperRifle::Spawn(",
                          "int CSvenSniperRifle::GetItemInfo(", "int CSvenSniperRifle::AddToPlayer(",
                          "CBasePlayer *CSvenSniperRifle::Owner(", "BOOL CSvenSniperRifle::Deploy(",
                          "void CSvenSniperRifle::Holster(", "void CSvenSniperRifle::SetZoom(",
                          "void CSvenSniperRifle::PrimaryAttack(", "void CSvenSniperRifle::SecondaryAttack(",
                          "void CSvenSniperRifle::Reload(", "void CSvenSniperRifle::WeaponIdle(",
                          "void CSvenSniperRifle::FinishEmptyReload(", "void CSvenSniperAmmo::Precache(",
                          "void CSvenSniperAmmo::Spawn(", "BOOL CSvenSniperAmmo::AddAmmo(" ):
            actual += function(source, signature) + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_sniper_weapon.cpp").read_text()
        fixture = fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_CLASS", weapon_class)
        fixture = fixture.replace("ACTUAL_AMMO_CLASS", ammo_class).replace("ACTUAL_METHODS", actual)
        postframe = function((SOURCE / "dlls/weapons.cpp").read_text(), "void CBasePlayerWeapon::ItemPostFrame(")
        reload_completion = postframe[postframe.index("\n\tif( ( m_fInReload )"):postframe.index("\n\tif( !(m_pPlayer->pev->button")]
        fixture = fixture.replace("ACTUAL_RELOAD_COMPLETION", reload_completion)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)

    def test_registration_and_skill_contract(self):
        source = (SOURCE / "dlls/sven_sniper.cpp").read_text()
        self.assertIn("LINK_ENTITY_TO_CLASS( weapon_sniperrifle, CSvenSniperRifle )", source)
        self.assertIn("LINK_ENTITY_TO_CLASS( ammo_762, CSvenSniperAmmo )", source)
        precache = function((SOURCE / "dlls/weapons.cpp").read_text(), "void W_Precache(")
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_sniperrifle" )', precache)
        self.assertIn('UTIL_PrecacheOther( "ammo_762" )', precache)
        self.assertIn("sven_sniper.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        game = (SOURCE / "dlls/game.cpp").read_text()
        self.assertIn('sk_plr_762_bullet = { "sk_plr_762_bullet", "0", FCVAR_SERVER }', game)
        self.assertIn("CVAR_REGISTER( &sk_plr_762_bullet )", game)
        self.assertNotIn("default_fov", source)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_metadata_and_reload_on_both_binaries(self):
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
            classname = 0x103f7488 if windows else 0x8c5000
            write(variables, classname)
            write(0x104f9ccc if windows else 0xb27e60, globals_address)
            write(globals_address + 0x98, 0)
            write(stack, stop, info) if windows else write(stack, stop, weapon, info)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
            machine.emu_start(0x102407f0 if windows else 0x4e7c2c, stop, count=500)
            result = struct.unpack("<15I", machine.mem_read(info, 60))
            self.assertEqual([result[index] for index in (0, 1, 3, 5, 6, 7, 11, 12, 13, 14)],
                             [5, 0, 15, 5, 0, 0xffffffff, 5, 23, 0, 10])
            self.assertEqual(image.text(result[2]), "m40a1")
            self.assertEqual(image.text(result[4]), "ammo_762")
            owner, edict, table, clock, animation, reset = (0x20005000, 0x20006000, 0x20007000,
                                                          0x20009000, 0x2000a000, 0x2000a100)
            owner_offset = 0x1a4 if windows else 0x1b4
            ammo_offset = 0x1ec if windows else 0x1f8
            clip_offset = 0x1f4 if windows else 0x200
            stage_offset = 0x214 if windows else 0x220
            inreload_offset = 0x208 if windows else 0x214
            idle_offset = 0x1e8 if windows else 0x1f4
            primary_offset = 0x1dc if windows else 0x1e8
            secondary_offset = 0x1e0 if windows else 0x1ec
            nextattack_offset = 0x490 if windows else 0x4a4
            write(weapon, table)
            write(weapon + owner_offset, edict, 9)
            write(edict + 4, 9)
            write(edict + 0x7c, owner)
            write(weapon + ammo_offset, 1)
            write(table + (0x250 if windows else 0x254), animation)
            write(table + (0x24c if windows else 0x250), reset)
            machine.mem_write(reset, b"\xc3")
            machine.mem_write(animation, b"\xc2\x0c\x00" if windows else b"\xc3")
            machine.mem_write(0x102aa980 if windows else 0x55bbde, b"\xc3")
            machine.mem_write(0x1026c880 if windows else 0x544680,
                              b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
            captured = []

            def capture(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                captured.append(struct.unpack("<I", instance.mem_read(pointer + (4 if windows else 8), 4))[0])

            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=animation, end=animation)
            for empty in (False, True):
                machine.mem_write(clock, struct.pack("<f", 100))
                machine.mem_write(weapon + (0x211 if windows else 0x21d), b"\x00")
                write(owner + (0x918 if windows else 0x924) + 4, 15)
                write(weapon + clip_offset, 0 if empty else 2)
                write(weapon + stage_offset, 0)
                write(weapon + primary_offset, 0)
                delay = struct.unpack("<I", struct.pack("<f", 2.5 if empty else 2.6))[0]
                arguments = (5, 4 if empty else 6, delay, int(empty))
                write(stack, stop, *arguments) if windows else write(stack, stop, weapon, *arguments)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                captured.clear()
                machine.emu_start(0x102410e0 if windows else 0x4e88d6, stop, count=1000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255, 1)
                self.assertEqual(captured, [4 if empty else 6])
                self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(owner + nextattack_offset, 4))[0],
                                       102.5 if empty else 102.6, places=4)
                self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + idle_offset, 4))[0],
                                       102.2 if empty else 103, places=4)
                self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + stage_offset, 4))[0], 5 if empty else 0)
                self.assertEqual(machine.mem_read(weapon + inreload_offset, 1), b"\x01")
                if empty:
                    machine.mem_write(clock, struct.pack("<f", 102.2))
                    write(stack, stop) if windows else write(stack, stop, weapon)
                    machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                    machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                    machine.emu_start(0x10240f40 if windows else 0x4e8580, stop, count=1000)
                    self.assertEqual(captured, [4, 5])
                    self.assertEqual(struct.unpack("<I", machine.mem_read(weapon + stage_offset, 4))[0], 0)
                    for offset, expected in ((primary_offset, 103.5), (secondary_offset, 103.5), (idle_offset, 103.7)):
                        self.assertAlmostEqual(struct.unpack("<f", machine.mem_read(weapon + offset, 4))[0], expected, places=4)
