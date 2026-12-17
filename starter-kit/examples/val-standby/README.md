# Val v5.2: Standby Desk and connector

This is an **optional developer example**. The base kit keeps its simple captions. The installed wallboard and live demo do not load this example, and no integration is enabled by downloading it.

- **banks/**: all 278 retained v5.2 Standby Desk captions, including 258 for the displayed off-air rotation and separate before/after lines. IDs and text are unchanged.
- **reference_offair.py**: the v5.2 reference connector/selector. It accepts a typed frame and a caller-owned ledger. It cannot connect to a device or Home Assistant, and it will not return a caption outside explicit synthetic mode.
- **offair-cues.proposed.v5.2.json**: the frame contract, gates and proposed timing, all disabled by default.
- **example.py**: an offline sequence with a confirmed outage, a repeated render during the dwell, warning preemption, and verified recovery.
- **facts/source-ledger.json**: sourcing for the evergreen facts. It is not fetched over the network.
- **earlier-content/**: optional station and example robot caption banks from v5 and v5.1. These use different cue contracts, are data-only, and must not be loaded into the Standby Desk rotation. The [earlier public v2 collection](https://github.com/swise01/radio-valley-live-release/tree/main/extras/val) is also available separately.

From this directory, run **python3 example.py** and **python3 -m unittest -v test_offair**. No pip or external connection is needed.

## Wiring it into a fork

Start with synthetic frames like **example.py**. Keep the host application in charge of the current scene and priority. The connector receives structured truths, not raw sensor IDs or a vague “it looks offline.” Feed it a fresh, verified scene, source state and priority state; keep the same episode ID through a flapping connection. Hold the selector ledger across polls and discard old captions immediately when eligibility fails. Render only the returned caption text beside the rest of the board.

The Standby Desk line must never hold up the offline screen, recovery, or an alert. Suppress on Guest, warnings, tests, blocked privacy and unknown priority. Do not mark guessed values as verified or turn the synthetic example into a production adapter by changing one flag. The full private editorial archive, logs, real bindings, original household configurations, and warning jokes are not included.
