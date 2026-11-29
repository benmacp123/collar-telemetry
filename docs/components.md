# Components

Part of [Collar Telemetry](../README.md). What each part of the pipeline does; the diagram is in the README.

- **Cleaning:** schema checks, de-duplication, a short hold that reorders
  late fixes, and a per-species speed filter for impossible jumps.
- **Detectors**, each with thresholds sourced in
  [`docs/ASSUMPTIONS.md`](ASSUMPTIONS.md):
  - *mortality*, shown as "Stationary: check": no movement beyond a 100 m
    box for a species window
    (36 h for vultures: past one night's roost, but not past the
    multi-day rests living vultures often take). Once it has
    alerted, the animal counts as moving again only after two fixes in a
    row more than 75 m from where it lay, so a carcass's scattered fixes
    do not resolve the alert. It claims only stillness, names rest as the
    likely reason, and clears itself when the animal moves;
  - *data gap*: a collar silent through hours it is normally on (it
    learns each collar's duty cycle), after allowing for upload delay;
  - *unusual movement*: displacement far outside the animal's own recent
    baseline;
  - *geofence*: crossing any GeoJSON boundary, as an exit fence (a park)
    or a keep-out zone. Fixes within 100 m of the boundary are ignored and
    two fixes in a row confirm a crossing, so jitter along a fence line
    does not alert. Built on shapely, projected to metres locally.
- **Alert lifecycle and tiers:** one incident per episode, not one per
  fix; flaps reopen the same incident; resolves based on late fixes are
  flagged. Every incident has a tier. The *watch* tier (stationary: check,
  gap, movement, geofence) is for a person to look at; the *escalated*
  tier is emailed and holds only rules with evidence beyond stillness. Its
  first rule, `potential_death`, is raised while a mortality and a gap
  incident are open together.
- **Cloud runner:** a publisher cuts each collar's replay timeline into
  daily messages on an SQS FIFO queue (one message group per collar, so
  each collar's messages stay in order). A processor Lambda runs each
  message through the core and saves its state (compressed) to DynamoDB
  with a write conditional on the previous message's number, so a
  retried message changes nothing; a message that changes incidents saves
  them in the same transaction. A
  notifier Lambda reads the incidents table's stream and emails
  escalated-tier incidents through SNS: at least once, never lost to a
  crash between saving and sending. For live use, a scheduled clock
  Lambda (deployed disabled) ticks every collar so a silent one still
  raises its gap alert.
- **Arrival scenarios:** each study is replayed under four seeded upload
  patterns: ideal (every fix arrives as taken), GSM (hourly uploads, 10%
  of days out of coverage, retries and duplicates), and satellite uploads
  once a day or every other day. Detection delay is measured on the
  processing clock, so slow uploads show up in every number.
