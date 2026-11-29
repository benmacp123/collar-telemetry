# Hidden-Markov fate model spike (step 4.3)

Written by `make hmm-spike` from the stork tuning populations only, under gsm uploads. Model and decision rule: `[spike.hmm]` in `config/experiment.toml`, fixed before the first run. Each fold fits on one population, picks the lowest cut whose load does not exceed `potential_death`'s there, and scores both rules on the other. Stork mark 106.1 h.

| Fold | Cut | Rule | Load | Precision (Wilson 95%) | Carcasses by the mark |
|---|---|---|---|---|---|
| storks-sw-germany → storks-bavaria | – | Frozen `potential_death` | 0.045 | 28/62 (45.2%, 33.4%-57.5%) | 12 of 26 (46.2%) |
| storks-sw-germany → storks-bavaria | none low enough | HMM | – | – | – |
| storks-sw-germany → storks-bavaria | 0.999 | HMM at the highest cut (descriptive, outside the rule) | 0.315 | 33/439 (7.5%, 5.4%-10.4%) | 23 of 26 (88.5%) |
| storks-bavaria → storks-sw-germany | – | Frozen `potential_death` | 0.092 | 48/119 (40.3%, 32.0%-49.3%) | 13 of 46 (28.3%) |
| storks-bavaria → storks-sw-germany | none low enough | HMM | – | – | – |
| storks-bavaria → storks-sw-germany | 0.999 | HMM at the highest cut (descriptive, outside the rule) | 0.235 | 44/305 (14.4%, 10.9%-18.8%) | 29 of 46 (63.0%) |

**Verdict: not clearly better** (rule: rate at the mark at least 10% higher in both folds, with the precision lower bound still above the escalated target). It is not run on the held-out storks.

## Load at each cut on the fit population

| Fold | 0.5 | 0.7 | 0.8 | 0.9 | 0.95 | 0.98 | 0.99 | 0.995 | 0.999 |
|---|---|---|---|---|---|---|---|---|---|
| fit on storks-sw-germany | 2.104 | 1.581 | 1.335 | 0.956 | 0.731 | 0.602 | 0.539 | 0.491 | 0.393 |
| fit on storks-bavaria | 0.549 | 0.484 | 0.449 | 0.394 | 0.351 | 0.311 | 0.282 | 0.260 | 0.205 |
