"""Run the hidden-Markov fate model spike on the stork tuning populations.

Run with ``make hmm-spike`` (plan step 4.3). Uses the stork tuning
populations only, under gsm uploads: each fold fits the model on one
population, chooses its cut there at the frozen rule's load, and scores both
rules on the other. Writes ``results/hmm/hmm.json`` and
``results/hmm/HMM.md``. The model and the decision rule are in
``config/experiment.toml`` under ``[spike.hmm]``, written before the first
run. Held-out storks are never opened.
"""

import json
from pathlib import Path

from telemetry.analysis import hmm
from telemetry.analysis.acceleration import read_grades
from telemetry.analysis.evaluation import build_truth, read_labels
from telemetry.analysis.experiment import experiment
from telemetry.analysis.stork_sweep import reference_mark
from telemetry.core.alerts import POTENTIAL_DEATH
from telemetry.data.studies import STORK_GROUP, tuning_storks
from telemetry.sim.arrival import SCENARIOS, simulate_arrival
from telemetry.sim.replay import DEFAULT_SEED, replay

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
LABELS = ROOT / "data" / "labels.csv"
OUT = ROOT / "results" / "hmm"


def load_population(study, labels: dict, grades: dict, settings) -> tuple:
    """Replay one tuning population and cut its birds into hours.

    Args:
        study: The population's study entry.
        labels: Label overrides.
        grades: Death-label grades by deployment ID.
        settings: The experiment file.

    Returns:
        The spike's ``Population`` and every truth record (for the mark).
    """
    scenario = SCENARIOS[settings.scenario(STORK_GROUP)]
    deployments, fixes, _ = study.load(RAW)
    truths = build_truth(study.slug, deployments, fixes, labels)
    kept = hmm.fit_birds(truths, grades, settings)
    ids = {t.deployment_id for t in kept}
    result = replay(deployments, fixes, scenario, DEFAULT_SEED)
    potential = [
        i
        for i in result.incidents
        if i.detector == POTENTIAL_DEATH and i.deployment_id in ids
    ]
    readings = study.load_acceleration(RAW, deployments)
    by_bird: dict[str, list] = {}
    for fix in fixes:
        by_bird.setdefault(fix.deployment_id, []).append(fix)
    birds = []
    for truth in kept:
        own = sorted(by_bird[truth.deployment_id], key=lambda f: f.timestamp)
        arrivals = simulate_arrival(own, scenario, DEFAULT_SEED)
        hours = hmm.track_hours(own, arrivals, readings.get(truth.deployment_id, {}))
        birds.append((truth, hours))
    print(f"{study.slug}: {len(birds)} birds, {len(potential)} potential deaths")
    return hmm.Population(study.slug, birds, potential), truths


def run_fold(fit_on, score_on, settings, mark: float | None) -> dict:
    """Fit on one population, choose the cut there, score on the other.

    Args:
        fit_on: The population the model is fitted and its cut chosen on.
        score_on: The population both rules are scored on.
        settings: The experiment file.
        mark: The stork reference mark.

    Returns:
        The fold's model summary, cut table, both rules' scores and verdict.
    """
    model = hmm.fit(fit_on.birds, settings)
    cut, cuts = hmm.choose_cut(model, fit_on, settings)
    frozen = hmm.score(score_on, score_on.potential, settings, mark)
    ours = (
        hmm.score(score_on, hmm.escalations(model, score_on, cut), settings, mark)
        if cut is not None
        else None
    )
    # Descriptive only, outside the rule: what the highest cut buys at its
    # higher load, so a fold with no cut low enough still says something.
    top = settings.spikes["hmm"]["cuts"][-1]
    highest = hmm.score(score_on, hmm.escalations(model, score_on, top), settings, mark)
    return {
        "fit_on": fit_on.slug,
        "scored_on": score_on.slug,
        "hazard_per_hour": model.hazard,
        "transition": model.transition,
        "cut": cut,
        "cuts": cuts,
        "frozen": frozen,
        "hmm": ours,
        "highest_cut": {"cut": top, **highest},
        "clearly_better": ours is not None
        and hmm.clearly_better(ours, frozen, settings),
    }


