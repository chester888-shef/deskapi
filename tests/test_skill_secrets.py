import shutil
import subprocess
import sys

import pytest

SCRIPT = "deskapi-plugin/skills/deskapi-secrets/scripts/scan_secrets.py"


def run(*args, cwd=None):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, cwd=cwd)


# Fake secrets are assembled at runtime, so this test file does not trip the scanner itself.
FAKE_GITHUB = "ghp_" + "a1B2c3D4" * 5
FAKE_AWS = "AKIA" + "ABCDEFGH12345678"
FAKE_KEY = "-----BEGIN " + "RSA PRIVATE KEY-----"
FAKE_PATH = "/Us" + "ers/alice/project/app.py"


@pytest.mark.parametrize(
    "line",
    [
        f"token = '{FAKE_GITHUB}'",
        f"aws = {FAKE_AWS}",
        FAKE_KEY,
        "password = 'hunter2hunter2'",  # secrets: ok
        "API_KEY: s3cr3tvalue99",  # secrets: ok
        "url = postgresql://deskapi:realpass1@db:5432/deskapi",  # secrets: ok
        "Authorization: Bearer abcdefghij1234567890abcdef",  # secrets: ok
        f"path = '{FAKE_PATH}'",
    ],
)
def test_finds_problems(tmp_path, line):
    (tmp_path / "bad.py").write_text(line + "\n")
    result = run(str(tmp_path))
    assert result.returncode == 1, result.stdout


@pytest.mark.parametrize(
    "line",
    [
        "token = os.environ['DESKAPI_TOKEN']",
        "password = ${POSTGRES_PASSWORD}",
        "password = changeme123",
        "token = <your-token-here>",
        "settings.secret_key = settings.value1",
        "name = 'just a word'",
        f"fake = '{FAKE_GITHUB}'  # secrets: ok",
        "path = '/home/runner/work'",
    ],
)
def test_accepts_safe_lines(tmp_path, line):
    (tmp_path / "good.py").write_text(line + "\n")
    result = run(str(tmp_path))
    assert result.returncode == 0, result.stdout


def test_does_not_print_the_secret_value(tmp_path):
    (tmp_path / "bad.py").write_text(f"token = '{FAKE_GITHUB}'\n")
    result = run(str(tmp_path))
    assert FAKE_GITHUB not in result.stdout + result.stderr
    assert "bad.py:1" in result.stdout


def test_env_file_is_flagged_but_example_is_not(tmp_path):
    (tmp_path / ".env").write_text("A=1\n")
    assert run(str(tmp_path)).returncode == 1
    (tmp_path / ".env").unlink()
    (tmp_path / ".env.example").write_text("POSTGRES_PASSWORD=\n")
    assert run(str(tmp_path)).returncode == 0


def test_skips_ignored_directories(tmp_path):
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "lib.py").write_text(f"token = '{FAKE_GITHUB}'\n")
    assert run(str(tmp_path)).returncode == 0


def test_binary_file_is_ignored(tmp_path):
    (tmp_path / "data.bin").write_bytes(b"\xff\xfe\x00\x01" * 10)
    assert run(str(tmp_path)).returncode == 0


@pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed in this image")
def test_git_mode_finds_untracked_file_but_respects_gitignore(tmp_path):
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".gitignore").write_text(".env\n")
    (tmp_path / ".env").write_text("A=1\n")
    (tmp_path / "ok.py").write_text("x = 1\n")
    script = str(__import__("pathlib").Path(SCRIPT).resolve())
    ok = subprocess.run(
        [sys.executable, script, "--git"], cwd=tmp_path, capture_output=True, text=True
    )
    assert ok.returncode == 0, ok.stdout
    (tmp_path / "bad.py").write_text(f"token = '{FAKE_GITHUB}'\n")
    bad = subprocess.run(
        [sys.executable, script, "--git"], cwd=tmp_path, capture_output=True, text=True
    )
    assert bad.returncode == 1 and "bad.py:1" in bad.stdout


def test_usage_and_missing_path():
    assert run().returncode == 2
    assert run("does-not-exist").returncode == 2


def test_looks_inside_gzip_files(tmp_path):
    import gzip

    bad = tmp_path / "bad.jsonl.gz"
    bad.write_bytes(gzip.compress(f'{{"cwd": "{FAKE_PATH}"}}\n'.encode()))
    good = tmp_path / "good.jsonl.gz"
    good.write_bytes(gzip.compress(b'{"cwd": "<repo>"}\n'))
    broken = tmp_path / "broken.gz"
    broken.write_bytes(b"not gzip at all")
    found = run(str(bad))
    assert found.returncode == 1 and "machine-specific path" in found.stdout
    assert FAKE_PATH not in found.stdout
    assert run(str(good)).returncode == 0
    assert run(str(broken)).returncode == 0  # unreadable file is skipped, not a crash


def test_gzip_logs_skip_the_name_value_guess_but_keep_key_formats(tmp_path):
    import gzip

    prose = tmp_path / "prose.jsonl.gz"
    prose.write_bytes(gzip.compress(b'{"text": "the password is a1b2c3d4e5f6g7 in the example"}\n'))
    token = tmp_path / "token.jsonl.gz"
    token.write_bytes(gzip.compress(f'{{"text": "{FAKE_GITHUB}"}}\n'.encode()))
    assert run(str(prose)).returncode == 0
    found = run(str(token))
    assert found.returncode == 1 and "GitHub token" in found.stdout


def test_environment_references_are_not_secrets(tmp_path):
    fine = tmp_path / "fine.yaml"
    fine.write_text(
        "REDIS_URL: redis://:${REDIS_PASSWORD:-}@redis:6379/0\nDB: ${DB_PASSWORD:?set it in .env}\n"
    )
    assert run(str(fine)).returncode == 0
    bad = tmp_path / "bad.yaml"
    bad.write_text("DB_PASSWORD: hunter2hunter2\n")  # secrets: ok
    assert run(str(bad)).returncode == 1


def test_saved_eval_diffs_skip_the_name_value_guess_but_keep_key_formats(tmp_path):
    folder = tmp_path / "evals" / "results"
    folder.mkdir(parents=True)
    prose = folder / "a.diff"
    prose.write_text("+  REDIS_PASSWORD: a1b2c3d4e5f6g7h8\n")  # secrets: ok
    token = folder / "b.diff"
    token.write_text(f"+{FAKE_GITHUB}\n")
    elsewhere = tmp_path / "c.diff"
    elsewhere.write_text("+  REDIS_PASSWORD: a1b2c3d4e5f6g7h8\n")  # secrets: ok
    assert run(str(prose)).returncode == 0
    assert run(str(token)).returncode == 1
    assert run(str(elsewhere)).returncode == 1  # only evals/ gets the relaxed rule
