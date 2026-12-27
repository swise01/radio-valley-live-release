# Install Radio Valley Live

> **Radio Valley Live 1.3.0.** Back up your configuration before upgrading. See [test coverage and limitations](RELEASE-NOTES.md#testing-and-limitations). Keep Windows protections on; stop if flagged.

Choose the instructions for the build you downloaded. Check that your package name, architecture and SHA-256 match the release page. There is no native macOS installer in this release; use the Python starter kit below.

## Windows x64

1. [Download Windows x64 Offline Setup](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe). The app and runtime are built in. It installs without contacting GitHub. Live forecasts and other network features still need connectivity.
2. Compare the EXE's SHA-256 against [SHA256SUMS.txt](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/SHA256SUMS.txt), then run it with Windows protections on. If it is blocked or flagged, stop and report the message. Setup handles a fresh installation or in-place upgrade. The RC5→RC6 native Windows upgrade was verified with the app running; 1.3.0 retains the automatic shutdown and safe swap improvements. Final packaging and UI regression checks are separate from native RC6 testing. Back up your existing Radio Valley Live data first; do not uninstall the older version before the upgrade.
3. Keep Admin local unless you independently opt in to protected LAN Admin. Share the read-only Wallboard only with a trusted private network.
4. Open Admin, create the app password when prompted, and run Guided Setup. Use **Open Wallboard TV** or the tray shortcut. With Windows 1.3 (same behavior as 1.2.1), this normal password-free HTTP address shows Home by default. Save Guest Mode in Admin to hide private information on the same address. Older releases can remain Guest-only until updated; use the tray’s verified TV sharing setup for the approved home network. If you uninstall through Windows Installed Apps, review the option to retain your settings.

For installed 1.2.0 and newer versions, the tray’s **Install newer release…** checks stable releases only. Prereleases must be downloaded manually. For stable releases, the tray action works as follows. This verifies the official HTTPS release metadata, downloads the matching Setup, checks file size and SHA-256, and asks you to confirm via Setup. The old 1.1.0 tray checks only; run this Offline Setup once to get the new command. No independent publisher signature is asserted. Portable ZIP copies are not supported by the installed-product updater.

See [Windows download verification](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.3.0#windows-download-verification) for validation and test coverage.

## Linux x64

[Download Linux x64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Linux-x64.run).

1. Download the Linux x64 **.run** file. From a terminal run `bash ./Radio-Valley-Live-1.3.0-Linux-x64.run` as your regular user, not with sudo. Requires a glibc x86-64 host and standard command-line utilities.
2. Run `~/.local/opt/radio-valley-live-1.3.0/start`. For headless setup, run the launcher’s `--help` for the protected first-run password method and the package’s exact sharing options.
3. Open the Admin and TV addresses the launcher prints. Protect Admin with a password; if your package offers self-hosted HTTPS for LAN Admin, verify the displayed address and certificate as documented. A self-signed certificate may cause a browser warning. Never forward either port to the internet.
4. For an upgrade, back up the separate state directory, stop the old app, run the newer installer, and start from its new versioned directory. The old program directory remains untouched; updates are not automatically downloaded. Restore the compatible state backup before rolling back.

## Raspberry Pi ARM64

[Download Raspberry Pi ARM64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-Pi-ARM64.run).

1. Use Raspberry Pi OS 64-bit or compatible Debian ARM64. The target is Pi 4/5; The RC6 predecessor was installed and launched natively on one 64-bit Pi 3B in an isolated private home directory. HDMI, LAN streaming, Tempest and live NWS were not checked there. A distro Python 3.11–3.13 with SQLite, TLS, certificates and time zones is required.
2. The install path under your home directory must be owner-controlled and not group/other writable. Inspect with `ls -ld "$HOME" "$HOME/.local" "$HOME/.local/opt"` (paths may not exist yet). If a directory you own is group-writable, narrow that exact directory with `chmod g-w path` only if you understand its use; never recursively change permissions. A private user/home is an alternative. Run `sh ./Radio-Valley-Live-1.3.0-Pi-ARM64.run --verify`, then run the same command without `--verify` as a regular user. Start with `~/.local/opt/radio-valley-live-pi-1.3.0/start`.
3. Use the printed Admin and TV addresses for headless use. For HDMI, start the included `kiosk` launcher from a desktop session with Chromium installed separately. Exit the kiosk with Alt+F4.
4. For an upgrade, back up the separate state directory, stop the old board/server, install the new version, and launch its new directory. No automatic downloader is installed. The prior program remains intact; use its own installer to uninstall only when desired. Restore the compatible state backup before rollback.
5. Pi camera playback is Experimental and off until enabled in Admin. This release includes the hardened ARM64 relay, but no native Pi playback test was run. Pi 3 camera compatibility is unverified.

## Home Assistant OS

[Download Home Assistant OS add-on](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0/Radio-Valley-Live-1.3.0-HAOS-Local-Addon.zip).

This release uses a local add-on ZIP rather than a Supervisor repository. Extract its `radio_valley_live` directory into the Home Assistant host’s `/addons` directory; refresh the add-on store, install the local Radio Valley Live add-on, and start it. This method uses Supervisor to build the image, so the first install can take time. To upgrade an existing local app, back up its app data, replace only the local source directory with the new ZIP of the same slug, refresh the store and choose Update. Do not uninstall or recreate the app. A populated 1.2.0 to 1.3.0 candidate update and clean reinstall passed in an isolated HAOS VM; the final viewer-only polish was separately browser-tested. This does not claim an automatic update for a separately subscribed historical App Store branch.

[![Open the Home Assistant App Store](https://my.home-assistant.io/badges/supervisor_store.svg)](https://my.home-assistant.io/redirect/supervisor_store/)

This opens the store in your Home Assistant. Copy the local ZIP contents first; the button does not add or install the app.

Choose **Open Web UI** for Admin through Home Assistant. The add-on normally connects using its built-in access; the read-only Wallboard has a separate password-free, Guest-only HTTP LAN address. Private Admin and preview remain behind authenticated Home Assistant Ingress. Do not expose that address to the internet. If Admin uses Home Assistant’s web UI on your installation, follow the URL and access guidance for that UI rather than forwarding the viewer port.

## macOS or DIY

[Download Python starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) and follow the [starter guide](starter-kit/README.md). This is not the full installer.

## Updates and rollback

Back up your existing configuration before changing versions. Release candidates are deliberately opt-in, so the stable update checker will not select an RC.

| Installed Windows version | How to update |
| --- | --- |
| 1.1.0 | Its tray checks releases but does not download Setup. Download the newer official Offline Setup manually. |
| 1.2.0 or 1.2.1 | **Install newer release…** checks the official GitHub stable release, verifies the matching ZIP/Offline Setup metadata, downloads Setup, checks size and SHA-256, then asks you to confirm the upgrade. |
| 1.3 RC1 | The first published RC used the internal version `1.3.0`. A future stable `1.3.0` is not recognized as newer; the existing updater can find a later stable version such as `1.3.1`. To move off RC1, the verified legacy candidate transition requires the exact published RC1 manifest; if you cannot upgrade, contact support rather than forcing a downgrade or reinstall. |
| 1.3 RC2–RC6 | The stable updater understands release-candidate numbering and can select the published stable 1.3.0. Prereleases remain manual. |
| 1.3.0 | Use the tray action when a later stable version is published. |

The stable updater expects matching, uploaded, official assets for the new stable tag: `Radio-Valley-Live-<version>-Windows-x64.zip` and `Radio-Valley-Live-<version>-Windows-x64-Offline-Setup.exe`, with GitHub SHA-256 metadata. It never deliberately installs a prerelease, downgrades or overwrites a same-version installation. If release checking or downloading fails, keep your installed copy, use the [official release page](https://github.com/swise01/radio-valley-live-release/releases) and verify the published checksum. Do not disable TLS or antivirus checks.

The active Windows app and its own tray/runtime are stopped automatically during an in-place upgrade. 1.3.0 retains the prepared rollback path for failed upgrades. Downgrades are not ordinary supported in-place updates; if rollback is necessary, preserve your settings backup and reinstall the verified older build with a compatible configuration using the documented uninstall/install path. Do not erase the settings when uninstalling unless you want a clean start.

On Linux and Pi, download the appropriate new installer, back up the separate state directory, stop the old app and run the new package; its versioned directory is separate. On HAOS, back up the app data, replace the local add-on source with the new version of the same slug, refresh the store and choose Update. The local app package has no custom automatic GitHub downloader.

## Configure the Wallboard

Start Guided Setup by choosing the modules you want. Leave Home Assistant unselected for standalone weather, calendars and cameras; select it for optional device pages. **Guided Home Assistant setup is experimental:** it may find a device without mapping every reading; use per-field selection for a missing reading. On standalone installs, if browser sign-in cannot retrieve an authorization token, use **Add token manually**. Prefer trusted HTTPS. An explicitly entered private LAN HTTP address is supported for manual token entry, but it does not encrypt the token in transit.

Choose the displayed temperature unit (Fahrenheit or Celsius), then configure the NWS forecast location and weather alert preferences. Then answer the optional Tempest question. Choose Yes to discover your own Tempest if the build supports direct broadcasts; choose No to keep your current weather source. Existing Tempest connections are preserved unless deliberately disconnected. The listener stays off unless selected. Weather alert examples are labeled static previews from fictional viewer output; opening them never triggers a live alert, sound or video. This is not the same as mapping Tempest readings from Home Assistant.

## Optional racing telemetry

If you do not play Forza, skip this entire section: the feature ships disabled, with no UDP receiver or racing view activity.

1. In RVL Admin, open Settings and find **Racing Telemetry (Forza)**. Unless you want it, leave the enable checkbox off.
2. Give the game console or PC a private LAN IPv4 address that does not change. Enter that exact source address, not the RVL server address.
3. Choose a compatible title profile (Horizon 4, 5, 6, Motorsport, or Auto for fields shared across packet layouts). Use UDP port 5311 by default; avoid any service already using your chosen port. Ports 5200–5300 are reserved. HAOS requires mapping the add-on's 5311/UDP in Network; keep the internal port 5311.
4. In the game's Data Out settings, enable output and enter the RVL host's LAN IPv4 and mapped UDP port. The Admin destination hint shows the configured private viewer address when available; confirm that it belongs to your server. For loopback-only installs, Windows Settings → Network & Internet → active connection → IPv4 address; Linux/Pi: `ip -4 addr`; HAOS: Settings → System → Network. Never use 127.0.0.1, a public address, or the console IP as the destination. The game and RVL host must be reachable on the permitted private network. Allow the port only where the game is on a trusted network. Never forward it to the internet.
5. Save RVL settings. Start a drive. The chosen TV will display telemetry when fresh packets arrive. The optional one-display restriction uses the TV/browser device IPv4, not the console IPv4.
6. For display access, choose local/authorized private viewers (default). To use an approved TV network, explicitly select that scope in Racing viewers; the platform's existing protected TV setup still applies. This does not disclose more Home Assistant readings. Guest Mode hides racing even if the source is active.
7. To turn racing off, clear Enable local UDP receiver and save; the port closes and normal rotation resumes. Adjust rewind grace (0–8 seconds) so a brief interruption doesn't flash back to the ordinary wallboard. A verified weather watch is an amber strip; warnings interrupt racing.

**Troubleshooting:** If no packets arrive, verify the game is actually driving, the destination host and port match, and the source IPv4 matches the console. If a field isn't provided or applicable, it remains blank instead of being guessed. Vehicle names aren't included; the game-provided ID is displayed. Tire heat is raw game data until unit semantics are verified. All racing processing is local. No WLED, cloud, HA, vehicle-name database, or additional installer is required. For racing without the wallboard, choose the separate Nightshift GT Solo ZIP instead.


## Nightshift GT Solo

Want just the racing display? Download the [separate Solo ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Solo-1.0.0-RC1.zip), verify its SHA-256, extract it, and follow the [included setup instructions](release-source/nightshift-gt/README.md). It requires Python 3.11+, not RVL or Home Assistant. On Windows run start.cmd; on Linux/macOS/Pi run sh ./start.sh. Enter the console IPv4 and set Forza Data Out to the Solo host’s LAN IP and UDP port 5311. Use the displayed local browser link. If both run on one host, do not bind both receivers to the same port. Solo does not install a persistent service.
