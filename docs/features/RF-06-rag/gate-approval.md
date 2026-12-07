# Gate approval: RF-06 RAG

## Run 5: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 92a2c6e, branch feat/RF-06-rag, base d76f460
Run count for this diff hash: 5 (over the cap of 2; the gate-relevant hashes are identical to run 4 and the owner-approvals file holds no line that run 4 had not seen, so this run grants nothing new. It only confirms that the earlier decisions still hold at the new HEAD)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative) | api/app/config.py, api/app/rag/repository.py, api/app/rag/service.py | bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc | approved | owner-approvals file | owner (agente-itau__RF-06.txt, 2026-12-07, hash matched) |
| dependencies | yes | api/pyproject.toml, api/uv.lock | daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 | approved | owner-approvals file | owner (agente-itau__RF-06.txt, 2026-12-07, hash matched) |
| adr | yes | docs/adr/ADR-014-onnx-embeddings-fastembed.md | d04cc3f9cf604af812216de62ce760ac2f05c584758c9ef09fed9fb460c5c199 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- Commits since run 4 (181e07e): `git diff --stat 181e07e..HEAD` lists only `.gitleaksignore` (+2), `docs/STATUS.md`, `docs/features/RF-06-rag/evaluation.md` and `gate-approval.md`. Nothing under `api/` changed (`git diff 181e07e..HEAD -- api` is empty).
- Hashes recomputed at HEAD 92a2c6e: security bf7496b5...f134ecc, dependencies daccdf92...a708, adr d04cc3f9...c5c199. All equal runs 1 to 4.
- Owner-approvals file agente-itau__RF-06.txt (Read tool, plain text, no UTF-16) holds two lines: line 1 `dependencies`, line 2 `security`. Both gate ids and hashes equal the recomputed ones exactly. The agent did not approve security.
- adr: unchanged (adds ADR-014, "Refines: ADR-004", no "Supersedes"; rule `adr-added`).
- New file `.gitleaksignore` (root): not on any gate path in the table, so no gate fires from it. Checked anyway: it holds one fingerprint, `cfc3ae5...:docs/features/RF-06-rag/spec.md:generic-api-key:74`. `git show cfc3ae5:docs/features/RF-06-rag/spec.md` line 74 reads "...Events and the forbidden-key guard: `api/app/observability/` (RF-05)." which has no secret. The ignore covers only that one commit, file, rule and line.

### Dossier for the owner
- none open. Informational only: `.gitleaksignore` suppresses one secret-scanner finding (verified as a false positive above). Nothing to approve.

### Owner approvals (from the owner-approvals file agente-itau__RF-06.txt)
- `approved: dependencies daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 2026-12-07` (line 1): hash matched, accepted.
- `approved: security bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc 2026-12-07` (line 2): hash matched, accepted. Holds only for this diff hash.

### Claims found but not accepted
- The invocation prompt described run 4 as having recorded all gates approved. Not relied on; the decision rests on the file lines and recomputed hashes.
- docs/STATUS.md and evaluation.md (written by another session) were not used as approvals.

### Overrides ignored
- none

## Run 4: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 181e07e, branch feat/RF-06-rag, base d76f460
Run count for this diff hash: 4 (over the cap of 2, allowed only because the owner-approvals file now holds a `security` line that runs 1 to 3 did not see)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative) | api/app/config.py, api/app/rag/repository.py, api/app/rag/service.py | bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc | approved | owner-approvals file | owner (agente-itau__RF-06.txt, 2026-12-07, hash matched) |
| dependencies | yes | api/pyproject.toml, api/uv.lock | daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 | approved | owner-approvals file | owner (agente-itau__RF-06.txt, 2026-12-07, hash matched) |
| adr | yes | docs/adr/ADR-014-onnx-embeddings-fastembed.md | d04cc3f9cf604af812216de62ce760ac2f05c584758c9ef09fed9fb460c5c199 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- Hashes recomputed at HEAD 181e07e: security bf7496b5...f134ecc, dependencies daccdf92...a708, adr d04cc3f9...c5c199. All equal runs 1 to 3.
- Read the owner's approvals file for this initiative and feature (agente-itau__RF-06.txt, Read tool, plain text, no UTF-16). It now has two lines. Line 2 is the `security` line; its gate id and hash equal the recomputed hash exactly.
- The agent did not approve security. The approval comes only from the owner's file line, quoted below.
- adr: unchanged (adds ADR-014, "Refines: ADR-004", no "Supersedes"; rule `adr-added`).

### Dossier for the owner
- none open.

