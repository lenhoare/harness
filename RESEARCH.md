# Soho field notes

## 2026-12-12 · Ruby on localhost, qwen4-35b-a3b

Single observations in chronological order. Timings are wall time from the request loop. No remote spend. IDs refer to local .soho traces.

| Run | Observation |
|---|---|
| 1797085682352690558 | Synthetic subtract fix passed in 3.13 s. Second turn reused 392/407 prompt tokens and generated 155 tokens. |
| 1797085694940159035 | Writing edit tests exhausted six turns in 23.46 s. Initial patch assumed an invalid Files constructor. Later edits changed a helper and its callers to mutable references. Files was defined outside the supplied file. |
| 1797085743478277795 | With the type alias explained and one batch requested, four tests arrived in 15.57 s. Rust E0618 caught a variable shadowing the helper. Controller renamed the helper, simplified construction and changed the overlap case to aaa vs aa, which cannot match twice without overlap. |
| 1797085771330090447 | Same subtract fixture after requesting a single sentence under 25 words. Passed in 1.28 s. Second turn reused 368/383 tokens and generated 15. First turn had a warm prefix so total times are not directly comparable. |
| 1797085778086658116 | One test added against existing helpers in 3.94 s. Accepted unchanged. Formatting, all five tests and Clippy passed. |

Next experiment: compare batch and multi-turn on identical snapshots and instructions, with hidden tests. Log time to verified patch, rejected edits, generated tokens and controller corrections. Separate cold and warm prefix runs. The first test-writing runs changed both context and execution mode so they cannot isolate either effect.

## 2026-12-12 · Read-only context and first-batch edits

Local Ruby, one attempt per cell per run. Across eval-1797085927192732417 and eval-1797085969966224606, all 12 attempts with imports passed on retry, queue and ranges. All 12 without imports failed. These are three deliberately underspecified tasks repeated across modes and runs. The missing files establish the exact attributes, units, sorting and interval conventions. For example a patch tried retry_after and retry_after_ms, while the actual name was retry_in_ms.

The first three-case run spent 3.86 s and 406 output tokens in batch with imports and 4.85 s and 501 tokens in loop with imports. Without imports, the corresponding totals were 14.87 s / 1765 and 13.57 s / 1623. Cache warmth varied. Use the times as observations, not stable speedups.

The four-case run added dedup with a complete prompt. Three of four dedup attempts passed. The loop without imports preserved first-seen order instead of last occurrence. Its time overlapped a separate Ruby request so exclude it from timing comparisons. On the isolated repeat eval-1797086022788593510, both modes without context passed. Loop with context claimed a change without calling edit. Soho rejected the empty result. Added one bounded reminder for unchanged files in loop mode. Keep batch opt-in until broader tasks establish when a second turn is useful.

Self-development: Ruby wrote all six context parser tests in one batch (1797086005777558031), accepted unchanged.

Follow-up eval-1797086052372185558 on dedup: both batch attempts passed and both loop attempts failed verification. Neither loop needed the unchanged-file reminder, so its effectiveness remains unmeasured. Across all three dedup runs, batch passed 6/6 and loop passed 2/6. This is a single task with repeated samples.

## 2026-12-12 · Compact references

Batch comparisons with two repetitions in opposite order, using a shared 420-byte protocol module. Run eval-1797086285355545811.

| Reference | Passed | Input tokens | Generated tokens | Decode seconds | Total seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 8/8 | 3914 | 1394 | 9.10 | 12.43 |
| Extract | 6/8 | 3146 | 1487 | 9.57 | 11.72 |

Both extract failures were dedup. Both retained first-seen key order. The ordering rule was still in the prompt, so this does not establish that missing context caused those failures. No default change. The four tasks share the same small synthetic schema and cache warmth varied.

In eval-1797086318404570735, a separate tenant task placed its normalization rules in a module docstring. Both full runs passed. Both type-only attempts explicitly declined to guess the missing rules. With docstring retention in eval-1797086348455217326 both modes passed twice. Compact prompts took 435 tokens vs 563 full.

Rust trial .soho/rust-1797086334 used the implementation of src/edit.rs without existing tests. The task was to add a malformed JSON regression test with src/main.rs as reference. Both patches passed cargo test in the copied workspace. Full used 3271 input, 592 output, 4.18 s decode, 8.27 s to response. Extract used 722 input, 683 output, 4.54 s decode, 5.41 s to response. Each had 280 cached tokens. Most of the gain was prompt processing. One pair cannot establish general effectiveness. Integrated the full version into the existing tests because it used the Files alias and compared the whole map.

