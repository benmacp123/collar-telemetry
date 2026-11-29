"""The low-battery mark: which stork gap alerts follow a tag pausing on low power.

A solar tag whose battery runs low stops taking fixes until it recharges, so
the gap detector alerts on a silence that says nothing about the bird. This
module reads, for each gap alert, the battery voltage at the alert's last
fix, and works through the rule in ``config/experiment.toml`` under
``[gate.low_battery]``: which threshold, if any, each population could use
to mark alerts ``low_battery`` without hiding the deaths. The voltage is the
one the tag sent with its last fix, so it is known when the alert fires and
the mark looks at nothing later.

It also splits gap alerts into real silences, where the data themselves
hold no fix for a day, and fixes the replay's arrival scenario held back on
a simulated outage day, since only the first kind can have a battery cause.

Nothing here changes a detector; a chosen threshold is carried into core as
its own change, with a test that core marks what this module counted.
"""

import bisect
import re
import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from telemetry.analysis.evaluation import ALIVE, DEAD, Truth, classify
from telemetry.analysis.intervals import rate_bootstrap
from telemetry.core.alerts import GAP, Incident
from telemetry.core.fixes import Fix

TRUE = "true"
FALSE = "false"
LAST_FIX = re.compile(r"last fix (\d{4}-\d{2}-\d{2} \d{2}:\d{2}) UTC")
# The alert text rounds the last fix down to the minute, so the fix itself
# lies within the minute after the stated time.
ROUNDING = timedelta(minutes=1)


@dataclass(frozen=True)
class Case:
    """One gap alert and what the rule needs to know about it.

    Attributes:
        deployment_id: The bird.
        voltage: Battery voltage in mV at the alert's last fix, or None if
            the fix carried no reading.
        real: Whether the data hold no fix for the real-silence span after
            the last fix (or none ever again), rather than the fixes being
            held back by the arrival scenario.
        kind: ``true`` or ``false`` on a bird labelled dead or alive,
            otherwise None.
        found: Whether the bird's death is graded ``found``.
        model: The tag-model label, for reporting only.
    """

    deployment_id: str
    voltage: float | None
    real: bool
    kind: str | None
    found: bool
    model: str

    def marked(self, threshold: float) -> bool:
        """Whether a threshold would mark this alert ``low_battery``.

        Args:
            threshold: Voltage in mV at or below which the tag counts as low.

        Returns:
            True if the alert has a voltage and it is at or below the
            threshold.
        """
        return self.voltage is not None and self.voltage <= threshold


def last_fix_time(message: str) -> datetime | None:
    """The silence's last fix, from a gap alert's text.

    Args:
        message: A gap alert's message.

    Returns:
        The stated time (UTC, rounded down to the minute), or None if the
        text has none.
    """
    found = LAST_FIX.search(message)
    if found is None:
        return None
    return datetime.strptime(found.group(1), "%Y-%m-%d %H:%M").replace(
        tzinfo=timezone.utc
    )


def fix_at(times: list[datetime], stated: datetime) -> int | None:
    """Index of the fix an alert's rounded last-fix time refers to.

    Args:
        times: The bird's fix times, sorted.
        stated: The time the alert text gives.

    Returns:
        The index of the latest fix before the end of the stated minute, or
        None if the bird has none that early.
    """
    index = bisect.bisect_left(times, stated + ROUNDING) - 1
    return index if index >= 0 else None


