## Radio Valley Live 1.1.0

This update keeps the Radio Valley Live look and focuses on an easier install and setup. The guided wizard starts with or without Home Assistant, lets you choose the pages you want, and keeps unconfigured pages out of the rotation.

- Guided Home Assistant setup is **Experimental**. Pick compatible entities per field if automatic matching misses a reading.
- Clearer Home Assistant token fallback, including private LAN HTTP for manual connections. Browser sign-in still requires HTTPS. The HAOS add-on’s built-in connection does not ask for a token when it is working.
- Calendar and RTSP addresses are readable while you enter them. Saved links and camera credentials are not shown.
- Fixed **Open Wallboard TV** from local Admin without removing the Admin login or opening Admin to the TV network.
- The default Work Calendar is for ordinary hourly shifts, not a trucking dispatch schedule.

**Windows Setup:** [Download Windows x64 Offline Setup](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Windows-x64-Offline-Setup.exe). This rebuilt EXE embeds the exact public Windows application ZIP; there is no GitHub fetch during installation. The online installer is paused.

**Other platforms:** [Download Linux x64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Linux-x64.run) · [Download Raspberry Pi ARM64](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Pi-ARM64.run) · [Download Home Assistant OS add-on](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-HAOS-Local-Addon.zip) · [Download Python starter kit](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip). Pi camera playback remains experimental. The Mac uses the Python starter, not a native installer.

**Demo:** [Try Standalone, Home Assistant, and Wise HQ](https://swise01.github.io/radio-valley-live-release/). Its weather controls are silent rehearsals, and Wise HQ does not connect to the live house.

### Windows scan note

Microsoft Defender flagged an earlier private prototype, which stayed quarantined. I submitted the replacement **R7** installer to Microsoft Security Intelligence as a precaution. Its cloud and client scans both reported **No malware detected**; its formal determination was still pending when checked. Submission ID: `2c172e1b-8502-4147-99a0-ca6ae2b794b2`.

R7 was the previous prototype, not the rebuilt offline installer. This result applies only to R7 with SHA-256 `b3615523b33131a511bdd1bef1e0496ef4ed2b56ae669a006c22621cfca1f886`. It does not cover a different or rebuilt EXE. Keep antivirus protection on; if you get a detection, do not run or restore the file.

### A note from Steven

I’ve worked hard on this, and I know you’ll find bugs I didn’t. Please [report them on GitHub](https://github.com/swise01/radio-valley-live-release/issues/new) with your OS, package version, and what happened. Don’t include private links or credentials. Thanks for trying it and being patient with me.

If you’d like to support the project, you can [buy me a coffee](https://buymeacoffee.com/swise01).
