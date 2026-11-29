# Vultures, Acopian Center

A *fresh* set, scored by `make score-fresh` under daily satellite uploads. Decision 10 scope: the watch tier and the flat-activity cue's firing on living birds; the escalated tier is unvalidated on vultures.

## Against the targets

| Tier | Metric | Judged on | Target | Measured | 95% interval | Verdict | Note |
|---|---|---|---|---|---|---|---|
| Stationary: check (watch) | load | acopian-vultures | at most 0.435 | 0.245 | 0.197-0.300 | met |  |
| Stationary: check (watch) | clear_hours | acopian-vultures | at most 12 h | 7.0 h | – | met | 789 false alerts, 1 never resolved |
| Stationary: check (watch) | rate_at_mark | acopian-vultures | at least 80% | – | – | not measured | 0 carcass deaths in the set |
| Escalated: possible death | wilson_lower | acopian-vultures | above 15% | – | – | unvalidated on vultures: not scored (decision 10) | escalated tier and cues need carcass deaths |
| Escalated: possible death | rate_at_mark | acopian-vultures | at least 50% | – | – | unvalidated on vultures: not scored (decision 10) | escalated tier and cues need carcass deaths |
| Escalated: possible death | load | acopian-vultures | at most 0.145 | – | – | unvalidated on vultures: not scored (decision 10) | escalated tier and cues need carcass deaths |
| Fix-rate cue | cue_precision | acopian-vultures | at least 10% | – | – | unvalidated on vultures: not scored (decision 10) | escalated tier and cues need carcass deaths |

## Flat-activity cue on false watch alerts

Each reading inside the stationary run counts as one transmission, as the frozen rule reads; firings whose readings all fall within one hour (one satellite pass) are counted apart.

| Counter | False alerts | Fired | Not fired | Cannot say | Firing rate | Wilson 95% | Fired within one hour |
|---|---|---|---|---|---|---|---|
| all | 789 | 0 | 105 | 684 | 0.0% | 0.0%-3.5% | 0 |
| gt:activity-count | 56 | 0 | 46 | 10 | 0.0% | 0.0%-7.7% | 0 |
| mw:activity-count | 59 | 0 | 59 | 0 | 0.0% | 0.0%-6.1% | 0 |
| none | 674 | 0 | 0 | 674 | – | – | 0 |

Watch alerts by kind: ambiguous 14, false 789.
