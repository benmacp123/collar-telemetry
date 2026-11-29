"""Tests for the column pruning in ``scripts/fetch_acopian.py``."""

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def _fetch():
    """The fetch script, loaded as a module.

    Returns:
        module: ``scripts/fetch_acopian.py``.
    """
    spec = importlib.util.spec_from_file_location(
        "fetch_acopian", ROOT / "scripts" / "fetch_acopian.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_prune_keeps_named_columns_and_every_row_in_order(tmp_path: Path):
    """Pruning drops columns only: rows, their order and quoted values survive."""
    source = tmp_path / "in.csv"
    source.write_text('a,b,c\n1,"x, y",3\n4,5,6\n', encoding="utf-8")
    target = tmp_path / "out.csv"
    assert _fetch().prune(source, target, ("c", "b")) == 2
    assert target.read_text(encoding="utf-8") == 'c,b\n3,"x, y"\n6,5\n'


def test_prune_refuses_a_missing_column(tmp_path: Path):
    """A renamed upstream column fails loudly instead of writing blanks."""
    source = tmp_path / "in.csv"
    source.write_text("a,b\n1,2\n", encoding="utf-8")
    with pytest.raises(KeyError):
        _fetch().prune(source, tmp_path / "out.csv", ("a", "z"))
