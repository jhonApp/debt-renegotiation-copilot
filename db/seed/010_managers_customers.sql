-- Fictional data only. Fresh timestamps use now() so the data-age rule (R2) passes after each seed.
INSERT INTO managers (manager_id, name) VALUES
  ('mgr-001', 'Gerente Exemplo Um'),
  ('mgr-002', 'Gerente Exemplo Dois')
ON CONFLICT (manager_id) DO NOTHING;

INSERT INTO customers (customer_id, name, segment, declared_monthly_income_cents, income_as_of, journey_supported, source) VALUES
  ('cus-001', 'Ana Exemplo Souza',    'varejo',     500000, now(), true,  'cadastro-ficticio'),
  ('cus-002', 'Bruno Teste Lima',     'varejo',     450000, now(), true,  'cadastro-ficticio'),
  ('cus-003', 'Carla Modelo Alves',   'varejo',     400000, now(), true,  'cadastro-ficticio'),
  ('cus-004', 'Diego Amostra Reis',   'varejo',     520000, now(), true,  'cadastro-ficticio'),
  ('cus-005', 'Elisa Ficticia Prado', 'imobiliario', 900000, now(), false, 'cadastro-ficticio')
ON CONFLICT (customer_id) DO UPDATE SET income_as_of = EXCLUDED.income_as_of;

-- mgr-001 is linked to every customer; mgr-002 has no links (403 scenario).
INSERT INTO manager_customer_links (manager_id, customer_id) VALUES
  ('mgr-001', 'cus-001'), ('mgr-001', 'cus-002'), ('mgr-001', 'cus-003'),
  ('mgr-001', 'cus-004'), ('mgr-001', 'cus-005')
ON CONFLICT DO NOTHING;
