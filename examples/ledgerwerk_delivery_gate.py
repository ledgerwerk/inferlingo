"""Offline Ledgerwerk delivery-gate report using versioned structured facts."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path

from inferlingo import ExactUnifier, FactBundle, RuleSet, Solution
from inferlingo.serialization import serialize_run_result

ROOT = Path(__file__).resolve().parent
RULES_PATH = ROOT / "ledgerwerk_delivery_gate.nl"
FACTS_PATH = ROOT / "data" / "ledgerwerk_delivery_facts.json"


def build_policy() -> RuleSet:
    """Load the reviewed delivery rules with exact inference."""
    return RuleSet.from_file(RULES_PATH, unifier=ExactUnifier())


def _source_refs(solution: Solution) -> list[str]:
    refs: list[str] = []
    for step in solution.proof.steps:
        provenance = step.provenance
        if provenance is None or provenance.source is None:
            continue
        ref = provenance.source
        if provenance.line is not None:
            ref += f":{provenance.line}"
        if ref not in refs:
            refs.append(ref)
    return refs


async def render_report(*, include_json: bool = False) -> str:
    """Load the static evidence bundle and render readiness, blockers, proofs, and JSON runs."""
    policy = build_policy()
    bundle = FactBundle.from_file(FACTS_PATH)
    facts = bundle.facts
    readiness_query = "{release} is delivery-ready?"
    blockers_query = "{release} has blocker {reason}?"
    readiness = await policy.ask(readiness_query, facts=facts)
    blockers = await policy.ask(blockers_query, facts=facts)

    ready_releases = sorted(solution.bindings["release"] for solution in readiness.solutions)
    blockers_by_release: dict[str, list[Solution]] = {}
    for solution in blockers.solutions:
        blockers_by_release.setdefault(solution.bindings["release"], []).append(solution)

    lines = [
        "Ledgerwerk delivery policy gate",
        "===============================",
        "",
        "READY",
        *(f"  {release}" for release in ready_releases),
        "",
        "BLOCKED",
    ]
    for release in sorted(blockers_by_release):
        lines.append(f"  {release}")
        for solution in sorted(blockers_by_release[release], key=lambda item: item.bindings["reason"]):
            lines.append(f"    - {solution.bindings['reason']}")

    lines.extend(("", "PROOF EVIDENCE"))
    for solution in (*readiness.solutions, *blockers.solutions):
        refs = _source_refs(solution)
        lines.append(f"  {solution.answer}: {', '.join(refs) if refs else 'no source refs'}")
        lines.extend(f"    {line}" for line in solution.explain().splitlines())

    if include_json:
        policy_sources = tuple(dict.fromkeys(clause.source for clause in policy.program.clauses if clause.source))
        json_runs = {
            "readiness": serialize_run_result(
                readiness,
                readiness_query,
                fingerprint=policy.fingerprint,
                sources=policy_sources,
            ),
            "blockers": serialize_run_result(
                blockers,
                blockers_query,
                fingerprint=policy.fingerprint,
                sources=policy_sources,
            ),
        }
        lines.extend(("", "JSON RUNS", json.dumps(json_runs, ensure_ascii=False, sort_keys=True, indent=2)))
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the offline Ledgerwerk delivery-gate example.")
    parser.add_argument("--json", action="store_true", help="Append inferlingo.run.v1 JSON output.")
    args = parser.parse_args()
    print(asyncio.run(render_report(include_json=args.json)))


if __name__ == "__main__":
    main()
