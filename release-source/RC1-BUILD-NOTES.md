# Radio Valley Live 1.3.0 RC1 — private test candidate
This is a candidate, not the public release. The current stable downloads are unchanged.

## More choice in Settings
- Optional Domestic Affairs, 3D Printer, and Infrastructure pages use existing configurable Home Assistant status/number cards; no brand-specific integration is required. The Printer page can follow an explicitly selected fresh activity status card or remain visible whenever mapped. All three scenes are private.
- Choose reduced motion and simple seasonal accents. The main artwork is not obscured and alert colors keep priority. The OS reduced-motion preference is respected.
- **Completely optional, gloriously unnecessary: Nightshift GT live racing telemetry.** A small built-in Forza Data Out receiver and adaptive Touring/Race and Engineering dashboard. No Home Assistant or cloud service needed. The six module files occupy about 130 KiB installed and 25 KiB compressed. Off by default; disabled starts no receiver thread, opens no UDP socket, and loads no racing frame. Enable in Settings, enter the console's private IPv4 address, choose the title and a UDP port (default 5311), and enter the RVL server LAN IPv4 and that port in the game. HAOS requires enabling/mapping 5311/UDP in add-on Network first. Restrict viewers to the same computer and authorized private displays, or explicitly approve the existing TV subnet; optionally restrict to a single display IPv4. Guest Mode and warning takeover always win; a verified watch gets an amber strip. An unknown vehicle ID is deliberately displayed instead of guessing the name. No car-map database or WLED control is bundled. Never forward the game UDP port to the internet.

## Validation
- Validated exact base release inputs and their published SHA-256 digests. All modified baseline files matched the actual published platform archives byte for byte.
- Source regression suite: 23 tests, including settings migration and module privacy across all four platform trees; seven Forza packet layouts, packet rejection and loopback receive lifecycle.
- Real Chromium browser running synthetic UDP and verified watch/warning fixtures: Windows-style trusted local TV and Linux-style loopback viewer both passed dashboard display, warning takeover, return to racing, rewind grace, and Guest Mode denial with no runtime exceptions.
- Windows app archive and newly compiled x64 Offline Setup embedded payload checked. Final Linux x64 temporary regular-user installation and actual Admin/TV launch passed. Home Assistant OS 18.4 passed actual Supervisor migration and fresh RC1 reinstall. An isolated Debian 12 ARM64 guest passed released-baseline installation, actual Admin/TV, RC1 installation and migration, and both uninstallers with configuration preserved. ARM64 was emulated, not physical Pi hardware.
- Still to validate before public release: actual Windows fresh/upgrade/uninstall and physical Pi hardware; camera codec behavior and remaining P1/P2 parity improvements; public demo and docs parity; security/AV review and final approval. No update to live home or public repository.

## Test caution
These binaries use the provisional internal version 1.3.0 for isolated upgrade testing. An installation may reject the same-version final build. Do not install the candidate on your production board. Keep the current stable release and configuration backup.

## Additional separate download: Nightshift GT Solo
Same parser and renderer as the optional integrated module, with a portable Python launcher, browser-only control bar and local streaming server. Extract and run; no RVL or HA required. Automatic Touring/Race, Engineering, full-screen, exact console source, explicit one-TV local access and bounded grace. No app/installer upgrade changes or new dependencies in the main RVL packages. Tested through the extracted launcher on macOS with synthetic UDP and Chromium; separate native Windows/physical Pi verification remains outstanding. No public release yet.

## Optional-page polish
Desktop displays use two rows of three configurable cards, with per-module accents and accurate connected-reading counts. Narrow screens retain the legacy paginated experience. The earlier RC1 installer tests remain valid for the unchanged installer and migration mechanics; this polished payload changes only the optional-module viewer code and styling. Prior RC1 binaries are preserved; do not represent the rebuilt payload as having independently repeated native installation or upgrade tests.
