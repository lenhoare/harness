"""Compare one fresh repair attempt per feedback type on frozen ordering failures."""
import argparse
from dataclasses import replace
from itertools import permutations
import json
from pathlib import Path
import time

from ordering import CHECKS
from run import CASES, ROOT, report, run, setup, verify

# A separate alphabet and payload range keep the scoring examples private.
PROBE = """
from itertools import product
import json
for n in range(1, 5):
    for keys in product(('a', 'b', 'A'), repeat=n):
        events = [Event(k, i+1) for i, k in enumerate(keys)]
        latest = {k.casefold(): i for i, k in enumerate(keys)}
        expected = [events[i].payload for i in sorted(latest.values())]
        actual = [e.payload for e in compact(events.copy())]
        if actual != expected:
            print(json.dumps([keys, expected, actual]))
            raise SystemExit
"""


def feedback(folder, case):
    probe = verify(folder, replace(case, checks=PROBE))
    if probe.returncode or not probe.stdout:
        raise RuntimeError(f"Cannot reproduce failure in {folder}: {probe.stderr!r}")
    keys, expected, actual = json.loads(probe.stdout)
    return {
        "generic": "",
        "example": (f" Input keys {keys} with payloads {list(range(1, len(keys)+1))}"
                    f" returned {actual}; expected {expected}."),
        "diagnosis": (" The implementation keeps each key's first position."
                      " Repeated keys must move to their last position."),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controls-only", action="store_true",
                        help="Verify frozen failures and generate examples without inference")
    parser.add_argument("--silent", action="store_true",
                        help="Run only the original objective on each broken file, without feedback")
    args = parser.parse_args()
    root = ROOT / f".soho/recovery-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    failures = json.loads(Path(__file__).with_name("ordering_failures.json").read_text())
    base = CASES["dedup"]
    case = replace(base, dependency="\n".join(c.dependency for c in CASES.values()),
                   checks=base.checks + CHECKS)
    good = root / "reference"
    setup(good, replace(case, source=base.source.rsplit("\n", 2)[0] + "\n" + base.reference + "\n"))
    probe = verify(good, replace(case, checks=PROBE))
    if verify(good, case).returncode or probe.returncode or probe.stdout:
        raise RuntimeError("Reference failed verification")
    for i, (name, source) in enumerate(failures.items()):
        broken = replace(case, source=source)
        folder = root / "before" / name
        setup(folder, broken)
        if verify(folder, broken).returncode != 1:
            raise RuntimeError(f"Expected broken starter: {name}")
        hints = feedback(folder, broken)
        if args.controls_only:
            print(name, hints["example"])
            continue
        if args.silent:
            run(root, "dedup", True, "extract", i, fixture=broken, variant="silent")
            continue
        schedules = list(permutations(hints))
        order = schedules[i % len(schedules)]
        for variant in order:
            run(root, "dedup", True, "extract", i, fixture=broken, variant=variant,
                suffix="\nThe current implementation failed verification. Repair it." + hints[variant])
    if not args.controls_only:
        report(root)


if __name__ == "__main__":
    main()