def _rule_cells(scored: dict | None) -> str:
    """One rule's measures as table cells.

    Args:
        scored: A ``score`` result, or None if the rule was not scored.

    Returns:
        Load, precision with its interval, and carcasses by the mark.
    """
    if scored is None:
        return "– | – | –"
    low, high = scored["wilson"] or (0.0, 0.0)
    precision = "–" if scored["precision"] is None else f"{scored['precision']:.1%}"
    rate = scored["rate"]
    share = "–" if rate["share"] is None else f"{rate['share']:.1%}"
    return (
        f"{scored['load']['per_animal_month']:.3f} | "
        f"{scored['true']}/{scored['judged']} ({precision}, {low:.1%}-{high:.1%}) | "
        f"{rate['flagged']} of {rate['deaths']} ({share})"
    )


def markdown(report: dict) -> str:
    """The spike's result as Markdown.

    Args:
        report: The spike's report.

    Returns:
        The document.
    """
    lines = [
        "# Hidden-Markov fate model spike (step 4.3)",
        "",
        "Written by `make hmm-spike` from the stork tuning populations only, "
        "under gsm uploads. Model and decision rule: `[spike.hmm]` in "
        "`config/experiment.toml`, fixed before the first run. Each fold fits "
        "on one population, picks the lowest cut whose load does not exceed "
        "`potential_death`'s there, and scores both rules on the other. "
        f"Stork mark {report['mark_hours']} h.",
        "",
        "| Fold | Cut | Rule | Load | Precision (Wilson 95%) | Carcasses by the mark |",
        "|---|---|---|---|---|---|",
    ]
    for fold in report["folds"]:
        name = f"{fold['fit_on']} → {fold['scored_on']}"
        lines.append(
            f"| {name} | – | Frozen `potential_death` | {_rule_cells(fold['frozen'])} |"
        )
        cut = "none low enough" if fold["cut"] is None else fold["cut"]
        lines.append(f"| {name} | {cut} | HMM | {_rule_cells(fold['hmm'])} |")
        top = fold["highest_cut"]
        lines.append(
            f"| {name} | {top['cut']} | HMM at the highest cut (descriptive, "
            f"outside the rule) | {_rule_cells(top)} |"
        )
    verdict = "clearly better" if report["clearly_better"] else "not clearly better"
    lines += [
        "",
        f"**Verdict: {verdict}** (rule: rate at the mark at least "
        f"{report['min_rate_gain']:.0%} higher in both folds, with the precision "
        "lower bound still above the escalated target). "
        + (
            "The held-out storks may be scored once, as a logged second look."
            if report["clearly_better"]
            else "It is not run on the held-out storks."
        ),
        "",
        "## Load at each cut on the fit population",
        "",
        "| Fold | " + " | ".join(str(c) for c in report["cuts"]) + " |",
        "|---|" + "---|" * len(report["cuts"]),
    ]
    for fold in report["folds"]:
        cells = " | ".join(f"{row['load']:.3f}" for row in fold["cuts"])
        lines.append(f"| fit on {fold['fit_on']} | {cells} |")
    return "\n".join(lines) + "\n"


def main() -> None:
    """Run both folds and write the report."""
    settings = experiment()
    labels = read_labels(LABELS)
    grades = read_grades(LABELS)
    populations, everyone = [], []
    for study in tuning_storks():
        population, truths = load_population(study, labels, grades, settings)
        populations.append(population)
        everyone += truths
    mark = reference_mark(everyone)
    first, second = populations
    folds = [
        run_fold(first, second, settings, mark),
        run_fold(second, first, settings, mark),
    ]
    report = {
        "scenario": settings.scenario(STORK_GROUP),
        "mark_hours": mark,
        "cuts": settings.spikes["hmm"]["cuts"],
        "min_rate_gain": settings.spikes["hmm"]["min_rate_gain"],
        "folds": folds,
        "clearly_better": all(fold["clearly_better"] for fold in folds),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "hmm.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (OUT / "HMM.md").write_text(markdown(report), encoding="utf-8")
    print(
        f"verdict: {'clearly better' if report['clearly_better'] else 'not clearly better'}"
    )


if __name__ == "__main__":
    main()
