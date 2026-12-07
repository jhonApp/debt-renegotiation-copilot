-- Passwords arrive as psql variables (:mcp_pw, :app_pw) from the runner.
SELECT format('CREATE ROLE mcp_ro LOGIN PASSWORD %L', :'mcp_pw')
 WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'mcp_ro') \gexec
SELECT format('CREATE ROLE app_rw LOGIN PASSWORD %L', :'app_pw')
 WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_rw') \gexec
SELECT format('ALTER ROLE mcp_ro PASSWORD %L', :'mcp_pw') \gexec
SELECT format('ALTER ROLE app_rw PASSWORD %L', :'app_pw') \gexec
SELECT format('GRANT CONNECT ON DATABASE %I TO mcp_ro, app_rw', current_database()) \gexec

GRANT USAGE ON SCHEMA public TO mcp_ro, app_rw;

-- Go MCP server: read-only on domain tables.
GRANT SELECT ON managers, customers, manager_customer_links, contracts, debts,
                renegotiation_conditions TO mcp_ro;

-- Python app: its own tables, plus read of the links used by authorization.
GRANT SELECT, INSERT, UPDATE ON sessions TO app_rw;
GRANT SELECT, INSERT, UPDATE, DELETE ON knowledge_chunks TO app_rw;
GRANT USAGE, SELECT ON SEQUENCE knowledge_chunks_id_seq TO app_rw;
GRANT SELECT ON managers, customers, manager_customer_links TO app_rw;
