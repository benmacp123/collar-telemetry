# Collar Telemetry
[![Python Applications test with GitHub Actions](https://github.com/benmacp123/collar-telemetry/actions/workflows/main.yml/badge.svg)](https://github.com/benmacp123/collar-telemetry/actions/workflows/main.yml)

**Status: complete.** An alerting pipeline for wildlife GPS collars: it
turns raw, late and duplicated fixes into alerts for possible deaths,
silent collars, unusual movement and park-boundary crossings, and is
scored against real recorded deaths in public Movebank data. GPS
stillness alone cannot say an animal is dead, so a still collar raises a
self-clearing watch alert, and only an escalated "possible death" alert,
which needs the collar to fall silent too, is emailed. Judged once on
held-out white storks, the escalated alert met its precision and load
targets and narrowly missed its detection target; it is unvalidated on
vultures. It runs serverless on AWS for cents and was destroyed after the
run.

![Held-out stork measures against their targets](results/figures/storks-fresh-targets.png)

## The question

Can a small, cheap pipeline turn raw GPS-collar fixes into alerts a ranger
can trust, without drowning them in false alarms?

Protected-area teams receive collar fixes that arrive late, out of order,
twice or not at all. The useful product is not the data but the alert:
raised quickly, raised once, and right often enough to act on.

## Results

Targets were fixed in advance in
[`config/experiment.toml`](config/experiment.toml). *Load* is alerts per
animal-month (0.435 is 3 a week for 30 birds); the *mark* is the median
time tuning carcass collars kept reporting (106 h storks, 92.5 h
vultures). Each row links to the full write-up.

| Question | Answer | Detail |
| --- | --- | --- |
| Can GPS stillness say an animal is dead? | **No.** At the first vulture set's false-alert rate, a detector firing once on every carcass would be right 2.6% of the time; the old mortality alert managed 3.1%. On the tuning set, living birds rest past the 36 h window about 70 times as often as carcasses appear, and no window or box on the tuning set beats 6%. | [Stillness ceiling](docs/stillness-ceiling.md) |
| Does the escalated "possible death" alert meet its targets on unseen data? | **On storks, mostly.** 47 of 125 alerts were real deaths (37.6%, Wilson lower bound 29.6% against 15%) at 0.048 per animal-month (target 0.145), but it flagged 20 of 43 carcasses by the mark (46.5%, interval 32.5-61.1%, target 50%). Unvalidated on vultures: the Acopian tracks end at each death. | [Held-out scoring](docs/held-out.md) |
| Does the self-clearing watch alert? | **Catches carcasses, clears slowly on storks.** 42 of 43 stork carcasses by the mark; load met in two of three populations; median clear 22-27 h against 12 h, as storks rest for days. On Acopian vultures load (0.245) and clear time (7.0 h) are met, but the vulture clear time follows the window's phase against the roost departure. | [Held-out scoring](docs/held-out.md) |
| Does a second signal beat silence? | **No.** Fix rate (3.7% precision), stork acceleration (likelihood ratio 3.1 on tuning, 1.6 held out) and a hidden-Markov fate model (cannot reach the escalated alert's load) all failed; the vulture activity-counter cue fired on no living bird but is untested on carcasses. | [Second signals](docs/second-signals.md) |
| What did the first vulture held-out set show? | Every one of 10 deaths raised an alert, and 4 of 5 carcasses were flagged by the mark. The set has been seen six more times since, so it is shown, not judged. | [First vulture set](docs/vulture-seen-set.md) |
| Does the geofence alert usefully? | **Only with the right boundary.** 4 of 14 Kruger elephants raised 202 "left the park" alerts, all on the unfenced western edge shared with private reserves. | [Geofencing](docs/geofence.md) |
| What does it cost on AWS? | $0.23 for the full run of 3,466 animal-months, about $0.11-0.20 per 1,000 animal-months live, but $0.33 a month idle, which dominates for small projects. | [Cost](docs/cloud-cost.md) |

**Why stillness fails.** Living vultures' still bouts against carcasses,
by species; storks' tail is longer still.

![Living still bouts against carcasses, by species](results/figures/stillness-tail.png)

**How upload patterns change the alerts.** One vulture death under ideal
arrival and daily satellite uploads.

![One vulture death under ideal arrival and daily satellite uploads](results/figures/vultures-death-timeline.png)

Full tables for every study and arrival scenario are in
[`results/evaluation/EVALUATION.md`](results/evaluation/EVALUATION.md).

## Limitations

- **Small numbers.** 6 tuning and 5 held-out vulture carcasses, 43
  held-out stork carcasses, none in the Acopian set. The escalated tier's
  detection-rate miss (46.5% against 50%) lies well inside its interval,
  and Wilson intervals treat alerts as independent, though false alerts
  cluster on a few birds.
- **The escalated tier is validated on storks only.** The Acopian DOI
  package ends each dead bird's track at its death, so no vulture set
  holds an unseen carcass; on vultures the tier is shown on the seen set
  only.
- **Many settings are still provisional.** Of the 83 settings in
  [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md), 19 were measured on
  tuning data, including those behind the headline results (the mortality
  box and windows, the leaving radius, the gap allowance, the reference
  marks and the frozen cues). 3 come straight from the literature, 37 are
  provisional (4 of them literature-informed) and 24 are design choices.
  The mammal mortality windows, the movement and geofence settings and
  the arrival scenarios are all provisional.
- **The first vulture held-out set is no longer untouched.** It was first scored when
  the thresholds were frozen (2026-10-18) and has been seen six more
  times since, each logged in [`results/LOOKS.md`](results/LOOKS.md):
  the potential-death alert, which has no tuned parameter; a candidate
  "silent while still" alert, rejected partly because it cut
  potential-death precision on this set (23% to 15%); the 75 m leaving
  radius, chosen on tuning data, whose rerun raised held-out carcasses
  flagged by the mark under satellite uploads from 3 to 4 of 5 and
  potential-death precision from 23% to 29% (ideal); a review of the
  mortality alert's precision; a rescore that added intervals with no
  detector change; and a rescore for the tag-event label. The commits cannot show whether held-out figures
  were seen before the radius was chosen. Its figures are therefore
  reported as seen, not as an independent test; the tiers were judged on
  the fresh sets instead, each scored once.
- **Sparse carcass collars are the blind spot.** A collar on a carcass
  often sends few fixes; below six in the window the mortality detector
  cannot fire, and only the gap detector notices.
- **Death start depends on the radius.** At 200 m instead of 100 m the
  held-out rate by the mark falls from 4 of 5 to 3 of 5 (ideal) and 2 of 5
  (satellite).
- **Mammals are only partly tested.** The jackal and elephant tracks
  contain no carcass periods (jackal tracks stop at death; the elephants
  died after their collars stopped), so only their false-alarm rates and
  gap alerts are measured. Their mortality detection is scored on
  synthetic carcasses (`results/evaluation/EVALUATION.md`), half
  reporting and half sparse, with sparse collars dying after the
  observed 25-97 h. The mortality detector flags every reporting carcass
  but misses 4 of 22 sparse jackal and 1 of 14 sparse elephant ones;
  counting gap alerts, every synthetic death raises an alert by the mark
  with ideal and GSM arrival, and 91-100% do under satellite uploads.

## How it works

All detection logic lives in a pure-Python core
([`src/telemetry/core/`](src/telemetry/core/)) with no AWS imports, so the
same code runs in the local replay runner (every result here) and in the
Lambda handlers ([`src/cloud/`](src/cloud/), the only code that imports
boto3). The rest of the package is the replay harness (`sim/`), data
loading (`data/`) and scoring and reporting (`analysis/`); a test keeps
each layer to its own imports.

```mermaid
flowchart TB
    data[("Movebank tracks<br>data/raw/")] --> arrival["Arrival scenarios<br>ideal, GSM, satellite"]
    storks[("Stork extract<br>hourly GPS and acceleration")] --> arrival
    core{{"Detection core<br>cleaning, detectors,<br>alert lifecycle and tiers"}}
    experiment[("Experiment definition<br>sets, sweep grid, targets")]

    subgraph local ["Local replay runner (every result here)"]
        replay["Replay runner"] --> evaluation["Evaluation, sweeps and<br>fresh held-out scoring"]
    end

    subgraph aws ["AWS, deployed with Terraform"]
        publisher["Publisher<br>(daily slices)"] --> queue["SQS FIFO<br>one group per collar"]
        scheduler["EventBridge Scheduler<br>(live only, disabled)"] --> clock["Clock Lambda"] --> queue
        queue --> processor["Processor Lambda"]
        queue -. "repeated failures" .-> dlq["Dead-letter queue"]
        processor --> state[("DynamoDB<br>state")]
        processor --> incidents[("DynamoDB<br>incidents")]
        incidents -- stream --> notifier["Notifier Lambda"] --> sns["SNS email<br>escalated tier only"]
    end

    experiment --> evaluation
    arrival --> replay
    arrival --> publisher
    replay -. calls .-> core
    processor -. calls .-> core
```

Cleaning, each detector, the alert lifecycle and tiers, the cloud runner
and the arrival scenarios are described in
[Components](docs/components.md); every threshold and its source is in
[`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md).

## How it was evaluated

Ground truth comes from Movebank deployment end types and evidence-quoted
death comments ([`data/labels.csv`](data/labels.csv)). Tuning and held-out
sets are split by whole study or population, fixed before any track was
read, and each fresh set is scored once and logged in
[`results/LOOKS.md`](results/LOOKS.md). Death start, the mark, the
targets and the split are in [How it was evaluated](docs/evaluation.md).

## Data

All tracking data come from Movebank: the vulture, jackal and elephant
studies are CC0 1.0, the storks and the Acopian vultures CC BY 4.0. Full
citations, file details and retrieval dates are in
[`data/SOURCES.md`](data/SOURCES.md).

- Vultures, southeastern United States: Kluever BM (2026),
  <https://doi.org/10.5441/001/1.666>. 57 deployments, 2006-2021, 27
  recorded deaths (two of them recorded only in comments).
- Black-backed jackal, Etosha National Park: Bellan SE, Getz WM (2017),
  <https://doi.org/10.5441/001/1.n1r7ds5r>. 22 deployments, 2009-2011.
- African elephant, Kruger National Park: Slotow R, Thaker M, Vanak AT
  (2019), <https://doi.org/10.5441/001/1.403h24q5>. 14 deployments,
  2007-2009.
- White storks, five LifeTrack populations in Germany and Austria
  (Fiedler W et al. 2024, CC BY 4.0, DOIs in
  [`data/SOURCES.md`](data/SOURCES.md)): an hourly extract of GPS fixes
  and accelerometer summaries for 339 birds, in
  [`data/raw/storks/`](data/raw/storks/). Committed for the second case
  study. The two tuning populations are replayed and their accelerometer
  summaries feed the acceleration cue and the fate-model spike; the
  three held-out populations are opened only by `make score-fresh`.
  Rebuilt only by the optional `make fetch-storks`, which needs a
  Movebank account.
- Vultures, Acopian Center USA: Bildstein KL, Barber
  D, Bechard MJ, Graña Grilli M, Therrien J (2021),
  <https://doi.org/10.5441/001/1.f3qt46r2>, CC BY 4.0. 85 deployments,
  committed pruned and unseen as a fresh held-out set; rebuilt only by
  the optional `make fetch-acopian`.
- Park boundaries for Etosha and Kruger: © OpenStreetMap contributors,
  under the Open Database Licence (ODbL 1.0), relations 2982497 and
  1752987, in [`data/raw/boundaries/`](data/raw/boundaries/). Refreshed
  only by the optional `scripts/fetch_boundaries.py`; nothing else needs
  the network.

## Reproducing

Everything runs from committed files, with no accounts or keys. Needs
[uv](https://docs.astral.sh/uv/), which installs Python 3.14 if it is
missing:

```
make install  # uv sync into venv/
source venv/bin/activate
make test lint format-check
make results  # replay every study and scenario, then score (about 5 min)
```

Every other target, the held-out scoring rules and the cloud runs are in
[Reproducing](docs/reproducing.md); `make help` lists every target.

## Not done

- An unseen vulture set with carcass tails, to validate the escalated tier
  on vultures (the Acopian package stops at each death).
- A phase-free clear-time measure, judged on data it has not seen.
- A body-state sensor cue tested on carcasses (the flat-activity cue's
  carcass side).
- Live collar feeds, EarthRanger integration and a collar power budget.

## Licence

Code, documentation and results are released under the MIT Licence; see
[`LICENSE`](LICENSE). The Movebank tracking data in `data/raw/` keep their
original licences (CC0 1.0, or CC BY 4.0 for the storks and the Acopian
vultures, which require the citations above); please cite the studies
listed above. The park
boundaries in `data/raw/boundaries/` are an
OpenStreetMap extract and stay under the ODbL 1.0, © OpenStreetMap
contributors; maps drawn from them carry that attribution.
