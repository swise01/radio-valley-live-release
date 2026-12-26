# Install Radio Valley Live

> **1.3.0 RC1 prerelease:** optional early testing only. The stable release remains [1.2.1 for Windows](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.1) and [1.2.0 for Linux/Pi/HAOS](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.0). Use a disposable/test install and back up your configuration; the internal version is 1.3.0 and an eventual same-version stable installer may not automatically replace it. This prerelease is not selected by the stable updater. Native Windows and antivirus tests for the current EXE are outstanding. Keep Windows protections on; stop if flagged.

Choose the instructions for the build you downloaded. Check that your package name, architecture and SHA-256 match the release page. There is no native macOS installer in this release; use the Python starter kit below.

## Windows x64

1. [Download Windows x64 Offline Setup](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Radio-Valley-Live-1.3.0-RC1-Windows-x64-Offline-Setup.exe). The app and runtime are built in. It installs without contacting GitHub. Live forecasts and other network features still need connectivity.
2. Compare the EXE's SHA-256 against [SHA256SUMS.txt](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/SHA256SUMS.txt), then run it with Windows protections on. If it is blocked or flagged, stop and report the message. Setup handles a fresh installation or in-place upgrade. The earlier 1.2.0 → 1.2.1 Windows upgrade was verified; 1.3 retains that installer mechanism but has not been independently run natively. Back up your existing Radio Valley Live data first; do not uninstall the older version before the upgrade.
3. Keep Admin local unless you independently opt in to protected LAN Admin. Share the read-only Wallboard only with a trusted private network.
4. Open Admin, create the app password when prompted, and run Guided Setup. Use **Open Wallboard TV** or the tray shortcut. With Windows 1.3 (same behavior as 1.2.1), this normal password-free HTTP address shows Home by default. Save Guest Mode in Admin to hide private information on the same address. Older releases can remain Guest-only until updated; use the tray’s verified TV sharing setup for the approved home network. If you uninstall through Windows Installed Apps, review the option to retain your settings.

For installed 1.2.0 and newer versions, the tray’s **Install newer release…** checks stable releases only. This prerelease must be downloaded manually. For stable releases, the tray action works as follows. This verifies the official HTTPS release metadata, downloads the matching Setup, checks file size and SHA-256, and asks you to confirm via Setup. The old 1.1.0 tray checks only; run this Offline Setup once to get the new command. No independent publisher signature is asserted. Portable ZIP copies are not supported by the installed-product updater.

