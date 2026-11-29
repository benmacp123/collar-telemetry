"""Score a fresh held-out set once against the targets (plan step 4.2).

Two sets are fresh: the held-out stork populations and the Acopian vultures.
The caller replays a set and passes its incidents here; this module turns
them into the measures each target names, with intervals, and a verdict per
target. Which measures are judged per population and which on the pooled
set is fixed in the experiment file (``[studies.storks.judging]``) before
the run, as is the Acopian scope (decision 10: no carcass death, so only
what needs none is scored).

The cues are scored at their frozen settings only: the fix-rate cue at its
frozen variant and cut, the stork acceleration cue at its frozen threshold,
and the vulture flat-activity cue as the tag manual states it.
"""

from collections import Counter
from collections.abc import Iterable
from datetime import datetime, timedelta
from pathlib import Path

from telemetry.analysis import acceleration, fixrate
from telemetry.analysis.activity import flat_activity
from telemetry.analysis.evaluation import Truth, classify, evaluate
from telemetry.analysis.experiment import (
    CLEAR_HOURS,
    CUE_PRECISION,
    LOAD,
    RATE_AT_MARK,
    WILSON_LOWER,
    Experiment,
    Target,
)
from telemetry.analysis.intervals import rate_bootstrap, wilson
from telemetry.analysis.report import GRID, INK, SERIES, STYLE
from telemetry.analysis.report import (
    _save as save_figure,
)  # pylint: disable=protected-access
from telemetry.analysis.stork_sweep import population_row
from telemetry.core.alerts import MORTALITY, POTENTIAL_DEATH, Incident

POOLED = "pooled"
TRUE = "true"
FALSE = "false"
HOUR = timedelta(hours=1)
# Measures that need a carcass death; with none in a set they are not measured.
NEEDS_CARCASS = (RATE_AT_MARK, WILSON_LOWER, CUE_PRECISION)


def by_bird_load(
    truths: list[Truth],
    incidents: list[Incident],
    detector: str,
    settings: Experiment,
    excludes: frozenset[str] = frozenset(),
) -> dict:
    """One detector's incidents per animal-month, with a by-bird interval.

    Args:
        truths: The birds scored.
        incidents: Their incidents (others are ignored).
        detector: The detector counted.
        settings: The experiment file.
        excludes: Alert contexts left out of the count.

    Returns:
        Incidents counted, animal-months, the rate and its 95% bootstrap
        interval resampling whole birds.
    """
    ids = {t.deployment_id for t in truths}
    counts = Counter(
        i.deployment_id
        for i in incidents
        if i.detector == detector
        and i.deployment_id in ids
        and i.context not in excludes
    )
    per_bird = [
        (counts[t.deployment_id], (t.last_fix - t.first_fix) / settings.animal_month)
        for t in truths
    ]
    months = sum(m for _, m in per_bird)
    total = sum(counts.values())
    return {
        "incidents": total,
        "animal_months": round(months, 1),
        "per_animal_month": round(total / months, 3) if months else None,
        "by_bird": rate_bootstrap(per_bird),
    }


def rate_at_mark(scored: dict) -> dict:
    """A detection rate at the mark, with its Wilson interval.

    Args:
        scored: The ``mortality`` or ``potential_death`` block of an
            ``evaluate`` result.

    Returns:
        Carcass deaths, how many were flagged by the mark, the share and
        its Wilson 95% interval (None with no deaths).
    """
    deaths, share = scored["deaths"], scored["rate_at_mark"]
    hits = round(share * deaths) if share is not None else 0
    return {
        "deaths": deaths,
        "flagged": hits,
        "share": share,
        "wilson": wilson(hits, deaths) if deaths else None,
    }