Next hypothesis: a concise distinguishing example may help ordering tasks more than an unrelated type declaration. Evaluate independently of extraction.

## 2026-12-12 · Distinguishing examples

Run ordering-1797086779194285208. Same compact prompt context, tools and batch mode, eight trials per variant. Both examples used payloads [1, 2, 3] with expected output [2, 3]. Both added 33 input tokens. An implementation keeping the last value in the first position passes [A, a, B] but fails [A, B, a]. The wording variant added 24 tokens spelling out how to order survivors.

| Prompt | Passed | Wall seconds | Output tokens | Wall seconds per pass |
|---|---:|---:|---:|---:|
| Original | 5/8 | 19.84 | 2873 | 3.97 |
| Clearer wording | 6/8 | 12.73 | 1858 | 2.12 |
| Adjacent example | 7/8 | 21.38 | 2949 | 3.05 |
| Interleaved example | 8/8 | 31.42 | 4360 | 3.93 |

All six failures matched the first-position rule on every one of 1,365 generated sequences. The score includes the previous Unicode, empty-key and mutation checks. Wall seconds per pass includes time spent on failures but no correction or review costs. The example that distinguishes the rules yielded the most passes, but cost more generation than clearer wording. There is only one task and one more pass than the matched example control. No default prompt change. A useful next comparison is clearer wording first, then a concrete failing example on verified failure, across new tasks with different failure modes.

## 2026-12-12 · Repairing the six ordering failures

Six frozen runs from ordering-1797086779194285208, five distinct broken files, one underlying error. Each fresh batch received the base task, the broken worker and the same compact dependency. No prior trajectory. Trial recovery-1797087720558936971 rotated the three feedback styles through all six orders. Follow-up recovery-1797087785075050974 tried the base objective alone.

| Added information | Passed | Wall seconds | Output tokens |
|---|---:|---:|---:|
| Verification failed, repair it | 6/6 | 18.20 | 2207 |
| Failure plus generated counterexample | 6/6 | 19.73 | 2274 |
| Failure plus diagnosis | 6/6 | 21.41 | 2668 |
| None (separate control) | 6/6 | 18.84 | 2296 |

The probe found keys a,b,a returning payloads 3,2 instead of 2,3 on every broken starter. Scoring retained the independent 1,365 sequences and original hidden checks. All 24 repairs passed on the first attempt. Wall time includes verification and excludes preparing feedback. No evidence here that a detailed explanation was necessary. Small timing differences are inconclusive. This does not isolate context reset from seeing a concrete implementation, or test other errors. Next compare fresh repair with continued history and regeneration on a broader set of first-pass failures before choosing an automatic retry policy.

## 2026-12-12 · Fresh context versus continuation

Collection challenges-1797087953633717127 and comparison compare-1797088017595744634. Two independent batches each for elapsed time across clock changes, Unicode offsets, signed exact rounding, line splitting, recursive dictionary merge and iterator consumption. Eight of twelve passed. Four failed patches covered three tasks, including two iterator failures. One fresh Unicode probe was revised to expose the observed expansion bug before retries. Probe inputs were separate from grading inputs.

| One-retry strategy | Repaired | Retry seconds | Total solved | Total seconds |
|---|---:|---:|---:|---:|
| No retry | — | 0 | 8/12 | 52.20 |
| Continue with failing probe | 3/4 | 28.24 | 11/12 | 80.44 |
| Fresh broken file with probe | 3/4 | 73.39 | 11/12 | 125.59 |
| Fresh broken file alone | 1/4 | 24.73 | 9/12 | 76.93 |
| Regenerate starter | 0/4 | 18.88 | 8/12 | 71.08 |

Verified the four restored message histories against original traces and checked matching feedback. Replayed all 15 passing patches against grading and probe inputs together. Timing includes grading, excludes preparing feedback. On elapsed time the fresh feedback arm hit the 4096-token cap after 33.33 s. Excluding that pair, fresh feedback took 40.07 s for three repairs and continuation took 22.45 s for two. The remaining continuation failure still read from an iterator with an initial zero budget. Without feedback the model called both the timezone and Unicode implementations correct.

