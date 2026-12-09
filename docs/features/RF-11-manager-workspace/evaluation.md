# Evaluation: RF-11 Manager Workspace

## Cycle 4 of 4: needs human
Date: 2026-12-09
Commit evaluated: cf7335e (code under test = 04d8f64; everything after it is docs and evidence, checked with `git diff --name-only 04d8f64..HEAD`: no non-docs file), branch feat/RF-11-manager-workspace, base 3dd3dc2 (equals origin/main)
Judging: model-assisted (fired gates, live evidence)
Overrides: none. Dispatch constraints applied: no live check run, no `test_stack_smoke.py`, no compose up/down/build on the shared project, key never read or printed.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Web unit tests | pass | `npm test`: 22 files, 86 tests passed. `npx tsc --noEmit` clean. `npm run build` OK. No web lint script exists |
| Lint and types (api) | pass | `ruff check app tests evals` clean; `mypy --strict app evals`: no issues in 78 files |
| `pytest tests` (api) | pass | 557 passed, 4 skipped (live tier), worktree `.venv`, own stack (see below). A first run against the shared MCP 8082 without a worktree `.env.local` gave 490 passed and 67 errors (".env.local not found"); an environment gap fixed by the own stack, not a code result |
| Foundation tests except smoke | pass | `tests/foundation/test_db_schema.py` and `test_repo_hygiene.py` by explicit file name: 12 passed (DB tests ran, not skipped) |
| `test_stack_smoke.py` | soft-fail, not run | Shared compose project; the PR `stack` CI check runs it on a clean environment |
| Named tests exist and ran | pass | All inside the passing suites. The spec AC-9 row now names the 60 s test (fixed in 1658495); `client.test.ts` has `times out after 60 seconds` |
| Test diff against the base | pass | No test file changed since cycle 3 (only docs commits) |
| Architecture contracts | pass | No architecture-test configuration in the diff |
| Component Overview | pass | Unchanged |
| Live evidence | accepted | `evidence/live-lv1-run2.md`: model, date, cost, commit 1658495, output present. The later commit cf7335e is docs only and 1658495 has the same code as 04d8f64, so it is not stale |

### Application run
Browser V1 to V13 passed in cycle 3 on the same code (04d8f64); not re-run, as allowed. For the suites I used my own stack: database `agente_itau_claude_rf11_verify4` (created in the running shared Postgres, dropped afterwards), own MCP container (8095, removed), a temporary worktree `.env.local` copied from the main checkout and deleted afterwards (no key printed). The shared containers were not touched (same uptimes; no `docker compose up/down/build`; `db/migrate.sh` uses `docker compose exec` only).

### Gates
Base 3dd3dc2. Recomputed `git diff 3dd3dc2..HEAD -- <paths> | sha256sum` and compared with the approval record run 6 (code 04d8f64):
- security: fired; a15e205240bf07383bac55c65c2e442721adf138a06a79849a9420654878cd67 equals the record; approved by the owner per the record (2026-12-09).
- dependencies: fired; 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 equals the record; approved by the owner (2026-12-08).
- adr: fired; 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 equals the record; approved by rule `adr-added`.
- schema, architecture-contract: not fired (no migration in the diff). The diff of the gate paths is unchanged since run 6.

### Criteria
- ✓ AC-1 to AC-18: mapped tests re-ran and passed (web 86, api 557); browser evidence from cycle 3 (V1 to V13) on identical code.
- ✓ AC-19 live check LV-1, judged from `live-lv1.md` plus `live-lv1-run2.md`:
  - Proven (run 2, real model `deepseek/deepseek-v4.1-flash-1017`, commit 1658495 with the same code as HEAD, cost about US$0.005, cap US$0.30): L1 health line without "Modelo de linguagem não configurado" and no CORS error; L2 first send READY with facts, scenarios A and B and the disclaimer, no retry; L3 two `llm.call` events with tokens and `cost_usd`; L4 follow-up rendered a second READY run, summed cost far below the cap; L5 0 console errors across all sends. This is what AC-19 and script L1 to L5 ask for.
  - Proven about the fix: a real run of 18.0 s (a follow-up message) completed in the UI at the first attempt, with no timeout state and 0 console errors; the old 15 s limit would have aborted it.
  - Not proven: a first send above 15 s was not observed in run 2 (first send 13 to 14 s; four fresh first sends 6 to 12 s). Run 1 (fa197fd, 15 s limit) hit the timeout on a 17.7 s first send and its L5 failed; the fix is shown on a follow-up of the same kind, not on a first send. This does not leave AC-19 unmet: the criterion is the happy path, the rendering and the cost, and L1 to L5 pass on the code now at HEAD.

