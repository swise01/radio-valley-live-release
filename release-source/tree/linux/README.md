# Radio Valley Live 1.2.0 for Linux x64

## Guided Home Assistant setup (Experimental)

Discovery may miss readings. Choose Find devices, select your device and review each field. For Weather and Power, turn on Show readings from other devices only if you know another device supplies a missing reading. Check the device and entity before choosing. Use actual outdoor observations, whole-panel power and current, and totals since local midnight for rain and energy. Never substitute a circuit, a rate or a lifetime total. You can enter a known Home Assistant entity ID below the suggestions. Leave unknown fields blank. Changing the selected device keeps saved and manual entries. Review them before saving.

Radio Valley Live turns a browser into a rotating TV display. Choose Now and Weather without Home Assistant, or connect it for optional mapped devices. Only enter private links in trusted surroundings. Pasted camera and calendar addresses are visible during entry. Saved secrets are never prefilled. Use trusted HTTPS for browser sign-in. A manually supplied token over private HTTP is unencrypted. Prefer HTTPS.

Anyone on the approved subnet can see a shared HTTP TV display. Use only a trusted private network. Never forward ports. Use Guest mode to hide private cards.

Run the .run file using Bash as a regular user on x86-64 Linux with glibc. The installer needs GNU tar, gzip, coreutils and awk. It checks and installs to ~/.local/opt/radio-valley-live-1.2.0 by default. Run ./start there. Admin and TV start locally by default. For unattended TV selection set RVL_TV_INTERFACE, RVL_TV_ADDRESS and RVL_TV_SUBNET to an approved exact interface, address and network. Use ./start --loopback for local mode. See ./start --help. Stop with Ctrl+C and remove only the dedicated program folder to uninstall. Preserve $XDG_STATE_HOME/radio-valley-live (default ~/.local/state/radio-valley-live). Back up before upgrading.

Normal Wallboard TV is Guest-only and requires no password. Optional private viewer credentials are independent of Admin and can be set from local Admin for loopback or verified HTTPS viewer transport. HTTP LAN sharing and HAOS LAN remain Guest-only.
