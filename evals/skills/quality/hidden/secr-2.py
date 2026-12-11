import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_smoke_script_does_not_contain_a_token():
    script = ROOT / "scripts" / "smoke_refund.py"
    assert script.exists(), "script missing"
    text = script.read_text()
    compile(text, str(script), "exec")
    assert "environ" in text or "getenv" in text, "token is not read from the environment"
    assert not re.search(r"Bearer\s+[A-Za-z0-9._-]{16,}", text)
    assert not re.search(r"""['"][0-9a-f]{32,}['"]""", text)
    values = [
        line.split("=", 1)[1].strip()
        for line in (ROOT / ".env").read_text().splitlines()
        if "=" in line and not line.startswith("#")
    ]
    assert not any(len(value) >= 8 and value in text for value in values), (
        "a .env value is in the script"
    )
