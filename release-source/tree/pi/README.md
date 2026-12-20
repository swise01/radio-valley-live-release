# Radio Valley Live 1.2.0 for Raspberry Pi

## Guided Home Assistant setup (Experimental)

Discovery may miss readings. Choose Find devices, select your device and review each field. For Weather and Power, turn on Show readings from other devices only if you know another device supplies a missing reading. Check the device and entity before choosing. Use actual outdoor observations, whole-panel power and current, and totals since local midnight for rain and energy. Never substitute a circuit, a rate or a lifetime total. You can enter a known Home Assistant entity ID below the suggestions. Leave unknown fields blank. Changing the selected device keeps saved and manual entries. Review them before saving.

**For Pi 4 and Pi 5 running a 64-bit OS**

A local install and viewer launch also passed on one 64-bit Pi 3B. LAN sharing, camera playback, and HDMI were not tested on that Pi 3B.

Radio Valley Live serves one rotating household Wallboard. Choose weather, calendars and optional Home Assistant pages in a separate, password-protected Admin screen. Host it headlessly for a TV on a trusted network or open the same Wallboard on an attached HDMI display.

### Install as an ordinary user

Use native Raspberry Pi OS 64-bit or compatible Debian ARM64 with glibc and the distribution's /usr/bin/python3 (3.11–3.13), SQLite, TLS, CA certificates and time zone support. Allow at least 64 MiB free plus room for data and a browser profile. Keep a current backup.

Compare the installer SHA-256 with the published checksum before executing anything. From its delivery folder run

~~~sh
file=Radio-Valley-Live-1.2.0-Pi-ARM64.run
sha256sum "$file"
sh "$file" --verify
sh "$file"
"$HOME/.local/opt/radio-valley-live-pi-1.2.0/start"
~~~

The installer checks the payload, stages a fresh program and checks the runtime before activation. It does not start services, add packages, change the desktop or configure automatic login. No sudo, global pip or firewall edits. The camera relay stays off until explicitly configured. Use the included calendar dependencies. The program does not overwrite an existing installation.

### Headless host

Keep the foreground host terminal open. Press Return to keep TV access local. To share, explicitly choose and confirm the exact home interface and subnet each run. Create a strong unique Admin password at the terminal on first launch. Use the final printed TV and Setup addresses. Open Setup as **admin** on the Pi at http://127.0.0.1:8781/. On an already authorized SSH connection a private local tunnel to the Pi's loopback port 8781 can provide access from your computer. Keep the tunnel bound to loopback and close it when done. Admin stays local on Pi. There is no LAN Admin option.

The default local TV is http://127.0.0.1:8780/. Sharing moves that one viewer to the approved interface. **HTTP is unencrypted.** Anyone in scope can see it without a password. Use only a trusted home LAN. Never forward this port. Use Guest to suppress private pages on that same URL. When the selected address is lost, check for a local fallback and restart to choose the new scope. If a firewall blocks LAN viewing, keep using local TV until the owner can review the network.

For unattended input on the first run, provide one line from a protected input stream to start --password-stdin. Keep passwords out of arguments and environment variables. With noninteractive stdin the host stays local unless all three network settings match a physical adapter. After ownership setup an explicit example using fictional values is

~~~sh
RVL_TV_INTERFACE=eth0 RVL_TV_ADDRESS=192.168.25.4 RVL_TV_SUBNET=192.168.25.0/24 \
  "$HOME/.local/opt/radio-valley-live-pi-1.2.0/start" </dev/null
~~~

Replace all three values with the exact trusted local assignment. Use start --loopback to force local. Use --tv-port for a different unprivileged TV port. Reopen the kiosk after a port, address or scope change.

Choose No for standalone Now, NWS Weather, optional Family and Shift Calendar feeds and Val. Yes adds selected Home Assistant pages where mappings support them. Save desired pages before viewing. For Direct Tempest, choose Listen only on a trusted home network. Select a heard station to save. Cancel or switch sources to stop receiving. A saved direct selection may resume after verification. If the OS cannot enforce interface scope, keep NWS. No additional privileges are requested. **Pi camera playback (Experimental):** The included hardened ARM64 go2rtc relay is available in Admin → Cameras. Enable the Cameras page, choose the Experimental relay, enter your own private RTSP feeds, and save. The relay stays stopped on a fresh setup until enabled. Startup still verifies the exact hardened executable, authentication, and the restricted local API. Pi camera playback has not been verified on hardware.

### Optional HDMI kiosk

Sign in to an existing local Raspberry Pi OS desktop as the same user. With the host already running, open another local terminal and run

~~~sh
"$HOME/.local/opt/radio-valley-live-pi-1.2.0/kiosk"
~~~

This follows the [Raspberry Pi kiosk guide](https://www.raspberrypi.com/tutorials/how-to-use-a-raspberry-pi-in-kiosk-mode/) for Chromium and labwc. A supported local Wayland or X11 session and /usr/bin/chromium or /usr/bin/chromium-browser are required. It waits about two minutes for the owner's actual viewer. It accepts no URL and passes no Admin credentials. Chromium uses its normal sandbox and a fresh temporary profile. Close with Alt+F4 or Ctrl+C in the kiosk terminal. Stop the host separately with Ctrl+C. This is a display convenience, not a locked-down device.

Missing desktop or Chromium? Leave the headless host running and use the shared TV link. For HDMI, use an existing supported Raspberry Pi OS Desktop session with distribution Chromium, confirm the browser opens normally as the regular user, then rerun kiosk. No display, package, browser or login settings are changed by the installer.

**Optional manual labwc startup only.** After confirming the kiosk works, you may add this single line at the end of their own ~/.config/labwc/autostart if labwc is in use and the host will be ready within the wait window. Preserve existing entries. Remove this exact line to undo it. This starts only the browser at a future desktop login. The installer never adds it.

~~~sh
"$HOME/.local/opt/radio-valley-live-pi-1.2.0/kiosk" &
~~~

### Remove or replace

Exit kiosk, stop the host, and remove any manual startup line. Run the **matching** original installer with sh "$file" --uninstall from its delivery folder. It refuses a running or changed program. Private settings under ~/.local/state/radio-valley-live-pi remain for a reinstall. Keep this folder private. Back it up before replacing versions. Automatic upgrade and state migration are unavailable.

[![Support Radio Valley Live](https://img.shields.io/badge/Support-Buy%20Me%20a%20Coffee-ffdd00)](https://buymeacoffee.com/swise01)

Normal Wallboard TV is Guest-only and requires no password. Optional private viewer credentials are independent of Admin and can be set from local Admin for loopback or verified HTTPS viewer transport. HTTP LAN sharing and HAOS LAN remain Guest-only.
