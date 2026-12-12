"""Verify saved local language trials in isolated build and test processes."""
import argparse
from itertools import product
import json
from pathlib import Path
import shutil
import subprocess
import time

from languages import STARTERS

TSC = "/node /typescript/bin/tsc --strict --skipLibCheck --pretty false --module commonjs --target ES2022 --noEmitOnError --outDir /tmp"
VECTORS = [list(xs) for n in range(6) for xs in product((-1, 0, 2), repeat=n)]
VECTORS += [[2147483647, 1, 5, -2147483648], [-2147483648, 0, -2147483648],
            [2147483647, 2147483647, 2, 8], [4, 3, 4, 1, 2, 3, 1]]


def expected(task, xs):
    if task == "last":
        return [x for i, x in enumerate(xs) if x not in xs[i+1:]]
    if task == "runs":
        starts = [i for i in range(len(xs)) if i == 0 or xs[i-1] >= xs[i]]
        return [j-i for i, j in zip(starts, starts[1:]+[len(xs)])]
    if task == "balance":
        return [i for i in range(len(xs)) if sum(xs[:i]) == sum(xs[i+1:])]
    raise ValueError(task)


def driver(language, task):
    size = {"last": 1, "runs": 100000, "balance": 100000}[task]
    pairs = [(json.dumps(xs), json.dumps(expected(task, xs))) for xs in VECTORS]
    pairs_json = json.dumps([[xs, expected(task, xs)] for xs in VECTORS])
    pairs_py = str([(xs, expected(task, xs)) for xs in VECTORS])
    if language == "Python":
        return f"""
import sys
sys.path.insert(0, '/work')
from worker import solve
for xs, want in {pairs_py}:
    original = xs.copy()
    assert solve(xs) == want and xs == original, original
assert len(solve([0]*100000)) == {size}
"""
    if language in ("JavaScript", "TypeScript"):
        return f"""
for (const [xs, want] of {pairs_json}) {{
    const before = JSON.stringify(xs);
    if (JSON.stringify(solve(xs)) !== JSON.stringify(want) || JSON.stringify(xs) !== before)
        throw Error(before);
}}
if (solve(Array(100000).fill(0)).length !== {size}) throw Error("large input");
"""
    def braces(arr):
        return "{" + arr[1:-1] + "}"
    if language == "Rust":
        cases = ",\n".join(f"(&{xs}, &{want})" for xs, want in pairs)
        return f"""
include!("worker.rs");
fn main() {{
    assert_eq!(solve(&vec![0;100000]).len(), {size});
    let cases: &[(&[i32], &[i32])] = &[{cases}];
    for &(xs, want) in cases {{ assert_eq!(solve(xs), want, "{{:?}}", xs); }}
}}
"""
    if language == "C++":
        cases = ",\n".join("{"+braces(xs)+","+braces(want)+"}" for xs, want in pairs)
        return f"""
#include "worker.cpp"
#include <utility>
int main() {{
    if (solve(std::vector<int>(100000)).size() != {size}) return 2;
    std::vector<std::pair<std::vector<int>,std::vector<int>>> tests = {{{cases}}};
    for (auto& [xs, want] : tests) {{
        auto original = xs;
        if (solve(xs) != want || xs != original) return 1;
    }}
}}
"""
    cases = ",\n".join("{"+braces(xs)+","+braces(want)+"}" for xs, want in pairs)
    return f"""
package main
import "slices"
func main() {{
    if len(solve(make([]int, 100000))) != {size} {{ panic("large input") }}
    for _, pair := range [][2][]int{{{cases}}} {{
        xs, want := pair[0], pair[1]
        original := slices.Clone(xs)
        if !slices.Equal(solve(xs), want) || !slices.Equal(xs, original) {{ panic("mismatch") }}
    }}
}}
"""


def grade(folder, language, task):
    ext, _ = STARTERS[language]
    worker = folder / ("worker." + ext)
    code = driver(language, task)
    script = folder / ("check." + ext)
    if language in ("JavaScript", "TypeScript"):
        code = worker.read_text() + "\n" + code
    script.write_text(code)
    steps = {
        "Python": "python3 -I -S check.py",
        "JavaScript": "/node check.js",
        "TypeScript": TSC + " check.ts && /node /tmp/check.js",
        "Rust": "/rust/bin/rustc -C linker=/usr/bin/gcc --edition=2021 check.rs -o /tmp/app && /tmp/app",
        "C++": "g++ -std=c++20 check.cpp -o /tmp/app && /tmp/app",
        "Go": "GOCACHE=/tmp/cache GOMAXPROCS=2 /usr/local/go/bin/go run worker.go check.go",
    }
    try:
        result = isolated(language, [worker, script], steps[language])
        (folder / "verification").write_bytes(result.stderr)
        return result.returncode == 0
    except subprocess.TimeoutExpired:
        (folder / "verification").write_text("Timeout")
        return False


def isolated(language, files, step):
    command = ["bwrap", "--die-with-parent", "--unshare-all", "--new-session",
               "--ro-bind", "/usr", "/usr", "--symlink", "usr/lib", "/lib",
               "--symlink", "usr/lib64", "/lib64", "--symlink", "usr/bin", "/bin",
               "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp", "--dir", "/work"]
    for file in files:
        command += ["--ro-bind", str(file.resolve()), "/work/" + file.name]
    if language == "Rust":
        sysroot = subprocess.check_output(["rustc", "--print", "sysroot"], text=True).strip()
        command += ["--ro-bind", sysroot, "/rust"]
    if language == "TypeScript":
        compiler = Path(__file__).resolve().parent / "node_modules/typescript"
        if not (compiler / "bin/tsc").exists():
            raise RuntimeError("Install the pinned compiler with npm ci --prefix evaluation")
        command += ["--ro-bind", str(compiler), "/typescript"]
    if language in ("JavaScript", "TypeScript"):
        command += ["--ro-bind", shutil.which("node"), "/node"]
    command += ["--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp",
                "--chdir", "/work", "/usr/bin/prlimit", "--cpu=15", "--fsize=67108864",
                "--", "/bin/sh", "-ec", step]
    return subprocess.run(command, capture_output=True, timeout=40)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    args = parser.parse_args()
    root = args.run
    rows = []
    for line in (root / "attempts.jsonl").read_text().splitlines():
        row = json.loads(line)
        start = time.monotonic()
        passed = row["agent_ok"] and grade(root / row["folder"], row["language"], row["case"])
        row["verification_seconds"] = round(time.monotonic() - start, 3)
        row["status"] = "pass" if passed else "failed" if row["agent_ok"] else "agent"
        rows.append(row)
        print(row["folder"], row["status"], flush=True)
    (root / "results.jsonl").write_text("".join(json.dumps(row)+"\n" for row in rows))


if __name__ == "__main__":
    main()
