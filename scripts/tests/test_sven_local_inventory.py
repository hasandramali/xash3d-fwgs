from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class LocalInventory(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_predicted_inventory_keeps_colliding_custom_weapons_selectable(self):
        header = (SOURCE / "cl_dll/ammohistory.h").read_text()
        resource = header[header.index("#define MAX_WEAPON_POSITIONS"):header.index("\nstruct WEAPON;", header.index("class WeaponsResource"))]
        ammo = (SOURCE / "cl_dll/ammo.cpp").read_text()
        slots = ammo[ammo.index("typedef struct { const char *name; int row; }"):ammo.index("\n// The ammo types", ammo.index("static bool GetStockWeaponSlot"))]
        methods = function(ammo, 'extern "C" void DLLEXPORT HUD_SvenWeaponData(')
        methods += "\n" + function(ammo, "int WeaponsResource::HasAmmo(")
        methods += "\n" + function(ammo, "int WeaponsResource::CountAmmo(")
        methods += "\n" + function(ammo, "WEAPON *WeaponsResource::GetFirstPos(")
        methods += "\n" + function(ammo, "WEAPON* WeaponsResource::GetNextActivePos(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_hud_inventory.cpp").read_text()
        source = fixture.replace("ACTUAL_RESOURCE", resource).replace("ACTUAL_SLOTS", slots).replace("ACTUAL_METHODS", methods)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.cpp"
            executable = Path(directory) / "inventory"
            path.write_text(source)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(path), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_inventory_source_tracks_protocol_not_prediction_preference(self):
        source = (SOURCE / "cl_dll/ammo.cpp").read_text()
        think = function(source, "void CHudAmmo::Think(")
        reset = think.split("\n\t// Gauss spin failsafe", 1)[0]
        start = think.index("\n\tif( gHUD.m_fPlayerDead )")
        end = think.index("\n\t// cl_lw 1 fills", start)
        fixture = r'''
#include <cassert>
#define NULL nullptr
struct Cvar { float value=1; } localWeapons;
static Cvar *cl_lw=&localWeapons;
static int g_bSvenLocalWeapons;
enum { MAX_HUD_WEAPONS=64 };
struct WEAPON { int iId=0; bool owned=false; };
static WEAPON *gpActiveSel,*gpLastSel;
static struct {
    WEAPON weapons[MAX_HUD_WEAPONS];
    unsigned iOldWeaponBits=0;
    void DropAllWeapons() { for(auto &weapon:weapons) weapon.owned=false; }
    WEAPON *GetWeapon(int index) { return &weapons[index]; }
    void PickupWeapon(WEAPON *weapon) { weapon->owned=true; }
    void DropWeapon(WEAPON *weapon) { weapon->owned=false; }
} gWR;
static struct { bool m_fPlayerDead=false; unsigned m_iWeaponBits=0; } gHUD;
struct CHudAmmo { void Think(); };
'''
        fixture += function(source, "static bool LocalWeaponsEnabled(") + "\n"
        fixture += reset + think[start:end] + "\n}\n"
        fixture += r'''
int main() {
    CHudAmmo ammo;
    gWR.weapons[1].iId=1; gWR.weapons[5].iId=5;
    gHUD.m_iWeaponBits=(1u<<1)|(1u<<5);
    assert(!LocalWeaponsEnabled());
    ammo.Think(); assert(gWR.weapons[1].owned && gWR.weapons[5].owned);
    cl_lw->value=0; ammo.Think(); assert(gWR.weapons[5].owned);
    cl_lw->value=1; ammo.Think(); assert(gWR.weapons[5].owned);
    g_bSvenLocalWeapons=1;
    assert(LocalWeaponsEnabled());
    ammo.Think();
    gWR.weapons[5].owned=true;
    gHUD.m_iWeaponBits=0;
    ammo.Think(); assert(gWR.weapons[5].owned);
    gHUD.m_iWeaponBits=(1u<<1)|(1u<<5);
    g_bSvenLocalWeapons=0;
    ammo.Think(); assert(gWR.weapons[1].owned && gWR.weapons[5].owned);
    gHUD.m_iWeaponBits=1u<<1;
    ammo.Think(); assert(gWR.weapons[1].owned && !gWR.weapons[5].owned);
}
'''
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "inventory.cpp"
            executable = Path(directory) / "inventory"
            path.write_text(fixture)
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(path), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)


if __name__ == "__main__":
    unittest.main()
