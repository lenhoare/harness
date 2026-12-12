"""Post-hoc Unicode probe experiment on a saved failed repair."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import time

from challenges import TASKS
from run import ROOT, run, verify

# Use different strings from all scoring cases. Compute the expected index
# independently by enumerating every whole substring of the original string.
PROBE = """
from itertools import product
import json
for size in range(1, 4):
    for symbols in product(('x', 'ﬀ', 'F'), repeat=size):
        text = ''.join(symbols)
        for needle in ('f', 'ff', 'x', 'fx'):
            expected = next((i for i in range(len(text))
                             if any(text[i:j].casefold() == needle.casefold()
                                    for j in range(i+1, len(text)+1))), -1)
            actual = locate(text, needle)
            if actual != expected:
                print(json.dumps([text, needle, expected, actual]))
                raise SystemExit
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("failed_offset_directory", type=Path)
    folder = parser.parse_args().failed_offset_directory
    case = TASKS["offset"]
    probe = replace(case, checks=PROBE)
    check = verify(folder, probe)
    if check.returncode or not check.stdout:
        raise SystemExit("No usable counterexample")
    text, needle, expected, actual = json.loads(check.stdout)
    hint = f"Verification failed. locate({text!r}, {needle!r}) returned {actual}. Expected {expected}. Repair it."
    root = ROOT / f".soho/boundary-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, hint, flush=True)
    (root / "source").write_text(str(folder.resolve()))
    fixture = replace(case, source=(folder / "worker.py").read_text())
    _, output = run(root, "offset", True, False, 0, variant="boundary",
                    fixture=fixture, suffix="\n" + hint)
    replay = verify(output, probe)
    if replay.returncode or replay.stdout:
        raise SystemExit("Still fails generated probes")
    print("All generated probes passed")


if __name__ == "__main__":
    main()
