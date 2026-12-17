# Val captions

The 1.1.0 viewer pins a short caption for a page visit. The offline Python selector, bank and browser timing helper in this download match the shipped files. The Python starter uses the same three files. It supplies its own fictional readings.

Run from the repository or extracted bundle root with Python 3.11 or newer. The JavaScript test also needs Node.js.

    python3 components/val/sample.py
    node starter-kit/test_val_visit.js
    cd starter-kit/examples/val-standby
    python3 example.py
    python3 -m unittest -v test_offair

The separate Standby Desk v5.2 example includes synthetic frames, caption banks, a reference connector and its source ledger. The installed app does not load this connector or the earlier example banks. See [the example guide](../../starter-kit/examples/val-standby/README.md). No connection, service or token is required.
