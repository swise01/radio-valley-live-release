# Radio Valley Live 1.1.0

Set up a TV wallboard with or without Home Assistant. Choose the pages you want; unconfigured pages stay out of the rotation.

## What’s new

- **Guided Home Assistant setup (experimental):** Connect your devices and choose which readings to show. If automatic matching misses a reading, you can select it manually.
- **More ways to connect:** Use browser sign-in over HTTPS where supported, or add a token manually. The Home Assistant OS add-on normally connects automatically.
- **Easier calendar and camera setup:** Review addresses before saving them. Saved private links and camera credentials aren’t shown.
- **Open Wallboard TV from Admin:** The TV view is read-only and stays separate from Admin.
- **Optional Work Calendar:** Display upcoming hourly shifts.

## Pick your download

| Platform | Download |
| --- | --- |
| Windows x64 | [Offline Setup](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Windows-x64-Offline-Setup.exe) |
| Linux x64 | [Linux installer](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Linux-x64.run) |
| Raspberry Pi ARM64 | [Pi installer](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Pi-ARM64.run) |
| Home Assistant OS | [Local add-on ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-HAOS-Local-Addon.zip) · [HAOS setup](https://github.com/swise01/radio-valley-live-release/blob/main/INSTALL.md#home-assistant-os) |
| macOS / DIY | [Python starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip). No native macOS installer. |

[Install guide](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/INSTALL.md) · [SHA-256 checksums](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/SHA256SUMS.txt) · [Corresponding project source](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Source-1.1.0-RC2-Experimental-Pi.zip)

**Windows:** Offline Setup includes the app and its runtime. It doesn’t need a GitHub connection to install. [Installer source and build instructions](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Source-1.1.0-Windows-x64-Offline-Setup.zip).

**Home Assistant OS:** Copy the local add-on files first, then [open the Home Assistant App Store](https://my.home-assistant.io/redirect/supervisor_store/) to install the add-on.

## Try it or make it yours

- [Browser demo](https://swise01.github.io/radio-valley-live-release/): Try the standalone board, Home Assistant pages, or the customized Wise HQ example. Weather simulations are labeled and silent.
- [DIY starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip): For the geeks like me who want the assembly kit. Start with Python, plain browser code, editable cards, and Val’s offline captions. [Browse or fork the source](https://github.com/swise01/radio-valley-live-release/tree/main/starter-kit).
- [Optional DIY examples](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Examples.zip): Explore Val’s Standby Desk and how the Python backend uses the National Weather Service API. They don’t run automatically.

Starter kit SHA-256: `df06624dfbccbfd198e63960ca273d4de5ba52da9950a3558a3453f3a9ea7680`

Optional examples SHA-256: `098ae0e9d2bbe1c5ddf343ee4b4b1351695bd4c5934f4e87c77d785c9523fbf8`

## What was tested

- **Linux x64 and Raspberry Pi ARM64:** Fresh installs and local viewer launches passed, including a local launch on one 64-bit Pi 3B. Pi camera playback remains experimental and opt-in; Pi HDMI, camera playback, and LAN sharing were not tested in that install check.
- **Home Assistant OS:** Package and download checks passed; installation of this exact build on Home Assistant OS has not been verified.
- **macOS:** The downloadable Python starter ran on an Intel Mac.

## Windows download verification

The downloadable Offline Setup contains the exact Windows app ZIP. A rebuild from the published installer source reproduced the EXE byte for byte. Microsoft Defender and ClamAV found no threats in that EXE. A full Windows install with this exact EXE has not been verified. Keep Windows protections on; if you get a warning or detection, don’t override it.

We checked because an earlier test build triggered a Defender flag and was quarantined. Microsoft reported no malware detected on a later test file (submission `2c172e1b-8502-4147-99a0-ca6ae2b794b2`; formal determination was pending when checked). That submission covers only the file submitted, not the Offline Setup EXE offered above.

## A note from Steven

I’ve worked hard on this, and I know you’ll find bugs I didn’t. Please [report them on GitHub](https://github.com/swise01/radio-valley-live-release/issues/new) with your OS, version, and what happened. Leave out any private links or credentials. Thanks for trying it and being patient with me.

If you’d like to support the project, you can [buy me a coffee](https://buymeacoffee.com/swise01).
