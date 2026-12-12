from pathlib import Path
import hashlib
import importlib.util
import re
import shutil
import struct
import subprocess
import tempfile
import unittest

from test_sven_server_foundations import ROOT, function


class NetworkRate(unittest.TestCase):
    def test_receive_rate_preserves_project_default_and_saved_settings(self):
        source = (ROOT / "engine/client/cl_main.c").read_text()
        registration = re.search(r'CVAR_DEFINE_AUTO\(\s*rate,\s*"(\d+)"\s*,\s*([^;]+)\);', source)
        self.assertIsNotNone(registration)
        self.assertEqual(int(registration[1]), 25000)
        self.assertIn("FCVAR_USERINFO", registration[2])
        self.assertIn("FCVAR_ARCHIVE", registration[2])

    @unittest.skipUnless((ROOT / "steam-refs/sven/hw.dll").is_file(), "Optional original engine required")
    def test_original_engine_rate_record(self):
        spec = importlib.util.spec_from_file_location("sven_server_inventory", ROOT / "scripts/sven_server_inventory.py")
        inventory = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(inventory)
        path = ROOT / "steam-refs/sven/hw.dll"
        self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),
                         "e3c7f374b70845fb6f45c05906e4b5fe3dc9f394ab37bb653501d3b6a3282596")
        image = inventory.Image(path)
        name, value, flags = struct.unpack("<III", image.read(0x1edf214, 12))
        self.assertEqual(image.text(name), "rate")
        self.assertEqual(image.text(value), "50000")
        self.assertEqual(flags & 2, 2)

    @unittest.skipUnless(shutil.which("clang"), "clang required")
    def test_command_deadline_respects_cmdrate_at_high_fps(self):
        source = (ROOT / "engine/client/cl_main.c").read_text()
        packet = function(source, "static void CL_WritePacket(")
        start = packet.index("cls.nextcmdtime =")
        deadline = packet[start:packet.index(";", start) + 1]
        fixture = r'''
#include <assert.h>
#include <math.h>
struct { double realtime; float frametime; } host;
struct { float nextcmdtime; } cls;
struct { float value; } cl_cmdrate;
#define Q_max(first, second) ((first) > (second) ? (first) : (second))
static void Schedule(void) { ACTUAL_DEADLINE }
int main(void)
{
    const float rates[] = {10, 30, 60, 101, 200, 250};
    const float fps[] = {15, 30, 60, 120, 144, 200, 999};
    for (unsigned rate = 0; rate < sizeof(rates) / sizeof(rates[0]); ++rate)
    {
        cl_cmdrate.value = rates[rate];
        for (unsigned frame = 0; frame < sizeof(fps) / sizeof(fps[0]); ++frame)
        {
            host.realtime = 10;
            host.frametime = 1.0f / fps[frame];
            Schedule();
            assert(fabs((cls.nextcmdtime - host.realtime) - 1.0 / rates[rate]) < 0.000002);
            int packets = 0;
            cls.nextcmdtime = 0;
            for (int tick = 0; tick < (int)fps[frame]; ++tick)
            {
                host.realtime = 10.0 + tick / (double)fps[frame];
                if (host.realtime >= cls.nextcmdtime)
                {
                    ++packets;
                    Schedule();
                }
            }
            assert(packets <= (int)rates[rate] + 1);
            assert(packets <= (int)fps[frame]);
        }
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.c").write_text(fixture.replace("ACTUAL_DEADLINE", deadline))
            subprocess.run(["clang", "-std=c11", "-O2", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.c"),
                            "-lm", "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)

    @unittest.skipUnless(shutil.which("clang"), "clang required")
    def test_actual_packet_entry_updates_rate_without_resetting_channel(self):
        source = (ROOT / "engine/client/cl_main.c").read_text()
        entry = function(source, "static void CL_WritePacket(")
        entry = entry[:entry.index("\n\tCL_ComputePacketLoss( );")] + "\n}\n"
        fixture = r'''
#include <assert.h>
#include <stddef.h>
#define MIN_RATE 1000.0f
#define MAX_RATE 100000.0f
#define bound(low, value, high) ((value) < (low) ? (low) : ((value) > (high) ? (high) : (value)))
typedef unsigned char byte;
typedef int sizebuf_t;
typedef int runcmd_t;
typedef int connprotocol_t;
typedef int connstate_t;
enum { PROTO_GOLDSRC, PROTO_XASH };
enum { ca_disconnected, ca_connected, ca_validate, ca_active, ca_cinematic };
struct { float value; } rate, cl_goldsrc_debug;
struct {
    int net_protocol, state, demoplayback, signon;
    struct { float rate; double cleartime; int outgoing_sequence; } netchan;
} cls;
static int transmissions;
#define Con_DPrintf(...) ((void)0)
#define Netchan_TransmitBits(...) (++transmissions)
ACTUAL_ENTRY
int main(void)
{
    for (int protocol = PROTO_GOLDSRC; protocol <= PROTO_XASH; ++protocol)
    {
        cls.net_protocol = protocol;
        cls.state = ca_active;
        cls.netchan.cleartime = 12.75;
        cls.netchan.outgoing_sequence = 123;
        const float settings[] = {25000, 50000, 100000, 1000, 0, -1, 200000, 25000};
        const float expected[] = {25000, 50000, 100000, 1000, 1000, 1000, 100000, 25000};
        for (size_t index = 0; index < sizeof(settings) / sizeof(settings[0]); ++index)
        {
            rate.value = settings[index];
            CL_WritePacket();
            assert(cls.netchan.rate == expected[index]);
            assert(cls.netchan.cleartime == 12.75);
            assert(cls.netchan.outgoing_sequence == 123);
            assert(transmissions == 0);
        }
        cls.demoplayback = 1;
        rate.value = 50000;
        CL_WritePacket();
        assert(cls.netchan.rate == 25000);
        cls.demoplayback = 0;
        cls.state = ca_disconnected;
        CL_WritePacket();
        assert(cls.netchan.rate == 25000);
        cls.state = ca_connected;
        CL_WritePacket();
        assert(cls.netchan.rate == 25000);
        assert(transmissions == 1);
        transmissions = 0;
    }
    return 0;
}
'''
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            (folder / "test.c").write_text(fixture.replace("ACTUAL_ENTRY", entry))
            subprocess.run(["clang", "-std=c11", "-O2", "-fsanitize=address,undefined",
                            "-fno-sanitize-recover=all", str(folder / "test.c"),
                            "-o", str(folder / "test")], check=True)
            subprocess.run([str(folder / "test")], check=True)


if __name__ == "__main__":
    unittest.main()
