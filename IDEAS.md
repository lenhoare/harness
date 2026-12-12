# Soho ideas

## A feedback service for coding agents

Could a separate tool turn a large record of failed engineering work into the smallest useful next instruction? Make the input and output usable by other harnesses too.

The service could read the task, current diff, relevant definitions, compiler diagnostics, test output and earlier failed attempts. It should return a short observation tied to evidence, ideally a location, an expected result and the actual result. If the evidence is insufficient it should say what check would distinguish the remaining explanations.

For example, a Unicode matcher might get just this feedback.

> Matching a single f inside the ligature ﬀ returned index 0. Expected -1 because only complete original characters may match. Check the match end boundary.

### Ways to deliver it

- Start with a local filter that selects exact diagnostic lines. Keep the raw record available.
- Let a subscription-based controller such as Codex or Claude Code read the large record and return one concise hint through its normal supported tools. Qwen writes the implementation.
- Compare a lower-cost frontier model as a diagnostic reader. Luna is the recommended candidate to investigate later for improving error messages. Give it extensive diagnostic context and request a very short, evidence-based repair hint. A separate hosted reader would be optional and would need explicit authorization before sending repository material. No frontier API key should be required to run Soho.
- When existing logs are inconclusive, generate a new failing input locally. If two attempts fail the same way, identify what new evidence would justify another retry.

### How to evaluate it

Freeze the broken files and replay the same failures with raw logs, local extracts and model-generated hints. Judge patches using independent checks. Track successes, regressions, elapsed time through verification, intervention rate and tokens by model. Count uncached input, cache hits, reasoning and output separately where available. A short visible hint can still be expensive to produce. Test both terse diagnostics and noisy logs, keep holdout repositories, and record when the reader drops a decisive detail or invents one.

### First evidence

The [feedback comparison](RESEARCH.md#2026-12-12--feedback-selection-versus-diagnosis) suggests a small controller instruction can specify both what failed and what should remain untouched. A useful next experiment is to let the reader choose editable paths and expose the rest as read-only references. Score that separately from the effect of its written hint.
