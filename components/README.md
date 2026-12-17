# Component downloads and repository map

For a working TV board, [choose an installer](../README.md#start-here). To modify the whole app, [start with the build guide](../BUILD.md). For a single part, unzip one of the downloads below and open its README.

| Part | Source download | What runs |
| --- | --- | --- |
| [Python server and browser UI](../starter-kit/README.md) | [DIY starter](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Starter-Kit.zip) | Python 3.9+ with fictional local readings. Works on macOS. |
| [Val](val/README.md) | [Captions and connector](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Val-Source.zip) | The shipped selector, caption bank and browser visit helper, plus a separate synthetic Standby Desk v5.2 example. |
| [Managed camera relay](relay/README.md) | [Patch, build recipe and notices](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Managed-Relay-Source.zip) | Opt-in RTSP input and fragmented MP4 playback. Use the platform packages for compiled copies. |
| [Home Assistant and optional cards](cards/README.md) | [Card templates and dashboard YAML](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-Cards-HA-Source.zip) | Four disabled JSON recipes and an optional dashboard example. No device controls or installer. |
| [NWS weather](nws/README.md) | [Weather example](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-1.1.0-NWS-Source.zip) | Offline fixture test and a separate opt-in request to the National Weather Service. |
| [Combined starter examples](../starter-kit/examples/) | [DIY examples](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Examples.zip) | The original optional weather and Standby Desk examples for the starter. |

[Component ZIP checksums](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Components-1.1.0-SHA256SUMS.txt) cover the four individual source bundles. [Original file hashes](../RELEASE-FILES.sha256) cover the starter, combined examples, app, installers and original source archives. Run **python3 components/bundle.py ../downloads** from a clean checkout with Git and Python 3.11+ to generate the four bundles from HEAD in an empty destination.

## Find your way around

- **Install and use** — [Setup](../INSTALL.md), [release notes and validation](../RELEASE-NOTES.md), [card settings](../docs/LOCAL_CARD_ADDONS.md) and [browser demo](https://swise01.github.io/radio-valley-live-release/).
- **Released source** — [Platform trees](../release-source/tree/), [packaging tools](../release-source/work/), [Windows offline bootstrap and uninstaller](../windows-offline/), [managed relay patch](../release-source/relay/). The release source archive retains the original filename with RC2 in it.
- **Learn and test** — [Starter wiring](../starter-kit/WIRING.md), [Python starter tests](../starter-kit/test_starter.py), [browser caption tests](../starter-kit/test_val_visit.js) and each component guide. Example data stays separate from installed settings.
- **Earlier work** — Root server.py, admin/, viewer/, root test files, [tests](../tests/), [launch scripts](../START%20HERE.md), [HAOS preview](../haos-app/), [Docker relay](../relay/) and [1.0 guides](../docs/RELEASE.md) remain for older links and development. The [advanced selector](../advanced-val/) and [older banks](../extras/val/) are optional references. Use the platform trees for 1.1.0 fixes.

Radio Valley Live is [AGPL-3.0](../LICENSE). See the [relay notices](relay/notices/INDEX.json) and each package for separate third-party licenses.
