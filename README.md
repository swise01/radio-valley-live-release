# Radio Valley Live

**Turn a TV into your own local-weather-style home dashboard.** A self-hosted wallboard for weather, calendars and everyday household information, with optional Home Assistant integration.

[Live demo](https://swise01.github.io/radio-valley-live-release/) · [Download](#download) · [Setup guide](INSTALL.md) · [Screenshot gallery](https://swise01.github.io/radio-valley-live-release/gallery.html) · [Build your own](#make-it-yours)

[![Radio Valley Live sample forecast: large local conditions, humidity, wind, and seven-day outlook against a dark sky](docs/screenshots/visual-starter-weather.jpg)](https://swise01.github.io/radio-valley-live-release/)

*Fictional demo readings, not a live forecast.*

Radio Valley Live runs on a computer or home server and displays in a browser. Start with just a weather station-style screen and your calendar, or build a rotating dashboard that shows what matters in your home. Choose the pages you want; you don't need a dashboard designer, video encoder, subscription or Home Assistant to get started.

## What can it show?

| On its own | With optional Home Assistant |
| --- | --- |
| U.S. National Weather Service conditions, forecasts and alerts | Indoor comfort, humidity and air quality |
| Family and hourly shift calendars | Energy usage, power and backup power |
| Camera views where supported | Laundry, security status and compatible vacuum maps |
| Optional direct Tempest weather station | Custom mapped cards and device readings |

- Large, readable, broadcast-inspired graphics intended for TVs, with configurable page rotation.
- Ordinary weather notices stay visible; urgent warnings can take over the screen. Keep official emergency alert delivery enabled separately.
- Meet Val, an optional on-screen presenter with short, offline captions.
- Optional private pages, Guest Mode and protected administration.
- Version 1.3 adds guided module selection, faster supported sensor updates, Domestic Affairs, 3D Printer and Infrastructure cards, seasonal themes and reduced-motion options.

## Download

**Radio Valley Live 1.3.0** is the current release. Back up your configuration before upgrading. Previous stable versions remain available in [All releases](https://github.com/swise01/radio-valley-live-release/releases).

| Platform | Download 1.3.0 | Guide |
| --- | --- | --- |
| Windows x64 | [Offline Setup EXE](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe) | [Windows](INSTALL.md#windows-x64) |
| Linux x64 | [Linux installer](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Linux-x64.run) | [Linux](INSTALL.md#linux-x64) |
| Raspberry Pi ARM64 | [Pi installer](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Pi-ARM64.run) | [Pi](INSTALL.md#raspberry-pi-arm64) |
| Home Assistant OS | [Local add-on ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-HAOS-Local-Addon.zip) | [HAOS](INSTALL.md#home-assistant-os) |
| macOS / DIY | [Python Starter Kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) | [DIY](starter-kit/README.md); no native Mac installer |

[Release notes](RELEASE-NOTES.md) · [SHA-256 checksums](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/SHA256SUMS.txt) · [All releases](https://github.com/swise01/radio-valley-live-release/releases)

Previous stable downloads: [Windows 1.2.1](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.1) · [Linux/Pi/HAOS 1.2.0](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.0).

Windows Offline Setup includes the application and runtime; it doesn't need to download the app while installing. Pi targets 64-bit Pi 4/5; Pi 3 support and experimental local camera playback have limited coverage. HAOS uses a local add-on ZIP, not a one-click App Store install. Platform requirements and limitations are in the [installation guide](INSTALL.md).

## Set up your wallboard

1. Install the package for your platform and open Admin.
2. In Guided Setup, choose the pages you'd like to see. Connect Home Assistant only if you want its device readings.
3. Choose Fahrenheit or Celsius, then configure a forecast location and alert preferences if using weather. If you own a Tempest, you can optionally connect it afterwards.
4. Select devices or map readings for your chosen pages. Review the configuration and save.
5. Open **Wallboard TV** in a browser on an authorized display.

[![RC6 Guided Setup choosing optional Home Assistant modules with a preview of selected pages](docs/prerelease-preview/rc6-guided-setup.png)](INSTALL.md#configure-the-wallboard)

*Guided setup example, configured with fictional data only.*

Guided Home Assistant discovery is experimental; it may not match every entity. You can use individual field selection, manual entity IDs and full settings. Browser sign-in requires trusted HTTPS where supported; manual token entry on explicitly entered private LAN HTTP is available but does not encrypt the token in transit. See [connection help](INSTALL.md#configure-the-wallboard).

## Privacy, safety and updates

- The public demo uses sample or recorded readings and doesn't connect to my home. Its weather alert controls are rehearsals.
- Keep Admin protected and share the read-only TV only on a trusted private network. The Windows 1.2.1/1.3 TV address supports Home and Guest Mode on the same approved HTTP link; other versions/platforms retain their existing access model. Guest Mode hides private pages. Never forward the viewer or Admin port to the internet.
- Some integrations fetch data from external services (such as NWS and your calendar provider); they require network access.
- Verify each downloaded file's SHA-256. Keep antivirus protection enabled; if a warning appears, stop and report it. The checksum identifies the release file, not an independent publisher signature.
- [Updating and rolling back](INSTALL.md#updates-and-rollback): Windows 1.2.0/1.2.1 and 1.3.0 have a user-invoked stable updater; prereleases remain manual opt-in. Linux/Pi and the local HAOS add-on use manual update paths. The older RC1 version needs special attention before moving to a final 1.3.0 build.

See [tested versus supported features](RELEASE-NOTES.md#testing-and-limitations) for the exact scope of verification.

## Optional bonus: Nightshift GT

I built a Forza telemetry dashboard for my own living room and thought other racing fans might enjoy it. It is completely optional. With the receiver disabled (the default), it doesn't listen for race data. If you want it, enable Racing Telemetry in Admin, configure the console's private address and the game’s Data Out destination, and choose which displays may see it.

[Set up Forza telemetry](INSTALL.md#optional-racing-telemetry) · [Nightshift GT Solo](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Solo-1.0.0-RC1.zip) · [Offline racing demo](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Offline-Demo-1.0.0-RC1.zip)

## Make it yours

For the geeks out there who just want the assembly kit like I did, here you go.

- [DIY Starter Kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) — Python backend, plain HTML/CSS/JS frontend, sample cards and Val's offline captions. [Source](starter-kit/).
- [DIY examples](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Examples.zip) — [Val's connector and caption examples](starter-kit/examples/val-standby/) and [the NWS API](starter-kit/examples/nws/).
- [Component map](components/README.md), [build guide](BUILD.md), [1.3.0 corresponding source](release-source/README.md) and [optional local card add-ons](docs/LOCAL_CARD_ADDONS.md).

## Help improve it

This started as my own home dashboard. I've put a lot of work into making it something others can use, but I know there are bugs and different setups I haven't seen yet. If you have a simpler installation method, a card idea, or a fix, I'd love to see it.

[Open an issue](https://github.com/swise01/radio-valley-live-release/issues/new) with your OS, package version, the step that broke and the expected behavior. Leave out passwords, tokens, private calendar links, camera URLs and household data. Pull requests and feedback are very welcome.

Created by **Steven Wise** · [AGPL-3.0](LICENSE) · Bundled components have their own license notices.

[![Buy Me a Coffee](https://img.shields.io/badge/Buy_me_a_coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/swise01)
