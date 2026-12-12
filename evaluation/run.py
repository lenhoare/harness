"""Local factorial experiment. Run with python3 evaluation/run.py."""
import argparse
import itertools
import json
from pathlib import Path
import subprocess
import time

from cases import CASES, CONVENTION
from report import report

ROOT = Path(__file__).resolve().parents[1]
SOHO = ROOT / "target/debug/soho"


def verify(directory, case):
    command = [
        "bwrap", "--unshare-all", "--die-with-parent", "--new-session",
        "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--dir", "/work",
    ]
    for file in ("worker.py", "protocol.py"):
        command.extend(["--ro-bind", str(directory / file), "/work/" + file])
    command.extend(["--chdir", "/work", "--clearenv", "/usr/bin/prlimit", "--as=268435456", "--cpu=3", "--nproc=1", "--", "/usr/bin/python3", "-I", "-S", "-c",
                    "import sys; sys.path.insert(0, '/work')\nfrom worker import *\n" + case.checks])
    try:
        return subprocess.run(command, capture_output=True, timeout=4)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(command, 124, stderr=b"timeout")


def setup(directory, case):
    directory.mkdir(parents=True)
    (directory / "protocol.py").write_text(case.dependency)
    (directory / "worker.py").write_text(case.source)


def preflight(root, cases=None):
    for name, case in (CASES if cases is None else cases).items():
        directory = root / "controls" / name
        setup(directory, case)
        if verify(directory, case).returncode == 0:
            raise RuntimeError(f"{name} accepted unchanged input")
        (directory / "worker.py").write_text(case.source.rsplit('\n', 2)[0] + '\n' + case.reference + '\n')
        result = verify(directory, case)
        if result.returncode:
            raise RuntimeError(result.stderr.decode())


def run(root, name, batch, context, repeat, *, variant="", suffix="", fixture=None, history=None, limit=4096):
    case = fixture if fixture is not None else CASES[name]
    directory = root / f"{repeat}-{name}-{batch}-{context}{variant}"
    setup(directory, case)
    cmd = [SOHO, "run", case.task + suffix, "worker.py"]
    cmd.extend(["--max-tokens", str(limit)])
    if history is not None:
        cmd.extend(["--resume-batch", history])
    if batch:
        cmd.append("--batch")
    if context == "extract":
        cmd.append("--compact")
    if context:
        cmd.append("--imports")
    start = time.monotonic()
    result = subprocess.run(cmd, cwd=directory, capture_output=True)
    (directory / "log").write_bytes(result.stderr)
    trace, = (directory / ".soho").glob("*/trace.jsonl")
    events = list(map(json.loads, trace.read_text().splitlines()))
    usage = [e["response"]["usage"] for e in events if "response" in e]
    if not usage:
        raise RuntimeError(result.stderr.decode())
    status = "agent"
    if result.returncode == 0:
        subprocess.run(["git", "apply", "-"], input=result.stdout, cwd=directory, check=True)
        check = verify(directory, case)
        (directory / "verification").write_bytes(check.stderr)
        status = "pass" if check.returncode == 0 else "failed"
    row = dict(language="Python", case=name, batch=batch, context=context, repeat=repeat, status=status,
               seconds=round(time.monotonic()-start, 3), turns=len(usage),
               generation_ms=sum(e["response"].get("timings", {}).get("predicted_ms", 0) for e in events if "response" in e),
               output=sum(u["completion_tokens"] for u in usage),
               input=sum(u["prompt_tokens"] for u in usage),
               cached=sum(u["prompt_tokens_details"]["cached_tokens"] for u in usage),
               rejected=sum(e.get("message", {}).get("content", "").startswith("Rejected:") for e in events))
    row["limit"] = limit
    row["truncated"] = any(e["response"]["choices"][0]["finish_reason"] == "length" for e in events if "response" in e)
    if variant:
        row["variant"] = variant
    with (root / "results.jsonl").open("a") as f:
        print(json.dumps(row), file=f)
    print(row, flush=True)
    return row, directory


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=[*CASES, "tenant"], action="append")
    parser.add_argument("--compact", action="store_true", help="Compare full and extracted shared protocol types in batch mode")
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    root = ROOT / ".soho" / f"eval-{time.time_ns()}"
    print(root, flush=True)
    root.mkdir(mode=0o700, parents=True)
    if args.case and "tenant" in args.case:
        CASES = {"tenant": CONVENTION, **dict(reversed(CASES.items()))}
    if args.compact:
        from dataclasses import replace
        protocol = "\n".join(case.dependency for case in CASES.values())
        for name, case in CASES.items():
            CASES[name] = replace(case, dependency=protocol)
    preflight(root)
    if not args.controls_only:
        modes = list(itertools.product([True, False], [False, True]))
        if args.compact:
            modes = [(True, "full"), (True, "extract")]
        for repeat in range(args.repeat):
            for i, name in enumerate(args.case or CASES):
                offset = (repeat+i) % len(modes)
                for batch, context in modes[offset:] + modes[:offset]:
                    run(root, name, batch, context, repeat)
        report(root)
