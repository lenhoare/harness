"""Try a fresh repair only after continuation fails its checks or produces no patch."""
import argparse
from dataclasses import replace
from pathlib import Path
import time

from challenges import PROBES, TASKS
from compare import feedback
from run import ROOT, run
from score import results


def folder(root, row):
    return root / f"{row['repeat']}-{row['case']}-True-False{row.get('variant', '')}"


def repair(root, name, repeat, current, limit=4096, variant="fallback"):
    case = TASKS[name]
    hint = feedback(current, case, PROBES[name])
    fixture = replace(case, source=(current / "worker.py").read_text())
    return run(root, name, True, False, repeat, variant=variant, fixture=fixture,
               suffix="\n" + hint, limit=limit)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("comparison", type=Path)
    comparison = parser.parse_args().comparison.resolve()
    root = ROOT / f".soho/stage-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    (root / "comparison").write_text(str(comparison))
    first = results(Path((comparison / "collection").read_text()))
    retries = [row for row in results(comparison) if row["variant"] == "continue"]
    if len(retries) != sum(r["status"] == "failed" for r in first):
        raise ValueError("Incomplete comparison")
    rows = first + retries
    for row in retries:
        if row["status"] != "pass":
            result, _ = repair(root, row["case"], row["repeat"], folder(comparison, row))
            rows.append(result)
    print(sum(r["status"] == "pass" for r in rows), "of", len(first),
          "passed in", round(sum(r["seconds"] for r in rows), 2), "seconds")


if __name__ == "__main__":
    main()
