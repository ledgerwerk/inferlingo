[![PyPI - Version](https://img.shields.io/pypi/v/inferlingo)](https://pypi.org/project/inferlingo/)
![PyPI - Python Version](https://img.shields.io/pypi/pyversions/inferlingo)
![PyPI - Downloads](https://img.shields.io/pypi/dm/inferlingo)
[![codecov](https://codecov.io/gh/ledgerwerk/inferlingo/graph/badge.svg?token=WzRI7jIoDg)](https://codecov.io/gh/ledgerwerk/inferlingo)

# InferLingo

InferLingo is a bounded, explainable policy engine for Python and CI. Applications provide facts;
reviewed rule packs derive policy, eligibility, compliance, and impact consequences; proofs preserve the
evidence behind successful results.

Exact inference is offline by default. Optional PyJev matching compares candidate facts only for same-fact
wording equivalence. InferLingo does not collect evidence, invent policy implications, or take actions. It
is not a chatbot, planner, or action runner.

```text
Python / APIs / scanners collect facts
                 |
                 v
InferLingo derives consequences from explicit rules
                 |
                 v
proofs + provenance explain successful results
                 |
                 v
your application decides what to do
```

## Where it fits in Ledgerwerk

Ledgerwerk tools maintain their own durable evidence, including task state, requirements, reviews, and
releases. An application or adapter can export the facts it needs and pass them to InferLingo, which
applies reviewed rules and returns explainable consequences. InferLingo does not query other ledgers or
run workflows; adapters own source mapping, and callers decide what to do.

## Install

```bash
python -m pip install inferlingo
```

The base package is usable offline and uses exact unification by default in both Python APIs and the CLI. This quickstart needs no Jev extra or network access:

```bash
inferlingo run examples/birds.nl "{bird} can fly?"
```

Use `--semantic` only when differently worded statements may express the same fact. Install the optional backend with:

```bash
python -m pip install 'inferlingo[jev]'
```

Existing CLI scripts may keep using `--exact-only`; it remains a compatibility alias for the default.

Optional pyjev matching compares candidate facts. It does not invent logical implications or replace
explicit policy rules. For authorization and other high-consequence decisions, prefer exact inference.

## 60-second example: release policy

From a source checkout, run the flagship example and its rule scenarios:

```bash
python -m pip install -e .
python examples/release_gate.py
inferlingo test examples/release_policy.nl examples/release_policy.cases.toml
```

Python supplies simulated facts from CI, change management, a security scanner, and a release
calendar. The rules derive that `checkout` is ready and report four actionable blockers for `billing`,
with evidence locations. The rule pack and TOML scenarios can be reviewed and tested independently of
fact collection. InferLingo does not contact those systems or decide what action to take.

## Embed policy in Python

```python
from inferlingo import ExactUnifier, Fact, Provenance, RuleSet

rules = RuleSet.from_file("examples/release_policy.nl", unifier=ExactUnifier())
facts = [
    Fact(
        "{service} has passing tests",
        {"service": "checkout"},
        provenance=Provenance(source="ci/test-results.json", line=1, kind="ci"),
    ),
    Fact("{service} has an approved change", {"service": "checkout"}),
    Fact("{service} has acceptable vulnerability status", {"service": "checkout"}),
]
result = rules.ask_sync("{service} is release-ready?", facts=facts)

if result.matched:
    print(result.values("service"))  # ('checkout',)
```

`RuleSet` keeps reusable rules separate from per-evaluation facts. Each call gets an isolated fact
set; structured `Fact` values are safely quoted, and provenance flows into successful proof steps.
Use `await rules.ask(...)` in async applications. `KnowledgeBase` remains available for mutable,
backwards-compatible workflows.

## Why not just Python?

A few conditions may be simpler as an `if` statement. InferLingo becomes useful when multiple
independent evidence sources feed rules that change separately from collectors, when rule packs need
scenario tests, or when decisions need inspectable derivations and source provenance. Keep numeric,
date, API, and parsing work in deterministic application code; turn its results into facts for the
rule engine.

## Documentation

- [Getting started](docs/getting-started.md)
- [Concepts](docs/concepts.md)
- [Rule modeling patterns](docs/patterns.md)
- [Language reference](docs/language.md)
- [Python API](docs/python-api.md)
- [CLI guide](docs/cli.md)
- [Proofs and provenance](docs/proofs-and-provenance.md)
- [Semantic unification](docs/semantic-unification.md)
- [Examples](docs/examples.md)
- [API reference](docs/api/index.md)

## Development

```bash
python -m pip install -e '.[dev,docs]'
python -m compileall inferlingo examples docs
pytest
ruff check .
python docs/make.py html
python -m build
twine check dist/*
```

The test suite is offline. Semantic tests use fake or injected clients and do not require live
credentials.

## License

Apache-2.0
