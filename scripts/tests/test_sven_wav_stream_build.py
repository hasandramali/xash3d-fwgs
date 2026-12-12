from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


class WavStreamBuild(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_stream_open_does_not_jump_past_initialization(self):
        source = (ROOT / "engine/client/soundlib/snd_wav.c").read_text()
        start = source.index("typedef struct\n")
        types = source[start:source.index("} ima_stream_t;", start) + len("} ima_stream_t;")]
        actual = function(source, "static int IsFourCC(")
        actual += "\n" + function(source, "static qboolean StreamFindNextChunk(")
        actual += "\n" + function(source, "stream_t *Stream_OpenWAV(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_wav_stream_open.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            translation = directory / "wav.cpp"
            executable = directory / "wav"
            translation.write_text(fixture.replace("ACTUAL_TYPES", types).replace("ACTUAL_METHODS", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(translation), "-o", str(executable)], check=True)
            subprocess.run([str(executable)], check=True)