def cue_score(cases: Iterable[tuple[str, float | None]], cut: float) -> dict:
    """How a frozen cue sorts watch alerts at its frozen cut.

    Args:
        cases: (kind, value) per watch alert, kind ``true`` or ``false``;
            a value of None means the cue is undefined for that alert.
        cut: The cue passes at or below this.

    Returns:
        Per kind the alerts with a value, those passing and the share
        passing; the precision among passing alerts with its Wilson 95%
        interval; and the likelihood ratio (true share over false share).
    """
    tally = {TRUE: Counter(), FALSE: Counter()}
    for kind, value in cases:
        if kind not in tally:
            continue
        if value is None:
            tally[kind]["undefined"] += 1
            continue
        tally[kind]["total"] += 1
        tally[kind]["passing"] += value <= cut
    shares = {}
    for kind, counts in tally.items():
        total = counts["total"]
        shares[kind] = {
            "total": total,
            "undefined": counts["undefined"],
            "passing": counts["passing"],
            "share": round(counts["passing"] / total, 6) if total else None,
        }
    hits, misses = shares[TRUE]["passing"], shares[FALSE]["passing"]
    passing = hits + misses
    true_share, false_share = shares[TRUE]["share"], shares[FALSE]["share"]
    return {
        "cut": cut,
        TRUE: shares[TRUE],
        FALSE: shares[FALSE],
        "precision": round(hits / passing, 6) if passing else None,
        "wilson": wilson(hits, passing) if passing else None,
        "ratio": (
            round(true_share / false_share, 3)
            if true_share is not None and false_share
            else None
        ),
    }


def fix_rate_cue(
    truths: list[Truth],
    incidents: list[Incident],
    fixes: list,
    grades: dict[str, str],
    settings: Experiment,
) -> dict:
    """The fix-rate cue at its frozen variant and cut.

    Args:
        truths: The birds scored.
        incidents: Their incidents.
        fixes: Their fixes.
        grades: Death-label grades by deployment ID.
        settings: The experiment file.

    Returns:
        ``cue_score``'s result, plus the variant's label.
    """
    variant, cut = fixrate.frozen(settings)
    cases = fixrate.build_cases("fresh", truths, incidents, fixes, grades, settings)
    scored = cue_score(((c.kind, c.values[variant]) for c in cases), cut)
    return {"variant": variant.label, **scored}


def acceleration_cue(
    truths: list[Truth],
    incidents: list[Incident],
    readings: dict[str, dict[datetime, float]],
    grades: dict[str, str],
    settings: Experiment,
) -> dict:
    """The stork acceleration cue at its frozen threshold.

    Args:
        truths: The birds scored.
        incidents: Their incidents.
        readings: Hourly acceleration by deployment ID.
        grades: Death-label grades by deployment ID.
        settings: The experiment file.

    Returns:
        ``cue_score``'s result at the frozen threshold.
    """
    cut = settings.cues["stork_acceleration"]["frozen"]["threshold"]
    cases = acceleration.build_cases(truths, incidents, readings, grades, settings)
    return cue_score(((c.kind, c.value) for c in cases), cut)


