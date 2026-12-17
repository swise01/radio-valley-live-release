# Connect Home Assistant

For **1.1.0**, follow the [installation guide](../INSTALL.md) and [optional card guide](LOCAL_CARD_ADDONS.md). The older connected starter instructions below use different setup screens.

Start with the fictional dashboard and get the rotation working before adding sources. The connected starter has its own browser admin on a separate, local port; you do not have to build an HA dashboard.

1. In Home Assistant, find your sensor under **Developer Tools → States** or **Settings → Devices & services → Entities**. Copy its **entity ID**, not its friendly name. Verify its state is numeric and check its unit.
2. In **Admin → Setup**, choose **Connect Home Assistant** and enter its exact HTTPS address. Then choose **Enter a Home Assistant token** or, on standalone at the default local address, **Sign in with Home Assistant (preview)**. You can leave the entire integration off by choosing **Standalone (skip Home Assistant)**.
3. Map a single slot first: outside temperature → your temperature sensor, or demand → your current power sensor. Use watts or kilowatts for demand and watt-hours or kilowatt-hours for energy. Those are different readings.
4. Save, open the read-only viewer, and look for the Home Assistant source label. Turn off sample readings when commissioning your display; zero is valid and missing data should read Unavailable.
5. Add more mappings only after the first one works. Built-in mappings are editable without server code; a brand-new data type or card layout may require adding a supported adapter or editing a template.

## Choose how to connect

- **Enter a Home Assistant token.** Create a long-lived access token in Home Assistant using an account with the least permissions needed. Enter it in the local Radio Valley Live admin, then save. The same option works in standalone and HAOS Ingress.
- **Sign in with Home Assistant (preview).** Open the standalone admin at **http://127.0.0.1:8781/** in a browser on the same machine. Enter the HTTPS address, choose **Open Home Assistant sign-in**, and confirm the address. Enter credentials only on Home Assistant’s own page. The browser returns to local admin. The server stores and renews authorization privately and uses it for entity discovery and readings. Use **Disconnect Home Assistant sign-in** before switching accounts or returning to a token. If remote revocation cannot be confirmed, remove the authorization from the Home Assistant profile.
- Preview sign-in was verified against a simulated server. A real Home Assistant sign-in remains unverified. A trusted HTTPS certificate is required, and the preview is available only on standalone with the default local admin port. The HAOS package needs no extra Supervisor permissions.

## Optional Home Assistant dashboard
[Example dashboard YAML](../examples/home-assistant-dashboard.yaml) uses stock cards and fictional entity IDs. Replace them with your own before using it as the raw configuration of a **new** dashboard. Replace the example links with addresses reachable from your device. Do not replace an existing dashboard or weaken the admin port's access rules. Remove the admin link if that dashboard is shared more widely. The links do not grant access or perform actions.

See [Home Assistant's entities card documentation](https://www.home-assistant.io/dashboards/entities/) and [Home Assistant REST API documentation](https://developers.home-assistant.io/docs/api/rest/) for details.
