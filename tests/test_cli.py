"""The command, as a pipeline would call it."""

import io
import json

import pytest

from janus_risk.cli import main

CALM = {"tool": "kubernetes.restart_deployment", "namespace": "shop", "name": "cart", "replicas": 3, "ready": 3,
        "when": "2026-12-02T12:00:00+00:00"}  # fmt: skip


@pytest.fixture
def file(tmp_path):
    def write(change: dict) -> str:
        path = tmp_path / "change.json"
        path.write_text(json.dumps(change))
        return str(path)

    return write


def test_assess_prints_the_level_the_score_and_each_reason(file, capsys):
    assert main(["assess", file(CALM | {"replicas": 1, "ready": 1})]) == 0
    out = capsys.readouterr().out
    assert out.startswith("medium risk, 45 of 100\n")
    assert "+20  kubernetes.restart_deployment starts at 20" in out
    assert "+25  only one copy runs" in out


def test_assess_as_json_and_from_standard_input(monkeypatch, capsys):
    monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(CALM)))
    assert main(["assess", "-", "--json"]) == 0
    assert json.loads(capsys.readouterr().out) == {
        "level": "low",
        "score": 20,
        "reasons": [{"points": 20, "why": "kubernetes.restart_deployment starts at 20"}],
    }


@pytest.mark.parametrize(("fail_at", "change", "code"), [
    ("medium", {}, 0),
    ("medium", {"replicas": 1}, 2),
    ("high", {"replicas": 1}, 0),
    ("high", {"replicas": 1, "namespace": "prod"}, 2),
    ("medium", {"replicas": 1, "namespace": "prod"}, 2),
])  # fmt: skip
def test_fail_at_stops_a_pipeline_at_that_level_or_above(file, fail_at, change, code):
    assert main(["assess", file(CALM | change), "--fail-at", fail_at]) == code


def test_own_rules_are_used(file, tmp_path, capsys):
    rules = tmp_path / "rules.yaml"
    rules.write_text("tools: {kubernetes.restart_deployment: 70}")
    assert main(["assess", file(CALM), "--rules", str(rules)]) == 0
    assert capsys.readouterr().out.startswith("high risk, 70 of 100")


@pytest.mark.parametrize("text", ["not json", "[]", json.dumps(CALM | {"namespace": "Shop!"}), json.dumps({})])
def test_a_change_that_cannot_be_read_exits_1_and_scores_nothing(tmp_path, capsys, text):
    path = tmp_path / "change.json"
    path.write_text(text)
    assert main(["assess", str(path)]) == 1
    printed = capsys.readouterr()
    assert printed.out == "" and "not a change Janus can read" in printed.err


def test_a_missing_change_file_exits_1(tmp_path, capsys):
    assert main(["assess", str(tmp_path / "nowhere.json")]) == 1
    assert "not a change Janus can read" in capsys.readouterr().err


def test_validate_says_valid_for_the_default_pack_and_not_valid_for_a_typo(tmp_path, capsys):
    assert main(["validate"]) == 0
    assert "the default pack: valid. 1 tools" in capsys.readouterr().out
    bad = tmp_path / "rules.yaml"
    bad.write_text("sensitve: [prod]")
    assert main(["validate", str(bad)]) == 1
    assert "NOT valid" in capsys.readouterr().err


def test_broken_rules_stop_an_assess_before_anything_is_scored(file, tmp_path, capsys):
    bad = tmp_path / "rules.yaml"
    bad.write_text("high_from: 10")
    assert main(["assess", file(CALM), "--rules", str(bad)]) == 1
    assert capsys.readouterr().out == ""
