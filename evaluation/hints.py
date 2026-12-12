"""Replay short controller hints on the saved inputs of a feedback experiment."""
import argparse
import json
from pathlib import Path
import shutil
import time

from ledger import START, TASK, ROOT, attempt
from ledger_grade import verify
from score import results

HINTS = {
    "caller": "Only change the fee call in the ledger module. It still uses the old argument list. Preserve the existing indentation.",
    "conversion": "Only change the conversions of bps and minimum. Both are nonnegative i32 inputs. Convert each through u32 to u64 and keep all arithmetic unchanged.",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    root = ROOT / f".soho/hints-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    (root / "source").write_text(str(args.source.resolve()))
    for row in results(args.source):
        if row["variant"] != "raw":
            continue
        lang = row["language"]
        if not row["stale"] and (lang != "Rust" or row["case"] != "1-rs"):
            raise ValueError("No controller hint for this failure")
        ext = START[lang][0]
        index = row["folder"].split("-")[0]
        parent = args.source / f"{index}-before"
        folder = root / row["case"]
        folder.mkdir()
        for module in ("fees", "ledger"):
            shutil.copy(parent / f"{module}.{ext}", folder)
        hint = HINTS["caller" if row["stale"] else "conversion"]
        result = attempt(folder, lang, TASK+"\nVerification failed. Repair it.\n"+hint)
        start = time.monotonic()
        status, detail = verify(folder, lang) if result["agent_ok"] else ("agent", "")
        (folder / "diagnostic").write_text(detail)
        result.update(status=status, hint=hint, verification_seconds=round(time.monotonic()-start, 3))
        with (root / "results.jsonl").open("a") as out:
            print(json.dumps(result), file=out)
        print(status, flush=True)


if __name__ == "__main__":
    main()
