import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import parse_qs, urlsplit

from test_sven_server_foundations import ROOT


class CMDirectory(unittest.TestCase):
    def test_both_platforms_explicitly_request_tcp_directory_records(self):
        for path in (
            "android/app/src/main/java/su/xash/svencoop/model/SteamAuthManager.kt",
            "ios/Xash3D-iOS/model/GameDataDownloader.mm",
        ):
            with self.subTest(platform=path):
                source = (ROOT / path).read_text()
                endpoints = re.findall(r'https://api\.steampowered\.com/ISteamDirectory/GetCMListForConnect/v1/\?[^"\s]+', source)
                endpoints = [url for url in endpoints if parse_qs(urlsplit(url).query).get("cmtype") == ["netfilter"]]
                self.assertEqual(len(endpoints), 1)
                endpoint = urlsplit(endpoints[0])
                parameters = parse_qs(endpoint.query)
                self.assertEqual(parameters.get("cmtype"), ["netfilter"])
                self.assertEqual(parameters.get("cellid"), ["0"])
                self.assertEqual(parameters.get("maxcount"), ["100"])
                self.assertNotIn("key", parameters)
                self.assertIn("https://api.steampowered.com/ISteamDirectory/GetCMList/v1/?cellid=0", source)

    def test_auth_and_downloader_share_each_platforms_discovery(self):
        android = (ROOT / "android/app/src/main/java/su/xash/svencoop/model/GameDataDownloader.kt").read_text()
        ios = (ROOT / "ios/Xash3D-iOS/model/SteamService.inc").read_text()
        self.assertIn("auth.getCMServerChoices()", android)
        self.assertIn("CMDirectoryServers()", ios)

    @unittest.skipUnless(shutil.which("kotlinc") and shutil.which("java"), "Kotlin/JVM required")
    def test_android_discovery_falls_back_and_caches_successful_tcp_lists(self):
        source = (ROOT / "android/app/src/main/java/su/xash/svencoop/model/SteamAuthManager.kt").read_text()
        start = source.index("    private fun discoverCMServers():")
        end = source.index("\n    private fun doHandshake()", start)
        wss_start = source.index("    private fun webSocketCMServers():")
        wss_end = source.index("    // ------------------------------------------------------------------", wss_start)
        fixture = (ROOT / "scripts/tests/fixtures/sven_cm_directory.kt").read_text()
        json = ROOT / "scripts/tests/fixtures/sven_cm_directory_json.kt"
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            main = directory / "Directory.kt"
            jar = directory / "directory.jar"
            main.write_text(fixture.replace("ACTUAL_DISCOVERY", source[start:end])
                           .replace("ACTUAL_WSS_DISCOVERY", source[wss_start:wss_end]))
            result = subprocess.run(["kotlinc", str(main), str(json), "-include-runtime", "-d", str(jar)],
                                    capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run(["java", "-jar", str(jar)], capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
