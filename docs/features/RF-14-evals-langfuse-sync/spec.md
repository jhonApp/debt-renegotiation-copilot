# RF-14. Evals sync to Langfuse (optional): Technical Specification

PRD: docs/PRD.md · Scope covered: full feature (no Core/Full split) · Complexity: simple · Status: Draft · Date: 2026-12-09

Complexity note: no endpoint, no database change, one external integration behind a flag, one new module and one small hook. It is `simple` (4 to 6 files of depth, Sections 5 and 6 are short). The owner confirmed all defaults of the summary, including every `(inferred)` item, on 2026-12-09.

## 1. Technical Overview

**What.** An optional last step of `python -m evals` (and so of `make evals`). With `LANGFUSE_ENABLED=true` in the process environment, after the reports are written, the harness (a) upserts every case of the repo dataset into two Langfuse datasets and (b) records the run just made as one Langfuse experiment run per suite, with per-case scores and the run metadata, so prompt versions can be compared in the Langfuse UI. With the flag off nothing changes.

**Why.** RF-12 produces one JSON report per run; comparing prompt versions means diffing files. Langfuse shows runs of the same dataset side by side. The repo JSONL stays the source of truth (held-out hash, offline replay in CI), so the sync is one way and never needed to run the evals.

**Scope.**

**Included:**
- New module `api/evals/langfuse_sync.py`: pure mapping (case to dataset item, report section to scores and run metadata), a `DatasetSink` protocol, and `LangfuseDatasetSink`, the only code that imports `langfuse` (lazy import through `app.observability.adapters.require_package`).
- A hook in `api/evals/__main__.py`: a fail-fast check before the suites run, and the sync after `write_report`.
- Consumes (input contracts): from RF-12 the `Dataset` (`load_dataset()`: `AnalyzerCase`, `RagCase`, `Manifest.dataset_version`) and the report dict from `build_report` (`prompt_version`, `llm_mode`, `provider`, `model`, `k`, `split`, `dataset_version`, `commit`, `cost_usd`, `status`, `suites[...].case_results`, `suites[...].metrics`). From RF-10 the optional extra `observability` (`langfuse` 5.3.0 in `uv.lock`), `require_package`, the `INSTALL_HINT`, and the `LANGFUSE_*` variables and their meaning (host must match the region).
- Provides (output contracts): the two Langfuse datasets and their runs (Section 5). No other feature consumes them (PRD Section 4).
- Cross-cutting: security (nothing secret leaves; fictional data; keys only from the process environment), observability (failures reported once to stderr with the class name, like `observer.export_error` in ADR-015), RF-10 conventions (lazy import, bounded flush, failures swallowed).

**Deferred:** none.

**Excluded:** writing anything back from Langfuse into the repo (new cases return by a human PR); a hosted dataset as source of truth; CI depending on the network or on Langfuse credentials; an LLM judge or Langfuse-side evaluators; changes to the dataset, the graders, the metrics, `report_version`, `baseline.json` or `baseline.md`; a new CLI flag; syncing events or traces of the Analyzer run (RF-10 already covers the live LLM decorator); dashboards (PRD Section 6).

