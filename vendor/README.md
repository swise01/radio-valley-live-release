# Bundled WebSocket client

Radio Valley Live ships the platform-neutral [websockets 16.0 wheel from PyPI](https://pypi.org/project/websockets/16.0/) so that Home Assistant discovery does not require a separate install on standalone or HAOS. The BSD-3-Clause license is inside the wheel. The module verifies the wheel’s checksum before loading it and falls back to the HTTPS state list if it is unavailable.

- File: `websockets-16.0-py3-none-any.whl`
- SHA-256: `1637db62fad1dc833276dded54215f2c7fa46912301a24bd94d45d46a011ceec`
- Only the server-side, read-only discovery path uses it. It is not part of the static demo.