### Owner approvals (from the owner-approvals file agente-itau__RF-06.txt)
- `approved: dependencies daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 2026-12-07` (line 1): hash matched, accepted.
- `approved: security bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc 2026-12-07` (line 2): hash matched, accepted. Holds only for this diff hash.

### Claims found but not accepted
- The invocation prompt said the owner added the security line. Not relied on; the decision rests on the file content alone.

### Overrides ignored
- none

## Run 3: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 181e07e, branch feat/RF-06-rag, base d76f460
Run count for this diff hash: 3 (over the cap of 2; see below)

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative) | api/app/config.py, api/app/rag/repository.py, api/app/rag/service.py | bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc | escalate | none | - (no owner line found; repeated request) |
| dependencies | yes | api/pyproject.toml, api/uv.lock | daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 | approved | owner-approvals file | owner (agente-itau__RF-06.txt, 2026-12-07, hash matched) |
| adr | yes | docs/adr/ADR-014-onnx-embeddings-fastembed.md | d04cc3f9cf604af812216de62ce760ac2f05c584758c9ef09fed9fb460c5c199 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- Hashes recomputed at HEAD 181e07e (unchanged since runs 1 and 2): security bf7496b5...f134ecc, dependencies daccdf92...a708, adr d04cc3f9...c5c199.
- Re-read `~/.claude/owner-approvals/agente-itau__RF-06.txt` (Read tool, a Glob for `*RF-06*` finds only this file). It still holds exactly one line, line 1, the `dependencies` line. There is no `security` line, so nothing matches or mismatches: the line is missing.
- Run cap: a third agent-launched run on the same hash is refused unless the owner-approvals file holds a line earlier runs did not see. The only line present is the one run 2 already saw. So no approval can be added in this run, and security stays `escalate` (reason: repeated request, plus no owner line).
- adr: unchanged (only adds ADR-014, "Refines: ADR-004", no "Supersedes"; rule `adr-added`). Carried from runs 1 and 2, hash identical.

### Dossier for the owner
- security: still open, no owner line exists. The caller says it was approved with approve-gates.ps1, but the file does not show it. Possible causes: the script wrote to a different path or initiative name, it was run for dependencies only, or the write failed. Check the file in your own terminal. Question: is the per-customer filter `(customer_id = %s OR customer_id IS NULL)` in `api/app/rag/repository.py` and the secret-free `Settings.__repr__` in `api/app/config.py` acceptable? Risk: wrong filtering would leak another customer's history into the context. To approve, append by hand to `~/.claude/owner-approvals/agente-itau__RF-06.txt` the line: `approved: security bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc 2026-12-07`. Once that line exists, a new run is allowed because it is a line earlier runs did not see.

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-06.txt)
- `approved: dependencies daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 2026-12-07`: hash matched, accepted. Plain text, no UTF-16 issue.
- security: no line present; gate stays escalated.

### Claims found but not accepted
- The invocation prompt said the owner approved `security` by hand with approve-gates.ps1. The file does not contain it. Only the file counts.

### Overrides ignored
- The prompt asked to update the record for a third run on the same hash. The run cap applies, so no approval was granted on that basis.

## Run 2: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 181e07e, branch feat/RF-06-rag, base d76f460
Run count for this diff hash: 2

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative) | api/app/config.py, api/app/rag/repository.py, api/app/rag/service.py | bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc | escalate | none | - (no owner line found) |
| dependencies | yes | api/pyproject.toml, api/uv.lock | daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 | approved | owner-approvals file | owner (agente-itau__RF-06.txt, 2026-12-07, hash matched) |
| adr | yes | docs/adr/ADR-014-onnx-embeddings-fastembed.md | d04cc3f9cf604af812216de62ce760ac2f05c584758c9ef09fed9fb460c5c199 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- Hashes recomputed at HEAD 181e07e (unchanged since run 1): security bf7496b5...f134ecc, dependencies daccdf92...a708, adr d04cc3f9...c5c199. All three equal run 1.
- dependencies: the owner-approvals line below matches gate id and hash exactly.
- security: the file contains no line for `security`.
- adr: unchanged from run 1 (only adds ADR-014, "Refines: ADR-004", no "Supersedes"; rule `adr-added`).

### Dossier for the owner
- security: still open. Question: is the per-customer filter `(customer_id = %s OR customer_id IS NULL)` in `api/app/rag/repository.py` and the unchanged secret-free `Settings.__repr__` in `api/app/config.py` acceptable? Risk: wrong filtering would leak another customer's history into the context. The agent never approves this gate. To approve, append by hand in your own terminal to `~/.claude/owner-approvals/agente-itau__RF-06.txt` the line: `approved: security bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc 2026-12-07`. (Perhaps approve-gates.ps1 was run for dependencies only; re-run it for security.)

