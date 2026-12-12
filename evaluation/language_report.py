"""Only aggregate complete matched trials. Keep repository work separate."""
from collections import defaultdict
import json
from pathlib import Path
import sys

from languages import STARTERS, TASKS


def report(roots):
    records = defaultdict(list)
    expected = None
    models = set()
    for root in roots:
        rows = list(map(json.loads, (root / "results.jsonl").read_text().splitlines()))
        if expected is None:
            langs = {r["language"] for r in rows}
            if langs not in (set(STARTERS), set(STARTERS)-{"TypeScript"}, {"JavaScript","TypeScript"}):
                raise ValueError("Unknown language matrix")
            expected = {(language, task) for language in langs for task in TASKS}
        if len(rows) != len(expected) or {(r["language"], r["case"]) for r in rows} != expected:
            raise ValueError(f"Incomplete or incompatible matrix: {root}")
        for row in rows:
            models.add(row["model"])
            records[row["language"]].append(row)
    if len(models) != 1:
        raise ValueError("Choose matched trials from one model")
    print("language      passed   mean_s   output/task   check_s/task")
    for language, rows in records.items():
        n = len(rows)
        passed = sum(r["status"] == "pass" for r in rows)
        seconds = sum(r["seconds"] for r in rows) / n
        tokens = sum(r["output"] for r in rows) / n
        check = sum(r["verification_seconds"] for r in rows) / n
        print(f"{language:12} {passed:2}/{n:<3} {seconds:8.2f} {tokens:13.1f} {check:14.2f}")


if __name__ == "__main__":
    report(list(map(Path, sys.argv[1:])))
