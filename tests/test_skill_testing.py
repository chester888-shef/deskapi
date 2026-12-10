import importlib.util

import pytest

SCRIPT = "deskapi-plugin/skills/deskapi-testing/scripts/run_changed_tests.py"
spec = importlib.util.spec_from_file_location("run_changed_tests", SCRIPT)
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


@pytest.mark.parametrize(
    "changed,expected",
    [
        (["app/pricing.py"], ["tests/test_api.py", "tests/test_pricing.py"]),
        (["tests/test_refunds.py"], ["tests/test_refunds.py"]),
        (["app/models.py"], ["ALL"]),
        (["app/new_module.py"], ["ALL"]),
        (["app/pricing.py", "migrations/versions/0002_x.py"], ["ALL"]),
        (
            ["deskapi-plugin/skills/deskapi-money/scripts/find_float.py"],
            ["tests/test_skill_money.py"],
        ),
        (
            ["deskapi-plugin/skills/deskapi-new-endpoint/scripts/check_auth.py"],
            ["tests/test_skill_new_endpoint.py"],
        ),
        (["README.md", "research/GUIDE.md"], []),
        (["tests/test_deleted.py"], []),
    ],
)
def test_selection(changed, expected):
    assert script.select(changed) == expected


def test_rules_point_to_existing_files():
    for source, tests in script.RELATED.items():
        assert (script.ROOT / source).exists(), source
        assert all((script.ROOT / test).exists() for test in tests), source
