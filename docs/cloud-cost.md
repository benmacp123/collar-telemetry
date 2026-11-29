# Cost on AWS

Part of [Collar Telemetry](../README.md).

**Running it on AWS costs almost nothing per animal; leaving it switched
on costs more.** Every study was replayed through the deployed pipeline
(3,466 animal-months under two upload scenarios), every stored incident
matched the local replay, and the stack was then destroyed. At list
prices before the free tier
([`results/cloud/COST.md`](../results/cloud/COST.md)):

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
[`infra/README.md`](../infra/README.md).
