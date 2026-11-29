"""Score one fresh held-out set once against the targets (plan step 4.2).

Run with ``make score-fresh SET=storks WHY="..."`` or ``SET=acopian``. It
replays the set in memory under its scenario, scores it with
``telemetry.analysis.fresh``, writes ``results/fresh/<set>.json`` and
``results/fresh/<SET>.md``, keeps the incidents (git-ignored) under
``results/fresh/<study>/incidents.jsonl``, and appends one look to
``results/LOOKS.md``. A set is scored once: the run refuses if the set's
results file already exists.

``--rehearse DIR`` runs the same path on the matching tuning set instead
(the stork tuning populations, or the tuning vultures), writes into DIR and
logs nothing, so the path can be checked against the tuning results already
published without opening a held-out file.
"""

import argparse
import json
import subprocess
from datetime import date
from pathlib import Path

from telemetry.analysis import fresh
from telemetry.analysis.acceleration import read_grades
from telemetry.analysis.evaluation import (
    TUNING,
    build_truth,
    read_labels,
    reference_mark,
)
from telemetry.analysis.experiment import experiment
from telemetry.analysis.stork_sweep import reference_mark as stork_mark
from telemetry.data.studies import ACOPIAN, STORK_GROUP, STORKS, STUDIES, tuning_storks
from telemetry.sim.arrival import SCENARIOS
from telemetry.sim.replay import DEFAULT_SEED, replay

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
LABELS = ROOT / "data" / "labels.csv"
RESULTS = ROOT / "results"
FRESH_DIR = RESULTS / "fresh"
LOOKS = RESULTS / "LOOKS.md"
FIGURE = RESULTS / "figures" / "storks-fresh-targets.png"
SOURCE_PATHS = ("src", "scripts", "data", "config", "Makefile", "pyproject.toml")
SETS = ("storks", "acopian")


def parse_args() -> argparse.Namespace:
    """Read the command line.

    Returns:
        The set, the reason for the look and the rehearsal directory.

    Raises:
        SystemExit: If a real run gives no reason.
    """
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--set", choices=SETS, required=True)
    parser.add_argument("--why", default="", help="why this set is scored now")
    parser.add_argument(
        "--rehearse",
        type=Path,
        help="run on the matching tuning set, write here, log nothing",
    )
    parser.add_argument(
        "--render",
        action="store_true",
        help="rewrite the set's Markdown from its saved results; no scoring",
    )
    args = parser.parse_args()
    if args.rehearse is None and not args.render and not args.why.strip():
        parser.error("a scoring run needs --why: say why the set is scored now")
    return args


