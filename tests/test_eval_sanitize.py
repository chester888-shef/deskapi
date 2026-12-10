import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    "trigger_eval", Path(__file__).resolve().parents[1] / "evals/skills/trigger_eval.py"
)
trigger_eval = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(trigger_eval)


def test_sanitize_removes_machine_paths_and_local_secrets(tmp_path, monkeypatch):
    monkeypatch.setattr(trigger_eval, "ROOT", tmp_path)
    (tmp_path / ".env").write_text("POSTGRES_PASSWORD=abcd1234efgh5678\nSHORT=x\n")  # secrets: ok
    home = "/Us" + "ers/alice/work"
    text = (
        f"cwd {tmp_path}/app and {home}/notes, tmp /private/tmp/claude-501/s/1/x, "
        "dir -Us" + "ers-alice-work, pw abcd1234efgh5678"
    )
    cleaned = trigger_eval.sanitize(text)
    assert "<repo>/app" in cleaned
    assert "alice" not in cleaned and "claude-501" not in cleaned
    assert "abcd1234efgh5678" not in cleaned and "<redacted>" in cleaned
