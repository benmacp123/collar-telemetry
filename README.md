# Collar Telemetry
[![Python Applications test with GitHub Actions](https://github.com/benmacp123/collar-telemetry/actions/workflows/main.yml/badge.svg)](https://github.com/benmacp123/collar-telemetry/actions/workflows/main.yml)

An alerting pipeline for wildlife GPS collars. It turns raw, late and
duplicated fixes into alerts for possible deaths, silent collars, unusual
movement and park-boundary crossings, and is scored against real recorded
deaths in public Movebank data.

## The question

Can a small, cheap pipeline turn raw GPS-collar fixes into alerts a ranger
can trust, without drowning them in false alarms?

Protected-area teams receive collar fixes that arrive late, out of order,
twice or not at all. The useful product is not the data but the alert:
raised quickly, raised once, and right often enough to act on.

## The answer

**GPS stillness alone cannot say an animal is dead, so the pipeline no
longer claims it does.** A still collar raises a self-clearing
*stationary: check* watch alert for a person to look at. Only an
*escalated* "possible death" alert, which needs evidence beyond
stillness (the still collar then falling silent), is emailed. Both tiers
were judged once on fresh held-out sets, never used to choose a setting,
against targets fixed in advance in
[`config/experiment.toml`](config/experiment.toml)
(`make score-fresh`, [`results/fresh/`](results/fresh/)):

| Target | White storks, 3 held-out populations | Acopian vultures |
|---|---|---|
| Birds, animal-months | 154, 2,784 | 85, 3,278 |
| Carcass deaths | 43 | 0 (tracks end at each death) |
| Uploads judged under | GSM, hourly | Satellite, daily |
| Watch load, at most 0.435 per animal-month | 0.434, 0.416 met; 0.543 missed | 0.245 met |
| Watch median clear on living birds, at most 12 h | 23.9, 22.0, 27.0 h missed | 7.0 h met |
| Watch carcasses flagged by the mark, at least 80% | 42 of 43 (97.7%) met | not measurable |
| Escalated precision, Wilson lower bound above 15% | 47 of 125 (37.6%), lower bound 29.6%, met | unvalidated |
| Escalated carcasses flagged by the mark, at least 50% | 20 of 43 (46.5%, 32.5-61.1%) missed | unvalidated |
| Escalated load, at most 0.145 per animal-month | 0.048 met | unvalidated |

The mark is the median time tuning carcass collars kept reporting (106 h
for storks, 92.5 h for vultures), so half are silent by then. Stork load
and clear time are judged per population, the rest pooled, as fixed
before the run.

**On storks the escalated alert is right often enough to act on, but
catches just under half the carcasses in time.** Over a third of its
alerts were real deaths, at about one alert every three weeks for 30
birds, so an email is worth opening; it misses the detection target by
two carcasses, inside its interval. The watch tier catches nearly every
carcass but stays open for about a day on living storks, which rest for
days at nests and on tags that fix only a few times a day. On the tuning
populations a longer window only made this worse (median clear 26 and
47.5 h at 24 h, 75 and 96 h at 48 h,
[`results/sweep/STORKS.md`](results/sweep/STORKS.md)), since it keeps
only the long bouts. The Acopian tracks stop at each death, so the
escalated tier is still unvalidated on vultures; what that set does show
is the watch's false-alert load and clear time on living birds.

![Held-out stork measures against their targets](results/figures/storks-fresh-targets.png)

**The vulture clear time follows the window's phase, not its length.**
Living vultures leave the roost mostly between 12:00 and 21:00 UTC
(morning to afternoon locally), so a stillness window that ends just
before that departure clears within hours, and one that ends just after
it waits a whole day. On the tuning black vultures a 39 h window clears
in a median 8 h and a 42 h window in 17 h. The 7.0 h (Acopian) and 8.0 h
(tuning) medians at 36 h therefore partly reflect where 36 h falls
against the departure, and a small window change could undo them. The
stork miss is the long bouts, not phase, so no phase-free measure would
pass it.

**Why stillness alone fails: a ceiling set by arithmetic.** On the first
vulture study's held-out years the alert raised 0.38 false alerts per
animal-month against one carcass per 98 animal-months, so a detector
that fired exactly once on every carcass would still be right only 2.6%
of the time (the *ceiling*); the old mortality alert managed 3.1%. The
false alerts are living birds resting: on the tuning set, still bouts
longer than the 36 h window come about 70 times as often as carcasses
(0.61 against 0.0085 per animal-month), and black vultures stay still
that long four times as often as turkey vultures. No window or box in the
sweep, up to 120 h and 300 m, gets above 6% on the tuning set
([`results/sweep/SWEEP.md`](results/sweep/SWEEP.md)). The storks' tail
is longer still: past a week, 0.10-0.14 bouts per animal-month against
the vultures' 0.024.

![Living still bouts against carcasses, by species](results/figures/stillness-tail.png)

**Second signals did not hold up.** Each was frozen on tuning data, with
its decision rule written first, and scored once on the fresh sets
([`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md), "Escalation cues and
marks"):

- *Fix-rate cue* (a carcass collar reporting less often): 3.7% precision
  on held-out storks against a 10% target, so it is dropped.
- *Stork acceleration cue* (low movement on the accelerometer): a
  likelihood ratio of 3.1 on tuning fell to 1.6 on held-out storks;
  living storks are active while their position is still.
- *Vulture flat-activity cue* (a constant activity counter, from the tag
  manual, nothing fitted): fired on none of the 105 living-bird watch
  alerts it could judge (Wilson upper bound 3.5%), but its carcass side
  is untested and 684 alerts had no readings.
- *Hidden-Markov fate model* (three states, the dead one absorbing):
  no cut reaches the escalated alert's load on tuning storks, since long
  rests build up evidence the way a carcass does
  ([`results/hmm/HMM.md`](results/hmm/HMM.md)).
- *Sparse-tag and low-battery marks*: neither passed its rule without
  hiding real deaths, so neither was added.

### The first vulture held-out set (seen, not judged)

Before the fresh sets, the vulture study was split by period (tuning
before 2013) and the 2013-on deployments scored once the thresholds were
frozen. That set has since been seen six more times, each logged in
[`results/LOOKS.md`](results/LOOKS.md), so its figures are shown as seen,
not as a test (23 deployments, 491 animal-months, 10 recorded deaths):

| | Ideal arrival | Daily satellite upload |
|---|---|---|
| Deaths that raised an alert | 10 of 10 | 10 of 10 |
| Carcasses flagged by the watch alert within 92.5 h | 4 of 5 | 4 of 5 |
| Deaths with no carcass period (collar stops) flagged by the gap detector | 5 of 5, at 36 h | 5 of 5, at 60 h |
| All alerts per animal-month | 1.1 | 0.9 |
| Watch alerts that were real deaths | 3.1% | 3.1% |
| Watch alerts that were real deaths or tag events | 4.1% (1.5-10%) | 4.1% (1.5-10%) |
| Best a stillness alert could do at that false-alert rate (ceiling) | 2.6% | 2.6% |
| "Possible death" alerts that were real deaths | 27% (8.1-77%) | 40% (14-80%) |

Brackets are 95% intervals from resampling whole birds. The escalated
alert is 9 to 14 times as precise as the watch alert here, but with five
carcasses the intervals allow anything from about 2 to 35 times. It
catches no death the other alerts miss, and usually comes once a carcass
collar stops reporting, so it confirms a death rather than giving the
first warning. On the vulture tuning set the watch misses its load
(0.586 per animal-month) and carcass target (4 of 6), and no
black-vulture window meets load and clear time together, so 36 h stays.

![Share of held-out deaths flagged by deadline, by arrival scenario](results/figures/vultures-scoring-delay.png)

One tuning-set death shows how the alerts and the upload pattern combine.
The turkey vulture's collar kept reporting from the carcass for 88 h. With
every fix arriving as taken, the mortality alert fired at 39 h, and a
silence mid-tail opened a gap, raising "potential death" at 75 h, before
the 92.5 h mark. With one satellite upload a day, mortality waited for the
next upload (51 h), the mid-tail silence opened no gap, since the gap
detector allows for a day's upload delay, and "potential death" came only when the collar stopped for good, at
148 h.

![One vulture death under ideal arrival and daily satellite uploads](results/figures/vultures-death-timeline.png)

**Geofencing shows that the boundary matters as much as the detector.**
Using Kruger National Park's published boundary, 4 of 14 elephants raised
202 "left the park" alerts (0.7 per animal-month), every one on the
western edge. That edge borders the private reserves (Sabi Sand,
Timbavati), which share Kruger's open system with no fence between them,
so these are real crossings but not ones a ranger needs to hear about.
The animals stayed out for a median of 15 h, so this is not GPS jitter.
The fix is a better boundary, not a better detector: the detector takes
any polygon, so a park would load its own operational fence. Jackals
never left Etosha and raised no geofence alerts.

![Where the Kruger geofence alerted: all on the western, unfenced edge](results/figures/elephants-geofence-map.png)

Full tables for every study and arrival scenario are in
[`results/evaluation/EVALUATION.md`](results/evaluation/EVALUATION.md).

**Running it on AWS costs almost nothing per animal; leaving it switched
on costs more.** Every study was replayed through the deployed pipeline
(3,466 animal-months under two upload scenarios), every stored incident
matched the local replay, and the stack was then destroyed. At list
prices before the free tier
([`results/cloud/COST.md`](results/cloud/COST.md)):

| | USD |
|---|---|
| The full run | 0.23 |
| Per 1,000 animal-months, as run | 0.07 |
| Per 1,000 animal-months, live (projected) | 0.11-0.20 |
| Hourly live clock, per 1,000 animal-months (estimated) | 0.4-2.6 more |
| Idle, per month, with nothing to process | 0.33 |

The fixed cost is the queue trigger polling an empty queue; it equals
the live cost of roughly 1,700 to 2,900 animals, so for a small project
it is most of the bill. The clock that lets a silent collar raise its gap
alert in live use is estimated, not measured, and costs more than the
rest of live mode; ticking less often trades that cost against slower
gap alerts. Method, latency and the deploy steps are in
[`infra/README.md`](infra/README.md).

**Status:** complete. Detection core (mortality watch, data gap, unusual
movement, geofence, escalated possible death), local replay and
evaluation done; cloud handlers checked end to end against an AWS
emulator (moto) and then on AWS, deployed with Terraform and destroyed
after the run. Both alert tiers were scored once on fresh held-out sets:
the escalated tier meets its precision and load targets on storks and
narrowly misses its detection target, and is unvalidated on vultures. A
possible extension is a collar power budget.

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

- **Cleaning:** schema checks, de-duplication, a short hold that reorders
  late fixes, and a per-species speed filter for impossible jumps.
- **Detectors**, each with thresholds sourced in
  [`docs/ASSUMPTIONS.md`](docs/ASSUMPTIONS.md):
  - *mortality*, shown as "Stationary: check": no movement beyond a 100 m
    box for a species window
    (36 h for vultures: past one night's roost, but not past the
    multi-day rests living vultures often take). Once it has
    alerted, the animal counts as moving again only after two fixes in a
    row more than 75 m from where it lay, so a carcass's scattered fixes
    do not resolve the alert. It claims only stillness, names rest as the
    likely reason, and clears itself when the animal moves;
  - *data gap*: a collar silent through hours it is normally on (it
    learns each collar's duty cycle), after allowing for upload delay;
  - *unusual movement*: displacement far outside the animal's own recent
    baseline;
  - *geofence*: crossing any GeoJSON boundary, as an exit fence (a park)
    or a keep-out zone. Fixes within 100 m of the boundary are ignored and
    two fixes in a row confirm a crossing, so jitter along a fence line
    does not alert. Built on shapely, projected to metres locally.
- **Alert lifecycle and tiers:** one incident per episode, not one per
  fix; flaps reopen the same incident; resolves based on late fixes are
  flagged. Every incident has a tier. The *watch* tier (stationary: check,
  gap, movement, geofence) is for a person to look at; the *escalated*
  tier is emailed and holds only rules with evidence beyond stillness. Its
  first rule, `potential_death`, is raised while a mortality and a gap
  incident are open together.
- **Cloud runner:** a publisher cuts each collar's replay timeline into
  daily messages on an SQS FIFO queue (one message group per collar, so
  each collar's messages stay in order). A processor Lambda runs each
  message through the core and saves its state (compressed) to DynamoDB
  with a write conditional on the previous message's number, so a
  retried message changes nothing; a message that changes incidents saves
  them in the same transaction. A
  notifier Lambda reads the incidents table's stream and emails
  escalated-tier incidents through SNS: at least once, never lost to a
  crash between saving and sending. For live use, a scheduled clock
  Lambda (deployed disabled) ticks every collar so a silent one still
  raises its gap alert.
- **Arrival scenarios:** each study is replayed under four seeded upload
  patterns: ideal (every fix arrives as taken), GSM (hourly uploads, 10%
  of days out of coverage, retries and duplicates), and satellite uploads
  once a day or every other day. Detection delay is measured on the
  processing clock, so slow uploads show up in every number.

## How it was evaluated

- **Ground truth:** deployment end types from the Movebank reference data,
  plus deaths recorded only in comments ([`data/labels.csv`](data/labels.csv),
  each row quoting its evidence). On a track that ends stationary with no
  recorded death, only alerts in that final stationary period are left
  out, as a possible unrecorded death; earlier alerts on those tracks
  count, and make up 94 of the 185 held-out false mortality alerts.
  Five birds are labelled `tag-event` (dropped, stuck or failing tag;
  grounded bird), from a start time set from comments and tracks
  ([`data/SOURCES.md`](data/SOURCES.md)). Stork deaths come from the
  individuals' death comments, since their end types cannot be trusted,
  each graded found, reported or inferred from the accelerometer (the
  last left out when scoring an acceleration cue). Their alerts count as correct for
  the mortality alert, which names dropped tags, and as wrong for
  "potential death".
- **Death start** (our definition): the earliest fix from which every
  later fix lies within 100 m of the track's final position. Deaths whose
  stationary period lasts at least 24 h (12 h for elephants) are scored on
  the mortality detector; the rest, where the collar stops within hours, on the gap
  detector from the last fix.
- **Held-out split:** thresholds were chosen only on vulture deployments
  starting before 2013 (hourly tags), with a sweep that shows the
  trade-off rather than a single tuned number
  ([`results/sweep/SWEEP.md`](results/sweep/SWEEP.md)). Deployments from 2013 on
  (mostly 1-3 minute tags) were held out and first scored after the
  thresholds were frozen. False alarms were lower there (0.38 against
  0.57 per animal-month), but that does not show the thresholds carry
  across fix rates: the two sets differ in years, sites, species mix and
  tag type, and held-out turkey vultures raised more false alarms than
  tuning ones (0.33 against 0.18). Splitting by period mixes all of
  these, and the set has since been seen, so the tiers were judged on
  fresh sets instead.
- **Fresh held-out sets:** whole studies or populations, split before any
  track was downloaded: three of the five white stork populations
  (Rheinland-Pfalz, Vorarlberg, Oberschwaben; SW Germany and Bavaria are
  the tuning populations) and the Acopian vulture study. No routine
  target opens them; `make score-fresh` scores each once, logs the look
  and refuses a second run.
- **Reference mark:** the median time carcass collars in the tuning set
  kept reporting, so half are silent by then: 92.5 h for vultures, 106.1 h
  for storks.
- **Targets:** fixed in advance in
  [`config/experiment.toml`](config/experiment.toml), with the sets, the
  sweep grid and the upload pattern each study is judged under (daily
  satellite for vultures, GSM for storks). The tables print each target
  beside its measured value, and only a set a target names can pass or
  miss it: the first vulture held-out set has been seen, so it is shown
  but never judged.

![Threshold sweep on the tuning set](results/figures/sweep-vultures-tuning.png)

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
[uv](https://docs.astral.sh/uv/), which installs Python 3.14 (the Lambda
runtime's version) if it is missing; `uv.lock` pins every package, so
local runs, CI and the deploy zip get the same versions:

```
make install  # uv sync into venv/
source venv/bin/activate
make test lint format-check
make results  # replay every study and scenario, then score (about 5 min)
make sweep    # threshold sweep on the vulture tuning set (about 2 min)
make stillness  # how often living animals stay still (about 30 s)
make bouts      # stork long still bouts sorted by cause (about 1 min)
make fledging   # stork alerts before and after leaving the nest
make acceleration   # stork acceleration cue: likelihood ratios at the watch alert
make sweep-storks   # stork window sweep on the tuning populations
make hmm-spike      # hidden-Markov fate model, stork tuning folds only
make heldout-check  # load the Acopian vultures with no detector run
make cloud-local  # handlers in Lambda containers on moto (Docker, ~6 min)
make cloud-moto   # every study through the handlers on in-process moto
```

`make help` lists every target. `make results` writes
`results/replay/<study>/<scenario>/summary.json`, the evaluation JSON,
[`results/evaluation/EVALUATION.md`](results/evaluation/EVALUATION.md) and
the figures; [`results/README.md`](results/README.md) says what each
output is. It never rescores the held-out vulture set: its last results
file is read back unchanged. Only `make score WHY="what changed"`
rescores it, and each time it appends the date, commit, reason and
headline figures to [`results/LOOKS.md`](results/LOOKS.md), which also
lists the earlier looks. The fresh sets were scored once each with
`make score-fresh SET=storks|acopian WHY="..."`, which refuses to run
again once `results/fresh/<set>.json` exists; `REHEARSE=<dir>` runs the
same code on tuning data. Runs are seeded and reproduce byte for byte.

## Licence

Code, documentation and results are released under the MIT Licence; see
[`LICENSE`](LICENSE). The Movebank tracking data in `data/raw/` keep their
original licences (CC0 1.0, or CC BY 4.0 for the storks and the Acopian
vultures, which require the citations above); please cite the studies
listed above. The park
boundaries in `data/raw/boundaries/` are an
OpenStreetMap extract and stay under the ODbL 1.0, © OpenStreetMap
contributors; maps drawn from them carry that attribution.
