# Soho

A Rust CLI for delegating scoped edits to Qwen4-35B-A3B. The controller chooses the task and files, reviews the returned patch and runs verification. Qwen has one exact replacement tool and no shell access.

## Quick start

Run from the project root on Linux with Rust and Ruby running on port 8080.

```sh
cargo build
target/debug/soho bench
target/debug/soho run --batch 'Add a test for a missing tool argument' src/edit.rs > candidate.patch
cat candidate.patch
git apply --check candidate.patch
```

After review, use `git apply candidate.patch` and `cargo test`. Only consume stdout when Soho exits successfully. Progress and the model's handoff go to stderr. Use simple relative paths to existing UTF-8 files without spaces or hidden components. The full contents go to the model. Include relevant types and constraints in the task if the files omit them.

- `run` always calls http://127.0.0.1:8080/v1/chat/completions with model `qwen4-35b-a3b`. No automatic remote fallback.
- Default mode lets Qwen inspect edit results and correct mistakes until it stops or reaches six turns. Override with `--turns N` (1 to 20). Each completion is capped at 4096 tokens.
- `--batch` yields the first batch of edits without waiting for a handoff. It may be incomplete. A rejected edit fails the batch.
- `bench` checks an exact expected edit to a synthetic Python fixture. Only `bench --openrouter` uses the paid endpoint and reads MODEL and OPENROUTER_API_KEY from the environment or .env. The spending limit is managed on the provider key.

## Repair a reproducible failure

The controller supplies a failing check. For example, this command reproduces the live-trace repair on the old source. On the fixed version it stops before inference because the baseline passes.

```sh
target/debug/soho repair --support evaluation/test_context_usage.py \
  'Skip incomplete final JSON records in live traces. Preserve errors on terminated lines.' \
  evaluation/context_usage.py -- python3 evaluation/test_context_usage.py
```

Soho copies the named files into a private run directory and checks the original first. Ruby receives the task, editable files, explicit `--reference` files and raw failure output (first and last 3000 bytes for long logs). Repeat `--support` for test files or dependencies the check needs. Support files are omitted from model context, though their contents may appear in diagnostics. Keep secrets out of all inputs.

After a successful edit batch, Soho checks the staged files again. If the check fails with diagnostics, it continues the same conversation once with the new output. Use `--turns 1` to disable the retry. A rejected batch, missing diagnostics, timeout or already passing baseline stops the run with a nonzero exit. Only a passing candidate emits a combined diff. Review it before applying. The working files stay unchanged. Look in `.soho/<run>/` for the staged work tree, check logs and per-attempt traces.

Checks use Linux Bubblewrap, timeout and prlimit with no network, a clean environment, read-only /usr and staged files, writable /tmp and PATH set to /usr/bin. The command after `--` runs directly. Use a trusted check that exits zero on success and prints useful diagnostics on failure. Each check gets 30 seconds wall time, a 20 second per-process CPU limit and a 1 MiB file size limit. This setup suits small tests using system tools. Home-directory toolchains and project dependencies outside the listed files are unavailable. The integration test requires the same sandbox setup.

## Traces

Each model run records the initial request, responses including reasoning, timing and tool results in `.soho/<run>/trace.jsonl`. Successful runs also save changes.patch. Keep traces private. They contain source and prompts. The system prompt and tool definitions stay fixed, with complete assistant messages and tool results appended on later turns.

Run `cargo test` for offline tests and `cargo clippy --all-targets -- -D warnings` for lint checks.

## Supplying context

Use `--reference PATH` repeatedly for files Qwen should see but cannot edit. For example, from the Soho root:

```sh
target/debug/soho run --batch --reference src/main.rs 'Add a test for a malformed tool argument' src/edit.rs
```

For Python, `--imports` adds up to 16 KiB of direct sibling modules as references. This line-based heuristic recognises simple unindented imports, including `from .module import name`. It can match text in multiline strings and misses nested packages. It does not execute imports. Paths are listed on stderr. Use explicit references for anything sensitive or ambiguous.

## Local evaluation

Requires Linux, Python 3.10+, Git, Bubblewrap with working user namespaces, and prlimit. Run from the project root.

```sh
cargo build
python3 evaluation/run.py --controls-only
python3 evaluation/run.py
python3 evaluation/run.py --case retry --repeat 2
```

