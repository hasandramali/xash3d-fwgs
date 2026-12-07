import hashlib
import importlib.util
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class PythonDamage(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_save_restore_field_and_failure_propagation(self):
        source = (SOURCE / "dlls/python.cpp").read_text()
        start = source.index("TYPEDESCRIPTION CPython::m_SaveData[]")
        actual = source[start:source.index("\n};", start) + 3] + "\n"
        actual += function(source, "int CPython::Save(") + "\n"
        actual += function(source, "int CPython::Restore(")
        fixture = r'''
#include <cassert>
#include <cstddef>
#include <cstring>
enum {FIELD_FLOAT=1};
struct TYPEDESCRIPTION {size_t offset;int type;};
#define DEFINE_FIELD(type,field,kind) {offsetof(type,field),kind}
#define ARRAYSIZE(array) (sizeof(array)/sizeof(array[0]))
struct CSave {
    bool success=true;int calls=0;float value=0;
    int WriteFields(const char *name,void *object,TYPEDESCRIPTION *fields,size_t count) {
        assert(!std::strcmp(name,"CPython") && count==1 && fields[0].type==FIELD_FLOAT);
        ++calls;
        if(!success)return 0;
        std::memcpy(&value,(char *)object+fields[0].offset,sizeof(value));return 1;
    }
};
struct CRestore {
    bool success=true;int calls=0;float value=0;
    int ReadFields(const char *name,void *object,TYPEDESCRIPTION *fields,size_t count) {
        assert(!std::strcmp(name,"CPython") && count==1 && fields[0].type==FIELD_FLOAT);
        ++calls;
        if(!success)return 0;
        std::memcpy((char *)object+fields[0].offset,&value,sizeof(value));return 1;
    }
};
struct CBasePlayerWeapon {
    bool baseSave=true,baseRestore=true;
    int Save(CSave &) {return baseSave;}
    int Restore(CRestore &) {return baseRestore;}
};
struct CPython : CBasePlayerWeapon {
    float m_flDamageOverride=0;
    static TYPEDESCRIPTION m_SaveData[];
    int Save(CSave &);int Restore(CRestore &);
};
ACTUAL_METHODS
int main() {
    CPython weapon;CSave save;CRestore restore;
    weapon.m_flDamageOverride=37.75f;
    assert(weapon.Save(save) && save.value==37.75f && save.calls==1);
    restore.value=save.value;weapon.m_flDamageOverride=0;
    assert(weapon.Restore(restore) && weapon.m_flDamageOverride==37.75f && restore.calls==1);
    weapon.baseSave=false;weapon.baseRestore=false;
    assert(!weapon.Save(save) && save.calls==1);
    assert(!weapon.Restore(restore) && restore.calls==1);
    weapon.baseSave=weapon.baseRestore=true;save.success=restore.success=false;
    assert(!weapon.Save(save) && save.calls==2);
    assert(!weapon.Restore(restore) && restore.calls==2 && weapon.m_flDamageOverride==37.75f);
    restore.success=true;restore.value=0;
    assert(weapon.Restore(restore) && weapon.m_flDamageOverride==0);
}
'''.replace("ACTUAL_METHODS", actual)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-Wno-invalid-offsetof",
                            "-fsanitize=address,undefined", "-fno-sanitize-recover=all",
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         all((ROOT / "steam-refs/sven" / name).is_file() for name in ("server.dll", "server.so")),
                         "Optional pinned originals and Unicorn required")
    def test_native_spawn_capture_and_attack_conversion_fragments(self):
        import unicorn
        from unicorn import x86_const

        spec = importlib.util.spec_from_file_location("inventory", ROOT / "scripts/sven_server_inventory.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        for binary, capture, capture_end, convert, convert_end, field, variables_register in (
                ("server.dll", 0x1022816c, 0x10228178, 0x102285ff, 0x10228607, 0x20c, x86_const.UC_X86_REG_EAX),
                ("server.so", 0x4b4e40, 0x4b4e50, 0x4b555a, 0x4b5562, 0x218, x86_const.UC_X86_REG_EDX)):
            path = ROOT / "steam-refs/sven" / binary
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), module.REFERENCE_HASHES[binary])
            image = module.Image(path)
            machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
            start = 0x10000000 if binary.endswith("dll") else 0x10000
            machine.mem_map(start, 0x1000000)
            for address, raw, size in image.regions:
                if size and address >= start:
                    machine.mem_write(address, image.data[raw:raw + size])
            machine.mem_map(0x20000000, 0x10000)
            weapon, variables = 0x20000000, 0x20001000
            for value in (0.0, 0.5, 1.0, 1.99, 37.75, 2147483520.0, -7.75):
                encoded = struct.pack("<f", value)
                machine.mem_write(variables + 0x1e0, encoded)
                machine.reg_write(x86_const.UC_X86_REG_ESI, weapon)
                machine.reg_write(variables_register, variables)
                machine.reg_write(x86_const.UC_X86_REG_MXCSR, 0x1f80)
                machine.emu_start(capture, capture_end, count=10)
                self.assertEqual(bytes(machine.mem_read(weapon + field, 4)), encoded)
                machine.mem_write(variables + 0x1e0, struct.pack("<f", 999))
                machine.emu_start(convert, convert_end, count=10)
                result = machine.reg_read(x86_const.UC_X86_REG_EAX)
                self.assertEqual(struct.unpack("<i", struct.pack("<I", result))[0], int(struct.unpack("<f", encoded)[0]))
