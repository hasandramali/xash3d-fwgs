from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[2]


def function(source, signature):
    start = source.index(signature)
    return source[start:source.index("\n}", start) + 2]


class WadLiteralNames(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_literal_names_and_archive_qualification(self):
        wad = (ROOT / "filesystem/wad.c").read_text()
        crt = (ROOT / "public/crtlib.c").read_text()
        definitions = wad[wad.index("typedef struct wadtype_s"):wad.index("/*\n===========\nW_TypeFromExt")]
        actual = definitions + "\n"
        for signature in ("const char *COM_FileExtension(", "void COM_FileBase(",
                          "void COM_ExtractFilePath(", "void COM_StripExtension(",
                          "void COM_DefaultExtension("):
            actual += function(crt, signature) + "\n"
        for signature in ("static signed char W_TypeFromExt(", "static dlumpinfo_t *W_FindLump(",
                          "static int FS_FindFile_WAD("):
            actual += function(wad, signature) + "\n"
        fixture = (ROOT / "scripts/tests/fixtures/sven_wad_literal_names.cpp").read_text()
        types = "\n".join(line for line in (ROOT / "common/wadfile.h").read_text().splitlines()
                          if line.startswith("#define TYP_"))
        fixture = fixture.replace("ACTUAL_TYPES", types)
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            source = folder / "wad.cpp"
            executable = folder / "wad"
            source.write_text(fixture.replace("ACTUAL_FUNCTIONS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(source), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
            archive = ROOT / "su.xash.svencoop/files/svencoop_downloads/skyscrap.wad"
            if archive.is_file():
                data = archive.read_bytes()
                magic, count, offset = struct.unpack_from("<4sii", data)
                self.assertEqual(magic, b"WAD3")
                names = []
                for index in range(count):
                    entry = struct.unpack_from("<iiiBBH16s", data, offset + index * 32)
                    if entry[3] == 67:
                        names.append(entry[-1].split(b"\0")[0].decode("ascii"))
                subprocess.run([str(executable), str(archive), *names], check=True)


if __name__ == "__main__":
    unittest.main()
