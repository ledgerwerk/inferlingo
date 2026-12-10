"""Versioned JSON contracts for InferLingo facts and run results."""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, fields, is_dataclass
from pathlib import Path
from types import MappingProxyType
from typing import NoReturn

from .models import Fact, Program, Provenance, RunResult
from .terms import Atom, Variable, sentence_tokens

FACTS_SCHEMA = "inferlingo.facts.v1"
RUN_SCHEMA = "inferlingo.run.v1"
POLICY_SCHEMA = "inferlingo.policy.v1"


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON object key: {key!r}")
        result[key] = value
    return result


def _reject_constant(value: str) -> NoReturn:
    raise ValueError(f"Non-standard JSON constant {value!r} is not permitted")


def _object(value: object, label: str) -> dict[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{label} must be an object")
    if any(not isinstance(key, str) for key in value):
        raise ValueError(f"{label} keys must be strings")
    return dict(value)


def _fields(data: Mapping[str, object], allowed: set[str], required: set[str], label: str) -> None:
    unknown = sorted(set(data) - allowed)
    if unknown:
        raise ValueError(f"{label} contains unsupported fields: {', '.join(unknown)}")
    missing = sorted(required - set(data))
    if missing:
        raise ValueError(f"{label} is missing required fields: {', '.join(missing)}")


def _json_value(value: object, label: str) -> object:
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{label} must be a finite JSON number")
        return value
    if isinstance(value, list):
        return [_json_value(item, label) for item in value]
    if isinstance(value, Mapping):
        data = _object(value, label)
        return {key: _json_value(item, f"{label}.{key}") for key, item in data.items()}
    raise ValueError(f"{label} must contain only JSON values")


def _metadata(value: object, label: str) -> dict[str, object]:
    data = _object(value, label)
    return {key: _json_value(item, f"{label}.{key}") for key, item in data.items()}


def _fact_values(value: object, label: str) -> dict[str, object]:
    data = _object(value, label)
    values: dict[str, object] = {}
    for key, item in data.items():
        if item is None or isinstance(item, (str, bool, int)):
            values[key] = item
        elif isinstance(item, float) and math.isfinite(item):
            values[key] = item
        else:
            raise ValueError(f"{label}.{key} must be a JSON scalar")
    return values


def _provenance_dict(provenance: Provenance, label: str) -> dict[str, object]:
    if provenance.source is not None and not isinstance(provenance.source, str):
        raise ValueError(f"{label}.source must be a string or null")
    if provenance.kind is not None and not isinstance(provenance.kind, str):
        raise ValueError(f"{label}.kind must be a string or null")
    if provenance.line is not None and (not isinstance(provenance.line, int) or isinstance(provenance.line, bool)):
        raise ValueError(f"{label}.line must be an integer or null")
    return {
        "source": provenance.source,
        "line": provenance.line,
        "kind": provenance.kind,
        "metadata": _metadata(provenance.metadata, f"{label}.metadata"),
    }


def _validate_fact(fact: Fact, label: str) -> None:
    if not isinstance(fact.template, str) or not fact.template.strip():
        raise ValueError(f"{label}.template must be a non-empty string")
    _fact_values(fact.values, f"{label}.values")
    if fact.provenance is not None:
        if not isinstance(fact.provenance, Provenance):
            raise ValueError(f"{label}.provenance must be a Provenance object")
        _provenance_dict(fact.provenance, f"{label}.provenance")
    fact.render()


@dataclass(frozen=True, slots=True)
class FactBundle:
    """Validated collection of structured facts using the ``inferlingo.facts.v1`` schema."""

    facts: tuple[Fact, ...]
    schema: str = FACTS_SCHEMA
    metadata: Mapping[str, object] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.schema != FACTS_SCHEMA:
            raise ValueError(f"Unsupported fact bundle schema: {self.schema!r}")
        facts = tuple(self.facts)
        for index, fact in enumerate(facts):
            if not isinstance(fact, Fact):
                raise ValueError(f"facts[{index}] must be a Fact")
            _validate_fact(fact, f"facts[{index}]")
        metadata = _metadata(self.metadata, "metadata")
        object.__setattr__(self, "facts", facts)
        object.__setattr__(self, "metadata", MappingProxyType(metadata))

    @classmethod
    def from_dict(cls, data: Mapping[str, object]) -> FactBundle:
        """Validate and load a bundle from its JSON-compatible mapping."""
        root = _object(data, "fact bundle")
        _fields(root, {"schema", "facts", "metadata"}, {"schema", "facts"}, "fact bundle")
        if root["schema"] != FACTS_SCHEMA:
            raise ValueError(f"Unsupported fact bundle schema: {root['schema']!r}")
        raw_facts = root["facts"]
        if not isinstance(raw_facts, list):
            raise ValueError("facts must be an array")

        facts: list[Fact] = []
        for index, raw_fact in enumerate(raw_facts):
            label = f"facts[{index}]"
            item = _object(raw_fact, label)
            _fields(item, {"template", "values", "provenance"}, {"template", "values"}, label)
            template = item["template"]
            if not isinstance(template, str) or not template.strip():
                raise ValueError(f"{label}.template must be a non-empty string")
            values = _fact_values(item["values"], f"{label}.values")
            raw_provenance = item.get("provenance")
            provenance = None
            if raw_provenance is not None:
                provenance_data = _object(raw_provenance, f"{label}.provenance")
                _fields(
                    provenance_data,
                    {"source", "line", "kind", "metadata"},
                    set(),
                    f"{label}.provenance",
                )
                source = provenance_data.get("source")
                if source is not None and not isinstance(source, str):
                    raise ValueError(f"{label}.provenance.source must be a string or null")
                line = provenance_data.get("line")
                if line is not None and (not isinstance(line, int) or isinstance(line, bool)):
                    raise ValueError(f"{label}.provenance.line must be an integer or null")
                kind = provenance_data.get("kind")
                if kind is not None and not isinstance(kind, str):
                    raise ValueError(f"{label}.provenance.kind must be a string or null")
                provenance_metadata = _metadata(provenance_data.get("metadata", {}), f"{label}.provenance.metadata")
                provenance = Provenance(
                    source=source,
                    line=line,
                    kind=kind,
                    metadata=MappingProxyType(provenance_metadata),
                )
            facts.append(Fact(template, values, provenance))

        metadata = _metadata(root.get("metadata", {}), "metadata")
        return cls(tuple(facts), metadata=metadata)

    @classmethod
    def from_json(cls, text: str) -> FactBundle:
        """Parse and validate a UTF-8-compatible JSON string."""
        if not isinstance(text, str):
            raise TypeError("fact bundle JSON must be a string")
        data = json.loads(text, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
        return cls.from_dict(data)

    @classmethod
    def from_file(cls, path: str | Path) -> FactBundle:
        """Load and validate a UTF-8 JSON fact bundle from a file."""
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    def to_dict(self) -> dict[str, object]:
        """Return a JSON-compatible copy of this bundle."""
        facts: list[dict[str, object]] = []
        for index, fact in enumerate(self.facts):
            item: dict[str, object] = {
                "template": fact.template,
                "values": _fact_values(fact.values, f"facts[{index}].values"),
            }
            if fact.provenance is not None:
                item["provenance"] = _provenance_dict(fact.provenance, f"facts[{index}].provenance")
            facts.append(item)
        return {
            "schema": FACTS_SCHEMA,
            "facts": facts,
            "metadata": _metadata(self.metadata, "metadata"),
        }

    def to_json(self, *, indent: int | None = 2) -> str:
        """Serialize this bundle as deterministic, UTF-8-friendly JSON text."""
        return json.dumps(self.to_dict(), ensure_ascii=False, sort_keys=True, indent=indent, allow_nan=False)


def _sentence_identity(sentence: str) -> list[dict[str, object]]:
    tokens: list[dict[str, object]] = []
    for token in sentence_tokens(sentence):
        if isinstance(token, Variable):
            tokens.append({"variable": token.name})
        elif isinstance(token, Atom):
            tokens.append({"atom": token.value, "quoted": token.quoted})
    return tokens


def policy_fingerprint(program: Program) -> str:
    """Return a source-location-independent SHA-256 identity for parsed policy clauses."""
    clauses: list[dict[str, object]] = []
    for index, clause in enumerate(program.clauses):
        clauses.append(
            {
                "head": _sentence_identity(clause.head),
                "body": [
                    {"sentence": _sentence_identity(literal.sentence), "negated": literal.negated}
                    for literal in clause.body
                ],
                "name": clause.name,
                "metadata": _metadata(clause.metadata, f"clauses[{index}].metadata"),
            }
        )
    canonical = json.dumps(
        {"schema": POLICY_SCHEMA, "clauses": clauses},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    )
    return f"sha256:{hashlib.sha256(canonical.encode('utf-8')).hexdigest()}"


def _plain_data(value: object) -> object:
    if is_dataclass(value) and not isinstance(value, type):
        return {item.name: _plain_data(getattr(value, item.name)) for item in fields(value)}
    if isinstance(value, Mapping):
        data = _object(value, "run result mapping")
        return {key: _plain_data(item) for key, item in data.items()}
    if isinstance(value, (tuple, list)):
        return [_plain_data(item) for item in value]
    if value is None or isinstance(value, (str, bool, int)):
        return value
    if isinstance(value, float) and math.isfinite(value):
        return value
    raise ValueError(f"Run result contains unsupported JSON value: {type(value).__name__}")


def serialize_run_result(
    result: RunResult,
    query: str,
    *,
    fingerprint: str,
    sources: Iterable[str],
) -> dict[str, object]:
    """Build the stable ``inferlingo.run.v1`` envelope for one completed query."""
    return {
        "schema": RUN_SCHEMA,
        "query": query,
        "matched": result.matched,
        "solutions": [
            {
                "bindings": _plain_data(solution.bindings),
                "answer": solution.answer,
                "proof": _plain_data(solution.proof.steps),
            }
            for solution in result.solutions
        ],
        "trace": _plain_data(result.steps),
        "truncated": result.truncated,
        "stats": _plain_data(result.stats),
        "policy": {
            "id": None,
            "fingerprint": fingerprint,
            "sources": list(sources),
        },
    }
