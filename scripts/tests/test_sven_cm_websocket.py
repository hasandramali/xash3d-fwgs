import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT


class CMWebSocket(unittest.TestCase):
    @unittest.skipUnless(shutil.which("kotlinc") and shutil.which("java") and
                         os.environ.get("SVEN_OKHTTP_TEST_CLASSPATH"),
                         "Kotlin/JVM and SVEN_OKHTTP_TEST_CLASSPATH (OkHttp 4.12 / Okio 3.6) required")
    def test_actual_transport_queue_and_lifetime(self):
        classpath = os.environ["SVEN_OKHTTP_TEST_CLASSPATH"]
        source = ROOT / "android/app/src/main/java/su/xash/svencoop/model/SteamCMWebSocket.kt"
        fixture = ROOT / "scripts/tests/fixtures/sven_cm_websocket.kt"
        manager = (ROOT / "android/app/src/main/java/su/xash/svencoop/model/SteamAuthManager.kt").read_text()
        framing = (ROOT / "scripts/tests/fixtures/sven_cm_framing.kt").read_text()
        for marker, start, end in (
            ("ACTUAL_PACKET_READ", "    private fun readPacket():", "    private fun readExact("),
            ("ACTUAL_READ_EXACT", "    private fun readExact(", "    private fun sendRaw("),
            ("ACTUAL_RAW_SEND", "    private fun sendRaw(", "    private fun sendRawMsg("),
        ):
            framing = framing.replace(marker, manager[manager.index(start):manager.index(end)])
        with tempfile.TemporaryDirectory() as temporary:
            jar = Path(temporary) / "websocket.jar"
            framing_file = Path(temporary) / "Framing.kt"
            framing_file.write_text(framing)
            result = subprocess.run(["kotlinc", str(source), str(fixture), str(framing_file), "-classpath", classpath,
                                     "-include-runtime", "-d", str(jar)],
                                    capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run(["java", "-cp", f"{jar}:{classpath}",
                                     "su.xash.svencoop.model.Sven_cm_websocketKt"],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