The runner checks each task against a broken starter and a known solution before spending inference time. It runs the same task in four configurations, rotating order across cases. It applies patches in fresh fixture directories and runs hidden checks in a network-isolated Bubblewrap process with read-only fixture files. Only synthetic tasks go to Ruby. Keep Ruby idle otherwise for meaningful timings.

Each run prints its directory. Use `python3 evaluation/report.py .soho/eval-ID` to summarise results.jsonl. Elapsed seconds include the CLI, patch application and verification. Input tokens include cached tokens. A pass means the patch satisfied those checks without controller intervention. The suite measures small Python edits and intentionally includes tasks requiring external definitions.

## Compact references (experimental)

Pass `--compact` to `run` with `--imports` or `--reference`. Soho leaves editable files intact. It tries to extract Python NamedTuple classes named by simple from-imports, or one-line Rust type aliases named by simple top-level `use super::Name;` declarations. Python extracts keep a leading triple-quoted module docstring and adjacent class comments. The CLI prints before/after bytes for each shortened reference.

This is a line-based heuristic. Unsupported or unresolved declarations can leave the full reference in place. An extract can omit constants, related methods, comments or transitive dependencies. Use full references when in doubt.

Compare batch mode on the four shared-schema tasks and the separate module convention probe with:

```sh
cargo build
python3 evaluation/run.py --compact --repeat 2
python3 evaluation/run.py --compact --case tenant --repeat 2
```

The runner combines the fixture definitions into a single protocol module. Input is the total prompt token count, including cached tokens. Decode time comes from Ruby's predicted_ms when available. Older traces without this field report zero.

## Ordering experiment

Run `cargo build` then `python3 evaluation/ordering.py` for 32 sequential local attempts. This compares the original deduplication task, an additional sentence explaining order, an adjacent duplicate example and an interleaved duplicate example. Each prompt gets eight attempts with the same compact context in batch mode. The schedule balances each variant's position in blocks of four. Keep other Ruby workloads idle while measuring time.

Pass the printed output directory to both commands below. Neither contacts the model.

```sh
python3 evaluation/report.py .soho/ordering-ID
python3 evaluation/diagnose_ordering.py .soho/ordering-ID
```

The diagnostic replays the saved Python files in Bubblewrap. It checks the correct rule first. For failures it also tests whether the output matches keeping the last value at each key's first position across all 1,365 sequences of zero to five keys drawn from p, P, q and r. This describes observed outputs on that set. It does not prove the underlying algorithm.

## Repair experiment

Run `python3 evaluation/recovery.py --controls-only` to check the frozen Python failures and generate counterexamples offline. Run `cargo build` then `python3 evaluation/recovery.py` to request 18 local repairs. Use `python3 evaluation/report.py .soho/recovery-ID` to revisit the totals.

The six failed runs in `evaluation/ordering_failures.json` contain five distinct implementations. Each receives one fresh batch request per feedback type. All repair requests use the original objective, the broken file, compact context and a notice that verification failed. The example variant also receives a short failing input with actual and expected payloads. The diagnosis variant instead receives a human-written explanation of the ordering error. The runner uses all six permutations of feedback order. It never feeds one repair into the next.

The example generator enumerates key sequences by length and compares the candidate with a task-specific reference rule inside Bubblewrap. The grading checks use a separate alphabet and different payloads. Times include patch application and verification but exclude probing, preparing feedback and the original failed generation.

As a separate control, `python3 evaluation/recovery.py --silent` gives the same six broken files to Qwen with the original objective alone. This is a separate run, so cache conditions can differ from the three-way comparison.

## Continuing a local batch

After reviewing and applying a patch from `run --batch`, supply its private trace, your feedback and the same editable paths. For example:

```sh
target/debug/soho run --batch --resume-batch .soho/RUN/trace.jsonl \
    'The Unicode test failed. Repair the replacement logic.' src/edit.rs
```

Use only trusted local traces. Soho restores the original messages, including the old read-only snapshot, assistant reasoning and tool results. It replays the recorded edits in memory and checks the resulting files against the current files before calling Ruby. Start fresh if dependencies changed. Only a single initial batch can be restored. The returned diff is relative to the applied patch.

## Comparing recovery strategies

With Ruby idle and the system timezone database installed, run these commands, substituting the printed directory names.

```sh
cargo build
python3 evaluation/collect.py
python3 evaluation/compare.py .soho/challenges-ID
python3 evaluation/report.py .soho/compare-ID
python3 evaluation/score.py .soho/compare-ID
```

