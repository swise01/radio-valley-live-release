# Radio Valley Live Connected Starter

AGPLv3 private review candidate. The connected viewer starts with a labeled fictional broadcast. Neither Home Assistant nor Docker is needed for first launch.

## Start and stop

On Mac, open **Start Radio Valley.command** or run **bash "Start Radio Valley.command"** from the extracted folder. Use Python 3.11 or newer. The launcher asks for a local admin password and creates an empty private-review-data folder on the first run. Press Control-C in Terminal to stop both listeners. Subsequent runs reuse your review settings. For another empty profile, run server.py with a new --data directory.

For the Linux LAN install, open `http://SERVER-IP:8780/` for the viewer and `http://SERVER-IP:8780/admin` for setup. On the first visit create an admin password. On subsequent visits sign in as **admin**. For Home Assistant OS, choose **Open Web UI** inside the app for the same setup editor, and use `http://HA-HOST:8780/` for the TV (or its configured host port). Choose Standalone or Connect Home Assistant, enable pages, add optional sources, preview and save. Updates appear in the viewer after saving.

For manual start, put your unique password of at least 14 characters in RVL_ADMIN_PASSWORD and run **python3 server.py --data ./private-review-data**. Use **python3 server.py --help** for separate viewer and admin ports, the relay socket, and HTTPS session cookies. The admin stays on IPv4 loopback. An authorized SSH local forward must preserve the backend admin port.

## Edit a card or scene

Admin edits brand, welcome wording, page names, headlines, order, enabled state and dwell. Display time format defaults to 24-hour and can use 12-hour AM/PM. It changes displayed times while preserving calendar input formats and durations. Saved wording does not change official alert text. Select a palette or place your own 4 MB or smaller PNG, JPG or WebP in the profile’s artwork directory and enter its filename.

The fictional card definitions are in **viewer/example-cards.js**. A sample Weather card:

    {label:'Afternoon high', value:'67', unit:'°F',
     source:'Sample forecast', status:'Partly cloudy', layout:'lead'}

Insert it into the weather scene’s cards array. Move it earlier in the array to draw it first. Use **lead** for an accent border, **wide** for a full row, or omit layout for the default. Change the order of scene objects to change the offline rotation. To add a connected scene ID, register it in settings.py and add its rendering and example data.

