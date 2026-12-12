"""Replay real failures and separately measure stale-caller detection."""
import argparse
import json
from pathlib import Path
import shutil
import time

from ledger import TASK, START, ROOT, attempt
from ledger_grade import verify


def repair(root, parent, language, stale):
    ext, _, old_caller = START[language]
    folder = root / parent.name
    folder.mkdir()
    for module in ("fees", "ledger"):
        shutil.copy(parent / f"{module}.{ext}", folder)
    if stale:
        (folder / f"ledger.{ext}").write_text(old_caller)
    status, message = verify(folder, language)
    if status not in {"compile", "runtime", "behavior"}:
        raise RuntimeError(f"Expected a reproducible failure, got {status}: {message}")
    (folder / "before").write_text(message)
    history = None
    if not stale:
        history, = (parent / ".soho").glob("*/trace.jsonl")
    prompt = (TASK + "\n" if stale else "") + "Verification failed. Repair it.\n" + message
    row = attempt(folder, language, prompt, history)
    start = time.monotonic()
    final, detail = verify(folder, language) if row["agent_ok"] else ("agent", "")
    row.update(initial=status, status=final, verification_seconds=round(time.monotonic()-start, 3))
    (folder / "diagnostic").write_text(detail)
    print(f"{language}: {status} -> {final}", flush=True)
    with (root / "results.jsonl").open("a") as f:
        print(json.dumps(row), file=f)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--stale", action="store_true", help="Restore only the original caller in one verified patch per language")
    args = parser.parse_args()
    kind = "stale" if args.stale else "repair"
    root = ROOT / f".soho/ledger-{kind}-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    (root / "source").write_text(str(args.directory.resolve()))
    seen = set()
    for line in (args.directory / "results.jsonl").read_text().splitlines():
        row = json.loads(line)
        lang = row["language"]
        if args.stale:
            if lang in seen or row["status"] != "pass":
                continue
            seen.add(lang)
        elif row["status"] not in {"compile", "runtime", "behavior"}:
            continue
        repair(root, args.directory / row["folder"], lang, args.stale)


if __name__ == "__main__":
    main()
