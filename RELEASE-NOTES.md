# Radio Valley Live 1.3.0 RC1 · Prerelease

The existing board and upgrade path are preserved. Optional features ship disabled; enable only what you need.

- Domestic Affairs, 3D Printer, Infrastructure: responsive six-card TV pages with accurate freshness summary, private readings only, active-only printer visibility.
- Optional calendar accents and reduced motion, subordinate to safety alerts.
- Completely optional, gloriously unnecessary: Nightshift GT. Touring/Race/Engineering with Forza Data Out, private source restriction, rewind grace, warning priority. No cloud required.
- Separate Nightshift GT Solo portable source ZIP; Python 3.11+; no main wallboard needed.

## Validation and limits
23/23 source regression tests, actual browser tests of optional pages on TV/mobile, synthetic UDP takeover, amber watch, warning override, recovery, pause, and guest exclusion passed. Earlier same-version candidate actual Linux x64 install, HAOS 1.2.0 migration and fresh install, and emulated Debian ARM64 1.2.0 migration/uninstall passed. The polished candidate changes only viewer JS/CSS, notes, and checksums in those archives. Windows 1.3 installer embedded payload and manifest verification passed, native execution not independently retested. Solo passed synthetic UDP and browser testing on macOS. Actual physical Pi, actual Windows, actual game and antivirus checks for these exact new files remain unverified. Keep Windows protections enabled; stop if flagged. No H.265 managed relay support claim. This prerelease is opt-in; the existing stable release and home wallboard stay unchanged. The installed internal version is 1.3.0; use a disposable/test install and back up your state. A same-version stable release may require documented manual replacement. The embedded build notes were written during private testing. They remain unchanged to preserve tested artifact identity.

## Download
- [Windows x64 Offline Setup](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Radio-Valley-Live-1.3.0-RC1-Windows-x64-Offline-Setup.exe) (or portable Windows ZIP)
- Linux x64, Raspberry Pi ARM64 and HAOS add-on packages below
- [Nightshift GT Solo](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Solo-1.0.0-RC1.zip), portable Python source install
- [Nightshift GT offline demo](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/Nightshift-GT-Offline-Demo-1.0.0-RC1.zip), fictional data; see included README to run locally

[Installation & upgrade instructions](https://github.com/swise01/radio-valley-live-release/blob/v1.3.0-rc.1/INSTALL.md) · [SHA-256 manifest](https://github.com/swise01/radio-valley-live-release/releases/download/v1.3.0-rc.1/SHA256SUMS.txt) · [Corresponding source and build guide](https://github.com/swise01/radio-valley-live-release/tree/v1.3.0-rc.1)

## Actual candidate previews
All readings shown are fictional fixtures. These are the generic configurable pages, not a bundled private installation.

[Domestic Affairs](https://github.com/swise01/radio-valley-live-release/blob/v1.3.0-rc.1/docs/prerelease-preview/domestic.png) · [3D Printer](https://github.com/swise01/radio-valley-live-release/blob/v1.3.0-rc.1/docs/prerelease-preview/printer.png) · [Infrastructure](https://github.com/swise01/radio-valley-live-release/blob/v1.3.0-rc.1/docs/prerelease-preview/infrastructure.png) · [Nightshift GT Touring](https://github.com/swise01/radio-valley-live-release/blob/v1.3.0-rc.1/docs/prerelease-preview/nightshift-gt.png)
