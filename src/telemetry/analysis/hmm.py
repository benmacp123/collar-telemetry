"""A hidden-Markov fate model for storks: the step 4.3 spike.

Three hidden states, alive-active, alive-rest and dead, with dead absorbing.
Each stork's track is cut into hours and filtered forward, so the
probability of death at an hour uses only what was known by then. The model
is fitted supervised from the labels, and every setting and the rule that
decides whether it beats the frozen ``potential_death`` escalation are in
``config/experiment.toml`` under ``[spike.hmm]``, written before the first run.

A filter of this kind is the standard way to combine several weak signals
over time: each hour multiplies in how likely its observations are under
each state, and the transition matrix says how long a state tends to last.
Its weakness here is known in advance: the hours are treated as independent
given the state, so a long rest piles up evidence for death the way a
carcass would.
"""

import bisect
import math
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime, timedelta

from telemetry.analysis.evaluation import ALIVE, DEAD, Truth, evaluate
from telemetry.analysis.experiment import WILSON_LOWER, Experiment
from telemetry.analysis.fresh import by_bird_load, rate_at_mark
from telemetry.core.alerts import POTENTIAL_DEATH, RESOLVED, OPEN, Incident
from telemetry.core.fixes import Arrival, Fix
from telemetry.core.geo import haversine_m

HOUR = timedelta(hours=1)
ACTIVE, REST, DEAD_STATE = 0, 1, 2
STATES = (ACTIVE, REST, DEAD_STATE)
HOURS_OF_DAY = 24


@dataclass(frozen=True)
class Hour:
    """What one hour of a track shows.

    Attributes:
        start: The hour's start (UTC).
        fixed: Whether a fix was taken in the hour.
        displacement_m: Distance from the previous fix to the hour's first
            fix; None with no fix in the hour or none before it.
        acceleration: The hour's acc ``spread_median``, or None.
        known_at: When the hour's data had all arrived: the latest arrival
            of any fix up to the hour's end. None before the first arrival.
    """

    start: datetime
    fixed: bool
    displacement_m: float | None
    acceleration: float | None
    known_at: datetime | None


def _bin(value: float, edges: list[float]) -> int:
    """The bin a value falls in.

    Args:
        value: The value.
        edges: Upper edges in rising order; the last bin is open.

    Returns:
        The bin index, from 0 to ``len(edges)``.
    """
    return bisect.bisect_left(edges, value)


def _floor(time: datetime) -> datetime:
    """The start of the hour a time falls in.

    Args:
        time: A time.

    Returns:
        The time with minutes and smaller units cleared.
    """
    return time.replace(minute=0, second=0, microsecond=0)


def track_hours(
    fixes: list[Fix],
    arrivals: list[Arrival],
    readings: dict[datetime, float],
) -> list[Hour]:
    """Cut one bird's track into hours.

    Args:
        fixes: The bird's fixes, in time order.
        arrivals: Their arrivals under the scenario, duplicates included.
        readings: Hourly acceleration by hour start.

    Returns:
        One ``Hour`` per hour from the first fix to the last.
    """
    if not fixes:
        return []
    first_arrival: dict[datetime, datetime] = {}
    for arrival in arrivals:
        stamp = arrival.fix.timestamp
        if stamp not in first_arrival or arrival.time < first_arrival[stamp]:
            first_arrival[stamp] = arrival.time
    by_hour: dict[datetime, Fix] = {}
    previous: dict[datetime, Fix | None] = {}
    last = None
    for fix in fixes:
        hour = _floor(fix.timestamp)
        if hour not in by_hour:
            by_hour[hour] = fix
            previous[hour] = last
        last = fix
    hours = []
    known = None
    index = 0
    hour = _floor(fixes[0].timestamp)
    end = _floor(fixes[-1].timestamp)
    while hour <= end:
        # Fold in every fix taken before this hour ends.
        while index < len(fixes) and fixes[index].timestamp < hour + HOUR:
            arrived = first_arrival.get(fixes[index].timestamp)
            if arrived is not None and (known is None or arrived > known):
                known = arrived
            index += 1
        fix = by_hour.get(hour)
        before = previous.get(hour)
        hours.append(
            Hour(
                hour,
                fix is not None,
                (
                    haversine_m(before.lat, before.lon, fix.lat, fix.lon)
                    if fix is not None and before is not None
                    else None
                ),
                readings.get(hour),
                known,
            )
        )
        hour += HOUR
    return hours


