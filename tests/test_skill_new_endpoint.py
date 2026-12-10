import ast
import importlib.util
from pathlib import Path

import pytest

SKILL = Path("deskapi-plugin/skills/deskapi-new-endpoint")
spec = importlib.util.spec_from_file_location("check_auth", SKILL / "scripts/check_auth.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


@pytest.mark.parametrize(
    "decorator,signature,expected",
    [
        ('@router.get("/x")', "session: DbSession", "no role check"),
        ('@router.post("/x")', "user: AnyRole", "open to analyst"),
        ('@app.delete("/x")', "", "no role check"),
        ('@router.get("/x")', "user: AnyRole", None),
        ('@router.post("/x")', "user: Staff", None),
        ('@router.patch("/x")', "user: Manager", None),
        ('@app.get("/health")', "", None),
    ],
)
def test_route_rules(decorator, signature, expected):
    problems = check.check_source(f"{decorator}\ndef f({signature}):\n    pass\n")
    if expected is None:
        assert problems == []
    else:
        assert expected in problems[0][1]


def test_project_routes_are_protected():
    for path in Path("app").rglob("*.py"):
        assert check.check_source(path.read_text()) == [], path


def test_templates_are_valid_python_and_protected():
    for template in (SKILL / "templates").glob("*.tmpl"):
        code = template.read_text().replace("__resource__", "things").replace("__Model__", "Thing")
        ast.parse(code)
        assert check.check_source(code) == [], template
