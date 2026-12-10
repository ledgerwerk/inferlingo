---
schema_version: 2
object_type: release_entry
versioning:
  schema_version: 1
  revision: 1
entry_id: entry-0001
release_version: 0.1.2
kind: added
summary:
  Added validated JSON fact bundles with provenance and repeatable CLI fact
  inputs
status: accepted
audience: null
scopes: []
source_refs:
  - git:5a851fba12234860c4c7b62894f34906ea271ec3
paths:
  - .github/workflows/codecov.yml
  - .ledger/releaseledger/data/ledgers/main/events/events.jsonl
  - .ledger/releaseledger/data/ledgers/main/releases/0.1.1/release.md
  - MANIFEST.in
  - README.md
  - docs/changelog.md
  - docs/comparisons.md
  - docs/development.md
  - docs/examples.md
  - docs/index.md
  - docs/ledgerwerk-integration.md
  - docs/proofs-and-provenance.md
  - examples/data/ledgerwerk_delivery_facts.json
  - examples/ledgerwerk_delivery_gate.cases.toml
  - examples/ledgerwerk_delivery_gate.nl
  - examples/ledgerwerk_delivery_gate.py
  - inferlingo/__init__.py
  - inferlingo/api.py
  - inferlingo/cli.py
  - inferlingo/serialization.py
  - pyproject.toml
  - tests/test_api.py
  - tests/test_cli.py
  - tests/test_docs.py
  - tests/test_examples.py
  - tests/test_serialization.py
  - tests/test_version.py
issues: []
prs: []
sources:
  - git:5a851fba12234860c4c7b62894f34906ea271ec3
contributors:
  - "@holgern"
breaking: false
internal: false
order: 1
---