def build_cases(
    truths: list[Truth],
    incidents: list[Incident],
    fixes: list[Fix],
    grades: dict[str, str],
    models: dict[str, str],
    gate: dict,
) -> list[Case]:
    """One case per gap alert in a population.

    Args:
        truths: What is known about each of the population's birds.
        incidents: Every incident its replay raised.
        fixes: The population's fixes, read with their sensor readings.
        grades: Death-label grades by deployment ID.
        models: Tag-model label by deployment ID.
        gate: The experiment file's ``[gate.low_battery]`` table.

    Returns:
        The cases, in incident order.

    Raises:
        ValueError: If a gap alert's text names no last fix, or names one
            before the bird's first fix.
    """
    tracks: dict[str, list[Fix]] = defaultdict(list)
    for fix in fixes:
        tracks[fix.deployment_id].append(fix)
    for own in tracks.values():
        own.sort(key=lambda fix: fix.timestamp)
    times = {key: [fix.timestamp for fix in own] for key, own in tracks.items()}
    by_id = {truth.deployment_id: truth for truth in truths}
    real_span = timedelta(hours=gate["real_silence_hours"])
    cases = []
    for incident in incidents:
        if incident.detector != GAP or incident.deployment_id not in by_id:
            continue
        stated = last_fix_time(incident.message)
        if stated is None:
            raise ValueError(f"no last fix in {incident.incident_id}")
        track = tracks[incident.deployment_id]
        index = fix_at(times[incident.deployment_id], stated)
        if index is None:
            raise ValueError(f"last fix before the track in {incident.incident_id}")
        following = track[index + 1] if index + 1 < len(track) else None
        real = (
            following is None
            or following.timestamp - track[index].timestamp >= real_span
        )
        truth = by_id[incident.deployment_id]
        # Ambiguous birds and tag events cannot call an alert right or wrong,
        # as in the sparse-tag split.
        kind = None
        if truth.label in (DEAD, ALIVE):
            kind = TRUE if classify(truth, incident) == TRUE else FALSE
        cases.append(
            Case(
                deployment_id=incident.deployment_id,
                voltage=track[index].voltage,
                real=real,
                kind=kind,
                found=grades.get(incident.deployment_id) == gate["found_grade"],
                model=models.get(incident.deployment_id, "unknown"),
            )
        )
    return cases


def threshold_row(
    cases: list[Case],
    truths: list[Truth],
    threshold: float | None,
    animal_month: timedelta,
) -> dict:
    """What one threshold would do to one population.

    Args:
        cases: The population's gap alerts.
        truths: The population's birds.
        threshold: Voltage in mV at or below which an alert is marked; None
            for no mark (the reference row).
        animal_month: Length of an animal-month.

    Returns:
        The threshold; alerts marked (all, on real silences, true, false);
        ``found`` birds with a true alert marked; unmarked load per
        animal-month with a by-bird 95% interval; and dead birds whose
        every true gap alert carries the mark.
    """

    def low(case: Case) -> bool:
        """Whether this row's threshold marks the case.

        Args:
            case: A gap alert.

        Returns:
            True if a threshold is set and marks it.
        """
        return threshold is not None and case.marked(threshold)

    marked = [c for c in cases if low(c)]
    unmarked = [c for c in cases if not low(c)]
    months = {
        t.deployment_id: (t.last_fix - t.first_fix) / animal_month for t in truths
    }
    total = sum(months.values())
    per_bird = [
        (
            sum(1 for c in unmarked if c.deployment_id == t.deployment_id),
            months[t.deployment_id],
        )
        for t in truths
    ]
    true_by_bird: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        if case.kind == TRUE:
            true_by_bird[case.deployment_id].append(case)
    return {
        "threshold_mv": threshold,
        "marked": len(marked),
        "marked_real": sum(1 for c in marked if c.real),
        "marked_true": sum(1 for c in marked if c.kind == TRUE),
        "marked_false": sum(1 for c in marked if c.kind == FALSE),
        "found_birds_marked": len(
            {c.deployment_id for c in marked if c.kind == TRUE and c.found}
        ),
        "unmarked": len(unmarked),
        "load_unmarked": round(len(unmarked) / total, 3) if total else None,
        "load_unmarked_by_bird": rate_bootstrap(per_bird),
        "deaths_alerted": len(true_by_bird),
        "deaths_only_marked": sum(
            1 for own in true_by_bird.values() if all(low(c) for c in own)
        ),
    }


