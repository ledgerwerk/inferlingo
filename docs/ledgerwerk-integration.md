# Ledgerwerk delivery-policy integration

InferLingo is the derivation layer between durable engineering evidence and the caller that decides
what to do. Source tools continue to own their state. A deterministic adapter reads each tool's stable
JSON or file contract, maps selected evidence to `inferlingo.facts.v1`, and supplies the bundle to
InferLingo. InferLingo applies explicit rules, returns bounded results with proofs and provenance, and
performs no collection, network access, workflow updates, or other actions.

```text
Ledgerwerk sources and deterministic collectors
                    |
                    | stable source JSON / files
                    v
             adapter-owned mapping
                    |
                    | inferlingo.facts.v1
                    v
             InferLingo rules
                    |
                    | inferlingo.run.v1 + proofs
                    v
              CI / agent / human caller
```

Adapters should consume source tools' documented JSON or file formats, not scrape terminal output. The
adapter owns source-specific interpretation and predicate mapping. InferLingo has no runtime dependency
on Taskledger, ReqLedger, Verdictledger, Releaseledger, or other Ledgerwerk tools.

## Offline example

The example bundle represents a ready `1.4.0` release and a blocked `1.5.0` release. It uses synthetic
source references and makes no ledger or network calls.

```bash
python examples/ledgerwerk_delivery_gate.py
python examples/ledgerwerk_delivery_gate.py --json
inferlingo test examples/ledgerwerk_delivery_gate.nl examples/ledgerwerk_delivery_gate.cases.toml
inferlingo run examples/ledgerwerk_delivery_gate.nl "{release} has blocker {reason}?" \
  --facts-json examples/data/ledgerwerk_delivery_facts.json --json
```

The default Python report is compact and prints derived readiness, positive blocker reasons, and the
supporting evidence references. `--json` appends versioned run envelopes. The TOML scenarios exercise
readiness and each blocker without depending on the Python fact collector.

## `inferlingo.facts.v1`

A bundle contains an exact schema identifier and a list of structured facts. Each fact has a non-empty
sentence template, a string-keyed object of scalar JSON values, and optional provenance. Provenance
supports `source`, `line`, `kind`, and JSON-compatible `metadata`. A bundle may also carry top-level
metadata.

```json
{
  "schema": "inferlingo.facts.v1",
  "facts": [
    {
      "template": "{release} has passed validation",
      "values": { "release": "1.4.0" },
      "provenance": {
        "source": "taskledger:task-0042#ac-0007",
        "line": 7,
        "kind": "taskledger",
        "metadata": { "status": "passed" }
      }
    }
  ]
}
```

`FactBundle.from_dict`, `FactBundle.from_json`, and `FactBundle.from_file` validate the contract. Unknown
fields, unsupported schema identifiers, missing required values, nested fact values, and malformed
provenance are rejected. Metadata may contain nested JSON values. Fact values are rendered as opaque,
quoted atoms, so a value containing rule keywords or punctuation cannot add rule syntax. Bundle loading
preserves the input and does not mutate it.

The CLI accepts repeatable `--facts-json` options. Existing human-authored `.nl` fact files remain
supported through repeatable `--facts`. Composition is deterministic: `.nl` facts are loaded first,
then JSON bundles in option order. Facts are not deduplicated or written back to their source files.

## `inferlingo.run.v1`

Run JSON adds a top-level `schema`, the original `query`, a `matched` outcome, and a `policy` object while
retaining the existing `solutions`, `trace`, `truncated`, and `stats` fields. Solutions carry bindings,
answers, and proof steps. Proof steps retain rule names, source locations, and fact provenance. The policy
object contains a SHA-256 fingerprint and available rule source files; `id` is `null` when the caller has
not supplied a separate human-readable identifier.

```bash
inferlingo run examples/ledgerwerk_delivery_gate.nl "{release} is delivery-ready?" \
  --facts-json examples/data/ledgerwerk_delivery_facts.json --json
```

`RuleSet.fingerprint` is computed from canonical `inferlingo.policy.v1` JSON. It includes the ordered
clauses, tokenized heads and body conditions, negation, rule names, and rule metadata such as descriptions.
Map keys are sorted; clause and body order are preserved. Source paths, line numbers, provenance, runtime
facts, query text, and unifier configuration are excluded. The fingerprint identifies the rule program,
not its correctness or the trustworthiness of its inputs. See [Proofs and provenance](proofs-and-provenance.md#policy-identity).

## `ledgerwerk.delivery.v1` predicate vocabulary

The example publishes these sentence templates as the first version of its cross-ledger vocabulary:

```text
{release} has completed implementation
{release} has passed validation
{release} has accepted requirements
{release} has approved review
{release} has complete release notes
{release} is frozen
{release} is delivery-ready
{release} has blocker {reason}
```

Conditional policies may also use explicit applicability facts such as `{release} requires validation` or
`{release} requires review`. Those facts make the source adapter's scope decision visible instead of
silently assuming every gate applies to every release. Blockers are positive derived facts so each
reported reason has a successful proof and can point back to evidence.

Treat `ledgerwerk.delivery.v1` as an API. Adapters should emit these exact predicates and map source-specific
synonyms at the boundary. Do not rely on semantic matching to repair avoidable vocabulary drift, and do
not let semantic matching create a policy implication. Exact inference remains the default. Optional PyJev
matching is limited to candidate-fact wording equivalence; the caller owns any action.
