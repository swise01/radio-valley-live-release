# Radio Valley Live 1.2.0 for Home Assistant OS

## Guided Home Assistant setup (Experimental)

Discovery may miss readings. Choose Find devices, select your device and review each field. For Weather and Power, turn on Show readings from other devices only if you know another device supplies a missing reading. Check the device and entity before choosing. Use actual outdoor observations, whole-panel power and current, and totals since local midnight for rain and energy. Never substitute a circuit, a rate or a lifetime total. You can enter a known Home Assistant entity ID below the suggestions. Leave unknown fields blank. Changing the selected device keeps saved and manual entries. Review them before saving.

Radio Valley Live turns a browser into a rotating TV display. Choose Now and Weather without Home Assistant, or connect it for optional mapped devices. Only enter private links in trusted surroundings. Pasted camera and calendar addresses are visible during entry. Saved secrets are never prefilled. Use trusted HTTPS for browser sign-in. A manually supplied token over private HTTP is unencrypted. Prefer HTTPS.

Anyone on the approved subnet can see a shared HTTP TV display. Use only a trusted private network. Never forward ports. Use Guest mode to hide private cards.

Place radio_valley_live under local add-ons, reload the store, install, start and open Web UI. Supervisor builds the image on amd64 or aarch64. Admin is restricted to authenticated administrator Ingress. The built-in administrator-capable Home Assistant API grant is used on the server for selected read-only data. No TV credentials are needed. Check Network maps 8780/tcp to the configured tv_port. Use the address shown in Web UI. Set tv_subnet to your exact trusted IPv4 network if necessary. Disable lan_tv and remove the port mapping to stop sharing. No bundled camera relay or Direct Tempest reception is provided here. Back up /data before removal.

Normal Wallboard TV is Guest-only and requires no password. Optional private viewer credentials are independent of Admin and can be set from local Admin for loopback or verified HTTPS viewer transport. HTTP LAN sharing and HAOS LAN remain Guest-only.
