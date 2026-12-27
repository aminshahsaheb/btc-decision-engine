import ast
from pathlib import Path

import pytest

import src.engine as engine

ROOT = Path(__file__).resolve().parent.parent
VOTE_FILES = ("src/assessment.py", "src/decision.py", "src/planning.py", "src/engine.py")


def python_files():
    """Every python file of the repository, skipping environments and caches."""
    skip = {"venv", "node_modules", "__pycache__"}
    return sorted(
        path for path in ROOT.rglob("*.py")
        if not any(part.startswith(".") or part in skip for part in path.relative_to(ROOT).parts))


def references_to(name, tree):
    hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id == name:
            hits.append(node.lineno)
        elif isinstance(node, ast.Attribute) and node.attr == name:
            hits.append(node.lineno)
        elif isinstance(node, ast.alias) and node.name.split(".")[-1] == name:
            hits.append(getattr(node, "lineno", 0))
        elif isinstance(node, ast.FunctionDef) and node.name == name:
            hits.append(node.lineno)
    return hits


def test_the_legacy_analysis_function_is_gone():
    assert not hasattr(engine, "analyze")


def test_no_python_file_refers_to_the_legacy_function():
    found = {}
    for path in python_files():
        hits = references_to("analyze", ast.parse(path.read_text(encoding="utf-8")))
        if hits:
            found[str(path.relative_to(ROOT))] = hits
    assert found == {}


@pytest.mark.parametrize("relative", ["app.py", "panel.py", "src/scheduler.py"])
def test_every_runtime_entry_point_uses_the_single_decision_function(relative):
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    imported = {(node.module, alias.name)
                for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
    assert ("src.decision", "decide") in imported


def compares_a_derivative_value(tree):
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Compare):
            for part in [node.left, *node.comparators]:
                if (isinstance(part, ast.Subscript) and isinstance(part.slice, ast.Constant)
                        and part.slice.value in ("funding_rate", "book_imbalance")):
                    found.append(node.lineno)
    return found


@pytest.mark.parametrize("relative", VOTE_FILES)
def test_no_decision_file_compares_funding_or_order_book_values(relative):
    tree = ast.parse((ROOT / relative).read_text(encoding="utf-8"))
    assert compares_a_derivative_value(tree) == []


def test_the_detector_for_derivative_comparisons_catches_the_old_pattern():
    assert compares_a_derivative_value(ast.parse('x = deriv["funding_rate"] < 0.0005')) != []
    assert compares_a_derivative_value(ast.parse('x = 0.1 < deriv["book_imbalance"]')) != []
    assert compares_a_derivative_value(ast.parse('x = deriv["mark_price"] > 0')) == []