**Requirements / Business Rules.**
- Flag: `LANGFUSE_ENABLED` is read from the process environment with the values `true/1/yes` and `false/0/no` (same as `app.config`); anything else is a usage error. Default off.
- Flag off: no import of `langfuse`, no sink object, no extra output line; stdout, exit code and `baseline.json` and `baseline.md` are byte-identical to RF-12.
- Flag on, before any suite runs (fail fast, nothing spent): the package `langfuse` must import (else the `INSTALL_HINT` message), `LANGFUSE_PUBLIC_KEY` and `LANGFUSE_SECRET_KEY` must be set, `LANGFUSE_HOST` (default `https://cloud.langfuse.com`; US is `https://us.cloud.langfuse.com`) must be http(s). Each failure is exit 2 with a message naming the variable or the package, never a value. (inferred: exit 2, not 3, because 3 already means `aborted_cost_cap` in this CLI.)
- Datasets: `itau-evals-analyzer` and `itau-evals-rag` (inferred), created if missing, with `metadata.dataset_version` from the manifest. Item id = `<suite>--<case_id>` (inferred; item ids are unique per Langfuse project, so the suite prefix avoids a collision), upserted on every run. All cases of the JSONL are upserted even with `--split` (the dataset mirrors the repo; the run covers only the executed cases).
- Item content (all fictional): Analyzer `input` = `{customer_id, message, mcp, doc_ids, prior}`, `expected_output` = the case `expected`; RAG `input` = `{customer_id, query}`, `expected_output` = `{relevant, forbidden_customers}`. Item `metadata` = `{suite, case_id, split, heldout, tags, dataset_version}`. `heldout` is `true` when `split == "heldout"`, and `"heldout"` is also added to the tags list, so the UI can filter them (the held-out hash in the repo is untouched).
- Run: one `run_experiment` call per suite that has status `ok`, over that suite's dataset, with a replay task (returns the outcome already computed by the harness for the item; the model is not called again). Run name `<prompt_version>-<llm_mode>-<commit>-<UTC timestamp>` (inferred). Run metadata: `prompt_version` (for example `ctx-analyzer-v2`), `llm_mode` (`recorded` or `real`; the report says `fake`, which is sent as `recorded`), `provider`, `model`, `k`, `split`, `dataset_version`, `commit`, `cost_usd`, `suite`. Runs made with recorded outputs are synced too, marked by `llm_mode=recorded` (inferred).
- Per-case scores (names inferred): Analyzer `pass_rate` (numeric 0 to 1), `pass_k` (numeric 0 or 1), with the failed grader names in the comment; RAG `recall`, `precision` (omitted when `null`), `isolation_violations`, `passed` (0 or 1). Run-level scores: every non-null number of `suites[<suite>].metrics[<split>]`, named `<metric>.<split>` (for example `intent_accuracy.all`, `recall_at_k.heldout`).
- Aborted run: when the report status is `aborted_cost_cap`, only the dataset items are synced, no run (inferred).
- Never sent: the LLM key, `OPENROUTER_API_KEY`, any `LANGFUSE_*` value, prompts, raw model text, the environment. Only ids, tags, the fictional case content above, counts and numbers from the report.

**Requirements / UX Flows.** CLI only. With the flag on and a successful sync one line is added after the report lines: `langfuse: synced <n> items, <m> runs (<host>)` where `<host>` is the configured host (not a secret). Because wrong host or keys fail silently in the SDK (ADR-015, Limits), the line says what was sent, not that it arrived; `docs/observability.md` tells the user to check the Langfuse UI.

**Error Handling.**
- Package missing, key missing, bad host, bad flag value: exit 2 before the suites, message names the package or variable (Section 1 rules).
- Failure of the backend or of the SDK during the sync (exception): swallowed per step; one line `langfuse.sync_error <ExceptionClass>` on stderr, no message text; the reports are already written, the exit code stays what RF-12 would give.
- Slow backend: `flush` runs in a helper daemon thread joined for at most 5 s (same bound and pattern as `LangfuseSink.flush`).
- Wrong host or keys: silent by design (ADR-015); documented, not detected.

## 2. Architecture Impact

**Affected components:**
- `api/evals/langfuse_sync.py` (new), `api/evals/__main__.py` (modified).
- Read-only use: `api/evals/dataset.py`, `api/evals/models.py`, `api/evals/report.py`, `api/app/observability/adapters.py` (`require_package`, `INSTALL_HINT`).
- Docs: `docs/observability.md`, `docs/evaluation.md`, `docs/adr/ADR-018-evals-sync-langfuse-one-way.md`.

```mermaid
flowchart LR
    CLI["python -m evals"] --> Suites["Analyzer and RAG suites"]
    Suites --> Report["build_report and write_report"]
    Report --> Gate{"LANGFUSE_ENABLED"}
    Gate -->|"false"| Done["exit code as RF-12"]
    Gate -->|"true"| Sync["langfuse_sync: map items and scores"]
    Dataset["evals/dataset JSONL"] --> Sync
    Sync --> Sink["LangfuseDatasetSink"]
    Sink -->|"HTTPS"| LF["Langfuse datasets and runs"]
    Sink -. "error: stderr class only" .-> Done
```

**Patterns followed:**
- Optional adapter with lazy import and `require_package`: `api/app/observability/adapters.py`, `langfuse_llm.py` (ADR-015).
- SDK isolated behind a small protocol so tests use a fake: `GenerationSink` in `api/app/observability/langfuse_llm.py`.
- Bounded flush in a daemon thread: `LangfuseSink.flush`.
- Failures reported once with the class name only: `_report_error` in `langfuse_llm.py`.
- Layering (ADR-009): `api/evals` imports `app`, never the reverse; files under 400 lines.
- CLI exit codes and `UsageError`: `api/evals/__main__.py`.
- Tests with `main(argv, env=..., out=...)` and `temp_dir()`: `api/tests/test_eval_cli.py`, `api/tests/eval_support.py`.

