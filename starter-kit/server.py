"""Local, read-only starter server. Requires only Python 3.9+."""
import argparse
import json
import math
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from val import captions, evidence

ROOT = Path(__file__).resolve().parent
SCENES = {"now": "Now", "weather": "Weather", "comfort": "Comfort",
          "power": "Power", "backup": "Backup Power"}
ROUTES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/style.css": ("style.css", "text/css; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/val-visit.js": ("val-visit.js", "text/javascript; charset=utf-8"),
}

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def text(value, limit=100):
    return value.strip()[:limit] if isinstance(value, str) else ""

def build_snapshot(config, readings):
    """Project only configured scalar readings; never send an upstream payload."""
    valid = {}
    for key, record in readings.items():
        if not isinstance(record, dict):
            continue
        value = record.get("value")
        if type(value) in (int, float):
            if abs(value) > 1e15 or not math.isfinite(value):
                continue
        elif isinstance(value, str) and text(value, 60):
            value = text(value, 60)
        else:
            continue
        valid[key] = {"value": value, "unit": text(record.get("unit"), 20)}
    pages = []
    for key, label in SCENES.items():
        if key not in config["pages"]:
            continue
        cards = []
        for card in config["cards"]:
            if card.get("page") != key or card.get("enabled", True) is not True:
                continue
            source = card.get("source")
            if isinstance(source, str) and source in valid:
                cards.append({"title": text(card.get("title")) or "Reading",
                              "wide": card.get("wide") is True, **valid[source]})
        # Now is a landing page; other empty pages leave the rotation.
        if key == "now" or cards:
            pages.append({"id": key, "title": text(config["pages"][key]) or label, "cards": cards})
    safe = config.get("sample") is True and config.get("condition") == "clear"
    settings = {"weather": {"enabled": False}, "useHomeAssistant": False,
                "flags": {"sampleReadings": config.get("sample") is True},
                "val": config["val"]}
    ready = evidence(settings, {}, {}, sample=True) if safe else {}
    lines = captions(settings, [page["id"] for page in pages], ready)
    return {"title": text(config.get("title")) or "My Wallboard",
            "sample": config.get("sample") is True, "pages": pages, "val": lines}

def snapshot():
    # To connect a different source, replace this read with a local,
    # owner-managed adapter that returns the same small reading dictionary.
    return build_snapshot(load(ROOT / "cards.json"), load(ROOT / "readings.json"))

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.headers.get("Host") not in {f"127.0.0.1:{self.server.server_port}",
                                           f"localhost:{self.server.server_port}"}:
            return self.send_error(403)
        path = urlsplit(self.path).path
        if path == "/api/dashboard":
            try:
                data = json.dumps(snapshot(), allow_nan=False).encode("utf-8")
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                return self.send_error(503, "Check the sample JSON files")
            return self.reply(data, "application/json; charset=utf-8")
        if path not in ROUTES:
            return self.send_error(404)
        filename, content_type = ROUTES[path]
        return self.reply((ROOT / filename).read_bytes(), content_type)

    def reply(self, data, content_type):
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; object-src 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(data)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8788)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        print(f"Open http://127.0.0.1:{server.server_port}/", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