def population_summary(cases: list[Case]) -> dict:
    """How a population's gap alerts split by cause and voltage.

    Args:
        cases: The population's gap alerts.

    Returns:
        Alert counts (all, real silences, held back, without a voltage,
        true, false) and the median voltage on real silences and on held
        back fixes.
    """

    def median(real: bool) -> float | None:
        """Median voltage over one kind of gap alert.

        Args:
            real: Real silences if True, held-back fixes if False.

        Returns:
            The median, or None if none of that kind has a voltage.
        """
        volts = [c.voltage for c in cases if c.real == real and c.voltage is not None]
        return round(statistics.median(volts)) if volts else None

    real = sum(1 for c in cases if c.real)
    return {
        "gap": len(cases),
        "real": real,
        "held_back": len(cases) - real,
        "no_voltage": sum(1 for c in cases if c.voltage is None),
        "true": sum(1 for c in cases if c.kind == TRUE),
        "false": sum(1 for c in cases if c.kind == FALSE),
        "median_mv_real": median(True),
        "median_mv_held_back": median(False),
    }


def by_model(cases: list[Case], threshold: float | None) -> list[dict]:
    """Marked share by tag-model label, for reporting only.

    Args:
        cases: The population's gap alerts.
        threshold: The population's chosen threshold, or None.

    Returns:
        One entry per label, most alerts first: the label, its gap alerts
        and how many the threshold marks.
    """
    groups: dict[str, list[Case]] = defaultdict(list)
    for case in cases:
        groups[case.model].append(case)
    return [
        {
            "model": model,
            "gap": len(own),
            "marked": sum(
                1 for c in own if threshold is not None and c.marked(threshold)
            ),
        }
        for model, own in sorted(groups.items(), key=lambda item: -len(item[1]))
    ]


def choose(rows: list[dict], gate: dict) -> float | None:
    """The threshold the decision rule picks for one population.

    Args:
        rows: The population's rows from ``threshold_row`` (the reference
            row may be among them).
        gate: The experiment file's ``[gate.low_battery]`` table.

    Returns:
        The highest threshold at which at most ``max_found_birds`` found
        birds have a true gap alert marked; None if none does.
    """
    passing = [
        row["threshold_mv"]
        for row in rows
        if row["threshold_mv"] is not None
        and row["found_birds_marked"] <= gate["max_found_birds"]
    ]
    return max(passing) if passing else None


def _interval(bounds: list[float] | None) -> str:
    """A by-bird interval for a table cell.

    Args:
        bounds: Lower and upper bound, or None.

    Returns:
        The interval as text, or a dash.
    """
    return "-" if bounds is None else f"{bounds[0]:.3f}-{bounds[1]:.3f}"


def _verdict(entry: dict) -> str:
    """One population's outcome, as a sentence.

    Args:
        entry: A population from the report.

    Returns:
        The chosen threshold, or that none passes.
    """
    choice = entry["choice"]
    if choice is None:
        return f"- **{entry['title']}: no threshold meets the rule; no mark.**"
    return f"- **{entry['title']}: {choice:g} mV.**"


