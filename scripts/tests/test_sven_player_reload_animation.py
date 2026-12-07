import re
import json
import hashlib
import importlib.util
import struct
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class PlayerReloadAnimation(unittest.TestCase):
    def test_pinned_reload_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["player_reload_contract"]
        self.assertEqual(contract["player_anim_id"], 6)
        self.assertEqual(contract["activity"], 32)
        self.assertEqual(contract["windows_prefixes"], ["crouch_reload_", "ref_reload_"])
        self.assertEqual(contract["windows_prefixes"], contract["linux_prefixes"])
        self.assertEqual(contract["preserved_activities"], [6, 7, 8, 36, 50])

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_animation_dispatch_reload_retention_and_existing_attack(self):
        header = (SOURCE / "dlls/player.h").read_text()
        enumeration = re.search(r"typedef enum\s*\{[^}]*\}\s*PLAYER_ANIM;", header).group()
        actual = function((SOURCE / "dlls/player.cpp").read_text(), "void CBasePlayer::SetAnimation(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_player_reload_animation.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_PLAYER_ANIM", enumeration).replace("ACTUAL_METHOD", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "dlls"),
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         (ROOT / "steam-refs/sven/server.dll").is_file(),
                         "Optional pinned original and Unicorn required")
    def test_native_reload_and_unfinished_walk_with_stubbed_model_calls(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        path = ROOT / "steam-refs/sven/server.dll"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES["server.dll"])
        reference = module.Image(path)
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        machine.mem_map(0x10000000, 0x1000000)
        for address, raw, size in reference.regions:
            if size:
                machine.mem_write(address, reference.data[raw:raw + size])
        machine.mem_map(0x20000000, 0x20000)
        player, variables, weapon, edict, table = 0x20000000, 0x20002000, 0x20003000, 0x20004000, 0x20005000
        alive, stop, stack = 0x20006000, 0x20006020, 0x2001f000

        def integer(address, value):
            machine.mem_write(address, struct.pack("<I", value))

        def read_integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        def string(address, limit=64):
            return bytes(machine.mem_read(address, limit)).split(b"\0", 1)[0]

        integer(player, table)
        integer(player + 4, variables)
        integer(player + 0x900, edict)
        integer(player + 0x904, 9)
        integer(edict + 4, 9)
        integer(edict + 0x7c, weapon)
        integer(weapon + 0x1b4, 27)
        integer(table + 0xc0, alive)
        machine.mem_write(alive, b"\xb0\x01\xc3")
        machine.mem_write(0x100d8920, b"\xc3")
        machine.mem_write(0x100d8990, b"\xc3")
        machine.mem_write(0x100e2260, b"\xc2\x04\x00")
        machine.mem_write(0x100e2160, b"\xc2\x04\x00")
        machine.mem_write(0x100e22d0, b"\xc3")
        machine.mem_write(0x1038edf9, b"\xc3")
        captured = []

        def boundary(instance, address, size, data):
            pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
            if address in (0x100d8920, 0x100d8990):
                destination, source, limit = struct.unpack("<III", instance.mem_read(pointer + 4, 12))
                prefix = string(destination) if address == 0x100d8990 else b""
                value = (prefix + string(source))[:limit - 1]
                instance.mem_write(destination, value + b"\0")
                instance.reg_write(x86_const.UC_X86_REG_EAX, destination)
            elif address == 0x100e2260:
                label = string(read_integer(pointer + 4)).decode()
                captured.append(label)
                instance.reg_write(x86_const.UC_X86_REG_EAX, 11 if label.startswith("crouch_") else 10)
            elif address == 0x100e2160:
                instance.reg_write(x86_const.UC_X86_REG_EAX, 100 + read_integer(pointer + 4))
            elif address == 0x100e22d0:
                instance.mem_write(player + 0x164, b"\0")

        for address in (0x100d8920, 0x100d8990, 0x100e2260, 0x100e2160, 0x100e22d0):
            machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)

        def animate(command):
            integer(stack, stop)
            integer(stack + 4, command)
            integer(stack + 8, 0)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.reg_write(x86_const.UC_X86_REG_ECX, player)
            machine.reg_write(x86_const.UC_X86_REG_FPCW, 0x37f)
            machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
            machine.emu_start(0x101fe470, stop, count=10000)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

        for duck in (False, True):
            for extension in ("onehanded", "mp5"):
                integer(player + 0x26c, 3)
                integer(variables + 0x1a4, 512 | (16384 if duck else 0))
                integer(variables + 0x19c, 1)
                integer(variables + 0x118, 2)
                machine.mem_write(player + 0xcfd, extension.encode() + b"\0")
                captured.clear()
                animate(6)
                expected = ("crouch_reload_" if duck else "ref_reload_") + extension
                self.assertEqual(captured, [expected])
                self.assertEqual(read_integer(player + 0x26c), 32)
                self.assertEqual(read_integer(variables + 0x128), 11 if duck else 10)
                self.assertEqual(read_integer(variables + 0x130), 0)
                self.assertEqual(read_integer(variables + 0x118), 34)
                machine.mem_write(variables + 0x130, struct.pack("<f", 127))
                captured.clear()
                animate(1)
                self.assertEqual(captured, [])
                self.assertEqual(read_integer(player + 0x26c), 32)
                self.assertEqual(struct.unpack("<f", machine.mem_read(variables + 0x130, 4))[0], 127)