Collection runs two independent attempts per task. Comparison selects patches that failed hidden checks. Each gets one batch per strategy, rotating order. Continue restores the previous conversation with a failing probe. Feedback gives the same probe to a fresh invocation with the broken file. Fresh gives the original objective and broken file alone. Regenerate starts again from the starter. If no separate probe reproduces a failure, both feedback conditions get a generic failure notice.

The score includes the first pass plus one retry per failed patch, including unsuccessful retries. Time includes patch application and grading, excluding feedback preparation. Results count attempts, so two failures of one task count twice. An agent failure means no usable patch. Inspect the corresponding log to distinguish no change, rejection and truncation.

For offline checks, `python3 evaluation/collect.py --controls-only` verifies the six broken starters and reference answers without calling Ruby. Run `python3 evaluation/recheck.py .soho/challenges-ID .soho/compare-ID` to replay all passing patches against both scoring checks and feedback probes.

## Generation limits and staged recovery

Use `--max-tokens N` on any Soho request to set a per-response ceiling from 1 to 4096 (default 4096). It includes both reasoning and tool arguments. A reported length cutoff fails the run without emitting a patch. A continued batch can use a different limit from its parent.

The following local experiments reuse the challenge and comparison directories described above.

```sh
python3 evaluation/stage.py .soho/compare-ID
python3 evaluation/budgets.py .soho/challenges-ID
python3 evaluation/budgets.py --report .soho/budgets-ID
python3 evaluation/recheck.py .soho/budgets-ID
python3 evaluation/stopping.py .soho/challenges-ID .soho/compare-ID
```

- Stage reuses the recorded continuations. For each unsuccessful continuation it probes the latest file and requests one fresh repair. If no patch was emitted, the file still contains the original failed implementation.
- Budgets reruns continuations from the same first-pass failures at 512, 1024 and 4096 tokens, rotating order. A failed continuation gets one fresh attempt with the same ceiling. The report charges each policy the original first-pass time once, plus its own recovery and grading time. It excludes preparing feedback. The length column counts explicit truncations. Other failures at the limit are reported separately.
- Stopping examines saved single-request batches offline. It counts how many outputs contain an identical sequence of eight lowercased words at least two, three or four times in reasoning. It also counts completions exceeding each threshold. It prints aggregate counts only. This is a retrospective screening test, not a live generation interrupt.

For a separate follow-up on a failed Unicode offset patch, run `python3 evaluation/boundary.py PATH_TO_FAILED_OFFSET_FOLDER`. This generates a new counterexample using a brute-force substring oracle, asks Ruby for one fresh repair, then checks the candidate against the original scorer and 156 generated examples. This diagnostic was designed after inspecting a failure and is separate from the budget comparison.

## Comparing languages

New Soho traces record a sorted set of languages inferred from editable file extensions. References do not affect it. An unknown extension or ambiguous .h is labelled Unknown. This metadata stays outside model requests. Use the following from the project root to run a local matched comparison.

```sh
cargo build
python3 evaluation/languages.py
python3 evaluation/grade_languages.py .soho/languages-ID
python3 evaluation/language_report.py .soho/languages-ID
```

Collection saves patches in separate fixture directories. Grading compiles and runs them in Bubblewrap with the local Python, Node, Rust, GCC and Go toolchains. It assumes this machine's Linux layout with Go under /usr/local/go. Inspect verification logs for infrastructure errors before interpreting failures. Reporting accepts multiple complete run directories from the same model. Time to patch and time to verify are separate. Go builds start with an empty cache.

Keep real work separate from matched trials. Once a controller checks a repository patch, record the outcome alongside the trace with e.g. `python3 evaluation/record.py .soho/RUN my-task initial pass 'cargo test passed'`. Use the same task identifier for subsequent repair or guided attempts. The outcome can be pass, partial or fail. A review is a controller judgement, and the command does not execute the evidence string. Unreviewed runs have no outcome.

## Two-file migration and diagnostic recovery

Use the printed directories for each step. Collection sends two batches per language by default, reversing the second round's order. Grading is offline.

```sh
cargo build
python3 evaluation/ledger.py
python3 evaluation/ledger_grade.py .soho/ledger-ID
python3 evaluation/ledger_repair.py .soho/ledger-ID
python3 evaluation/ledger_repair.py .soho/ledger-ID --stale
python3 evaluation/ledger_report.py .soho/ledger-ID --repairs .soho/ledger-repair-ID --stale .soho/ledger-stale-ID
```

