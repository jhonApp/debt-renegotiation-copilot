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
