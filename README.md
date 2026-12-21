# Radio Valley Live

**A TV wallboard and wall calendar that looks like a local weather broadcast.** Run it on its own for weather and calendars, or connect Home Assistant to bring in readings from around the house. The TV opens the board in a browser. No Home Assistant dashboard or video encoder required.

[Try the browser demo](https://swise01.github.io/radio-valley-live-release/) · [Pick your installer](#install-v120) · [See screenshots](https://swise01.github.io/radio-valley-live-release/gallery.html) · [Help improve setup](#help-improve-setup)

[![Radio Valley Live Weather page in the public demo, with current conditions and forecast tiles](https://swise01.github.io/radio-valley-live-release/screenshots/visual-starter-weather.jpg)](https://swise01.github.io/radio-valley-live-release/)

## Start here

| I want to… | Start with… |
| --- | --- |
| See what it looks like | [Open the demo](https://swise01.github.io/radio-valley-live-release/). Start with **Standalone** or **With Home Assistant**, or see my customized **Wise HQ** example. |
| Put it on a TV | [Pick your installer](#install-v120), open **Admin**, choose your pages, then select **Open Wallboard TV**. |
| Take it apart and make it mine | [Get the DIY starter kit](#build-and-customize) with the Python server, browser frontend, and example cards. |

The demo uses sample or recorded readings and doesn’t connect to my house. Its weather controls are rehearsals only. Try optional animated forecast cards; installed graphics remain static by default.

## Install v1.2.0

| Platform | Download | Setup |
| --- | --- | --- |
| Windows x64 | [Offline Setup EXE](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-Windows-x64-Offline-Setup.exe) | [Windows guide](INSTALL.md#windows-x64). Includes the app and runtime; supports verified upgrades. The 1.2 tray adds an optional installer download command. |
| Linux x64 | [Linux installer](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-Linux-x64.run) | [Linux guide](INSTALL.md#linux-x64) |
| Raspberry Pi ARM64 | [Pi installer](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-Pi-ARM64.run) | [Pi guide](INSTALL.md#raspberry-pi-arm64). 64-bit OS; Pi 4/5 are the targets. |
| Home Assistant OS | [Local add-on ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-HAOS-Local-Addon.zip) | [HAOS guide](INSTALL.md#home-assistant-os). Copy the local add-on files first; this isn’t a one-click store install. |
| macOS / DIY | [Python starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) | [Starter guide](starter-kit/README.md). The earlier DIY kit remains available; no native Mac installer. |

[Release notes](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.0) · [Download checksums](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/SHA256SUMS.txt) · [Windows verification](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.0#windows-download-verification)

Keep antivirus protection on. If Windows flags a download, stop and report it. Keep Admin protected and share the read-only TV view only on a private network you trust; don’t forward its port to the internet.

## What can I put on it?

- **Without Home Assistant:** U.S. National Weather Service forecasts and alerts, a family calendar, a general hourly shift calendar, and optional cameras where supported.
- **With Home Assistant:** Add supported comfort, power, backup-power, laundry, home-status, and robot vacuum readings. Choose only the pages you want. Vacuum maps depend on a compatible integration.
- **On supported builds:** Direct Tempest is a separate, optional listening mode. Pi camera playback is experimental and off unless you enable it. See the [install guide](INSTALL.md) for platform limits.
- **When guests are over:** Windows 1.2.1 uses the same password-free, approved HTTP TV address in Home and Guest Mode. Save Guest Mode in Admin to hide private information. Other platform builds and older versions retain their existing Guest-only viewer and supported protected preview options.

### Connecting Home Assistant

**Guided setup is experimental.** It can find a device without matching every reading. Use the individual field’s entity picker for missing readings where one is available. The HAOS add-on normally connects through its built-in path. Standalone installs offer browser sign-in over trusted HTTPS where supported, with **Add token manually** as a fallback. Private LAN HTTP is supported for manual token entry but does not encrypt the token in transit. See the [connection steps](INSTALL.md#configure-the-wallboard).

## Build and customize

For the geeks out there who want the assembly kit instead of the polished installer, here you go.

- **[DIY Starter Kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip)** · A working Python backend and plain HTML/CSS/JS frontend, with fictional data, example cards, and Val’s offline captions. [Browse or fork the source](starter-kit/).
- **[Optional examples](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Examples.zip)** · See [Val’s standby caption bank and synthetic connector](starter-kit/examples/val-standby/) and [how the backend reads the NWS API](starter-kit/examples/nws/).
- **[Build from source](BUILD.md)** · Or grab just the right piece from the [component map](components/README.md): cards and Home Assistant, the managed camera relay, NWS weather, or Val. [Local card add-ons](docs/LOCAL_CARD_ADDONS.md) can extend an existing board.

## Help improve setup

I’ve done the best I can with the installers and first-run setup. I’m more at home building the graphics and the backend than packaging them for every machine, and I know there’s room to make the first five minutes easier. If you like the project and know a cleaner way to install it or connect Home Assistant, I’d really appreciate your help.

Good places to start: fewer steps on a fresh install, clearer errors when something doesn’t connect, and Home Assistant setup that lets people pick a device instead of hunting for entity IDs. An issue with a better workflow is just as useful as a pull request.

Bugs are welcome, too. [Open an issue](https://github.com/swise01/radio-valley-live-release/issues/new) with the OS, package version, the step that broke, and what you expected. Please leave out tokens, private calendar links, camera URLs, and passwords. Thanks for trying it and being patient while I work through the rough spots.

Created by **Steven Wise** · [AGPL-3.0](LICENSE) · Bundled components have their own license notices.

[![Buy Me a Coffee](https://img.shields.io/badge/Buy_me_a_coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/swise01)