def flat_activity_cue(
    truths: list[Truth],
    incidents: list[Incident],
    activity: dict[str, list[tuple[datetime, float, str]]],
    settings: Experiment,
) -> dict:
    """How often the flat-activity cue fires on watch alerts on living birds.

    The readings counted are those inside the alert's stationary run, from
    the "still since" time its text states to the time its evidence ended.
    Each reading counts as one transmission, as the frozen rule reads. As a
    declared diagnostic, firings whose readings all fall within one hour
    (one satellite pass) are counted apart.

    Args:
        truths: The birds scored.
        incidents: Their incidents.
        activity: Activity readings by deployment ID, from ``load_activity``.
        settings: The experiment file.

    Returns:
        Per counter column and in all: false watch alerts, how many the cue
        fires on, does not fire on and cannot say, the firing rate among
        those it can say with its Wilson 95% interval, and firings within
        one hour. Alerts on birds dead at the time are counted by kind only.
    """
    by_id = {t.deployment_id: t for t in truths}
    kinds = Counter()
    tally: dict[str, Counter] = {}
    for incident in incidents:
        truth = by_id.get(incident.deployment_id)
        if incident.detector != MORTALITY or truth is None:
            continue
        kind = classify(truth, incident)
        kinds[kind] += 1
        start = fixrate.still_start(incident.message)
        if kind != FALSE or start is None:
            continue
        inside = [
            (time, count, column)
            for time, count, column in activity.get(incident.deployment_id, [])
            if start <= time <= incident.opened_at
        ]
        column = inside[0][2] if inside else "none"
        fired = flat_activity((count for _, count, _ in inside), settings)
        for key in (column, "all"):
            counts = tally.setdefault(key, Counter())
            counts["alerts"] += 1
            if fired is None:
                counts["undefined"] += 1
            elif fired:
                counts["fired"] += 1
                if inside[-1][0] - inside[0][0] < HOUR:
                    counts["fired_within_one_hour"] += 1
            else:
                counts["not_fired"] += 1
    rows = {}
    for key, counts in sorted(tally.items()):
        said = counts["fired"] + counts["not_fired"]
        rows[key] = {
            "alerts": counts["alerts"],
            "fired": counts["fired"],
            "not_fired": counts["not_fired"],
            "undefined": counts["undefined"],
            "fired_within_one_hour": counts["fired_within_one_hour"],
            "firing_rate": round(counts["fired"] / said, 6) if said else None,
            "wilson": wilson(counts["fired"], said) if said else None,
        }
    return {"alert_kinds": dict(sorted(kinds.items())), "false_alerts": rows}


def per_population(settings: Experiment, target: Target) -> bool:
    """Whether the stork judging rule judges a target on each population.

    Args:
        settings: The experiment file.
        target: The target.

    Returns:
        True if ``[studies.storks.judging]`` lists its alert and metric.
    """
    listed = settings.studies["storks"]["judging"]["per_population"]
    return {"alert": target.alert, "metric": target.metric} in listed


def _row(target: Target, unit: str, measured: dict, kind: str) -> dict:
    """One line of the verdict table.

    Args:
        target: The target.
        unit: A population slug, ``pooled`` or the study slug.
        measured: ``value``, ``interval`` and optional ``note`` and
            ``verdict`` (which replaces the target's own verdict).
        kind: The kind of set scored.

    Returns:
        The target, where it was judged, the value, interval and verdict.
    """
    value = measured.get("value")
    return {
        "tier": target.tier,
        "alert": target.alert,
        "metric": target.metric,
        "target": target.limit_text(),
        "unit": unit,
        "value": value,
        "interval": measured.get("interval"),
        "note": measured.get("note"),
        "verdict": measured.get("verdict") or target.verdict(value, kind),
    }


def _measure(target: Target, scores: dict) -> dict:
    """What one pooled or single-study score measured for a target.

    Args:
        target: The target.
        scores: ``watch_load``, ``potential_load``, ``evaluation`` and,
            for storks, ``fix_rate``.

    Returns:
        ``value`` and ``interval`` in the metric's own unit, with a
        ``note`` and own ``verdict`` where the plain comparison would mislead.
    """
    result = scores["evaluation"]
    if target.metric == LOAD:
        load = scores["watch_load" if target.alert == MORTALITY else "potential_load"]
        return {"value": load["per_animal_month"], "interval": load["by_bird"]}
    if target.metric == CLEAR_HOURS:
        clear = result["mortality_clear"]
        return {
            "value": clear["median_hours"],
            "note": f"{clear['false']} false alerts, "
            f"{clear['never_resolved']} never resolved",
        }
    if target.metric == RATE_AT_MARK:
        rate = rate_at_mark(result[target.alert])
        return {
            "value": rate["share"],
            "interval": rate["wilson"],
            "note": f"{rate['flagged']} of {rate['deaths']} carcass deaths",
        }
    if target.metric == WILSON_LOWER:
        scored = result["precision"][target.alert]
        bounds = scored["wilson"]
        return {
            "value": None if bounds is None else bounds[0],
            "interval": bounds,
            "note": f"{scored['true']} true of {scored['judged']} judged "
            f"({_value_text(WILSON_LOWER, scored['death_precision'])})",
        }
    cue = scores["fix_rate"]
    share, keep = cue[TRUE]["share"], scores["keep_share"]
    note = (
        f"keeps {cue[TRUE]['passing']} of {cue[TRUE]['total']} true alerts, "
        f"passes {cue[FALSE]['passing']} of {cue[FALSE]['total']} false"
    )
    if share is None or share < keep:
        return {
            "value": cue["precision"],
            "interval": cue["wilson"],
            "note": note,
            "verdict": "missed: keeps under half the true alerts",
        }
    return {"value": cue["precision"], "interval": cue["wilson"], "note": note}


