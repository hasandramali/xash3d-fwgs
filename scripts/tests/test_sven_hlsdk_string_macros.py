from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "hlsdk-portable"
if not SOURCE.is_dir():
    SOURCE = ROOT / "3rdparty/hlsdk-portable"


class StringMacros(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_string_expressions_compile_in_all_sdk_branches(self):
        header = (SOURCE / "dlls/util.h").read_text()
        start = header.index("#define STRING(offset)")
        stop = header.index("\n#endif", start) + len("\n#endif")
        fixture = r'''
#include <limits.h>
struct Globals { const char *pStringBase; };
extern Globals *gpGlobals;
extern int AllocateString(const char *text);
#define ALLOC_STRING(text) AllocateString(text)
ACTUAL_MACROS
int Literal() { return MAKE_STRING("models/p_uzi.mdl"); }
int Conditional(bool dual) {
    return MAKE_STRING(dual ? "models/p_2uzis.mdl" : "models/p_uzi.mdl");
}
int Offset(const char *text, int offset) { return MAKE_STRING(text + offset); }
static_assert(__is_same(decltype(MAKE_STRING(true ? "dual" : "single")), int),
              "MAKE_STRING must return an integer string offset");
'''.replace("ACTUAL_MACROS", header[start:stop])
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "strings.cpp"
            path.write_text(fixture)
            for pointer_width in (0, 1):
                for client in (0, 1):
                    with self.subTest(bits=64 if pointer_width else 32, client=client):
                        subprocess.run([
                            "clang++", "-std=c++11", "-fsyntax-only",
                            f"-DXASH_64BIT={pointer_width}", f"-DCLIENT_DLL={client}",
                            str(path),
                        ], check=True, capture_output=True, text=True)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_armv7_string_macro_codegen(self):
        compiler_targets = subprocess.run(
            ["clang++", "--print-targets"], check=True,
            capture_output=True, text=True).stdout
        if "arm " not in compiler_targets:
            self.skipTest("Clang ARM backend unavailable")
        header = (SOURCE / "dlls/util.h").read_text()
        macros = "\n".join(line for line in header.splitlines()
                           if line.startswith(("#define STRING(offset)", "#define MAKE_STRING(str)")))
        fixture = r'''
struct Globals { const char *pStringBase; };
extern Globals *gpGlobals;
ACTUAL_MACROS
int Conditional(bool active) {
    return MAKE_STRING(active ? "models/p_minigunspin.mdl" : "models/p_minigunidle.mdl");
}
'''.replace("ACTUAL_MACROS", macros)
        with tempfile.TemporaryDirectory() as temporary:
            path = Path(temporary) / "strings.cpp"
            path.write_text(fixture)
            subprocess.run([
                "clang++", "--target=armv7a-linux-androideabi21", "-std=c++11",
                "-O2", "-c", str(path), "-o", str(path.with_suffix(".o")),
            ], check=True, capture_output=True, text=True)


if __name__ == "__main__":
    unittest.main()
