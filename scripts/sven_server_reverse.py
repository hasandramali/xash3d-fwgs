import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import tempfile
import time

from sven_server_inventory import Image, REFERENCE_HASHES


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_LIMIT = 2 * 1024 * 1024


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def execute(command, timeout, environment=None):
    with tempfile.TemporaryFile() as output, tempfile.TemporaryFile() as errors:
        started = time.monotonic()
        process = subprocess.Popen(command, stdout=output, stderr=errors,
                                   env=environment, start_new_session=True)
        timed_out = False
        try:
            process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait()
        output.seek(0)
        errors.seek(0)
        stdout, stderr = output.read(OUTPUT_LIMIT + 1), errors.read(OUTPUT_LIMIT + 1)
        return {"exit_code": process.returncode, "timed_out": timed_out,
                "seconds": round(time.monotonic() - started, 3),
                "oversized": len(stdout) > OUTPUT_LIMIT or len(stderr) > OUTPUT_LIMIT,
                "stdout": stdout[:OUTPUT_LIMIT].decode(errors="replace"),
                "stderr": stderr[:OUTPUT_LIMIT].decode(errors="replace")}


def cached_record(folder, key):
    try:
        record = json.loads((folder / "result.json").read_text())
        if not isinstance(record, dict) or not isinstance(record.get("artifacts"), dict):
            return None
        if record["key"] != key or record["status"] not in ("disassembly_only", "pseudocode_generated"):
            return None
        if "disassembly.txt" not in record["artifacts"] or (record["status"] == "pseudocode_generated" and "pseudocode.c.txt" not in record["artifacts"]):
            return None
        for name, digest in record["artifacts"].items():
            if Path(name).name != name or sha256(folder / name) != digest:
                return None
        return record
    except (OSError, ValueError, KeyError, TypeError):
        return None


def store_record(folder, record):
    folder.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=folder, delete=False) as temporary:
        temporary.write(json.dumps(record, indent=2) + "\n")
        name = temporary.name
    os.replace(name, folder / "result.json")


def write_artifact(folder, record, name, text):
    path = folder / name
    path.write_text(text)
    record["artifacts"][name] = sha256(path)


def runtime_identity(runtime):
    plugin = runtime / "core_ghidra.so"
    languages = runtime / "rz_ghidra_sleigh"
    if not plugin.is_file() or not (languages / "x86.sla").is_file():
        raise ValueError("Expected core_ghidra.so and rz_ghidra_sleigh/x86.sla in --runtime")
    files = [plugin] + sorted(path for path in languages.rglob("*") if path.is_file())
    return {str(path.relative_to(runtime)): sha256(path) for path in files}


