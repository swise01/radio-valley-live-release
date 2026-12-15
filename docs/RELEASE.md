# 1.3 release

Use the stable standalone ZIP, offline demo, or separate optional Advanced Val ZIP. The normal HAOS App Store channel now serves 1.3. The existing 1.3 HAOS Preview ZIP contains the identical app package. The app slug remains `radio_valley_live` and options/data paths stay the same.

## Update without losing settings

**Standalone:** stop the service and record its current command and working directory. Back up the entire existing private data directory (including settings, artwork, saved admin/authorization files) with owner-only permissions, plus the current app folder. The ordinary LAN launcher defaults to `./private-data`, the Mac review launcher to `./private-review-data`, and the systemd installer uses `${XDG_STATE_HOME:-$HOME/.local/state}/radio-valley-live`. Extract 1.3 into a separate app folder; point the new server or updated launcher/service to the *same absolute data directory* using `--data` (for LAN launcher, pass it as the second argument after the address). Do not unzip onto that directory, delete it, or create a new empty profile. Start, verify your pages/settings and save only after review. Rollback: stop 1.3, restore the backed-up 1.2 app and private data directory and original launch command, then start 1.2.

**HAOS:** keep your existing repository and installed app. In Settings → System → Backups create an app-specific backup of Radio Valley Live including its data before selecting Update in the app store. Retain its unchanged slug and `/data/radio-valley` path; do not remove the app or volume. After update, open the editor and check pages, order, mappings and sources, then save and restart the app. Rollback: stop 1.3 and restore the pre-update app backup with its app data, then start the restored 1.2 app; inspect the restored version and settings. Backup restoration itself was not exercised.

**Verified upgrade:** extracted 1.2 and 1.3 standalone and shared HAOS app in simulated ingress used the same fictional data directory. Exact settings, mappings/cards, Val choices, secret records, saved admin credential and authorization file, and artwork persisted through startup and a subsequent save/restart. Separately, a real disposable amd64 Supervisor app was installed at 1.2.0, populated with fictional settings and secret records via the same settings store, then upgraded in place to 1.3.0 with a unique unchanged canary slug and LAN disabled. Its complete settings document and artwork bytes matched after update; another settings save and Supervisor restart retained the expected state. No live household app was changed. The canary used the release source with isolation-only metadata and a test assertion wrapper.

# Build and verify

Run **python3 scripts/build_release.py ./review-output**. The builder creates a standalone ZIP, a HAOS ZIP and a no-backend pages-demo folder. The HAOS package contains the full local app directory and sources compiled from the same files as standalone, along with the optional loopback ingress preview. It does not install or start anything. Each ZIP is created in a clean temporary directory from explicitly listed files and the gallery’s referenced images. Pre-existing preview profiles and Python caches are excluded. Use a fresh output directory if an older static demo contains extra files.

## Verified scope

- Standalone admin, stored settings, per-scene cards, sample and selected-entity previews, and an offline static demo. Manual Home Assistant tokens and standalone preview sign-in were tested with a synthetic HTTPS source. Real Home Assistant sign-in remains unverified.
- Clean amd64 Home Assistant OS installs, Ingress, and the read-only LAN viewer were tested during release review. No LAN port exposes the admin editor.
- The separate go2rtc companion delivered generated H.264 RTSP as fragmented MP4 in Chromium. Guest media was denied. No real camera feeds are included.
- HAOS backup restore, aarch64 execution, WebRTC playback, recurring iCalendar feeds, and live physical-device checks are outside this release verification.

The public-facing visuals use the included generic artwork and explicitly fictional data. No private configuration, sample copied from a household feed, credentials, or prior home galleries belong in the release tree. The local Pages candidate should be tested from a project subpath. For a later publication decision, review repository history as well as the final tree. The `pages-demo` branch contains only the static browser demo and screenshot gallery. The `haos` branch contains the generated App Store repository.
