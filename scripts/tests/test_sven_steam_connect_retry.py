from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


class SteamConnectRetry(unittest.TestCase):
    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_connect_builder_and_identical_packet_retransmission(self):
        source = (ROOT / "engine/client/cl_main.c").read_text()
        start = source.index("static struct\n{", source.index("static void CL_WriteSteamTicket"))
        end = source.index("\n/*\n=======================\nCL_SendConnectPacket", start)
        actual = source[start:end]
        broker = (ROOT / "engine/client/cl_steam.c").read_text()
        start = broker.index("typedef struct\n")
        end = broker.index("} steam_broker_t;", start) + len("} steam_broker_t;")
        pending = broker[start:end] + "\nstatic steam_broker_t broker;\nstatic uint32_t ticket_request_serial;\n"
        pending += function(broker, "qboolean SteamBroker_InitiateGameConnection(")
        pending += "\n" + function(broker, "static void SteamBroker_CancelTicket(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_steam_connect_retry.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_CONNECT", actual)
                                            .replace("ACTUAL_PENDING", pending))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    def test_disconnect_and_broker_loss_invalidate_cached_credentials(self):
        source = (ROOT / "engine/client/cl_main.c").read_text()
        disconnect = function(source, "void CL_Disconnect( void )")
        self.assertLess(disconnect.index("CL_ClearGoldSrcConnectPacket();"),
                        disconnect.index("if( cls.state == ca_disconnected )"))
        connect = function(source, "static void CL_SendConnectPacket(")
        self.assertLess(connect.index("CL_ResendGoldSrcConnectPacket("),
                        connect.index("SteamBroker_InitiateGameConnection("))
        broker = (ROOT / "engine/client/cl_steam.c").read_text()
        for signature in ("static void SteamBroker_CancelTicket(",
                          "static void SteamBroker_Disconnect("):
            actual = function(broker, signature)
            self.assertIn("CL_ClearGoldSrcConnectPacket();", actual)
            self.assertIn("broker.ticket_request_id = 0;", actual)
            self.assertIn("broker.ticket_timeout = 0;", actual)

    @unittest.skipUnless(shutil.which("clang++"), "clang++ required")
    def test_real_client_socket_rebinds_previous_port_and_retains_fallback(self):
        source = (ROOT / "engine/common/net_ws.c").read_text()
        self.assertIn('net_clientport, "clientport", "27005"', source)
        actual = function(source, "static void NET_OpenIP(")
        fixture = (ROOT / "scripts/tests/fixtures/sven_client_port.cpp").read_text()
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.cpp").write_text(fixture.replace("ACTUAL_OPEN", actual))
            subprocess.run(["clang++", "-std=c++14", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.cpp"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
