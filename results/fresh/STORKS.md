# Held-out storks

A *fresh* set, scored by `make score-fresh` under gsm uploads with the stork mark of 106.1 h (median tuning carcass period). Watch load and clear time are judged per population, the rest on the populations pooled (`[studies.storks.judging]`). Load is per animal-month with a by-bird bootstrap interval; precision and rates carry Wilson intervals.

## Against the targets

| Tier | Metric | Judged on | Target | Measured | 95% interval | Verdict | Note |
|---|---|---|---|---|---|---|---|
| Stationary: check (watch) | load | storks-rheinland-pfalz | at most 0.435 | 0.434 | 0.318-0.524 | met |  |
| Stationary: check (watch) | load | storks-vorarlberg | at most 0.435 | 0.416 | 0.175-0.567 | met |  |
| Stationary: check (watch) | load | storks-oberschwaben | at most 0.435 | 0.543 | 0.370-0.677 | missed |  |
| Stationary: check (watch) | clear_hours | storks-rheinland-pfalz | at most 12 h | 23.9 h | – | missed | 873 false alerts, 0 never resolved |
| Stationary: check (watch) | clear_hours | storks-vorarlberg | at most 12 h | 22.0 h | – | missed | 264 false alerts, 0 never resolved |
| Stationary: check (watch) | clear_hours | storks-oberschwaben | at most 12 h | 27.0 h | – | missed | 315 false alerts, 2 never resolved |
| Stationary: check (watch) | rate_at_mark | pooled | at least 80% | 97.7% | 87.9%-99.6% | met | 42 of 43 carcass deaths |
| Escalated: possible death | wilson_lower | pooled | above 15% | 29.6% | 29.6%-46.3% | met | 47 true of 125 judged (37.6%) |
| Escalated: possible death | rate_at_mark | pooled | at least 50% | 46.5% | 32.5%-61.1% | missed | 20 of 43 carcass deaths |
| Escalated: possible death | load | pooled | at most 0.145 | 0.048 | 0.037-0.063 | met |  |
| Fix-rate cue | cue_precision | pooled | at least 10% | 3.7% | 2.6%-5.2% | missed | keeps 29 of 41 true alerts, passes 762 of 1206 false |

## Each population (shown, not judged beyond the table above)

| Population | Birds | Animal-months | Watch load | Clear median | Carcass deaths | Flagged by the mark | Watch precision |
|---|---|---|---|---|---|---|---|
| storks-rheinland-pfalz | 109 | 1683.2 | 0.434 | 23.9 h | 28 | 100.0% | 3.9% |
| storks-vorarlberg | 27 | 564.6 | 0.416 | 22.0 h | 8 | 100.0% | 3.3% |
| storks-oberschwaben | 18 | 536.0 | 0.543 | 27.0 h | 7 | 85.7% | 2.2% |

## Cues at their frozen settings

Neither cue met its tuning rule, so neither is an escalation rule; they are scored to see whether the held-out set agrees.

| Cue, set | Cut | True passing | False passing | Ratio | Precision passing | Wilson 95% |
|---|---|---|---|---|---|---|
| Fix rate, pooled | 1 | 29/41 (8 undefined) | 762/1206 (127 undefined) | 1.119 | 3.7% | 2.6%-5.2% |
| Acceleration, pooled | 10 | 30/38 (11 undefined) | 527/1084 (249 undefined) | 1.624 | 5.4% | 3.8%-7.6% |
| Fix rate, storks-rheinland-pfalz | 1 | 21/27 (6 undefined) | 484/750 (86 undefined) | 1.205 | 4.2% | 2.7%-6.3% |
| Acceleration, storks-rheinland-pfalz | 10 | 22/29 (4 undefined) | 476/725 (111 undefined) | 1.155 | 4.4% | 2.9%-6.6% |
| Fix rate, storks-vorarlberg | 1 | 4/8 (1 undefined) | 127/226 (25 undefined) | 0.89 | 3.1% | 1.2%-7.6% |
| Acceleration, storks-vorarlberg | 10 | 8/9 (0 undefined) | 31/243 (8 undefined) | 6.968 | 20.5% | 10.8%-35.5% |
| Fix rate, storks-oberschwaben | 1 | 4/6 (1 undefined) | 151/230 (16 undefined) | 1.015 | 2.6% | 1.0%-6.4% |
| Acceleration, storks-oberschwaben | 10 | 0/0 (7 undefined) | 20/116 (130 undefined) | – | 0.0% | 0.0%-16.1% |