See [Windows download verification](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.3.0-rc.1#windows-download-verification) for validation and test coverage.

## Linux x64

[Download Linux x64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Radio-Valley-Live-1.3.0-RC1-Linux-x64.run).

1. Download the Linux x64 **.run** file. From a terminal run `bash ./Radio-Valley-Live-1.3.0-RC1-Linux-x64.run` as your regular user, not with sudo. Requires a glibc x86-64 host and standard command-line utilities.
2. Run `~/.local/opt/radio-valley-live-1.3.0/start`. For headless setup, run the launcher’s `--help` for the protected first-run password method and the package’s exact sharing options.
3. Open the Admin and TV addresses the launcher prints. Protect Admin with a password; if your package offers self-hosted HTTPS for LAN Admin, verify the displayed address and certificate as documented. A self-signed certificate may cause a browser warning. Never forward either port to the internet.
4. For an upgrade, back up the separate state directory, stop the old app, run the newer installer, and start from its new versioned directory. The old program directory remains untouched; updates are not automatically downloaded. Restore the compatible state backup before rolling back.

## Raspberry Pi ARM64

[Download Raspberry Pi ARM64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Radio-Valley-Live-1.3.0-RC1-Pi-ARM64.run).

1. Use Raspberry Pi OS 64-bit or compatible Debian ARM64. The target is Pi 4/5; A local launch passed on one 64-bit Pi 3B; other Pi 3 features are unverified. A distro Python 3.11–3.13 with SQLite, TLS, certificates and time zones is required.
2. Run `sh ./Radio-Valley-Live-1.3.0-RC1-Pi-ARM64.run --verify`, then run the same command without `--verify` as a regular user. Start with `~/.local/opt/radio-valley-live-pi-1.3.0/start`.
3. Use the printed Admin and TV addresses for headless use. For HDMI, start the included `kiosk` launcher from a desktop session with Chromium installed separately. Exit the kiosk with Alt+F4.
4. For an upgrade, back up the separate state directory, stop the old board/server, install the new version, and launch its new directory. No automatic downloader is installed. The prior program remains intact; use its own installer to uninstall only when desired. Restore the compatible state backup before rollback.
5. Pi camera playback is Experimental and off until enabled in Admin. This release includes the hardened ARM64 relay, but no native Pi playback test was run. Pi 3 camera compatibility is unverified.

## Home Assistant OS

[Download Home Assistant OS add-on](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Radio-Valley-Live-1.3.0-RC1-HAOS-Local-Addon.zip).

This release uses a local add-on ZIP rather than a Supervisor repository. Extract its `radio_valley_live` directory into the Home Assistant host’s `/addons` directory; refresh the add-on store, install the local Radio Valley Live add-on, and start it. This method uses Supervisor to build the image, so the first install can take time. To upgrade an existing local app, back up its app data, replace only the local source directory with the new ZIP of the same slug, refresh the store and choose Update. Do not uninstall or recreate the app. A populated 1.2.0 to 1.3.0 candidate update and clean reinstall passed in an isolated HAOS VM; the final viewer-only polish was separately browser-tested. This does not claim an automatic update for a separately subscribed historical App Store branch.

[![Open the Home Assistant App Store](https://my.home-assistant.io/badges/supervisor_store.svg)](https://my.home-assistant.io/redirect/supervisor_store/)

This opens the store in your Home Assistant. Copy the local ZIP contents first; the button does not add or install the app.

Choose **Open Web UI** for Admin through Home Assistant. The add-on normally connects using its built-in access; the read-only Wallboard has a separate password-free, Guest-only HTTP LAN address. Private Admin and preview remain behind authenticated Home Assistant Ingress. Do not expose that address to the internet. If Admin uses Home Assistant’s web UI on your installation, follow the URL and access guidance for that UI rather than forwarding the viewer port.

## macOS or DIY

[Download Python starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) and follow the [starter guide](starter-kit/README.md). This is not the full installer.

## Configure the Wallboard

Choose **Without Home Assistant** for a standalone board, or connect Home Assistant for optional device pages. **Guided Home Assistant setup is experimental:** it may find a device without mapping every reading; use per-field selection for a missing reading. On standalone installs, if browser sign-in cannot retrieve an authorization token, use **Add token manually**. Prefer trusted HTTPS. An explicitly entered private LAN HTTP address is supported for manual token entry, but it does not encrypt the token in transit.

Choose Direct Tempest separately if your build lists support and you want to receive broadcasts directly from your hub. The listener stays off unless selected. This is not the same as mapping Tempest readings from Home Assistant.

## Optional racing telemetry

If you do not play Forza, skip this entire section: the feature ships disabled, with no UDP receiver or racing view activity.

1. In RVL Admin, open Settings and find **Racing Telemetry (Forza)**. Unless you want it, leave the enable checkbox off.
2. Give the game console or PC a private LAN IPv4 address that does not change. Enter that exact source address, not the RVL server address.
3. Choose a compatible title profile (Horizon 4, 5, 6, Motorsport, or Auto for fields shared across packet layouts). Use UDP port 5311 by default; avoid any service already using your chosen port. Ports 5200–5300 are reserved. HAOS requires mapping the add-on's 5311/UDP in Network; keep the internal port 5311.
4. In the game's Data Out settings, enable output and enter the RVL host's LAN IPv4 and mapped UDP port. Allow the port only where the game is on a trusted network. Never forward it to the internet.
5. Save RVL settings. Start a drive. The chosen TV will display telemetry when fresh packets arrive. The optional one-display restriction uses the TV/browser device IPv4, not the console IPv4.
6. For display access, choose local/authorized private viewers (default). To use an approved TV network, explicitly select that scope in Racing viewers; the platform's existing protected TV setup still applies. This does not disclose more Home Assistant readings. Guest Mode hides racing even if the source is active.
7. Adjust rewind grace (0–8 seconds) so a brief interruption doesn't flash back to the ordinary wallboard. A verified weather watch is an amber strip; warnings interrupt racing.

**Troubleshooting:** If no packets arrive, verify the game is actually driving, the destination host and port match, and the source IPv4 matches the console. If a field isn't provided or applicable, it remains blank instead of being guessed. Vehicle names aren't included; the game-provided ID is displayed. Tire heat is raw game data until unit semantics are verified. All racing processing is local. No WLED, cloud, HA, vehicle-name database, or additional installer is required. For racing without the wallboard, choose the separate Nightshift GT Solo ZIP instead.


## Nightshift GT Solo

Want just the racing display? Download the [separate Solo ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Solo-1.0.0-RC1.zip), verify its SHA-256, extract it, and follow the [included setup instructions](release-source/nightshift-gt/README.md). It requires Python 3.11+, not RVL or Home Assistant. On Windows run start.cmd; on Linux/macOS/Pi run sh ./start.sh. Enter the console IPv4 and set Forza Data Out to the Solo host’s LAN IP and UDP port 5311. Use the displayed local browser link. If both run on one host, do not bind both receivers to the same port. Solo does not install a persistent service.