def score_storks(
    populations: dict[str, dict],
    grades: dict[str, str],
    settings: Experiment,
    mark_hours: float | None,
    kind: str,
) -> dict:
    """Score the stork populations against every target.

    Args:
        populations: Per population slug, ``truths``, ``incidents``,
            ``fixes`` and ``acceleration`` (hourly readings by deployment).
        grades: Death-label grades by deployment ID.
        settings: The experiment file.
        mark_hours: The stork reference mark, from tuning birds only.
        kind: The kind of set scored (``fresh``, or ``tuning`` for a
            rehearsal).

    Returns:
        Per-population rows, the pooled scores and cues, and the verdict
        table.
    """
    excludes = settings.stork_load_excludes
    rows, cues = {}, {}
    for slug, data in populations.items():
        rows[slug] = population_row(data["truths"], data["incidents"], mark_hours)
        cues[slug] = {
            "fix_rate": fix_rate_cue(
                data["truths"], data["incidents"], data["fixes"], grades, settings
            ),
            "acceleration": acceleration_cue(
                data["truths"],
                data["incidents"],
                data["acceleration"],
                grades,
                settings,
            ),
        }
    truths = [t for d in populations.values() for t in d["truths"]]
    incidents = [i for d in populations.values() for i in d["incidents"]]
    fixes = [f for d in populations.values() for f in d["fixes"]]
    readings = {
        k: v for d in populations.values() for k, v in d["acceleration"].items()
    }
    pooled = {
        "evaluation": evaluate(truths, incidents, mark_hours),
        "watch_load": by_bird_load(truths, incidents, MORTALITY, settings, excludes),
        "potential_load": by_bird_load(truths, incidents, POTENTIAL_DEATH, settings),
        "fix_rate": fix_rate_cue(truths, incidents, fixes, grades, settings),
        "acceleration": acceleration_cue(truths, incidents, readings, grades, settings),
        "keep_share": settings.cues["fix_rate"]["keep_share"],
    }
    verdicts = []
    for target in settings.targets:
        if not per_population(settings, target):
            verdicts.append(_row(target, POOLED, _measure(target, pooled), kind))
            continue
        for slug, data in populations.items():
            own = {
                "evaluation": evaluate(data["truths"], data["incidents"], mark_hours),
                "watch_load": by_bird_load(
                    data["truths"], data["incidents"], MORTALITY, settings, excludes
                ),
            }
            verdicts.append(_row(target, slug, _measure(target, own), kind))
    return {
        "mark_hours": mark_hours,
        "populations": rows,
        "population_cues": cues,
        "pooled": {k: v for k, v in pooled.items() if k != "keep_share"},
        "verdicts": verdicts,
    }


