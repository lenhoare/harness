"""Offline replay against the scoring and feedback inputs together."""
from dataclasses import replace
from pathlib import Path
import sys

from challenges import TASKS, PROBES
from score import results
from run import verify


def recheck(root):
    count = 0
    for row in results(root):
        if row["status"] != "pass":
            continue
        name = row["case"]
        folder = root / f"{row['repeat']}-{name}-True-False{row.get('variant', '')}"
        case = TASKS[name]
        extra = "".join(f"assert ({expr}) == {value!r}\n" for expr, value in PROBES[name])
        result = verify(folder, replace(case, checks=case.checks + extra))
        if result.returncode:
            raise RuntimeError(f"{folder}: {result.stderr!r}")
        count += 1
    print(f"{root}: replayed {count} passing patches")


if __name__ == "__main__":
    for path in sys.argv[1:]:
        recheck(Path(path))
