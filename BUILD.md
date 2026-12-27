# Building and customizing Radio Valley Live 1.3.0

[Installation guide](INSTALL.md) · [Components](components/README.md) · [1.3.0 release files](https://github.com/swise01/radio-valley-live-release/releases/tag/v1.3.0)

## Source layout

| Target | Corresponding source |
| --- | --- |
| Windows x64 | [App/server](release-source/tree/windows/) · [Tray, native installer and helpers](release-source/installer/) · [Offline Setup](windows-offline/README.md) |
| Linux x64 | [App and launcher](release-source/tree/linux/) |
| Raspberry Pi ARM64 | [App, optional kiosk and launcher](release-source/tree/pi/) |
| Home Assistant OS | [Local add-on source](release-source/tree/radio_valley_live/) |

The Python server, HTML/CSS/JS frontend, Val captions, Home Assistant and weather adapters and optional racing receiver are included in the platform trees. The release packages also include platform-specific runtime dependencies and the appropriate launcher. The published downloads are the exact dependency inputs for a corresponding installation. This source checkout doesn't include every precompiled runtime binary.

For a small buildable starting project with sample cards, fictional data and development instructions, see the [DIY Starter Kit](starter-kit/). For just the Forza dashboard, use [Nightshift GT Solo](release-source/nightshift-gt/).

## Verify downloads

Put the five stable release files and `SHA256SUMS.txt` in an empty directory and run:

```sh
shasum -a 256 -c SHA256SUMS.txt
# or on Linux:
sha256sum -c SHA256SUMS.txt
```

The repository checksum record is [release-source/RELEASE-FILES-1.3.0.sha256](release-source/RELEASE-FILES-1.3.0.sha256). The Windows ZIP and all four platform payloads include per-file SHA-256 manifests; the Linux and Pi self-extracting wrappers also verify the enclosed payload. The expected stable release names are used by the explicit Windows GitHub updater.

## Windows Offline Setup

Use the exact verified current app ZIP from the official release as the embedded payload. Set the documented .NET SDK and reference assemblies paths and run the [Offline Setup recipe](windows-offline/README.md). To verify an existing EXE without starting it:

```sh
python3 windows-offline/work/verify.py ../downloads/Radio-Valley-Live-1.3.0-Windows-x64-Offline-Setup.exe ../downloads/Radio-Valley-Live-1.3.0-Windows-x64.zip
```

A modified app ZIP requires a new inner manifest and a corresponding pinned installer digest; don't simply swap in an unchecked payload. A locally rebuilt file may differ due to toolchain and timestamp behavior, and requires its own testing. No independent publisher signature is implied.

## Develop and test

Use a separate checkout and a dedicated test data directory; do not use your production configuration or publish any local settings. The [platform README](release-source/README.md) identifies the application sources. Regression fixtures under [release-source/checks](release-source/checks/) exercise settings migration, authentication/privacy, optional receivers, installer update ordering and browser presentation. Most Python fixtures use fictional local data. Browser checks require Chromium/Chrome and Node.js; do not confuse synthetic tests with native installation, network/hardware or antivirus verification.

The original packaging recipe evolved across earlier releases. Historical dependency extraction and installer scripts are **not** the current Offline Setup recipe. The original pinned public release files retain the reproducible runtime artifacts and checksums. Contributors interested in extending or simplifying the platform build process are welcome to propose changes.
