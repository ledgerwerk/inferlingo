from __future__ import annotations

import ast
import re
from pathlib import Path

try:
    import tomllib
except ModuleNotFoundError:
    import tomli as tomllib

ROOT = Path(__file__).parents[1]


def test_documentation_tree_is_present() -> None:
    expected = {
        "index.md",
        "getting-started.md",
        "concepts.md",
        "patterns.md",
        "language.md",
        "python-api.md",
        "cli.md",
        "semantic-unification.md",
        "proofs-and-provenance.md",
        "examples.md",
        "ledgerwerk-integration.md",
        "comparisons.md",
        "debugging.md",
        "development.md",
        "changelog.md",
    }
    assert expected <= {path.name for path in (ROOT / "docs").iterdir()}
    assert {"index.md", "api.md", "engine.md", "models.md", "parser.md", "unifier.md"} <= {
        path.name for path in (ROOT / "docs" / "api").iterdir()
    }


def test_docs_root_has_navigation() -> None:
    index = (ROOT / "docs" / "index.md").read_text(encoding="utf-8")
    assert "```{toctree}" in index
    assert ":hidden:" in index
    for page in (
        "getting-started",
        "concepts",
        "patterns",
        "language",
        "python-api",
        "api/index",
        "ledgerwerk-integration",
        "comparisons",
    ):
        assert page in index


def test_readme_has_release_install_and_exact_quickstart() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "pip install inferlingo" in readme
    assert "--exact-only" in readme
    assert "exact unification by default" in readme
    assert 'inferlingo run examples/birds.nl "{bird} can fly?"' in readme
    assert "--semantic" in readme
    assert "inferlingo[jev]" in readme
    assert ".[dev,docs]" in readme


def test_docs_extra_is_not_a_runtime_dependency() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = metadata["project"]
    assert project["optional-dependencies"]["docs"]
    assert not any(name.startswith(("sphinx", "myst-parser")) for name in project["dependencies"])


def test_python_fences_parse() -> None:
    paths = (ROOT / "README.md", *sorted((ROOT / "docs").rglob("*.md")))
    pattern = re.compile(r"^```python[^\n]*\n(.*?)^```[ \t]*$", re.MULTILINE | re.DOTALL)
    parsed = 0
    for path in paths:
        source = path.read_text(encoding="utf-8")
        for index, match in enumerate(pattern.finditer(source), start=1):
            ast.parse(match.group(1), filename=f"{path.relative_to(ROOT)}:python-fence-{index}")
            parsed += 1
    assert parsed > 0


def test_ledgerwerk_docs_define_versioned_contracts_and_tool_roles() -> None:
    integration = (ROOT / "docs" / "ledgerwerk-integration.md").read_text(encoding="utf-8")
    comparisons = (ROOT / "docs" / "comparisons.md").read_text(encoding="utf-8")

    for contract in ("inferlingo.facts.v1", "inferlingo.run.v1", "ledgerwerk.delivery.v1"):
        assert contract in integration
    for predicate in (
        "has completed implementation",
        "has passed validation",
        "has accepted requirements",
        "has approved review",
        "has complete release notes",
        "is frozen",
        "is delivery-ready",
        "has blocker",
    ):
        assert predicate in integration
    for tool in ("InferLingo", "PyJev", "Codeprecept", "Verdictledger", "ReqLedger", "Taskledger", "Releaseledger"):
        assert tool in comparisons
    assert "not scrape terminal output" in integration
    assert "same-fact wording equivalence" in comparisons
