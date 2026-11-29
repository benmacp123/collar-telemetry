# Second signals that did not hold up

Part of [Collar Telemetry](../README.md).

**Second signals did not hold up.** Each was frozen on tuning data, with
its decision rule written first, and scored once on the fresh sets
([`docs/ASSUMPTIONS.md`](ASSUMPTIONS.md), "Escalation cues and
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
  ([`results/hmm/HMM.md`](../results/hmm/HMM.md)).
- *Sparse-tag and low-battery marks*: neither passed its rule without
  hiding real deaths, so neither was added.
