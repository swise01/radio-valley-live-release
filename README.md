# Radio Valley Live

Radio Valley Live is a customizable TV wallboard and wall calendar inspired by local weather broadcasts. It works on its own, with Home Assistant as an optional source for connected devices. A small service supplies the data; the TV browser draws the board. There’s no video encoder or Home Assistant dashboard to set up.

[Download the latest release](https://github.com/swise01/radio-valley-live-release/releases/latest) · [Try the browser demo](https://swise01.github.io/radio-valley-live-release/) · [Screenshot gallery](https://swise01.github.io/radio-valley-live-release/gallery.html) · [Report a bug](https://github.com/swise01/radio-valley-live-release/issues/new)

[![Buy Me a Coffee](https://img.shields.io/badge/Buy_me_a_coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/swise01)

## Start here

1. Download the package for your platform and read the instructions attached to that release. The release lists which packages are available and what was tested.
2. Open **Admin → Guided setup (Experimental)**. Choose **No, start without it** for a standalone board, or **Yes, connect it** to add Home Assistant devices. Choose the pages you want and leave the rest off.
3. Open **Wallboard TV**. Admin and the Wallboard are separate. The read-only Wallboard does not require a viewer login. Keep it local, or share it only with devices on a private network you trust. Never forward its port to the internet.

| Package | Setup |
| --- | --- |
| Windows x64 | The small Setup EXE needs Internet access. It fetches the newest compatible stable Windows x64 app archive from the official GitHub release and verifies it before installing. It does not contain an embedded app payload. See the Windows instructions for the published checksums. Keep Admin local unless you need remote administration; TV sharing is separate. |
| Linux x64 / Raspberry Pi | Use a package explicitly labeled for your CPU and the included headless or local-display instructions. Don’t use an x64 download on an ARM64 Pi. |
| Home Assistant OS | Follow the release’s add-on instructions. **Open Web UI** uses your existing Home Assistant login. A healthy built-in connection goes straight to page selection without a pasted token. |
| Mac | The Mac installer and Mac Home Assistant server work are not included in this release pass. |

## What you can put on the board

- **Standalone:** Now, U.S. weather from the National Weather Service, Family Calendar, a general hourly Shift Calendar, and optional direct cameras on supported packages. The setup wizard lets you skip what you don’t use.
- **With Home Assistant:** Add supported readings for Comfort, Power, Backup Power, Laundry, Home Watch, and compatible robot vacuums. Only configured pages and supported readings show up. If guided setup misses a reading, select its Home Assistant entity from the dropdown for that field. A robot map is included only when a compatible integration provides it.
- **Guest Mode:** Changes what the same Wallboard link shows. It keeps the station name, branding, and live weather while hiding private content. This is not the fictional demo.
- **Weather:** Set your location for NWS forecasts and alerts. Direct Tempest is available only on builds that list it as supported. The Tempest listener stays off until you choose it. See the release notes for any platform exceptions.

Standalone setup offers Home Assistant browser sign-in where supported. If it can’t retrieve a token, choose **Add token manually**. The manual option accepts HTTPS and private LAN HTTP Home Assistant addresses. Prefer HTTPS: private LAN HTTP does not encrypt the token in transit. The read-only TV link is separate and can use HTTP on a trusted network. Never paste private tokens, calendar links, or camera passwords into bug reports.

The [browser demo](https://swise01.github.io/radio-valley-live-release/) has Standalone, With Home Assistant, and What’s Possible · Wise HQ modes. The shipping modes use sample data; Wise HQ is my personal example with recorded readings and fictional private scenes. No mode connects to my house. The weather alert controls are rehearsals only.

## The DIY assembly kit

For all the geeks out there like me who want the assembly kit and want to make it theirs, here you go. The [DIY Starter Kit ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) is a working Python backend and plain browser frontend. It comes with fictional readings, simple examples from our cards, and Val’s offline caption code. Start by changing a card, then dig into the wiring guide when you’re ready.

[Browse or fork the starter source](starter-kit/). If you build a useful card or find a fix, send it back as an issue or pull request. It might make the polished version better, too.

The [DIY Examples ZIP](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Examples.zip) includes the optional [Val v5.2 caption bank and synthetic connector](starter-kit/examples/val-standby/) and [how the Python backend uses the NWS API](starter-kit/examples/nws/). The basic kit still works offline on its own.

## Windows installer scan note

Defender flagged an earlier private Windows prototype, so I kept it quarantined and submitted the R7 replacement to Microsoft Security Intelligence as a precaution. Its cloud and client scans both reported **No malware detected** for the exact submitted R7 file. The formal determination was still pending when checked. Submission ID: `2c172e1b-8502-4147-99a0-ca6ae2b794b2`.

R7 was a private embedded prototype and is not the public download installer. That report applies only to the submitted R7 file (SHA-256 `b3615523b33131a511bdd1bef1e0496ef4ed2b56ae669a006c22621cfca1f886`), not to an earlier prototype or a rebuilt installer. Check the notes and checksum for the file you are actually downloading. Keep your protection on. If Defender flags a download, don’t allow or restore it; report the detection, package version, and checksum.

## Bugs and feedback

I’ve put a lot of work into making Radio Valley Live easier to install and use. It’s still a small project, and different machines and home setups will turn up bugs I couldn’t catch. If you hit one, please [open a GitHub issue](https://github.com/swise01/radio-valley-live-release/issues/new) with your OS, package version, what you expected, and what happened. Screenshots help if they don’t contain private information. Thanks for trying it and for being patient with me as I work through the reports.

Created by **Steven Wise**. Feedback and bug reports are always welcome.

Licensed under [AGPL-3.0](LICENSE). Bundled third-party components have their own license notices.