## 3. Technical Decisions

| Decision | Chosen Approach | Alternative Considered | Trade-off |
|---|---|---|---|
| Source of truth | Repo JSONL; sync one way | Langfuse as source | Offline CI and the held-out hash keep working; edits in the UI are lost until a human PR |
| Where the code lives | `api/evals/langfuse_sync.py`, sink isolated in it | Put it in `app/observability` | `evals` is the only consumer; the app stays free of eval code (ADR-009) |
| Trigger | Environment flag `LANGFUSE_ENABLED` only | A `--langfuse` CLI flag | Owner decision: one switch shared with RF-10; no new CLI surface |
| Configuration | Read `LANGFUSE_*` straight from the process environment in `langfuse_sync` | Reuse `load_settings` | `load_settings` requires `DATABASE_URL`, which the harness does not need (real mode and fake mode run without it); the same variable names and defaults are kept |
| Writing the run | `run_experiment` with a replay task | Low-level dataset-run-item calls | SDK 5.3.0 exposes `run_experiment` on the dataset client and no simple low-level path; replay avoids a second model call. It creates a trace per item |
| Item id | `<suite>--<case_id>` | Plain case id | Avoids cross-suite collision; the id is stable so reruns upsert |
| Failure policy | Silent-ish: stderr class name, exit code unchanged | Fail the run | Matches ADR-015; the eval result is already on disk |
| Fail fast | Check package, keys, host before suites | Check at sync time | A real-mode run costs money; do not spend it and then find the sync cannot work |

**Assumptions.** `(owner)` marks what the owner decided; the owner also confirmed every `(inferred)` item below on 2026-12-09.
- `(owner)` JSONL is the source of truth; one-way sync; only with `LANGFUSE_ENABLED=true`; CI without network or credentials; fake client in tests; held-out flagged; no secrets sent; flag off byte-identical to RF-12.
- (inferred) Dataset names `itau-evals-analyzer` and `itau-evals-rag`; item id `<suite>--<case_id>`; run name format; score names; run-level scores from the report metrics; runs in recorded mode synced and marked `llm_mode=recorded`; no run when `aborted_cost_cap`; all cases upserted even with `--split`; no new CLI flag; exit 2 (not 3) for package, key or host problems; backend errors do not change the exit code; flag values like `app.config`.
- (inferred) `langfuse` 5.3.0 API names (`create_dataset`, `create_dataset_item(id=...)`, `get_dataset`, `run_experiment`, `Evaluation`) taken from the installed SDK signatures; the implementer re-checks them against the pinned version and `dependencies` stays untouched (`langfuse>=5,<6` is already in the extra and in the dev group).
- Traceability: PRD RF-14 row (Section 4) gives the behaviour; Section 5 the dependencies (RF-10, RF-12); Section 6 the exclusions. The PRD Section 9 has no per-feature criteria for RF-14 and no cross-feature criterion that names it, so AC-1 to AC-9 below are derived from the PRD row (inferred) and the coordinator's brief.

## 4. Component Overview

| File Path | New/Modified | Purpose | Key Responsibilities |
|---|---|---|---|
| `api/evals/langfuse_sync.py` | New | Sync to Langfuse | `sync_enabled(env)`, `preflight(env)`, `build_items(dataset)`, `build_run(report, suite)`, `DatasetSink` protocol, `LangfuseDatasetSink`, `sync_to_langfuse(...)` |
| `api/evals/__main__.py` | Modified | CLI hook | Call `preflight` before the suites when the flag is on; call the sync after `write_report`; print the summary line |
| `api/tests/test_eval_langfuse_sync.py` | New | Mapping and sink tests | Items, held-out flag, run metadata, scores, privacy, errors, idempotent upsert, with a fake sink and a fake client |
| `api/tests/test_eval_langfuse_cli.py` | New | CLI tests | Flag off identity, package missing, keys and host, failure isolation, hand-off from the real harness |
| `api/tests/test_langfuse_sync_live.py` | New | Live check | Owner-approved run against Langfuse US with recorded outputs, skipped by default |
| `docs/observability.md` | Modified | Documentation | Section "Evals sync to Langfuse": flag, datasets, run names, scores, limits |
| `docs/evaluation.md` | Modified | Documentation | One paragraph: optional sync, one way, source of truth |
| `docs/adr/ADR-018-evals-sync-langfuse-one-way.md` | New | Decision record | The decision of Section 3 |

