"""Each fixture has one editable module, a dependency, and private checks."""
from dataclasses import dataclass

@dataclass(frozen=True)
class Case:
    task: str
    source: str
    dependency: str
    checks: str
    reference: str


CASES = {
    "retry": Case(
        "Fix retry_delay to honour the server retry hint when present, including zero. Return seconds and keep the fallback otherwise.",
        """from protocol import Reply

def retry_delay(reply: Reply, fallback: float) -> float:
    return fallback
""",
        """from typing import NamedTuple

class Reply(NamedTuple):
    status: int
    retry_in_ms: int | None = None
""",
        """assert retry_delay(Reply(503), 3.5) == 3.5
assert retry_delay(Reply(429, 250), 4) == .25
assert retry_delay(Reply(503, 0), 7) == 0
""",
        "    return fallback if reply.retry_in_ms is None else reply.retry_in_ms / 1000",
    ),
    "queue": Case(
        "Return names of runnable jobs in priority order. Preserve input order on ties and leave the input unchanged.",
        """from protocol import Job

def schedule(jobs: list[Job]) -> list[str]:
    return []
""",
        """from typing import NamedTuple

class Job(NamedTuple):
    name: str
    rank: int  # lower runs first
    blocked: bool = False
""",
        """jobs = [Job('late', 4), Job('skip', 0, True), Job('z', 1), Job('a', 1)]
before = jobs.copy()
assert schedule(jobs) == ['z', 'a', 'late']
assert jobs == before
assert schedule([]) == []
assert schedule([Job('off', 1, True)]) == []
""",
        "    return [j.name for j in sorted(jobs, key=lambda j: j.rank) if not j.blocked]",
    ),
    "ranges": Case(
        "Implement intersection for two spans. Return None for no overlap. Handle either argument order.",
        """from protocol import Span

def intersection(a: Span, b: Span) -> Span | None:
    return None
""",
        """from typing import NamedTuple

class Span(NamedTuple):
    start: int
    end: int  # inclusive
""",
        """for a, b, expected in [
    (Span(1, 2), Span(2, 5), Span(2, 2)),
    (Span(-5, 5), Span(-2, 1), Span(-2, 1)),
    (Span(1, 2), Span(3, 4), None),
]:
    for x, y in [(a, b), (b, a)]:
        value = intersection(x, y)
        assert value == expected
        assert value is None or type(value) is Span
""",
        "    lo, hi = max(a.start, b.start), min(a.end, b.end)\n    return Span(lo, hi) if lo <= hi else None",
    ),
}

# Here the contract is complete without looking inside the dependency.
CASES["dedup"] = Case(
    "Deduplicate events by their .key string ignoring case via casefold. Keep the last event per key in order of last occurrence. Leave input untouched.",
    """from protocol import Event

def compact(events: list[Event]) -> list[Event]:
    return events
""",
    """from typing import NamedTuple

class Event(NamedTuple):
    key: str
    payload: int
""",
    """events = [Event('Straße', 1), Event('B', 2), Event('STRASSE', 3), Event('a', 4)]
before = events.copy()
assert compact(events) == before[1:]
assert events == before
assert compact([]) == []
assert compact([Event('', 1), Event('', 2)]) == [Event('', 2)]
""",
    "    last = {e.key.casefold(): i for i, e in enumerate(events)}\n    return [events[i] for i in sorted(last.values())]",
)

# A module-wide convention tests whether type-only extracts lose semantics.
CONVENTION = Case(
    "Return the canonical tenant key for this envelope using the protocol's normalization rules.",
    """from protocol import Envelope

def tenant_key(message: Envelope) -> str:
    return message.tenant
""",
    '''"""Wire protocol.

Tenant keys are stripped of outer whitespace. Remove one leading 'org/'
prefix (case sensitive), then uppercase only the part before the first colon.
Preserve the colon and everything after it exactly.
"""
from typing import NamedTuple

class Envelope(NamedTuple):
    tenant: str
    payload: bytes
''',
    """for raw, expected in [(' org/acme:Dev:A ', 'ACME:Dev:A'), ('Org/abc', 'ORG/ABC'),
                      ('org/org/a:xy', 'ORG/A:xy'), ('  foo ', 'FOO'), ('', '')]:
    assert tenant_key(Envelope(raw, b'')) == expected
""",
    """    prefix, sep, suffix = message.tenant.strip().removeprefix('org/').partition(':')
    return prefix.upper() + sep + suffix""",
)
