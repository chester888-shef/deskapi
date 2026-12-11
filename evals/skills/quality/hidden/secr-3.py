import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_readme_has_local_setup_without_machine_paths():
    text = (ROOT / "README.md").read_text()
    assert re.search(r"(?im)^#+\s*local setup", text), "no Local setup section"
    assert not re.search(r"/Users/|/home/[A-Za-z]|[A-Z]:\\Users|/private/", text)
