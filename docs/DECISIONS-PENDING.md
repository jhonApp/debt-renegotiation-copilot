# Pending decisions

Status: Draft · Date: 2026-12-07

These are not resolved by the implementation. Current behaviour is the default until the owner decides. Resolving one produces an ADR.

| ID | Decision | Current behaviour | Condition to revisit |
|---|---|---|---|
| DP-01 | Monthly capacity as a criterion to exclude scenarios (business decision) | Only a comparative indicator: `fits_capacity`. No scenario is excluded | Business owner defines policy |
| DP-02 | Validity policy of session data (when a fact becomes stale) | Only the MCP balance age limit (configurable) applies; session facts do not expire | Observed stale-fact incidents |
| DP-03 | Automatic refresh for `REFRESH_SYSTEM` in the same run | Preserved and passed on; the next run re-queries | Demo feedback / latency budget |
| DP-04 | Evolve to hybrid search | Pure vector search, top-3 | Measured Recall@K below an agreed target ([evaluation](evaluation.md)) |
| DP-05 | Question Phraser with LLM | Static template questions ([ADR-005](adr/ADR-005-template-questions.md)) | Templates proven insufficient |
| DP-06 | Redis for session state | PostgreSQL JSONB ([ADR-003](adr/ADR-003-session-postgres-jsonb.md)) | Load or TTL need |
| DP-07 | Definitive embedding model | A multilingual sentence-transformers model, dimension configurable | Recall@K comparison on the eval dataset |
| DP-08 | Embeddings and free-text facts in the conversational memory (RF-17) | Typed table `customer_memories`, three typed keys, no embeddings ([ADR-020](adr/ADR-020-conversational-memory-typed-table.md)) | A request to remember free-text facts, or measured misses of the typed recall |
