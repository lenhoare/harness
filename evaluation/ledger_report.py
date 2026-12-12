"""Report paired ledger attempts and repairs without running the model."""
import argparse
from pathlib import Path

from ledger import START
from score import results


def report(root, repairs, stale):
    trials = results(root)
    variants = {}
    for path in (repairs, stale):
        if path is None:
            continue
        if Path((path / "source").read_text()).resolve() != root.resolve():
            raise ValueError(f"Unrelated trial directory: {path}")
        variants[path] = results(path)
    fixed = {r["folder"]: r for r in variants.get(repairs, [])}
    controls = {r["language"]: r for r in variants.get(stale, [])}
    langs = [lang for lang in START if any(r["language"] == lang for r in trials)]
    if set(langs) not in (set(START), set(START)-{"TypeScript"}, {"JavaScript","TypeScript"}):
        raise ValueError("Unknown language matrix")
    counts = {sum(r["language"] == lang for r in trials) for lang in langs}
    if len(counts) != 1 or not min(counts):
        raise ValueError("Incomplete matrix")
    print("language     first  final   patch_s  tokens   check_s   controlled repair")
    for lang in langs:
        rows = [r for r in trials if r["language"] == lang]
        n = len(rows)
        passed = sum(r["status"] == "pass" for r in rows)
        recovered = sum(fixed.get(r["folder"], {}).get("status") == "pass" for r in rows)
        ctrl = controls.get(lang)
        control = f"{ctrl['initial']} -> {ctrl['status']} in {ctrl['seconds']:.2f}s" if ctrl else "-"
        seconds = sum(r["seconds"] for r in rows)/n
        tokens = sum(r["output"] for r in rows)/n
        checks = sum(r["verification_seconds"] for r in rows)/n
        print(f"{lang:12} {passed}/{n}    {passed+recovered}/{n}    {seconds:6.2f}  "
              f"{tokens:7.1f}   {checks:6.3f}   {control}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--repairs", type=Path)
    parser.add_argument("--stale", type=Path)
    report(**vars(parser.parse_args()))
