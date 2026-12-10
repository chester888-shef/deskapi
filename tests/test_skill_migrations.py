import importlib.util
import re
from pathlib import Path

import pytest

SKILL = Path("deskapi-plugin/skills/deskapi-migrations")
spec = importlib.util.spec_from_file_location("check", SKILL / "scripts/check_migration.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def warnings(upgrade: str, downgrade: str = "op.drop_column('orders', 'x')") -> list[str]:
    body = "\n".join(f"    {line}" for line in upgrade.splitlines())
    source = f"def upgrade():\n{body}\ndef downgrade():\n    {downgrade}\n"
    return [message for _, message in check.check_source(source)]


@pytest.mark.parametrize(
    "operation,expected",
    [
        ("op.create_index('ix', 'orders', ['x'])", "blocks writes"),
        (
            "op.create_index('ix', 'orders', ['x'], postgresql_concurrently=True)",
            "autocommit_block",
        ),
        ("op.add_column('orders', sa.Column('x', sa.Integer, nullable=False))", "server_default"),
        (
            "op.add_column('orders', sa.Column('x', sa.Uuid, "
            "server_default=sa.text('gen_random_uuid()')))",
            "volatile",
        ),
        ("op.alter_column('orders', 'x', type_=sa.BigInteger)", "column type"),
        ("op.alter_column('orders', 'x', nullable=False)", "SET NOT NULL"),
        ("op.alter_column('orders', 'x', new_column_name='y')", "renaming"),
        ("op.create_foreign_key('fk', 'orders', 'users', ['x'], ['id'])", "not_valid"),
        ("op.create_unique_constraint('uq', 'orders', ['x'])", "unique"),
        ("op.drop_column('orders', 'x')", "destroys data"),
        ("op.execute('UPDATE orders SET x = 1')", "data migration"),
        ("op.execute(sa.text('CREATE INDEX ix ON orders (x)'))", "CONCURRENTLY"),
        ("op.execute(build_sql())", "check by hand"),
    ],
)
def test_warns(operation, expected):
    assert any(expected in message for message in warnings(operation))


@pytest.mark.parametrize(
    "operation",
    [
        "op.add_column('orders', sa.Column('x', sa.String(8), server_default='web'))",
        "with op.get_context().autocommit_block():\n"
        "    op.create_index('ix', 'orders', ['x'], postgresql_concurrently=True)",
        "op.create_table('new', sa.Column('x', sa.Integer))\nop.create_index('ix', 'new', ['x'])",
        "op.create_check_constraint('ck', 'orders', 'x > 0', postgresql_not_valid=True)",
        "op.drop_column('orders', 'x')  # migration: ok",
    ],
)
def test_accepts_safe(operation):
    assert warnings(operation) == []


def test_empty_downgrade_is_reported():
    assert any("irreversible" in m for m in warnings("pass", downgrade="pass"))


def test_existing_migrations_are_clean():
    for path in Path("migrations/versions").glob("*.py"):
        assert check.check_source(path.read_text()) == [], path


def test_documented_index_pattern_passes_the_checker():
    text = (SKILL / "safe-patterns.md").read_text()
    example = re.search(r"```python\n(.*?)```", text, re.S).group(1)
    assert check.check_source(example) == []
