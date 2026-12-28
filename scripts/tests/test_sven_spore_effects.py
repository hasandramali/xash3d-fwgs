import hashlib
import importlib.util
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class SporeEffects(unittest.TestCase):
    def test_only_server_messages_drive_spore_effects(self):
        entity = (SOURCE / "cl_dll/entity.cpp").read_text()
        self.assertNotIn("SporeFx", entity)
        self.assertNotIn('"spore.mdl"', entity)
        self.assertIn("SvenEffects_CreateEntities();", entity)
        effects = (SOURCE / "cl_dll/sven_effects.cpp").read_text()
        self.assertIn('pfnHookUserMsg( "SporeTrail", SporeTrail )', effects)
        self.assertIn("sporeTrails.clear();", function(effects, "void SvenEffects_Reset("))
        self.assertIn("NextSporeToken()", function(effects, "void SvenEffects_VidInit("))

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_spore_callbacks_and_alien_gibs(self):
        effects = (SOURCE / "cl_dll/sven_effects.cpp").read_text()
        actual = effects[effects.index("struct SporeTrailState"):effects.index("struct ShockPrimedState")]
        for signature in ("static int NextSporeToken(", "static bool ViolenceEnabled(",
                          "static int EffectModel(", "static cl_entity_t *SporeEntity(",
                          "static void SporeGlow(", "static void SporeBurst(",
                          "static int SporeTrail(", "void SvenEffects_CreateEntities(",
                          "static int Gib("):
            actual += function(effects, signature) + "\n"
        actual += function((SOURCE / "cl_dll/entity.cpp").read_text(),
                           "int DLLEXPORT HUD_AddEntity( int type, struct cl_entity_s *ent, const char *modelname )\n{") + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_spore_effects.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            translation = folder / "effects.cpp"
            translation.write_text(fixture.replace("ACTUAL_EFFECTS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(translation), "-o", str(folder / "effects")], check=True)
            subprocess.run([str(folder / "effects")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         (ROOT / "steam-refs/sven/client.dll").is_file(),
                         "Optional pinned original client and Unicorn required")
    def test_native_spore_burst_sprite_and_render_contract(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        path = ROOT / "steam-refs/sven/client.dll"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "f40e74b7a703d193188d628066660ff0ac4be2b09613ae4b7f8d2c671991e7d6")
        image = module.Image(path)
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        machine.mem_map(0x10000000, 0x1000000)
        for address, raw, size in image.regions:
            if size:
                machine.mem_write(address, image.data[raw:raw + size])
        machine.mem_map(0x20000000, 0x20000)
        effect, table, api, entity, temp, stack, stop = (
            0x20001000, 0x20003000, 0x20005000, 0x20006000,
            0x20008000, 0x2001d000, 0x2001f000)
        destructor, random, spray, sprite = (0x20009000, 0x20009010, 0x20009020, 0x20009030)

        def write(address, *values):
            machine.mem_write(address, struct.pack("<" + "I" * len(values), *values))

        def integer(address):
            return struct.unpack("<I", machine.mem_read(address, 4))[0]

        calls = []
        selected = 0

        def callback(instance, address, size, data):
            current = instance.reg_read(x86_const.UC_X86_REG_ESP)
            result = 0
            if address == 0x10017390:
                result = entity
            elif address == random:
                self.assertEqual((integer(current + 4), integer(current + 8)), (0, 1))
                result = selected
            elif address == spray:
                arguments = struct.unpack("<6I", instance.mem_read(current + 4, 24))
                self.assertEqual(arguments[2:], (21, 100, 150, 200))
                direction = struct.unpack("<3f", instance.mem_read(arguments[1], 12))
                calls.append(("spray", direction[2]))
            elif address == sprite:
                arguments = struct.unpack("<9I", instance.mem_read(current + 4, 36))
                self.assertEqual(arguments[3:6], (22 + selected, 5, 14))
                self.assertEqual(arguments[8], 0x100)
                for index, value in ((2, 3.0), (6, 255.0), (7, 1.0)):
                    self.assertEqual(struct.unpack("<f", struct.pack("<I", arguments[index]))[0], value)
                calls.append(("burst", arguments[3]))
                result = temp
            instance.reg_write(x86_const.UC_X86_REG_EAX, result)
            instance.reg_write(x86_const.UC_X86_REG_EIP, integer(current))
            instance.reg_write(x86_const.UC_X86_REG_ESP, current + 4)

        for address in (destructor, random, spray, sprite, 0x10017390):
            machine.hook_add(unicorn.UC_HOOK_CODE, callback, begin=address, end=address)
        write(effect, table)
        write(table + 8, destructor)
        write(effect + 0x68, 17)
        machine.mem_write(effect + 0x6c, struct.pack("<3h", 21, 22, 23))
        write(0x101f8ae4, api)
        write(0x101f8aa8, random)
        write(api + 0x9c, spray)
        write(api + 0xc8, sprite)
        for selected in (0, 1):
            calls.clear()
            write(stack, stop, 1)
            machine.reg_write(x86_const.UC_X86_REG_ECX, effect)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(0x100127e0, stop, count=1000)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(calls, [("spray", 1.0), ("burst", 22 + selected), ("spray", -1.0)])
            self.assertEqual(bytes(machine.mem_read(temp + 0x344, 3)), bytes((200, 190, 95)))


if __name__ == "__main__":
    unittest.main()
