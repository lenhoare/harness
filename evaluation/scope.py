"""Separate diagnosis from write access on two-file repairs."""
import argparse
from itertools import product
import json
from pathlib import Path
import subprocess
import time

from run import ROOT, SOHO, verify
from scope_cases import CASES
from score import results

# Post-hoc probes use different values from the original hidden checks.
BOUNDARIES = {
    "page": "page([4, 9], 0, 2) must return ([4, 9], None).",
    "paths": "strip_root('docs', 'docs') must return 'docs'.",
}

MODES = list(product((False, True), repeat=2))
ORDERS = [(0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1)]


def setup(folder, case):
    folder.mkdir(parents=True)
    (folder / "worker.py").write_text(case.worker)
    (folder / "protocol.py").write_text(case.protocol)


def controls(root):
    for name, case in CASES.items():
        folder = root / "controls" / name
        setup(folder, case)
        starter = verify(folder, case)
        if starter.returncode != 1 or b"AssertionError" not in starter.stderr:
            raise RuntimeError(f"Unexpected starter result {name}: {starter.stderr}")
        target = folder / case.target
        old, new = case.reference.split("|")
        target.write_text(target.read_text().replace(old, new))
        checked = verify(folder, case)
        if checked.returncode:
            raise RuntimeError(f"Reference failed {name}: {checked.stderr}")


def trial(root, name, scoped, hint, repeat, boundary=False):
    case = CASES[name]
    folder = root / f"{repeat}-{name}-{int(scoped)}-{int(hint)}"
    setup(folder, case)
    other = "worker.py" if case.target == "protocol.py" else "protocol.py"
    prompt = case.task + "\nObserved failure: " + case.symptom
    if hint:
        prompt += "\nDiagnosis: " + case.diagnosis
    if boundary:
        prompt += "\nBoundary example: " + BOUNDARIES[name]
    cmd = [SOHO, "run", "--batch", prompt, case.target]
    if scoped:
        cmd.append("--reference")
    cmd.append(other)
    before = (folder / other).read_bytes()
    start = time.monotonic()
    proc = subprocess.run(cmd, cwd=folder, capture_output=True)
    (folder / "log").write_bytes(proc.stderr)
    trace, = (folder / ".soho").glob("*/trace.jsonl")
    events = list(map(json.loads, trace.read_text().splitlines()))
    request = events[0]["request"]
    data = json.loads(request["messages"][1]["content"])
    assert data["files"] | data["read_only"] == {"worker.py":case.worker,"protocol.py":case.protocol}
    assert set(data["read_only"]) == ({other} if scoped else set())
    usage = events[1]["response"]["usage"]
    status = "agent"
    if proc.returncode == 0:
        subprocess.run(["git","apply","-"], cwd=folder, input=proc.stdout, check=True)
        checked = verify(folder, case)
        (folder / "verification").write_bytes(checked.stderr)
        status = "pass" if checked.returncode == 0 else "failed"
    changed = before != (folder / other).read_bytes()
    assert not (scoped and changed)
    row = dict(case=name, boundary=boundary, language="Python", scoped=scoped, hint=hint, repeat=repeat,
               status=status, seconds=round(time.monotonic()-start,3), other_changed=changed,
               input=usage["prompt_tokens"], output=usage["completion_tokens"],
               cached=usage["prompt_tokens_details"]["cached_tokens"])
    with (root / "results.jsonl").open("a") as out:
        print(json.dumps(row), file=out)
    print(row, flush=True)


def report(root):
    rows = results(root)
    print("scope hint  pass  other_edits  seconds  input  output")
    for scoped, hint in MODES:
        group = [r for r in rows if (r["scoped"],r["hint"])==(scoped,hint)]
        passed = sum(r["status"]=="pass" for r in group)
        print(scoped, hint, f"{passed}/{len(group)}",
              *(round(sum(r[k] for r in group),2) for k in ("other_changed","seconds","input","output")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--boundary", action="store_true", help="Run separate pagination and path example probes")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--controls-only", action="store_true")
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if args.report:
        report(args.report)
    else:
        kind = "scope-boundary" if args.boundary else "scope"
        root = ROOT / f".soho/{kind}-{time.time_ns()}"
        root.mkdir(mode=0o700, parents=True)
        print(root, flush=True)
        controls(root)
        if not args.controls_only:
            for repeat in range(args.repeat):
                for i, name in enumerate(BOUNDARIES if args.boundary else CASES):
                    for idx in ORDERS[(i+repeat)%4]:
                        trial(root, name, *MODES[idx], repeat, args.boundary)
            report(root)