This small study does not establish a universal reset policy. Continuing with a counterexample was the cheapest route to 11 passes here, though first passes alone had the best throughput. The two feedback strategies missed different cases. Test a bounded fresh fallback on actual failed continuations before automating it.

## 2026-12-12 · Staged retries, token ceilings and stopping signals

Reused the real failed continuation from compare-1797088017595744634. In stage-1797089231036211691 the fresh fallback took 5.16 s and still advanced the iterator with zero budget. The original staged pipeline ended at 11/12 in 85.60 s. The earlier independent fresh success had started from a different file.

Run budgets-1797089263773827064 replayed the four failed first-pass batches in challenges-1797087953633717127. For each failure the three continuation requests matched apart from max_tokens. This is a total generation cap including tool arguments. Each unsuccessful continuation got one fresh fallback at the same limit, using the latest file and a new probe if available. Each row includes the same 52.20 s for the original twelve attempts.

| Cap | Continuations passed | Fresh passed | Explicit length stops | Other failures at cap | Total seconds | Solved |
|---|---:|---:|---:|---:|---:|---:|
| 512 | 0/4 | 0/4 | 7 | 1 | 85.26 | 8/12 |
| 1024 | 1/4 | 0/3 | 5 | 1 | 103.03 | 9/12 |
| 4096 | 3/4 | 0/1 | 1 | 0 | 142.27 | 11/12 |

Both other at-cap failures returned malformed edits rejected by Soho. Four passing patches passed offline replay with scoring checks and probes together. At 4096 the fresh fallback alone consumed 34.75 s. The same limit without that fallback scored 11/12 in 107.52 s. These are single draws on four failures, including two versions of one iterator problem. The Unicode continuation passed at 1024 in 381 tokens and failed at 4096 in 1974 tokens. Sampling variation and cache warmth limit causal interpretation.

Ruby streamed separate reasoning deltas. Offline on the earlier 28 challenge and comparison responses, repeating an eight-word sequence three times flagged the single length stop but also two passing edits. Four repeats missed the cutoff and still flagged one pass. Nine of 15 passing responses exceeded 512 tokens. Keep 4096 as the default. No live repetition interrupt.

Post-hoc run boundary-1797089444619736304 revisited the 4096 Unicode continuation. The existing probes passed, so the generic fallback had no new evidence and exhausted 4096 tokens. A new enumerator found that the ligature ﬀ incorrectly matched a single f. With this counterexample a fresh repair passed the original checks and all 156 generated inputs in 8.92 s (1143 tokens). This is a separate exploratory result. Test requiring new evidence before a second retry on unseen failures.

## 2026-12-12 · First language comparison

Local Qwen4-35B-A3B, languages-1797089689335528944. Same three objectives in each language, one batch per objective with no retry. Tasks were retaining last occurrences, computing increasing run lengths and finding equal left/right sums. Each patch faced 368 small input checks and a separate length check on 100,000 zeros. These are three tasks, not 1,107 independent engineering decisions. Rust's initial linker failure was a missing sandbox symlink. Specifying GCC as linker allowed the same code to pass.

| Language | First passes | Mean seconds to patch | Mean output tokens | Mean seconds to check |
|---|---:|---:|---:|---:|
| Python | 3/3 | 2.08 | 241 | 0.03 |
| Go | 3/3 | 2.18 | 283 | 2.14 |
| JavaScript | 3/3 | 2.37 | 301 | 0.03 |
| C++ | 3/3 | 2.55 | 316 | 0.58 |
| Rust | 3/3 | 3.24 | 417 | 0.15 |

No correctness ranking yet. This sample only measures small integer sequence functions. Compiler and runtime startup costs vary, and Go had a cold build cache. Track larger repository edits, tests, failure recovery and controller intervention separately before drawing language-selection conclusions.

### Real Rust edits

- Source language classifier, 1797089601995147541. First attempt passed after controller added tests and wired it into Soho.
- Line-ending diagnostics, 1797089629773828294. The initial edit blamed the file for CRLF even when only the search text used it. Restoring the conversation and passing raw Cargo failure output (1797089648067416759) fixed the initial test. A new mixed-file test exposed an incorrect whole-file assumption. A fresh guided repair (1797089671389593097) used neutral wording and passed. Controller edited punctuation. The tool still rejects inexact edits without modifying files.

