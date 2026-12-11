from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ShockArea(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_temporary_sprite_caps_prevent_save_and_transition(self):
        effects = (SOURCE / "dlls/effects.h").read_text()
        start = effects.index("int ObjectCaps( void )")
        caps = effects[start:effects.index("\n\t}", start) + 3]
        definitions = next(line for line in effects.splitlines()
                           if line.startswith("#define SF_SPRITE_TEMPORARY"))
        base = (SOURCE / "dlls/cbase.h").read_text()
        for name in ("FCAP_DONT_SAVE", "FCAP_ACROSS_TRANSITION"):
            definitions += "\n" + next(line for line in base.splitlines()
                                       if line.split()[:2] == ["#define", name])
        fixture = r'''
#include <cassert>
DEFINITIONS
struct Vars { int spawnflags; };
struct CBaseEntity { int ObjectCaps() { return FCAP_ACROSS_TRANSITION | 0x40; } };
struct CSprite : CBaseEntity { Vars *pev; ACTUAL_CAPS };
int main()
{
    for (int flags : {0, 1, 4, SF_SPRITE_TEMPORARY, SF_SPRITE_TEMPORARY | 4})
    {
        Vars variables = {flags};
        CSprite sprite;
        sprite.pev = &variables;
        unsigned caps = sprite.ObjectCaps();
        assert(!(caps & FCAP_ACROSS_TRANSITION));
        assert(bool(caps & FCAP_DONT_SAVE) == bool(flags & SF_SPRITE_TEMPORARY));
        assert(caps & 0x40);
        assert(variables.spawnflags == flags);
    }
}
'''
        fixture = "#include <initializer_list>\n" + fixture
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("DEFINITIONS", definitions)
                                              .replace("ACTUAL_CAPS", caps))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_area_muzzle_helpers_and_handle_lifetimes(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        actual = (SOURCE / "dlls/sven_shockrifle_effects.cpp").read_text()
        actual = actual[actual.index("static CBasePlayerWeapon *shockAreaWeapons"):]
        effects = (SOURCE / "dlls/effects.h").read_text()
        temporary = "\n".join(line for line in effects.splitlines()
                              if line.startswith(("#define SF_SPRITE_TEMPORARY", "#define SF_BEAM_TEMPORARY")))
        actual = temporary + "\n" + actual
        fixture = (ROOT / "scripts/tests/fixtures/sven_shock_area.cpp").read_text()
        valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_VALID", valid)
                                              .replace("ACTUAL_AREA", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-I", str(SOURCE / "dlls"), "-I", str(SOURCE / "engine"),
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)
        self.assertIn("sven_shockrifle_effects.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())


if __name__ == "__main__":
    unittest.main()
