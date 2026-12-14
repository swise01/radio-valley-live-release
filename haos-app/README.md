# Radio Valley Live for Home Assistant OS

Private preview package, version 0.3.0. Copy the supplied **radio_valley_live** app directory into the local apps folder of an authorized HAOS instance, reload local apps, install Radio Valley Live, and select **Open Web UI**. The admin panel uses Home Assistant ingress authentication. It listens on the internal ingress port only, accepts the Supervisor gateway, and requires a valid ingress path. No second admin password or admin host port is created.

The card editor is the same shared app as the standalone ZIP. Use **Open TV view** inside admin for the private ingress preview. Add your own Home Assistant HTTPS origin and read-only token under Sources to show actual entity readings. This package does not request the Supervisor Core API or account-management permissions. Use a separately authorized HA user/token. Keep all credentials in the authenticated admin.

For a LAN read-only TV, enable **lan_tv** in app configuration and explicitly map the optional **8780/tcp** port. Both are off by default. The LAN port serves the Guest projection without admin routes. Enable **Show on Guest / LAN TV** for individual cards that are safe for that display. Keep it on a trusted LAN. Household camera footage stays outside the ingress/LAN preview profile. The optional companion relay remains available in the standalone household mode.

Home Assistant’s private **/data/radio-valley/** holds settings and write-only secrets. It survives app restarts and upgrades. The app-specific config mount is read-only in the container. Put validated PNG/JPG/WebP artwork in **app_config/artwork/**. Optionally put a layout export in **app_config/layout.json** to seed an empty profile. Existing profiles keep their saved cards; import a layout through admin to update one. Layout exports contain design configuration and entity IDs, not credentials, private URLs, or coordinates.

Sources: [Home Assistant ingress](https://developers.home-assistant.io/docs/apps/presentation/) and [app configuration](https://developers.home-assistant.io/docs/apps/configuration/).
