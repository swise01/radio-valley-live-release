# How the wallboard fits together

**Source → Python snapshot → browser page → cards and Val.** To change how something looks, start in the browser files. To change where a reading comes from, start in Python. You don't need to rewrite both.

## 1. Readings: the backend

1. The browser asks **GET /api/dashboard** when it opens and about every five seconds.
2. **snapshot()** in **server.py** reads **cards.json** and **readings.json**. It can later read an owner-managed local adapter instead of the sample readings file.
3. **build_snapshot()** builds a small response: station title, sample flag, visible pages, their cards, and Val captions keyed by page ID. The browser never receives the raw reading dictionary. It gets only the values selected by enabled cards.
4. Missing readings omit their cards. A page without any available cards leaves the rotation, except the Now landing page. A real zero is still a reading. For a custom adapter, omit unavailable or stale records rather than sending zero. If the endpoint fails, the frontend hides readings until it reconnects.

A source record is a **value** (number or brief text) and an optional **unit**. For example, add this member inside the outer object in **readings.json**:

    "desk_temperature": {"value": 72, "unit": "°F"}

To use your own source, keep this data shape and return only the readings you deliberately want displayed. Units are displayed as supplied, not converted. Set **sample** to **false** in **cards.json** when you replace the fictional data. Keep tokens on the server, out of these files, out of Git and out of browser responses. This kit is bound to loopback and intentionally lacks LAN authentication, TLS, device controls and credential setup. Do not port-forward it; use the full installer for supported TV sharing or Home Assistant setup.

## 2. Pages and cards: the frontend

Add this object to the **cards** array in **cards.json** (commas separate entries):

    {"page": "comfort", "title": "Desk temperature",
     "source": "desk_temperature", "wide": true}

The **source** must match the key in **readings.json**. **wide** gives a card the full row. Set **enabled** to **false** to turn it off without deleting it. Move entries within the array to reorder cards. Open **Comfort**: you'll see **Desk temperature 72 °F**. Remove that reading and the card disappears on the next poll. The same recipe works for a status card, for example a value of **Heating** without a unit.

For a new page, add an ID to **SCENES** in **server.py** and **pages** in **cards.json**, then add a card targeting that ID. The Python scene order is the rotation order. **app.js** updates navigation, renders the active page and rotates using the **duration** constant. **style.css** owns the grid and typography. Render upstream text with **textContent**, like the existing examples, not by inserting it as HTML. The starter configuration is not a drop-in replacement for the full release's card schema.

## 3. Val: offline captions, not a cloud chatbot

- **Bank:** **val-bank.json** contains lines grouped by event. **SCENE_EVENTS** in **val.py** maps page IDs to bank keys, such as **comfort → scene_climate** and **backup → scene_ups**. Entries have unique IDs with the matching event prefix and text no longer than 95 characters. Copy an entry format and give new lines new IDs.
- **Server selection:** **val.evidence()** decides which scenes are eligible; **val.captions()** applies the global and per-page switches, validates the bank and deterministically picks one line per scene per day. The API sends only selected lines, not the whole bank. No model, API key or internet is involved.
- **Safety gate:** This starter allows Val only with fictional readings and **condition: "clear"**. Change the condition to **"warning"** or **"unknown"** to see Val go quiet on the next poll. Switching to real readings also silences Val by default. If you later wire real alert coverage, keep Val quiet when it is stale or unknown, during any active alerts or rehearsal, and on offline screens. This starter is not an alert service.
- **Browser timing:** **app.js** creates a new visit when you enter a page and passes the candidate to **visitCaption()** in **val-visit.js**. It can wait up to 8 seconds for a line, requires enough reading time (4.5–8 seconds), and pins the line instead of swapping it across refreshes. Suppression removes it and seals that visit until the next page entry. Try this with rotation paused: change **condition** to **"warning"**, wait for the next poll, then change it back to **"clear"** and re-enter the page.
- **Customize it:** Switch off **val.enabled** for the whole station, toggle individual IDs under **val.scenes**, or add a new event group and mapping for a new page. Captions are commentary, not sensor interpretations or instructions.

## 4. Where this is in the full release

In **release-source/tree/linux/**, follow **server.py** (the report builds the viewer snapshot), **cards.py** and **local_card_addons.py** (product card rules), and **viewer/viewer.js** and **viewer/style.css** (display). The kit includes the release's **val.py**, **val-bank.json** and **viewer/val-visit.js**. The full viewer also checks real alert state, rehearsals and stale data before rendering Val. See **optional-cards/** in the release tree for examples that work with the full install rather than this starter.

To run the starter checks after editing, use **python3 -m unittest discover -v** and, if you have Node already, **node test_val_visit.js**. Node is only used for this optional test, not to run the starter.