The migration changes a fee API and its caller. The isolated driver returns two values per input to a separate Python oracle. Inspect diagnostics before counting failures. The normal repair run resumes each reproducible build, runtime or behavior failure once with the tool output. If all first attempts passed, omit the repairs argument from reporting. The stale control restores an outdated caller in a passing solution per language, then starts fresh with the original objective and observed failure. Control results stay separate from first-pass proficiency.

For one rejected edit, `--resume-batch` also accepts the original unchanged files. The trace must contain exactly one tool call and its matching rejection. When a single-line search fails and there is exactly one line differing only in leading tabs or spaces, Soho includes its JSON string in the rejection. This does not relax exact matching. A replay of the previous generic mismatch error adds the new diagnostic to the feedback.

## JavaScript versus TypeScript

Language and ledger runs now include TypeScript. Install the pinned local compiler first. Use the printed directories for the following paired runs.

```sh
npm ci --prefix evaluation --ignore-scripts --no-audit --no-fund
cargo build
python3 evaluation/languages.py --js-ts
python3 evaluation/grade_languages.py .soho/languages-ID
python3 evaluation/language_report.py .soho/languages-ID
python3 evaluation/ledger.py --js-ts --repeat 3
python3 evaluation/ledger_grade.py .soho/ledger-ID
python3 evaluation/ledger_repair.py .soho/ledger-ID --stale
python3 evaluation/ledger_report.py .soho/ledger-ID --stale .soho/ledger-stale-ID
python3 evaluation/type_checks.py
python3 evaluation/type_checks.py --ledger .soho/ledger-ID
```

TypeScript is compiled with strict checking, ES2022 output, CommonJS, skipLibCheck and noEmitOnError. The ordinary JavaScript grader runs directly in Node. The offline type_checks experiment compares syntax checks, checkJs without annotations (implicit any allowed), checkJs with explicit JSDoc and strict TypeScript. Its ledger mode times separate no-emit compiler processes on passing files, then substitutes the original caller to check for TS2554. The stale-caller repair experiment uses the first passing solution per language.

## Diagnostic feedback

`target/debug/soho feedback build.log` prints selected diagnostic lines locally without a model request. Omit the path to read stdin. `target/debug/soho run --batch --diagnostics build.log 'Repair the failing build' src/edit.rs` includes the same extract in the local request. It also works with `--resume-batch`. Inspect logs for sensitive data first. The filter does not redact secrets. Keep the original logs for review.

The experimental filter recognises common Rust, Python, Go, C++ and TypeScript messages and some expected/actual failures. It trims whitespace, omits lines and limits the result to 1,200 characters. Use plain text without terminal colours. Unknown formats fall back to a bounded excerpt. Extraction is opt-in because it can lose important evidence.

To compare raw and extracted logs on a graded ledger matrix, use `python3 evaluation/feedback.py .soho/ledger-ID`. It reproduces the first stale caller per language and natural failed patches, skipping unchanged logs. Use `python3 evaluation/feedback.py --report .soho/feedback-ID` for saved totals. The separate `evaluation/hints.py` follow-up uses hand-written controller hints specific to the recorded ledger errors. See [ideas](IDEAS.md) for the proposed independent service.

## Edit permissions and diagnostic hints

Run `python3 evaluation/scope.py --repeat 2` to cross two editable files versus one editable file and a read-only reference with the presence or absence of a short diagnosis. The task and observed failure are always supplied. All diagnoses are fixed in `evaluation/scope_cases.py`. Add `--boundary` for the separate two-task follow-up. Use `--controls-only` for offline validation, `--report .soho/scope-ID` to revisit a run, and `python3 evaluation/scope_recheck.py .soho/scope-ID` to audit the prompts and run extra tests.

When a response contains multiple edit calls, a replacement identical to its search text is marked unchanged only after path and exact unique match validation. Single-call no-ops still fail, as does a final empty diff.

## Context sizing

Ruby reported a 32,768-token window for these trials. The operator also has 64K and 128K configurations. Run `python3 evaluation/context_usage.py` to inspect saved local requests without sending any model traffic. Pass a trace directory and optionally `--window 65536` to compare a different capacity. Each request includes the prefix even on cache hits. The report compares actual usage with reserving the full output cap. It does not change server settings.
