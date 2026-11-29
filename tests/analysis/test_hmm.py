"""Tests for the hidden-Markov fate model spike in ``telemetry.analysis.hmm``."""

import random
from datetime import datetime, timedelta, timezone

from telemetry.analysis import hmm
from telemetry.analysis.evaluation import ALIVE, DEAD, TUNING, Truth
from telemetry.analysis.experiment import experiment
from telemetry.core.alerts import POTENTIAL_DEATH
from telemetry.core.fixes import Arrival, Fix

START = datetime(2015, 6, 1, tzinfo=timezone.utc)
HOUR = timedelta(hours=1)
DEGREE_M = 111_195.0


def truth(deployment_id: str, label: str, hours: int, died: int | None = None) -> Truth:
    """A stork tracked for ``hours`` hours, still from ``died`` if dead.

    Args:
        deployment_id: The bird.
        label: Its label.
        hours: Hours tracked.
        died: Hour its final still period begins, for a dead bird.

    Returns:
        The truth record.
    """
    still = START + (died if died is not None else hours) * HOUR
    return Truth(
        deployment_id,
        "Ciconia ciconia",
        label,
        TUNING,
        START,
        START + (hours - 1) * HOUR,
        still,
        still,
        timedelta(hours=24),
    )


def walk(deployment_id: str, hours: int, died: int | None, seed: int) -> list[Fix]:
    """Hourly fixes: moving by day, resting at night, still after ``died``.

    Args:
        deployment_id: The bird.
        hours: Hours of track.
        died: Hour from which the bird does not move, or None.
        seed: Random seed for the moves.

    Returns:
        One fix per hour.
    """
    rng = random.Random(seed)
    lat = lon = 0.0
    fixes = []
    for hour in range(hours):
        time = START + hour * HOUR
        moving = (died is None or hour < died) and 6 <= time.hour < 20
        step = rng.uniform(500, 5000) if moving else rng.uniform(0, 15)
        lat += step / DEGREE_M
        fixes.append(Fix(deployment_id, time, lat, lon))
    return fixes


def bird(deployment_id: str, label: str, hours: int, died: int | None, seed: int):
    """A labelled bird cut into hours, arriving as soon as taken.

    Args:
        deployment_id: The bird.
        label: Its label.
        hours: Hours of track.
        died: Hour of death, or None.
        seed: Random seed.

    Returns:
        (truth, hours).
    """
    fixes = walk(deployment_id, hours, died, seed)
    arrivals = [Arrival(f.timestamp, f) for f in fixes]
    readings = {
        f.timestamp: (1.0 if died is not None and i >= died else 15.0)
        for i, f in enumerate(fixes)
    }
    return (
        truth(deployment_id, label, hours, died),
        hmm.track_hours(fixes, arrivals, readings),
    )


def test_track_hours_marks_gaps_and_displacement():
    """An hour with no fix is unfixed and the next fix measures from the last."""
    fixes = [
        Fix("a", START, 0.0, 0.0),
        Fix("a", START + 2 * HOUR + timedelta(minutes=5), 0.001, 0.0),
    ]
    arrivals = [Arrival(f.timestamp + 3 * HOUR, f) for f in fixes]
    hours = hmm.track_hours(fixes, arrivals, {})
    assert [h.fixed for h in hours] == [True, False, True]
    assert hours[0].displacement_m is None
    assert 100 < hours[2].displacement_m < 120
    assert hours[1].known_at == START + 3 * HOUR
    assert hours[2].known_at == fixes[1].timestamp + 3 * HOUR


def _fitted():
    """A model fitted on a few synthetic birds.

    Returns:
        The model and the training birds.
    """
    birds = [bird(f"alive{i}", ALIVE, 24 * 20, None, i) for i in range(4)]
    birds += [bird(f"dead{i}", DEAD, 24 * 20, 24 * 12, 10 + i) for i in range(4)]
    return hmm.fit(birds, experiment()), birds