## 2026-12-12 · Two-file fee migration

Run ledger-1797090274188899982. Each language had two fresh attempts, in reversed order on the second round. All ten changed both files. Each solution was graded against 357 combinations of signed amounts, rates and minimums. Timings below are CLI time to patch, excluding grading.

| Language | First pass | After diagnostic retry | Mean seconds | Mean output tokens |
|---|---:|---:|---:|---:|
| Python | 2/2 | 2/2 | 4.04 | 532.5 |
| JavaScript | 2/2 | 2/2 | 4.81 | 682.5 |
| C++ | 2/2 | 2/2 | 5.02 | 719 |
| Rust | 1/2 | 2/2 | 5.32 | 772 |
| Go | 2/2 | 2/2 | 5.99 | 680 |

Rust rejected an unsupported signed-to-unsigned From conversion. With the compiler diagnostic in its original conversation, Qwen repaired both conversions in 4.06 seconds (ledger-repair-1797090357246544398). Only one natural failure limits the comparison. In a separate spot check, all ten final migrations and the four successful first control repairs passed 200 additional seeded inputs.

### Controlled caller regression

Run ledger-stale-1797090361502536829. Restored the old caller in one verified solution per language. Rust, C++ and Go caught the arity error at compile time. Python raised a TypeError when the caller ran. JavaScript continued and the output checker caught a wrong result. Four of five corrected the caller in one try. Go supplied the right expression but searched with a tab in a four-space fixture. This counts against end-to-end success, with a separate edit failure label. The fixture was not gofmt formatted. In follow-up indent-1797090435318300066, replaying the rejection with a unique-line diagnostic produced a passing caller-only patch in 73 tokens (1.06 s). This was a post-hoc trial. Keep first-attempt scores unchanged.

## 2026-12-12 · JavaScript and TypeScript

Ruby, same task descriptions and fresh batches. Run languages-1797090675434892646 covered three integer sequence functions. Run ledger-1797090687566684799 repeated one two-file API migration three times. All twelve first attempts passed. Only four distinct task descriptions were exercised.

| Language | Functions passed | Seconds to patch | Ledger passed | Seconds to patch | Ledger check seconds |
|---|---:|---:|---:|---:|---:|
| JavaScript | 3/3 | 1.95 | 3/3 | 7.73 | 0.033 |
| TypeScript | 3/3 | 2.08 | 3/3 | 5.69 | 0.392 |

Ledger modules used CommonJS exports in JS and typed exports compiled to CommonJS in TS. Unseeded samples, differing source syntax and a small suite limit inference about coding proficiency. A separate no-emit strict check of the passing TypeScript pairs averaged about 0.32 s per new compiler process.

In ledger-stale-1797090728708000416, TypeScript caught the outdated caller at compile time, and Qwen repaired only the caller in 2.48 s and 236 output tokens. JS ran with the wrong result at net(1). The behavioral test enabled a repair in 6.52 s and 765 tokens touching both files. One repair per language. On all three stale pairs strict TS caught 3/3 and unannotated checkJs with implicit any allowed caught 0/3.

Offline probe types-1797090730970546222 used identical function bodies with six hand-picked faults plus a clean control. Strict TypeScript and strict checkJs with JSDoc both detected a missing argument, string rate, property typo and nullable rate. Neither detected swapped numeric arguments or an incorrect numeric rate. Node syntax checking and the unannotated checkJs configuration caught none of these six. One string rate happened to yield the expected number at runtime due to coercion. This fixture intentionally exercises type contracts and cannot estimate population-wide defect rates.

Working preference for new multi-module Node work delegated to Qwen is strict TypeScript plus behavioral tests. Keep short scripts in JS when useful. Existing JS can gain checks by typing shared boundaries using JSDoc.

## 2026-12-12 · Feedback selection versus diagnosis

Source ledger-1797090274188899982. Paired run feedback-1797091719245516215 used fresh batches with the same objective and source files. Four stale callers and one natural Rust conversion error were replayed. The JavaScript message was already concise and unchanged, so it was skipped. Raw means the existing grader's diagnostic, capped at 1,200 characters.

