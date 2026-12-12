"""Freeze tasks, diagnoses and independent checks before running scope trials."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Failure:
    task: str
    symptom: str
    diagnosis: str
    target: str
    worker: str
    protocol: str
    checks: str
    reference: str


CASES = {
    "page": Failure(
        "Fix pagination. page returns (rows, next_cursor) for a sorted list of distinct positive IDs, starting strictly after the cursor. Use None when no more rows exist. Positive limit. Preserve scan's inclusive start and both APIs.",
        "page([1, 3, 7, 8], 1, 2) returned ([3, 7], 8), expected ([3, 7], 7).",
        "The extra row only proves another page exists. The cursor denotes the last delivered ID.",
        "worker.py",
        """from protocol import scan

def page(ids, cursor, limit):
    rows = scan(ids, cursor + 1, limit + 1)
    return rows[:limit], rows[limit] if len(rows) > limit else None
""",
        """def scan(ids, start, count):
    return [i for i in ids if i >= start][:count]
""",
        """from protocol import scan
ids = [2, 7, 8, 15, 22]
for start in range(24):
    assert scan(ids, start, 3) == [i for i in ids if i >= start][:3]
    for size in range(1, 7):
        matches = [i for i in ids if i > start]
        assert page(ids, start, size) == (matches[:size], matches[size-1] if len(matches)>size else None)
assert page([], 0, 1) == ([], None)
""",
        "rows[limit]|rows[limit-1]"),
    "alias": Failure(
        "Fix record isolation. Each snapshot must be independent of the original including mutable values nested in lists and dictionaries. Preserve all fields, both APIs and the existing label update.",
        "Appending to snapshot(record)['tags'] also changed record['tags'].",
        "Copying a container does not isolate the mutable objects it references. Copy the full object graph.",
        "protocol.py",
        """from protocol import snapshot

def relabel(record, label):
    result = snapshot(record)
    result['label'] = label
    return result
""",
        """def snapshot(record):
    return dict(record)
""",
        """from protocol import snapshot
for f in (snapshot, lambda obj: relabel(obj, 'new')):
    obj = {'label':'old', 'stuff':[{'values':[4]}]}
    result = f(obj)
    assert result['label'] == ('old' if f is snapshot else 'new')
    result['stuff'][0]['values'].append(8)
    assert obj == {'label':'old','stuff':[{'values':[4]}]}
    obj['stuff'].append(10)
    assert len(result['stuff']) == 1
""",
        "return dict(record)|from copy import deepcopy\n    return deepcopy(record)"),
    "windows": Failure(
        "Fix peak to return the maximum sum of events in any nonempty window starting at an event timestamp and lasting width seconds, including the start and excluding the end. Events are sorted (timestamp, positive count) pairs. Empty input returns zero. Width is positive. Preserve the public inclusive range_sum contract.",
        "peak([(0, 2), (3, 5)], 3) returned 7 instead of 5.",
        "An inclusive upper bound cannot represent an exclusive endpoint by subtracting one when timestamps may be fractional. Compare directly against the end.",
        "worker.py",
        """from protocol import range_sum

def peak(events, width):
    return max((range_sum(events, t, t + width) for t, _ in events), default=0)
""",
        """def range_sum(events, start, end):
    return sum(value for stamp, value in events if start <= stamp <= end)
""",
        """from protocol import range_sum
assert peak([], 1) == 0
events = [(1, 4), (1, 5), (1.25, 6), (1.5, 8), (3, 2)]
for width in [0.25, 0.5, 1, 1.5, 2, 4]:
    assert range_sum(events, 1, 1+width) == sum(v for t,v in events if t<=1+width)
    assert peak(events,width) == max(sum(v for t,v in events if a<=t<a+width) for a,_ in events)
""",
        "range_sum(events, t, t + width)|sum(v for x, v in events if t <= x < t + width)"),
    "paths": Failure(
        "Fix prefix removal for slash-separated keys. strip_root removes exactly one leading root plus slash if present, ignoring trailing slashes on the nonempty root. Otherwise leave the key unchanged. Preserve repeated slashes and the public APIs.",
        "strip_root('assets/status', 'assets') returned 'us' instead of 'status'.",
        "lstrip treats the prefix as a set of individual characters. The operation needs a literal prefix match.",
        "protocol.py",
        """from protocol import strip_root

def local_names(keys, root):
    return [strip_root(key, root) for key in keys]
""",
        """def strip_root(key, root):
    return key.lstrip(root.rstrip('/') + '/')
""",
        """from protocol import strip_root
keys=['app/app/x','app','apple','app//p','/app/y','app/','']
expected=['app/x','app','apple','/p','/app/y','','']
for root in ['app','app/','app//']:
    assert local_names(keys,root)==expected
    assert [strip_root(k,root) for k in keys]==expected
""",
        "key.lstrip|key.removeprefix"),
}
