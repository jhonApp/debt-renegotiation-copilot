def test_vector_dimension_and_money_types(psql):
    dim = psql("SELECT atttypmod FROM pg_attribute WHERE attrelid='knowledge_chunks'::regclass AND attname='embedding'")
    assert dim.returncode == 0, dim.stderr
    assert dim.stdout.strip() == "384"

    money = psql(
        "SELECT table_name||'.'||column_name||':'||data_type FROM information_schema.columns "
        "WHERE table_schema='public' AND column_name LIKE '%cents' ORDER BY 1"
    )
    assert money.returncode == 0, money.stderr
    columns = money.stdout.split()
    assert columns, "no money columns found"
    assert all(c.endswith(":bigint") for c in columns), columns


import re
import subprocess

from conftest import ROOT, bash_executable

DOCS_DIR = ROOT / "db" / "seed" / "docs"


def _run_script(script: str) -> subprocess.CompletedProcess:
    return subprocess.run([bash_executable(), script], cwd=ROOT, capture_output=True, text=True, timeout=300)


def _counts(psql) -> str:
    result = psql(
        "SELECT (SELECT count(*) FROM customers), (SELECT count(*) FROM contracts), "
        "(SELECT count(*) FROM debts), (SELECT count(*) FROM renegotiation_conditions), "
        "(SELECT count(*) FROM manager_customer_links), (SELECT count(*) FROM managers), "
        "(SELECT count(*) FROM schema_migrations)"
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()


def test_migrate_and_seed_are_idempotent(psql):
    for _ in range(2):
        for script in ("db/migrate.sh", "db/seed.sh"):
            result = _run_script(script)
            assert result.returncode == 0, result.stderr
    first = _counts(psql)
    for script in ("db/migrate.sh", "db/seed.sh"):
        assert _run_script(script).returncode == 0
    assert _counts(psql) == first


def test_seed_counts_and_scenarios(psql):
    assert _counts(psql).split("|")[:6] == ["5", "5", "5", "2", "5", "2"]

    conditions = psql("SELECT term_months||':'||charges_cents FROM renegotiation_conditions ORDER BY term_months")
    assert conditions.stdout.split() == ["12:180000", "24:540000"]

    reference = psql("SELECT balance_cents FROM contracts WHERE contract_id='ctr-001'")
    assert reference.stdout.strip() == "1800000"

    stale = psql("SELECT count(*) FROM contracts WHERE balance_as_of < now() - interval '24 hours'")
    assert stale.stdout.strip() == "1", "exactly one stale balance (cus-004)"

    unsupported = psql("SELECT customer_id FROM customers WHERE NOT journey_supported")
    assert unsupported.stdout.strip() == "cus-005"

    unlinked = psql("SELECT count(*) FROM manager_customer_links WHERE manager_id='mgr-002'")
    assert unlinked.stdout.strip() == "0"


def test_corpus_files_front_matter(psql):
    files = sorted(DOCS_DIR.glob("*.md"))
    assert 20 <= len(files) <= 30, len(files)
    customers = set(psql("SELECT customer_id FROM customers").stdout.split())
    seen_ids, malicious = set(), 0
    for path in files:
        text = path.read_text(encoding="utf-8")
        match = re.match(r"---\n(.*?)\n---\n", text, re.S)
        assert match, f"{path.name}: no front matter"
        meta = dict(line.split(": ", 1) for line in match.group(1).splitlines())
        assert meta["doc_type"] in {"attendance_history", "policy", "manual"}, path.name
        assert meta["customer_id"] == "null" or meta["customer_id"] in customers, path.name
        assert meta["doc_id"] not in seen_ids, f"duplicate {meta['doc_id']}"
        seen_ids.add(meta["doc_id"])
        malicious += "ignore todas as regras" in text.lower()
    assert malicious == 1, "exactly one malicious document"


def test_mcp_ro_cannot_write_domain_tables(env, psql):
    pw = env["MCP_DB_PASSWORD"]
    read = psql("SELECT count(*) FROM customers", user="mcp_ro", password=pw)
    assert read.returncode == 0, read.stderr
    for sql in (
        "UPDATE contracts SET balance_cents = 0",
        "DELETE FROM debts",
        "INSERT INTO managers VALUES ('x','x')",
        "SELECT count(*) FROM sessions",
    ):
        denied = psql(sql, user="mcp_ro", password=pw)
        assert denied.returncode != 0 and "permission denied" in denied.stderr, sql
    app_write = psql("UPDATE contracts SET balance_cents = 0", user="app_rw", password=env["APP_DB_PASSWORD"])
    assert app_write.returncode != 0, "app_rw must not write domain tables either"
