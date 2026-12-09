# ADR-018 — Evals sync to Langfuse: one way, from the repo, behind the existing flag

Status: Accepted · Date: 2026-12-09 · Extends: [ADR-015](ADR-015-observability-adapters.md)

## Context
RF-12 keeps the eval dataset as JSONL in `evals/dataset/` with a held-out hash, and writes one JSON report per run. Comparing prompt versions means diffing files. Langfuse (optional, ADR-015) can show runs of one dataset side by side. The eval run must stay offline in CI, and `baseline.json` must not change.

## Decision
- The repo JSONL stays the source of truth. The sync is one way, repo to Langfuse. Nothing is read back; a case found in Langfuse returns to the repo through a human pull request.
- It is the last step of `python -m evals`, active only with `LANGFUSE_ENABLED=true` in the process environment. With the flag off the behavior and the reports are byte-identical to RF-12.
- Items are upserted by `<suite>--<case_id>` into `itau-evals-analyzer` and `itau-evals-rag`; held-out cases are flagged in metadata and tags. Each run becomes one experiment run per suite (replay task, no second model call) with per-case scores and the run metadata (prompt version, llm mode, k, commit).
- Code lives in `api/evals/langfuse_sync.py`, behind a `DatasetSink` protocol; the SDK is imported lazily. Tests use a fake sink and a fake client, so CI needs no network or credentials.
- A missing package, missing keys or a bad host fail fast with exit 2 before the suites run. A failure during the sync never changes the result of the eval: one stderr line with the exception class only.
- No new dependency: `langfuse>=5,<6` is already in the extra and the dev group.

## Alternatives
- Langfuse as the source of truth: the UI would be convenient, but CI would depend on the network and the held-out hash would lose meaning.
- Two-way sync: edits from the UI would need conflict rules and a write path into the repo; out of scope.
- A `--langfuse` CLI flag: another switch to forget; the owner chose the single existing flag.
- Reusing `load_settings`: it requires `DATABASE_URL`, which the harness does not need.

## Consequences
- Dataset and runs in Langfuse may lag or differ from the repo until the next run; the repo wins.
- Wrong host or keys fail silently (ADR-015, Limits); the summary line says what was sent, not what arrived.
- The run is written through `run_experiment` with a replay task, so Langfuse also creates one trace per item.
- Runs made from recorded outputs are synced and marked `llm_mode=recorded`, so they are not mistaken for real measurements.
- A new major of the Langfuse SDK needs a check of this sink together with the one of ADR-015.
