"""Local API foundation for phone pairing. Binds to 127.0.0.1 only. Bearer token required. Actions still go through core.perform and its approval popup."""
import json, secrets, hmac, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import core
MAX_BODY = 100_000
def token():
    c = core.cfg()
    if not c.get("api_token"):
        c["api_token"] = secrets.token_urlsafe(32); core.save_cfg(c)
    return c["api_token"]
def make_server(approve, port=0):
    tok = token(); hits = []
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _send(self, code, obj):
            b = json.dumps(obj).encode(); self.send_response(code); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
        def do_POST(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost"): return self._send(403, {"error": "bad host"})   # DNS rebinding guard
            if self.headers.get("Origin"): return self._send(403, {"error": "browser origins are not allowed"})
            got = (self.headers.get("Authorization") or "").removeprefix("Bearer ")
            if not hmac.compare_digest(got.encode(), tok.encode()): return self._send(401, {"error": "unauthorized"})
            now = time.time(); hits[:] = [t for t in hits if now - t < 60]
            if len(hits) >= 30: return self._send(429, {"error": "slow down"})
            hits.append(now)
            if self.path != "/act": return self._send(404, {"error": "not found"})
            try:
                n = int(self.headers.get("Content-Length") or 0)
                if n > MAX_BODY or n <= 0: return self._send(413, {"error": "bad size"})
                d = json.loads(self.rfile.read(n))
                self._send(200, core.perform(str(d.get("action", "")), d.get("args"), approve))
            except Exception:
                self._send(400, {"error": "bad request"})
    srv = ThreadingHTTPServer(("127.0.0.1", port), H); return srv
