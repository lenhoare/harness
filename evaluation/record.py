"""Attach a controller's verification outcome to a real repository attempt."""
import argparse
import json
from pathlib import Path


def record(directory, task, stage, outcome, evidence, legacy_language=None):
    with (directory / "trace.jsonl").open() as trace:
        start = json.loads(next(trace))
        responses = [e for e in map(json.loads, trace) if "response" in e]
    if not responses:
        raise ValueError("No response to grade")
    if outcome == "pass" and not (directory / "changes.patch").is_file():
        raise ValueError("Cannot count a missing patch as a verified change")
    if legacy_language and "languages" in start:
        raise ValueError("Use the languages already recorded in this trace")
    row = dict(task=task, stage=stage, outcome=outcome, evidence=evidence,
               languages=start.get("languages", [legacy_language or "Unknown"]),
               model=start["request"]["model"], elapsed_ms=responses[-1]["elapsed_ms"],
               tokens=sum(e["response"]["usage"]["completion_tokens"] for e in responses))
    with (directory / "review.json").open("x") as review:
        print(json.dumps(row, indent=2), file=review)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("task")
    parser.add_argument("stage", choices=["initial", "repair", "guided"])
    parser.add_argument("outcome", choices=["pass", "fail", "partial"])
    parser.add_argument("evidence")
    parser.add_argument("--legacy-language", help="Label traces predating language metadata")
    args = parser.parse_args()
    record(**vars(args))
