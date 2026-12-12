"""Replay simple stop signals against completed local batches. No text is emitted."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re

from score import results
from stage import folder


def repetitions(text):
    words = re.findall(r"\w+", text.casefold())
    grams = Counter(tuple(words[i:i+8]) for i in range(len(words)-7))
    return max(grams.values(), default=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    counts = Counter()
    for root in args.runs:
        for row in results(root):
            if not row["batch"] or row["turns"] != 1:
                continue
            trace, = (folder(root, row) / ".soho").glob("*/trace.jsonl")
            response, = [e["response"] for e in map(json.loads, trace.read_text().splitlines())
                         if "response" in e]
            choice = response["choices"][0]
            text = choice["message"].get("reasoning_content") or ""
            category = ("truncated" if choice["finish_reason"] == "length"
                        else "passed" if row["status"] == "pass" else "other")
            counts["all", category] += 1
            repeated = repetitions(text)
            for threshold in (2, 3, 4):
                if repeated >= threshold:
                    counts[f"8 words x{threshold}", category] += 1
            for cap in (512, 1024, 2048):
                if row["output"] > cap:
                    counts[f"over {cap}", category] += 1
    print("signal       passed truncated other")
    for signal in ["all", "8 words x2", "8 words x3", "8 words x4", "over 512", "over 1024", "over 2048"]:
        print(f"{signal:12}", *(f"{counts[signal, key]:6}" for key in ("passed", "truncated", "other")))


if __name__ == "__main__":
    main()
