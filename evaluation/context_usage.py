"""Offline per-request context accounting for local Soho traces."""
import argparse
import json
from math import ceil
from pathlib import Path

LOCAL = "http://127.0.0.1:8080/v1/chat/completions"


def requests(root):
    for path in root.rglob("trace.jsonl"):
        with path.open() as trace:
            header = None
            for line in trace:
                try:
                    record = json.loads(line)
                except json.JSONDecodeError:
                    if line.endswith("\n"):
                        raise
                    continue
                if header is None:
                    header = record
                    if header.get("url") != LOCAL:
                        break
                    ceiling = header["request"]["max_tokens"]
                    continue
                response = record.get("response")
                if response and "usage" in response:
                    usage = response["usage"]
                    prompt = usage["prompt_tokens"]
                    yield prompt, prompt + usage["completion_tokens"], prompt + ceiling


def report(root, window):
    rows = list(requests(root))
    if not rows:
        raise SystemExit("No completed local requests")
    print(f"{len(rows)} responses, comparison window {window:,} tokens")
    print("tokens                  median     p95     max   above window")
    for label, values in zip(("prompt", "prompt + output", "prompt + output cap"), zip(*rows)):
        ordered = sorted(values)
        median = ordered[ceil(len(rows)*.5)-1]
        p95 = ordered[ceil(len(rows)*.95)-1]
        print(f"{label:22} {median:7} {p95:7} {ordered[-1]:7} {sum(n>window for n in values):8}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, nargs="?", default=Path(".soho"))
    parser.add_argument("--window", type=int, default=32768)
    args = parser.parse_args()
    report(args.root, args.window)
