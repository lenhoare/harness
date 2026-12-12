"""Replay saved patches against two ordering rules, without inference."""
from collections import Counter
from dataclasses import replace
import json
from pathlib import Path
import sys

from ordering import CHECKS, PROMPTS
from run import CASES, verify

# Updating a dict keeps the first insertion position for each key.
FIRST_POSITION = """
from itertools import product
for n in range(6):
    for keys in product(('p', 'P', 'q', 'r'), repeat=n):
        events = [Event(k, i + 7) for i, k in enumerate(keys)]
        expected = list({e.key.casefold(): e for e in events}.values())
        assert compact(events) == expected
"""


def diagnose(root):
    rows = list(map(json.loads, (root / "results.jsonl").read_text().splitlines()))
    case = CASES["dedup"]
    wrong = replace(case, checks=FIRST_POSITION)
    correct = replace(case, checks=case.checks + CHECKS)
    counts = {key: Counter() for key in PROMPTS}
    for row in rows:
        variant = row["variant"]
        folder = root / f"{row['repeat']}-dedup-True-extract{variant}"
        if row["status"] == "agent":
            result = "no_patch"
        elif verify(folder, correct).returncode == 0:
            result = "correct"
        elif verify(folder, wrong).returncode == 0:
            result = "first_position"
        else:
            result = "other"
        counts[variant][result] += 1
    for variant, count in counts.items():
        print(variant, dict(count))
    return counts


if __name__ == "__main__":
    diagnose(Path(sys.argv[1]))