Open **viewer/demo.html** for the shared broadcast design offline. It has fictional readings, a populated sample calendar week, and labeled alert/standby samples. It makes no external requests. The scenic artwork uses original neutral CSS layers. The admin map uses [Natural Earth public-domain land data](https://www.naturalearthdata.com/about/terms-of-use/).

## Optional sources

- **Family Calendar.** Week is the default. In admin under **Calendars and cameras**, choose **Month** to display the current month and Next Up on larger screens. The choice persists across restarts. If the screen is compact or the monthly data is incomplete, the viewer shows Week and explains why. Events use the server’s local timezone, and an all-day event keeps its calendar date. Date-only end dates are exclusive.
- **Connected month feeds.** For recurring or calendar-defined timezone events in standalone, install `python3 -m pip install -r calendar-requirements.txt` in the app’s Python environment. The HAOS build includes the recurrence dependencies. Without them, simple one-off feeds and sample calendars work. Unsupported or unusually dense recurrence falls back to Week. The existing standalone Week adapter still shows supported one-off entries.
- **Weather.** Look up a U.S. address, pick the match, and confirm the coordinates. The lookup sends only the entered address to the [U.S. Census Geocoder](https://www.census.gov/data/developers/data-sets/Geocoding-services.html); the app does not store the address. Confirming a point on the offline map or entering latitude and longitude still works. Paste a direct YouTube URL in **Weather video URL** for optional muted video. When enabled, only the server sends the point to NWS, using Radio Valley Live’s API identification and any optional contact the installer supplied. Official forecasts and alerts use that point regardless of the outside temperature setting. Choose a valid nearby station observation or the mapped Home Assistant outside temperature. Each reading includes source and observation time. The labeled fallback is opt-in. Fresh empty alerts are distinct from stale or unknown status. [NWS API](https://www.weather.gov/documentation/services-web-api) · [NWS point alerts](https://www.weather.gov/documentation/services-web-alerts)
- **Home Assistant.** Optional. Supply your HTTPS address and choose manual token entry or the [standalone sign-in preview](HOME_ASSISTANT.md#choose-how-to-connect). The built-in slots use numeric readings, and custom cards can also show supported states. Choose whether to display labeled samples when sources are unavailable.
- **Work.** Off by default, with a separate iCal/webcal feed and two layouts described below.
- **Cameras.** Off by default. Use a private go2rtc alias or browser-ready HTTPS MP4 link per slot. See [relay setup](../relay/README.md).
- **Rehearsals.** Admin can show a timed fictional advisory, watch, warning or outage. Official notices take precedence. Rehearsals do not sound alarms or act on devices.

To opt into the private viewer, set a separate RVL_HOUSEHOLD_PASSWORD of at least 14 characters before starting. Turn off Guest under the viewer and sign in as **household**. The session expires after eight hours. Switching to Guest revokes the session and closes camera access. When serving Household off-host, keep viewer access behind a trusted HTTPS boundary and use --secure-viewer-cookies. Keep admin and the companion relay local. Tokens, feed URLs and camera addresses are write-only; your credentials belong in the owner-only profile, not this folder or Git.

## Work / Shift Calendar

**Standard** shows the event title, scheduled start from DTSTART, expected finish from DTEND if present, optional Location, and optional Expected home. **Travel / field** additionally shows ordered optional stops, travel minutes, and detail lines.

Fictional example: title **Overnight support**, Monday 22:00 to Tuesday 06:00 in the shift’s timezone; optional Location **Example Operations Center**. In the event description, enter only fields you intend to display, one per line:

    Expected home: +1 06:45
    Stop: Supply pickup | Travel: 20 min
    Stop: Site survey
    Detail: Use the main reception entrance

Expected home uses 24-hour HH:MM. Prefix +1 and a space for the next day after the shift starts. Stops use their note order. Omit the travel piece when unknown. Create a normal all-day event named Vacation, Holiday, PTO, Paid Time Off or Time Off for time off; use the calendar’s ordinary end date for multiday entries. No notes are required for a normal shift.

Two fictional weeks include an overnight shift, time off and optional travel. Empty connected Work says “No shifts listed on your Work Calendar.” A failed feed says it can’t refresh. The parser honors UTC, TZID and all-day dates, using server-local time for connected display. Recurrence rules are not expanded. Raw notes, pay figures and account data are outside the Work schema.

## Files and limits

| Files | Purpose |
| --- | --- |
| server.py, settings.py | Viewer and loopback admin, authenticated writes and settings |
| sources.py, weather.py | Read-only calendar, Home Assistant and NWS adapters |
| viewer/, admin/ | Shared broadcast renderer, samples, offline demo, setup and preview |
| relay/, relay_client.py | Pinned optional go2rtc companion and protected MP4 output |
| check_connected.py, check_relay.py | Optional synthetic review checks |
| LICENSE | GNU Affero General Public License v3 |

Official warning sound, radio reception, automation commands, synchronized ordinary rotation, recurrence expansion, and private home captions are outside this starter.

## Optional Home Assistant companion

See [entity mapping guide](docs/HOME_ASSISTANT.md), [example dashboard](examples/home-assistant-dashboard.yaml), and [Codex customization prompt](docs/CUSTOMIZE_WITH_CODEX.md). The standalone admin works without these files.

## Customize entity cards

In **Cards by scene**, select a page and add a card. Give it a display title and enter an entity ID such as sensor.example_power. After saving your Home Assistant connection, type a few characters and use **Find HA entities** if you prefer a picker. The picker returns matching IDs only and caps its results. You can always type an ID manually. Live preview reads a single validated entity from your saved connection. Sample preview uses a labeled fictional value.

Select **Number** for finite numeric states, including zero. **Status** supports common named Home Assistant states such as Open, Off, Idle and On. The board labels missing or stale readings **Unavailable**, and states incompatible with the chosen format **Unsupported**. Free-form text attributes and templates are outside these card modes. Entity IDs are kept in settings, out of viewer responses.

Use **Wide** to span two grid columns, and use **Move up**, **Move down**, **Enabled**, or **Remove card** to adjust a scene. The saved grid holds up to 8 cards per scene and 24 cards total; TV navigation pages through them while the built-in readings remain in place. Cards are private by default. Opt individual cards into **Show on Guest / LAN TV** only when you want them visible on those views.

The artwork picker reads approved PNG, JPG and WebP names from **private-review-data/artwork/** for the Mac launcher, or **artwork/** in the profile selected by the --data option. Use files no larger than 4 MB. **Export saved layout** includes design settings, entity IDs and labels. It excludes addresses, credentials and weather coordinates. Import into a draft, review it and click Save. The two launch modes use the same card and layout format.

The separate HAOS app ZIP contains the local app folder and its instructions. Clean amd64 Supervisor installs were verified during review; upgrades are not yet verified. The test simulated the documented gateway and nested ingress path and verified saved cards and artwork after a clean process restart. The packaged amd64 container rejected direct ingress, and kept its LAN viewer separate from admin. Aarch64 is declared for Supervisor builds and remains untested.

The optional sunrise and sunset line uses the saved weather pin and the NWS point timezone when NWS mode is on. If NWS mode is off, the server’s configured local timezone is used. The calculation uses the [NOAA solar equations](https://gml.noaa.gov/grad/solcalc/solareqns.PDF). The viewer hides the line when today’s pair cannot be established. The offline demo uses fictional times.

### Pick a Home Assistant device instead of copying entity IDs

In the **Home Assistant connection** section of Admin, save the existing connection, then use **Find my devices**. Pick a device (the list can include the room and source integration), review the compatible readings, apply the selections to the draft, then save. Weather stations can map outside temperature, humidity, wind speed and gust, today's rain, pressure, and UV independently. The Weather view can show those station readings alongside its separately sourced NWS forecast.

Suggestions do not replace mappings you already saved. If choices are ambiguous, select the correct reading yourself. An unavailable or renamed sensor is flagged; Radio Valley Live won't silently switch to another sensor. If Home Assistant doesn't return device metadata, use **Other readable sensors** and filter readings by name. Advanced entity-ID entry remains available. Discovery uses only read operations with the connection you saved; no additional Home Assistant administrator permission is required just to use the state-list fallback.

New Weather selections are stored separately from the six older mappings. Earlier 1.2 preview builds can still open the profile, but they don’t display the new readings. Back up the profile before switching builds; saving settings in an older build can discard the extra mappings.
