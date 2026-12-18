# Radio Valley Live

A customizable wall calendar and dashboard. Works on its own, with optional Home Assistant integration.

[Try the browser demo](https://swise01.github.io/radio-valley-live-release/) · [Download 1.1](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.1.0) · [Screenshot gallery](https://swise01.github.io/radio-valley-live-release/gallery.html) · [Linux standalone](#linux-standalone) · [Home Assistant OS](#home-assistant-os)

[![Home Assistant optional](docs/badges/home-assistant-optional.svg)](#home-assistant-os)

**Release candidate:** [1.2.0-rc.1 downloads](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.0-rc.1) include a separate Home Assistant RC app and an offline demo with fictional Val examples. The stable download and normal `#haos` installation channel remain at 1.1.0.

Created by **Steven Wise**. Radio Valley Live rotates through weather, energy, comfort, calendars, and other selected scenes.

## Optional weather graphics (release candidate source)

In **Admin → Local weather → Weather graphics**, select **Animated conditions and forecast tiles** and save. **Static graphics** are the default, including after an upgrade. The animation lives behind the readings and any uploaded artwork stays in place. No video download, external animation request, or Home Assistant integration is needed.

Each forecast tile uses that period’s own condition. Now and Weather use the latest verified nearby NWS station observation for the backdrop, independently of the temperature source selected in Admin. A missing, stale, or unrecognized observation leaves the static backdrop alone. If NWS is off and the standalone sampler is enabled, example graphics are clearly labeled as sample data. Official watches and advisories can keep the ordinary effects; warning takeovers and rehearsals are unchanged. Animations stop in hidden viewer tabs or when the system requests reduced motion.

This option is available in the release-candidate source. Previously built downloads are unchanged.

## Device-first Home Assistant setup (release candidate source)

Save your Home Assistant connection in Admin, then choose **Find my devices**. Pick a device such as Tempest, review the suggested readings, and save the ones you want. Missing or ambiguous readings remain editable; the picker falls back to readable sensor names if device metadata is unavailable. [See the setup guide](docs/CONNECTED_SETUP.md#pick-a-home-assistant-device-instead-of-copying-entity-ids).

## Val captions

Val adds optional offline text to the ordinary Now, Power & Energy, Comfort, and Weather pages. The master switch and each page switch are in Admin → Val captions. All five switches default on for a new or upgraded installation, and saved choices persist across restarts. Turning off one page does not affect the others. Val is independent of the alert and rehearsal controls. It disappears during official alerts, rehearsals, outages, or a lost viewer connection. Warning commentary is not included.

The 1.2 release candidate contains 40 reviewed page introductions: eight unchanged from the Val v1.5 ordinary runtime bank and 32 unchanged from the v1.6 and v2 editorial banks. They refer to the page topic without inferring a device or weather state. The server offers them only when the page has a fresh validated starter reading or clearly labeled sample data. When official weather is configured, its alert inventory must be live and empty; Weather also needs a live forecast. Missing or stale source data stays quiet. The broader authoring archive, candidates, warning material, and unmapped events are not runtime inputs. Other pages do not have a Val switch because this public app has no verified caption mapping for them. The static demo shows fictional examples labeled as such. Val requires no account, network generation service, or usage credits while running.

The wallboard runs as a web page. A small Python service sends readings, calendar entries, and settings. The browser draws the cards and clock and rotates the scenes. Normal viewing requires no server-composed video stream or encoder. Standalone and Home Assistant OS use the same renderer and settings model.

Cameras are optional and private. In the tested setup, a separate go2rtc companion repackaged compatible H.264 from RTSP into fragmented MP4 without re-encoding. The relay still carries the video traffic, and the browser decodes it. Other codecs may require changing the camera’s settings or enabling optional transcoding. WebRTC remains unverified, and the offline demo contains no real camera feeds.

![Family Calendar in the offline starter](docs/screenshots/13-family-calendar.jpg)

The [What You Can Build showcase](docs/gallery.html#what-you-can-build) has separate fictional examples for Family Calendar, Work Calendar, and Power & Comfort. These are custom design examples.

## Try the demo

[Open Radio Valley Live in your browser](https://swise01.github.io/radio-valley-live-release/). It uses the real viewer with fictional readings. The demo needs no server, account, sensors, or Home Assistant. Use the arrows or **Scene** to switch pages, **Hold** to pause, and **Scenario** to try a labeled watch, warning, outage, or recovery.

Prefer offline? Download the **Offline Demo** ZIP from [release 1.1](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.1.0), unzip it, and open **index.html**. Check out the [screenshot gallery](https://swise01.github.io/radio-valley-live-release/gallery.html) for example layouts.

## Creator’s Note

Created by Steven Wise, with development assistance from OpenAI Codex.

I built most of my own wallboard by editing the code. For this release, I tried to make setup something you can do in one sitting with the built-in editor. You can still edit the source and configuration directly if that’s how you like to work. If something feels harder than it needs to be, open an issue and tell me where you got stuck. We can make it better together.

## Download version 1.1

Get the Linux standalone, Home Assistant OS, or offline demo ZIP and its SHA-256 checksum from the [version 1.1 release](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.1.0). In the setup editor, **Display time format** switches between 24-hour time (the default) and 12-hour time with AM/PM. With a saved weather pin and a known timezone, Now and Weather show today’s estimated sunrise and sunset.

## Linux standalone

Requires Python 3.11 or newer, and Bash. Optional HTTPS also requires OpenSSL. Extract the ZIP to a permanent folder, then run the LAN launcher on your Linux server. No desktop or preselected admin password is needed.

    bash "Start Radio Valley LAN.sh"

The launcher uses the local IPv4 address selected by the default route. On a multihomed server, specify the intended trusted-LAN address instead: `bash "Start Radio Valley LAN.sh" 192.168.1.25`. Use a DHCP reservation so addresses remain stable.

| Entry | Address | Access |
| --- | --- | --- |
| TV viewer | `http://SERVER-IP:8780/` | Read-only Guest view, no password. Point your kiosk here. |
| Browser setup | `http://SERVER-IP:8780/admin` | Redirects to the separate admin page on port 8781. |

On first launch, open the setup page from a device on the same trusted LAN and create your own password within 30 minutes. The first person to finish setup becomes the administrator. Restart the unclaimed server to reopen setup if the window expires. After setup, sign in as **admin** with the password you chose. A four-digit PIN works as the password. A longer unique password is recommended, especially on a shared network. If you forget it, stop only the standalone process, remove `admin-password.json` in its data folder, and start it again. Other settings stay in place; only do this on a trusted LAN. HTTP does not encrypt admin credentials, so do not use it on a guest or shared network and do not forward either port to the internet. Stop with Control-C.

For a headless systemd server, run `bash "Install Radio Valley LAN Service.sh" SERVER-IP` as your normal Linux user, then run `sudo loginctl enable-linger "$(id -un)"` to start at boot without a login. The service leaves network and firewall settings unchanged.

Optional HTTPS: add `--lan-https` with `--lan-address` when running `server.py`. Use the same ports with `https://` for both endpoints. It generates an installation-local certificate; verify its fingerprint with `openssl x509 -in private-data/lan-admin.crt -noout -sha256 -fingerprint` before trusting it, or configure a trusted reverse proxy separately.

For loopback-only review, set `RVL_ADMIN_PASSWORD` interactively and use `python3 server.py --data ./private-data` with an SSH tunnel. That mode retains the existing optional Home Assistant sign-in preview on `http://127.0.0.1:8781/`. LAN admin uses a manually entered Home Assistant token; no OAuth redirect or household viewer is enabled by LAN quick start.

## Home Assistant OS

In Home Assistant OS, open **Settings → Apps → App store → Repositories** and add:

```text
https://github.com/swise01/radio-valley-live-release#haos
```

Install **Radio Valley Live**, select **Start**, and choose **Open Web UI**. You can also download the Home Assistant OS ZIP and place its **radio_valley_live** folder in the local apps directory. The app editor uses your Home Assistant login, without a separate password.

| Entry | Default | Access |
| --- | --- | --- |
| Admin and TV preview | **Open Web UI** in Home Assistant | Supervisor-authenticated Ingress on internal port **8099**, with no admin host port. |
| LAN TV | **http://HA-HOST:8780/** | Read-only Guest viewer. Change the host port for **8780/tcp** in the app’s Network section, or switch off **lan_tv** to disable it. |

Both packages use the same renderer and setup editor. Clean installs, Ingress access, and the read-only LAN viewer were tested on an amd64 Home Assistant OS instance during release review. Upgrades and aarch64 have not been independently tested.

## Mac review

Open **Start Radio Valley.command** for the standalone viewer and local admin ports listed above. Open **Preview HAOS Ingress.command** from the HAOS ZIP and navigate to **http://127.0.0.1:8791/** for a local, fictional simulation of the Ingress preview. The simulation needs Python 3.11 or newer, with no Docker, Home Assistant credentials, or access to your HAOS instance.

## Set up cards and sources

1. Open admin and choose **Connect Home Assistant**. Enter your Home Assistant HTTPS address. Choose **Enter a Home Assistant token**, enter a token from an account with the least access needed, and save. On standalone at the default local admin address, you can also choose **Sign in with Home Assistant (preview)** and open Home Assistant’s own sign-in page. Choose **Standalone (skip Home Assistant)** to continue without a connection.
2. Under **Cards by scene**, choose a scene, add a card, and type at least two characters of its entity ID.
3. Choose **Find HA entities**. Open the suggestions and select an ID, or type the full ID manually. The picker uses the saved HA connection, returns entity IDs only, and caps results at 65. It performs no LAN scan or HA writes.
4. Choose number or status, normal or wide, and optional Guest/LAN visibility. Preview it with sample data or read the selected entity. Reorder the cards and **Save settings**.

The sign-in preview is available in the regular standalone package at **http://127.0.0.1:8781/**. It was verified with a simulated Home Assistant server. Real-instance compatibility remains unverified. Home Assistant issues credentials with that account’s permissions, and Radio Valley Live uses them only for entity reads. The renewable authorization stays on the server and can be revoked with **Disconnect Home Assistant sign-in**. To switch from sign-in to a manual token, disconnect first. Home Assistant OS Ingress and custom admin ports use manual tokens. Standalone can also disable the option with **--disable-ha-sign-in**.

In Family Calendar, Week is the default. Choose Month in admin to show the calendar grid and Next Up on larger displays. See [calendar requirements and fallback](docs/CONNECTED_SETUP.md#optional-sources).

Built-in readings still work. Custom cards keep stable IDs and flow below the built-ins. Numeric zero stays visible. An unsupported or unavailable state gets its own label. Settings and artwork persist separately from secrets. See the [connected setup](docs/CONNECTED_SETUP.md) for the guided setup, Family and Work feeds, Standard and Travel shift layouts, NWS point weather, and the editable fictional cards.

- [Home Assistant entity guide and optional dashboard](docs/HOME_ASSISTANT.md)
- [Customize with Codex](docs/CUSTOMIZE_WITH_CODEX.md)
- [Optional go2rtc camera relay](relay/README.md) — fragmented MP4 verified with synthetic RTSP. WebRTC output is not implemented.
- [Release scope, verification and build steps](docs/RELEASE.md)

Radio Valley Live is a household display. Use established official weather and emergency channels.

## License

Radio Valley Live software by **Steven Wise** is licensed under [GNU Affero General Public License version 3](LICENSE), SPDX **AGPL-3.0-only**. This grant does not cover third-party names, marks, or separately licensed software. The optional go2rtc companion retains its [upstream MIT license](relay/LICENSE-go2rtc).

For update channels, opt-in signed portable updates, and rollback, see [Stable updates](docs/UPDATES.md).

### Optional station identity

In Admin, keep the existing Station name or choose your own, then optionally enter a short **Station ID** for the masthead and a **Home Name** for the Now page. Leave them blank to keep the existing look. Guests can see Station ID, but Home Name is shown only in signed-in Household and live Admin preview. Custom templates are only used with live readings in Household and live Admin preview. Guest and Sample use the reviewed built-in captions. They aren't included in layout exports.

Under **Val captions**, you can write an optional Now caption using `{stationID}`, `{homeName}`, or both. For example, “You're tuned to {stationID}.” It uses only the text you authored, falls back to the reviewed captions if a named value is blank or the expanded caption is over 95 characters, and follows the same Val switches, data checks, and alert restrictions as the other captions.
