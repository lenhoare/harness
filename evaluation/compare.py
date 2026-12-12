"""One retry per strategy for each scored first-pass failure."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import time

from challenges import PROBES, TASKS
from run import ROOT, report, run, verify


def feedback(folder, case, probes):
    for expr, expected in probes:
        probe = replace(case, checks=f"print(repr({expr}))\n")
        result = verify(folder, probe)
        if result.returncode:
            return f"Verification failed. {expr} raised an error. Expected {expected!r}. Repair it."
        actual = result.stdout.decode().strip()
        if actual != repr(expected) and verify(folder, replace(
                case, checks=f"assert ({expr}) == {expected!r}\n")).returncode:
            return f"Verification failed. {expr} returned {actual[:200]}. Expected {expected!r}. Repair it."
    return "Verification failed. Repair it."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("collection", type=Path)
    args = parser.parse_args()
    root = ROOT / f".soho/compare-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    paths = args.collection.resolve()
    (root / "collection").write_text(str(paths))
    rows = map(json.loads, (paths / "results.jsonl").read_text().splitlines())
    failures = [r for r in rows if r["status"] == "failed"]
    if not failures:
        raise SystemExit("No failed patches")
    orders = [(0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1)]
    for i, row in enumerate(failures):
        name, repeat = row["case"], row["repeat"]
        folder = paths / f"{repeat}-{name}-True-False"
        trace, = (folder / ".soho").glob("*/trace.jsonl")
        base = TASKS[name]
        broken = replace(base, source=(folder / "worker.py").read_text())
        hint = feedback(folder, base, PROBES[name])
        print(name, hint, flush=True)
        trials = [
            ("continue", replace(broken, task=hint), trace),
            ("fresh", broken, None),
            ("regenerate", base, None),
            ("feedback", replace(broken, task=base.task + "\n" + hint), None),
        ]
        for idx in orders[i % len(orders)]:
            variant, fixture, history = trials[idx]
            run(root, name, True, False, repeat, variant=variant,
                fixture=fixture, history=history)
    report(root)


if __name__ == "__main__":
    main()
