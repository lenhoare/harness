"""Score one-retry policies, charging each the same first-pass costs."""
from collections import defaultdict
import json
from pathlib import Path
import sys


def results(root):
    return [json.loads(line) for line in (root / "results.jsonl").read_text().splitlines()]


def score(root):
    initial = results(Path((root / "collection").read_text()))
    failures = {(r["case"], r["repeat"]) for r in initial if r["status"] == "failed"}
    strategies = defaultdict(dict)
    for row in results(root):
        key = row["case"], row["repeat"]
        trials = strategies[row["variant"]]
        if key not in failures or key in trials:
            raise ValueError(f"Unexpected trial {key}")
        trials[key] = row
    print("strategy      solved  wall_s  s/solve  retries by task")
    for name, trials in [("first", {}), *sorted(strategies.items())]:
        if name != "first" and trials.keys() != failures:
            print(name, "incomplete")
            continue
        rows = initial + list(trials.values())
        passed = sum(row["status"] == "pass" for row in rows)
        elapsed = sum(row["seconds"] for row in rows)
        per_pass = elapsed/passed if passed else float("inf")
        summary = " ".join(f"{task}-{i}={row['status']}" for (task, i), row in trials.items())
        print(f"{name:12} {passed:2}/{len(initial):<3} {elapsed:7.2f} {per_pass:8.2f}  {summary}")


if __name__ == "__main__":
    score(Path(sys.argv[1]))