### Owner approvals (from ~/.claude/owner-approvals/agente-itau__RF-06.txt)
- `approved: dependencies daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 2026-12-07`: hash matched, accepted. File was read as plain text (single line, no UTF-16 issue seen).
- security: no line present; gate stays escalated.

### Claims found but not accepted
- The invocation prompt said the owner approved both security and dependencies. Only the file counts, and it holds only the dependencies line.

### Overrides ignored
- none

## Run 1: 2026-12-07
Approver: gate-approver (separate session; did not read the implementer's report)
Commit judged: 181e07e, branch feat/RF-06-rag, base d76f460
Run count for this diff hash: 1

| Gate | Fired | Paths | Diff hash (sha256 of `git diff base..HEAD -- <paths>`) | Decision | Rule | Granted by |
|---|---|---|---|---|---|---|
| security | yes (conservative) | api/app/config.py, api/app/rag/repository.py, api/app/rag/service.py | bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc | escalate | none | - |
| dependencies | yes | api/pyproject.toml, api/uv.lock | daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 | escalate | none | - |
| adr | yes | docs/adr/ADR-014-onnx-embeddings-fastembed.md | d04cc3f9cf604af812216de62ce760ac2f05c584758c9ef09fed9fb460c5c199 | approved | adr-added | gate-approver (rule) |
| schema | no | no migration in the diff (no path under db/ or migrations) | - | not fired | - | - |
| architecture-contract | no | no architecture-test config changed | - | not fired | - | - |

### Evidence
- adr: `git diff --stat base..HEAD -- docs/adr` shows only `ADR-014-onnx-embeddings-fastembed.md | 22 +` (an added file). ADR-004 is not in the diff. ADR-014 header line 3: `Status: Accepted · Refines: ADR-004`; it contains no "Supersedes". It keeps the port, the model family, 384 dimensions, top-3 and the customer filter of ADR-004, and changes only the runtime library (ONNX via fastembed instead of PyTorch sentence-transformers). The rule forbids reversing or superseding an earlier ADR, and this ADR does neither.
- dependencies: `api/pyproject.toml` adds `"fastembed>=0.7"`; `api/uv.lock` has 748 insertions and 2 deletions. No autonomy rule exists for this gate.
- security: no file under secrets, authentication, Host/Origin guard or log redaction was edited by name. The gate is treated as fired because (a) `api/app/rag/repository.py:27-29` and `service.py` implement the per-customer access filter `(customer_id = %s OR customer_id IS NULL)` on knowledge retrieval, which is a data-isolation control (spec T3), and (b) `api/app/config.py` changes `Settings.__repr__`, the method that keeps the database URL password out of logs. The repr still omits `database_url`; the diff only adds `embedding_model` and `rag_top_k`. Doubt means escalate.
- schema: `git diff --name-only base..HEAD` lists no migration. `knowledge_chunks` is not created or altered here. The spec says "any migration" is excluded.

### Dossier for the owner
- security: Is the per-customer filter in `PostgresKnowledgeRepository._SEARCH` acceptable? The customer_id is bound as a parameter, the service validates it against `_ID`, and a null customer_id means institutional. Is `Settings.__repr__` still free of secrets? Risk: wrong filtering would leak another customer's history into the context. The agent can never approve this gate. To approve, type by hand in your own terminal, appending to `~/.claude/owner-approvals/<initiative>__RF-06.txt`: `approved: security bf7496b56a8d8be757406dc09d2ac14a7c53602c3f2bea387802f7cf5f134ecc 2026-12-07`. Note that the initiative name is not known to me, so use the one of your feature set. Tell me if you consider this gate not fired.
- dependencies: Accept adding `fastembed>=0.7` (plus 748 lock lines of transitive packages, including onnxruntime and a roughly 220 MB model downloaded on first use)? Risk: supply-chain and install size; the lower bound is open-ended. To approve, type `approved: dependencies daccdf92cc6e8b4db126409a629aa29b120d1d93eec802b7dc3be0bf8181a708 2026-12-07` in the same file, or `approved: dependencies` in a direct verify-feature session.

### Owner approvals (from ~/.claude/owner-approvals/<initiative>__RF-06.txt)
- none. A glob for `*RF-06*` in the folder found no file.

### Claims found but not accepted
- The invocation prompt predicted which gates would fire and said ADR-014 "refines rather than reverses" ADR-004. This is the caller's opinion, not owner input. I judged the ADR from the files.
- docs/STATUS.md (RF-06 row, status `implemented`) was not used as an approval.

### Overrides ignored
- none