def score_vultures(
    slug: str,
    truths: list[Truth],
    incidents: list[Incident],
    activity: dict[str, list[tuple[datetime, float, str]]],
    settings: Experiment,
    mark_hours: float | None,
    kind: str,
) -> dict:
    """Score a whole vulture set within decision 10's scope.

    The watch tier is measured, its rate at the mark only if the set holds
    a carcass death; the escalated tier and the fix-rate cue are reported
    unvalidated on vultures, as decision 10 settled.

    Args:
        slug: The study slug, used as the unit in the verdict table.
        truths: The birds scored.
        incidents: Their incidents.
        activity: Activity readings by deployment ID.
        settings: The experiment file.
        mark_hours: The vulture reference mark, from tuning birds only.
        kind: The kind of set scored.

    Returns:
        The evaluation, the watch load, the flat-activity cue and the
        verdict table.
    """
    scores = {
        "evaluation": evaluate(truths, incidents, mark_hours),
        "watch_load": by_bird_load(truths, incidents, MORTALITY, settings),
        "potential_load": by_bird_load(truths, incidents, POTENTIAL_DEATH, settings),
    }
    carcasses = scores["evaluation"]["mortality"]["deaths"]
    verdicts = []
    for target in settings.targets:
        if target.alert != MORTALITY:
            measured = {
                "note": "escalated tier and cues need carcass deaths",
                "verdict": "unvalidated on vultures: not scored (decision 10)",
            }
        elif target.metric in NEEDS_CARCASS and not carcasses:
            measured = {"note": "0 carcass deaths in the set"}
        else:
            measured = _measure(target, scores)
        verdicts.append(_row(target, slug, measured, kind))
    return {
        "mark_hours": mark_hours,
        "evaluation": scores["evaluation"],
        "watch_load": scores["watch_load"],
        "flat_activity": flat_activity_cue(truths, incidents, activity, settings),
        "verdicts": verdicts,
    }


def _value_text(metric: str, value: float | None) -> str:
    """A measured value in its metric's unit, as table text.

    Args:
        metric: The target's metric.
        value: The value, or None.

    Returns:
        Load to three places, hours to one, shares as percentages, or a
        dash when nothing was measured.
    """
    if value is None:
        return "–"
    if metric == LOAD:
        return f"{value:.3f}"
    if metric == CLEAR_HOURS:
        return f"{value:.1f} h"
    return f"{value:.1%}"


def _interval_text(metric: str, bounds: list[float] | None) -> str:
    """A 95% interval in its metric's unit, as table text.

    Args:
        metric: The target's metric.
        bounds: Lower and upper bound, or None.

    Returns:
        "low-high", or a dash when there is none.
    """
    if not bounds:
        return "–"
    if metric == LOAD:
        return f"{bounds[0]:.3f}-{bounds[1]:.3f}"
    return f"{bounds[0]:.1%}-{bounds[1]:.1%}"


