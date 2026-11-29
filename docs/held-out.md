# Fresh held-out scoring

Part of [Collar Telemetry](../README.md). The two alert tiers, judged once each on sets never used to choose a setting.

**GPS stillness alone cannot say an animal is dead, so the pipeline no
longer claims it does.** A still collar raises a self-clearing
*stationary: check* watch alert for a person to look at. Only an
*escalated* "possible death" alert, which needs evidence beyond
stillness (the still collar then falling silent), is emailed. Both tiers
were judged once on fresh held-out sets, never used to choose a setting,
against targets fixed in advance in
[`config/experiment.toml`](../config/experiment.toml)
(`make score-fresh`, [`results/fresh/`](../results/fresh/)):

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
[`results/sweep/STORKS.md`](../results/sweep/STORKS.md)), since it keeps
only the long bouts. The Acopian tracks stop at each death, so the
escalated tier is still unvalidated on vultures; what that set does show
is the watch's false-alert load and clear time on living birds.

![Held-out stork measures against their targets](../results/figures/storks-fresh-targets.png)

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
