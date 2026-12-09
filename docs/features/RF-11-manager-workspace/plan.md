# RF-11. Manager Workspace: Implementation Plan

Spec: docs/features/RF-11-manager-workspace/spec.md · Complexity: medium · Phases: 4

## Prerequisites

- RF-09 (API + workflow) is `success` and on main: `POST /messages`, `X-Manager-Id`, `/debug/*`, CORS and `/healthz` exist and are not changed by this feature. RF-01 provides the `web/` placeholder, the compose `web` service and the CI `web` job. Foundation is complete.
- Worktree `D:\Project\agente-itau-rf11`, branch `feat/RF-11-manager-workspace`. Merge order: RF-10 first, then RF-11; only the RF-11 row of `docs/STATUS.md` can conflict. RF-11 does not touch `api/app/**`, `config.py`, `pyproject` or `.env.example`.
- The session uses its own database (`agente_itau_claude_rf11_<slug>`), its own env file copied from the main checkout and its own free ports (first free above the defaults, checked with `scripts/ports-check.sh` and again before starting). Never the shared stack.
- New npm packages are dev-only and pinned (Vitest, Testing Library, jest-dom, user-event, jsdom, optionally MSW); the `dependencies` gate applies. The `security` gate is expected and waits for the owner.
- The live check LV-1 needs `OPENROUTER_API_KEY` and `LLM_MODEL` in the process environment, the cap US$0.30 and the owner's separate approval at the end. The plan never runs it and never reads or prints a key.
- Conventions: Conventional-style commit messages in English (`feat(RF-11): ...`), one commit per phase after lint (`tsc --noEmit`), unit tests and the build pass.

## Phase 1: Foundation of the web app

**Goal:** the web project builds and tests with typed contracts, the API client, state, copy and money formatting, and the encoding bug is fixed.

**Covers:** RF-11 (PRD section 4); AC-9, AC-13, AC-14 (build arg, encoding, CI), AC-15 (storage), part of AC-2, AC-3.

**Steps:**

1. **Web project setup** - Add the test tooling and scripts, set the dev server port from `WEB_PORT`, repair the UTF-8 text of `index.html` and `main.tsx`, and pass `VITE_API_BASE_URL` through the Dockerfile and compose; run the new tests in the CI `web` job (spec Sections 3, 4).
2. **API contracts and client** - Write the TypeScript types that mirror the RF-09 contracts and the typed client with headers, timeout, shape guard and error mapping to pt-BR copy (spec Section 5, error table in Section 1).
3. **State and shared libraries** - Implement the reducer, the session provider with id-only storage, the money formatter, the date helper and the pt-BR copy file (spec Section 1 business rules).
4. **Fixtures and contract guard** - Record the fixtures of the seven scenarios and the error bodies from the fake-LLM stack and add the Python test that validates them with the real models; add the repo-hygiene test for the build arg.

**Done when:** `web/src/api/client.test.ts`, `web/src/api/errors.test.ts`, `web/src/lib/money.test.ts`, `web/src/state/reducer.test.ts`, `web/src/state/storage.test.ts`, `web/src/config/env.test.ts`, `web/src/test/encoding.test.ts`, `api/tests/contracts/test_web_fixtures.py` and `tests/foundation/test_repo_hygiene.py::test_web_build_arg_in_compose_and_dockerfile` pass, and `npm run build` succeeds.

## Phase 2: Identity, conversation and evidence

**Goal:** the manager can pick an identity and a customer, send a message and see readiness, facts, hypotheses, conflicts and topics.

**Covers:** AC-1 (banner), AC-2, AC-3, AC-4, AC-5, AC-12, AC-16, AC-18 (landmarks).

**Steps:**

5. **Header and disclaimer** - Build the always-visible disclaimer and simulated-auth label, the manager and customer pickers with validation, "Nova conversa" and the health line.
6. **Conversation panel** - Build the message input with counter, send behavior, echo, loading state and the per-run outcome line.
7. **Evidence and readiness panels** - Render facts, hypotheses and conflicts as visually distinct kinds with "Corrigir", the readiness status, blockers grouped by resolution and the human-referral notice, always as text.
8. **Topics panel** - Render the investigation topic cards with "Usar pergunta" and the text-only rule for untrusted strings.

**Done when:** `web/src/components/DisclaimerBanner.test.tsx`, `Header.test.tsx`, `ConversationPanel.test.tsx`, `EvidencePanel.test.tsx`, `ReadinessPanel.test.tsx`, `TopicsPanel.test.tsx`, `web/src/hooks/useHealth.test.tsx`, `web/src/App.test.tsx` and `web/src/test/no-raw-html.test.ts` pass.

## Phase 3: Scenarios, human review and error states

**Goal:** the screen covers every outcome of the seven demo scenarios, the manager can register a decision, and every error is handled.

**Covers:** AC-1 (scenarios panel), AC-6, AC-7, AC-8, AC-9 (UI), AC-10.

**Steps:**

9. **Scenarios panel** - Render the simulation scenarios in BRL with capacity badges and the repeated disclaimer, and the messages for the non-success statuses without numbers.
10. **Human review panel** - Add the local decision flow with the "a IA não decide" label and the correction flow that reuses the normal message path; none of it is sent to the API.
11. **Error banner** - Add the error and retry presentation by error code with the trace id, including the 403 case that renders no data.

**Done when:** `web/src/components/ScenariosPanel.test.tsx`, `HumanReviewPanel.test.tsx`, `ErrorBanner.test.tsx` and the remaining unit tests of the spec's AC-6 to AC-10 pass, and `npm run build` succeeds.

## Phase 4: Debug panel, browser verification and documentation

**Goal:** the optional debug timeline works, the deterministic stack for the browser checks exists, the documentation and ADR are written, and every browser step of the spec has been run.

**Covers:** AC-11, AC-14 (CORS from the web origin), AC-17, AC-18 (keyboard), AC-19 (live check prepared).

**Steps:**

12. **Debug panel** - Add the toggle, the run timeline, the runs list, the metrics summary and the server-disabled state, rendering event data as text.
13. **Browser verification stack** - Add the test-only fake-LLM API entry and the bring-up script that uses the session's own database, ports and env file, and run the verification script V1 to V13 of the spec with `playwright-cli` against it, using the recorded-fixture interception only as the documented fallback.
14. **Documentation and ADR** - Write the ADR for the client-only manager decision, add the run notes to the README, and update only the RF-11 row of `docs/STATUS.md`.

**Done when:** `web/src/components/DebugPanel.test.tsx` and `web/src/hooks/useDebugRun.test.tsx` pass, the full `npm test`, `npm run build`, the Python suite of `api/tests/contracts` and `tests/foundation` pass, and the browser steps V1 to V13 give the expected results. The live check LV-1 (spec Section 7, steps L1 to L5, cap US$0.30) is prepared and listed as pending the owner's approval; it is not run by the plan.
