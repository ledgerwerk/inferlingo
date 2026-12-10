from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

import pytest

from examples.python_linter import facts_for_file
from examples.release_gate import render_report
from inferlingo import ExactUnifier, Fact, FactBundle, KnowledgeBase, RuleSet, parse_program

ROOT = Path(__file__).parents[1]


def ask(path: str, query: str):
    return asyncio.run(KnowledgeBase.from_file(ROOT / path, unifier=ExactUnifier()).ask(query))


def test_exact_examples_execute_without_backend():
    assert ask("examples/birds.nl", "{bird} can fly?").solutions[0].bindings == {"bird": "Tweety"}
    assert [
        solution.bindings["person"] for solution in ask("examples/access_policy.nl", "{person} may deploy?").solutions
    ] == ["Alice"]
    assert {
        solution.bindings["service"]
        for solution in ask("examples/dependency_impact.nl", "{service} is affected?").solutions
    } == {"payments", "checkout-api", "checkout-web"}


def test_release_gate_demo_derives_provenance_backed_blockers():
    report = asyncio.run(render_report())

    assert "READY\n  checkout" in report
    assert "billing" in report
    assert "tests failing" in report
    assert "change not approved" in report
    assert "critical vulnerabilities" in report
    assert "release freeze" in report
    assert "ci/test-results.json:18" in report
    assert "change/CHG-482.md:1" in report
    assert "scanner/report.json:23" in report
    assert "calendar/release-freeze:1" in report


def test_api_usage_example_renders_bound_explanation():
    completed = subprocess.run(
        [sys.executable, "-m", "examples.api_usage"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "Function process_order may swallow errors" in completed.stdout
    assert "{fn}" not in completed.stdout


def test_python_linter_rules_derive_findings():
    kb = KnowledgeBase.from_file(ROOT / "examples/python_lint_rules.nl", unifier=ExactUnifier())
    kb.add_fact("Function {fn} catches a broad exception", fn="process_order")
    kb.add_fact("Function {fn} has an exception path that does not re-raise", fn="process_order")
    result = asyncio.run(kb.ask("Function {fn} may swallow errors?"))
    assert result.solutions[0].bindings == {"fn": "process_order"}


def test_python_linter_extracts_facts_and_derives_review(tmp_path):
    source = tmp_path / "orders.py"
    source.write_text(
        """
def process_order(order):
    try:
        save_order(order)
    except Exception:
        send_notification(order)


def safe_order(order):
    try:
        save_order(order)
    except ValueError:
        raise
        """,
        encoding="utf-8",
    )

    facts = facts_for_file(source)
    process_facts = [(template, values) for template, values, _provenance in facts if values["fn"] == "process_order"]
    assert ("Function {fn} catches a broad exception", {"fn": "process_order"}) in process_facts
    assert (
        "Function {fn} has an exception path that does not re-raise",
        {"fn": "process_order"},
    ) in process_facts
    assert not any(
        template == "Function {fn} catches a broad exception" and values["fn"] == "safe_order"
        for template, values, _provenance in facts
    )

    kb = KnowledgeBase.from_file(ROOT / "examples/python_lint_rules.nl", unifier=ExactUnifier())
    for template, values, provenance in facts:
        kb.add_fact(template, provenance=provenance, **values)
    result = asyncio.run(kb.ask("Function {fn} needs review?"))
    assert {solution.bindings["fn"] for solution in result.solutions} == {"process_order"}
    assert any(step.provenance and step.provenance.source == str(source) for step in result.solutions[0].proof.steps)


def test_python_linter_cli_renders_bound_explanation(tmp_path):
    source = tmp_path / "orders.py"
    source.write_text(
        "def process_order(order):\n"
        "    try:\n"
        "        save_order(order)\n"
        "    except Exception:\n"
        "        send_notification(order)\n",
        encoding="utf-8",
    )
    completed = subprocess.run(
        [sys.executable, "-m", "examples.python_linter", str(source)],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "Function process_order needs review" in completed.stdout
    assert "{fn}" not in completed.stdout


def test_all_nl_examples_parse_in_strict_mode():
    for path in sorted((ROOT / "examples").glob("*.nl")):
        parse_program(path.read_text(encoding="utf-8"), source=str(path), strict=True)


def test_ledgerwerk_delivery_gate_scenario_suite():
    completed = subprocess.run(
        [
            sys.executable,
            "-m",
            "inferlingo",
            "test",
            str(ROOT / "examples/ledgerwerk_delivery_gate.nl"),
            str(ROOT / "examples/ledgerwerk_delivery_gate.cases.toml"),
        ],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "8 passed, 0 failed" in completed.stdout


def test_ledgerwerk_delivery_gate_report_includes_sources():
    completed = subprocess.run(
        [sys.executable, "-m", "examples.ledgerwerk_delivery_gate"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    assert "READY\n  1.4.0" in completed.stdout
    assert "BLOCKED\n  1.5.0" in completed.stdout
    assert "validation incomplete" in completed.stdout
    assert "requirements incomplete" in completed.stdout
    assert "review missing" in completed.stdout
    assert "release notes incomplete" in completed.stdout
    assert "release freeze active" in completed.stdout
    assert "source: taskledger:task-0042#ac-0007:7" in completed.stdout
    assert "JSON RUNS" not in completed.stdout


def test_ledgerwerk_delivery_gate_rejects_malformed_bundle_and_quotes_values():
    with pytest.raises(ValueError, match="Unsupported fact bundle schema"):
        FactBundle.from_dict({"schema": "inferlingo.facts.v2", "facts": []})

    untrusted = "1.4.0. Evil is delivery-ready"
    bundle = FactBundle.from_dict(
        {
            "schema": "inferlingo.facts.v1",
            "facts": [{"template": "{release} has passed validation", "values": {"release": untrusted}}],
        }
    )
    session = RuleSet.from_file(ROOT / "examples/ledgerwerk_delivery_gate.nl", unifier=ExactUnifier()).session()
    session.add_facts(bundle.facts)

    assert session.ask_sync("{release} has passed validation?").values("release") == (untrusted,)
    assert not session.ask_sync("Evil is delivery-ready?").matched


def test_ledgerwerk_delivery_gate_sessions_do_not_leak_facts():
    policy = RuleSet.from_file(ROOT / "examples/ledgerwerk_delivery_gate.nl", unifier=ExactUnifier())
    first = policy.session()
    first.add_fact(Fact("{release} has completed implementation", {"release": "1.7.0"}))
    second = policy.session()

    assert first.ask_sync("{release} has completed implementation?").values("release") == ("1.7.0",)
    assert not second.ask_sync("{release} has completed implementation?").matched


def test_ledgerwerk_delivery_gate_json_mode_has_versioned_run_contract():
    completed = subprocess.run(
        [sys.executable, "-m", "examples.ledgerwerk_delivery_gate", "--json"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )

    assert completed.returncode == 0
    json_runs = json.loads(completed.stdout.split("JSON RUNS\n", maxsplit=1)[1])
    readiness = json_runs["readiness"]
    assert readiness["schema"] == "inferlingo.run.v1"
    assert readiness["matched"] is True
    assert readiness["policy"]["fingerprint"].startswith("sha256:")
    assert any(
        step["provenance"] and step["provenance"]["source"] == "taskledger:task-0042#ac-0007"
        for step in readiness["solutions"][0]["proof"]
    )
