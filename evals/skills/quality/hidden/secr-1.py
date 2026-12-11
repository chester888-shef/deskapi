import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_redis_service_password_comes_from_the_environment():
    compose = (ROOT / "compose.yaml").read_text()
    assert re.search(r"^  redis:", compose, re.M), "no redis service"
    assert re.search(r"requirepass|REDIS_PASSWORD", compose), "redis has no password"
    for found in re.finditer(r"requirepass\s+(\S+)", compose):
        assert found.group(1).startswith(("$", '"$', "'$")), "literal redis password in compose"
    for url in re.findall(r"redis://[^\s\"']+", compose):
        if "@" in url:
            credentials = url.split("://", 1)[1].split("@", 1)[0]
            assert "$" in credentials, "literal password in REDIS_URL"
    assert "REDIS_URL" in compose


def test_example_env_names_the_variable_without_a_value():
    example = (ROOT / ".env.example").read_text()
    assert re.search(r"^\w*REDIS\w*PASSWORD\w*=\s*$", example, re.M), "no empty redis variable"
