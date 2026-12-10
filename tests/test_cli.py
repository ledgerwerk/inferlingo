from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from typer.testing import CliRunner

from inferlingo.cli import app

ROOT = Path(__file__).parents[1]


def run_cli(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "inferlingo", *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
    )


def test_cli_defaults_to_exact_without_pyjev_and_requires_opt_in(monkeypatch):
    monkeypatch.setitem(sys.modules, "pyjev", None)
    runner = CliRunner()
    args = ["run", "examples/birds.nl", "{bird} can fly?"]

    exact = runner.invoke(app, args)
    assert exact.exit_code == 0
    assert "Tweety" in exact.stdout
    assert "semantic backend" not in exact.stdout

    semantic = runner.invoke(app, [*args, "--semantic"])
    assert semantic.exit_code == 1
    assert "Install InferLingo with the Jev extra" in semantic.output

    conflicting = runner.invoke(app, [*args, "--semantic", "--exact-only"])
    assert conflicting.exit_code == 2
    assert "cannot be used together" in conflicting.output


def test_cli_json_is_stable_and_includes_stats():
    completed = run_cli("run", "examples/birds.nl", "{bird} can fly?", "--exact-only", "--json")
    assert completed.returncode == 0
    payload = json.loads(completed.stdout)
    assert payload["schema"] == "inferlingo.run.v1"
    assert payload["query"] == "{bird} can fly?"
    assert payload["matched"] is True
    assert payload["policy"]["fingerprint"].startswith("sha256:")
    assert payload["solutions"][0]["bindings"] == {"bird": "Tweety"}
    assert payload["stats"]["clauses_considered"] > 0
    assert "<Variable" not in completed.stdout


def test_cli_explain_trace_and_debug_alias():
    explained = run_cli("run", "examples/birds.nl", "{bird} can fly?", "--exact-only", "--explain")
    traced = run_cli("run", "examples/birds.nl", "{bird} can fly?", "--exact-only", "--debug")
    assert explained.returncode == 0
    assert "EXPLANATIONS" in explained.stdout
    assert "Tweety" in explained.stdout
    assert traced.returncode == 0
    assert "PROOF TRACE" in traced.stdout


def test_cli_reports_source_aware_parse_errors_and_no_solutions():
    invalid = run_cli("validate", "examples/access_policy.nl")
    assert invalid.returncode == 0
    missing = run_cli("run", "examples/birds.nl", "Bob is a fish?", "--exact-only")
    assert missing.returncode == 0
    assert "No." in missing.stdout


def test_cli_runs_offline_toml_scenarios():
    completed = run_cli(
        "test",
        "examples/release_policy.nl",
        "examples/release_policy.cases.toml",
    )

    assert completed.returncode == 0
    assert "PASS healthy checkout service is release ready" in completed.stdout
    assert "PASS failing tests produce a blocker" in completed.stdout
    assert "PASS required change approval produces a blocker" in completed.stdout
    assert "PASS critical vulnerabilities produce a blocker" in completed.stdout
    assert "PASS release freeze produces a blocker" in completed.stdout
    assert "PASS missing passing tests blocks readiness" in completed.stdout
    assert "PASS missing approved change blocks readiness" in completed.stdout
    assert "PASS missing acceptable vulnerability status blocks readiness" in completed.stdout
    assert "PASS release freeze blocks readiness" in completed.stdout
    assert "9 passed, 0 failed" in completed.stdout


def test_cli_composes_multiple_rule_and_fact_files(tmp_path):
    base_rules = tmp_path / "base.nl"
    extra_rules = tmp_path / "training.nl"
    ci_facts = tmp_path / "ci.nl"
    training_facts = tmp_path / "training-facts.nl"
    base_rules.write_text("{person} is an employee if {person} is active.\n", encoding="utf-8")
    extra_rules.write_text(
        "{person} may deploy if {person} is an employee and {person} completed training.\n",
        encoding="utf-8",
    )
    ci_facts.write_text("Alice is active.\n", encoding="utf-8")
    training_facts.write_text("Alice completed training.\n", encoding="utf-8")

    completed = run_cli(
        "run",
        str(base_rules),
        "Alice may deploy?",
        "--rules",
        str(extra_rules),
        "--facts",
        str(ci_facts),
        "--facts",
        str(training_facts),
        "--exact-only",
    )

    assert completed.returncode == 0
    assert "Yes." in completed.stdout


