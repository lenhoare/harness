"""Replay paired patches offline with additional cases and check the prompt controls."""
from dataclasses import replace
import json
from pathlib import Path
import sys

from run import verify
from scope_cases import CASES
from score import results

EXTRA = {
    "alias": """
for rec in [{}, {'label': 'x', 'nested': ({'inner': [1]},)}]:
    import copy
    before = copy.deepcopy(rec)
    out = relabel(rec, 'other')
    assert rec == before
    assert out == {**before, 'label':'other'}
    if 'nested' in out:
        out['nested'][0]['inner'].clear()
        assert rec == before
""",
    "page": """
from itertools import combinations
for count in range(7):
    for ids in combinations(range(1, 7), count):
        for size in (1, 2, 4, 7):
            seen = []
            cursor = 0
            for _ in range(len(ids)+1):
                rows, cursor = page(list(ids), cursor, size)
                seen.extend(rows)
                if cursor is None:
                    break
            assert seen == list(ids) and cursor is None
""",
    "windows": """
from itertools import combinations_with_replacement
for times in combinations_with_replacement((-2,-1.5,-1,0,1.25,1.5), 5):
    events = [(t,i+1) for i,t in enumerate(times)]
    for width in (0.25,0.5,1,2,3.25):
        assert peak(events,width) == max(sum(v for t,v in events if 0<=t-a<width) for a in times)
        assert range_sum(events,-1,-1+width) == sum(v for t,v in events if -1<=t<=-1+width)
""",
    "paths": """
from itertools import product
keys = [''.join(chars) for n in range(6) for chars in product('ab/',repeat=n)]
for root in ('a', 'b/', 'ab//', 'a/b/'):
    p = root.rstrip('/')+'/'
    assert local_names(keys,root) == [k[len(p):] if k.startswith(p) else k for k in keys]
""",
}


def audit(root):
    rows = results(root)
    groups = {}
    passed = 0
    for row in rows:
        name = row["case"]
        case = CASES[name]
        a, b = int(row["scoped"]), int(row["hint"])
        folder = root / f"{row['repeat']}-{name}-{a}-{b}"
        trace, = (folder / ".soho").glob("*/trace.jsonl")
        with trace.open() as f:
            request = json.loads(next(f))["request"]
        data = json.loads(request["messages"][1]["content"])
        assert data["files"] | data["read_only"] == {"worker.py":case.worker,"protocol.py":case.protocol}
        assert (case.diagnosis in data["task"]) == bool(b)
        assert set(data["files"]) == ({case.target} if a else {"worker.py","protocol.py"})
        if b:
            data["task"] = data["task"].replace("\nDiagnosis: "+case.diagnosis,"")
        data["files"].update(data.pop("read_only"))
        request["messages"][1]["content"] = data
        assert groups.setdefault(name, request) == request
        checked = verify(folder, replace(case, checks=case.checks + EXTRA[name]))
        if checked.returncode == 0:
            passed += 1
        elif row["status"] == "pass":
            print("Additional failure", folder, checked.stderr[:400])
    print(f"{len(rows)} prompts verified, {passed} patches passed extended checks")


if __name__ == "__main__":
    audit(Path(sys.argv[1]))
