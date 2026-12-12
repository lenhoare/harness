"""Matched local coding tasks. No model-generated code runs during collection."""
import argparse
import json
import time

from run import ROOT, SOHO
import subprocess

STARTERS = {
    "Python": ("py", "def solve(xs):\n    return []\n"),
    "Rust": ("rs", "fn solve(xs: &[i32]) -> Vec<i32> {\n    vec![]\n}\n"),
    "JavaScript": ("js", "function solve(xs) {\n    return [];\n}\n"),
    "TypeScript": ("ts", "function solve(xs: number[]): number[] {\n    return [];\n}\n"),
    "C++": ("cpp", "#include <vector>\nstd::vector<int> solve(const std::vector<int>& xs) {\n    return {};\n}\n"),
    "Go": ("go", "package main\n\nfunc solve(xs []int) []int {\n    return []int{}\n}\n"),
}

TASKS = {
    "last": "Keep only the last occurrence of every distinct integer, preserving the order of the surviving positions.",
    "runs": "Return the lengths of all maximal strictly increasing contiguous runs, including singletons. Equality starts another run.",
    "balance": "Return all zero-based indices where the sum strictly to the left equals the sum strictly to the right. Intermediate sums may exceed signed 32-bit range.",
}


def collect(root, pair=False):
    langs = ["JavaScript", "TypeScript"] if pair else list(STARTERS)
    for i, (task, objective) in enumerate(TASKS.items()):
        for language in langs[i:] + langs[:i]:
            ext, source = STARTERS[language]
            folder = root / f"{task}-{ext}"
            folder.mkdir()
            file = f"worker.{ext}"
            (folder / file).write_text(source)
            prompt = ("Implement solve for a sequence of signed 32-bit integers xs, length 0 to 100000. "
                      + objective + " Do not mutate xs. Keep the signature. Standard library only. No main or tests.")
            start = time.monotonic()
            result = subprocess.run([SOHO, "run", "--batch", prompt, file],
                                    cwd=folder, capture_output=True)
            elapsed = time.monotonic() - start
            (folder / "log").write_bytes(result.stderr)
            trace, = (folder / ".soho").glob("*/trace.jsonl")
            events = list(map(json.loads, trace.read_text().splitlines()))
            assert events[0]["languages"] == [language]
            usage = events[1]["response"]["usage"]
            if not result.returncode:
                subprocess.run(["git", "apply", "-"], cwd=folder, input=result.stdout, check=True)
            row = dict(language=language, case=task, folder=folder.name, agent_ok=result.returncode==0,
                       model=events[0]["request"]["model"], seconds=round(elapsed,3),
                       output=usage["completion_tokens"], input=usage["prompt_tokens"])
            with (root / "attempts.jsonl").open("a") as f:
                print(json.dumps(row), file=f)
            print(row, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--js-ts", action="store_true")
    args = parser.parse_args()
    directory = ROOT / f".soho/languages-{time.time_ns()}"
    directory.mkdir(mode=0o700, parents=True)
    print(directory, flush=True)
    collect(directory, args.js_ts)