def test_death_probability_rises_after_death_and_stays_low_while_moving():
    """A new carcass track ends near certain death; a moving bird stays alive."""
    model, _ = _fitted()
    _, dead_hours = bird("x", DEAD, 24 * 20, 24 * 12, 99)
    _, alive_hours = bird("y", ALIVE, 24 * 20, None, 98)
    dead_series = hmm.filter_track(model, dead_hours)
    alive_series = hmm.filter_track(model, alive_hours)
    assert max(dead_series[: 24 * 11]) < 0.5
    assert dead_series[-1] > 0.99
    assert max(alive_series) < 0.5


def test_filter_is_causal():
    """Hours added later never change the probability at an earlier hour."""
    model, _ = _fitted()
    _, hours = bird("x", DEAD, 24 * 20, 24 * 12, 7)
    short = hmm.filter_track(model, hours[:200])
    assert hmm.filter_track(model, hours)[:200] == short


def test_episodes_open_at_the_cut_and_close_below_it():
    """An episode spans the hours at or above the cut and resolves below it."""
    _, hours = bird("x", ALIVE, 6, None, 1)
    found = hmm.episodes("x", hours, [0.1, 0.9, 0.95, 0.2, 0.9, 0.9], 0.9)
    assert len(found) == 2
    assert found[0].opened_at == hours[1].start
    assert found[0].resolved_at == hours[3].start
    assert found[1].resolved_at is None
    assert all(i.detector == POTENTIAL_DEATH for i in found)


def test_fit_birds_drops_unusable_labels_and_inferred_deaths():
    """Ambiguous birds and accelerometer-inferred deaths are not used."""
    birds = [
        truth("a", ALIVE, 10),
        truth("b", DEAD, 10, 5),
        truth("c", "ambiguous", 10),
        truth("d", DEAD, 10, 5),
    ]
    kept = hmm.fit_birds(birds, {"d": "acc-inferred"}, experiment())
    assert [t.deployment_id for t in kept] == ["a", "b"]


def _score(share: float | None, lower: float | None) -> dict:
    """A minimal ``score`` result.

    Args:
        share: Rate at the mark.
        lower: Precision Wilson lower bound.

    Returns:
        The fields ``clearly_better`` reads.
    """
    return {
        "rate": {"share": share},
        "wilson": None if lower is None else [lower, 0.9],
    }


def test_clearly_better_needs_both_the_gain_and_the_precision_bound():
    """A large rate gain fails if precision drops below the target."""
    settings = experiment()
    frozen = _score(0.35, 0.30)
    assert hmm.clearly_better(_score(0.46, 0.20), frozen, settings)
    assert not hmm.clearly_better(_score(0.44, 0.20), frozen, settings)
    assert not hmm.clearly_better(_score(0.60, 0.10), frozen, settings)
    assert not hmm.clearly_better(_score(None, 0.30), frozen, settings)


def test_displacement_alone_separates_a_carcass_from_a_moving_bird():
    """With no acceleration, stillness by day still raises P(dead)."""

    def without_acc(deployment_id, label, died, seed):
        """A bird whose hours carry no acceleration reading.

        Args:
            deployment_id: The bird.
            label: Its label.
            died: Hour of death, or None.
            seed: Random seed.

        Returns:
            (truth, hours).
        """
        fixes = walk(deployment_id, 24 * 20, died, seed)
        arrivals = [Arrival(f.timestamp, f) for f in fixes]
        return (
            truth(deployment_id, label, 24 * 20, died),
            hmm.track_hours(fixes, arrivals, {}),
        )

    birds = [without_acc(f"a{i}", ALIVE, None, i) for i in range(4)]
    birds += [without_acc(f"d{i}", DEAD, 24 * 12, 10 + i) for i in range(4)]
    model = hmm.fit(birds, experiment())
    _, dead_hours = without_acc("x", DEAD, 24 * 12, 99)
    _, alive_hours = without_acc("y", ALIVE, None, 98)
    assert hmm.filter_track(model, dead_hours)[-1] > 0.9
    assert max(hmm.filter_track(model, alive_hours)) < 0.5
