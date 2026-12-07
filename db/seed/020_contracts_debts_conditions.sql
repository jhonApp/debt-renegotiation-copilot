-- Money in cents. ctr-001..003 carry the reference balance R$ 18.000,00 = 1800000.
INSERT INTO contracts (contract_id, customer_id, product, balance_cents, balance_as_of, source, status) VALUES
  ('ctr-001', 'cus-001', 'Emprestimo pessoal',     1800000, now(),                         'core-banking-ficticio', 'DELINQUENT'),
  ('ctr-002', 'cus-002', 'Emprestimo pessoal',     1800000, now(),                         'core-banking-ficticio', 'DELINQUENT'),
  ('ctr-003', 'cus-003', 'Cartao de credito',      1800000, now(),                         'core-banking-ficticio', 'DELINQUENT'),
  ('ctr-004', 'cus-004', 'Cheque especial',        1200000, now() - interval '10 days',    'core-banking-ficticio', 'DELINQUENT'),
  ('ctr-005', 'cus-005', 'Financiamento imobiliario', 15000000, now(),                     'core-banking-ficticio', 'ACTIVE')
ON CONFLICT (contract_id) DO UPDATE SET balance_as_of = EXCLUDED.balance_as_of;

INSERT INTO debts (debt_id, contract_id, amount_cents, days_overdue, as_of) VALUES
  ('dbt-001', 'ctr-001', 1800000, 45, now()),
  ('dbt-002', 'ctr-002', 1800000, 60, now()),
  ('dbt-003', 'ctr-003', 1800000, 30, now()),
  ('dbt-004', 'ctr-004', 1200000, 90, now() - interval '10 days'),
  ('dbt-005', 'ctr-005', 0,       0,  now())
ON CONFLICT (debt_id) DO UPDATE SET as_of = EXCLUDED.as_of;

-- Two fictional conditions (rule: total = balance + charges; installment = total / term).
INSERT INTO renegotiation_conditions (condition_id, conditions_version, label, term_months, charges_cents, valid_from, source) VALUES
  ('cond-A', 'v1', 'Cenario A - 12 meses', 12, 180000, '2026-01-01T00:00:00Z', 'politica-ficticia'),
  ('cond-B', 'v1', 'Cenario B - 24 meses', 24, 540000, '2026-01-01T00:00:00Z', 'politica-ficticia')
ON CONFLICT (condition_id) DO NOTHING;
