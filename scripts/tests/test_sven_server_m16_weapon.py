from pathlib import Path
import hashlib
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class M16Weapon(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_weapon_and_contact_factory_both_timer_models(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/sven_m16.cpp").read_text()
        start = source.index("class CSvenM16 :")
        weapon_class = source[start:source.index("\n};", start) + 3].replace("private:", "public:")
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::DefaultReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "BOOL CBasePlayerWeapon::StartReload(") + "\n"
        actual += function((SOURCE / "dlls/weapons.cpp").read_text(), "int CBasePlayerWeapon::TransferReloadAmmo(") + "\n"
        actual += function((SOURCE / "dlls/ggrenade.cpp").read_text(), "CGrenade *CGrenade::ShootContact(") + "\n"
        actual += function(source, "static BOOL M16StillOwned(") + "\n"
        fields = source.index("TYPEDESCRIPTION CSvenM16::m_SaveData[]")
        actual += source[fields:source.index("\n};", fields) + 3] + "\n"
        for name, result in (("Save", "int"), ("Restore", "int"), ("Precache", "void"),
                             ("Spawn", "void"), ("GetItemInfo", "int"), ("AddToPlayer", "int"),
                             ("Owner", "CBasePlayer *"), ("CanDeploy", "BOOL"), ("IsUseable", "BOOL"),
                             ("Deploy", "BOOL"), ("Holster", "void"), ("PrimaryAttack", "void"),
                             ("FireBurstShot", "void"), ("SecondaryAttack", "void"), ("Reload", "void"),
                             ("WeaponIdle", "void"), ("ItemPostFrame", "void")):
            actual += function(source, f"{result}{'' if result.endswith('*') else ' '}CSvenM16::{name}(") + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_m16_weapon.cpp").read_text()
        fixture = fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_CLASS", weapon_class)
        fixture = fixture.replace("ACTUAL_METHODS", actual)
        postframe = function((SOURCE / "dlls/weapons.cpp").read_text(), "void CBasePlayerWeapon::ItemPostFrame(")
        completion = postframe[postframe.index("\n\tif( ( m_fInReload )"):postframe.index("\n\tif( !(m_pPlayer->pev->button")]
        fixture = fixture.replace("ACTUAL_RELOAD_COMPLETION", completion)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)

    def test_registration_and_secondary_clip_hook(self):
        source = (SOURCE / "dlls/sven_m16.cpp").read_text()
        self.assertIn("LINK_ENTITY_TO_CLASS( weapon_m16, CSvenM16 )", source)
        self.assertIn("GetSecondaryClip() const { return m_iGrenadeLoaded; }", source)
        self.assertIn('UTIL_PrecacheOtherWeapon( "weapon_m16" )', (SOURCE / "dlls/weapons.cpp").read_text())
        self.assertIn("sven_m16.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        self.assertIn('CVAR_REGISTER( &sk_plr_9mmAR_grenade )', (SOURCE / "dlls/game.cpp").read_text())

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_metadata_primary_and_grenade_load(self):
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
                                                                   0x20004000, 0x2000c000, 0x2000f000)
            owner, edict, table, clock, animation = 0x20005000, 0x20007000, 0x20008000, 0x20009000, 0x2000a000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def floating(address, value):
                machine.mem_write(address, struct.pack("<f", value))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def scalar(address):
                return struct.unpack("<f", machine.mem_read(address, 4))[0]

            def call(address, *arguments):
                write(stack, stop, *arguments) if windows else write(stack, stop, weapon, *arguments)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                machine.emu_start(address, stop, count=10000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

            write(weapon + 4, variables)
            write(variables, 0x10426af8 if windows else 0x8f0511)
            write(0x104f9ccc if windows else 0xb27e60, globals_address)
            write(globals_address + 0x98, 0)
            call(0x101b25c0 if windows else 0x3f1bfc, info)
            result = struct.unpack("<15I", machine.mem_read(info, 60))
            self.assertEqual([result[index] for index in (0, 1, 3, 5, 7, 9, 11, 12, 13, 14)],
                             [2, 3, 600, 30, 10, 1, 30, 25, 0, 15])
            self.assertEqual([image.text(result[index]) for index in (2, 4, 6, 8)],
                             ["556", "ammo_556clip", "ARgrenades", "ammo_ARgrenades"])
            write(weapon, table)
            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict + 4, 9)
            write(edict + 0x7c, owner)
            write(owner + 4, variables + 0x400)
            write(weapon + (0x1f4 if windows else 0x200), 30)
            write(weapon + (0x1f0 if windows else 0x1fc), 2)
            machine.mem_write(0x1026c880 if windows else 0x544680,
                              b"\xd9\x05" + struct.pack("<I", clock) + b"\xc3")
            floating(clock, 100)
            call(0x101b2af0 if windows else 0x3f2154)
            self.assertEqual(scalar(variables + 0x258), 3)
            self.assertEqual(scalar(weapon + (0x1dc if windows else 0x1e8)), 100.5)
            floating(variables + 0x258, 0)
            machine.mem_write(0x1023ede0 if windows else 0x4eb726, b"\xc3")
            machine.mem_write(0x101fe470 if windows else 0x49c50c, b"\xc2\x08\x00" if windows else b"\xc3")
            write(table + (0x250 if windows else 0x254), animation)
            machine.mem_write(animation, b"\xc2\x0c\x00" if windows else b"\xc3")
            animations = []

            def capture(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                animations.append(integer(pointer + (4 if windows else 8)))

            machine.hook_add(unicorn.UC_HOOK_CODE, capture, begin=animation, end=animation)
            for reserve in (1, 2, 10):
                write(owner + (0x918 if windows else 0x924) + 8, reserve)
                write(weapon + (0x214 if windows else 0x220), 8)
                write(weapon + (0x1f8 if windows else 0x204), 0)
                call(0x101b2b80 if windows else 0x3f2234)
                self.assertEqual(integer(owner + (0x918 if windows else 0x924) + 8), reserve - 1)
                self.assertEqual(integer(weapon + (0x1f8 if windows else 0x204)), 1)
                self.assertEqual(integer(weapon + (0x214 if windows else 0x220)), 0)
                self.assertEqual(scalar(owner + (0x490 if windows else 0x4a4)), 101.5)
                self.assertEqual(scalar(weapon + (0x1e0 if windows else 0x1ec)), 101.5)
            self.assertEqual(animations, [8, 8, 8])
            random_address = 0x1026c770 if windows else 0x5446d8
            vectors_address = 0x10266430 if windows else 0x5461ba
            projectile_address = 0x10163a70 if windows else 0x38b7c6
            machine.mem_write(random_address, b"\x31\xc0\xc3")
            machine.mem_write(vectors_address, b"\xc3")
            write(0x104f9ebc if windows else 0xb2806c, animation + 256)
            machine.mem_write(animation + 256, b"\xc3")
            machine.mem_write(projectile_address, b"\x31\xc0\xc3")
            floating(globals_address + 0x28, 1)
            floating(globals_address + 0x44, 1)
            position, velocity = [], []

            def capture_projectile(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                if windows:
                    position.append(struct.unpack("<3f", instance.mem_read(pointer + 8, 12)))
                    velocity.append(struct.unpack("<3f", instance.mem_read(pointer + 20, 12)))
                else:
                    position.append(struct.unpack("<3f", instance.mem_read(integer(pointer + 8), 12)))
                    velocity.append(struct.unpack("<3f", instance.mem_read(integer(pointer + 12), 12)))

            machine.hook_add(unicorn.UC_HOOK_CODE, capture_projectile,
                             begin=projectile_address, end=projectile_address)
            for ducking in (False, True):
                owner_vars = variables + 0x400
                for offset, value in ((8, 10), (12, 20), (16, 30), (0x17c, 28)):
                    floating(owner_vars + offset, value)
                write(owner_vars + 0x180, 4 if ducking else 0)
                write(weapon + (0x214 if windows else 0x220), 0)
                write(weapon + (0x1f8 if windows else 0x204), 1)
                write(owner + (0x918 if windows else 0x924) + 8, 9)
                call(0x101b2b80 if windows else 0x3f2234)
                self.assertEqual(integer(owner + (0x918 if windows else 0x924) + 8), 9)
                self.assertEqual(integer(weapon + (0x1f8 if windows else 0x204)), 0)
                self.assertAlmostEqual(scalar(weapon + (0x1e0 if windows else 0x1ec)), 100.8, places=4)
                self.assertEqual(scalar(weapon + (0x1e8 if windows else 0x1f4)), 105)
            self.assertEqual(position, [(26, 26, 44), (26, 26, 30)])
            self.assertEqual(velocity, [(1000, 0, 0), (1000, 0, 0)])