| Feedback | Verified first repairs | Input tokens | Output tokens | Seconds including grading |
|---|---:|---:|---:|---:|
| Raw diagnostic | 4/5 | 4232 | 1267 | 17.13 |
| Local extract | 2/5 | 3584 | 1092 | 12.01 |
| Controller hint, post hoc | 5/5 | 3475 | 1514 | 17.65 |

In the extract arm Qwen repaired the Python caller but introduced a sign regression in the fee function. The Go patch used a tab and was rejected. An extra retry with the exact-line diagnostic passed in 1.40 s, outside the score. Both initial arms introduced new type mismatches on the Rust conversion.

In hints-1797091783439685887 the frontier controller had seen both earlier outcomes. It specified the edit scope and the broken contract in one short hint per repair, sharing one hint across all four callers. The Rust conversion hint supplied a conversion strategy. All five changed only the intended file and passed 357 combinations plus 200 further seeded checks each. Timing and token counts exclude the controller's analysis. No external diagnostic model was called. One draw per case and advance knowledge make this exploratory. Keep local filtering optional. Next isolate scope restriction from diagnosis on unseen failures with the hints written before any attempts.

## 2026-12-12 · Scope versus controller diagnosis

Run scope-1797092849102416428. Four previously unused two-file Python failures (pagination, nested mutable aliases, time windows and literal path prefixes), two fresh samples per condition per task. Fixed diagnoses before inference. All requests included the objective and a failing observation. The restricted condition used the known correct file as writable and supplied the other file as a reference. Selecting that file is itself useful information. Rechecked all requests offline for source and prompt equivalence after removing those two factors.

| Permissions | Diagnosis | Passed | Seconds including checks | Output tokens |
|---|---|---:|---:|---:|
| Both files | No | 6/8 | 33.53 | 4365 |
| Both files | Yes | 5/8 | 27.01 | 3254 |
| One file | No | 7/8 | 23.88 | 3139 |
| One file | Yes | 6/8 | 21.81 | 2698 |

Restricted editing passed 13/16 vs 11/16 and generated 5837 vs 7619 tokens. No extra file changed in any emitted patch, even with both files writable. Treat timing cautiously given cache warmth, small samples and one long unrestricted answer. A short diagnosis alone did not improve correctness. This study assumes the correct file is already known.

A correct window repair included a second, identical replacement in protocol.py. Soho rejected the batch. After changing edit validation, replaying the exact two calls offline yielded one edit and one unchanged result. Original and extended checks passed. Historical scores retain the rejection.

Post-hoc run scope-boundary-1797092962351477287 added one boundary example per objective while repeating the matrix on paths and pagination. Paths rose from 3/8 to 7/8 and pagination from 7/8 to 8/8. Extended checks confirmed all recorded passes. The examples were selected after seeing the first outcomes.

Ruby reported 32768 tokens. Across 313 saved local responses, the peak prompt plus actual output was 4691 tokens and the peak prompt plus reserved generation was 7624. The operator reports viable 64K and 128K options. No server changes or larger-window trials. Revisit on larger repository tasks.

## 2026-12-12 · First local repair loop

Python, Ruby at 32K. The controller supplied the failing checks. Soho ran each baseline and candidate in Bubblewrap and allowed one continuation. Times below cover generation requests only.

- Run 1797100156746145080 fixed a real issue in evaluation/context_usage.py. A partially written JSON line could break the report. One batch, 978 output tokens, 10.74 s. Four checks passed, including valid unterminated records and corrupt terminated lines. Reviewed, applied and reran the tests and report. An invalid unterminated record is indistinguishable from an unfinished write and is skipped.
- Synthetic slug trials in retry-g6QhyWyQ. Run 1797100178917373761 exhausted both batches (88 + 83 tokens). The second edit fixed whitespace and revealed the underscore failure. No diff emitted.
- Run 1797100190756564895 used the same three examples with actual and expected values in the failure. The retry passed (97 + 172 tokens, 3.18 s, 538 of 666 continuation input tokens cached). The combined patch applied cleanly in a dry run. An extra preservation check then caught a regression. Literal a--b became a-b.
- Run 1797100225285212883 specified both separator classes and the preservation example in the task and added that fourth check. All four passed on the first attempt (218 tokens, 2.39 s).

These are smoke tests with changing prompts and checks. They demonstrate the mechanics, not a measured improvement in repair rate. Include a nearby behavior that should stay unchanged when writing regression checks. Retain independent review even on green runs.
