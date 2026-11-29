"""Work through the low-battery rule on the stork tuning populations.

Run with ``make battery-gate``, after ``make replay``. Uses the stork tuning
populations only, under the scenario the experiment file judges storks on,
and writes ``results/battery/battery.json``, ``results/battery/BATTERY.md``
and ``results/figures/low-battery.png``.
"""

import json
from pathlib import Path

from telemetry.analysis.acceleration import read_grades
from telemetry.analysis.battery import (
    build_cases,
    by_model,
    choose,
    figure,
    markdown,
    population_summary,
    threshold_row,
)
from telemetry.analysis.evaluation import build_truth, read_incidents, read_labels
from telemetry.analysis.experiment import experiment
from telemetry.data.movebank import read_extract_fixes
from telemetry.data.studies import STORK_GROUP, tuning_storks

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
RESULTS = ROOT / "results"
LABELS = ROOT / "data" / "labels.csv"


def main() -> None:
    """Measure each tuning population, apply the rule and write the results."""
    settings = experiment()
    gate = settings.gates["low_battery"]
    scenario = settings.scenario(STORK_GROUP)
    overrides = read_labels(LABELS)
    grades = read_grades(LABELS)
    populations = []
    # Held-out populations are not in this list, so their files are never
    # opened.
    for study in tuning_storks():
        deployments, fixes, _ = study.load(RAW)
        # The replay's fixes carry no sensor fields; the voltage comes from a
        # second read of the same parts.
        readings, _ = read_extract_fixes(
            study.event_paths(RAW), deployments, sensors=True
        )
        incidents = read_incidents(
            RESULTS / "replay" / study.slug / scenario / "incidents.jsonl"
        )
        truths = build_truth(study.slug, deployments, fixes, overrides)
        cases = build_cases(
            truths, incidents, readings, grades, study.tag_models(RAW), gate
        )
        rows = [
            threshold_row(cases, truths, threshold, settings.animal_month)
            for threshold in [None, *gate["thresholds_mv"]]
        ]
        choice = choose(rows, gate)
        populations.append(
            {
                "study": study.slug,
                "title": study.title,
                "summary": population_summary(cases),
                "rows": rows,
                "choice": choice,
                "models": by_model(cases, choice),
            }
        )
    report = {"scenario": scenario, "gate": gate, "populations": populations}
    out = RESULTS / "battery"
    out.mkdir(parents=True, exist_ok=True)
    (out / "battery.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    (out / "BATTERY.md").write_text(markdown(report), encoding="utf-8")
    figure(report, RESULTS / "figures" / "low-battery.png")
    choices = {entry["study"]: entry["choice"] for entry in populations}
    print(f"choices: {choices}; written to {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
