"""Summarise a saved run without contacting the model."""
from collections import defaultdict
import json
from pathlib import Path
import sys


def report(root):
    groups = defaultdict(list)
    for line in (root / "results.jsonl").read_text().splitlines():
        row = json.loads(line)
        groups[row["batch"], row["context"], row.get("variant", "")].append(row)
    variants = any(key[2] for key in groups)
    print(("variant      " if variants else "") + "mode   imports  passed   total_s  decode_s   input  output  rejected")
    for (batch, context, variant), rows in sorted(groups.items()):
        label = context if isinstance(context, str) else ("yes" if context else "no")
        tokens = sum(r["input"] for r in rows)
        passed = sum(r["status"] == "pass" for r in rows)
        elapsed = sum(r["seconds"] for r in rows)
        decode = sum(r.get("generation_ms", 0) for r in rows) / 1000
        output = sum(r["output"] for r in rows)
        rejected = sum(r["rejected"] for r in rows)
        if variants:
            print(f"{variant:12}", end=" ")
        print(f"{'batch' if batch else 'loop':6} {label:7} "
              f"{passed:2}/{len(rows):<4} {elapsed:7.2f} {decode:9.2f} {tokens:7} {output:7} {rejected:9}")


if __name__ == "__main__":
    report(Path(sys.argv[1]))