def markdown(report: dict) -> str:
    """The low-battery report.

    Args:
        report: As ``scripts/battery_gate.py`` writes it: ``scenario``,
            ``gate`` and ``populations`` (each with ``title``, ``summary``,
            ``rows``, ``choice`` and ``models``).

    Returns:
        The report, as Markdown.
    """
    gate = report["gate"]
    lines = [
        "# Low-battery mark (step 3.1 (g))",
        "",
        "Generated by `scripts/battery_gate.py` (`make battery-gate`); do not edit.",
        "",
        "Stork tuning populations only, each on its own, from the "
        f"`{report['scenario']}` replay. The rule is in `config/experiment.toml`",
        "under `[gate.low_battery]` and was written before this was first run.",
        "The signal is the battery voltage at the gap alert's last fix; an alert",
        "at or below a population's threshold would be marked. True and false use",
        "the labels, on birds labelled dead or alive only. A *real silence* has no",
        f"fix in the data for {gate['real_silence_hours']} h after its last fix; the",
        "rest are fixes the arrival scenario held back on simulated outage days.",
        "",
        *(_verdict(entry) for entry in report["populations"]),
        "",
        "## Gap alerts",
        "",
        "| Population | Gap alerts | Real silences | Held back | No voltage "
        "| True | False | Median mV, real | Median mV, held back |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for entry in report["populations"]:
        s = entry["summary"]
        lines.append(
            f"| {entry['title']} | {s['gap']} | {s['real']} | {s['held_back']} "
            f"| {s['no_voltage']} | {s['true']} | {s['false']} "
            f"| {s['median_mv_real']} | {s['median_mv_held_back']} |"
        )
    lines += [
        "",
        "## Each threshold",
        "",
        "*Found birds* have a true gap alert marked: the rule allows at most",
        f"{gate['max_found_birds']} per population. *Load* is unmarked gap alerts per",
        "animal-month, with a 95% interval resampling whole birds. *Deaths only",
        "marked* are dead birds whose every true gap alert carries the mark.",
        "",
        "| Population | At or under mV | Marked (real) | True | False "
        "| Found birds | Load | Load, by bird | Deaths only marked (of alerted) |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for entry in report["populations"]:
        for row in entry["rows"]:
            threshold = row["threshold_mv"]
            lines.append(
                f"| {entry['title']} | {'none' if threshold is None else f'{threshold:g}'} "
                f"| {row['marked']} ({row['marked_real']}) | {row['marked_true']} "
                f"| {row['marked_false']} | {row['found_birds_marked']} "
                f"| {row['load_unmarked']} | {_interval(row['load_unmarked_by_bird'])} "
                f"| {row['deaths_only_marked']} ({row['deaths_alerted']}) |"
            )
    lines += [
        "",
        "## By tag-model label, at each population's choice",
        "",
        "For information only: the labels are free text and not used by the rule.",
        "",
        "| Population | Label | Gap alerts | Marked |",
        "|---|---|---|---|",
    ]
    for entry in report["populations"]:
        for group in entry["models"]:
            lines.append(
                f"| {entry['title']} | {group['model']} | {group['gap']} "
                f"| {group['marked']} |"
            )
    return "\n".join(lines) + "\n"


def figure(report: dict, path) -> None:
    """Plot unmarked gap load and found birds marked against the threshold.

    Args:
        report: As for ``markdown``.
        path: Where to save the PNG.
    """
    # pylint: disable=import-outside-toplevel
    import matplotlib

    matplotlib.use("Agg")
    from matplotlib import pyplot

    fig, (load_ax, found_ax) = pyplot.subplots(1, 2, figsize=(10, 4))
    for entry, style in zip(report["populations"], ("-o", "--s")):
        rows = [r for r in entry["rows"] if r["threshold_mv"] is not None]
        xs = [r["threshold_mv"] for r in rows]
        load_ax.plot(
            xs, [r["load_unmarked"] for r in rows], style, label=entry["title"]
        )
        found_ax.plot(
            xs, [r["found_birds_marked"] for r in rows], style, label=entry["title"]
        )
    load_ax.set(
        xlabel="Mark gap alerts at or under (mV at last fix)",
        ylabel="Unmarked gap alerts per animal-month",
        title="Gap load left unmarked",
    )
    found_ax.axhline(report["gate"]["max_found_birds"], color="grey", linestyle=":")
    found_ax.set(
        xlabel="Mark gap alerts at or under (mV at last fix)",
        ylabel="Found dead birds with a true gap alert marked",
        title="Deaths touched by the mark (rule limit dotted)",
    )
    for ax in (load_ax, found_ax):
        ax.legend()
        ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    pyplot.close(fig)
