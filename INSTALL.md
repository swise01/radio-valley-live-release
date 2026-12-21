# Install Radio Valley Live

Choose the instructions for the build you downloaded. Check that your package name, architecture and SHA-256 match the release page. There is no native macOS installer in this release; use the Python starter kit below.

## Windows x64

1. [Download Windows x64 Offline Setup](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.1/Radio-Valley-Live-1.2.1-Windows-x64-Offline-Setup.exe). The app and runtime are built in. It installs without contacting GitHub. Live forecasts and other network features still need connectivity.
2. Compare the EXE's SHA-256 against [SHA256SUMS.txt](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.1/SHA256SUMS.txt), then run it with Windows protections on. If it is blocked or flagged, stop and report the message. Setup handles a fresh installation or in-place upgrade. The 1.2.0 → 1.2.1 upgrade was verified. Back up your existing Radio Valley Live data first; do not uninstall the older version before the upgrade.
3. Keep Admin local unless you independently opt in to protected LAN Admin. Share the read-only Wallboard only with a trusted private network.
4. Open Admin, create the app password when prompted, and run Guided Setup. Use **Open Wallboard TV** or the tray shortcut. With Windows 1.2.1, this normal password-free HTTP address shows Home by default. Save Guest Mode in Admin to hide private information on the same address. Older releases can remain Guest-only until updated; use the tray’s verified TV sharing setup for the approved home network. If you uninstall through Windows Installed Apps, review the option to retain your settings.

For installed 1.2.0 and newer versions, right-click the tray and select **Install newer release…**. This verifies the official HTTPS release metadata, downloads the matching Setup, checks file size and SHA-256, and asks you to confirm via Setup. The old 1.1.0 tray checks only; run this Offline Setup once to get the new command. No independent publisher signature is asserted. Portable ZIP copies are not supported by the installed-product updater.

See [Windows download verification](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.2.1#windows-download-verification) for validation and test coverage.

## Linux x64

[Download Linux x64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-Linux-x64.run).

1. Download the Linux x64 **.run** file. From a terminal run `bash ./Radio-Valley-Live-1.2.0-Linux-x64.run` as your regular user, not with sudo. Requires a glibc x86-64 host and standard command-line utilities.
2. Run `~/.local/opt/radio-valley-live-1.2.0/start`. For headless setup, run the launcher’s `--help` for the protected first-run password method and the package’s exact sharing options.
3. Open the Admin and TV addresses the launcher prints. Protect Admin with a password; if your package offers self-hosted HTTPS for LAN Admin, verify the displayed address and certificate as documented. A self-signed certificate may cause a browser warning. Never forward either port to the internet.
4. For an upgrade, back up the separate state directory, stop the old app, run the newer installer, and start from its new versioned directory. The old program directory remains untouched; updates are not automatically downloaded. Restore the compatible state backup before rolling back.

## Raspberry Pi ARM64

[Download Raspberry Pi ARM64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-Pi-ARM64.run).

1. Use Raspberry Pi OS 64-bit or compatible Debian ARM64. The target is Pi 4/5; A local launch passed on one 64-bit Pi 3B; other Pi 3 features are unverified. A distro Python 3.11–3.13 with SQLite, TLS, certificates and time zones is required.
2. Run `sh ./Radio-Valley-Live-1.2.0-Pi-ARM64.run --verify`, then run the same command without `--verify` as a regular user. Start with `~/.local/opt/radio-valley-live-pi-1.2.0/start`.
3. Use the printed Admin and TV addresses for headless use. For HDMI, start the included `kiosk` launcher from a desktop session with Chromium installed separately. Exit the kiosk with Alt+F4.
4. For an upgrade, back up the separate state directory, stop the old board/server, install the new version, and launch its new directory. No automatic downloader is installed. The prior program remains intact; use its own installer to uninstall only when desired. Restore the compatible state backup before rollback.
5. Pi camera playback is Experimental and off until enabled in Admin. This release includes the hardened ARM64 relay, but no native Pi playback test was run. Pi 3 camera compatibility is unverified.

## Home Assistant OS

[Download Home Assistant OS add-on](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-HAOS-Local-Addon.zip).

This release uses a local add-on ZIP rather than a Supervisor repository. Extract its `radio_valley_live` directory into the Home Assistant host’s `/addons` directory; refresh the add-on store, install the local Radio Valley Live add-on, and start it. This method uses Supervisor to build the image, so the first install can take time. To upgrade the existing 1.1.0 local app, back up its app data, replace only the local source directory with the new ZIP of the same slug, refresh the store and choose Update. Do not uninstall or recreate the app. A populated update and restart passed in an isolated HAOS VM. This does not claim an automatic update for a separately subscribed historical App Store branch.

[![Open the Home Assistant App Store](https://my.home-assistant.io/badges/supervisor_store.svg)](https://my.home-assistant.io/redirect/supervisor_store/)

This opens the store in your Home Assistant. Copy the local ZIP contents first; the button does not add or install the app.

Choose **Open Web UI** for Admin through Home Assistant. The add-on normally connects using its built-in access; the read-only Wallboard has a separate password-free, Guest-only HTTP LAN address. Private Admin and preview remain behind authenticated Home Assistant Ingress. Do not expose that address to the internet. If Admin uses Home Assistant’s web UI on your installation, follow the URL and access guidance for that UI rather than forwarding the viewer port.

## macOS or DIY

[Download Python starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) and follow the [starter guide](starter-kit/README.md). This is not the full installer.

## Configure the Wallboard

Choose **Without Home Assistant** for a standalone board, or connect Home Assistant for optional device pages. **Guided Home Assistant setup is experimental:** it may find a device without mapping every reading; use per-field selection for a missing reading. On standalone installs, if browser sign-in cannot retrieve an authorization token, use **Add token manually**. Prefer trusted HTTPS. An explicitly entered private LAN HTTP address is supported for manual token entry, but it does not encrypt the token in transit.

Choose Direct Tempest separately if your build lists support and you want to receive broadcasts directly from your hub. The listener stays off unless selected. This is not the same as mapping Tempest readings from Home Assistant.
