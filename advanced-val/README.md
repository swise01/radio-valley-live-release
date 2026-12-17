# Advanced Val v2 — voluntary wiring pack

This is a separate, archived development example. [Current Val code and Standby Desk examples](../components/val/README.md) are indexed separately. It contains a curated set of v1.6/v2 captions and neutralized typed cue contracts rooted in verified scene/event families. No household configuration, private identity, or sensor mapping is supplied. The public default uses only scene-neutral lines and needs no HA entity mapping.

## Local integration

1. Extract this pack outside the public app. Copy `config.example.json` to a private local configuration. Keep `enabled: false` until validation and approval.
2. Select exact cue IDs from `bank.json`. Use your own local read-only HA access. Verify the source's exact state, units, `last_updated`/`last_reported`, availability and meaning. Never upload entity lists or credentials. Configure freshness lower than 900 seconds as appropriate; stale, missing, ambiguous, unavailable or incompatible values must mark the cue ineligible.
3. Implement a local adapter producing a typed fact frame. The reference `selector.py` includes an example HA-shaped action converter and validates explicit guards and exact event identity; it deliberately does not discover or contact HA. Run `python3 -m unittest -v` in this folder, then test your adapter against fictional matching, missing, stale, incompatible, privacy, alert, rehearsal and disconnect fixtures. Only after approval set `enabled: true`, and list the exact reviewed `approved_cues`. You must wire `pick()` into your local fork's server selection; the stock app never reads this file.
4. At a new scene visit, evaluate one exact eligible cue and use the selected caption. Pin the first eligible ID/text across polls; on loss of eligibility or safety/privacy suppression hide immediately and seal the visit until the next scene visit. No generic fallback during alerts; no changes to official text or audio. Recheck all gates before display. Respect the existing master and page switches. Never pass raw HA values to the caption or browser.

## Bindings still required

| Cue family | Local verified signal | Reject |
|---|---|---|
| Now daypart/season | explicitly configured local time zone, current clock, documented local hour boundaries/hemisphere and season convention | unknown zone, assumed daylight, inferred weather or activity |
| Weather temperature trend | same independently fresh local observation source and complete comparable temperature sample windows normalized to °C; verified threshold | forecast, partial windows, missing units, hazardous conditions |
| Water scene introduction | separately implemented ordinary public-safe Water page and fresh verified nonurgent utility data | gas alarm, leak, unknown or stale data; the stock app does not ship this scene |
| Comfort action | actual climate entity `hvac_action` exact cooling/heating/fan, `last_reported`, not requested HVAC mode | idle/off/unknown, inferred equipment, stale |
| Comfort comparison | two independently fresh synchronized numeric temperatures normalized to °C; define and test a documented equality tolerance and no hazardous conditions | mismatched units, time skew, unknown, unverified location |
| Power trend | same aggregate demand source in W; complete comparable observation windows, no gaps, configured threshold and current timestamp; produce exact rising/falling/steady result | guessed loads, partial buckets, energy (Wh) as power (W), utility/UPS emergency |
| Weather observation | independently verified fresh local observation classified by exact structured state (clear/cloudy/partly cloudy/rain), not forecast text or an inference from temperature | uncertain sky state, stale, any alert or urgent action, thunder/hail/freezing/extreme weather |

Every frame must declare `fresh`, `verified`, `eligible`, `mapping_confirmed`, `publication_approved`, `scene_eligible` and its exact event predicate as true, plus the eight guards as false. `observed_at` and `max_age_seconds` are numeric epoch seconds and age allowance. Local adapter owns the actual typed conversion and verification; `event` is the exact `target` in the cue. Do not fabricate the flags. A missing field fails closed. No warnings, UPS safety, private schedules, occupancy, laundry, individual loads, cameras, or alarms are in this pack. Water is optional and needs an independently implemented local scene.

## Rollback / unregister

Set `enabled: false`, remove the local adapter registration and restore the previous local `server.py`/settings from backup, restart only your app after approval, and verify no advanced cue is sent. Existing public Val toggles remain available. No HA automation or entity is created by this pack.

## Copyable AI wiring request

> Help me wire this optional Advanced Val pack into my local Radio Valley Live fork. Inspect my existing app and actual read-only HA state locally. Use only explicitly approved cues and verify exact source semantics, units, timestamps, availability, comparison windows, and privacy. Keep local mappings, credentials and raw data private. Make a reversible isolated candidate, keep the default scene-neutral mode and master/page switches, and prove positive and missing/stale/incompatible/alert/Guest/test/offline fixtures plus one-caption-per-visit suppression. Show me the proposed diff and rollback. Do not publish, change HA, or deploy to production without my explicit approval. Leave uncertain/unmapped cues disabled.
