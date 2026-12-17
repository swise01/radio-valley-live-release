## Radio Valley Live 1.1.0

This update keeps the Radio Valley Live look and focuses on an easier install and setup. The guided wizard starts with or without Home Assistant, lets you choose the pages you want, and keeps unconfigured pages out of the rotation.

- Guided Home Assistant setup is **Experimental**. Pick compatible entities per field if automatic matching misses a reading.
- Clearer Home Assistant token fallback, including private LAN HTTP for manual connections. Browser sign-in still requires HTTPS. The HAOS add-on’s built-in connection does not ask for a token when it is working.
- Calendar and RTSP addresses are readable while you enter them. Saved links and camera credentials are not shown.
- Fixed **Open Wallboard TV** from local Admin without removing the Admin login or opening Admin to the TV network.
- The default Work Calendar is for ordinary hourly shifts, not a trucking dispatch schedule.

**Windows Setup:** The small online installer checks the official GitHub repository for the latest compatible stable Windows x64 app archive and verifies the download before installing. It needs Internet access and does not bundle the application inside the EXE.

**Platform notes:** Windows uses a separate online downloader and application ZIP. Linux x64 uses a native installer. Raspberry Pi targets a 64-bit OS on Pi 4/5, with headless and optional Chromium HDMI instructions; Pi cameras are available as an experimental opt-in, with playback not tested on a Pi. HAOS is packaged as a local add-on. macOS is deferred. Use the install guide and published SHA-256 checksums for the exact assets once released.

**Demo:** [Try Standalone, Home Assistant, and Wise HQ](https://swise01.github.io/radio-valley-live-release/). Its weather controls are silent rehearsals, and Wise HQ does not connect to the live house.

### Windows scan note

Microsoft Defender flagged an earlier private prototype, which stayed quarantined. I submitted the replacement **R7** installer to Microsoft Security Intelligence as a precaution. Its cloud and client scans both reported **No malware detected**; its formal determination was still pending when checked. Submission ID: `2c172e1b-8502-4147-99a0-ca6ae2b794b2`.

R7 was a private embedded prototype, not the public download installer. This result applies only to R7 with SHA-256 `b3615523b33131a511bdd1bef1e0496ef4ed2b56ae669a006c22621cfca1f886`. It does not cover a different or rebuilt EXE. Keep antivirus protection on; if you get a detection, do not run or restore the file.

### A note from Steven

I’ve worked hard on this, and I know you’ll find bugs I didn’t. Please [report them on GitHub](https://github.com/swise01/radio-valley-live-release/issues/new) with your OS, package version, and what happened. Don’t include private links or credentials. Thanks for trying it and being patient with me.

If you’d like to support the project, you can [buy me a coffee](https://buymeacoffee.com/swise01).
