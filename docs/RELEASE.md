# Build and review

Run **python3 scripts/build_release.py ./review-output**. The builder creates a standalone ZIP, a HAOS ZIP and a no-backend pages-demo folder. The HAOS package contains the full local app directory and sources compiled from the same files as standalone, along with the optional loopback ingress preview. It does not install or start anything. Each ZIP is created in a clean temporary directory from explicitly listed files and the gallery’s referenced images. Pre-existing preview profiles and Python caches are excluded. Use a fresh output directory if an older static demo contains extra files.

## Verified scope

- Standalone admin, stored settings, per-scene cards, sample and selected-entity previews, and an offline static demo. Manual Home Assistant tokens and standalone preview sign-in were tested with a synthetic HTTPS source. Real Home Assistant sign-in remains unverified.
- Supervisor-style ingress path, restart persistence, private artwork and disabled-by-default read-only LAN viewer. The amd64 container was built and checked in isolation.
- The separate go2rtc companion delivered generated H.264 RTSP as fragmented MP4 in Chromium. Guest media was denied. No real camera feeds are included.
- Real HAOS installation and upgrade, aarch64 execution, WebRTC playback, recurring iCalendar feeds, and live physical-device checks are outside this release verification.

The public-facing visuals use the included generic artwork and explicitly fictional data. No private configuration, sample copied from a household feed, credentials, or prior home galleries belong in the release tree. The local Pages candidate should be tested from a project subpath. For a later publication decision, review repository history as well as the final tree. This private review does not enable Pages or change repository visibility.
