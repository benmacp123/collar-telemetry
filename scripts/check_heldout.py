"""Check that the held-out Acopian vultures load, without raising any alert.

Run with ``make heldout-check``. Reads only files in data/raw/ and writes
``results/heldout/acopian-vultures.json`` (committed): what loaded, what
was dropped, which deployments the labels and the end-of-track rule call
dead, and how many of those are carcass deaths, the cases the escalated
tier is scored on. It imports no detector and no replay code, so it can
say how many carcasses the set holds without a single alert being raised:
the study stays unseen until the scoring run (step 4.2).
"""

import csv
import json
from collections import Counter
from pathlib import Path

from telemetry.analysis.evaluation import DEAD, build_truth, read_labels
from telemetry.analysis.experiment import experiment
from telemetry.data.studies import ACOPIAN

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
LABELS = ROOT / "data" / "labels.csv"
OUTPUT = ROOT / "results" / "heldout" / f"{ACOPIAN.slug}.json"

ACTIVITY_COLUMNS = ("gt:activity-count", "mw:activity-count")

# Below this many carcass deaths the escalated tier cannot be validated on
# the set (plan step 4.1), so the check says so up front.
MIN_CARCASSES = 5


def accessory_counts(paths: list[Path]) -> dict:
    """Count the accessory rows and the activity readings they carry.

    Args:
        paths: The accessory parts.

    Returns:
        Rows read, rows Movebank marks not visible, non-blank readings per
        activity column, and deployments-by-tag that carry any reading.
    """
    rows = hidden = 0
    readings = Counter()
    tags = set()
    for path in paths:
        with open(path, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                rows += 1
                if row["visible"].strip().lower() == "false":
                    hidden += 1
                    continue
                for column in ACTIVITY_COLUMNS:
                    if row[column].strip():
                        readings[column] += 1
                        tags.add(row["tag-local-identifier"].strip())
    return {
        "rows": rows,
        "not_visible": hidden,
        "activity_readings": {c: readings[c] for c in ACTIVITY_COLUMNS},
        "tags_with_activity": len(tags),
    }


def main() -> None:
    """Load the study, build its truth records and write the check."""
    settings = experiment()
    if not settings.is_fresh(ACOPIAN.group, ACOPIAN.split):
        raise SystemExit(f"{ACOPIAN.slug} is not marked fresh; nothing to guard")
    deployments, fixes, report = ACOPIAN.load(RAW)
    truths = build_truth(ACOPIAN.slug, deployments, fixes, read_labels(LABELS))
    dead = [t for t in truths if t.label == DEAD]
    carcasses = [t for t in dead if t.carcass]
    models = ACOPIAN.tag_models(RAW)
    taxa = {d.deployment_id: d.taxon for d in deployments}

    result = {
        "study": ACOPIAN.slug,
        "scenario": settings.scenario(ACOPIAN.slug),
        "deployments": len(deployments),
        "deployments_with_fixes": len(truths),
        "fixes": len(fixes),
        "dropped": vars(report),
        "fixes_by_taxon": dict(
            sorted(Counter(taxa[f.deployment_id] for f in fixes).items())
        ),
        "labels": dict(sorted(Counter(t.label for t in truths).items())),
        "dead": [
            {
                "deployment": t.deployment_id,
                "taxon": t.taxon,
                "tag_model": models.get(t.deployment_id, "unknown"),
                "final_still_hours": round(
                    (t.last_fix - t.still_start).total_seconds() / 3600, 1
                ),
                "carcass": t.carcass,
            }
            for t in dead
        ],
        "carcass_deaths": len(carcasses),
        "validatable": len(carcasses) >= MIN_CARCASSES,
        "accessory": accessory_counts(ACOPIAN.accessory_paths(RAW)),
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(
        f"{ACOPIAN.slug}: {result['fixes']} fixes, {len(dead)} dead, "
        f"{len(carcasses)} carcass deaths -> {OUTPUT.relative_to(ROOT)}"
    )


if __name__ == "__main__":
    main()
