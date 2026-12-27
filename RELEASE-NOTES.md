# Radio Valley Live 1.3.0

Turn a TV into your own weather and information station, with an easier path from first launch to your personalized dashboard.

## Highlights

- **Guided setup:** choose the pages you want, then set up only the necessary sources one step at a time. Weather starts with NWS, followed by optional Tempest.
- **Weather and climate:** display temperatures in Fahrenheit or Celsius; the source readings and alert thresholds retain their original semantics. Full-page static watch, advisory and warning examples are visibly labeled simulations.
- **Faster updates:** supported mapped Home Assistant readings update promptly; watches and advisories keep the normal board running, and urgent warnings retain takeover priority.
- **More optional pages:** Domestic Affairs, 3D Printer and Infrastructure, with responsive cards, seasonal accents and reduced motion. Private pages respect Guest Mode.
- **Val:** expanded reviewed ordinary broadcast-style captions, subject to fresh-reading and ordinary-context gates; no experimental racing reactions.
- **Windows upgrades:** Setup stops its own running app, waits for transient locks, and retains configuration and a rollback path.
- **A bonus for racing fans:** optional Nightshift GT consumes Forza Data Out locally. It ships disabled. [Setup](INSTALL.md#optional-racing-telemetry) · [Separate Solo install](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Solo-1.0.0-RC1.zip).

## Testing and limitations

Before final packaging, the RC6 release candidate passed the following physical/isolated installation checks:

- **Windows x64:** native RC5→RC6 in-place upgrade with existing tray/runtime running; matching installed payload manifest, retained settings and Tempest selection/listener; Defender remained enabled.
- **Linux x64:** native non-root isolated install, bundled Python runtime, Admin password/auth, TV endpoint, privacy, module configuration and Val.
- **Raspberry Pi:** physical Pi 3B (64-bit) isolated private home directory; installation manifest, loopback Admin/TV, guided setup and uninstall retaining isolated data. The existing home was safely rejected for group-writable install paths. Pi 4/5 are targets; HDMI, native camera playback and real LAN/hardware weather discovery were not tested.
- **HAOS:** package manifest and app configuration checked; the unmodified app entrypoint ran in an isolated Linux environment with synthetic Ingress auth/preview and settings tests. This is not a native Supervisor/Alpine install test.

The final 1.3.0 build keeps that installer path, includes the final weather unit and preview refinements, and was checked with real browser synthetic data, four-platform settings migration, and package/embedded-payload verification. Exact final binaries are not the RC6 test artifacts; no blanket native or antivirus certification is claimed. Keep Windows protections enabled; stop and report any detection.

## Download and upgrade

| Platform | Installer | Instructions |
| --- | --- | --- |
| Windows x64 | [Offline Setup EXE](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe) | [Windows guide](INSTALL.md#windows-x64) |
| Linux x64 | [.run](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Linux-x64.run) | [Linux guide](INSTALL.md#linux-x64) |
| Raspberry Pi ARM64 | [.run](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Pi-ARM64.run) | [Pi guide](INSTALL.md#raspberry-pi-arm64) |
| Home Assistant OS | [Local add-on ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-HAOS-Local-Addon.zip) | [HAOS guide](INSTALL.md#home-assistant-os) |

[SHA-256 manifest](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/SHA256SUMS.txt) · [Updates and rollback](INSTALL.md#updates-and-rollback) · [Public demo](https://swise01.github.io/radio-valley-live-release/)

The Windows 1.2.1 and RC6 installed update scripts selected simulated stable 1.3.0 and verified the real final EXE bytes using synthetic official metadata and offline HTTP response fixtures; the existing public GitHub stable endpoint was checked before release. Prereleases remain opt-in. RC1's legacy internal 1.3.0 version is a special same-version limitation; do not force a downgrade.

Thanks for trying Radio Valley Live. Bugs are possible; [submit an issue](https://github.com/swise01/radio-valley-live-release/issues/new) with platform, release version and reproduction steps. Please omit tokens, passwords, private camera URLs and household data.
