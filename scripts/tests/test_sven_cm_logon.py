from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT


class CMLogon(unittest.TestCase):
    @unittest.skipUnless(shutil.which("kotlinc") and shutil.which("java"), "Kotlin/JVM required")
    def test_actual_android_selection_and_recovery(self):
        source = (ROOT / "android/app/src/main/java/su/xash/svencoop/model/SteamAuthManager.kt").read_text()
        fixture = (ROOT / "scripts/tests/fixtures/sven_cm_logon.kt").read_text()
        for marker, start, end in (
            ("ACTUAL_RESULTS", "        // EResult codes", "        private const val PROTOCOL_VERSION"),
            ("ACTUAL_CONNECT", "    private suspend fun connectSocket(", "    private fun cmFailureKey("),
            ("ACTUAL_ORDERING", "    private fun cmFailureKey(", "    // The directory answer"),
            ("ACTUAL_RECOVERY", "    private suspend fun sendLogon(", "    private suspend fun sendLogonOnce("),
            ("ACTUAL_READER", "    private fun startReader()", "    /** Schedules a reconnection attempt"),
            ("ACTUAL_DISCONNECT", "    private fun disconnect()", "    private fun startHeartbeat()"),
            ("ACTUAL_RESULT_HANDLER", "    private fun handleLogonResult(", "    // Token auth pipeline internals"),
            ("ACTUAL_READ_EXACT", "    private fun readExact(", "    private fun sendRaw("),
            ("ACTUAL_PUBLIC_CONNECT", "    suspend fun connect()", "    /**\n     * Logs in with username/password"),
            ("ACTUAL_STORED_LOGIN", "    suspend fun loginWithStoredRefreshToken()", "    /**\n     * Light sign-out"),
        ):
            fixture = fixture.replace(marker, source[source.index(start):source.index(end)])
        kotlin = Path(shutil.which("kotlinc")).resolve().parent.parent
        coroutines = kotlin / "lib/kotlinx-coroutines-core-jvm.jar"
        self.assertTrue(coroutines.is_file(), coroutines)
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            main, jar = directory / "Recovery.kt", directory / "recovery.jar"
            main.write_text(fixture)
            result = subprocess.run(["kotlinc", str(main), "-classpath", str(coroutines),
                                     "-include-runtime", "-d", str(jar)], capture_output=True, text=True, timeout=120)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = subprocess.run(["java", "-cp", f"{jar}:{coroutines}", "RecoveryKt"],
                                    capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_initial_handshake_cannot_bypass_recovery(self):
        android = (ROOT / "android/app/src/main/java/su/xash/svencoop/model/SteamAuthManager.kt").read_text()
        self.assertEqual(android.count("doHandshake()"), 2)
        self.assertEqual(android.count("startReader()"), 2)
        recovery = android[android.index("    private suspend fun recoverCM("):android.index("    private suspend fun sendLogonOnce(")]
        self.assertIn("doHandshake()", recovery)
        reader = android[android.index("    private fun readExact("):android.index("    private fun sendRaw(")]
        self.assertIn("throw EOFException", reader)
        self.assertIn("val stream = input ?: throw IOException", reader)

    def test_connection_lifetime_and_ios_policy_boundaries(self):
        android = (ROOT / "android/app/src/main/java/su/xash/svencoop/model/SteamAuthManager.kt").read_text()
        disconnect = android[android.index("    private fun disconnect()"):android.index("    private fun startHeartbeat()")]
        self.assertLess(disconnect.index("readerThread = null"), disconnect.index("socket?.close()"))
        self.assertIn("if (readerThread !== Thread.currentThread()) break", android)
        ios = (ROOT / "ios/Xash3D-iOS/model/SteamService.inc").read_text()
        client = (ROOT / "ios/Xash3D-iOS/model/GameDataDownloader.mm").read_text()
        self.assertIn("result != 20 && result != 48", ios)
        self.assertIn("attempt < 4", ios)
        self.assertIn("milliseconds() + 120000", ios)
        self.assertIn("excluding:attempted", ios)
        self.assertIn("if (client != _cm) return;", ios)
        self.assertIn("SteamCMClient *previous = _cm; _cm = nil;", ios)
        self.assertIn("std::recursive_mutex _cmLifecycleMutex;", ios)
        self.assertIn("if (client && client->_cmHost.length)", ios)
        self.assertIn("[self retireCM:client generation:generation excluding:attempted]", ios)
        bootstrap = ios[ios.index("- (void)connectCM:(uint64_t)generation {"):ios.index("- (void)retireCM:(SteamCMClient *)client generation:", ios.index("@implementation"))]
        self.assertIn("attempt < 4", bootstrap)
        self.assertIn("[self retireCM:nil generation:generation excluding:attempted]", bootstrap)
        self.assertIn("steam_cm_authenticated_endpoint", client)
        self.assertIn("[_excludedEndpoints containsObject:endpoint]", client)
        self.assertIn("!CMEndpointHasRecentFailure(preferredEndpoint)", client)
        connection = client[client.index("- (BOOL)connectWithError:(NSError **)error {"):client.index("- (void)disconnect {")]
        self.assertNotIn("removeObjectForKey:CMFailureKey", connection)


if __name__ == "__main__":
    unittest.main()