def commit_label() -> str:
    """The commit being scored, as the look log records it.

    Returns:
        The short commit hash, with a note when the inputs under
        ``SOURCE_PATHS`` have uncommitted changes.
    """
    head = subprocess.run(
        ["git", "rev-parse", "--short", "HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    changes = subprocess.run(
        ["git", "status", "--porcelain", "--", *SOURCE_PATHS],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    return f"{head} plus uncommitted changes" if changes else head


def write_incidents(out: Path, slug: str, incidents: list) -> None:
    """Keep a replay's incidents for later reading.

    Args:
        out: The output directory.
        slug: The study slug.
        incidents: The replay's incidents.
    """
    folder = out / slug
    folder.mkdir(parents=True, exist_ok=True)
    with open(folder / "incidents.jsonl", "w", encoding="utf-8") as handle:
        for incident in incidents:
            handle.write(json.dumps(incident.to_dict()) + "\n")


def stork_mark_hours(labels: dict) -> float | None:
    """The stork reference mark, from the tuning populations only.

    Args:
        labels: Label overrides.

    Returns:
        The median tuning carcass period in hours.
    """
    truths = []
    for study in tuning_storks():
        deployments, fixes, _ = study.load(RAW)
        truths += build_truth(study.slug, deployments, fixes, labels)
    return stork_mark(truths)


def score_storks(rehearse: bool, out: Path, kind: str) -> dict:
    """Replay and score the held-out (or, rehearsing, tuning) storks.

    Args:
        rehearse: Whether to use the tuning populations instead.
        out: Where incidents are kept.
        kind: The kind of set, for the verdicts.

    Returns:
        The report.
    """
    settings = experiment()
    labels = read_labels(LABELS)
    scenario = SCENARIOS[settings.scenario(STORK_GROUP)]
    chosen = (
        tuning_storks()
        if rehearse
        else [s for s in STORKS if settings.is_fresh(s.group, s.split)]
    )
    populations = {}
    for study in chosen:
        deployments, fixes, _ = study.load(RAW)
        result = replay(deployments, fixes, scenario, DEFAULT_SEED)
        write_incidents(out, study.slug, result.incidents)
        populations[study.slug] = {
            "truths": build_truth(study.slug, deployments, fixes, labels),
            "incidents": result.incidents,
            "fixes": fixes,
            "acceleration": study.load_acceleration(RAW, deployments),
        }
        print(f"{study.slug}: {len(result.incidents)} incidents")
    report = fresh.score_storks(
        populations, read_grades(LABELS), settings, stork_mark_hours(labels), kind
    )
    title = "Held-out storks" if not rehearse else "Stork tuning populations"
    return {"set": "storks", "title": title, "kind": kind, **report}


def score_acopian(rehearse: bool, out: Path, kind: str) -> dict:
    """Replay and score the Acopian (or, rehearsing, tuning) vultures.

    Args:
        rehearse: Whether to use the tuning vultures instead.
        out: Where incidents are kept.
        kind: The kind of set, for the verdicts.

    Returns:
        The report.
    """
    settings = experiment()
    labels = read_labels(LABELS)
    vultures = next(study for study in STUDIES if study.slug == "vultures")
    deployments, fixes, _ = vultures.load(RAW)
    tuning = [
        t
        for t in build_truth(vultures.slug, deployments, fixes, labels)
        if t.split == TUNING
    ]
    # The mark is observed on the tuning vultures only, as in `make evaluate`.
    mark = reference_mark(tuning)
    if rehearse:
        study, truths, activity = vultures, tuning, {}
    else:
        study = ACOPIAN
        deployments, fixes, _ = ACOPIAN.load(RAW)
        truths = build_truth(ACOPIAN.slug, deployments, fixes, labels)
        activity = ACOPIAN.load_activity(RAW, deployments)
    scenario = SCENARIOS[settings.scenario(study.slug)]
    result = replay(deployments, fixes, scenario, DEFAULT_SEED)
    write_incidents(out, study.slug, result.incidents)
    print(f"{study.slug}: {len(result.incidents)} incidents")
    report = fresh.score_vultures(
        study.slug, truths, result.incidents, activity, settings, mark, kind
    )
    title = study.title if not rehearse else "Vulture tuning set"
    return {"set": "acopian", "title": title, "kind": kind, **report}


def log_look(report: dict, commit: str, why: str) -> None:
    """Append one look at a fresh set to the look log.

    Args:
        report: The set's report.
        commit: From ``commit_label``, taken before any output was written.
        why: Why the set was scored now.
    """
    entry = [
        f"## {date.today().isoformat()}, {commit}: {report['title']} (fresh)",
        "",
        why.strip(),
        "",
        *fresh.verdict_lines(report["verdicts"]),
        "",
    ]
    with LOOKS.open("a", encoding="utf-8") as log:
        log.write("\n" + "\n".join(entry))
    print(f"logged the look in {LOOKS.relative_to(ROOT)}")


def render(name: str) -> None:
    """Rewrite a scored set's Markdown from its results file, scoring nothing.

    Interval bounds are clamped to 0-1 on the way, as ``wilson`` now does.

    Args:
        name: The set, ``storks`` or ``acopian``.
    """
    path = FRESH_DIR / f"{name}.json"
    report = json.loads(path.read_text(encoding="utf-8"), object_hook=_clamp)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    writer = fresh.stork_markdown if name == "storks" else fresh.vulture_markdown
    (FRESH_DIR / f"{name.upper()}.md").write_text(writer(report), encoding="utf-8")
    if name == "storks":
        fresh.write_figure(report, FIGURE)
    print(f"rewrote {name} from {path.relative_to(ROOT)}")


def _clamp(block: dict) -> dict:
    """Clamp a saved Wilson interval to 0-1.

    Args:
        block: One JSON object as it is read.

    Returns:
        The object, with any ``wilson`` pair clamped.
    """
    bounds = block.get("wilson")
    if isinstance(bounds, list) and len(bounds) == 2:
        block["wilson"] = [max(0.0, bounds[0]), min(1.0, bounds[1])]
    return block


def main() -> None:
    """Score one set and write its report, logging the look unless rehearsing."""
    args = parse_args()
    if args.render:
        render(args.set)
        return
    settings = experiment()
    rehearse = args.rehearse is not None
    out = args.rehearse if rehearse else FRESH_DIR
    result_path = out / f"{args.set}.json"
    if not rehearse:
        group, split = (
            (STORK_GROUP, "scoring")
            if args.set == "storks"
            else (ACOPIAN.group, ACOPIAN.split)
        )
        if not settings.is_fresh(group, split):
            raise SystemExit(f"{args.set} is not marked fresh in the experiment file")
        if result_path.exists():
            raise SystemExit(f"{result_path.relative_to(ROOT)} exists: scored once")
    commit = None if rehearse else commit_label()
    kind = TUNING if rehearse else "fresh"
    out.mkdir(parents=True, exist_ok=True)
    if args.set == "storks":
        report = score_storks(rehearse, out, kind)
        text = fresh.stork_markdown(report)
    else:
        report = score_acopian(rehearse, out, kind)
        text = fresh.vulture_markdown(report)
    result_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    (out / f"{args.set.upper()}.md").write_text(text, encoding="utf-8")
    if args.set == "storks":
        fresh.write_figure(report, out / FIGURE.name if rehearse else FIGURE)
    print(f"wrote {result_path}")
    if not rehearse:
        log_look(report, commit, args.why)


if __name__ == "__main__":
    main()
