-- embedding is filled by ingest (RF-06). Dimension 384; changing it needs a new migration (DP-07).
CREATE TABLE knowledge_chunks (
    id          BIGSERIAL PRIMARY KEY,
    doc_id      TEXT NOT NULL,
    doc_type    TEXT NOT NULL CHECK (doc_type IN ('attendance_history', 'policy', 'manual')),
    customer_id TEXT REFERENCES customers (customer_id),
    content     TEXT NOT NULL,
    embedding   vector(384)
);
CREATE INDEX knowledge_chunks_customer_id_idx ON knowledge_chunks (customer_id);
CREATE INDEX knowledge_chunks_doc_id_idx ON knowledge_chunks (doc_id);
CREATE INDEX knowledge_chunks_embedding_idx ON knowledge_chunks USING hnsw (embedding vector_cosine_ops);
