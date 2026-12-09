# Observability

Status: Draft · Date: 2026-12-07 · Links: [ADR-011](adr/ADR-011-own-observability-first.md) · [evaluation](evaluation.md) · [security](security.md)

Questions first, tools later. The same data lets a developer or an agent verify the system (e.g. assert that a run emitted all steps with one `trace_id`).

## Implementation

- Python `Observer` interface. Default: JSON Lines on stdout + in-memory store of the last 200 runs.
- Endpoints: `GET /debug/runs/{trace_id}`, `GET /debug/runs?session_id=`, `GET /debug/metrics`.
- Go: `slog` JSON.
- OpenTelemetry and Langfuse: optional adapters in RF-10, off by default; Langfuse wraps only the LLM call.

## Common fields (every event)

`ts, trace_id, session_id, context_version, manager_id, customer_id, component (python|go), event, step, status (ok|error|retry|skipped), duration_ms, error_code`.

## Events

| Event | Record | Question answered |
|---|---|---|
| `run.start` / `run.end` | total duration, final readiness, route, simulation status, error count | How long, how did it end? |
| `node.*` (steps 1–9, A–F) | status, duration per step | Where did it fail or slow down? |
| `session.load` / `session.save` | found, version before/after, lock conflict | Was state consistent? |
| `mcp.call` | tool, status/error code, duration, retries, `as_of` age | Is MCP healthy? Is data fresh? |
| `rag.search` | top-K, filters, doc_ids, scores, empty?, duration | Did RAG fetch the right document? (Recall@K input) |
| `llm.call` | provider, model, input/output tokens, duration, retries, timeout, stop reason | Cost and stability? |
| `guardrail.input` | size, truncated?, removed items, blocks | How much context was sent, what was cut? |
| `guardrail.output` | schema valid, invalid evidence refs, unsupported financial values, retry used, outcome (accepted/fallback) | Is LLM quality degrading? |
| `context.validator` | issue counts by type (missing, conflict, stale) | How incomplete was the context? |
| `readiness.result` | status, blocker codes and resolution | Why NOT_READY? |
| `routing.decision` | chosen route | Which path? |
| `investigation.result` | topic codes, duplicates removed, unknown blockers preserved | Does the catalog cover the cases? |
| `simulation.result` | status, scenario count, `fits_capacity` per scenario, `conditions_version`, STALE_CONTEXT | Valid and current simulation? |
| `response.validation` | valid?, violated rules | Was the final response consistent? |
| `persist.decision` | success, duration | Saved before returning? |
| Go `tool.request` / `tool.response` | same `trace_id`, authorization decision (allow/deny + code), rule ids R1..R5, calculation duration | Did authorization and rules work in Go? |

## Correlation

`trace_id` is born in FastAPI (or taken from `X-Trace-Id`), goes into `GraphState`, is sent to Go as a tool argument, and Go writes it on every log line. `session_id` and `context_version` appear in every event.

## Minimum metrics (`/debug/metrics`)

Runs by readiness status; p50/p95 latency per step; tokens per run; LLM error and retry rate; Output Guardrails rejection rate; MCP error rate by tool and code; RAG-empty rate; optimistic-lock conflicts.

## Candidate SLIs

Latency per step, Output Guardrails rejection rate, invalid evidence reference rate, RAG-empty rate, MCP error rate. No targets until a baseline is measured.

## Privacy: what NOT to log

Never log the message text, prompt, raw LLM output or document content. Log ids, truncated sha256 hashes, sizes and counts. Monetary amounts stay in persisted state; logs carry only booleans such as `fits_capacity`. `LOG_PAYLOADS=false` by default; if enabled, local development only.

## Observability × evals

Observability shows real runs; evals ([evaluation](evaluation.md)) measure quality offline. Rejection rate and invalid-reference rate are runtime quality signals.

**From a problematic real run to a dataset case**: (1) find the run by `trace_id` or `session_id`; (2) read the events to locate the failing step and codes; (3) reproduce the situation with a fictional conversation written by hand (never copy content from real logs; they do not contain it); (4) label expected intent, facts, conflicts, relevant docs; (5) add it to `evals/dataset` as a new case, in the tuning or the held-out set according to the evaluation rules; (6) rerun `make evals`.

## Tests (RF-05, RF-09, RF-02)

1. One run emits `run.start`, events for each step and `run.end`, all with the same `trace_id`.
2. No event contains `message`, `prompt`, `raw_output` or `document_text` keys.
3. The `trace_id` sent to Go appears in Go logs (Go test).
4. LLM failure and MCP failure produce the expected error and retry events.

## Out of scope (next steps)

Dashboards, alert rules, sampling, long-term retention, durable trace storage.

## Adapters (optional, RF-10)

Both adapters are off by default and need the optional extra: `uv sync --extra observability` ([ADR-015](adr/ADR-015-observability-adapters.md)).

