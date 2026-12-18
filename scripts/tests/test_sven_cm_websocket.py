import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from test_sven_server_foundations import ROOT


class CMWebSocket(unittest.TestCase):
    def test_ios_transport_and_recovery_boundaries(self):
        transport = (ROOT / "ios/Xash3D-iOS/model/SteamCMWebSocket.inc").read_text()
        client = (ROOT / "ios/Xash3D-iOS/model/GameDataDownloader.mm").read_text()
        service = (ROOT / "ios/Xash3D-iOS/model/SteamService.inc").read_text()
        self.assertIn('url.scheme = @"wss"', transport)
        self.assertIn('_task.maximumMessageSize = 1000000', transport)
        self.assertIn('client->_messages.count >= 64', transport)
        self.assertIn('4000000 - client->_pendingBytes', transport)
        self.assertIn('[session invalidateAndCancel]', transport)
        self.assertIn('completionHandler(nil)', transport)
        self.assertNotIn('sendPing', transport)
        self.assertNotIn('NSURLCredential', transport)
        self.assertIn('cmtype=websockets&maxcount=20', client)
        self.assertIn('if (_webSocket) { _encrypted = NO; return YES; }', client)
        send = client[client.index('- (void)sendRaw:'):client.index('- (void)sendProtobufMsg:')]
        self.assertLess(send.index('if (_webSocket)'), send.index('magic = TCP_MAGIC'))
        self.assertIn('CMInvalidateDirectoryCaches();', service)
        self.assertIn('_preferWebSocket = client->_webSocket == nil;', service)
        self.assertIn('client->_preferWebSocket = _preferWebSocket;', service)
        self.assertIn('steam_cm_authenticated_wss_endpoint', service)
        self.assertIn('result == 65', service)
        self.assertIn('result != 29', service)

    @unittest.skipUnless(sys.platform == "darwin" and shutil.which("clang++"), "Apple Foundation required")
    def test_native_ios_queue_and_callbacks(self):
        fixture = ROOT / "scripts/tests/fixtures/sven_cm_websocket_ios.mm"
        with tempfile.TemporaryDirectory() as temporary:
            binary = Path(temporary) / "ios-websocket"
            result = subprocess.run(["clang++", "-std=c++17", "-fobjc-arc", "-fblocks", str(fixture),
                                     "-framework", "Foundation", "-o", str(binary)],
                                    capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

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
