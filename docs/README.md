# Documentation index

Status: Draft · Date: 2026-12-07

Decision Intelligence POC for bank managers renegotiating individual debts. Fictional data only. The system never contracts, approves credit or moves money.

## Documents

| Document | Purpose | Neighbours |
|---|---|---|
| [PRD.md](PRD.md) | What and why, RF-01..RF-12, waves, out of scope, demo success criteria | → HLD, DECISIONS-PENDING |
| [HLD.md](HLD.md) | Macro architecture, C4 diagrams, boundaries, data flow | ↔ PRD, ADR, security, observability |
| [adr/](adr/) | One decision per file (ADR-001..011) | ← HLD, guidelines |
| [guidelines.md](guidelines.md) | How we write code (Python, Go, TypeScript) | ← ADR-009, ADR-010 |
| [security.md](security.md) | Threats, controls, covering tests | ← ADR-006, ADR-008 |
| [observability.md](observability.md) | Events, correlation, metrics, privacy | ← ADR-011 |
| [evaluation.md](evaluation.md) | Evals and functional verification | ← PRD (RF-12), ADR-010 |
| [DECISIONS-PENDING.md](DECISIONS-PENDING.md) | Business/tech decisions we must not resolve alone | ← PRD, HLD |
| `features/RF-NN-*/spec.md`, `plan.md` | Per-feature spec and plan, written in Phase 3, one feature at a time | ← PRD |

## Which document to write?

| I need to... | Write |
|---|---|
| Say what we build and why, or add a requirement | PRD (add an RF-NN) |
| Change structure, boundaries or data flow | HLD (and an ADR if it is a decision) |
| Choose between alternatives with lasting consequences | New ADR |
| Reverse an accepted decision | New ADR with "Supersedes ADR-NNN"; mark the old one "Superseded by" |
| Define how one feature works | `features/RF-NN-*/spec.md` + `plan.md` |
| Add a code convention | guidelines |
| Add a threat or control | security |
| Add an event, metric or SLI | observability |
| Add an eval metric or dataset rule | evaluation |
| Record a question the business must answer | DECISIONS-PENDING |

## Definition of done (per feature)

1. Every acceptance criterion in the spec is met and traceable to a test or a recorded manual step.
2. Unit tests of the touched area pass; `make check` is green (lint, types, tests).
3. Criteria about DOM, navigation or forms have an E2E test.
4. A hand-off to another feature has a test proving the data reaches the consumer.
5. Observability events from [observability.md](observability.md) exist for the new steps, and no event carries content keys.
6. No file over 400 lines; layering rule of ADR-009 respected.
7. Affected docs (HLD, security, observability) are updated in the same change.
8. Test results are reported as they are, including failures and tests not run.

## Coexistence rules

- Each fact lives in one document; others link to it.
- Stable IDs: `RF-NN` (feature), `ADR-NNN` (decision), `R1..R5` (readiness rules). IDs are never reused.
- Every document has `Status: Draft | Review | Approved` and a date; bump the date on change.
- An Accepted ADR is never edited (except its status line); a new ADR supersedes it.
- HLD describes the system as it is today (living document). The PRD describes what is wanted.
- Pending decisions go to DECISIONS-PENDING, not into code or silently into docs.
