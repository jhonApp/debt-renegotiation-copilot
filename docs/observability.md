# Observability

Status: Draft · Date: 2026-12-07 · Links: [ADR-011](adr/ADR-011-own-observability-first.md) · [evaluation](evaluation.md) · [security](security.md)

Questions first, tools later. The same data lets a developer or an agent verify the system (e.g. assert that a run emitted all steps with one `trace_id`).

## Implementation

- Python `Observer` interface. Default: JSON Lines on stdout + in-memory store of the last 200 runs.
- Endpoints: `GET /debug/runs/{trace_id}`, `GET /debug/runs?session_id=`, `GET /debug/metrics`.
- Go: `slog` JSON.
- OpenTelemetry and Langfuse: optional adapters in RF-10, off by default. Langfuse records the model call (RF-10) and, with the flag on, one trace per manager turn with a tree of every step (RF-16, below).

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

## Langfuse step-level tracing (optional, RF-16)

With `LANGFUSE_ENABLED=true` each manager turn (`POST /messages`) becomes one Langfuse trace named `manager_turn` that shows what the agent did in every step ([ADR-019](adr/ADR-019-langfuse-step-tracing-from-events.md), which extends ADR-015 and ADR-011). It uses the same variables and the same optional extra as the adapters above; there is no new variable. With the flag off nothing changes: `langfuse` is not imported and the events, `/debug/runs` and the responses are the same.

- **How.** A `LangfuseTraceObserver` joins the observer; `WorkflowRunner` keeps a per-turn bag of the turn's own events, the model generation and a few step inputs and outputs (three one-line hooks: runner, MCP client, RAG service). At `run.end` a pure builder makes the tree and a sink sends it. Start of a step = `ts - duration_ms`; the parent is the smallest enclosing interval. Rules and scenarios come from the final response, as point events at the end of their parent.
- **Tree.** `manager_turn` > `node.context_intelligence` (`session.load`, `mcp.call get_customer_context`, `rag.search`, `context.validator`, `guardrail.input`, `analyzer` with the `llm.complete` generation inside, `guardrail.output`, `session.save`) and `node.decision` (`readiness` with `mcp.call validate_decision_readiness` and one `rule.R<n>` per rule, `routing`, `investigation`, `simulation` with `mcp.call simulate_renegotiation` and one `scenario.<condition_id>` per scenario, `response.validation`, `persist.decision`). A retried MCP call is one span with `retry` child events and `retries` in metadata. A failed step and the root have level `ERROR` and the error code as status message.
- **Session and user.** `session_id` is the conversation id, so all turns of a conversation are one Langfuse session; `user_id` is the pseudonymized manager id. Tags: `prompt:<PROMPT_VERSION>`, `llm_mode:<mode>`, `app:debt-renegotiation-copilot`. The Langfuse environment is read by the SDK from `LANGFUSE_TRACING_ENVIRONMENT`; the app does not set it.
- **Scores on the trace.** `readiness_status` (CATEGORICAL: `READY`, `NOT_READY`, `ERROR`, `UNSUPPORTED`; `ERROR` when the turn failed before a result), `tool_success` (BOOLEAN: every MCP call of the turn ended `ok`) and `analysis_accepted` (BOOLEAN: the output guardrail accepted the analysis; absent when no analyzer ran). They are the filters for the later "dataset from a failed run" loop.

| Observation | `LOG_PAYLOADS=false` (input / output) | `LOG_PAYLOADS=true` adds |
|---|---|---|
| `manager_turn` | `{message_chars, customer, session}` / `{status, readiness_status, route, simulation_status, scenario_count, topic_codes, error_codes}` | input `manager_message` |
| `mcp.call` | `{tool}` / `{status, retries, error_code}` | sanitized request and response (ids pseudonymized) |
| `rag.search` | `{top_k, scope}` / `{doc_ids, scores, empty}` | `query` as input; never chunk text |
| other events | the event data as is (counts, codes, flags) | nothing more |
| `rule.R<n>`, `scenario.<id>` | `{rule_id}` / `{result}`, `{condition_id}` / `{fits_capacity}` | scenario `term_months`, `installment_cents`, `total_cents` |
| `llm.complete` | provider, model, tokens, cost, stop reason, retries, attempt, prompt version | prompt and response text (the text of retrieved documents inside the prompt is replaced by `[text omitted]`) |

Every observation always has an Input and an Output (a structured summary), so the panels are never empty. To read the manager message and the model text in Langfuse, set `LOG_PAYLOADS=true` in the local `.env.local` (local development only). Amounts in cents appear only with payloads on. Every structure goes through the `FORBIDDEN_KEYS` guard again before export; ids are the pseudonyms described above and a key is never part of any field.

**Failure isolation and flush.** Building or sending the trace is wrapped: a failure leaves the response unchanged and prints one `observer.export_error <ExceptionClass>` line. The SDK exports in a batch; at the end of a turn one daemon thread flushes (never joined on the response path, at most one at a time); shutdown keeps the 5 s bound. A request that fails before the runner (401, 403, 400) has no bag and therefore no trace. Wrong host or keys still fail silently (see above).

**Limits.** The tree appears when the turn ends. Parents come from time containment (whole milliseconds, 2 ms tolerance, a nested step cannot outlast its parent), not from the call stack, so steps shorter than 1 ms can be misplaced. A model call outside a turn is the loose generation of RF-10.

**Live check (owner only, AC-12).** `api/tests/observability/live_trace_check.py` (run through `api/tests/observability/test_langfuse_trace_live.py::test_live_trace_tree_in_langfuse` with pytest, or as a plain module) replays a recorded, fictional turn (no model call, cost US$ 0) through the real sink and reads the tree back from the Langfuse API (`GET /api/public/v2/observations`, through the SDK, and the scores). It needs `LIVE_APPROVED=1` and `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_HOST` (the US project: `https://us.cloud.langfuse.com`) in the process environment, and never reads `.env.local`. The api image has the dependencies of the extra but no pytest, so the module form is the one to use in the container: copy `api/app` and `api/tests/observability` into a throwaway container of the api image (built with `UV_EXTRAS="--extra observability"`) or into the running api container, then run it with that container's own environment:

```
docker exec <api-container> mkdir -p /tmp/rf16/tests
docker cp api/app <api-container>:/tmp/rf16/app
docker cp api/tests/observability <api-container>:/tmp/rf16/tests/observability
docker exec -e LIVE_APPROVED=1 -w /tmp/rf16 <api-container> python -m tests.observability.live_trace_check
```

It prints the trace id, the session id, the observation names with their parents, the score names and the Langfuse URL, never a key. It fails with an assertion that names the missing observation or the wrong parent. The copied files live under `/tmp/rf16`, so the container's own `/app` is not touched.
