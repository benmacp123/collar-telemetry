"""Tests for the low-battery mark measurement."""

from datetime import datetime, timedelta, timezone

import pytest

from telemetry.analysis.battery import (
    Case,
    build_cases,
    choose,
    fix_at,
    last_fix_time,
    threshold_row,
)
from telemetry.analysis.evaluation import ALIVE, DEAD
from telemetry.core.alerts import GAP, Incident
from telemetry.core.fixes import Fix

START = datetime(2020, 5, 1, tzinfo=timezone.utc)
DAY = timedelta(days=1)
GATE = {
    "thresholds_mv": [3700.0, 3750.0, 3800.0],
    "max_found_birds": 1,
    "found_grade": "found",
    "real_silence_hours": 24,
}


class Bird:  # pylint: disable=too-few-public-methods
    """A stand-in for a scored bird, tracked for 30 days."""

    def __init__(self, deployment_id: str, label: str = ALIVE) -> None:
        """Make the bird.

        Args:
            deployment_id: Its ID.
            label: Its label.
        """
        self.deployment_id = deployment_id
        self.label = label
        self.first_fix = START
        self.last_fix = START + 30 * DAY
        self.outcome_start = START + 10 * DAY


def case(
    bird: str, voltage: float | None, kind: str = "false", found: bool = False
) -> Case:
    """A gap alert on a real silence with the given voltage and outcome."""
    return Case(bird, voltage, real=True, kind=kind, found=found, model="x")


def gap(bird: str, last: datetime, resolved: datetime | None = None) -> Incident:
    """A gap incident whose text states the given last fix, rounded down."""
    return Incident(
        incident_id=f"{bird}:gap:{last.isoformat()}",
        deployment_id=bird,
        detector=GAP,
        status="open" if resolved is None else "resolved",
        opened_at=last + 2 * DAY,
        message=f"No fix for 38 h; last fix {last:%Y-%m-%d %H:%M} UTC",
        resolved_at=resolved,
    )


def test_last_fix_time_reads_the_alert_text():
    """The stated last fix is read from the gap alert's message."""
    assert last_fix_time("No fix for 38 h; last fix 2020-05-01 20:00 UTC") == (
        START.replace(hour=20)
    )
    assert last_fix_time("Stationary: check") is None


def test_fix_at_allows_for_the_minute_rounding():
    """A fix a few seconds after the stated minute is the one meant, not the one before."""
    times = [START + timedelta(hours=19), START + timedelta(hours=20, seconds=6)]
    assert fix_at(times, START + timedelta(hours=20)) == 1
    assert fix_at(times, START) is None


def test_build_cases_splits_real_silences_from_held_back_fixes():
    """A day without fixes in the data is real; an hour's step is a held-back fix."""
    last = START + timedelta(hours=20, seconds=6)
    fixes = [
        Fix("A", last, 0.0, 0.0, voltage=3720.0),
        Fix("A", last + 2 * DAY, 0.0, 0.0, voltage=3730.0),
        Fix("B", last, 0.0, 0.0, voltage=4000.0),
        Fix("B", last + timedelta(hours=1), 0.0, 0.0),
    ]
    incidents = [gap("A", last.replace(second=0)), gap("B", last.replace(second=0))]
    cases = build_cases(
        [Bird("A"), Bird("B")], incidents, fixes, {}, {"A": "Solar GSM"}, GATE
    )
    assert [(c.real, c.voltage, c.model) for c in cases] == [
        (True, 3720.0, "Solar GSM"),
        (False, 4000.0, "unknown"),
    ]


def test_build_cases_calls_a_gap_after_the_death_true():
    """A gap alert still open after a found bird's death start is true and found."""
    last = START + 12 * DAY
    fixes = [Fix("A", last, 0.0, 0.0, voltage=3700.0)]
    cases = build_cases(
        [Bird("A", DEAD)], [gap("A", last)], fixes, {"A": "found"}, {}, GATE
    )
    assert cases[0].kind == "true" and cases[0].found and cases[0].real


def test_build_cases_refuses_a_gap_with_no_last_fix():
    """A gap alert whose text names no last fix stops the run."""
    incident = gap("A", START + DAY)
    broken = Incident(**{**incident.__dict__, "message": "No fix for 38 h"})
    with pytest.raises(ValueError):
        build_cases([Bird("A")], [broken], [Fix("A", START, 0.0, 0.0)], {}, {}, GATE)


def test_mark_is_at_or_below_the_threshold():
    """A voltage equal to the threshold is marked; no reading is never marked."""
    assert case("A", 3750.0).marked(3750.0) and not case("A", 3751.0).marked(3750.0)
    assert not case("A", None).marked(5000.0)


def test_threshold_row_counts_found_birds_not_alerts():
    """Two marked true alerts on one found bird count as one bird."""
    cases = [
        case("A", 3700.0, "true", found=True),
        case("A", 3710.0, "true", found=True),
        case("B", 3990.0),
    ]
    row = threshold_row(cases, [Bird("A", DEAD), Bird("B")], 3750.0, 30 * DAY)
    assert row["marked"] == 2 and row["marked_true"] == 2
    assert row["found_birds_marked"] == 1 and row["deaths_only_marked"] == 1
    assert row["unmarked"] == 1 and row["load_unmarked"] == 0.5
    reference = threshold_row(cases, [Bird("A", DEAD), Bird("B")], None, 30 * DAY)
    assert reference["marked"] == 0 and reference["deaths_only_marked"] == 0


def test_choose_takes_the_highest_threshold_within_the_bird_limit():
    """Each population takes the highest threshold marking at most one found bird."""
    rows = [{"threshold_mv": None, "found_birds_marked": 0}] + [
        {"threshold_mv": t, "found_birds_marked": n}
        for t, n in zip(GATE["thresholds_mv"], [0, 1, 2])
    ]
    assert choose(rows, GATE) == 3750.0
    assert choose([{"threshold_mv": 3700.0, "found_birds_marked": 2}], GATE) is None
