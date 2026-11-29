# How it was evaluated

Part of [Collar Telemetry](../README.md).

- **Ground truth:** deployment end types from the Movebank reference data,
  plus deaths recorded only in comments ([`data/labels.csv`](../data/labels.csv),
  each row quoting its evidence). On a track that ends stationary with no
  recorded death, only alerts in that final stationary period are left
  out, as a possible unrecorded death; earlier alerts on those tracks
  count, and make up 94 of the 185 held-out false mortality alerts.
  Five birds are labelled `tag-event` (dropped, stuck or failing tag;
  grounded bird), from a start time set from comments and tracks
  ([`data/SOURCES.md`](../data/SOURCES.md)). Stork deaths come from the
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
  ([`results/sweep/SWEEP.md`](../results/sweep/SWEEP.md)). Deployments from 2013 on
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
  [`config/experiment.toml`](../config/experiment.toml), with the sets, the
  sweep grid and the upload pattern each study is judged under (daily
  satellite for vultures, GSM for storks). The tables print each target
  beside its measured value, and only a set a target names can pass or
  miss it: the first vulture held-out set has been seen, so it is shown
  but never judged.

![Threshold sweep on the tuning set](../results/figures/sweep-vultures-tuning.png)
