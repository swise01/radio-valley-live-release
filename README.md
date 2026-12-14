# Radio Valley Live

A customizable wall calendar and dashboard. Works on its own, with optional Home Assistant integration.

[Try the offline demo](#try-the-offline-demo) · [Screenshot gallery](docs/gallery.html) · [Linux standalone](#linux-standalone) · [Home Assistant OS](#home-assistant-os) · [Mac review](#mac-review)

[![Home Assistant optional](docs/badges/home-assistant-optional.svg)](#home-assistant-os)

Created by **Steven Wise**. Radio Valley Live rotates through weather, energy, comfort, calendars, and other selected scenes.

The wallboard runs as a web page. A small Python service sends readings, calendar entries, and settings. The browser draws the cards and clock and rotates the scenes. Normal viewing requires no server-composed video stream or encoder. Standalone and Home Assistant OS use the same renderer and settings model.

Cameras are optional and private. In the tested setup, a separate go2rtc companion repackaged compatible H.264 from RTSP into fragmented MP4 without re-encoding. The relay still carries the video traffic, and the browser decodes it. Other codecs may require changing the camera’s settings or enabling optional transcoding. WebRTC remains unverified, and the offline demo contains no real camera feeds.

![Family Calendar in the offline starter](docs/screenshots/13-family-calendar.jpg)

The [What You Can Build showcase](docs/gallery.html#what-you-can-build) has separate fictional examples for Family Calendar, Work Calendar, and Power & Comfort. These are custom design examples.

## Try the offline demo

Use the [private candidate ZIP](https://github.com/swise01/radio-valley-live-release/archive/refs/heads/main.zip), extract it, and open **viewer/demo.html** for a quick look. For both install bundles, run `python3 scripts/build_release.py review-output` and follow the platform instructions below. The demo starts with fictional readings and rotates automatically. Use the arrows or **Scene** to switch pages, **Hold** to pause, and **Scenario** to try a labeled watch, warning, outage, or signal recovery. It needs no server, sensor, account, or internet request.

The separate **pages-demo** branch contains the same offline experience at its root. Open its **index.html** from a downloaded copy, or serve that folder locally. The Pages site is not enabled for this review.

## Creator’s Note

Created by Steven Wise, with development assistance from OpenAI Codex.

I built most of my own wallboard by editing the code. For this release, I tried to make setup something you can do in one sitting with the built-in editor. You can still edit the source and configuration directly if that’s how you like to work. If something feels harder than it needs to be, open an issue and tell me where you got stuck. We can make it better together.

## Download a preview

Get the Linux standalone, Home Assistant OS, or offline demo ZIP and its SHA-256 checksum from the [private releases page](https://github.com/swise01/radio-valley-live-release/releases). In the setup editor, **Display time format** switches between 24-hour time (the default) and 12-hour time with AM/PM. With a saved weather pin and a known timezone, Now and Weather show today’s estimated sunrise and sunset.

## Linux standalone

Requires Python 3.11 or newer. From the extracted standalone directory run these commands in Bash:

    read -rsp 'Local admin password (14+ characters): ' RVL_ADMIN_PASSWORD
    printf '\n'
    export RVL_ADMIN_PASSWORD
    python3 server.py --data ./private-data
    unset RVL_ADMIN_PASSWORD

| Entry | Default | Access |
| --- | --- | --- |
| TV viewer | http://127.0.0.1:8780/ | Read-only Guest view. Listener is loopback by default. |
| Admin | http://127.0.0.1:8781/ | Loopback-only HTTP Basic sign-in. User **admin**, password set above. |
| Household viewer | http://127.0.0.1:8780/household/ | Available after setting a separate RVL_HOUSEHOLD_PASSWORD. User **household**. Private content must also be enabled. |

Run **python3 server.py --help** to change viewer/admin ports or add an optional private relay socket. Off-host viewing is opt-in. Set **--viewer-host** deliberately and use an access-controlled LAN or HTTPS reverse proxy. Use **--secure-viewer-cookies** behind HTTPS for off-host Household sessions. Keep the admin on loopback or access it through an already authorized local forward. A local forward for admin must preserve the admin port. Stop both listeners with **Control-C**.

## Home Assistant OS

Use the **radio_valley_live** folder inside the HAOS package from a reviewed release build. Place it in the local apps directory of an authorized disposable HAOS instance, reload local apps, install **Radio Valley Live**, and choose **Open Web UI**.

| Entry | Default | Access |
| --- | --- | --- |
| Admin and TV preview | **Open Web UI** in Home Assistant | Supervisor-authenticated Ingress on internal port **8099**, with no admin host port. |
| Optional LAN TV | Disabled | Read-only Guest viewer. Turn on **lan_tv** and map container port **8780/tcp** to a host port. Then open **http://HA-HOST:HOST-PORT/** on the trusted LAN. |

The installable app is built from the same source as standalone. The amd64 image and a Supervisor-style ingress preview were tested in isolation. A real Supervisor install, upgrade and aarch64 execution are still unverified. Use the local preview for review without installing into an existing HAOS system.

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
