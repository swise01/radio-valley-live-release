"""Nightshift GT Solo: local-only by default, no RVL or HA dependencies."""
import argparse
import json
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from racing_receiver import RacingReceiver, GAME_NAME_BY_KEY, player_address

ROOT = Path(__file__).resolve().parent / "viewer"
FILES = {"/":("index.html","text/html"), **{
    "/"+name:(name,media) for name,media in (
        ("solo.css","text/css"),("solo.js","text/javascript"),
        ("racing-frame.html","text/html"),("racing-frame.js","text/javascript"),
        ("racing-frame.css","text/css"))
}}
POLICY = "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; frame-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'self'; base-uri 'none'; form-action 'none'"

class Server(ThreadingHTTPServer):
    daemon_threads = True
    # Limit concurrent streaming connections and unfinished HTTP requests.
    def __init__(self, address, receiver, viewer):
        super().__init__(address, Handler)
        self.receiver = receiver
        self.viewer = viewer
        self.slots = threading.BoundedSemaphore(16)
        self.streams = threading.BoundedSemaphore(2)
        self.done = threading.Event()
    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request,address)
        except BaseException:
            self.slots.release()
            raise
    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request,address)
        finally:
            self.slots.release()

class Handler(BaseHTTPRequestHandler):
    def setup(self):
        super().setup()
        self.connection.settimeout(5)
    def log_message(self,*args):
        pass
    def send_asset_headers(self, media, length=None):
        self.send_response(200)
        self.send_header("Content-Type",media+"; charset=utf-8")
        self.send_header("Cache-Control","no-store")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Content-Security-Policy",POLICY)
        self.send_header("Referrer-Policy","no-referrer")
        if length is not None:
            self.send_header("Content-Length",str(length))
        self.end_headers()
    def do_GET(self):
        ip,port=self.server.server_address
        hosts={f"{ip}:{port}"}
        if ip=="127.0.0.1":
            hosts.add(f"localhost:{port}")
        allowed={self.server.viewer, "127.0.0.1", ip}
        if (self.client_address[0] not in allowed or
                self.headers.get("Host","") not in hosts or
                self.headers.get("Sec-Fetch-Site","") == "cross-site" or
                self.headers.get("Origin","") not in {"",*(f"http://{h}" for h in hosts)}):
            self.send_error(403)
            return
        if self.path == "/events":
            if not self.server.streams.acquire(blocking=False):
                self.send_error(503)
                return
            try:
                self.send_asset_headers("text/event-stream")
                while not self.server.done.is_set():
                    data=json.dumps(self.server.receiver.snapshot(),allow_nan=False,separators=(",",":"))
                    self.wfile.write(("data: "+data+"\n\n").encode())
                    self.wfile.flush()
                    if self.server.done.wait(1/30):
                        break
            except (OSError, ConnectionError):
                pass
            finally:
                self.server.streams.release()
            return
        if self.path not in FILES:
            self.send_error(404)
            return
        name,media=FILES[self.path]
        data=(ROOT/name).read_bytes()
        self.send_asset_headers(media,len(data))
        self.wfile.write(data)

def main():
    p=argparse.ArgumentParser(description="Nightshift GT Solo — no RVL or Home Assistant required.")
    p.add_argument("--source",help="Exact game console or PC IPv4 (required; prompted if omitted)")
    p.add_argument("--game",choices=GAME_NAME_BY_KEY,default="auto")
    p.add_argument("--udp-port",type=int,default=5311)
    p.add_argument("--http-port",type=int,default=5312)
    p.add_argument("--hold",type=int,default=6)
    p.add_argument("--lan-ip",help="This computer's private IPv4 for the UDP listener (otherwise all local interfaces)")
    p.add_argument("--tv",help="Exact private IPv4 of one approved remote browser; requires --lan-ip")
    args=p.parse_args()
    receiver=RacingReceiver()
    try:
        source=player_address(args.source or input("Forza console/PC private IPv4: ").strip())
        if args.tv and not args.lan_ip:
            p.error("--tv requires --lan-ip")
        lan=player_address(args.lan_ip) if args.lan_ip else "0.0.0.0"
        tv=player_address(args.tv) if args.tv else None
        if not 1024<=args.http_port<=65535:
            p.error("HTTP port must be 1024–65535")
        server=Server((lan if tv else "127.0.0.1",args.http_port),receiver,tv)
        try:
            receiver.start(source,args.udp_port,args.game,args.hold,bind=lan)
            print(f"Open http://{server.server_address[0]}:{server.server_port}/ in your browser. UDP {args.udp_port}. Ctrl+C to stop.",flush=True)
            server.serve_forever()
        finally:
            server.done.set()
            server.server_close()
    except KeyboardInterrupt:
        print("\nNightshift GT stopped.")
    except (ValueError,OSError,EOFError) as exc:
        p.exit(2,f"Unable to start Nightshift GT: {exc}\n")
    finally:
        receiver.stop()

if __name__ == "__main__":
    main()
