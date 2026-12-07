import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, SNAPSHOT, function


class PistolBulletDamage(unittest.TestCase):
    def test_pinned_maximum_health_field(self):
        contract = json.loads(SNAPSHOT.read_text())["pistol_damage_contract"]
        self.assertEqual(contract["maximum_health_field"], "m_iMaxHealth")
        self.assertEqual(contract["windows_maximum_health_offset"], 0x474)
        self.assertEqual(contract["native_pistol_bullet_ids"], [5, 6])
        self.assertTrue(contract["positive_override_only"])

    def test_light_ammo_skill_sources(self):
        contract = json.loads(SNAPSHOT.read_text())["pistol_damage_contract"]
        self.assertEqual(contract["native_light_bullet_ids"], [1, 2])
        for binary in ("server.dll", "server.so"):
            self.assertEqual(contract["light_bullet_skill_cvars"][binary],
                             ["sk_plr_9mm_bullet", "sk_plr_9mmAR_bullet"])

    def test_buckshot_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["pistol_damage_contract"]
        self.assertEqual(contract["native_buckshot_bullet_id"], 7)
        self.assertEqual(contract["buckshot_extra_damage_flag"], 1 << 26)
        for binary in ("server.dll", "server.so"):
            self.assertEqual(contract["buckshot_skill_cvars"][binary], "sk_plr_buckshot")

    def test_player_impact_contract(self):
        contract = json.loads(SNAPSHOT.read_text())["player_bullet_impact_contract"]
        self.assertTrue(contract["null_hit_world_lookup"])
        self.assertEqual(contract["entrypoints"]["server.dll"]["explicit_trace_call"], "0x1011ed09")
        self.assertEqual(contract["entrypoints"]["server.so"]["explicit_sound_call"], "0x00327d12")

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_bullet_dispatch_and_health_snapshot(self):
        combat = (SOURCE / "dlls/combat.cpp").read_text()
        monsters = (SOURCE / "dlls/monsters.cpp").read_text()
        actual = function(monsters, "void CBaseMonster::CaptureMaxHealth(") + "\n"
        actual += combat[combat.index("static const int SVEN_BUCKSHOT_DAMAGE_FLAG"):].split("\n", 1)[0] + "\n"
        actual += function(combat, "static int SvenBulletDamageType(") + "\n"
        actual += function(combat, "static bool SvenBulletHitValid(") + "\n"
        actual += function(combat, "Vector CBaseEntity::FireBulletsPlayer(")
        actual = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(") + "\n" + actual
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set("):
            handles += function(base, signature) + "\n"
        self.assertIn("CaptureMaxHealth();", function(monsters, "void CBaseMonster::MonsterInit("))
        self.assertNotIn("CaptureMaxHealth();", function(monsters, "void CBaseMonster::MonsterInitDead("))
        self.assertIn("CaptureMaxHealth();", function((SOURCE / "dlls/player.cpp").read_text(), "void CBasePlayer::Spawn("))
        self.assertIn("DEFINE_FIELD( CBaseMonster, m_iMaxHealth, FIELD_INTEGER )", monsters)
        fixture = (ROOT / "scripts/tests/fixtures/sven_pistol_bullet_damage.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles).replace("ACTUAL_METHODS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_light_and_pistol_override_damage_flags_on_both_binaries(self):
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
            start = 0x10000000 if windows else 0x10000
            machine.mem_map(start, 0x1000000)
            for address, raw, size in image.regions:
                if size and address >= start:
                    machine.mem_write(address, image.data[raw:raw + size])
            machine.mem_map(0x20000000, 0x10000)
            target, table, stack = 0x20000000, 0x20001000, 0x20008000
            category, pointer = 0x20002000, 0x20002010

            def integer(address, value):
                machine.mem_write(address, struct.pack("<I", value))

            integer(target, table)
            integer(table + 0xd8, category)
            integer(table + 0x70, pointer)
            machine.mem_write(category, b"\xc3")
            machine.mem_write(pointer, b"\xc3")

            def boundary(instance, address, size, data):
                instance.reg_write(x86_const.UC_X86_REG_EAX, monster if address == category else target)

            for address in (category, pointer):
                machine.hook_add(unicorn.UC_HOOK_CODE, boundary, begin=address, end=address)
            for maximum in (25, 100, 250):
                integer(target + (0x474 if windows else 0x488), maximum)
                for bullet in (1, 2, 3, 4, 5, 6, 7):
                    for damage in (1, 16, 17, maximum - 1, maximum, maximum + 1):
                        for monster in (0, 1):
                            machine.reg_write(x86_const.UC_X86_REG_ESI, target)
                            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
                            machine.reg_write(x86_const.UC_X86_REG_EBP, stack)
                            integer(stack + (0x3c if windows else 0x140), damage)
                            integer(stack + (0x34 if windows else 0x138), bullet)
                            if not windows:
                                integer(stack + 0x38, 0xb14000)
                            machine.emu_start(0x1011ec3d if windows else 0x327b7a,
                                              0x1011ecc9 if windows else 0x327c04, count=200)
                            flags = machine.reg_read(x86_const.UC_X86_REG_EBX if windows else x86_const.UC_X86_REG_ECX)
                            self.assertEqual(flags, ((1 << 24) if bullet == 4 else 2) | (8192 if monster and damage >= maximum else 4096) |
                                             ((1 << 26) if bullet in (3, 4, 7) else 0))

            trace, attacker = 0x20003000, 0x20004000
            integer(table + 0x50, trace)
            for bullet, amount in ((1, 8.5), (2, 23.75), (3, 25.5), (4, 100.5), (7, 13.25),
                                   (9, 0), (9, 1), (9, 17), (9, 100), (9, 10000)):
                if bullet != 9:
                    value_address = ({1: 0x104e3944, 2: 0x104e396c, 3: 0x104e3b38, 4: 0x104e3930, 7: 0x104e3994} if windows else
                                     {1: 0xb1843c, 2: 0xb18414, 3: 0xb18248, 4: 0xb18450, 7: 0xb183ec})[bullet]
                    machine.mem_write(value_address, struct.pack("<f", amount))
                machine.reg_write(x86_const.UC_X86_REG_ESI, target)
                machine.reg_write(x86_const.UC_X86_REG_EBP, stack)
                machine.reg_write(x86_const.UC_X86_REG_ESP, stack - 0x400 if windows else stack)
                machine.reg_write(x86_const.UC_X86_REG_EAX, bullet)
                machine.reg_write(x86_const.UC_X86_REG_EBX, attacker)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                if not windows:
                    integer(stack + 0x38, 0xb14000)
                    integer(stack + 0x138, bullet)
                    integer(stack + 0x144, attacker)
                if bullet == 9:
                    integer(stack + (0x34 if windows else 0x138), bullet)
                    integer(stack + (0x3c if windows else 0x140), amount)
                entry = (0x1011ec3d if windows else 0x327b7a) if bullet == 9 else (0x1011edae if windows else 0x327e94)
                machine.emu_start(entry, trace, count=200)
                self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), trace)
                pointer = machine.reg_read(x86_const.UC_X86_REG_ESP)
                self.assertEqual(struct.unpack("<f", machine.mem_read(pointer + (8 if windows else 12), 4))[0], amount)
                self.assertEqual(struct.unpack("<I", machine.mem_read(pointer + (28 if windows else 24), 4))[0],
                                 ((1 << 24) if bullet == 4 else 2) | ((1 << 26) if bullet == 7 else 0))