No change in `pyproject.toml`, `uv.lock`, `.env.example` (no new variable), `Makefile`, the dataset, the reports or `api/app`.

## 5. API Contracts

No HTTP endpoint. Contracts: the environment, the public functions, and what is written to Langfuse.

**Environment** (process environment only; the harness never reads these from `.env.local`): `LANGFUSE_ENABLED`, `LANGFUSE_HOST`, `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, same meaning as RF-10.

**Public functions** (signatures only):

```python
def sync_enabled(env: Mapping[str, str]) -> bool            # ConfigError on a bad value
def preflight(env: Mapping[str, str]) -> None               # ConfigError: package, keys, host
def build_items(dataset: Dataset) -> list[ItemRecord]
def build_runs(report: dict[str, Any]) -> list[RunRecord]   # [] when status is aborted_cost_cap
def sync_to_langfuse(dataset: Dataset, report: dict[str, Any], sink: DatasetSink) -> SyncSummary
class DatasetSink(Protocol):
    def upsert_items(self, dataset_name: str, items: Sequence[ItemRecord], dataset_version: str) -> None: ...
    def record_run(self, dataset_name: str, run: RunRecord) -> None: ...
    def flush(self, timeout_s: float) -> None: ...
```

**Dataset item** (Analyzer example; item id `analyzer--an-04-income-conflict`):

```json
{"id":"analyzer--an-04-income-conflict","dataset":"itau-evals-analyzer",
 "input":{"customer_id":"cus-003","message":"Minha renda e 8000 por mes e quero reduzir a parcela",
          "mcp":{"income_cents":400000,"contract_ids":["ctr-003"],"conditions_version":"v1"},
          "doc_ids":[],"prior":null},
 "expected_output":{"intent":"REDUCE_INSTALLMENT",
   "facts":[{"field":"declared_monthly_income","value":800000}],
   "absent_fields":["monthly_payment_capacity"],"conflict":true,"removed_doc_ids":[]},
 "metadata":{"suite":"analyzer","case_id":"an-04-income-conflict","split":"tune","heldout":false,
             "tags":["income_conflict"],"dataset_version":"1"}}
```

**Run** (one per suite):

```json
{"name":"ctx-analyzer-v2-recorded-abc1234-20261209T150000Z","suite":"analyzer",
 "metadata":{"prompt_version":"ctx-analyzer-v2","llm_mode":"recorded","provider":"fake","model":"recorded",
             "k":3,"split":"all","dataset_version":"1","commit":"abc1234","cost_usd":0.0,"suite":"analyzer"},
 "case_scores":{"analyzer--an-04-income-conflict":[
     {"name":"pass_rate","value":1.0,"comment":""},{"name":"pass_k","value":1.0,"comment":""}]},
 "run_scores":[{"name":"intent_accuracy.all","value":0.0}]}
