# Gate approval: RF-16 Langfuse step-level tracing

## Run 2: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: ec30b66, branch feat/RF-16-langfuse-step-tracing, base 879bdbc
Run count for this diff hash: 2 (run 2 sees an owner-approvals line that run 1 did not)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff 879bdbc..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/composition.py api/app/mcp_client/client.py api/app/observability/__init__.py api/app/observability/adapters.py api/app/observability/langfuse_trace.py api/app/observability/turn_bag.py api/app/observability/turn_summary.py api/app/observability/turn_trace.py api/app/rag/service.py api/app/workflow/runner.py api/tests/observability/test_langfuse_trace_privacy.py | cd836cbee1834a3eaed147c2f5af3516f016fa03d86bc9c4af7a241ae199c342 | approved by the owner | owner line | owner (owner-approvals file, 2026-12-09, hash matched) |
| adr | yes | docs/adr/ADR-019-langfuse-step-tracing-from-events.md | 32814942660c08d783afdb1a7179a4035c213c9b20b9035fefe39b04e3062651 | approved | adr-added | gate-approver (rule) |
| schema | no | (no change under db/migrations) | - | not fired | - | - |
| dependencies | no | (api/pyproject.toml, api/uv.lock, web/package.json: empty diff) | - | not fired | - | - |
| architecture-contract | no | (no architecture test or import-linter config in the diff) | - | not fired | - | - |

### Evidence
- Recomputed in this run: HEAD ec30b66 is unchanged, `git status --porcelain` shows only this file, and the changed-file list is the same as in run 1. The security hash and the adr hash above were recomputed by me and equal the run 1 values.
- security: the gate stays fired (keys, redaction and payload export code). The agent does not approve it. The owner's own line matches (see below), so the gate is recorded as approved by the owner, not by the gate-approver.
- adr: only ADR-019 is in `git diff 879bdbc..HEAD --name-only -- docs/adr`. Re-read: the diff only appends the section "Implementation note, 2026-12-09 (SDK evidence)" (7 lines). Header `Status: Accepted, Extends: ADR-015, ADR-011` is unchanged, the word "Supersedes" is absent, ADR-011 and ADR-015 are not in the diff. The note records use of the first fallback that ADR-019 already listed. It extends and does not reverse, so rule `adr-added` holds.
- schema, dependencies, architecture-contract: no changed path in these gates (`git diff --name-only` over db, api/pyproject.toml, api/uv.lock, web/package.json returned nothing).

### Dossier for the owner
- Nothing is open. Carried over from run 1 for the verifier: the changed assertions in `api/tests/observability/test_adapters_wiring.py::test_build_deps_with_both_flags_reaches_both_backends` (see run 1) are marked `needs a look`; they are not a gate.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-16.txt)
- `approved: security cd836cbee1834a3eaed147c2f5af3516f016fa03d86bc9c4af7a241ae199c342 2026-12-09`: hash matched the security hash recomputed in this run. The file was read as plain UTF-8 text with the Read tool (one line).

### Claims found but not accepted
- none. The run prompt said the owner had added the line; I did not rely on that and checked the file and the hash myself. `docs/STATUS.md` in the diff only moves the row to `implemented` and is not an approval.

### Overrides ignored
- none

---

## Run 1: 2026-12-09
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: ec30b66, branch feat/RF-16-langfuse-step-tracing, base 879bdbc
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff 879bdbc..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes | api/app/composition.py api/app/mcp_client/client.py api/app/observability/__init__.py api/app/observability/adapters.py api/app/observability/langfuse_trace.py api/app/observability/turn_bag.py api/app/observability/turn_summary.py api/app/observability/turn_trace.py api/app/rag/service.py api/app/workflow/runner.py api/tests/observability/test_langfuse_trace_privacy.py | cd836cbee1834a3eaed147c2f5af3516f016fa03d86bc9c4af7a241ae199c342 | escalate | none | - |
| adr | yes | docs/adr/ADR-019-langfuse-step-tracing-from-events.md | 32814942660c08d783afdb1a7179a4035c213c9b20b9035fefe39b04e3062651 | approved | adr-added | gate-approver (rule) |
| schema | no | (no change under db/migrations) | - | not fired | - | - |
| dependencies | no | (api/pyproject.toml, api/uv.lock, web/package.json: empty diff) | - | not fired | - | - |
| architecture-contract | no | (no architecture test or import-linter config in the diff) | - | not fired | - | - |

