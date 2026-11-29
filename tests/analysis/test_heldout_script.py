"""Tests for ``scripts/check_heldout.py``: it must never raise an alert."""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_heldout.py"

# Any of these would let the check run a detector and so look at the set.
FORBIDDEN = ("telemetry.core.detectors", "telemetry.core.stream", "telemetry.sim")


def _imports(path: Path) -> set[str]:
    """Every module a file imports, by full dotted name.

    Args:
        path: The Python file.

    Returns:
        The imported module names.
    """
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
    return names


def test_check_imports_no_detector_or_replay():
    """The held-out load check reads and labels only; it cannot replay."""
    for name in _imports(SCRIPT):
        assert not name.startswith(FORBIDDEN), name
