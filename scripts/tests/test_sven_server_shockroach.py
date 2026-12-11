from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, SOURCE, function


class ShockRoach(unittest.TestCase):
    def test_schedule_change_is_virtual_only_on_server(self):
        header = (SOURCE / "dlls/basemonster.h").read_text()
        self.assertIn("#if !CLIENT_DLL\n\tvirtual void ChangeSchedule( Schedule_t *pNewSchedule );", header)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_normal_core_with_lifetime_and_invalid_input_guards(self):
        header = (SOURCE / "dlls/cbase.h").read_text()
        start = header.index("class EHANDLE\n")
        handles = header[start:header.index("\n};", start) + 3] + "\n"
        base = (SOURCE / "dlls/cbase.cpp").read_text()
        for signature in ("edict_t *EHANDLE::Get(", "edict_t *EHANDLE::Set(",
                          "EHANDLE::operator CBaseEntity *()", "CBaseEntity *EHANDLE::operator = (",
                          "EHANDLE::operator int ()", "CBaseEntity * EHANDLE::operator -> ()"):
            handles += function(base, signature) + "\n"
        actual = (SOURCE / "dlls/sven_shockroach.cpp").read_text()
        self.assertNotIn("LINK_ENTITY_TO_CLASS", actual)
        self.assertIn("sven_shockroach.cpp", (SOURCE / "dlls/CMakeLists.txt").read_text())
        actual = "\n".join(line for line in actual.splitlines() if not line.startswith("#include"))
        fixture = (ROOT / "scripts/tests/fixtures/sven_shockroach.cpp").read_text()
        actual_header = (SOURCE / "dlls/sven_shockroach.h").read_text()
        actual_valid = function((SOURCE / "dlls/util.cpp").read_text(), "BOOL UTIL_IsValidEntity(")
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_HANDLES", handles)
                                              .replace("ACTUAL_HEADER", actual_header)
                                              .replace("ACTUAL_VALID", actual_valid)
                                              .replace("ACTUAL_CORE", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", "-Wno-invalid-offsetof", "-I", str(SOURCE / "dlls"),
                            str(folder / "test.cpp"), "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
