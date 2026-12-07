from pathlib import Path
import hashlib
import importlib.util
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class UziFoundations(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_ammo_pickup(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        source = (SOURCE / "dlls/sven_uzi_ammo.cpp").read_text()
        fixture = (ROOT / "scripts/tests/fixtures/sven_uzi_ammo.cpp").read_text()
        fixture = fixture.replace("ACTUAL_HANDLES", handles)
        fixture = fixture.replace("ACTUAL_VALIDATION", function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity("))
        fixture = fixture.replace("ACTUAL_AMMO", source[source.index("class CSvenUziAmmo :"):])
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    def test_registration(self):
        self.assertIn('UTIL_PrecacheOther( "ammo_uziclip" )', (SOURCE / "dlls/weapons.cpp").read_text())
        self.assertIn("sven_uzi_ammo.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        self.assertRegex((SOURCE / "dlls/weapons.h").read_text(), r"#define\s+_9MM_MAX_CARRY\s+250\b")

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_ammo_factory_and_uzi_metadata_writer(self):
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
            variables, edict, item, globals_address, info = 0x20001000, 0x20002000, 0x20003000, 0x20004000, 0x20005000
            owner, stack, stop, allocator = 0x20006000, 0x2000c000, 0x2000f000, 0x2000a000

            def write(address, *values):
                machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

            def integer(address):
                return struct.unpack("<I", machine.mem_read(address, 4))[0]

            def call(address, arguments, this=item, cdecl=False):
                write(stack, stop, *arguments) if windows or cdecl else write(stack, stop, this, *arguments)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ECX, this)
                machine.emu_start(address, stop, count=1000)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)

            write(variables + 0x208, edict)
            write(0x104f9dcc if windows else 0xb27f7c, allocator)
            machine.mem_write(allocator, b"\xb8" + struct.pack("<I", item) + b"\xc3")
            machine.mem_write(0x100f9d60 if windows else 0x2feabc, b"\xc3")
            if windows:
                machine.mem_write(0x103911b0, b"\xc3")
                write(0x1044c718 + 0x158, allocator + 256)
                machine.mem_write(allocator + 256, b"\xc3")
            else:
                machine.mem_write(0x55beb4, b"\xc3")
            call(0x1029b1e0 if windows else 0x553ffc, (variables,), cdecl=True)
            self.assertEqual(integer(item + (0x1a4 if windows else 0x1b4)), 32)
            self.assertEqual(image.text(integer(item + (0x1a8 if windows else 0x1b8))), "9mm")
            self.assertEqual(integer(item + (0x1ac if windows else 0x1bc)), 250)
            call(0x102a21d0 if windows else 0x553dcc, ())
            self.assertEqual(image.text(machine.reg_read(x86_const.UC_X86_REG_EAX)), "models/w_uzi_clip.mdl")
            write(owner, 0x20007000)
            write(0x20007000 + 0x98, allocator + 512)
            sound_address = 0x1023ede0 if windows else 0x4eb726
            machine.mem_write(sound_address, b"\xc3")
            grants, sounds = [], []

            def capture_grant(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                arguments = pointer + (4 if windows else 8)
                grants.append((integer(arguments), image.text(integer(arguments + 4)), integer(arguments + 8)))

            def capture_sound(instance, address, size, data):
                pointer = instance.reg_read(x86_const.UC_X86_REG_ESP)
                sounds.append((integer(pointer + 4), integer(pointer + 8), image.text(integer(pointer + 12))))

            machine.hook_add(unicorn.UC_HOOK_CODE, capture_grant, begin=allocator + 512, end=allocator + 512)
            machine.hook_add(unicorn.UC_HOOK_CODE, capture_sound, begin=sound_address, end=sound_address)
            for result in (1, -1):
                machine.mem_write(allocator + 512, b"\xb8" + struct.pack("<I", result & 0xffffffff) +
                                  (b"\xc2\x14\x00" if windows else b"\xc3"))
                machine.ctl_remove_cache(allocator + 512, allocator + 520)
                call(0x10137df0 if windows else 0x333ff4, (owner,))
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EAX) & 255, int(result != -1))
            self.assertEqual(grants, [(32, "9mm", 250), (32, "9mm", 250)])
            self.assertEqual(sounds, [(edict, 3, "items/9mmclip1.wav")])
            for entry in ((0x1029b1c0, 0x1029b1d0) if windows else (0x553da4, 0x553d9e)):
                self.assertEqual(image.read(entry, 1), b"\xe9")
                self.assertEqual(entry + 5 + struct.unpack("<i", image.read(entry + 1, 4))[0],
                                 0x102a0ba0 if windows else 0x553edc)
            write(item + 4, variables)
            write(variables, 0x1044c6fc if windows else 0x902078)
            write(0x104f9ccc if windows else 0xb27e60, globals_address)
            for dual in (False, True):
                machine.mem_write(item + (0x210 if windows else 0x21c), bytes([int(dual)]))
                call(0x10273c60 if windows else 0x551d70, (info,))
                result = struct.unpack("<15I", machine.mem_read(info, 60))
                self.assertEqual([result[index] for index in (0, 1, 3, 5, 7, 9, 11, 12, 13, 14)],
                                 [1, 3, 250, 32, 0xffffffff, 0xffffffff, 32, 17, 32, 20 if dual else 15])
                self.assertEqual(image.text(result[2]), "9mm")
                self.assertEqual(image.text(result[4]), "ammo_uziclip")
            write(item + (0x1a4 if windows else 0x1b4), edict, 9)
            write(edict + 4, 9)
            write(edict + 0x7c, owner)
            write(item + (0x1ec if windows else 0x1f8), 1)
            write(owner + (0x918 if windows else 0x924) + 4, 123)
            for dual in (False, True):
                for clip in (0, 1, 31, 32):
                    machine.mem_write(item + (0x210 if windows else 0x21c), bytes([int(dual)]))
                    write(item + (0x1f8 if windows else 0x204), clip)
                    call(0x10274db0 if windows else 0x551e1e, (info,))
                    self.assertEqual([integer(info + offset) for offset in (0x38, 0x3c, 0x40, 0x44)],
                                     [1, 123, int(dual), clip])
