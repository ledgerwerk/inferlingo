# Ledgerwerk decision and policy tools

Several Ledgerwerk tools retain evidence or make decisions, but they own different parts of the workflow.
InferLingo connects trusted facts to explicit, testable policy without taking over source records or
calling downstream actions.

| Tool              | Owns                                                                                        | Does not own                                       |
| ----------------- | ------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| **InferLingo**    | deterministic derivation from accepted facts and explicit rules, with proofs and provenance | evidence collection, actions, or semantic judgment |
| **PyJev**         | provider-backed semantic decisions and confidence-aware decision contracts                  | deterministic multi-step logical derivation        |
| **Codeprecept**   | semantic code-review checks over selected source                                            | general policy inference                           |
| **Verdictledger** | pinned review evidence and durable reviewer-authored assessment records                     | review reasoning                                   |
| **ReqLedger**     | requirements and acceptance criteria                                                        | delivery-gate decisions                            |
| **Taskledger**    | staged task/workflow state and validation evidence                                          | cross-ledger policy                                |
| **Releaseledger** | release state and release evidence                                                          | cross-ledger readiness policy                      |

A typical boundary is:

```text
source tools -> deterministic adapters -> inferlingo.facts.v1
             -> explicit InferLingo policy -> inferlingo.run.v1
             -> CI, agent, or human decides what to do
```

PyJev may supply a fact to InferLingo, but a provider-backed judgment is not deterministic evidence by
default. A reviewed policy must explicitly choose whether such a fact satisfies a critical clause.
InferLingo's optional PyJev integration only compares candidate facts for same-fact wording equivalence;
it does not add rules or invent policy consequences. Exact inference is the default and does not require
the optional backend.

See the [Ledgerwerk integration guide](ledgerwerk-integration.md) for the versioned fact and run schemas,
the canonical `ledgerwerk.delivery.v1` predicates, and an offline executable example.
