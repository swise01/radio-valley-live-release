# Stable updates and rollback

Updates are **off by default**. Home Assistant app store installs are updated by Home Assistant, not the portable updater. A source checkout, an RC/prerelease or local ZIP, and old platform-specific installers do not automatically gain a new updater when this code is released.

## Managed portable standalone (Linux, Pi, and Mac)

Install a stable Portable Standalone package whose publisher supplies a separately verified Ed25519 release public key. Do not take an unverified key from an update download. Keep your existing private data directory, and use that same directory whenever invoking the updater:

```sh
python3 rvl_update.py --data ./private-data enable --public-key ./verified-release.pub
```

Use `./private-review-data` instead for the loopback `Start Radio Valley.command` launcher. The regular launchers keep their existing network and password behavior. An enabled launcher checks after a twelve-hour interval and automatically selects the authenticated stable build on the next launch. On Linux/Pi, a new user-service install can also opt in with `--stable-update-key /path/to/verified-release.pub`, which sets up a daily systemd user timer that stages updates without restarting a running wallboard. Start or restart in your regular maintenance window. A long-running non-systemd/Mac instance applies updates at its next natural launch, not mid-program.

```sh
python3 rvl_update.py --data ./private-data status
python3 rvl_update.py --data ./private-data stage
python3 rvl_update.py --data ./private-data rollback --confirm-rollback
python3 rvl_update.py --data ./private-data disable
```

Only the newest normal release in the project's GitHub repository is considered. A signed, pinned-key manifest must match that version, architecture-independent portable asset, compatibility ID, size and SHA-256; both draft and prerelease metadata are rejected. Missing signatures, TLS/network errors, old or incompatible assets, or failed checks leave the selected program alone. No shell installer is fetched or run, no sudo or certificate settings are changed, and a staged release is smoke-tested before it can be selected. Program copies are stored separately from settings, tokens, calendars, certificates, and artwork. The exact previous program is retained; rollback is explicit, keeps user data intact, and prevents reinstalling that rolled-back version. Keep a separate private backup of your user data before any package-family transition.

## Other platforms

- **HAOS App Store install:** Use Supervisor's native update control for the stable app. Turn on **Auto update** there if offered and desired. Local HAOS ZIPs/RC apps are not subscribed to stable; there is no portable updater inside their containers. The app store package publisher must build and publish the actual release.
- **Existing Windows EXE/ZIP and legacy platform installers:** Automatic checks are not automatic installs. Keep manual, publisher-verified upgrades until the package is signed and its native upgrade and running-process handoff are tested. The portable POSIX updater cannot replace those installations.
- **Offline demo:** Unzip a new version manually. No update checks or writable settings run from the demo.

## Official release build (maintainer)

```sh
python3 scripts/build_release.py review-output --stable-update 1.2.0
ssh-keygen -Y sign -f /offline/path/to/release-signing-key \
  -n radio-valley-live-update-v1 review-output/Radio-Valley-Live-1.2.0-Update-Manifest.json
```

The builder emits a full Portable Standalone ZIP plus a runtime-only update ZIP and unsigned manifest; it never signs, publishes, or changes installed devices. Confirm this packaging compatibility class before signing: an installed previous program must still read its settings after upgrade/rollback. Sign only from the project release key kept offline, publish the update ZIP, manifest and generated `.sig` together with an explicitly stable matching `vX.Y.Z` release, and distribute the verification key fingerprint through a separate trusted channel. The project must enroll a real release key and build verified stable assets first; neither is provisioned by the RC. Keep platform release packages and Store branches in their own lifecycle.
