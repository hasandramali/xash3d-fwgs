import importlib.util
from pathlib import Path
import sys
import tempfile
import time
import unittest

from test_sven_server_foundations import ROOT


SPEC = importlib.util.spec_from_file_location("sven_server_reverse", ROOT / "scripts/sven_server_reverse.py")
sys.path.insert(0, str(ROOT / "scripts"))
reverse = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(reverse)


class ReversePipeline(unittest.TestCase):
    def test_cache_verifies_identity_and_artifact_bytes(self):
        with tempfile.TemporaryDirectory() as temporary:
            folder = Path(temporary)
            record = {"key": "identity", "status": "pseudocode_generated", "artifacts": {}}
            reverse.write_artifact(folder, record, "disassembly.txt", "assembly")
            reverse.write_artifact(folder, record, "pseudocode.c.txt", "pseudocode")
            reverse.store_record(folder, record)
            self.assertEqual(reverse.cached_record(folder, "identity"), record)
            self.assertIsNone(reverse.cached_record(folder, "another binary or tool hash"))
            (folder / "pseudocode.c.txt").write_text("modified")
            self.assertIsNone(reverse.cached_record(folder, "identity"))
            record["status"] = "failed"
            reverse.store_record(folder, record)
            self.assertIsNone(reverse.cached_record(folder, "identity"))
            record.update(status="pseudocode_generated", artifacts={})
            reverse.store_record(folder, record)
            self.assertIsNone(reverse.cached_record(folder, "identity"))
            record["artifacts"] = ["disassembly.txt", "pseudocode.c.txt"]
            reverse.store_record(folder, record)
            self.assertIsNone(reverse.cached_record(folder, "identity"))
            (folder / "result.json").write_text("{")
            self.assertIsNone(reverse.cached_record(folder, "identity"))

    def test_target_bounds_names_and_pinned_binary_selection(self):
        valid = {"name": "win.drop", "binary": "server.dll", "start": "0x1000", "stop": "0x1100"}
        self.assertEqual(reverse.target_spec(valid)["start"], 4096)
        for changes in ({"name": "../escape"}, {"binary": "elsewhere.dll"}, {"stop": "0xfff"},
                        {"stop": "0x11001"}, {"start": "-1"}):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                reverse.target_spec({**valid, **changes})

    def test_timeout_and_output_limit(self):
        result = reverse.execute([sys.executable, "-c", "import time; time.sleep(10)"], 0.1)
        self.assertTrue(result["timed_out"])
        self.assertLess(result["seconds"], 3)
        self.assertNotEqual(result["exit_code"], 0)
        result = reverse.execute([sys.executable, "-c", "print('x' * 2200000)"], 10)
        self.assertTrue(result["oversized"])
        self.assertEqual(len(result["stdout"]), reverse.OUTPUT_LIMIT)
        result = reverse.execute([sys.executable, "-c", "print('bounded')"], 10)
        self.assertEqual(result["stdout"], "bounded\n")
        self.assertFalse(result["timed_out"])

    def test_timeout_retires_descendants_not_only_launcher(self):
        with tempfile.TemporaryDirectory() as temporary:
            pid_file = Path(temporary) / "pid"
            program = ("import pathlib,subprocess,sys,time; "
                       "child=subprocess.Popen([sys.executable,'-c','import time; time.sleep(30)']); "
                       f"pathlib.Path({str(pid_file)!r}).write_text(str(child.pid)); time.sleep(30)")
            result = reverse.execute([sys.executable, "-c", program], 0.5)
            self.assertTrue(result["timed_out"])
            child = int(pid_file.read_text())
            status = Path(f"/proc/{child}/stat")
            deadline = time.monotonic() + 1
            while True:
                try:
                    state = status.read_text().split(") ")[1][0]
                except FileNotFoundError:
                    break
                if state in ("Z", "X"):
                    break
                self.assertLess(time.monotonic(), deadline, "Timed-out descendant remains active")
                time.sleep(0.01)


if __name__ == "__main__":
    unittest.main()
