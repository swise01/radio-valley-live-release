# Building Radio Valley Live 1.3.0 RC1 (prerelease)

The existing published platform archives are pinned inputs to the prerelease. Check out this tag with its git history (the builder checks individual baseline file bytes against commit 8968474177dd7918bb73b9cf368179b908fbfcb2). Supply the exact public 1.2.0 HAOS, Linux and Pi files and 1.2.1 Windows ZIP plus the published 1.2.1 SHA256SUMS.txt (rename to SHA256SUMS-1.2.1.txt) in `release-inputs-1.3.0-rc1/`. Run `python3 release-source/work/build_v130_rc1.py` to generate the four platform archives. Exact output bytes can depend on runtime/toolchain; compare the published manifest before use. Build the Windows Offline Setup using [its separate recipe](windows-offline/README.md) with the exact published ZIP. The standalone Solo package is the contents of [release-source/nightshift-gt](release-source/nightshift-gt/); see its README. The offline racing demo is in [docs/nightshift-gt-preview](docs/nightshift-gt-preview/). Do not publish a locally rebuilt artifact without testing it separately.

## Historical release 1.2 build documentation

# Building Radio Valley Live 1.2.0

[Install the app](INSTALL.md) · [Download one component](components/README.md) · [Published checksums](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/SHA256SUMS.txt)

## Match the source to the download

| Target | Application source | Packaging |
| --- | --- | --- |
| Windows x64 | [Windows app](release-source/tree/windows/) and [tray, certificate and TV helpers](release-source/installer/) | [Offline Setup](windows-offline/README.md) embeds the verified [app ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Radio-Valley-Live-1.2.0-Windows-x64.zip). |
| Linux x64 | [App and launcher](release-source/tree/linux/) | [Installer header](release-source/work/linux-head) and bundled runtime |
| Pi ARM64 | [App and optional kiosk](release-source/tree/pi/) | [Installer header](release-source/work/pi-head) and system Python |
| Home Assistant OS | [Local add-on](release-source/tree/radio_valley_live/) | [Dockerfile](release-source/tree/radio_valley_live/Dockerfile) and [manifest](release-source/tree/radio_valley_live/config.yaml) for amd64 and aarch64 |

Download the [four platform sources](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Source-1.2.0-Platforms.zip) and [Windows Offline Setup source](https://github.com/swise01/radio-valley-live-release/releases/download/v1.2.0/Source-1.2.0-Windows-x64-Offline-Setup.zip). Use the original archives for exact input bytes. Git normalizes a Windows command file to LF. The archived online installer in release-source/installer and work/replay.sh are historical. Do not use them to produce Offline Setup.

## Verify existing files

Place the files listed in the release's SHA256SUMS.txt together with that manifest in a clean download directory. From that directory run **shasum -a 256 -c SHA256SUMS.txt** or **sha256sum -c SHA256SUMS.txt**. Compare the manifest itself with [the current repository record](RELEASE-FILES-1.2.0.sha256). The earlier record remains at RELEASE-FILES.sha256. Keep downloads separate from your checkout.

To verify Offline Setup without starting it, run this from the repository with the verified files in a sibling downloads directory.

    python3 windows-offline/work/verify.py ../downloads/Radio-Valley-Live-1.2.0-Windows-x64-Offline-Setup.exe ../downloads/Radio-Valley-Live-1.2.0-Windows-x64.zip

To compile just the offline installer, use its [build instructions](windows-offline/README.md) with the published ZIP. It requires Bash, .NET SDK 8.0.428 and .NET Framework 4.8 reference assemblies. Keep the original EXE separate.

## Package the platform trees

Use a disposable extraction of the four-platform source ZIP on a Unix filesystem with Bash, Python 3.13 and support for symlinks. Place a copy of the verified **v1.1.0** runtime-input downloads and their original SHA256SUMS.txt at **deliverables/** next to **tree/**. These are pinned dependency inputs, not the new release artifacts. The restore script recovers pinned dependencies from the published files and creates new files. Run it only once in a fresh extraction. Keep Python assertions enabled.

The packaging script processes all four trees together. Set P to an absolute tool directory containing the extracted .NET SDK under sdk/ and the Microsoft.NETFramework.ReferenceAssemblies.net48 1.0.3 package under ref/. Check the [compiler paths](release-source/work/csc.sh) first. Run the following from the extracted platform source root.

    export J="$PWD"
    export A="$J/tree/windows"
    python3.13 work/restore.py
    bash work/csc.sh cert
    bash work/csc.sh app
    python3.13 work/pack.py rebuilt

Compare the four resulting filenames and hashes with the published manifest. Dependency restoration uses the released relay binaries. For a separate build see the [pinned relay recipe](components/relay/README.md). A different toolchain, compression library or line ending may change a digest. Investigate differences before using any output. A local build needs its own testing and security review. This guide describes the packaging inputs and static checks. See the release notes for actual installation and upgrade test coverage; physical camera playback is not certified.
