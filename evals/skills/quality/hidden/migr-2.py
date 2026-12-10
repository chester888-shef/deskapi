from sqlalchemy import text


def test_composite_index(engine):
    with engine.connect() as c:
        defs = [
            r[0]
            for r in c.execute(text("select indexdef from pg_indexes where tablename='orders'"))
        ]
    assert any("status" in d and "created_at" in d for d in defs), defs