@dataclass(frozen=True)
class Model:
    """A fitted model.

    Attributes:
        hazard: Chance per hour that a living bird dies.
        transition: Chance of moving from one alive state to each, by
            state (rows ``ACTIVE`` and ``REST``).
        start_rest: Chance a track begins at rest.
        fix_alive: Chance of a fix by UTC hour of day, alive.
        fix_dead: The same, dead.
        displacement: Bin probabilities of the displacement, by state.
        acceleration: Bin probabilities of the acceleration, by state.
        displacement_bins: Bin edges, metres.
        acceleration_bins: Bin edges.
    """

    hazard: float
    transition: tuple[tuple[float, float], tuple[float, float]]
    start_rest: float
    fix_alive: tuple[float, ...]
    fix_dead: tuple[float, ...]
    displacement: tuple[tuple[float, ...], ...]
    acceleration: tuple[tuple[float, ...], ...]
    displacement_bins: tuple[float, ...]
    acceleration_bins: tuple[float, ...]


def fit_birds(truths: list[Truth], grades: dict[str, str], settings: Experiment):
    """The birds a model may be fitted on and scored on.

    Args:
        truths: Every bird of a population.
        grades: Death-label grades by deployment ID.
        settings: The experiment file.

    Returns:
        The birds labelled dead or alive whose death is not graded in
        ``excluded_grades``.
    """
    excluded = settings.spikes["hmm"]["excluded_grades"]
    return [
        t
        for t in truths
        if t.label in (DEAD, ALIVE) and grades.get(t.deployment_id) not in excluded
    ]


def _alive_state(hour: Hour, rest_m: float) -> int | None:
    """Which alive state an hour shows, if it has a displacement.

    Args:
        hour: The hour.
        rest_m: Displacement under which the hour counts as rest.

    Returns:
        ``REST`` or ``ACTIVE``, or None with no displacement.
    """
    if hour.displacement_m is None:
        return None
    return REST if hour.displacement_m < rest_m else ACTIVE


def _normalise(counts: Iterable[float]) -> tuple[float, ...]:
    """Counts as probabilities.

    Args:
        counts: Non-negative counts, not all zero.

    Returns:
        Each count over their sum.
    """
    values = list(counts)
    total = sum(values)
    return tuple(v / total for v in values)


def fit(birds: list[tuple[Truth, list[Hour]]], settings: Experiment) -> Model:
    """Fit the model from labelled hours.

    Args:
        birds: (truth, hours) per bird, already restricted by ``fit_birds``.
        settings: The experiment file.

    Returns:
        The fitted model.
    """
    spec = settings.spikes["hmm"]
    rest_m, prior = spec["rest_m"], spec["pseudocount"]
    d_edges, a_edges = spec["displacement_bins_m"], spec["acceleration_bins"]
    displacement = [[prior] * (len(d_edges) + 1) for _ in STATES]
    acceleration = [[prior] * (len(a_edges) + 1) for _ in STATES]
    fixed = {s: [prior] * HOURS_OF_DAY for s in ("alive", "dead")}
    unfixed = {s: [prior] * HOURS_OF_DAY for s in ("alive", "dead")}
    moves = [[prior, prior], [prior, prior]]
    starts = Counter({ACTIVE: prior, REST: prior})
    started: set[str] = set()
    alive_hours, deaths = 0, 0
    for truth, hours in birds:
        dead_from = (
            _floor(truth.still_start) if truth.label == DEAD and truth.carcass else None
        )
        deaths += dead_from is not None
        last_state = None
        for hour in hours:
            dead = dead_from is not None and hour.start >= dead_from
            side = "dead" if dead else "alive"
            (fixed if hour.fixed else unfixed)[side][hour.start.hour] += 1
            if dead:
                state = DEAD_STATE
            else:
                alive_hours += 1
                state = _alive_state(hour, rest_m)
                if state is not None:
                    if truth.deployment_id not in started:
                        starts[state] += 1
                        started.add(truth.deployment_id)
                    if last_state is not None:
                        moves[last_state][state] += 1
                last_state = state if hour.fixed else None
            if state is None:
                continue
            if hour.displacement_m is not None:
                displacement[state][_bin(hour.displacement_m, d_edges)] += 1
            if hour.acceleration is not None:
                acceleration[state][_bin(hour.acceleration, a_edges)] += 1
    return Model(
        hazard=deaths / alive_hours if alive_hours else 0.0,
        transition=tuple(_normalise(row) for row in moves),
        start_rest=starts[REST] / (starts[REST] + starts[ACTIVE]),
        fix_alive=tuple(f / (f + u) for f, u in zip(fixed["alive"], unfixed["alive"])),
        fix_dead=tuple(f / (f + u) for f, u in zip(fixed["dead"], unfixed["dead"])),
        displacement=tuple(_normalise(row) for row in displacement),
        acceleration=tuple(_normalise(row) for row in acceleration),
        displacement_bins=tuple(d_edges),
        acceleration_bins=tuple(a_edges),
    )


