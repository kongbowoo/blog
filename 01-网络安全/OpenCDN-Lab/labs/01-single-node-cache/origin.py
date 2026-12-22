#!/usr/bin/env python3
"""Deterministic HTTP origin for the local ATS cache lab."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from datetime import datetime, timezone
import hashlib

ROOT = Path(__file__).resolve().parent
LOG = ROOT / "origin-access.log"
BODY = b"OpenCDN Lab: stable cacheable object for Apache Traffic Server.\n"
ETAG = '"' + hashlib.sha256(BODY).hexdigest()[:24] + '"'

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        with LOG.open("a", encoding="utf-8") as fp:
            fp.write(f"{datetime.now(timezone.utc).isoformat()} GET {self.path}\n")
        if self.headers.get("If-None-Match") == ETAG:
            self.send_response(304)
            self.send_header("ETag", ETAG)
            self.send_header("Cache-Control", "public, max-age=120")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Cache-Control", "public, max-age=120")
        self.send_header("ETag", ETAG)
        self.send_header("Content-Length", str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)

    def log_message(self, fmt, *args):
        # Keep access evidence in origin-access.log only.
        return

if __name__ == "__main__":
    server = ThreadingHTTPServer(("127.0.0.1", 8081), Handler)
    print("Origin listening on http://127.0.0.1:8081", flush=True)
    server.serve_forever()
