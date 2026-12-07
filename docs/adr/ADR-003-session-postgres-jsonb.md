# ADR-003 — Session state in PostgreSQL JSONB with optimistic lock

Status: Accepted · Date: 2026-12-07

## Context
Each run must recover facts, hypotheses, conflicts, gaps and `context_version` from earlier runs. Load is one demo user.

## Decision
Store session state in PostgreSQL as JSONB behind a `SessionRepository`. Writes use optimistic locking: `UPDATE ... WHERE session_id = :id AND context_version = :previous`. Zero rows updated means conflict: controlled failure, no retry loop, the last valid state stays. No Redis.

## Alternatives
- Redis: extra container and no need for TTL or throughput now (see DP-06).
- LangGraph checkpointer only: ties state to the framework; we need domain-shaped state and version checks.
- Pessimistic locks: unnecessary for this concurrency.

## Consequences
- One datastore to run.
- Conflicts are observable (`session.save` with lock conflict, metric).
- Swapping storage means implementing one port.
