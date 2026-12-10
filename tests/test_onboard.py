import importlib.util
import json
import subprocess
from pathlib import Path

SPEC = importlib.util.spec_from_file_location("onboard", Path("scripts/onboard.py"))
onboard = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(onboard)
HERE = str(onboard.ROOT.resolve())


def fake_listing(monkeypatch, entries):
    result = subprocess.CompletedProcess([], 0, stdout=json.dumps(entries), stderr="")
    monkeypatch.setattr(onboard, "run", lambda command: result)


def entry(**fields):
    return {"id": "deskapi-toolkit@deskapi", "enabled": True, "projectPath": HERE, **fields}


def test_plugin_enabled_for_this_folder_is_recognised(monkeypatch):
    fake_listing(monkeypatch, [entry()])
    assert onboard.plugin_enabled_here()


def test_the_same_plugin_in_another_project_does_not_count(monkeypatch):
    fake_listing(monkeypatch, [entry(projectPath="/somewhere/else")])
    assert not onboard.plugin_enabled_here()


def test_a_disabled_plugin_does_not_count(monkeypatch):
    fake_listing(monkeypatch, [entry(enabled=False)])
    assert not onboard.plugin_enabled_here()


def test_unreadable_listing_means_not_installed(monkeypatch):
    result = subprocess.CompletedProcess([], 0, stdout="not json", stderr="")
    monkeypatch.setattr(onboard, "run", lambda command: result)
    assert not onboard.plugin_enabled_here()
