"""Run both ledger modules in isolation and compare with an external oracle."""
import argparse
from itertools import product
import json
from pathlib import Path
import subprocess
import time

from grade_languages import TSC, isolated
from ledger import START

AMOUNTS = [0, 1, -1, 40, -40, 5, -5, 280, -280, 12345, -12345,
           214749, -214749, 1999999999, -1999999999, 2000000000, -2000000000]
VECTORS = list(product(AMOUNTS, [0, 1, 125, 1000, 5000, 9999, 10000], [0, 3, 100]))


def fee(amount, rate, minimum):
    units, fraction = divmod(abs(amount)*rate, 10000)
    sign = (amount > 0) - (amount < 0)
    return sign * max(units + (fraction >= 5000), minimum)


def driver(language):
    triples = json.dumps(VECTORS)
    literals = triples.replace("[", "{").replace("]", "}")
    if language == "Python":
        return "py", f"""import sys
sys.path.insert(0, '/work')
from fees import fee
from ledger import net
for x, b, m in {triples}:
    print(fee(x,b,m), net(x))
""", "python3 -I -S check.py"
    if language == "TypeScript":
        return "ts", f"""import {{fee}} from './fees';
import {{net}} from './ledger';
for (const [x,b,m] of {triples}) console.log(fee(x,b,m), net(x));
""", TSC + " check.ts"
    if language == "JavaScript":
        return "js", f"""const {{fee}} = require('./fees');
const {{net}} = require('./ledger');
for (const [x,b,m] of {triples}) console.log(fee(x,b,m), net(x));
""", "/node check.js"
    if language == "Rust":
        return "rs", f"""mod fees;
mod ledger;
fn main() {{
    for [x,b,m] in {triples} {{
        let f: i32 = fees::fee(x,b,m);
        let n: i32 = ledger::net(x);
        println!("{{}} {{}}", f, n);
    }}
}}
""", "/rust/bin/rustc -C linker=/usr/bin/gcc --edition=2021 check.rs -o /tmp/app"
    if language == "C++":
        return "cpp", f"""#include "fees.hpp"
#include "ledger.hpp"
#include <cstdio>
int main() {{
    int rows[][3] = {literals};
    int (*f)(int,int,int) = fee;
    int (*n)(int) = net;
    for (auto [x,b,m] : rows) std::printf("%d %d\\n", f(x,b,m), n(x));
}}
""", "g++ -std=c++20 -ftrapv check.cpp -o /tmp/app"
    return "go", f"""package main
func main() {{
    for _, v := range [][3]int32{literals} {{
        var f int32 = fee(v[0],v[1],v[2])
        var n int32 = net(v[0])
        println(f,n)
    }}
}}
""", "GOCACHE=/tmp/cache GOMAXPROCS=2 /usr/local/go/bin/go build -o /tmp/app fees.go ledger.go check.go"


def verify(folder, language):
    ext = START[language][0]
    suffix, code, step = driver(language)
    script = folder / f"check.{suffix}"
    script.write_text(code)
    compiled = language in ("C++", "Go", "Rust", "TypeScript")
    if language == "TypeScript":
        step += " && { echo BUILD_OK >&2; /node /tmp/check.js; }"
    elif compiled:
        step += " && { echo BUILD_OK >&2; /tmp/app" + (" 2>&1" if language == "Go" else "") + "; }"
    try:
        result = isolated(language, [folder / f"fees.{ext}", folder / f"ledger.{ext}", script], step)
    except subprocess.TimeoutExpired:
        return "timeout", "Timed out"
    stderr = result.stderr.decode(errors="replace")
    if result.returncode:
        if "bwrap:" in stderr or "not found" in stderr and result.returncode == 127:
            raise RuntimeError(stderr)
        status = "compile" if compiled and "BUILD_OK" not in stderr else "runtime"
        return status, (stderr.replace("BUILD_OK\n", "") + result.stdout.decode(errors="replace"))[:1200]
    rows = result.stdout.decode().splitlines()
    if len(rows) != len(VECTORS):
        return "output", f"Expected {len(VECTORS)} rows, received {len(rows)}"
    for args, line in zip(VECTORS, rows):
        x = args[0]
        if len(line.split()) != 2:
            return "output", f"Invalid result row {line[:100]}"
        for call, observed, expected in zip((f"fee{args}", f"net({x})"), line.split(),
                                             (fee(*args), x-fee(x,125,3)), strict=True):
            if observed != str(expected) and not (expected == 0 and observed == "-0"):
                return "behavior", f"{call} returned {observed}. Expected {expected}."
    return "pass", ""


def grade(root):
    rows = []
    for line in (root / "attempts.jsonl").read_text().splitlines():
        row = json.loads(line)
        folder = root / row["folder"]
        start = time.monotonic()
        status, detail = verify(folder, row["language"]) if row["agent_ok"] else ("agent", "")
        (folder / "diagnostic").write_text(detail)
        row.update(status=status, verification_seconds=round(time.monotonic()-start, 3))
        rows.append(row)
        print(folder.name, status, detail[:100], flush=True)
    (root / "results.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    grade(parser.parse_args().directory)