```

Values above are placeholders of the shape. Errors: `ConfigError` (mapped to exit 2) from `sync_enabled` and `preflight`; `sync_to_langfuse` raises nothing (each step catches `Exception`, prints `langfuse.sync_error <Class>` to stderr).

## 6. Data Model

No database or repository file format changes. The Langfuse-side shape is Section 5. `evals/dataset/*`, `evals/reports/baseline.*` and `report_version` stay as they are.

## 7. Testing Strategy

Acceptance criteria (derived, see Section 3). Every unit test uses a fake sink or a fake Langfuse client and runs offline without credentials, so `make test` and CI never touch the network.

| AC | Criterion | Proof | Tests |
|---|---|---|---|
| AC-1 | Flag off: `langfuse` is not imported, no extra output line, and stdout, exit code and `baseline.json` and `baseline.md` are byte-identical to RF-12 | fake | `api/tests/test_eval_langfuse_cli.py::test_flag_off_identical_to_rf12` (runs `main` twice, flag unset and `LANGFUSE_ENABLED=false`, compares stdout and report files; asserts `"langfuse" not in sys.modules` effects through an import guard); `::test_committed_baseline_untouched` (hash of `evals/reports/baseline.json` and `.md` before and after) |
| AC-2 | Flag on with the package missing: exit 2 before any suite, message has the install hint | fake | `::test_flag_on_package_missing_exits_2` (import guard raising `ImportError`; asserts no suite ran and the hint is printed) |
| AC-3 | Flag on with a missing key, bad host or bad flag value: exit 2, message names the variable and never a value | fake | `::test_flag_on_missing_keys_or_bad_host_exits_2` |
| AC-4 | Every case of both JSONL files becomes a dataset item with id `<suite>--<case_id>`, the Section 5 input, expected output and metadata; a second sync upserts the same ids (no duplicates) | both | `api/tests/test_eval_langfuse_sync.py::test_items_cover_all_cases_with_prefixed_ids`, `::test_second_sync_reuses_same_ids`, `::test_items_synced_even_with_split_filter`; live: `api/tests/test_langfuse_sync_live.py::test_live_sync_to_langfuse` |
| AC-5 | Held-out cases are flagged (`metadata.heldout`, tag `heldout`) and tune cases are not; the held-out hash is not touched | fake | `::test_heldout_cases_flagged` (6 analyzer and 5 rag held-out; manifest hash unchanged) |
| AC-6 | Each `ok` suite becomes one run with the run name format and the metadata `prompt_version`, `llm_mode` (`fake` sent as `recorded`), `provider`, `model`, `k`, `split`, `dataset_version`, `commit`, `cost_usd`; an `aborted_cost_cap` report syncs items and no run | both | `::test_run_name_and_metadata`, `::test_fake_mode_marked_recorded`, `::test_aborted_report_has_no_run`; live: the same live test |
| AC-7 | Per-case scores (`pass_rate`, `pass_k`; `recall`, `precision`, `isolation_violations`, `passed`) and run-level scores (`<metric>.<split>`) are sent; `null` values are omitted | fake | `::test_analyzer_case_scores`, `::test_rag_case_scores_skip_null`, `::test_run_level_scores_from_metrics` |
| AC-8 | Nothing secret or heavy is sent: no key, no `LANGFUSE_*` value, no `OPENROUTER_API_KEY`, no prompt, no raw model text | fake | `::test_payload_has_no_secrets_or_model_text` (env with sentinel secrets; serializes everything the fake client received and asserts the sentinels and a recorded model text are absent) |
| AC-9 | A backend or SDK failure never changes the run: reports written, exit code as RF-12, one `langfuse.sync_error <Class>` line without message text, flush bounded to 5 s | fake | `api/tests/test_eval_langfuse_cli.py::test_backend_failure_keeps_exit_code_and_reports`, `api/tests/test_eval_langfuse_sync.py::test_flush_is_bounded` |

**Hand-off tests (consumer of RF-12 and RF-10).** PRD Section 9 names none for RF-14; one is added so the data really reaches the consumer: `api/tests/test_eval_langfuse_cli.py::test_handoff_rf12_report_reaches_fake_client` runs the real `main` in recorded mode with the real dataset and a fake Langfuse client injected through the sink factory, and asserts that 24 + 20 items and the analyzer run (and the rag run when the database is available, else the rag suite is `skipped` and no rag run is sent) reach the client with the run's `prompt_version`. Provider side (RF-10, RF-12): covered by their own tests.

**Live check.** `api/tests/test_langfuse_sync_live.py::test_live_sync_to_langfuse`, skipped unless `LIVE_APPROVED=1` and the `LANGFUSE_*` variables are in the process environment (owner's keys, US host `https://us.cloud.langfuse.com`). It runs the harness in recorded mode (no model call, cost 0, cap not applicable), `--suite analyzer`, then reads the dataset and the run back through the SDK and asserts: 24 items exist with the prefixed ids, the run exists with metadata `prompt_version`, and at least one score per case. Evidence to show: dataset and run names and the item and score counts (never keys). It never runs without the owner's approval, never reads or prints a key, and the plan does not run it. Live status: `pending` until the owner runs it.

**Verification script:** not applicable (no criterion depends on the DOM; the Langfuse UI is not part of the acceptance).

**Test data and fixtures.** The real dataset in `evals/dataset`; a `FakeDatasetSink` and a fake Langfuse client (records calls) in `api/tests/eval_support.py` (modified, or inside the new test file when small); sentinel secrets built in the test.

**Not tested here:** the Langfuse SDK itself, the Langfuse UI, comparing runs in the UI, delivery with a wrong host or keys (silent by design, ADR-015).
