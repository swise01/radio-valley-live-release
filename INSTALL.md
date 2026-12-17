# Install Radio Valley Live 1.1.0

Choose the instructions for the build you downloaded. Check that your package name, architecture and SHA-256 match the release page. Use the current release files, not private prototypes. macOS is not part of this release.

## Windows x64

1. Download and open Windows Setup from the official GitHub release. This small installer needs Internet access to download and verify the current stable Windows app ZIP. The app ZIP is separate; it is not embedded in Setup.
2. Choose whether to share the read-only Wallboard with other displays on your private network. Keep Admin local unless you independently opt in to protected LAN Admin. Approve the Windows permission request for sharing only if you intended to enable it. Do not disable Defender or the firewall. When sharing fails, local use is still an option.
3. Open Admin, create the app password when prompted on a fresh installation, and run Guided Setup. Use **Open Wallboard TV** from Admin or the tray shortcut when available. Use Windows Installed Apps to uninstall and review any choice about retaining settings.

See the Windows scan note in the README. A scan of a private prototype does not cover a different executable.

## Linux x64

1. Download the Linux x64 **.run** file. From a terminal run `bash ./Radio-Valley-Live-1.1.0-Linux-x64.run` as your regular user, not with sudo. Requires a glibc x86-64 host and standard command-line utilities.
2. Run `~/.local/opt/radio-valley-live-1.1.0/start`. For headless setup, run the launcher’s `--help` for the protected first-run password method and the package’s exact sharing options.
3. Open the Admin and TV addresses the launcher prints. Protect Admin with a password; if your package offers self-hosted HTTPS for LAN Admin, verify the displayed address and certificate as documented. A self-signed certificate may cause a browser warning. Never forward either port to the internet.
4. Use the package’s removal instructions and preserve the separate state directory if you want to keep settings.

## Raspberry Pi ARM64

1. Use Raspberry Pi OS 64-bit or compatible Debian ARM64. The target is Pi 4/5; Pi 3 compatibility is not established. A distro Python 3.11–3.13 with SQLite, TLS, certificates and time zones is required.
2. Run `sh ./Radio-Valley-Live-1.1.0-Pi-ARM64.run --verify`, then run the same command without `--verify` as a regular user. Start with `~/.local/opt/radio-valley-live-pi-1.1.0/start`.
3. Use the printed Admin and TV addresses for headless use. For HDMI, start the included `kiosk` launcher from a desktop session with Chromium installed separately. Exit the kiosk with Alt+F4.
4. Stop the displayed board and server before using the same installer with `--uninstall`. User settings are kept separately.
5. Pi camera playback is Experimental and off until enabled in Admin. This release includes the hardened ARM64 relay, but no native Pi playback test was run. Pi 3 camera compatibility is unverified.

## Home Assistant OS

Use the installation method listed on the release: an official release repository if one is provided, or the local add-on build context if that is the asset shipped. For the local ZIP, extract its `radio_valley_live` directory into the Home Assistant host’s `/addons` directory; refresh the add-on store, install the local Radio Valley Live add-on, and start it. This method uses Supervisor to build the image, so the first install can take time. The private development test repository is not required or available to customers.

Choose **Open Web UI** for Admin through Home Assistant. The add-on normally connects using its built-in access; the read-only Wallboard has a separate HTTP LAN address. Do not expose that address to the internet. If Admin uses Home Assistant’s web UI on your installation, follow the URL and access guidance for that UI rather than forwarding the viewer port.

## Configure the Wallboard

Choose **Without Home Assistant** for a standalone board, or connect Home Assistant for optional device pages. **Guided Home Assistant setup is experimental:** it may find a device without mapping every reading; use per-field selection for a missing reading. On standalone installs, if browser sign-in cannot retrieve an authorization token, use **Add token manually**. Prefer trusted HTTPS. An explicitly entered private LAN HTTP address is supported for manual token entry, but it does not encrypt the token in transit.

Choose Direct Tempest separately if your build lists support and you want to receive broadcasts directly from your hub. The listener stays off unless selected. This is not the same as mapping Tempest readings from Home Assistant.
