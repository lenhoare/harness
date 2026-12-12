"""Paired ordering prompts, with an equal-length example control."""
from dataclasses import replace
import time

from run import CASES, ROOT, preflight, report, run

PROMPTS = {
    "original": "",
    "wording": "\nOrder the surviving events by increasing position of their final appearance in the input, even when a key first appeared earlier.",
    "adjacent": "\nExample: input keys [A, a, B] with payloads [1, 2, 3] must yield payloads [2, 3].",
    "interleaved": "\nExample: input keys [A, B, a] with payloads [1, 2, 3] must yield payloads [2, 3].",
}

CHECKS = """
from itertools import product
for n in range(6):
    for keys in product(('p', 'P', 'q', 'r'), repeat=n):
        original = [Event(k, i + 7) for i, k in enumerate(keys)]
        expected = [e for i, e in enumerate(original)
                    if not any(later.key.casefold() == e.key.casefold()
                               for later in original[i+1:])]
        trial = original.copy()
        assert compact(trial) == expected, keys
        assert trial == original, keys
"""


def main():
    root = ROOT / f".soho/ordering-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    case = CASES["dedup"]
    protocol = "\n".join(item.dependency for item in CASES.values())
    CASES.clear()
    CASES["dedup"] = replace(case, dependency=protocol, checks=case.checks + CHECKS)
    preflight(root)
    # Counterbalance position and immediate predecessor across each four blocks.
    orders = [(0, 1, 3, 2), (1, 2, 0, 3), (2, 3, 1, 0), (3, 0, 2, 1)]
    for repeat, order in enumerate(orders + orders[::-1]):
        for index in order:
            variant = list(PROMPTS)[index]
            run(root, "dedup", True, "extract", repeat,
                variant=variant, suffix=PROMPTS[variant])
    report(root)


if __name__ == "__main__":
    main()