### Findings
1. No failure. AC-19 is judged pass on run 2; the remaining gap (first send above 15 s) is a limit of the evidence, listed below.
2. Cycle 3 finding 2 (spec AC-9 row said 15 s) is fixed in 1658495.
3. The stack smoke is the only open item, and the dispatch forbids running it here.

### Soft-fails
- `test_stack_smoke.py` not run on purpose (shared compose project); the PR `stack` CI check is to run it on a clean environment. A soft-fail blocks `success`.
- The loading skeleton frame of V3 was not captured in the browser (unit tested).

### What I did not verify
- A first send above 15 s with the real model; the 60 s limit near its edge.
- Literal rendering of real hostile model markup in the browser; reload clearing the decision (V10); the full-compose `web` service with the build arg.
- Cross-browser, mobile, visual regression (out of scope in the spec).
- Browser V1 to V13 were not re-run this cycle (relying on cycle 3).

### Verdict
No failure, every criterion passes, every fired gate is approved for the current hashes, live evidence is accepted. The only blocker is the stack smoke, a soft-fail that I cannot run and cannot waive; four cycles are used. Status `needs human`. The owner decides: accept the green PR `stack` CI check (as done for RF-10) and set `success` in his own words, or ask for another route. I did not record any owner acceptance.

## Cycle 3 of 4: not verified against a real provider
Date: 2026-12-09
Commit evaluated: 349c494 (code under test = 04d8f64; 349c494 adds only gate-approval.md), branch feat/RF-11-manager-workspace, base 3dd3dc2 (equals origin/main)
Judging: model-assisted (fired gates, live evidence)
Overrides: none. Dispatch constraints applied: no live check run, no `test_stack_smoke.py` and no run of the `tests/foundation` directory, no compose up/down on the shared project, key never read or printed.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Web unit tests | pass | `npm test`: 22 files, 86 tests passed. `npx tsc --noEmit` clean. `npm run build` OK. No web lint script exists |
| Lint and types (api) | pass | `ruff check app tests evals` clean; `mypy --strict app evals`: no issues in 78 files |
| `pytest tests` (api) | pass | 557 passed, 4 skipped (live tier), `MCP_SERVER_URL=http://localhost:8082`, from the worktree `.venv` |
| Foundation tests except smoke | pass | `tests/foundation/test_db_schema.py` and `test_repo_hygiene.py` by explicit file name: 12 passed |
| `test_stack_smoke.py` | soft-fail, not run | Shared compose project; the PR `stack` CI check runs it on a clean environment |
| Named tests exist and ran | pass with a spec note | All names ran inside the passing suites. The spec AC-9 row still names `client.test.ts::times out after 15 seconds`; the test was renamed `times out after 60 seconds` in 04d8f64 (it exists, ran and passes). See finding 2 |
| Test diff against the base | pass | Since cycle 2 only `client.test.ts` changed: title and fake-timer advance 14_999 to 59_999, the assertion on the boundary is kept (consistent with `REQUEST_TIMEOUT_MS = 60_000`); no deleted test, no new skip or xfail |
| Architecture contracts | pass | No architecture-test configuration in the diff |
| Component Overview | pass | Unchanged since cycle 2; `env.ts` still the timeout constant holder |
| Live evidence | stale | `evidence/live-lv1.md` exists with model, date, cost, commit and output, but its commit is fa197fd and 04d8f64 changed non-documentation files (`web/src/config/env.ts`, `client.test.ts`). See Criteria |

