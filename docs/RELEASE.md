# 1.2.0-rc.1 preview

Use the RC release ZIPs for this preview. The Home Assistant RC folder is `radio_valley_live_rc` and installs as a separate local app; the normal `#haos` repository remains on stable 1.1.0. The candidate demo and screenshots use fictional data. This RC was exercised through a simulated ingress and local LAN viewer; a physical Home Assistant installation and TV display have not been tested. The verified scope below describes earlier starter checks.

# Build and verify

Run **python3 scripts/build_release.py ./review-output**. The builder creates a standalone ZIP, a HAOS ZIP and a no-backend pages-demo folder. The HAOS package contains the full local app directory and sources compiled from the same files as standalone, along with the optional loopback ingress preview. It does not install or start anything. Each ZIP is created in a clean temporary directory from explicitly listed files and the gallery’s referenced images. Pre-existing preview profiles and Python caches are excluded. Use a fresh output directory if an older static demo contains extra files.

## Verified scope

- Standalone admin, stored settings, per-scene cards, sample and selected-entity previews, and an offline static demo. Manual Home Assistant tokens and standalone preview sign-in were tested with a synthetic HTTPS source. Real Home Assistant sign-in remains unverified.
- Clean amd64 Home Assistant OS installs, Ingress, and the read-only LAN viewer were tested during release review. No LAN port exposes the admin editor.
- The separate go2rtc companion delivered generated H.264 RTSP as fragmented MP4 in Chromium. Guest media was denied. No real camera feeds are included.
- HAOS upgrades, aarch64 execution, WebRTC playback, recurring iCalendar feeds, and live physical-device checks are outside this release verification.

The public-facing visuals use the included generic artwork and explicitly fictional data. No private configuration, sample copied from a household feed, credentials, or prior home galleries belong in the release tree. The local Pages candidate should be tested from a project subpath. For a later publication decision, review repository history as well as the final tree. The `pages-demo` branch contains only the static browser demo and screenshot gallery. The `haos` branch contains the generated App Store repository.
