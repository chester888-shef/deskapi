import subprocess
import sys

import pytest

SCRIPT = "deskapi-plugin/skills/deskapi-money/scripts/find_float.py"


def run(*paths):
    return subprocess.run([sys.executable, SCRIPT, *paths], capture_output=True, text=True)


@pytest.mark.parametrize(
    "code",
    [
        "tax = 0.2",
        "def f(price: float): pass",
        "x = float('1')",
        "total = Column(Float)",
        "x = round(total_cents * 3)",
        "half = total_cents / 2",
    ],
)
def test_finds_money_problems(tmp_path, code):
    (tmp_path / "bad.py").write_text(code)
    result = run(str(tmp_path))
    assert result.returncode == 1, result.stdout


@pytest.mark.parametrize(
    "code",
    [
        "total_cents = 100 * 3",
        "half = total_cents // 2",
        "vat = Decimal(total_cents) * 20 / 120",
        "latitude = 50.45  # money: ok",
    ],
)
def test_accepts_correct_code(tmp_path, code):
    (tmp_path / "good.py").write_text(code)
    assert run(str(tmp_path)).returncode == 0


def test_project_code_is_clean():
    result = run("app")
    assert result.returncode == 0, result.stdout


def test_missing_path_is_an_error():
    assert run("no-such-dir").returncode == 2
