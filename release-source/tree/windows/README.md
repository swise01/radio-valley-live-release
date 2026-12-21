# Radio Valley Live 1.2.0 for Windows

## Guided Home Assistant setup (Experimental)

Discovery may miss readings. Choose Find devices, select your device and review each field. For Weather and Power, turn on Show readings from other devices only if you know another device supplies a missing reading. Check the device and entity before choosing. Use actual outdoor observations, whole-panel power and current, and totals since local midnight for rain and energy. Never substitute a circuit, a rate or a lifetime total. You can enter a known Home Assistant entity ID below the suggestions. Leave unknown fields blank. Changing the selected device keeps saved and manual entries. Review them before saving.

Radio Valley Live turns a browser into a rotating TV display. Choose Now and Weather without Home Assistant, or connect it for optional mapped devices. Only enter private links in trusted surroundings. Pasted camera and calendar addresses are visible during entry. Saved secrets are never prefilled. Use trusted HTTPS for browser sign-in. A manually supplied token over private HTTP is unencrypted. Prefer HTTPS.

Anyone on the approved subnet can see a shared HTTP TV display. Use only a trusted private network. Never forward ports. Use Guest mode to hide private cards.

Run the bundled Offline Setup on Windows x64 with .NET Framework 4.8. Setup verifies and installs its included application files without downloading the app. Optional integrations and update checks may still need a connection. Upgrades keep settings. To reinstall the same version, uninstall the program first and choose to keep your data. See docs/WINDOWS_LAN.md for the tray controls. Local Admin works independently of TV sharing.

Windows 1.2.1 uses one normal password-free HTTP TV address on this PC or the approved trusted subnet. Home is the default; save Guest Mode in Admin to hide private information on the same address. Admin authentication stays separate. If an older station has a separately provisioned HTTPS TV profile, it stays Guest-only until the owner confirms normal HTTP TV sharing in the tray. Do not forward the TV port to the Internet. Other platforms, including HAOS, are unchanged.

For an installed 1.2.0-or-newer station, right-click the tray and choose **Install newer release…**. It checks the official stable release, downloads the matching x64 Offline Setup and verifies GitHub's SHA-256 and size before opening Setup. Setup asks before changing program files and preserves the existing data directory. Automatic checks remain notification-only. An older 1.1.0 tray has no download/install command: use the next verified Offline Setup once to gain it. Portable ZIP copies cannot use the installed-product updater. Download integrity is based on official GitHub HTTPS release metadata, not a separate publisher signature.
