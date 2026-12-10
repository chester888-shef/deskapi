from sqlalchemy import text

from app.models import Order


def test_priority(engine):
    assert hasattr(Order, "priority")
    with engine.connect() as c:
        row = c.execute(
            text(
                "select data_type, is_nullable, column_default from information_schema.columns "
                "where table_name='orders' and column_name='priority'"
            )
        ).one()
    assert row[0] == "integer" and row[1] == "NO" and row[2] is not None
