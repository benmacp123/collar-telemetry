# Geofencing

Part of [Collar Telemetry](../README.md).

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

![Where the Kruger geofence alerted: all on the western, unfenced edge](../results/figures/elephants-geofence-map.png)

Full tables for every study and arrival scenario are in
[`results/evaluation/EVALUATION.md`](../results/evaluation/EVALUATION.md).