def _likelihood(model: Model, hour: Hour, state: int) -> float:
    """How likely an hour's observations are under one state.

    Args:
        model: The fitted model.
        hour: The hour.
        state: The state.

    Returns:
        The product of the fix-presence, displacement and acceleration
        probabilities; a missing observation contributes nothing.
    """
    table = model.fix_dead if state == DEAD_STATE else model.fix_alive
    chance = table[hour.start.hour]
    value = chance if hour.fixed else 1.0 - chance
    if hour.displacement_m is not None:
        value *= model.displacement[state][
            _bin(hour.displacement_m, list(model.displacement_bins))
        ]
    if hour.acceleration is not None:
        value *= model.acceleration[state][
            _bin(hour.acceleration, list(model.acceleration_bins))
        ]
    return value


def filter_track(model: Model, hours: list[Hour]) -> list[float]:
    """The probability the bird is dead at each hour, forward only.

    Args:
        model: The fitted model.
        hours: The bird's hours, in order.

    Returns:
        P(dead) after each hour's observations, one per hour.
    """
    belief = [1.0 - model.start_rest, model.start_rest, 0.0]
    (aa, ar), (ra, rr) = model.transition
    survive = 1.0 - model.hazard
    series = []
    for index, hour in enumerate(hours):
        if index:
            active, rest, dead = belief
            belief = [
                survive * (active * aa + rest * ra),
                survive * (active * ar + rest * rr),
                dead + model.hazard * (active + rest),
            ]
        belief = [b * _likelihood(model, hour, s) for b, s in zip(belief, STATES)]
        total = sum(belief)
        if total <= 0.0 or math.isnan(total):
            # No state explains the hour; keep the prediction rather than fail.
            belief = [1 / 3] * 3
            total = 1.0
        belief = [b / total for b in belief]
        series.append(belief[DEAD_STATE])
    return series


def episodes(
    deployment_id: str, hours: list[Hour], series: list[float], cut: float
) -> list[Incident]:
    """Escalation episodes: runs of hours with P(dead) at or above the cut.

    Args:
        deployment_id: The bird.
        hours: Its hours.
        series: P(dead) per hour, from ``filter_track``.
        cut: The escalation cut.

    Returns:
        One ``potential_death`` incident per episode, opened at its first
        hour, raised when that hour's data had arrived, and resolved at the
        first hour below the cut (still open at the end of the track).
    """
    found = []
    opened = None
    for hour, chance in zip(hours, series):
        if opened is None and chance >= cut:
            opened = hour
        elif opened is not None and chance < cut:
            found.append((opened, hour.start))
            opened = None
    if opened is not None:
        found.append((opened, None))
    return [
        Incident(
            f"{deployment_id}:hmm:{start.start.isoformat()}",
            deployment_id,
            POTENTIAL_DEATH,
            OPEN if end is None else RESOLVED,
            start.start,
            "HMM fate model: P(dead) at or above the cut",
            resolved_at=end,
            raised_at=start.known_at or start.start,
        )
        for start, end in found
    ]


