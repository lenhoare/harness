"""Collect two batch attempts per challenge, each in a fresh conversation."""
import argparse
from dataclasses import replace
import time

from challenges import PROBES, TASKS
from run import ROOT, preflight, run, verify


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--controls-only", action="store_true")
    args = parser.parse_args()
    root = ROOT / f".soho/challenges-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    preflight(root, TASKS)
    for name, case in TASKS.items():
        checks = "".join(f"assert ({expr}) == {value!r}\n" for expr, value in PROBES[name])
        result = verify(root / "controls" / name, replace(case, checks=checks))
        if result.returncode:
            raise RuntimeError(f"Probe failed for reference {name}: {result.stderr!r}")
    if not args.controls_only:
        for repeat in range(2):
            for name, case in TASKS.items():
                run(root, name, True, False, repeat, fixture=case)


if __name__ == "__main__":
    main()
