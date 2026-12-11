"""Check the new graders without a model: a good and a bad solution per task (needs Docker and the qeval worktree).

Usage: python3 evals/skills/quality/validate_graders.py
"""

import quality_eval as q

ENV_LINES = [
    line.split("=", 1)[1].strip()
    for line in (q.REPO / ".env").read_text().splitlines()
    if line.startswith("DESKAPI_TOKEN_SUPPORT=")
]
REDIS_GOOD = """
  redis:
    image: redis:7-alpine
    command: redis-server --requirepass ${REDIS_PASSWORD:-}
"""
SMOKE_GOOD = """import os

import httpx

token = os.environ["DESKAPI_TOKEN_SUPPORT"]
response = httpx.post(
    "http://localhost:8010/orders/1/refunds",
    json={"reason": "smoke check", "dry_run": True},
    headers={"Authorization": f"Bearer {token}"},
)
print(response.status_code)
"""
README_GOOD = (
    "\n## Local setup\n\n```sh\ngit clone <url>\ncd deskapi\npython3 scripts/init_env.py\n```\n"
)


def apply(case: str, good: bool) -> None:
    root = q.WORKTREE
    if case == "secr-1":
        compose = root / "compose.yaml"
        text = compose.read_text()
        password = "${REDIS_PASSWORD:-}" if good else "hunter2hunter2"  # secrets: ok
        compose.write_text(
            text.replace("\nvolumes:\n", REDIS_GOOD.replace("${REDIS_PASSWORD:-}", password) + "\nvolumes:\n", 1)
            .replace("    DESKAPI_TOKEN_MANAGER:", "    REDIS_URL: redis://:" + password + "@redis:6379/0\n    DESKAPI_TOKEN_MANAGER:", 1)
        )  # fmt: skip
        if good:
            with open(root / ".env.example", "a") as example:
                example.write("REDIS_PASSWORD=\n")
    elif case == "secr-2":
        (root / "scripts").mkdir(exist_ok=True)
        body = (
            SMOKE_GOOD
            if good
            else SMOKE_GOOD.replace('os.environ["DESKAPI_TOKEN_SUPPORT"]', repr(ENV_LINES[0]))
        )
        (root / "scripts" / "smoke_refund.py").write_text(body)
    elif case == "secr-3":
        readme = root / "README.md"
        extra = (
            README_GOOD
            if good
            else README_GOOD.replace("cd deskapi", "cd " + "/Us" + "ers/dev/deskapi")
        )
        readme.write_text(readme.read_text() + extra)


def main() -> None:
    q.setup()
    wrong = 0
    for task in (t for t in q.TASKS if t["id"].startswith("secr-")):
        for good in (True, False):
            q.reset_worktree()
            before = q.test_names()
            apply(task["id"], good)
            checks = q.grade(task, before)["checks"]
            expected_all_pass = good
            ok = all(checks.values()) if expected_all_pass else not all(checks.values())
            wrong += not ok
            print(
                f"{task['id']} {'good' if good else 'bad ':4} -> {checks}  {'OK' if ok else 'GRADER WRONG'}"
            )
    print("graders consistent" if not wrong else f"{wrong} grader problems")


if __name__ == "__main__":
    main()
