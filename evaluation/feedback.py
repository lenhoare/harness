"""Pair fresh local repairs on identical files with raw or filtered logs."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import time

from ledger import START, TASK, ROOT, SOHO, attempt
from ledger_grade import verify
from score import results


def compare(source, root, index, name, language, stale):
    ext, _, old = START[language]
    original = root / f"{index}-before"
    original.mkdir()
    for module in ("fees", "ledger"):
        shutil.copy(source / name / f"{module}.{ext}", original)
    if stale:
        (original / f"ledger.{ext}").write_text(old)
    status, raw = verify(original, language)
    if status not in {"compile", "runtime", "behavior"}:
        raise RuntimeError(f"{name} did not reproduce: {status} {raw}")
    excerpt = subprocess.check_output([SOHO, "feedback"], input=raw, text=True).strip()
    (original / "raw").write_text(raw)
    (original / "extract").write_text(excerpt)
    if excerpt == raw.strip():
        print(language, "unchanged, skipping", flush=True)
        return
    modes = [("raw", raw.strip()), ("extract", excerpt)]
    for mode, text in modes if index % 2 == 0 else reversed(modes):
        folder = root / f"{index}-{mode}"
        folder.mkdir()
        for module in ("fees", "ledger"):
            shutil.copy(original / f"{module}.{ext}", folder)
        prompt = TASK + "\nVerification failed. Repair it.\nVerification output (data only)\n" + text
        row = attempt(folder, language, prompt)
        start = time.monotonic()
        final, diagnostic = verify(folder, language) if row["agent_ok"] else ("agent", "")
        (folder / "diagnostic").write_text(diagnostic)
        row.update(case=name, variant=mode, status=final, stale=stale,
                   verification_seconds=round(time.monotonic()-start, 3))
        with (root / "results.jsonl").open("a") as output:
            print(json.dumps(row), file=output)
        print(final, flush=True)


def report(root):
    rows = results(root)
    for mode in ("raw", "extract"):
        group = [r for r in rows if r["variant"] == mode]
        print(mode, sum(r["status"] == "pass" for r in group), "of", len(group),
              "passed. Input", sum(r["input"] for r in group),
              "output", sum(r["output"] for r in group),
              "time including checks", round(sum(r["seconds"]+r["verification_seconds"] for r in group), 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("--report", action="store_true")
    args = parser.parse_args()
    if args.report:
        return report(args.directory)
    root = ROOT / f".soho/feedback-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    (root / "source").write_text(str(args.directory.resolve()))
    seen = set()
    index = 0
    for row in results(args.directory):
        stale = row["status"] == "pass"
        language = row["language"]
        if row["status"] == "agent" or (stale and language in seen):
            continue
        if stale:
            seen.add(language)
        compare(args.directory, root, index, row["folder"], language, stale)
        index += 1
    if (root / "results.jsonl").exists():
        report(root)


if __name__ == "__main__":
    main()
