# Radio Valley Live 1.0 for Home Assistant OS

This folder preserves the 1.0 add-on. For a new installation, use the [current Home Assistant OS ZIP and install guide](../INSTALL.md#home-assistant-os). Do not uninstall an existing add-on without a backup of its own data.

The card editor is the same shared app as the standalone ZIP. Use **Open TV view** inside admin for the private ingress preview. Add your own Home Assistant HTTPS origin and read-only token under Sources to show actual entity readings. This package does not request the Supervisor Core API or account-management permissions. Use a separately authorized HA user/token. Keep all credentials in the authenticated admin.

For a LAN read-only TV, open **http://HA-HOST:8780/**. The app defaults to the read-only Guest viewer on port 8780. Change the host port under the app’s **Configuration → Network**, or turn off **lan_tv** and remove the mapping to disable it. There is no separate LAN admin port; use **Open Web UI** inside signed-in Home Assistant. Enable **Show on Guest / LAN TV** for individual cards that are safe for that display. Keep it on a trusted LAN. Household camera footage stays outside the ingress/LAN preview profile. The optional companion relay remains available in the standalone household mode.

Home Assistant’s private **/data/radio-valley/** holds settings and write-only secrets. It survives app restarts and upgrades. The app-specific config mount is read-only in the container. Put validated PNG/JPG/WebP artwork in **app_config/artwork/**. Optionally put a layout export in **app_config/layout.json** to seed an empty profile. Existing profiles keep their saved cards; import a layout through admin to update one. Layout exports contain design configuration and entity IDs, not credentials, private URLs, or coordinates.

You can use Weather without a token: confirm a supported U.S. point in Setup for the seven-day outlook and nearby station observations. A public YouTube warning video is optional, off until a link is configured, and starts muted. It can appear on Guest TV, so only configure a publicly viewable source. Civil and silent NWS test screens do not show video.

Sources: [Home Assistant ingress](https://developers.home-assistant.io/docs/apps/presentation/) and [app configuration](https://developers.home-assistant.io/docs/apps/configuration/).