def verdict_lines(verdicts: list[dict]) -> list[str]:
    """The verdict table as Markdown lines.

    Args:
        verdicts: Rows from ``score_storks`` or ``score_vultures``.

    Returns:
        A header and one line per row.
    """
    lines = [
        "| Tier | Metric | Judged on | Target | Measured | 95% interval | Verdict | Note |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for row in verdicts:
        lines.append(
            f"| {row['tier']} | {row['metric']} | {row['unit']} | {row['target']} | "
            f"{_value_text(row['metric'], row['value'])} | "
            f"{_interval_text(row['metric'], row['interval'])} | "
            f"{row['verdict']} | {row['note'] or ''} |"
        )
    return lines


def _cue_line(name: str, cue: dict) -> str:
    """One cue's result as a table line.

    Args:
        name: What the row covers.
        cue: A ``cue_score`` result.

    Returns:
        The line.
    """
    true, false = cue[TRUE], cue[FALSE]
    precision = "–" if cue["precision"] is None else f"{cue['precision']:.1%}"
    return (
        f"| {name} | {cue['cut']:g} | {true['passing']}/{true['total']} "
        f"({true['undefined']} undefined) | {false['passing']}/{false['total']} "
        f"({false['undefined']} undefined) | {cue['ratio'] or '–'} | {precision} | "
        f"{_interval_text(WILSON_LOWER, cue['wilson'])} |"
    )


def stork_markdown(report: dict) -> str:
    """The stork scoring report as Markdown.

    Args:
        report: ``score_storks``'s result, with ``title`` and ``kind`` added.

    Returns:
        The document.
    """
    lines = [
        f"# {report['title']}",
        "",
        f"A *{report['kind']}* set, scored by `make score-fresh` under gsm uploads "
        f"with the stork mark of {report['mark_hours']} h (median tuning carcass "
        "period). Watch load and clear time are judged per population, the rest "
        "on the populations pooled (`[studies.storks.judging]`). Load is per "
        "animal-month with a by-bird bootstrap interval; precision and rates "
        "carry Wilson intervals.",
        "",
        "## Against the targets",
        "",
        *verdict_lines(report["verdicts"]),
        "",
        "## Each population (shown, not judged beyond the table above)",
        "",
        "| Population | Birds | Animal-months | Watch load | Clear median | "
        "Carcass deaths | Flagged by the mark | Watch precision |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for slug, row in report["populations"].items():
        lines.append(
            f"| {slug} | {row['deployments']} | {row['animal_months']} | "
            f"{_value_text(LOAD, row['load_chosen'])} | "
            f"{_value_text(CLEAR_HOURS, row['clear_median_hours'])} | "
            f"{row['carcass_deaths']} | {_value_text(RATE_AT_MARK, row['rate_at_mark'])}"
            f" | {_value_text(RATE_AT_MARK, row['precision'])} |"
        )
    lines += [
        "",
        "## Cues at their frozen settings",
        "",
        "Neither cue met its tuning rule, so neither is an escalation rule; they "
        "are scored to see whether the held-out set agrees.",
        "",
        "| Cue, set | Cut | True passing | False passing | Ratio | Precision "
        "passing | Wilson 95% |",
        "|---|---|---|---|---|---|---|",
        _cue_line("Fix rate, pooled", report["pooled"]["fix_rate"]),
        _cue_line("Acceleration, pooled", report["pooled"]["acceleration"]),
    ]
    for slug, cues in report["population_cues"].items():
        lines.append(_cue_line(f"Fix rate, {slug}", cues["fix_rate"]))
        lines.append(_cue_line(f"Acceleration, {slug}", cues["acceleration"]))
    return "\n".join(lines) + "\n"


def vulture_markdown(report: dict) -> str:
    """The vulture scoring report as Markdown.

    Args:
        report: ``score_vultures``'s result, with ``title`` and ``kind``.

    Returns:
        The document.
    """
    lines = [
        f"# {report['title']}",
        "",
        f"A *{report['kind']}* set, scored by `make score-fresh` under daily "
        "satellite uploads. Decision 10 scope: the watch tier and the "
        "flat-activity cue's firing on living birds; the escalated tier is "
        "unvalidated on vultures.",
        "",
        "## Against the targets",
        "",
        *verdict_lines(report["verdicts"]),
        "",
        "## Flat-activity cue on false watch alerts",
        "",
        "Each reading inside the stationary run counts as one transmission, as "
        "the frozen rule reads; firings whose readings all fall within one hour "
        "(one satellite pass) are counted apart.",
        "",
        "| Counter | False alerts | Fired | Not fired | Cannot say | Firing rate "
        "| Wilson 95% | Fired within one hour |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for column, row in report["flat_activity"]["false_alerts"].items():
        lines.append(
            f"| {column} | {row['alerts']} | {row['fired']} | {row['not_fired']} | "
            f"{row['undefined']} | {_value_text(RATE_AT_MARK, row['firing_rate'])} | "
            f"{_interval_text(RATE_AT_MARK, row['wilson'])} | "
            f"{row['fired_within_one_hour']} |"
        )
    kinds = ", ".join(
        f"{k} {v}" for k, v in report["flat_activity"]["alert_kinds"].items()
    )
    lines += ["", f"Watch alerts by kind: {kinds}."]
    return "\n".join(lines) + "\n"


# Verdict rows drawn on the share panel, then the load panel, in this order.
SHARE_ROWS = (
    (MORTALITY, RATE_AT_MARK, "Watch: carcasses by the mark"),
    (POTENTIAL_DEATH, WILSON_LOWER, "Escalated: precision"),
    (POTENTIAL_DEATH, RATE_AT_MARK, "Escalated: carcasses by the mark"),
    ("fix_rate", CUE_PRECISION, "Fix-rate cue: precision"),
)


def _figure_rows(report: dict) -> tuple[list[dict], list[dict]]:
    """The verdict rows the figure draws, split by unit.

    Args:
        report: The stork report.

    Returns:
        Share rows (point, interval, limit, met, label) and load rows.
    """
    shares, loads = [], []
    by_key = {(r["alert"], r["metric"]): r for r in report["verdicts"]}
    for alert, metric, label in SHARE_ROWS:
        row = by_key[(alert, metric)]
        point = row["value"]
        low, high = row["interval"]
        if metric == WILSON_LOWER:
            # Draw the measured precision; the target bounds its lower end.
            point = report["pooled"]["evaluation"]["precision"][alert][
                "death_precision"
            ]
        shares.append(
            {
                "label": label,
                "point": point,
                "interval": (low, high),
                "limit": float(row["target"].split()[-1].rstrip("%")) / 100,
                "met": row["verdict"] == "met",
            }
        )
    for row in report["verdicts"]:
        if row["metric"] != LOAD:
            continue
        tier = "Watch" if row["alert"] == MORTALITY else "Escalated"
        where = "-".join(
            part.title() for part in row["unit"].removeprefix("storks-").split("-")
        )
        loads.append(
            {
                "label": f"{tier} load, {where}",
                "point": row["value"],
                "interval": tuple(row["interval"]),
                "limit": float(row["target"].split()[-1]),
                "met": row["verdict"] == "met",
            }
        )
    return shares, loads


def write_figure(report: dict, path: Path) -> None:
    """Draw the held-out stork verdicts against their targets.

    Args:
        report: The stork report.
        path: Output PNG; its folder is created if needed.
    """
    import matplotlib  # pylint: disable=import-outside-toplevel

    matplotlib.use("Agg")
    from matplotlib import pyplot  # pylint: disable=import-outside-toplevel

    pyplot.rcParams.update(STYLE)
    shares, loads = _figure_rows(report)
    figure, (left, right) = pyplot.subplots(
        1, 2, figsize=(11, 3.6), gridspec_kw={"width_ratios": [1, 1]}
    )
    panels = (
        (left, shares, "Share (95% interval)", True),
        (right, loads, "Alerts per animal-month (95% by-bird interval)", False),
    )
    for axis, rows, xlabel, percent in panels:
        for y, row in enumerate(reversed(rows)):
            colour = SERIES[0] if row["met"] else SERIES[1]
            low, high = row["interval"]
            axis.plot([low, high], [y, y], color=colour, linewidth=2)
            axis.plot(
                row["point"],
                y,
                marker="o" if row["met"] else "X",
                color=colour,
                markersize=8,
                linestyle="none",
            )
            axis.plot(
                row["limit"],
                y,
                marker="|",
                color=INK,
                markersize=16,
                markeredgewidth=2,
                linestyle="none",
            )
        axis.set_yticks(range(len(rows)))
        axis.set_yticklabels([r["label"] for r in reversed(rows)])
        axis.set_xlabel(xlabel)
        axis.set_xlim(left=0)
        if percent:
            axis.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
        axis.grid(axis="x", color=GRID)
    left.set_title(
        "Held-out storks: blue met, orange missed; bar is the target", loc="left"
    )
    figure.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    save_figure(figure, path)
    pyplot.close(figure)
