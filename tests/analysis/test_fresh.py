"""Tests for the fresh-set scoring in ``telemetry.analysis.fresh``."""

import importlib.util
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from telemetry.analysis import fresh
from telemetry.analysis.evaluation import ALIVE, DEAD, TUNING, Truth
from telemetry.analysis.experiment import experiment
from telemetry.core.alerts import MORTALITY, POTENTIAL_DEATH, Incident
from telemetry.core.fixes import Deployment
from telemetry.data.studies import HeldOutStudy

ROOT = Path(__file__).resolve().parents[2]
START = datetime(2015, 6, 1, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
GT = "gt:activity-count"
MW = "mw:activity-count"


def truth(deployment_id: str, label: str = ALIVE, died_hour: int = 720) -> Truth:
    """A vulture tracked for 30 days, dead from ``died_hour`` if labelled dead.

    Args:
        deployment_id: The bird.
        label: Its label.
        died_hour: Hours after START that its still period begins.

    Returns:
        The truth record.
    """
    still = START + died_hour * HOUR
    return Truth(
        deployment_id,
        "Cathartes aura",
        label,
        TUNING,
        START,
        START + 720 * HOUR,
        still,
        still,
        timedelta(hours=24),
    )


def watch(
    deployment_id: str,
    still_hour: int,
    open_hour: int,
    detector: str = MORTALITY,
    resolved_hour: int | None = 400,
) -> Incident:
    """A watch incident whose text states when the bird went still.

    Args:
        deployment_id: The bird.
        still_hour: Hours after START that the stationary run began.
        open_hour: Hours after START that the evidence ended.
        detector: The detector that raised it.
        resolved_hour: Hours after START that it resolved, or None.

    Returns:
        The incident.
    """
    still = START + still_hour * HOUR
    return Incident(
        f"{deployment_id}-{open_hour}",
        deployment_id,
        detector,
        "resolved" if resolved_hour is not None else "open",
        START + open_hour * HOUR,
        f"Stationary: check. still since {still:%Y-%m-%d %H:%M} UTC.",
        resolved_at=None if resolved_hour is None else START + resolved_hour * HOUR,
    )


def test_cue_score_counts_passing_and_undefined_by_kind():
    """Precision is over passing alerts, a value at the cut passes, and
    undefined values are kept apart."""
    cases = [("true", 1.0), ("true", 2.0), ("true", None), ("false", 0.9)]
    cases += [("false", 3.0)] * 3 + [("ambiguous", 0.1)]
    scored = fresh.cue_score(cases, 1.0)
    assert scored["true"] == {"total": 2, "undefined": 1, "passing": 1, "share": 0.5}
    assert scored["false"]["passing"] == 1 and scored["false"]["total"] == 4
    assert scored["precision"] == 0.5
    assert scored["ratio"] == 2.0
    assert scored["wilson"][0] < 0.5 < scored["wilson"][1]


def test_by_bird_load_leaves_out_excluded_contexts_and_other_birds():
    """Load counts only the scored birds' alerts outside excluded contexts."""
    birds = [truth("a"), truth("b")]
    nest = watch("a", 10, 50)
    nest = Incident(**{**nest.__dict__, "incident_id": "n", "context": "natal_nest"})
    incidents = [watch("a", 10, 50), nest, watch("z", 10, 50)]
    load = fresh.by_bird_load(
        birds, incidents, MORTALITY, experiment(), frozenset({"natal_nest"})
    )
    assert load["incidents"] == 1
    months = 2 * timedelta(days=30) / experiment().animal_month
    assert load["per_animal_month"] == pytest.approx(1 / months, abs=1e-3)


def test_flat_activity_reads_only_the_stationary_run():
    """Readings before the run or after the evidence time do not count."""
    activity = {
        "a": [
            (START + 5 * HOUR, 9.0, GT),
            (START + 12 * HOUR, 4.0, GT),
            (START + 30 * HOUR, 4.0, GT),
            (START + 60 * HOUR, 7.0, GT),
        ]
    }
    result = fresh.flat_activity_cue(
        [truth("a")], [watch("a", 10, 50)], activity, experiment()
    )
    row = result["false_alerts"][GT]
    assert (row["fired"], row["not_fired"], row["undefined"]) == (1, 0, 0)
    assert row["fired_within_one_hour"] == 0


def test_flat_activity_counts_one_pass_firings_and_undefined_apart():
    """Two readings minutes apart are flagged; one reading cannot say."""
    activity = {
        "a": [
            (START + 20 * HOUR, 3.0, MW),
            (START + 20 * HOUR + 5 * HOUR / 60, 3.0, MW),
        ],
        "b": [(START + 20 * HOUR, 3.0, MW)],
        "c": [(START + 20 * HOUR, 3.0, MW), (START + 30 * HOUR, 8.0, MW)],
    }
    birds = [truth("a"), truth("b"), truth("c")]
    incidents = [watch(b, 10, 50) for b in "abc"]
    row = fresh.flat_activity_cue(birds, incidents, activity, experiment())[
        "false_alerts"
    ]["all"]
    assert (row["fired"], row["not_fired"], row["undefined"]) == (1, 1, 1)
    assert row["fired_within_one_hour"] == 1
    assert row["firing_rate"] == 0.5


def test_flat_activity_skips_alerts_on_dead_birds():
    """An alert open after the death is counted by kind, not as a firing."""
    dead = truth("a", DEAD, died_hour=10)
    activity = {"a": [(START + 20 * HOUR, 3.0, GT), (START + 30 * HOUR, 3.0, GT)]}
    result = fresh.flat_activity_cue(
        [dead], [watch("a", 10, 50, resolved_hour=None)], activity, experiment()
    )
    assert result["alert_kinds"] == {"true": 1}
    assert not result["false_alerts"]


def test_stork_judging_rule_names_watch_load_and_clear_only():
    """Only the watch tier's load and clear time are judged per population."""
    settings = experiment()
    judged = {
        (t.alert, t.metric)
        for t in settings.targets
        if fresh.per_population(settings, t)
    }
    assert judged == {(MORTALITY, "load"), (MORTALITY, "clear_hours")}


def test_vulture_scoring_never_scores_the_escalated_tier():
    """On vultures every non-watch target is reported unvalidated (decision 10)."""
    birds = [truth("a"), truth("b", DEAD, died_hour=100)]
    incidents = [watch("a", 10, 50), watch("b", 100, 140, POTENTIAL_DEATH, None)]
    report = fresh.score_vultures(
        "v", birds, incidents, {}, experiment(), 92.5, "fresh"
    )
    for row in report["verdicts"]:
        if row["alert"] != MORTALITY:
            assert row["verdict"].startswith("unvalidated"), row
            assert row["value"] is None


def test_vulture_rate_at_mark_is_not_measured_without_carcasses():
    """With no carcass death the watch rate at the mark reads not measured."""
    report = fresh.score_vultures(
        "v", [truth("a")], [watch("a", 10, 50)], {}, experiment(), 92.5, "fresh"
    )
    rows = {(r["alert"], r["metric"]): r for r in report["verdicts"]}
    assert rows[(MORTALITY, "rate_at_mark")]["verdict"] == "not measured"
    assert rows[(MORTALITY, "load")]["verdict"] in ("met", "missed")


def test_fix_rate_verdict_misses_when_under_half_are_kept():
    """A cue keeping under half the true alerts misses whatever its precision."""
    target = next(t for t in experiment().targets if t.alert == "fix_rate")
    cue = fresh.cue_score([("true", 0.5), ("true", 2.0), ("true", 3.0)], 1.0)
    measured = fresh._measure(  # pylint: disable=protected-access
        target, {"evaluation": {}, "fix_rate": cue, "keep_share": 0.5}
    )
    assert measured["value"] == 1.0
    assert measured["verdict"].startswith("missed")


def test_load_activity_matches_tag_animal_and_window(tmp_path):
    """Readings go to the deployment whose tag, animal and dates cover them."""
    study = HeldOutStudy("t", "T", "stem", "{stem}-gps-*.csv")
    header = (
        "visible,timestamp,gt:activity-count,mw:activity-count,"
        "tag-local-identifier,individual-local-identifier\n"
    )
    rows = [
        "true,2015-06-02 00:00:00.000,5,,1,Ann\n",
        "false,2015-06-02 01:00:00.000,6,,1,Ann\n",
        "true,2015-06-02 02:00:00.000,,,1,Ann\n",
        "true,2015-06-02 03:00:00.000,,7,1,Bob\n",
        "true,2016-01-01 00:00:00.000,8,,1,Ann\n",
    ]
    (tmp_path / "stem-accessory-1.csv").write_text(header + "".join(rows))
    deployments = [
        Deployment(
            "1-Ann", "1", "Ann", "Cathartes aura", START, START + 30 * 24 * HOUR, None
        ),
        Deployment("1-Bob", "1", "Bob", "Cathartes aura", START, None, None),
    ]
    readings = study.load_activity(tmp_path, deployments)
    assert readings == {
        "1-Ann": [(START + 24 * HOUR, 5.0, GT)],
        "1-Bob": [(START + 27 * HOUR, 7.0, MW)],
    }


def _script():
    """The scoring script, loaded as a module.

    Returns:
        The ``scripts/score_fresh.py`` module.
    """
    spec = importlib.util.spec_from_file_location(
        "score_fresh", ROOT / "scripts" / "score_fresh.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_scoring_run_needs_a_reason(monkeypatch):
    """A real run without --why stops before anything is loaded."""
    monkeypatch.setattr(sys, "argv", ["score_fresh.py", "--set", "storks"])
    with pytest.raises(SystemExit):
        _script().parse_args()


def test_a_set_is_scored_only_once(tmp_path, monkeypatch):
    """Once a set's results file exists, the run refuses before replaying."""
    script = _script()
    monkeypatch.setattr(script, "FRESH_DIR", tmp_path)
    monkeypatch.setattr(script, "ROOT", tmp_path)
    (tmp_path / "acopian.json").write_text("{}")

    def never(*_args: object) -> None:
        """Fail if the run gets as far as scoring.

        Raises:
            AssertionError: Always.
        """
        raise AssertionError("scored a set already scored")

    monkeypatch.setattr(script, "score_acopian", never)
    monkeypatch.setattr(
        sys, "argv", ["score_fresh.py", "--set", "acopian", "--why", "again"]
    )
    with pytest.raises(SystemExit, match="scored once"):
        script.main()


def test_stork_figure_draws_every_target_from_the_saved_report(tmp_path):
    """The verdict figure is built from the committed results, all rows drawn."""
    report = json.loads((ROOT / "results" / "fresh" / "storks.json").read_text())
    shares, loads = fresh._figure_rows(report)  # pylint: disable=protected-access
    assert len(shares) == 4 and len(loads) == 4
    assert any(not row["met"] for row in shares)
    fresh.write_figure(report, tmp_path / "f.png")
    assert (tmp_path / "f.png").stat().st_size > 10_000
