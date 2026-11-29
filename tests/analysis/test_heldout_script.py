"""Tests for ``scripts/check_heldout.py``: it must never raise an alert."""

import ast
import importlib
import importlib.util
import inspect
import json
import shutil
import sys
from collections.abc import Callable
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


# The modules whose code raises or judges alerts. A behaviour test patches
# every function and detector method in them, because an import check alone
# misses a detector reached through another module (evaluation imports
# replay and geofence code).
ALERTING_MODULES = (
    "telemetry.core.detectors.gap",
    "telemetry.core.detectors.geofence",
    "telemetry.core.detectors.mortality",
    "telemetry.core.detectors.movement",
    "telemetry.core.stream",
    "telemetry.sim.replay",
    "telemetry.sim.synthetic",
)

# Rows kept from each event and accessory part: enough to load one bird.
FIXTURE_ROWS = 200


def _check_script():
    """The held-out check script, loaded as a module.

    Returns:
        The ``scripts/check_heldout.py`` module.
    """
    spec = importlib.util.spec_from_file_location("check_heldout", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _tripwire(name: str) -> Callable[..., None]:
    """A stand-in that fails the test if anything calls it.

    Args:
        name: The patched callable's dotted name, for the failure message.

    Returns:
        A function that raises whatever it is called with.
    """

    def tripped(*_args: object, **_kwargs: object) -> None:
        """Raise, since the held-out check must never reach alerting code.

        Raises:
            AssertionError: Always.
        """
        raise AssertionError(f"held-out check called {name}")

    return tripped


def _alerting_targets() -> list[tuple[object, str, str]]:
    """Every alerting callable, with each place a module binds it by name.

    Returns:
        (owner, attribute, dotted name) triples to patch: functions and
        classes' ``on_fix``/``on_tick`` and other methods in the alerting
        modules, and any other loaded ``telemetry`` module attribute that
        is the same function (a ``from ... import`` binding).
    """
    originals = {}
    targets = []
    for module_name in ALERTING_MODULES:
        module = importlib.import_module(module_name)
        for attr, value in vars(module).items():
            if getattr(value, "__module__", None) != module_name:
                continue
            if inspect.isfunction(value):
                originals[id(value)] = f"{module_name}.{attr}"
                targets.append((module, attr, f"{module_name}.{attr}"))
            elif inspect.isclass(value):
                for method, member in vars(value).items():
                    if inspect.isfunction(member) and not method.startswith("__"):
                        targets.append((value, method, f"{attr}.{method}"))
                targets.append((value, "__init__", f"{attr}.__init__"))
    for module_name, module in list(sys.modules.items()):
        if not module_name.startswith("telemetry") or module_name in ALERTING_MODULES:
            continue
        for attr, value in vars(module).items():
            if id(value) in originals:
                targets.append((module, attr, originals[id(value)]))
    return targets


def _fixture_raw(raw: Path) -> Path:
    """A raw directory holding the study's reference file and part heads.

    Args:
        raw: Where to build it.

    Returns:
        The directory, with the first rows of each event and accessory part.
    """
    from telemetry.data.studies import ACOPIAN

    real = ROOT / "data" / "raw"
    raw.mkdir()
    shutil.copy(ACOPIAN.reference_path(real), raw)
    for path in ACOPIAN.event_paths(real) + ACOPIAN.accessory_paths(real):
        with open(path, encoding="utf-8") as source:
            head = [line for _, line in zip(range(FIXTURE_ROWS + 1), source)]
        (raw / path.name).write_text("".join(head), encoding="utf-8")
    return raw


def test_check_runs_with_every_detector_tripwired(tmp_path, monkeypatch):
    """The held-out check loads and labels the set without calling any
    detector, stream or replay code, however it is reached."""
    script = _check_script()
    monkeypatch.setattr(script, "RAW", _fixture_raw(tmp_path / "raw"))
    monkeypatch.setattr(script, "OUTPUT", tmp_path / "heldout.json")
    monkeypatch.setattr(script, "ROOT", tmp_path)
    targets = _alerting_targets()
    assert len(targets) > 20
    for owner, attr, name in targets:
        monkeypatch.setattr(owner, attr, _tripwire(name))

    script.main()

    result = json.loads((tmp_path / "heldout.json").read_text(encoding="utf-8"))
    assert result["fixes"] > 0
