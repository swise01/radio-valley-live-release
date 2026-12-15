# 1.3 release

Use the stable standalone ZIP, offline demo, or separate optional Advanced Val ZIP. The 1.3 HAOS ZIP is a manual testing preview; the automatic app repository stays on 1.2.0 pending a real isolated Supervisor upgrade. The app slug remains `radio_valley_live` and options/data paths stay the same.

## Update without losing settings

**Standalone:** stop the service and record its current command and working directory. Back up the entire existing private data directory (including settings, artwork, saved admin/authorization files) with owner-only permissions, plus the current app folder. The ordinary LAN launcher defaults to `./private-data`, the Mac review launcher to `./private-review-data`, and the systemd installer uses `${XDG_STATE_HOME:-$HOME/.local/state}/radio-valley-live`. Extract 1.3 into a separate app folder; point the new server or updated launcher/service to the *same absolute data directory* using `--data` (for LAN launcher, pass it as the second argument after the address). Do not unzip onto that directory, delete it, or create a new empty profile. Start, verify your pages/settings and save only after review. Rollback: stop 1.3, restore the backed-up 1.2 app and private data directory and original launch command, then start 1.2.

**HAOS:** keep the normal 1.2.0 app repository installed. For an isolated test only, create an app-specific backup including its data volume, retain the original app, and restore if needed. The unchanged slug and `/data/radio-valley` path are preserved in 1.3; actual Supervisor upgrade and restore have not been verified. Do not remove the app or volume to test the preview.

**Verified upgrade:** extracted 1.2 and 1.3 standalone and shared HAOS app in simulated ingress used the same fictional data directory. Exact settings, mappings/cards, Val choices, secret records, saved admin credential and authorization file, and artwork persisted through startup and a subsequent save/restart. No production systems or actual Supervisor upgrade were exercised.

# Build and verify

Run **python3 scripts/build_release.py ./review-output**. The builder creates a standalone ZIP, a HAOS ZIP and a no-backend pages-demo folder. The HAOS package contains the full local app directory and sources compiled from the same files as standalone, along with the optional loopback ingress preview. It does not install or start anything. Each ZIP is created in a clean temporary directory from explicitly listed files and the gallery’s referenced images. Pre-existing preview profiles and Python caches are excluded. Use a fresh output directory if an older static demo contains extra files.

## Verified scope

- Standalone admin, stored settings, per-scene cards, sample and selected-entity previews, and an offline static demo. Manual Home Assistant tokens and standalone preview sign-in were tested with a synthetic HTTPS source. Real Home Assistant sign-in remains unverified.
- Clean amd64 Home Assistant OS installs, Ingress, and the read-only LAN viewer were tested during release review. No LAN port exposes the admin editor.
- The separate go2rtc companion delivered generated H.264 RTSP as fragmented MP4 in Chromium. Guest media was denied. No real camera feeds are included.
- HAOS upgrades, aarch64 execution, WebRTC playback, recurring iCalendar feeds, and live physical-device checks are outside this release verification.

The public-facing visuals use the included generic artwork and explicitly fictional data. No private configuration, sample copied from a household feed, credentials, or prior home galleries belong in the release tree. The local Pages candidate should be tested from a project subpath. For a later publication decision, review repository history as well as the final tree. The `pages-demo` branch contains only the static browser demo and screenshot gallery. The `haos` branch contains the generated App Store repository.