def target_spec(record):
    name = record["name"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", name):
        raise ValueError("Unsafe reverse target name")
    if record["binary"] not in REFERENCE_HASHES:
        raise ValueError("Only the pinned server.so/server.dll references are supported")
    start, stop = int(record["start"], 0), int(record["stop"], 0)
    if not 0 <= start < stop or stop - start > 65536:
        raise ValueError("Targets must have explicit bounds of at most 64 KiB")
    return {"name": name, "binary": record["binary"], "start": start, "stop": stop,
            "decompile": bool(record.get("decompile", False))}


def analyze(targets, reference_dir, cache, runtime=None, disassembly_only=False, timeout=30):
    targets = [target_spec(record) for record in targets]
    if len({record["name"] for record in targets}) != len(targets):
        raise ValueError("Duplicate reverse target names")
    disassembler = shutil.which("llvm-objdump")
    if not disassembler:
        raise ValueError("llvm-objdump is required")
    decompile = any(record["decompile"] for record in targets) and not disassembly_only
    rizin = shutil.which("rizin") if decompile else None
    if decompile and (not rizin or runtime is None):
        raise ValueError("rizin and --runtime are required; alternatively use --disassembly-only")
    runtime = runtime.resolve() if runtime else None
    tools = {"runner": sha256(Path(__file__)), "llvm-objdump": sha256(Path(disassembler))}
    if decompile:
        tools.update({"rizin": sha256(Path(rizin)), "runtime": runtime_identity(runtime)})
    images, binary_hashes = {}, {}
    for binary in sorted({record["binary"] for record in targets}):
        path = reference_dir / binary
        digest = sha256(path)
        if digest != REFERENCE_HASHES[binary]:
            raise ValueError(f"Reference hash mismatch: {binary}")
        binary_hashes[binary] = digest
        images[binary] = Image(path)
    rows, pending = [], {}
    for target in targets:
        binary = target["binary"]
        images[binary].read(target["start"], target["stop"] - target["start"])
        identity = {"target": target, "binary_sha256": binary_hashes[binary],
                    "tools": tools, "disassembly_only": disassembly_only}
        key = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        folder = cache / f"{target['name']}-{key[:24]}"
        cached = cached_record(folder, key)
        if cached:
            rows.append({**cached, "cache_hit": True})
            continue
        folder.mkdir(parents=True, exist_ok=True)
        record = {**identity, "key": key, "artifacts": {}, "status": "failed",
                  "confidence": "Tool output only; types and behavior require independent validation"}
        result = execute([disassembler, "-d", "--no-show-raw-insn",
                          f"--start-address={target['start']:#x}", f"--stop-address={target['stop']:#x}",
                          str(reference_dir / binary)], timeout)
        write_artifact(folder, record, "disassembly.txt", result.pop("stdout"))
        write_artifact(folder, record, "disassembly.stderr.txt", result.pop("stderr"))
        record["disassembler"] = result
        if result["exit_code"] or result["oversized"]:
            store_record(folder, record)
        elif target["decompile"] and not disassembly_only:
            pending.setdefault(binary, []).append((target, folder, record))
        else:
            record["status"] = "disassembly_only"
            store_record(folder, record)
        rows.append(record)
    for binary, jobs in pending.items():
        commands = []
        for target, folder, record in jobs:
            commands.extend([f"echo SVEN_BEGIN_{target['name']}",
                             f"e analysis.from={target['start']:#x}", f"e analysis.to={target['stop']:#x}",
                             f"af @ {target['start']:#x}", f"pdgj @ {target['start']:#x}",
                             f"echo SVEN_END_{target['name']}"])
        environment = dict(os.environ)
        environment.pop("LD_PRELOAD", None)
        prefix = os.environ.get("PREFIX")
        if prefix:
            environment["LD_LIBRARY_PATH"] = str(Path(prefix) / "lib")
        result = execute([rizin, "-N", "-T", "-l", str(runtime / "core_ghidra.so"),
                          "-e", "scr.color=0", "-e", "bin.strings=false", "-e", "bin.demangle=false",
                          "-e", "bin.relocs.apply=false", "-e", "analysis.calls=false",
                          "-e", "analysis.limits=true", "-e", f"ghidra.sleighhome={runtime / 'rz_ghidra_sleigh'}",
                          "-q", "-c", ";".join(commands), str(reference_dir / binary)],
                         timeout, environment)
        for target, folder, record in jobs:
            record["decompiler"] = {key: value for key, value in result.items() if key not in ("stdout", "stderr")}
            write_artifact(folder, record, "decompiler.stderr.txt", result["stderr"])
            begin, end = f"SVEN_BEGIN_{target['name']}\n", f"SVEN_END_{target['name']}"
            text = result["stdout"].partition(begin)[2].partition(end)[0]
            write_artifact(folder, record, "decompiler.output.txt", text)
            try:
                decoded = json.loads(text)
                code = decoded["code"]
                if result["exit_code"] or result["oversized"] or not isinstance(code, str) or not code.strip() or "Ghidra Decompiler Error" in code:
                    raise ValueError("Decompiler did not produce bounded pseudocode")
                write_artifact(folder, record, "pseudocode.c.txt", code)
                record["status"] = "pseudocode_generated"
            except (ValueError, KeyError, TypeError):
                pass
            store_record(folder, record)
    for binary, digest in binary_hashes.items():
        if sha256(reference_dir / binary) != digest:
            raise ValueError(f"Original binary changed during analysis: {binary}")
    return rows


def main():
    parser = argparse.ArgumentParser(description="Hash-pinned, cached, bounded Sven server analysis")
    parser.add_argument("--targets", type=Path, default=ROOT / "Documentation/development/sven-server/reverse-targets.json")
    parser.add_argument("--reference-dir", type=Path, default=ROOT / "steam-refs/sven")
    parser.add_argument("--cache", type=Path, default=ROOT / ".cache/sven-server-reverse")
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--disassembly-only", action="store_true")
    parser.add_argument("--timeout", type=float, default=30)
    args = parser.parse_args()
    if not 0 < args.timeout <= 300:
        parser.error("--timeout must be in (0, 300]")
    rows = analyze(json.loads(args.targets.read_text()), args.reference_dir.resolve(), args.cache.resolve(),
                   args.runtime, args.disassembly_only, args.timeout)
    for row in rows:
        print(json.dumps({"target": row["target"]["name"], "status": row["status"],
                          "cache_hit": row.get("cache_hit", False), "key": row["key"]}))
    return int(any(row["status"] == "failed" for row in rows))


if __name__ == "__main__":
    raise SystemExit(main())
