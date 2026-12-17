# Radio Valley Live DIY Starter Kit

A small working wallboard you can pull apart and make your own. It uses the same basic split as Radio Valley Live: Python serves readings and caption choices; the browser draws pages and cards. This kit is intentionally plain. It does not replace the full installers.

## Run it

Install Python 3.9 or newer if you don't already have it. Unzip the kit, open a terminal in the starter-kit folder, and run:

    python3 server.py

On Windows, run **py -3 server.py** instead if your Python installation uses the Windows launcher. Open **http://127.0.0.1:8788/** in a browser on that same computer. Use **--port 8790** if 8788 is taken, and open the address printed by the server. Stop it with Ctrl+C. No pip, Node, Home Assistant, account, or network connection is required once downloaded.

The board starts on Now and rotates every 16 seconds. Use the page buttons to jump, or Pause rotation to inspect a card. All readings are fictional until you wire in your own source.

## The pieces, without the information overload

1. **Run it first.** The sample board works as soon as Python starts.
2. **Make it yours.** Edit one reading or card below. You can stop there without touching Python or JavaScript.
3. **Go under the hood when you want to.** The separate [wiring guide](WIRING.md) explains what the server sends, what the browser does, and where Val fits.

## Make it yours

| File | Change this to… |
| --- | --- |
| cards.json | Rename the station or pages, reorder cards, hide a card, or connect a card to a different reading. |
| readings.json | Edit the sample values and their units. The next poll picks them up. |
| index.html and style.css | Rearrange the header and card area, or give the board your colors and fonts. |
| app.js | Change the rotation, card rendering, polling, or add a custom layout. |
| server.py | Read a different source and project just the fields the board should display. |
| val.py, val-bank.json, val-visit.js | Choose Val's scenes, edit captions, and control when a caption appears. |

There are examples modeled on the full board: a wide **Uptime** card, outside temperature and conditions, **Comfort** temperature/humidity/system status, a **Power** card that correctly shows 0 W, and **Backup Power** with battery, runtime and line status. These are simple examples, not the full product's graphics and integrations.

[Read the wiring guide](WIRING.md) for a card walkthrough, the data contract, Val, and where the same pieces live in the release. [License](LICENSE): AGPL-3.0.

## Optional extras, when you're ready

- [Val v5.2 Standby Desk bank and connector](examples/val-standby/): an offline, synthetic example and extra caption collections. Nothing is enabled automatically.
- [NWS backend example](examples/nws/): see the forecast, observations, and alert requests the full Python server makes. Run it separately when you want to try a live public weather point.
- [Download both examples](https://github.com/swise01/radio-valley-live-release/releases/download/v1.1.0/Radio-Valley-Live-DIY-Examples.zip). Unzip into the same parent folder as the basic kit to add the **examples/** subfolder.

## Share what you build

Fork the repository to keep your version. If you fix a bug or make a card others could use, open an issue or a pull request with a short example and fictional readings. Say what the card shows and what happens if a reading is missing. Leave out credentials, private links and real household data.
