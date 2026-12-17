# Managed camera relay

Use the [Windows Offline Setup, Linux x64 or Raspberry Pi ARM64 package](https://github.com/swise01/radio-valley-live-release/blob/main/INSTALL.md) for a compiled relay. The Windows app ZIP also includes it. In Admin, opt in to Cameras and configure your own sources. Home Assistant OS has no bundled relay in this version. Pi playback is experimental and untested on hardware. Pi 3 compatibility is unverified.

The 1.1.0 wallboard receives fragmented MP4 through the app. WebRTC playback is not a verified feature. The app checks the managed executable digest and keeps relay control local. Keep the private address checks, RTSP redirect rejection, authentication and Guest restrictions intact. Never expose a relay port. The older Docker example is a different integration.

## Reproduce the managed build

Use Bash, Git, Python 3, shasum and Go 1.27.5. Allow access to the upstream Git repository and Go module proxy and checksum database. Start in a fresh repository checkout or the extracted bundle root. The output directory must not exist.

    root="$PWD"
    git clone --branch v1.10.0 --single-branch https://github.com/AlexxIT/go2rtc.git upstream
    test "$(git -C upstream rev-parse HEAD)" = e220416fd477324be6d4e85491b1b2903a8bf4ee || exit 1
    shasum -a 256 -c components/relay/SOURCE.sha256 || exit 1
    git -C upstream apply --check "$root/release-source/relay/go2rtc-v1.10.0-managed.patch" || exit 1
    git -C upstream apply "$root/release-source/relay/go2rtc-v1.10.0-managed.patch" || exit 1
    GO="$(command -v go)" bash release-source/relay/go2rtc-build.sh upstream out all
    (cd out && shasum -a 256 -c ../components/relay/BINARIES.sha256)

The recipe also builds Darwin targets. Only the three packaged targets are listed in the binary manifest. Check each matching .deps file against [DEPENDENCIES.txt](DEPENDENCIES.txt). A mismatch needs investigation before use. Do not change app pins to accept an unverified build.

[Upstream source](https://github.com/AlexxIT/go2rtc/tree/e220416fd477324be6d4e85491b1b2903a8bf4ee) is MIT licensed. [Notices](notices/INDEX.json) cover go2rtc, Go and third-party dependencies as bundled. See the project LICENSE for Radio Valley Live. This source download omits standalone binaries because the released packages already supply verified copies with their integration and notices. No separate executable is being cleared here.
