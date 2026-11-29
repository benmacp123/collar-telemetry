# The first vulture held-out set

Part of [Collar Telemetry](../README.md).

Before the fresh sets, the vulture study was split by period (tuning
before 2013) and the 2013-on deployments scored once the thresholds were
frozen. That set has since been seen six more times, each logged in
[`results/LOOKS.md`](../results/LOOKS.md), so its figures are shown as seen,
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

![Share of held-out deaths flagged by deadline, by arrival scenario](../results/figures/vultures-scoring-delay.png)

One tuning-set death shows how the alerts and the upload pattern combine.
The turkey vulture's collar kept reporting from the carcass for 88 h. With
every fix arriving as taken, the mortality alert fired at 39 h, and a
silence mid-tail opened a gap, raising "potential death" at 75 h, before
the 92.5 h mark. With one satellite upload a day, mortality waited for the
next upload (51 h), the mid-tail silence opened no gap, since the gap
detector allows for a day's upload delay, and "potential death" came only when the collar stopped for good, at
148 h.

![One vulture death under ideal arrival and daily satellite uploads](../results/figures/vultures-death-timeline.png)
