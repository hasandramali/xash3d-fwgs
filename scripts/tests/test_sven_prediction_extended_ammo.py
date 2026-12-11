import hashlib
import importlib.util
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ExtendedPredictionAmmo(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_client_reload_accepts_extended_ammo_without_changing_server_slots(self):
        source = (SOURCE / "cl_dll/hl/hl_weapons.cpp").read_text()
        methods = function(source, "static bool SvenValidAmmo(")
        methods += "\n" + function(source, "BOOL CBasePlayerWeapon::DefaultReload(")
        methods += "\n" + function((SOURCE / "dlls/glock.cpp").read_text(), "void CGlock::Reload(")
        start = source.index("\t\tconst float primaryType = from->client.vuser4[0];")
        end = source.index("\n\n\t\tif( g_bSvenLocalWeapons )", start)
        methods += "\nvoid DecodeLegacy(CBasePlayerWeapon *pCurrent, Frame *from){\n" + source[start:end] + "\n}\n"
        fixture = r'''
#include <cassert>
#include <limits>
#include "cdll_dll.h"
#define BOOL int
#define TRUE 1
#define FALSE 0
#define Q_min(first,second) ((first)<(second)?(first):(second))
enum {GLOCK_MAX_CLIP=17,GLOCK_RELOAD=5,GLOCK_RELOAD_NOT_EMPTY=6};
static_assert(MAX_AMMO_SLOTS==256,"Client prediction must cover AmmoX byte indices");
struct ItemInfo {int iMaxClip=0;};
struct CBasePlayer {int m_rgAmmo[MAX_AMMO_SLOTS]={};unsigned canary=0x12345678,random_seed=17;float m_flNextAttack=0;};
struct CBasePlayerWeapon {
    CBasePlayer *m_pPlayer;
    int m_iId=2,m_iClip=16,m_iPrimaryAmmoType=0,m_iSecondaryAmmoType=0,m_fInReload=0,animation=-1;
    float m_flTimeWeaponIdle=0;
    static ItemInfo ItemInfoArray[MAX_WEAPONS];
    BOOL DefaultReload(int,int,float,int=0);
    BOOL UseDecrement(){return TRUE;}
    void SendWeaponAnim(int value,int,int){animation=value;}
};
ItemInfo CBasePlayerWeapon::ItemInfoArray[MAX_WEAPONS];
struct CGlock:CBasePlayerWeapon {void Reload();};
float UTIL_WeaponTimeBase(){return 0;}
float UTIL_SharedRandomFloat(unsigned,float,float){return 12;}
struct Frame {struct {float vuser3[3]={},vuser4[3]={};} client;};
CBasePlayer player;
ACTUAL_METHODS
int main(){
    for(int index:{0,31,32,38,39,42,43,127,254,255}){
        CBasePlayer owner;CGlock weapon;weapon.m_pPlayer=&owner;
        weapon.m_iPrimaryAmmoType=index;owner.m_rgAmmo[index]=85;
        assert(SvenValidAmmo(index));weapon.Reload();
        assert(weapon.animation==6&&weapon.m_fInReload&&owner.m_flNextAttack==1.5f);
        assert(owner.m_rgAmmo[index]==85&&owner.canary==0x12345678);
    }
    for(int index:{-1,256,65536}){
        CBasePlayer owner;CGlock weapon;weapon.m_pPlayer=&owner;weapon.m_iPrimaryAmmoType=index;
        assert(!SvenValidAmmo(index));assert(!weapon.DefaultReload(17,6,1.5f));assert(weapon.animation==-1);
    }
    for(float index:{-1.0f,256.0f,1e30f,std::numeric_limits<float>::quiet_NaN()}){
        CGlock weapon;Frame from;from.client.vuser3[2]=from.client.vuser4[0]=index;
        DecodeLegacy(&weapon,&from);
        assert(weapon.m_iPrimaryAmmoType==-1&&weapon.m_iSecondaryAmmoType==-1);
    }
    CGlock weapon;Frame from;from.client.vuser4[0]=38;from.client.vuser3[2]=43;
    from.client.vuser4[1]=85;from.client.vuser4[2]=10;
    DecodeLegacy(&weapon,&from);assert(player.m_rgAmmo[38]==85&&player.m_rgAmmo[43]==10);
}
'''.replace("ACTUAL_METHODS", methods).replace('#include <cassert>', '#include <cassert>\n#include <initializer_list>')
        self.compile_run(fixture, ["-DCLIENT_DLL=1", "-I", str(SOURCE / "dlls")])
        self.compile_run('#include "cdll_dll.h"\nstatic_assert(MAX_AMMO_SLOTS==32,"Server layout unchanged");\nint main(){}',
                         ["-I", str(SOURCE / "dlls")])
        self.compile_run('#include "cdll_dll.h"\nstatic_assert(MAX_AMMO_SLOTS==32,"Server layout unchanged");\nint main(){}',
                         ["-DCLIENT_DLL=0", "-I", str(SOURCE / "dlls")])

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_actual_m16_empty_loaded_and_last_grenade_transitions(self):
        source = (SOURCE / "cl_dll/hl/sven_weapons.cpp").read_text()
        start = source.index("class CSvenM16 :")
        actual = source[start:source.index("\nclass CSvenUzi", start)]
        fixture = (ROOT / "scripts/tests/fixtures/sven_client_m16.cpp").read_text()
        self.compile_run(fixture.replace("ACTUAL_M16", actual), ["-I", str(SOURCE / "common")])

    def compile_run(self, source, flags):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(source)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", *flags, str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(importlib.util.find_spec("unicorn") and
                         (ROOT / "steam-refs/sven/client.so").is_file(),
                         "Optional pinned client.so and Unicorn required")
    def test_original_m16_decode_accepts_extended_ammo_indices(self):
        import sys
        import unicorn
        from unicorn import x86_const

        sys.path.insert(0, str(ROOT / "scripts"))
        from sven_server_inventory import Image
        path = ROOT / "steam-refs/sven/client.so"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "50580344e1c59b3c77e8e4e52ed9f185fcec7da2da936873ec122f12c735a022")
        image = Image(path)
        self.assertEqual(image.read(0x14f433,10),b"\xc7\x86\x20\x02\x00\x00\x08\x00\x00\x00")
        self.assertEqual(image.read(0x14f44d,10),b"\xc7\x86\x04\x02\x00\x00\x00\x00\x00\x00")
        machine = unicorn.Uc(unicorn.UC_ARCH_X86, unicorn.UC_MODE_32)
        machine.mem_map(0x10000, 0x1000000)
        for address, offset, length in image.regions:
            if address >= 0x10000 and length:
                machine.mem_write(address, image.data[offset:offset+length])
        machine.mem_map(0x20000000, 0x20000)
        weapon, owner, edict, data, variables = 0x20001000, 0x20003000, 0x20005000, 0x20006000, 0x20007000
        stack, stop = 0x2001e000, 0x2001f000

        def write(address, *values):
            machine.mem_write(address, struct.pack("<"+"I"*len(values), *values))

        write(weapon+4, variables)
        write(weapon+0x1b4, edict, 9)
        write(edict, 0, 9)
        write(edict+0x7c, owner)
        for index in (0,31,32,38,39,42,43,127,254,255):
            write(data+0x38, index, 85, 7)
            machine.mem_write(data+0x48, struct.pack("<ff", 8, 3))
            write(stack, stop, weapon, data)
            machine.reg_write(x86_const.UC_X86_REG_ESP, stack)
            machine.emu_start(0x14f33c, stop, count=200)
            self.assertEqual(machine.reg_read(x86_const.UC_X86_REG_EIP), stop)
            self.assertEqual(struct.unpack("<I",machine.mem_read(owner+0x924+index*4,4))[0],85)
            self.assertEqual(struct.unpack("<I",machine.mem_read(weapon+0x1f8,4))[0],index)
            self.assertEqual(struct.unpack("<I",machine.mem_read(weapon+0x23c,4))[0],7)
            self.assertEqual(struct.unpack("<I",machine.mem_read(weapon+0x220,4))[0],8)