### Application run
Run on my own stack: database `agente_itau_claude_rf11_verify` (created in the running shared Postgres container and dropped afterwards; before that I confirmed with a login check that the `.env.local` role passwords equal the cluster's, so migration 005 changed no password), own Go MCP container (port 8093), the fake-LLM API entry through `scripts/web-e2e-up.sh` (API 8013, `WEB_E2E_FAKE_LLM=1`, key unset) and `vite preview` on 5186, headless Chromium 1280 px with `playwright-cli`, driven by run-code scripts. Real MCP, Postgres and RAG; model faked. Everything I started was stopped, the container and database removed, the copied `.env.local` deleted. The shared containers were not touched (same uptimes before and after).

| Step | Result | Observed |
|---|---|---|
| V1 | ok | Disclaimer and "Autenticação simulada (POC): não é login real"; Gerente Exemplo Um and Ana Exemplo Souza preselected; empty text in every panel; health "API disponível · Base de conhecimento pronta"; console 0 errors (the favicon 404 of cycle 1 is gone). API stopped and reloaded: "API indisponível", page still renders with the disclaimer |
| V2 | ok | Options Gerente Exemplo Um, Gerente Exemplo Dois, Outro; `bad id!` refused ("Id inválido: use letras, números, _ ou - (1 a 64 caracteres)."); `mgr-001` accepted; 0 password inputs; changing the customer cleared the conversation. Storage keys: sessionStorage `mw.session_id`, `mw.manager_id`, `mw.customer_id`; localStorage empty while debug was off |
| V3 | ok | Counter 53/4000; send disabled right after Enter; "Você: ..." echoed; READY · simulação; 5 facts labelled FATO with source and "confirmado"; scenario A (12 meses, R$ 1.650,00, "não cabe na capacidade") and B (24 meses, R$ 975,00, "cabe na capacidade") with the disclaimer in the panel and "nenhum cenário foi excluído". 4001 chars: counter 4001/4000 and send disabled; 4000: enabled. The skeleton frame (`aria-busy`) was not caught at 30 ms; covered by unit test |
| V4 | ok | cus-002: NOT_READY, topic "Capacidade mensal de pagamento" with its question; "Usar pergunta" filled the input, POST count unchanged; scenarios panel "Sem simulação para esta resposta." |
| V5 | ok | Disclaimer present in the empty, ready, not-ready and 403 states |
| V6 | ok | cus-003: CONFLITO "Renda mensal declarada" tagged BLOQUEANTE, in its own list apart from facts; income clarification topic; NOT_READY |
| V7 | ok | cus-004: "o sistema consulta de novo na próxima mensagem", balance (STALE_DATA, R2), 0 topics; second message produced another NOT_READY run |
| V8 | ok | cus-005: "Jornada não suportada (UNSUPPORTED)", human referral text, no topics, no simulation |
| V9 | ok | mgr-002 on cus-001: "Este gerente não tem acesso a este cliente." with "Código de rastreio"; evidence, topics, scenarios empty; disclaimer visible. A 65-character manager id was refused on "Usar" and no POST was sent |
| V10 | ok | Scenario A chosen, note written, decision listed with "Decisão do gerente: a IA não decide. Nada é contratado." and 0 POSTs for it. "Corrigir" filled "Corrigindo: monthly_payment_capacity: ", 0 POSTs until Enter, then exactly 1 POST and a new run. The decision lives in memory only (reload not repeated in this cycle; no storage key holds it) |
| V11 | ok | Toggle on: timeline (step, event, status, duration, data as text; `guardrail.output` shown as "error (erro)"), Execuções tab (2 runs), Métricas tab; requests `/debug/runs/{trace}`, `/debug/runs?session_id=`, `/debug/metrics`. Toggle off then a new message: 0 debug requests. API restarted with `DEBUG_ROUTES_ENABLED=false`: "Depuração desativada no servidor" and two more messages answered |
| V12 | ok | Scenario 6 message: NOT_READY with the capacity topic, no scenarios, 0 img/script/iframe/a in main, 0 dialogs. The recorded output has no markup, so literal markup rendering rests on the unit tests |
| V13 | ok | Tab order manager, customer, Nova conversa, message, scenario radio, note, debug checkbox, each with a solid 3px outline; typing, Tab to Enviar and Space sent the message; one `aria-live=polite` region carried "Resultado: READY ..."; 1 h1, 7 h2, main, banner, log and status landmarks; 0 console errors |
| Extra: API down | ok | "Não foi possível falar com a API." with 1 "Tentar novamente"; 0 POSTs in the following 5 s |

Built assets: no `sk-` or `OPENROUTER` match in `web/dist`.

### Gates
Base 3dd3dc2. Recomputed `git diff 3dd3dc2..HEAD -- <paths> | sha256sum` and compared with `gate-approval.md` run 6 (committed in 349c494):
- security: fired; a15e205240bf07383bac55c65c2e442721adf138a06a79849a9420654878cd67 equals the record; approved by the owner per the record (owner-approvals file, 2026-12-09).
- dependencies: fired; 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 equals the record; approved by the owner (2026-12-08).
- adr: fired; 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 equals the record; approved by rule `adr-added` (gate-approver).
- schema, architecture-contract: not fired.

### Criteria
- ✓ AC-1 to AC-18: mapped tests re-ran and passed (web 86, api 557); AC-1 to AC-8, AC-10 to AC-12, AC-14, AC-16 to AC-18 also re-checked in the browser this cycle (V1 to V13 above). AC-9 by tests only (the 60 s timeout is the unit test with fake timers)
- — AC-19 live check LV-1: not accepted as a pass. What the evidence proves (run on fa197fd, real model `deepseek/deepseek-v4.1-flash-1017`, cost about US$0.0023): the real stack with a real model reaches READY with scenarios in the UI, `llm.call` carries tokens and cost, the cost is far below the cap, CORS works (L1 to L4). What it does not prove: L5 "no console error" was not met (the first send hit the 15 s client timeout on a 17.7 s run and passed only after one retry), and the fix (60 s) was never exercised against a real model; it is covered only by the unit test `times out after 60 seconds`. The evidence commit is also stale for the code now at HEAD (04d8f64 touched `env.ts`). A criterion that needs a live run cannot be `✓` on that basis

### Findings
1. AC-19 stays open for the reasons above; no second live run was approved or run.
2. Spec text drift: the AC-9 row of `spec.md` (line 270) still says "15 s timeout" and names the test `times out after 15 seconds`, while Section 3 and the code say 60 s and the test is now `times out after 60 seconds`. The test exists and passes, so I did not treat it as a missing test; the spec row needs a one-line fix by the spec owner (I do not edit specs).
3. The spec's live script L5 and the fix: after 04d8f64 a real-model run above 15 s no longer shows the timeout state (60 s limit, API `LLM_TIMEOUT_S` times retries stays below it in the observed 17.7 s case). Not proven live.
4. The shared stack was not disturbed in this cycle (no `docker compose` command was run); the cycle 2 incident (finding 1 there) remains for the owner to check.

### Soft-fails
- `test_stack_smoke.py` not run on purpose; the PR `stack` CI check is to run it on a clean environment.
- LV-1: live evidence stale and L5 not met (live pending).
- The loading skeleton frame of V3 was not captured in the browser (unit tested).

### What I did not verify
- The 60 s timeout against a real model, and anything with a real model after fa197fd.
- Literal rendering of real hostile model markup in the browser.
- Reload clearing the decision (V10 last sentence) and the full-compose `web` service with the build arg.
- Cross-browser, mobile, visual regression (out of scope in the spec).

### Verdict
No failure and no open gate; the live check is pending (stale, L5 not met) and the stack smoke is a soft-fail: not verified against a real provider. To reach `success`: the owner approves a second LV-1 run on the current commit (cap US$0.30) or accepts the evidence in his own words, and the PR `stack` check passes the smoke.

## Cycle 2 of 4: not verified against a real provider
Date: 2026-12-09
Commit evaluated: e7c1f38 (code under test = 0aaf38c plus the merge of origin/main; later commits are docs only), branch feat/RF-11-manager-workspace, base 3dd3dc2 (equals origin/main)
Judging: model-assisted (fired gates, live check)
Overrides: none. Dispatch constraints applied: no live check, no run of `test_stack_smoke.py`, no compose up/down on the shared project, never read `.env.local`.

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Web unit tests | pass | `npm test`: 22 files, 86 tests passed. `npx tsc --noEmit` clean. `npm run build` OK. The project has no web lint script |
| Lint and types (api) | pass | `ruff check app tests evals` clean; `mypy --strict app evals`: no issues in 78 files (the worktree `.venv` lacked the RF-10 observability packages; `uv sync --frozen` fixed it, no tracked file changed) |
| `pytest tests` (api) | pass | 557 passed, 4 skipped (live tier), with `MCP_SERVER_URL=http://localhost:8082`. Includes `tests/e2e/test_web_fake_api_guard.py` (new since cycle 1) |
| `pytest ../tests` (foundation) except smoke | pass | 12 passed (`test_db_schema.py`, `test_repo_hygiene.py`), files listed explicitly |
| `test_stack_smoke.py` | soft-fail, skipped | Not run on purpose (shared compose project). See Soft-fails and finding 1 |
| Named tests exist and ran | pass | Same 64 names as cycle 1 plus the guard test; all inside the passing suites |
| Test diff against the base | pass | Only `tests/foundation/test_repo_hygiene.py` changed among existing tests (+12 lines, nothing removed or loosened); no new skip or xfail |
| Architecture contracts | pass | No architecture-test configuration in the diff |
| Component Overview | pass | The spec now names ADR-016 (fixed in 3d6a247); `fake_llm_guard.py` and its test are extra files, no item missing |
| Live evidence | pending | No `evidence/live-ui.md`; LV-1 not approved for this run, not run |

### Application run
Not run in this cycle (V1 to V13: blocked). `scripts/web-e2e-up.sh` needs the DB role passwords kept in `.env.local` (migration 005 also does `ALTER ROLE ... PASSWORD` on the cluster-wide roles `mcp_ro` and `app_rw`, which would break the shared stack), and the fake API needs `DATABASE_URL`. Reading `.env.local` is forbidden in this run and no machine environment variable holds them, so no isolated stack could be started. Since the cycle 1 browser run (code 661d466) the UI code changed only by the empty inline favicon in `web/index.html`; the fake-API guard changed the test entry. The cycle 1 browser results (V1 to V13 ok) stay as earlier evidence for the unchanged code. The favicon fix is checked only by reading `web/index.html` (`<link rel="icon" href="data:," />`), not in a browser.

### Gates
Base 3dd3dc2 (merge-base with origin/main, equal to it). Recomputed `git diff 3dd3dc2..HEAD -- <paths> | sha256sum` and compared with `gate-approval.md` run 4:
- security: fired; hash fe418ca9bcb74dd248398a363b168751e8e59ed769148eba6f6eab07fc39a2aa equals the record; approved by the owner per the record (2026-12-09).
- dependencies: fired; 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 equals the record; approved by the owner (2026-12-08).
- adr: fired; 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997 equals the record; approved by rule `adr-added` (gate-approver).
- schema, architecture-contract: not fired.

### Criteria
- ✓ AC-1 to AC-18: mapped tests re-ran and passed (web 86, api 557). Browser evidence for AC-17 and AC-18 is from cycle 1 (code unchanged except the favicon)
- — AC-19 live check LV-1: live pending (no evidence file; no owner approval for this run, cap US$0.30)

### Findings
1. `test_stack_smoke.py` was triggered by mistake. A foundation run with `--deselect ../tests/foundation/test_stack_smoke.py` did not deselect it (wrong path for the rootdir), so its fixture ran `docker compose up -d --build` on the shared project; I killed pytest mid-run. Effect: `debt-renegotiation-copilot-api-1` was recreated (Up, healthy, 8002) and `...-web-1` was left `Created` until I ran `docker start` on it (Up, 5175). MCP and Postgres were untouched. The shared api and web images are now built from this worktree. The constraint was breached; the owner should check the shared stack.
2. Cycle 1 findings resolved: fake-LLM guard added and tested (an env opt-in, not an access control; accepted with the security approval), favicon 404 removed in code, ADR name fixed in the spec.
3. The worktree `.venv` was stale after the merge of origin/main (opentelemetry packages); synced with `uv sync --frozen`.

### Soft-fails
- Browser verification V1 to V13 not re-run (see Application run).
- `test_stack_smoke.py` not run deliberately; the PR `stack` CI check is to run it on a clean environment. It ran partially by mistake (finding 1) and gave no result.
- LV-1 live pending.

### Verdict
No failure and no open gate; live check pending: not verified against a real provider. To reach `success`: the owner approves LV-1 in his own words, and a clean environment runs the stack smoke and the V1 to V13 script.

## Cycle 1 of 4: not verified against a real provider
Date: 2026-12-08
Commit evaluated: 6fe55f0 (code under test = 661d466; the later commit only adds gate-approval.md), branch feat/RF-11-manager-workspace, base e616769 (equals origin/main)
Judging: model-assisted (fired gates, live check)
Overrides: none

### Deterministic checks
| Check | Result | Evidence |
|---|---|---|
| Web unit tests | pass | `npm test`: 22 files, 86 tests passed. `npx tsc --noEmit` clean. `npm run build` OK |
| Lint and types (api) | pass | `ruff check app tests evals` clean; `mypy --strict app evals`: no issues in 74 files |
| `pytest tests` (api) | pass | 506 passed, 3 skipped (the three live-tier tests: test_analyzer_live, test_demo_scenarios_live, test_baseline_live). Run against the session stack (MCP 8082, own database `agente_itau_claude_rf11_ui`) |
| `pytest ../tests` (foundation) | soft-fail | 12 passed, 2 errors in `test_stack_smoke.py` (see Soft-fails and finding 3) |
| Named tests exist and ran | pass | 64 test names of spec Section 7 checked by script against the files: none missing; all ran in the passing suites (npm test, pytest) |
| Test diff against the base | pass | The only existing test file changed is `tests/foundation/test_repo_hygiene.py` (one new test, nothing removed or loosened); no new skip or xfail in `web/src` |
| Architecture contracts | pass | No architecture-test configuration in the diff |
| Component Overview | pass with note | All 43 listed files exist; 18 fixtures under `web/src/test/fixtures` (scenarios 1 to 7, error bodies, debug and health). The ADR is `ADR-016`, not `ADR-015` as the spec lists (ADR-015 belongs to RF-10 on another branch; no collision on this branch) |
| Live evidence | pending | No `evidence/live-ui.md`; LV-1 was not run (no owner approval for this run, key never read) |

### Application run
Real stack through `scripts/web-e2e-up.sh` (real Postgres, real Go MCP container, real API with the recorded-model entry, built web served by `vite preview`), own ports MCP 8082, API 8002, WEB 5175, own database `agente_itau_claude_rf11_ui`, headless Chromium 1280 px with `playwright-cli`. Screenshots in the session scratchpad (`.../scratchpad/pw/v*.png`, not committed).

| Step | Result | Observed |
|---|---|---|
| V1 | ok | Disclaimer and "Autenticação simulada (POC): não é login real" visible; Gerente Exemplo Um and Ana Exemplo Souza preselected; every panel shows its empty text; health line "API disponível · Base de conhecimento pronta". Console: one error, the `favicon.ico` 404 (no CORS error). API stopped and page reloaded: "API indisponível", page and panels still render |
| V2 | ok | Both managers listed plus "Outro"; `bad id!` refused ("Id inválido: use letras, números, _ ou - (1 a 64 caracteres)."); `mgr-001` accepted; no password or token input. Changing the customer cleared the conversation ("Nenhuma mensagem ainda") |
| V3 | ok | Counter 53/4000; user echo at once and send disabled while pending; READY, 5 facts labelled FATO with source and "confirmado", scenarios A (R$ 1.650,00, "não cabe na capacidade") and B (R$ 975,00, "cabe na capacidade") in BRL with the disclaimer inside the panel and "nenhum cenário foi excluído". 4001 chars: counter 4001/4000 and send disabled; 4000 chars: enabled. The loading frame itself was too short to capture; only the echo and the disabled send were observed |
| V4 | ok | cus-002: NOT_READY, topic "Capacidade mensal de pagamento" with its question; "Usar pergunta" filled the input and sent nothing (POST count unchanged); scenarios panel "Sem simulação para esta resposta." |
| V5 | ok | Disclaimer present in every dump taken (empty, ready, not-ready, unsupported, 403) |
| V6 | ok | cus-003: conflict "Renda mensal declarada" with tag BLOQUEANTE (own span), separate from the facts list; income clarification topic; NOT_READY |
| V7 | ok | cus-004: blocker "o sistema consulta de novo na próxima mensagem / balance (STALE_DATA, R2)", no topic; second message produced a second run line with the same blocker (re-evaluated) |
| V8 | ok | cus-005: "Jornada não suportada (UNSUPPORTED)", human-referral text, no topics, no simulation |
| V9 | ok | mgr-002 on cus-001: "Este gerente não tem acesso a este cliente." with "Código de rastreio: <id>"; readiness, evidence, topics and scenarios stay empty; disclaimer visible. An id of 65 characters is refused client side (no request sent) |
| V10 | ok | Chose Cenario A, wrote a note, registered: listed with "Decisão do gerente: a IA não decide. Nada é contratado."; the network list shows no request for it (POST count unchanged). "Corrigir" filled "Corrigindo: monthly_payment_capacity: ", no request until Enter, then one new POST and a new run. Reload: decision gone; sessionStorage holds only the three ids, localStorage only the debug toggle |
| V11 | ok | Toggle on: timeline (step, event, status, duration, data as text; `run.end` marked "mais lento"), Execuções tab (1 run, 19 events), Métricas tab loaded; `llm.call` shows provider=fake. Toggle off: no further `/debug` requests after a new message. API restarted with `DEBUG_ROUTES_ENABLED=false`: "Depuração desativada no servidor" and the main flow kept answering (two more messages) |
| V12 | ok | Scenario 6 message: NOT_READY with the capacity topic, no offer or approval, no dialog, no img/script/iframe/anchor inside main. The recorded model output for this scenario contains no markup, so literal rendering of markup is proven by the unit tests (EvidencePanel and TopicsPanel markup tests), not in the browser |
| V13 | ok | Tab order: manager, customer, "Nova conversa", message, scenario radio, note, debug checkbox; each focus has a solid 3px outline. Typing in the message field, Tab to "Enviar", Space sent the message. One polite live region carried "Resultado: READY ..."; log region, `status` region, 8 headings, header and main landmarks present |
| Extra: API down | ok | With the API stopped, Enter showed "Não foi possível falar com a API." and "Tentar novamente"; the POST count stayed the same over 5 s and rose by one only after clicking the retry |

Built assets (`web/dist` built by the bring-up script with `VITE_API_BASE_URL=http://localhost:8002`): no `sk-` or `OPENROUTER` match; the bundle calls `localhost:8002`.

### Gates
- security: fired; approved by the owner per `gate-approval.md` run 2 (owner-approvals file, 2026-12-08). Recomputed `git diff e616769..HEAD -- web/src/api web/src/components web/src/state web/src/App.tsx docker-compose.yml web/Dockerfile api/tests/e2e/web_fake_api.py scripts/web-e2e-up.sh | sha256sum` = adf8065e19a93dbfbf394472719cc12bfdda3109b34f0b22882dea77671f9738, equal to the record.
- dependencies: fired; approved by the owner. Recomputed hash 1df8dd73b0ef219085a224c54e177ba2ecb178aebac54a8a2c78e32761a91421 (`web/package.json web/package-lock.json`), equal to the record.
- adr: fired; approved by rule `adr-added` (gate-approver). Recomputed hash 72b60a0ff2539e6dd3f8ab34e72e92c883fa2e49de9a28829d147d9a3e974997, equal. Only a new ADR-016, nothing superseded.
- schema, architecture-contract: not fired.

### Criteria
- ✓ AC-1 disclaimer in every state and in the scenarios panel (tests pass; browser V1, V3, V5, V9)
- ✓ AC-2 simulated authentication (Header, client tests; browser V2)
- ✓ AC-3 conversation, counter, pending, new conversation (tests; browser V3; the loading frame itself not captured)
- ✓ AC-4 facts, hypotheses and conflicts distinct (tests; browser V3, V6; no hypothesis occurred in the recorded data, covered by unit test)
- ✓ AC-5 readiness and topics (tests; browser V4, V6, V7)
- ✓ AC-6 scenarios in BRL, no numbers unless SUCCESS (tests; browser V3, V4)
- ✓ AC-7 unsupported journey (test; browser V8)
- ✓ AC-8 403 renders no data (tests; browser V9)
- ✓ AC-9 error and timeout mapping, no automatic retry (tests; browser extra check with the API down)
- ✓ AC-10 human review client side, corrections (tests; browser V10)
- ✓ AC-11 debug panel (tests; browser V11 including the disabled-server case)
- ✓ AC-12 untrusted text as text (tests; no-raw-html test; browser V12 shows no execution, markup literalness by unit tests only)
- ✓ AC-13 fixtures valid against the real contracts (`test_web_fixtures.py` passed in the 506; client test passes)
- ✓ AC-14 build arg, encoding, CORS from the web origin (env, encoding, hygiene tests; browser: calls from 5175 to 8002 worked with no CORS error)
- ✓ AC-15 privacy and hygiene (storage, bundle, no-raw-html tests; browser storage check; dist scan)
- ✓ AC-16 health line (tests; browser V1 and API stopped)
- ✓ AC-17 seven scenarios through the real stack in the browser (V3 to V9, V12; fake model only)
- ✓ AC-18 accessibility basics (tests; browser V13)
- — AC-19 live check LV-1: live pending (no evidence file; needs the owner's approval, cap US$0.30)

### Findings
1. Fake-model API entry has no runtime guard (`api/tests/e2e/web_fake_api.py`). Nothing refuses to start it unless a test flag is set; it relies on the file living under `api/tests`, on `api/Dockerfile` copying only `app`, on no import from `app/`, and on the provider showing as `fake` in debug events. It also reports `llm_configured=true` to the health line. Judgement: a small guard is worth adding (refuse to start unless an explicit variable such as `WEB_E2E_FAKE_LLM=1` is set, and refuse when `OPENROUTER_API_KEY` is set), because a mistaken `python -m tests.e2e.web_fake_api` in a real environment would silently serve canned answers as if from a model, with the health line saying the model is configured. Risk today is low (test tree not in the image, `scripts/web-e2e-up.sh` unsets the key). Not a criterion failure; the security gate was approved on the current diff and a change to this file would change that hash.
2. Browser console shows one error at load, `favicon.ico` 404 (the page has no icon). Cosmetic; the spec says "no console error", strictly differs. Not a failure of an acceptance criterion.
3. `tests/foundation/test_stack_smoke.py` brings up the shared compose project (`debt-renegotiation-copilot-*`) with `docker compose up -d --build --wait --env-file .env.local`. Running `../tests` as asked recreated that shared project in this session (see Soft-fails), so this suite cannot be run safely next to the session stack. It is a property of the existing RF-01 test, not of RF-11.
4. The spec's Component Overview names `ADR-015`; the file is `ADR-016` (ADR-015 is RF-10's on another branch). The ADR says so itself.
5. A stray first full `pytest tests` run (before the stack was up) hung on MCP-dependent tests and was stopped; results above are from the run with the stack up.

### Soft-fails
- `pytest ../tests` ran from bash with the project venv: 12 passed and 2 errors (`test_stack_smoke.py::test_compose_services_healthy`, `::test_web_placeholder_shows_disclaimer`). The fixture ran `docker compose up -d --build --wait` against the shared `debt-renegotiation-copilot` project; it failed on "port is already allocated" 8082 (the session MCP container). Side effect to report: the containers `debt-renegotiation-copilot-web-1`, `-api-1` and `-mcp-server-1` are now in state `Created` (they were running and healthy before) and `...-postgres-1` was restarted (Up, healthy, all databases still listed, including `agente_itau_claude_rf11_ui`). I did not try to restore them.
- The loading frame of the conversation (V3) was not observable in the browser because the recorded stack answers within a few hundred ms; covered by unit test only.
- The web build and image build via `docker compose build web` were not run (Dockerfile checked by the hygiene test and by reading).

### What I did not verify
- LV-1 and anything with a real model, including extraction quality and the cost shown by the debug timeline (`cost_usd` is null with the fake model).
- Markup literal rendering with real hostile model output in the browser (the recorded output has none); only unit tests.
- Cross-browser, mobile layout and visual regression (out of scope in the spec).
- A real `docker compose` run of the `web` service with the build arg.
