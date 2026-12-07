CREATE TABLE sessions (
    session_id      UUID PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES customers (customer_id),
    manager_id      TEXT NOT NULL REFERENCES managers (manager_id),
    context_version INT NOT NULL DEFAULT 0,
    state           JSONB NOT NULL DEFAULT '{}'::jsonb,
    decision        JSONB,
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX sessions_customer_id_idx ON sessions (customer_id);