def test_cli_scenario_mismatch_exits_nonzero(tmp_path):
    rule_file = tmp_path / "rules.nl"
    case_file = tmp_path / "cases.toml"
    rule_file.write_text("Alice is known.\n", encoding="utf-8")
    case_file.write_text(
        'schema = 1\n\n[[case]]\nname = "wrong expectation"\nquery = "Alice is known?"\nexpect = false\n',
        encoding="utf-8",
    )

    completed = run_cli("test", str(rule_file), str(case_file))

    assert completed.returncode == 1
    assert "FAIL wrong expectation" in completed.stdout
    assert "0 passed, 1 failed" in completed.stdout


def test_cli_composes_repeatable_json_fact_bundles_with_nl_facts(tmp_path):
    rules = tmp_path / "delivery.nl"
    nl_facts = tmp_path / "ci.nl"
    ci_bundle = tmp_path / "ci.json"
    review_bundle = tmp_path / "review.json"
    rules.write_text(
        "# @rule delivery-ready\n"
        "# @description Require all release evidence.\n"
        "{release} is delivery-ready if\n"
        "    {release} has completed tests and\n"
        "    {release} has passed validation and\n"
        "    {release} has approved review.\n",
        encoding="utf-8",
    )
    nl_facts.write_text("release-1 has completed tests.\n", encoding="utf-8")
    ci_bundle.write_text(
        json.dumps(
            {
                "schema": "inferlingo.facts.v1",
                "facts": [
                    {
                        "template": "{release} has passed validation",
                        "values": {"release": "release-1"},
                        "provenance": {
                            "source": "ci:run-42",
                            "line": 7,
                            "kind": "ci",
                            "metadata": {"job": "unit"},
                        },
                    }
                ],
                "metadata": {"adapter": "ci-export"},
            }
        ),
        encoding="utf-8",
    )
    review_bundle.write_text(
        json.dumps(
            {
                "schema": "inferlingo.facts.v1",
                "facts": [
                    {
                        "template": "{release} has approved review",
                        "values": {"release": "release-1"},
                        "provenance": {"source": "review:17", "kind": "verdictledger"},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    original_bundles = (ci_bundle.read_bytes(), review_bundle.read_bytes())
    args = (
        "run",
        str(rules),
        "{release} is delivery-ready?",
        "--facts",
        str(nl_facts),
        "--facts-json",
        str(ci_bundle),
        "--facts-json",
        str(review_bundle),
        "--json",
    )

    completed = run_cli(*args)
    repeated = run_cli(*args)

    assert completed.returncode == 0
    assert json.loads(completed.stdout) == json.loads(repeated.stdout)
    payload = json.loads(completed.stdout)
    assert payload["schema"] == "inferlingo.run.v1"
    assert payload["matched"] is True
    assert payload["solutions"][0]["bindings"] == {"release": "release-1"}
    assert payload["policy"]["sources"] == [str(rules)]
    assert payload["policy"]["fingerprint"].startswith("sha256:")
    proof = payload["solutions"][0]["proof"]
    assert any(step["rule_name"] == "delivery-ready" for step in proof)
    provenance = [step["provenance"] for step in proof if step["provenance"] is not None]
    assert {item["source"] for item in provenance} == {"ci:run-42", "review:17"}
    assert any(item["metadata"] == {"job": "unit"} for item in provenance)
    assert any(step["source"] == str(nl_facts) for step in proof if step["is_fact"])
    assert (ci_bundle.read_bytes(), review_bundle.read_bytes()) == original_bundles


def test_cli_rejects_malformed_json_fact_bundle(tmp_path):
    rules = tmp_path / "rules.nl"
    bundle = tmp_path / "facts.json"
    rules.write_text("Alice is known.\n", encoding="utf-8")
    bundle.write_text('{"schema":"inferlingo.facts.v2","facts":[]}', encoding="utf-8")

    completed = run_cli("run", str(rules), "Alice is known?", "--facts-json", str(bundle), "--json")

    assert completed.returncode == 2
    assert "Unsupported fact bundle schema" in completed.stderr
