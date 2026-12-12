"""Offline controlled faults. All four checkers see the same function bodies."""
import argparse
import json
import statistics
from tempfile import TemporaryDirectory
from pathlib import Path
import time

from grade_languages import TSC, isolated
from run import ROOT
from ledger import START
from score import results

CASES = {
    "baseline": "fee(order.amount, 125, 3)",
    "missing_arg": "fee(order.amount, 125)",
    "string_rate": "fee(order.amount, '125', 3)",
    "typo": "fee(order.amunt, 125, 3)",
    "nullable": "fee(order.amount, order.rate, 3)",
    "swapped": "fee(order.amount, 3, 125)",
    "wrong_rate": "fee(order.amount, 12, 3)",
}
MODES = {
    "syntax": "/node --check trial.js",
    "inferred": TSC + " --allowJs --checkJs --noImplicitAny false --noEmit trial.js",
    "jsdoc": TSC + " --allowJs --checkJs --noEmit trial.js",
    "strict_ts": TSC + " --noEmit trial.ts",
}


def source(mode, expr):
    fee = "function fee(amount, bps, minimum)"
    charge = "function charge(order)"
    if mode == "jsdoc":
        fee = "/** @param {number} amount @param {number} bps @param {number} minimum */\n" + fee
        charge = "/** @param {{amount:number, rate:number|null}} order */\n" + charge
    if mode == "strict_ts":
        fee = "function fee(amount: number, bps: number, minimum: number)"
        charge = "function charge(order: {amount:number, rate:number|null})"
    return f"""{fee} {{
    return Math.max(minimum, Math.round(amount * bps / 10000));
}}
{charge} {{
    return {expr};
}}
console.log(charge({{amount: 16000, rate: null}}));
"""


def stale_callers(root):
    for language in ("JavaScript", "TypeScript"):
        ext, _, stale = START[language]
        timings = []
        caught = 0
        options = "--allowJs --checkJs --noImplicitAny false " if ext == "js" else ""
        cmd = TSC + " --noEmit " + options + f"ledger.{ext}"
        for row in results(root):
            if row["language"] != language or row["status"] != "pass":
                continue
            folder = root / row["folder"]
            fees = folder / f"fees.{ext}"
            caller = folder / f"ledger.{ext}"
            start = time.monotonic()
            result = isolated("TypeScript", [fees, caller], cmd)
            timings.append(time.monotonic() - start)
            result.check_returncode()
            with TemporaryDirectory() as tmp:
                outdated = Path(tmp) / caller.name
                outdated.write_text(stale)
                result = isolated("TypeScript", [fees, outdated], cmd)
                if result.returncode and b"error TS2554" not in result.stdout:
                    raise RuntimeError(result.stdout or result.stderr)
                caught += int(result.returncode != 0)
        if timings:
            print(language, f"caught {caught}/{len(timings)} stale callers,",
                  f"{statistics.mean(timings):.3f}s mean cold process check")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ledger", type=Path)
    args = parser.parse_args()
    if args.ledger:
        return stale_callers(args.ledger)
    root = ROOT / f".soho/types-{time.time_ns()}"
    root.mkdir(mode=0o700, parents=True)
    print(root, flush=True)
    print("case          syntax  inferred  jsdoc  strict_ts  observed (expected 200)")
    for name, expr in CASES.items():
        folder = root / name
        folder.mkdir()
        row = {}
        for mode, cmd in MODES.items():
            path = folder / ("trial.ts" if mode == "strict_ts" else "trial.js")
            path.write_text(source(mode, expr))
            result = isolated("TypeScript", [path], cmd)
            if result.returncode and b"error TS" not in result.stdout:
                raise RuntimeError(result.stderr or result.stdout)
            row[mode] = "caught" if result.returncode else "clear"
            (folder / mode).write_bytes(result.stdout + result.stderr)
            if name == "baseline" and result.returncode:
                raise RuntimeError(result.stdout)
            if mode == "syntax":
                runtime = isolated("JavaScript", [path], "/node trial.js")
                runtime.check_returncode()
                observed = runtime.stdout.decode().strip()
        print(f"{name:13} {row['syntax']:7} {row['inferred']:9} {row['jsdoc']:6} "
              f"{row['strict_ts']:10} {observed}", flush=True)
        with (root / "results.jsonl").open("a") as f:
            print(json.dumps(dict(case=name, observed=observed, **row)), file=f)


if __name__ == "__main__":
    main()