| Variable | Default | Needed when |
|---|---|---|
| `OTEL_ENABLED` | `false` | |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | none | `OTEL_ENABLED=true` (http(s) base URL; `/v1/traces` is appended) |
| `OTEL_SERVICE_NAME` | `debt-renegotiation-copilot-api` | |
| `LANGFUSE_ENABLED` | `false` | |
| `LANGFUSE_HOST` | `https://cloud.langfuse.com` | must match the project region (below) |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` | none | `LANGFUSE_ENABLED=true` |

A flag on with a missing variable or package stops the startup with a `ConfigError` that names the variable, never its value.

**What is sent.** OpenTelemetry: one span per event (name = event, `app.*` attributes: trace id, step, status, error code, session id, context version, pseudonymized manager and customer ids, and the sanitized `data` flattened as `app.data.*`), grouped under the run's root span. Langfuse: one generation per model call with provider, model, tokens, cost, duration, stop reason, retries, status and error code.

**What never is.** Message text, prompts, raw model output and document text (the `FORBIDDEN_KEYS` guard runs again before export); raw `manager_id` and `customer_id` (sent as the first 16 hex characters of their sha256). Prompt and output text reach Langfuse only with `LOG_PAYLOADS=true`, local development only.

**Langfuse region and silent failure.** `LANGFUSE_HOST` must match the region of the Langfuse project: EU `https://cloud.langfuse.com` (default), US `https://us.cloud.langfuse.com`, HIPAA `https://hipaa.cloud.langfuse.com`. A wrong host or wrong keys give no signal in the app: the run succeeds and nothing is delivered (by design, see ADR-015). Check delivery in the Langfuse UI or through its REST API (`GET /api/public/v2/observations`; the v3 traces API was removed from Langfuse Cloud). Requires `langfuse>=5`.

**Failure isolation.** A dead collector or Langfuse never fails or changes a run; the failure is printed once to stderr as `observer.export_error <ExceptionClass>`. Flush and shutdown wait at most 5 s.

**Wiring.** `build_deps` builds the observer with `build_observer(settings, CompositeObserver(log, store))` and the model client with `wrap_llm(settings, ...)`; `WorkflowRunner.run` calls `set_trace_context` before the run and `reset_trace_context` after it; the app lifespan flushes and shuts the adapters down (5 s bound) through `Deps.shutdown`.

## Enabling the adapters in docker compose

The api image is built without the optional extra, so a flag set to `true` makes the api exit with code 3 (fail fast) until the package is installed. To enable the adapters in the compose stack:

1. In `.env.local`, set `LANGFUSE_ENABLED=true` (and/or `OTEL_ENABLED=true` with `OTEL_EXPORTER_OTLP_ENDPOINT`), `LANGFUSE_HOST` for the project region, and `LANGFUSE_PUBLIC_KEY` / `LANGFUSE_SECRET_KEY`.
2. Set `API_UV_EXTRAS=--extra observability` (build argument `UV_EXTRAS` of `api/Dockerfile`).
3. Rebuild and restart the api: `docker compose --env-file .env.local up -d --build api`.

`docker-compose.yml` forwards `OTEL_*` and `LANGFUSE_*` to the api with empty or `false` defaults, so leaving them unset keeps the adapters off. A wrong host or wrong keys fail silently: check delivery in the Langfuse UI. A missing package makes the api exit with code 3.

## Evals sync to Langfuse (optional, RF-14)

`python -m evals` (and `make evals`) can send the dataset and the run just made to Langfuse, so prompt versions can be compared side by side in the Langfuse UI ([ADR-018](adr/ADR-018-evals-sync-langfuse-one-way.md)). It is the last step of the command and runs only when `LANGFUSE_ENABLED=true` (values `true/1/yes` or `false/0/no`) is in the **process environment**, together with `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST` for the project region (default EU; US is `https://us.cloud.langfuse.com`). The harness never reads these from `.env.local`. It needs the optional extra (`uv sync --extra observability`). With the flag off nothing changes: `langfuse` is not imported and the output and the reports are the same as before.

- **Source of truth.** The repo JSONL in `evals/dataset/`. The sync is one way, repo to Langfuse; nothing is read back. A case found in Langfuse returns to the repo through a human pull request, and edits made in the UI are overwritten by the next run.
- **Datasets.** `itau-evals-analyzer` and `itau-evals-rag`, created if missing. Every case of both files is upserted on every run, even with `--split`, as item `<suite>--<case_id>` (so a rerun never duplicates). Item `metadata`: `suite`, `case_id`, `split`, `heldout`, `tags`, `dataset_version`; held-out cases also carry the tag `heldout`, to filter them in the UI.
- **Runs.** One experiment run per suite with status `ok`, named `<prompt_version>-<llm_mode>-<commit>-<UTC timestamp>` (for example `ctx-analyzer-v2-recorded-abc1234-20261209T150000Z`). The run replays the outcome the harness already computed; the model is not called again (Langfuse also creates one trace per item). Run metadata: `prompt_version`, `llm_mode`, `provider`, `model`, `k`, `split`, `dataset_version`, `commit`, `cost_usd`, `suite`. A run made from recorded outputs is synced too and marked `llm_mode=recorded` (the report says `fake`); it is a harness self-test, not model quality. A report aborted by the cost cap syncs the items and no run.
- **Scores.** Per case, Analyzer: `pass_rate`, `pass_k` (failed grader names in the comment). RAG: `recall`, `precision` (omitted when `null`), `isolation_violations`, `passed`. Per run: every non-null number of the report metrics, named `<metric>.<split>` (for example `intent_accuracy.all`).
- **What never is sent.** The LLM key, `OPENROUTER_API_KEY`, any `LANGFUSE_*` value, prompts, raw model text and the environment. Only ids, tags, the fictional case content, counts and numbers.
- **Fail fast.** With the flag on, before any suite runs (nothing is spent): a missing package (message with the install hint), a missing key, a host that is not http(s) or a bad flag value end with exit 2, naming the package or the variable, never a value.
- **Failure isolation and silent failure.** A backend or SDK failure during the sync never changes the result: the reports are written, the exit code is the one the run would give, and one line `langfuse.sync_error <ExceptionClass>` goes to stderr. Flush waits at most 5 s. As with the adapters above, a wrong host or wrong keys give no signal: the summary line `langfuse: synced <n> items, <m> runs (<host>)` says what was sent, not that it arrived. Check the datasets and runs in the Langfuse UI.