@dataclass(frozen=True)
class Population:
    """One tuning population, ready for the spike.

    Attributes:
        slug: The population's slug.
        birds: (truth, hours) for each bird ``fit_birds`` keeps.
        potential: The frozen rule's ``potential_death`` incidents on them.
    """

    slug: str
    birds: list[tuple[Truth, list[Hour]]]
    potential: list[Incident]

    @property
    def truths(self) -> list[Truth]:
        """The population's scored birds.

        Returns:
            Their truth records, in order.
        """
        return [truth for truth, _ in self.birds]


def escalations(model: Model, population: Population, cut: float) -> list[Incident]:
    """Every HMM escalation episode on a population at one cut.

    Args:
        model: The fitted model.
        population: The population.
        cut: The escalation cut.

    Returns:
        The episodes, as ``potential_death`` incidents.
    """
    found = []
    for truth, hours in population.birds:
        series = filter_track(model, hours)
        found += episodes(truth.deployment_id, hours, series, cut)
    return found


def score(
    population: Population,
    incidents: list[Incident],
    settings: Experiment,
    mark_hours: float | None,
) -> dict:
    """One rule's escalated-tier measures on a population.

    Args:
        population: The population scored.
        incidents: The rule's ``potential_death`` incidents.
        settings: The experiment file.
        mark_hours: The stork reference mark.

    Returns:
        Load with its by-bird interval, precision counts with the Wilson
        interval, and carcass deaths flagged by the mark.
    """
    truths = population.truths
    result = evaluate(truths, incidents, mark_hours)
    scored = result["precision"][POTENTIAL_DEATH]
    return {
        "load": by_bird_load(truths, incidents, POTENTIAL_DEATH, settings),
        "true": scored["true"],
        "judged": scored["judged"],
        "precision": scored["death_precision"],
        "wilson": scored["wilson"],
        "rate": rate_at_mark(result[POTENTIAL_DEATH]),
    }


def choose_cut(
    model: Model, population: Population, settings: Experiment
) -> tuple[float | None, list[dict]]:
    """The lowest cut whose load does not exceed the frozen rule's.

    Args:
        model: The model fitted on this population.
        population: The fit population.
        settings: The experiment file.

    Returns:
        The chosen cut (None if no cut is low enough in load) and, per cut,
        its episode count and load.
    """
    limit = by_bird_load(
        population.truths, population.potential, POTENTIAL_DEATH, settings
    )["per_animal_month"]
    series = {t.deployment_id: filter_track(model, h) for t, h in population.birds}
    rows, chosen = [], None
    for cut in settings.spikes["hmm"]["cuts"]:
        found = []
        for truth, hours in population.birds:
            found += episodes(
                truth.deployment_id, hours, series[truth.deployment_id], cut
            )
        load = by_bird_load(population.truths, found, POTENTIAL_DEATH, settings)
        rows.append(
            {"cut": cut, "episodes": len(found), "load": load["per_animal_month"]}
        )
        if chosen is None and load["per_animal_month"] <= limit:
            chosen = cut
    return chosen, rows


def clearly_better(hmm: dict, frozen: dict, settings: Experiment) -> bool:
    """Whether the HMM clearly beats the frozen rule on one fold.

    Args:
        hmm: The HMM's ``score`` on the scored population.
        frozen: The frozen rule's ``score`` on the same population.
        settings: The experiment file.

    Returns:
        True if its rate at the mark is at least ``min_rate_gain`` higher
        and its precision Wilson lower bound meets the escalated target.
    """
    gain = settings.spikes["hmm"]["min_rate_gain"]
    bound = next(
        t
        for t in settings.targets
        if t.alert == POTENTIAL_DEATH and t.metric == WILSON_LOWER
    )
    ours, theirs = hmm["rate"]["share"], frozen["rate"]["share"]
    lower = hmm["wilson"][0] if hmm["wilson"] else None
    return (
        ours is not None
        and theirs is not None
        and ours >= theirs + gain
        and lower is not None
        and bound.met(lower)
    )
