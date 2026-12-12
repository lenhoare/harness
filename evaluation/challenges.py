"""Small independent contracts with separate feedback and scoring examples."""
from cases import Case

TASKS = {}
PROBES = {}


def task(name, signature, objective, reference, examples):
    # Each example is an expression plus a trusted expected result.
    def check(expr, result):
        return f"actual = {expr}\nassert actual == {result!r}, ({expr!r}, actual, {result!r})\n"
    PROBES[name] = examples[:2]
    TASKS[name] = Case(objective, f"def {signature}:\n    raise NotImplementedError\n",
                       "", "".join(check(*ex) for ex in examples[2:]), reference)


transitions = []
# Use fixed historical transitions in the system timezone database.
for zone, month, day, h1, h2, fold, expected in [
    ("Europe/London", 3, 31, 0, 3, 0, 7200),
    ("Europe/London", 10, 27, 1, 1, 1, 3600),
    ("America/New_York", 11, 3, 1, 1, 1, 3600),
    ("America/New_York", 3, 10, 4, 0, 0, -10800),
    ("UTC", 1, 1, 0, 2, 0, 7200),
]:
    def dt(hour, f):
        return (f"__import__('datetime').datetime(2024,{month},{day},{hour},"
                f"tzinfo=__import__('zoneinfo').ZoneInfo({zone!r}),fold={f})")
    expr = f"elapsed({dt(h1,0)}, {dt(h2,fold)})"
    transitions.append((expr, expected))

task("elapsed", "elapsed(start, end)",
     "Return elapsed real seconds between two timezone-aware Python datetimes, including across clock changes. Allow negative results.",
     "    from datetime import timezone\n    return (end.astimezone(timezone.utc)-start.astimezone(timezone.utc)).total_seconds()", transitions)

task("offset", "locate(text, needle)",
     "Return the first original Python string index where a whole substring casefolds to needle.casefold(), or -1. Empty needle matches at 0.",
     "    return next((i for i in range(len(text)+1) if any(text[i:j].casefold()==needle.casefold() for j in range(i,len(text)+1))), -1)", [
        ("locate('ßabc', 'A')", 1), ("locate('ß', 'ss')", 0),
        ("locate('ﬃx', 'x')", 1), ("locate('ßs', 'S')", 1),
        ("locate('Straße', 'SSE')", 4), ("locate('hello', 'LL')", 2),
        ("locate('', '')", 0), ("locate('½','x')", -1)])

task("rounding", "invoice(cents, basis_points)",
     "Return the integer fee in cents at the given nonnegative rate (10000 basis points = 100%). Round nearest, ties away from zero. Support arbitrary signed integer amounts.",
     "    return (1 if cents>=0 else -1)*((abs(cents)*basis_points+5000)//10000)", [
        ("invoice(-1, 5000)", -1), ("invoice(10**20+1, 10000)", 10**20+1),
        ("invoice(-3, 5000)", -2), ("invoice(-1, 100)", 0),
        ("invoice(10**40+7, 5000)", 5*10**39+4), ("invoice(50, 100)", 1)])

task("split", "split_lines(chunks)",
     "Consume an iterable of text chunks and return a list of lines without terminators. Recognize CRLF, CR and LF only. Suppress the extra empty line after a final terminator.",
     "    s=''.join(chunks).replace('\\r\\n','\\n').replace('\\r','\\n')\n    return s.removesuffix('\\n').split('\\n') if s else []", [
        ("split_lines(['x\\vy'])", ["x\vy"]), ("split_lines(['a\\r','\\n'])", ["a"]),
        ("split_lines(['a\\u2028b\\n'])", ["a\u2028b"]), ("split_lines([])", []),
        ("split_lines(iter(['\\r','','\\n\\r','z']))", ["","","z"]),
        ("split_lines(['a\\n\\n'])", ["a",""])])

task("merge", "merge(left, right)",
     "Return a new deep merged dict. Recursively merge dicts, otherwise right wins. The result must share no mutable objects with the inputs.",
     "    from copy import deepcopy\n    out=deepcopy(left)\n    for k,v in right.items():\n        out[k]=merge(out[k],v) if isinstance(out.get(k),dict) and isinstance(v,dict) else deepcopy(v)\n    return out", [
        ("(lambda x: merge({'a':x},{})['a'] is x)([])", False),
        ("(lambda x: merge({}, {'b':x})['b'] is x)([])", False),
        ("(lambda x: merge({'q':{'v':x}}, {'q':{}})['q']['v'] is x)([])", False),
        ("(lambda x: merge({}, {'k':[x]})['k'][0] is x)({})", False),
        ("merge({'a':{'b':1}}, {'a':{'c':2}})", {'a':{'b':1,'c':2}})])

task("prefix", "take_until(items, budget)",
     "From an iterator of positive integer costs, return the longest prefix list whose sum fits the nonnegative budget. Never consume an extra item once the budget is exhausted.",
     "    result=[]\n    while budget>0:\n        x=next(items,None)\n        if x is None or x>budget: break\n        result.append(x)\n        budget-=x\n    return result", [
         ("(lambda it:(take_until(it, 2), next(it,None)))(iter([2,4]))", ([2],4)),
         ("(lambda it:(take_until(it, 0), next(it,None)))(iter([9]))", ([],9)),
         ("(lambda it:(take_until(it, 3), next(it,None)))(iter([1,2,5,6]))", ([1,2],5)),
         ("(lambda it:(take_until(it, 0), next(it,None)))(iter([8,1]))", ([],8)),
         ("take_until(iter([2,5,1]),4)", [2]), ("take_until(iter([]),8)", [])])
