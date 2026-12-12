"""Compare fixed generation ceilings on the same saved first-pass failures."""
import argparse
from dataclasses import replace
from pathlib import Path
import time

from challenges import PROBES, TASKS
from compare import feedback
from run import ROOT, run
from score import results
from stage import folder, repair

LIMITS = (512, 1024, 4096)


def summarize(root):
    rows = results(root)
    initial = results(Path((root / "collection").read_text()))
    failures = sum(row["status"] == "failed" for row in initial)
    base = sum(row["status"] == "pass" for row in initial)
    print("limit  continued  fallback  length  other_at_cap  tokens  repair_s  total_s  solved")
    for limit in LIMITS:
        trials = [r for r in rows if r["limit"] == limit]
        first = [r for r in trials if r["variant"].startswith("continue")]
        fresh = [r for r in trials if r["variant"].startswith("fallback")]
        passes = sum(r["status"] == "pass" for r in first)
        saved = sum(r["status"] == "pass" for r in fresh)
        if len(first) != failures or len(fresh) != failures - passes:
            print(limit, "incomplete")
            continue
        seconds = sum(r["seconds"] for r in trials)
        total = seconds + sum(r["seconds"] for r in initial)
        other_at_cap = sum(r["output"] == limit and not r["truncated"] and r["status"] != "pass"
                           for r in trials)
        fallback = f"{saved}/{len(fresh)}" if fresh else "n/a"
        print(f"{limit:5}  {passes}/{failures}        {fallback}       "
              f"{sum(r['truncated'] for r in trials):3}     {other_at_cap:5}       {sum(r['output'] for r in trials):5}    "
              f"{seconds:6.2f}   {total:6.2f}   {base+passes+saved}/{len(initial)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    source = args.directory.resolve()
    if args.report:
        return summarize(source)
    failures = [r for r in results(source) if r["status"] == "failed"]
    if not failures:
        raise SystemExit("No failed patches")
    root = ROOT / f".soho/budgets-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    (root / "collection").write_text(str(source))
    print(root, flush=True)
    for i, row in enumerate(failures):
        name, repeat = row["case"], row["repeat"]
        starter = folder(source, row)
        trace, = (starter / ".soho").glob("*/trace.jsonl")
        base = TASKS[name]
        hint = feedback(starter, base, PROBES[name])
        broken = replace(base, task=hint, source=(starter / "worker.py").read_text())
        offset = i % len(LIMITS)
        for limit in LIMITS[offset:] + LIMITS[:offset]:
            trial, current = run(root, name, True, False, repeat, fixture=broken,
                                 variant=f"continue{limit}", history=trace, limit=limit)
            if trial["status"] != "pass":
                repair(root, name, repeat, current, limit, f"fallback{limit}")
    summarize(root)


if __name__ == "__main__":
    main()