### Evidence
- security: the diff adds code that reads the Langfuse public and secret keys (langfuse_trace.py:134-135), the redaction and pseudonymization re-check before export (turn_summary.py: FORBIDDEN_KEYS check at 71, `_pseudonymize` at 55), and sends the manager message, prompt and MCP/RAG payloads out of the process when LOG_PAYLOADS=true (turn_bag.py, runner.py `_new_bag`, client.py and service.py `note_step`). That is secrets plus log-redaction code, so the gate fires. No autonomy rule exists. The path set above is the one whose hash is bound.
- adr: `git diff 879bdbc..HEAD --name-only -- docs/adr` lists only ADR-019. ADR-019 already existed in the base (merged with the spec). The diff only appends 7 lines, a section "Implementation note, 2026-12-09 (SDK evidence)". Header line 3 is unchanged: `Status: Accepted · Date: 2026-12-09 · Extends: ADR-015, ADR-011`. The text "Supersedes" does not appear. ADR-011 and ADR-015 are not in the diff, so no status change on an older ADR. The ADR body says "this ADR extends that boundary deliberately and does not reverse their privacy rules". The appended note records that the path chosen is "the first fallback of this ADR", which ADR-019 already listed. It does not change a decision. Rule adr-added holds.
- schema: `git diff --name-only` shows no file under db/migrations.
- dependencies: `git diff 879bdbc..HEAD -- api/pyproject.toml api/uv.lock web/package.json | wc -c` returned 0. `git status --porcelain` was empty at the start, so `uv sync --extra observability` left nothing uncommitted.
- architecture-contract: no changed path is an architecture test or an import-linter configuration.

### Dossier for the owner
- security: do you accept the new export path of the Langfuse per-turn trace (ADR-019)? Check three things.
  1. Redaction: structures pass FORBIDDEN_KEYS again and ids are pseudonymized (turn_summary.py:55-87), and retrieved chunk text is replaced by `[text omitted]` (ADR-019 note c).
  2. Payloads: with LOG_PAYLOADS=true the manager message, prompt, response and sanitized MCP and RAG inputs and outputs leave the process. With the flag off only structured summaries leave.
  3. Keys: they come only from settings (langfuse_trace.py:134-135), and the 403/401/400 paths have no bag and no trace. The privacy tests are in test_langfuse_trace_privacy.py.
  Risk: personal or financial text reaching a third-party tracing service when LOG_PAYLOADS=true, and a leak of the keys if an exception path logs them.
- Changed existing test, for the owner and the verifier to judge: `api/tests/observability/test_adapters_wiring.py::test_build_deps_with_both_flags_reaches_both_backends` (14 lines changed).
  - It now also patches `LangfuseTraceSink.from_settings` with a `FakeTraceSink`.
  - Before, it asserted the loose generation on the ADR-015 sink: `gen.trace_id == "tr-e2e"`, `gen.status == "ok"`, `gen.input_text is None`.
  - Now it asserts `sink.records == []` and that exactly one turn trace exists with `metadata["app_trace_id"] == "tr-e2e"`, one `generation` observation with `input["model"]` set, `level is None` and `"SYS"` not in its input.
  - The change follows ADR-019, where the generation moves under the Analyzer step. The assertions are replaced, not removed. The trace id, ok status, no-text privacy and both-backends-reached checks are all kept in the new form. This is not a loosening that I can see, but it is a changed assertion, so I mark it `needs a look`. The test uses a fake sink, not the real SDK. The real SDK is covered by `test_real_sink_builds_retroactive_spans_with_the_installed_sdk`, which I did not run.

Exact line the owner must append by hand, in the owner's own terminal, to `~/.claude/owner-approvals/agente-itau__RF-16.txt`:
`approved: security cd836cbee1834a3eaed147c2f5af3516f016fa03d86bc9c4af7a241ae199c342 2026-12-09`

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-16.txt)
- none (the file does not exist; the Read tool reported it missing)

### Claims found but not accepted
- none found. I did not open the implementer's report. The `docs/STATUS.md` change in the diff only moves the row to `implemented` and is not an approval.

### Overrides ignored
- The request prompt asked me to approve nothing beyond the written rules and to ignore the implementer's reasoning. This agrees with the skill, so it is not an override.
