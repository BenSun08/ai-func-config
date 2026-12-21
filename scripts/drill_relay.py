"""Hold one real reply in a disposable worker network. No requests or replies are saved."""

import json
import socket
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from time import monotonic, sleep

EVENTS = Path("/events")
CHAT = "/v1/chat/completions"
ROUTES = {"GET": {"/v1/models", "/props"}, "POST": {"/apply-template", "/tokenize", CHAT}}
LIMIT = 2_000_000


def record_probe(path, peer):
    # Only the shutdown relay opts in. HTTP parsing can consume an interim
    # response or partial headers before reporting a disconnect.
    probes = EVENTS / "models"
    if path == "/v1/models" and probes.exists():
        try:
            received = peer.recv(1, socket.MSG_PEEK)
        except ConnectionResetError:
            received = b""
        with probes.open("ab") as stream:
            stream.write(b"response\n" if received else b"closed\n")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.forward()

    def do_POST(self):
        self.forward()

    def forward(self):
        # This process can reach only the dedicated local Unix socket and the
        # worker's private network. Relay no origin, cookie or authorization data.
        transport = HTTPConnection("127.0.0.1", 18193, timeout=35)
        self.connection.settimeout(35)
        try:
            length = int(self.headers.get("Content-Length", 0))
            if not (
                0 <= length <= LIMIT
                and self.path in ROUTES[self.command]
                and not self.headers.get("Transfer-Encoding")
            ):
                self.send_error(400)
                return
            data = self.rfile.read(length) if length else None
            transport.sock = socket.socket(socket.AF_UNIX)
            transport.sock.settimeout(35)
            transport.sock.connect("/provider.sock")
            transport.request(
                self.command,
                self.path,
                data,
                {
                    "Content-Type": "application/json",
                    "Connection": "close",
                },
            )
            if self.path == CHAT:
                # This is only an upper bound. The worker's 30 s budget
                # starts earlier and includes preflight and decoding.
                deadline = monotonic() + 30
                (EVENTS / "sent").touch(exist_ok=False)
            record_probe(self.path, transport.sock)
            response = transport.getresponse()
            raw = response.read(LIMIT + 1)
            if len(raw) > LIMIT or response.status != 200:
                self.send_error(502)
                return
            if self.path == CHAT:
                usage = json.loads(raw)["usage"]
                receipt = {key: usage[key] for key in ("prompt_tokens", "completion_tokens")}
                if not all(type(v) is int and v > 0 for v in receipt.values()):
                    self.send_error(502)
                    return
                (EVENTS / "reply.tmp").write_text(json.dumps(receipt))
                (EVENTS / "reply.tmp").rename(EVENTS / "reply.json")
                while not (EVENTS / "release").exists() and monotonic() < deadline:
                    sleep(0.02)
                if monotonic() >= deadline:
                    return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
            if self.path == CHAT and monotonic() < deadline:
                (EVENTS / "returned").touch(exist_ok=False)
        except Exception:
            # A killed worker can disconnect between request and reply.
            (EVENTS / "interrupted").touch()
        finally:
            transport.close()


if __name__ == "__main__":
    with HTTPServer(("127.0.0.1", 18193), Handler) as service:
        (EVENTS / "ready").touch(exist_ok=False)
        service.serve_forever()
