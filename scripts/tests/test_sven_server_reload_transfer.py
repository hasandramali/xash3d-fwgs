from pathlib import Path
import hashlib
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ReloadTransfer(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_transfer_and_reload_completion(self):
        source = (SOURCE / "dlls/weapons.cpp").read_text()
        actual = function(source, "int CBasePlayerWeapon::TransferReloadAmmo(")
        postframe = function(source, "void CBasePlayerWeapon::ItemPostFrame(")
        completion = postframe[postframe.index("\n\tif( ( m_fInReload )"):postframe.index("\n\tif( !(m_pPlayer->pev->button")]
        fixture = (ROOT / "scripts/tests/fixtures/sven_reload_transfer.cpp").read_text()
        fixture = fixture.replace("ACTUAL_TRANSFER", actual).replace("ACTUAL_RELOAD_COMPLETION", completion)
        fixture = fixture.replace("ACTUAL_START", function(source, "BOOL CBasePlayerWeapon::StartReload(") + "\n" +
                                  function(source, "BOOL CBasePlayerWeapon::DefaultReload("))
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            for prediction in (0, 1):
                subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                                "-fno-sanitize-recover=all", f"-DCLIENT_WEAPONS={prediction}",
                                str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
                subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_two_magazine_transfer_on_both_binaries(self):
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
            weapon, edict, owner, right, left, stack, stop = (0x20001000, 0x20002000, 0x20003000,
                                                            0x20005000, 0x20005004, 0x20008000, 0x2000f000)

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            write(weapon + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict + 4, 9)
            write(edict + 0x7c, owner)
            ammo = owner + (0x918 if windows else 0x924) + 4
            for first in (0, 1, 16, 31, 32):
                for second in (0, 1, 16, 31, 32):
                    for reserve in (0, 1, 31, 32, 33, 64, 250):
                        for left_first in (False, True):
                            write(right, first, second)
                            write(ammo, reserve)
                            for clip in ((left, right) if left_first else (right, left)):
                                before_clip, before_ammo = integer(clip), integer(ammo)
                                arguments = (32, clip, 1)
                                write(stack, stop, *arguments) if windows else write(stack, stop, weapon, *arguments)
                                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                                machine.reg_write(x86_const.UC_X86_REG_ECX, weapon)
                                machine.emu_start(0x102aab40 if windows else 0x56006a, stop, count=200)
                                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                                transferred = min(32 - before_clip, before_ammo)
                                self.assertEqual((integer(clip), integer(ammo)),
                                                 (before_clip + transferred, before_ammo - transferred))
                            self.assertEqual(integer(right) + integer(left) + integer(ammo), first + second + reserve)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_uzi_duplicate_before_extraction(self):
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
            incoming, existing, stack = 0x20001000, 0x20002000, 0x20008000
            clip_offset = 0x1f4 if windows else 0x200
            default_offset = 0x220 if windows else 0x22c
            stop = 0x10273ded if windows else 0x5539af

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "i" * len(values), *values))

            def integer(address):
                return struct.unpack("<i", machine.mem_read(address, 4))[0]

            write(incoming + (0x1b4 if windows else 0x1c4), 17)
            for right in (-1, 0, 1, 16, 31, 32):
                for left in (-1, 0, 1, 16, 31, 32):
                    for default_ammo in (0, 32):
                        write(incoming + clip_offset, right, left)
                        write(incoming + default_offset, default_ammo)
                        write(existing + clip_offset, 7, 77)
                        write(stack, 0x2000f000, existing) if windows else write(stack, 0x2000f000, incoming, existing)
                        machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                        machine.reg_write(x86_const.UC_X86_REG_ECX, incoming)
                        machine.emu_start(0x10273d70 if windows else 0x55394e, stop, count=200)
                        self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
                        total = max(right, 0) + max(left, 0)
                        loaded = min(total, 32) if total else 32
                        self.assertEqual(integer(existing + clip_offset + 4), loaded)
                        self.assertEqual(integer(existing + clip_offset), 7)
                        self.assertEqual(integer(incoming + default_offset), default_ammo + max(total - 32, 0))
                        self.assertEqual((integer(incoming + clip_offset), integer(incoming + clip_offset + 4)),
                                         (right, left))
