# Radio Valley Live 1.0

[![Buy me a coffee](https://img.shields.io/badge/Buy_me_a_coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/swise01)

A customizable wall calendar and dashboard. Works on its own, with optional Home Assistant integration.

[Try the browser demo](https://swise01.github.io/radio-valley-live-release/) · [Download the latest release](https://github.com/swise01/radio-valley-live-release/releases/latest) · [Screenshot gallery](https://swise01.github.io/radio-valley-live-release/gallery.html) · [Linux standalone](#linux-standalone) · [Home Assistant OS](#home-assistant-os)

[![Home Assistant optional](docs/badges/home-assistant-optional.svg)](#home-assistant-os)

Created by **Steven Wise**. Radio Valley Live rotates through weather, energy, comfort, calendars, and other selected scenes.

The wallboard runs as a web page. A small Python service sends readings, calendar entries, and settings. The browser draws the cards and clock and rotates the scenes. Normal viewing requires no server-composed video stream or encoder. Standalone and Home Assistant OS use the same renderer and settings model.

## Try the demo

[Open Radio Valley Live in your browser](https://swise01.github.io/radio-valley-live-release/). Starter uses the installed viewer’s design with fictional readings; What’s Possible illustrates the author’s expanded home build with fictional data. The demo needs no server, account, sensors, or Home Assistant. Choose **Starter** for included page types or **What’s Possible** for expanded fictional custom layouts. Use the arrows or **Scene** to switch pages, **Hold** to pause, and **Alert Example** to preview advisory and watch headers, full-screen warnings, public safety, the silent NWS test, or a service outage and recovery. Optional gentle display motion shifts the normal header and background slightly on larger screens, honors reduced motion, and rests during alerts. It is not a burn-in prevention guarantee. The fictional weather warning previews can play the live Alabama Weather Network feed. It can start automatically, muted, if the viewing browser allows autoplay for the site. In Safari on Mac, open Website Settings and set Auto-Play to Allow All Auto-Play for the site ([Apple guide](https://support.apple.com/en-gb/guide/safari/ibrw29c6ecf8/mac)). If autoplay is blocked, press Play in the video; use the on-screen switch to enable sound. The demo never issues real alerts.

Prefer offline? Download the **Offline Demo** ZIP from [the latest release](https://github.com/swise01/radio-valley-live-release/releases/latest), unzip it, and open **index.html**. Check out the [screenshot gallery](https://swise01.github.io/radio-valley-live-release/gallery.html) for example layouts.

![Weather in the updated hosted What’s Possible demo](docs/screenshots/visual-possible-weather.jpg)

The [updated screenshot gallery](docs/gallery.html) separates Starter page types from What’s Possible, the expanded fictional scene examples. The expanded home-build gallery uses original layouts with fictional data; it is not a list of integrations included out of the box.

## Download the latest release

Get the Linux standalone, Home Assistant OS, or offline demo ZIP and its SHA-256 checksum from the [latest release](https://github.com/swise01/radio-valley-live-release/releases/latest). In the setup editor, **Display time format** switches between 24-hour time (the default) and 12-hour time with AM/PM. With a saved weather pin and a known timezone, Now and Weather show today’s estimated sunrise and sunset.

## Weather and alerts

Confirm your U.S. location in Setup for a seven-day NWS forecast and nearby station readings. No personal weather station or Home Assistant connection is required. Optional Home Assistant readings can fill in or override mapped fields.

With a saved NWS location, advisories and watches use the header while ordinary pages keep rotating. Warnings use a red full-screen masthead; verified urgent public-safety alerts use a blue full-screen layout. Read the official headline, affected area, instructions and times. Stale or unavailable status is labeled. In **Admin → Setup → Weather**, set **Public warning video URL** to an optional public YouTube link or video ID. It can appear on supported weather warnings (including Guest TV) and starts muted. Use **Unmute video** or the player controls when you want sound. Ending or replacing the warning clears audio and removes the player. Admin rehearsals are fictional and do not trigger devices or alarm sounds. The dedicated NWS test and public-safety screens do not load the warning video. See [weather and alert setup](docs/WEATHER_LAYOUT.md).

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

Official 1.0 is a clean-install branding reset. Home Assistant uses internal version 1.0.0; the earlier numbered public tests may report a higher numeric version. Do not treat this as a one-click Supervisor update from those tests. See [installation and legacy migration guidance](docs/RELEASE.md).

In Home Assistant OS, open **Settings → Apps → App store → Repositories** and add:

```text
https://github.com/swise01/radio-valley-live-release#haos
```

Install **Radio Valley Live**, select **Start**, and choose **Open Web UI**. You can also download the Home Assistant OS ZIP and place its **radio_valley_live** folder in the local apps directory. The app editor uses your Home Assistant login, without a separate password.

| Entry | Default | Access |
| --- | --- | --- |
| Admin and TV preview | **Open Web UI** in Home Assistant | Supervisor-authenticated Ingress on internal port **8099**, with no admin host port. |
| LAN TV | **http://HA-HOST:8780/** | Read-only Guest viewer. Change the host port for **8780/tcp** in the app’s Network section, or switch off **lan_tv** to disable it. |

Both packages use the same renderer and setup editor. Clean installs, Ingress access, and the read-only LAN viewer were tested on an amd64 Home Assistant OS instance during release review. Earlier numbered tests included a populated in-place Supervisor update; official 1.0 is intended for clean installation. A lower numbered Supervisor migration is not claimed. aarch64 and backup restoration have not been tested.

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
- [Release scope, verification and build steps](docs/RELEASE.md)

## Optional camera feeds

Cameras are optional and private. In the tested setup, a separate go2rtc companion repackaged compatible H.264 from RTSP into fragmented MP4 without re-encoding. The relay still carries the video traffic, and the browser decodes it. Other codecs may require changing the camera’s settings or enabling optional transcoding. WebRTC remains unverified, and the offline demo contains no real camera feeds.


See the [optional go2rtc camera relay guide](relay/README.md).

## Val captions

Val adds optional offline captions to Now, Power & Energy, Comfort and Weather without requiring any Home Assistant entity mapping. Backup Power captions are available only on the fictional sample page because the starter cannot establish normal UPS operation. The master and individual page switches are in Admin → Val captions. Choices persist across restarts. A page visit keeps its first eligible caption; alerts, tests, outages, disconnections and disabling captions clear it for that visit. If official weather is configured, unknown or active alerts inhibit all captions and an unavailable forecast inhibits Weather captions. Generic page introductions do not assert actual readings or device state.

The public bank combines reviewed Val v1.5, v1.6 and v2 lines. For more optional examples, browse or download [option-Val content](https://github.com/swise01/radio-valley-live-release/tree/main/extras/val), a separate 5,080-caption reference pack disabled by default. The separate **Advanced Val** download is optional, includes typed cue contracts and a local wiring guide, and is never loaded by default. No runtime AI, account or credits are required. The browser demo uses fictional examples only.

## Creator’s Note

Created by Steven Wise, with development assistance from OpenAI Codex.

I built most of my own wallboard by editing the code. For this release, I tried to make setup something you can do in one sitting with the built-in editor. You can still edit the source and configuration directly if that’s how you like to work. If something feels harder than it needs to be, open an issue and tell me where you got stuck. We can make it better together.

Radio Valley Live is a household display. Use established official weather and emergency channels.

## License

Radio Valley Live software by **Steven Wise** is licensed under [GNU Affero General Public License version 3](LICENSE), SPDX **AGPL-3.0-only**. This grant does not cover third-party names, marks, or separately licensed software. The optional go2rtc companion retains its [upstream MIT license](relay/LICENSE-go2rtc).
