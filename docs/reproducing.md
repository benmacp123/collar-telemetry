# Reproducing

Part of [Collar Telemetry](../README.md).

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
[`results/evaluation/EVALUATION.md`](../results/evaluation/EVALUATION.md) and
the figures; [`results/README.md`](../results/README.md) says what each
output is. It never rescores the held-out vulture set: its last results
file is read back unchanged. Only `make score WHY="what changed"`
rescores it, and each time it appends the date, commit, reason and
headline figures to [`results/LOOKS.md`](../results/LOOKS.md), which also
lists the earlier looks. The fresh sets were scored once each with
`make score-fresh SET=storks|acopian WHY="..."`, which refuses to run
again once `results/fresh/<set>.json` exists; `REHEARSE=<dir>` runs the
same code on tuning data. Runs are seeded and reproduce byte for byte.
