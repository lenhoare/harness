"""Compare a two-module fee API migration across languages."""
import argparse
import json
from pathlib import Path
import subprocess
import time

from run import ROOT, SOHO

TASK = """Migrate the fee API from whole percentages to basis points. Change fee to accept (amount, bps, minimum), all signed 32-bit integers. Return the signed fee in cents. Round abs(amount)*bps/10000 to nearest cent, ties up, apply the minimum magnitude, then restore the sign. Zero amount always costs zero. Inputs satisfy abs(amount)<=2000000000, 0<=bps<=10000, 0<=minimum<=100. Preserve the net(amount) API and update it to subtract the new fee at 125 basis points with a 3 cent minimum. Keep module boundaries and existing export conventions. Use standard libraries only. No test or main function. Edit both files."""
START = {
    "Python": ("py", """def fee(amount, percent):
    return amount * percent // 100
""", """from fees import fee

def net(amount):
    return amount - fee(amount, 1)
"""),
    "JavaScript": ("js", """function fee(amount, percent) {
    return Math.trunc(amount * percent / 100);
}
module.exports = { fee };
""", """const { fee } = require('./fees');
function net(amount) {
    return amount - fee(amount, 1);
}
module.exports = { net };
"""),
    "TypeScript": ("ts", """export function fee(amount: number, percent: number): number {
    return Math.trunc(amount * percent / 100);
}
""", """import { fee } from './fees';
export function net(amount: number): number {
    return amount - fee(amount, 1);
}
"""),
    "Rust": ("rs", """pub fn fee(amount: i32, percent: i32) -> i32 {
    amount * percent / 100
}
""", """use crate::fees::fee;

pub fn net(amount: i32) -> i32 {
    amount - fee(amount, 1)
}
"""),
    "C++": ("hpp", """#pragma once
inline int fee(int amount, int percent) {
    return amount * percent / 100;
}
""", """#pragma once
#include "fees.hpp"
inline int net(int amount) {
    return amount - fee(amount, 1);
}
"""),
    "Go": ("go", """package main

func fee(amount, percent int32) int32 {
    return amount * percent / 100
}
""", """package main

func net(amount int32) int32 {
    return amount - fee(amount, 1)
}
"""),
}


def attempt(folder, language, prompt, history=None):
    ext = START[language][0]
    files = [f"fees.{ext}", f"ledger.{ext}"]
    cmd = [SOHO, "run", "--batch", prompt, *files]
    if history:
        cmd += ["--resume-batch", history.resolve()]
    start = time.monotonic()
    proc = subprocess.run(cmd, cwd=folder, capture_output=True)
    seconds = round(time.monotonic()-start, 3)
    (folder / "log").write_bytes(proc.stderr)
    trace, = (folder / ".soho").glob("*/trace.jsonl")
    events = list(map(json.loads, trace.read_text().splitlines()))
    if len(events) < 2:
        raise RuntimeError(proc.stderr.decode())
    assert events[0]["languages"] == [language]
    usage = events[1]["response"]["usage"]
    before = [(folder / file).read_bytes() for file in files]
    if proc.returncode == 0:
        subprocess.run(["git", "apply", "-"], cwd=folder, input=proc.stdout, check=True)
    changed = [f for f, old in zip(files, before) if (folder / f).read_bytes() != old]
    row = dict(language=language, folder=folder.name, seconds=seconds, changed=changed,
               model=events[0]["request"]["model"], output=usage["completion_tokens"],
               input=usage["prompt_tokens"], agent_ok=proc.returncode == 0)
    print(row, flush=True)
    return row


def collect(root, repeats, pair=False):
    langs = ["JavaScript", "TypeScript"] if pair else list(START)
    for i in range(repeats):
        for lang in (langs if i % 2 == 0 else reversed(langs)):
            ext, fees, ledger = START[lang]
            folder = root / f"{i}-{ext}"
            folder.mkdir()
            (folder / f"fees.{ext}").write_text(fees)
            (folder / f"ledger.{ext}").write_text(ledger)
            row = attempt(folder, lang, TASK)
            with (root / "attempts.jsonl").open("a") as f:
                print(json.dumps(row), file=f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repeat", type=int, default=2)
    parser.add_argument("--js-ts", action="store_true")
    args = parser.parse_args()
    directory = ROOT / f".soho/ledger-{time.time_ns()}"
    directory.mkdir(mode=0o700, parents=True)
    print(directory, flush=True)
    collect(directory, args.repeat, args.js_ts)
