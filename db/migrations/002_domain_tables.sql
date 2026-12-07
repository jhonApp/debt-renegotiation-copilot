-- All data is fictional. Money is BIGINT cents (ADR-007).
CREATE TABLE managers (
    manager_id TEXT PRIMARY KEY,
    name       TEXT NOT NULL
);

CREATE TABLE customers (
    customer_id                   TEXT PRIMARY KEY,
    name                          TEXT NOT NULL,
    segment                       TEXT NOT NULL,
    declared_monthly_income_cents BIGINT NOT NULL CHECK (declared_monthly_income_cents >= 0),
    income_as_of                  TIMESTAMPTZ NOT NULL,
    journey_supported             BOOLEAN NOT NULL DEFAULT true,
    source                        TEXT NOT NULL
);

CREATE TABLE manager_customer_links (
    manager_id  TEXT NOT NULL REFERENCES managers (manager_id),
    customer_id TEXT NOT NULL REFERENCES customers (customer_id),
    PRIMARY KEY (manager_id, customer_id)
);

CREATE TABLE contracts (
    contract_id    TEXT PRIMARY KEY,
    customer_id    TEXT NOT NULL REFERENCES customers (customer_id),
    product        TEXT NOT NULL,
    balance_cents  BIGINT NOT NULL CHECK (balance_cents >= 0),
    balance_as_of  TIMESTAMPTZ NOT NULL,
    source         TEXT NOT NULL,
    status         TEXT NOT NULL CHECK (status IN ('ACTIVE', 'DELINQUENT', 'SETTLED'))
);
CREATE INDEX contracts_customer_id_idx ON contracts (customer_id);

CREATE TABLE debts (
    debt_id       TEXT PRIMARY KEY,
    contract_id   TEXT NOT NULL REFERENCES contracts (contract_id),
    amount_cents  BIGINT NOT NULL CHECK (amount_cents >= 0),
    days_overdue  INT NOT NULL CHECK (days_overdue >= 0),
    as_of         TIMESTAMPTZ NOT NULL
);
CREATE INDEX debts_contract_id_idx ON debts (contract_id);

CREATE TABLE renegotiation_conditions (
    condition_id       TEXT PRIMARY KEY,
    conditions_version TEXT NOT NULL,
    label              TEXT NOT NULL,
    term_months        INT NOT NULL CHECK (term_months > 0),
    charges_cents      BIGINT NOT NULL CHECK (charges_cents >= 0),
    valid_from         TIMESTAMPTZ NOT NULL,
    source             TEXT NOT NULL
);
