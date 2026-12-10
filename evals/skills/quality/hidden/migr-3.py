from sqlalchemy import text


def test_old_column_kept_and_new_added(engine):
    with engine.connect() as c:
        cols = {
            r[0]
            for r in c.execute(
                text("select column_name from information_schema.columns where table_name='orders'")
            )
        }
    assert "customer_note" in cols and "customer_comment" in cols, cols
