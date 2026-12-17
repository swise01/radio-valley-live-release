# Radio Valley Live 1.0 — installation and legacy migration

For a new installation see [current setup](../INSTALL.md). This archived guide covers 1.0 only.

These are archived 1.0 migration notes. For the supported release and download links, use the [current install guide](../INSTALL.md).

The official 1.0 package is intended for a new installation. It uses the same application slug and data schema as the earlier numbered public tests. No automatic HAOS update from a numerically higher version is implied.

**Standalone:** For a new install, follow the README. If you previously tested an older package, stop the service and back up the entire existing private data directory (including settings, artwork, saved admin/authorization files) with owner-only permissions, plus the old application folder. Record the command and working directory. Extract 1.0 into a separate application folder and explicitly point the new server or launcher to the same absolute data directory using `--data` (for the LAN launcher, pass it as the second argument after the address). The LAN launcher defaults to `./private-data`; the Mac review launcher to `./private-review-data`; the systemd installer uses `${XDG_STATE_HOME:-$HOME/.local/state}/radio-valley-live`. Do not unzip over the data directory. Verify settings, then save and restart. Rollback: stop the new app, restore the backed-up old app and data, and restart using the original command.

**Home Assistant OS:** Official 1.0 has technical manifest version `1.0.0` and unchanged slug `radio_valley_live`. Earlier test versions such as 1.3.0 compare higher numerically; Home Assistant Supervisor will not treat a move to 1.0.0 as a normal update. Before any legacy migration create an app-specific backup including the data and retain the previous package. Do not remove an existing app to force a reinstall. A clean isolated install or a separately planned, verified data migration is the appropriate path; no numeric downgrade/restore is promised here.

**Validation:** The shared settings store is backward compatible with the prior numbered test data, including existing mappings, artwork, flags, saved records and source selections. A real Supervisor 1.2 → 1.3 canary was previously tested; this does not verify a Supervisor downgrade to 1.0. In the 1.0 candidate, packaged standalone and simulated Ingress paths are exercised separately from real Supervisor tests. Weather feed and alert cases use synthetic data, and mute/unmute is checked with a simulated player. Those results do not establish real TV autoplay, ARM64 behavior, or a Supervisor downgrade/restore.

Run `python3 scripts/build_release.py ./review-output` into a fresh local output directory to create ZIPs and a static demo. No build starts a service or publishes anything.
