from __future__ import annotations

import json

import pytest

from inferlingo import FactBundle, RuleSet
from inferlingo.serialization import FACTS_SCHEMA


def bundle_data() -> dict[str, object]:
    return {
        "schema": FACTS_SCHEMA,
        "facts": [
            {
                "template": "{service} has passed validation",
                "values": {"service": "checkout"},
                "provenance": {
                    "source": "tl:task-0042#ac-0007",
                    "line": 12,
                    "kind": "taskledger",
                    "metadata": {"project": "example", "labels": ["release", "ci"]},
                },
            }
        ],
        "metadata": {"adapter": "delivery-gate", "batch": {"release": "1.4.0"}},
    }


def test_fact_bundle_loads_minimal_versioned_mapping():
    bundle = FactBundle.from_dict({"schema": FACTS_SCHEMA, "facts": [{"template": "policy is ready", "values": {}}]})

    assert bundle.schema == FACTS_SCHEMA
    assert bundle.facts[0].render() == "policy is ready"
    assert bundle.metadata == {}


def test_fact_bundle_round_trips_provenance_and_metadata():
    bundle = FactBundle.from_dict(bundle_data())
    restored = FactBundle.from_json(bundle.to_json())

    assert restored.to_dict() == bundle.to_dict()
    assert restored.facts[0].provenance == bundle.facts[0].provenance
    assert restored.metadata == bundle.metadata


def test_fact_bundle_loads_utf8_file(tmp_path):
    data = {
        "schema": FACTS_SCHEMA,
        "facts": [{"template": "{release} passed résumé review", "values": {"release": "café"}}],
    }
    path = tmp_path / "facts.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    bundle = FactBundle.from_file(path)

    assert bundle.facts[0].render() == '"café" passed résumé review'


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"schema": "inferlingo.facts.v2", "facts": []}, "Unsupported fact bundle schema"),
        ({"schema": FACTS_SCHEMA}, "missing required fields: facts"),
        ({"schema": FACTS_SCHEMA, "facts": [], "extra": True}, "unsupported field"),
        ({"schema": FACTS_SCHEMA, "facts": {}}, "facts must be an array"),
        ({"schema": FACTS_SCHEMA, "facts": [{"template": "ready"}]}, "missing required fields: values"),
        (
            {"schema": FACTS_SCHEMA, "facts": [{"template": " ", "values": {}}]},
            "template must be a non-empty string",
        ),
        (
            {"schema": FACTS_SCHEMA, "facts": [{"template": "ready", "values": []}]},
            "values must be an object",
        ),
        (
            {"schema": FACTS_SCHEMA, "facts": [{"template": "ready", "values": {"x": ["nested"]}}]},
            "must be a JSON scalar",
        ),
        (
            {"schema": FACTS_SCHEMA, "facts": [{"template": "ready", "values": {}, "source": "rules.nl"}]},
            "unsupported field",
        ),
        (
            {
                "schema": FACTS_SCHEMA,
                "facts": [{"template": "ready", "values": {}, "provenance": {"metadata": [], "extra": True}}],
            },
            "unsupported field",
        ),
        (
            {
                "schema": FACTS_SCHEMA,
                "facts": [{"template": "{service} is ready", "values": {}}],
            },
            "Missing value for fact variable",
        ),
    ],
)
def test_fact_bundle_rejects_malformed_or_unsupported_shapes(data, message):
    with pytest.raises(ValueError, match=message):
        FactBundle.from_dict(data)


def test_fact_bundle_rejects_duplicate_keys_and_nonstandard_numbers():
    with pytest.raises(ValueError, match="Duplicate JSON object key"):
        FactBundle.from_json('{"schema":"inferlingo.facts.v1","facts":[],"schema":"inferlingo.facts.v1"}')
    with pytest.raises(ValueError, match="Non-standard JSON constant"):
        FactBundle.from_json('{"schema":"inferlingo.facts.v1","facts":[],"metadata":{"x":NaN}}')


def test_fact_values_are_quoted_as_opaque_atoms():
    untrusted = 'checkout. {admin} may publish "now"'
    bundle = FactBundle.from_dict(
        {
            "schema": FACTS_SCHEMA,
            "facts": [{"template": "{service} has passed validation", "values": {"service": untrusted}}],
        }
    )
    rules = RuleSet.from_text("{service} may publish if {service} has passed validation.")
    session = rules.session()
    session.add_facts(bundle.facts)

    assert not session.ask_sync("admin may publish?").matched
    assert session.ask_sync("{service} may publish?").values("service") == (untrusted,)
