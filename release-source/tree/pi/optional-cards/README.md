# Optional Cards

These are community examples for showing **read-only Home Assistant readings** on the wallboard. They use the existing local card schema. Nothing in this folder is loaded, enabled, installed, or updated automatically.

## Try one

1. Connect your own Home Assistant and enable the example's existing scene in Radio Valley Admin. Choose readings that are okay to show on your protected Wallboard. No card is offered on Guest TV or the public demo.
2. Copy the file you want, drop the final `.example` from its name, and edit the copy. Replace each fictional `sensor.rvl_example_…` or `binary_sensor.rvl_example_…` with your mapped entity ID. Set `"enabled": true` only for cards you want. Don't edit the shipped example in place.
3. In **Admin → Cards → Local card add-ons**, find your private app-data `custom-cards` folder. Move the edited lowercase `.json` copy there, keep it owner-only, and restart the wallboard. See [Local card add-ons](../docs/LOCAL_CARD_ADDONS.md) for limits, permissions, troubleshooting, and backup. A card without a fresh reading stays hidden.

| Example | Existing page | What it can show |
| --- | --- | --- |
| `room-humidity.json.example` | Comfort | A mapped relative humidity reading |
| `ups-readings.json.example` | Backup Power | Mapped UPS battery charge, estimated runtime, and optional on-battery status. Map a reported numeric duration; it is not calculated by the card. |
| `plug-power.json.example` | Power & Energy | A smart plug's mapped instantaneous watts or kilowatts; not energy or cost |
| `uptime.json.example` | Now | A device’s numeric uptime already reported by Home Assistant. Keeps its reported unit; no conversion from a last-reboot timestamp, uptime calculation, or reachability inference. |

Keep your edited copies in your separate private app-data directory, not in the program folder or repository. Back up that directory before upgrading. A program-only upgrade should not overwrite it, but an explicit uninstall that deletes local data can. Keep filenames and card keys stable to preserve card IDs.

## Contribute a recipe

Open a pull request with a small `.json.example` file and one README row describing the existing page, the intended entity type and units, and what to expect if readings are unavailable. Use `"schema": 1`, supported card fields only, fictional `rvl_example_` entity names, and `"enabled": false` on every entry. Test a renamed, enabled copy with synthetic readings, including the configured protected viewer and Guest. A sample image, if needed for review, must contain only fictional data and public artwork.

Do not submit real entity IDs, addresses, schedules, credentials, device identifiers, private layouts/floor plans, screenshots of your home, or live data. No JavaScript, HTML, commands, dependencies, download URLs, device controls, automations, or unreviewed code. These are reading definitions for existing pages, not plug-ins that can add new pages or use new connections. The maintainers explicitly review and list each shipped example; the app doesn't fetch or pull contributions from GitHub. There is no new installer or importer.

## Edit a card in Admin instead

**Admin → Cards → Cards by scene** already has **Add card**. Pick a scene, enter a title and entity ID (or use **Find HA entities**), then choose Number or Status and Normal or Wide. You can preview a sample or a live reading, enable/disable a card, hide it without a fresh reading, move it up/down within the scene, or remove it. Keep **Show on Guest / LAN TV** unchecked for private readings. A numeric Power card can also use the circuit icon for W or kW.

A possible future **Add from template** button would use these reviewed local recipes to start a draft in this same editor: choose a recipe and its source entity or entities, preview the mapped readings, then explicitly save the private draft. It would not import arbitrary code, fetch files, replace existing cards, or change settings without Save. This folder does not implement that button.
