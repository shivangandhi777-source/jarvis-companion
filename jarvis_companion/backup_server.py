"""Receiver for the OLD laptop (low memory, stdlib only, no AI). Stores encrypted backups it cannot read, and shows a simple status page.
Run:  python -m jarvis_companion.backup_server --dir D:\\JarvisBackups --token SECRET --bind 192.168.1.20
Only private home-network clients are accepted. Optional screen view: put a JARVIS index.html in <dir>/site/ and open /jarvis."""
import argparse, hmac, ipaddress, os, re, secrets, time, html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
MAGIC = b"JBK1"; MAX = 20_000_000; KEEP = 30
NAME = re.compile(r"jarvis-\d{8}-\d{6}-[0-9a-f]{6}\.jbk")

def make(dirpath, token, bind="127.0.0.1", port=8765):
    os.makedirs(dirpath, exist_ok=True)
    def names(): return sorted(n for n in os.listdir(dirpath) if NAME.fullmatch(n))
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _s(self, code, body, ctype="application/json"):
            b = body if isinstance(body, bytes) else body.encode(); self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
            self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(b)
        def _lan(self):
            try: ip = ipaddress.ip_address(self.client_address[0]); return ip.is_private or ip.is_loopback
            except ValueError: return False
        def _auth(self):
            return hmac.compare_digest((self.headers.get("Authorization") or "").removeprefix("Bearer ").encode(), token.encode())
        def do_GET(self):
            if not self._lan(): return self._s(403, '{"error":"home network only"}')
            if self.path == "/":
                n = names(); last = html.escape(n[-1]) if n else "none yet"
                return self._s(200, "<!doctype html><meta charset=utf-8><title>JARVIS home</title><h1>JARVIS home (old laptop)</h1><p>Encrypted backups stored: %d</p><p>Latest: %s</p><p><a href='/jarvis'>Open JARVIS screen view</a></p><p>Backups are encrypted on the other laptop. This one cannot read them.</p>" % (len(n), last), "text/html; charset=utf-8")
            if self.path == "/jarvis":
                p = os.path.join(dirpath, "site", "index.html")
                return self._s(200, open(p, "rb").read(), "text/html; charset=utf-8") if os.path.isfile(p) else self._s(404, "Put a JARVIS index.html in the site folder.", "text/plain")
            if not self._auth(): return self._s(401, '{"error":"unauthorized"}')
            if self.path == "/list": return self._s(200, '{"backups": %s}' % __import__("json").dumps(names()))
            m = re.fullmatch(r"/get/(.+)", self.path)
            if m and NAME.fullmatch(m.group(1)): return self._s(200, open(os.path.join(dirpath, m.group(1)), "rb").read(), "application/octet-stream")
            self._s(404, '{"error":"not found"}')
        def do_POST(self):
            if not self._lan(): return self._s(403, '{"error":"home network only"}')
            if not self._auth(): return self._s(401, '{"error":"unauthorized"}')
            if self.path != "/backup": return self._s(404, '{"error":"not found"}')
            n = int(self.headers.get("Content-Length") or 0)
            if n < 40 or n > MAX: return self._s(413, '{"error":"bad size"}')
            blob = self.rfile.read(n)
            if blob[:4] != MAGIC: return self._s(400, '{"error":"not a JARVIS backup"}')
            name = "jarvis-%s-%s.jbk" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(3))
            with open(os.path.join(dirpath, name), "wb") as f: f.write(blob)
            for old in names()[:-KEEP]: os.remove(os.path.join(dirpath, old))   # keep the newest 30
            self._s(200, '{"stored": "%s", "bytes": %d}' % (name, n))
    return ThreadingHTTPServer((bind, port), H)
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--dir", required=True); a.add_argument("--token", required=True); a.add_argument("--bind", default="127.0.0.1"); a.add_argument("--port", type=int, default=8765)
    x = a.parse_args()
    if len(x.token) < 16: raise SystemExit("token must be at least 16 characters")
    print("Backup receiver on %s:%d (encrypted blobs only). Ctrl+C to stop." % (x.bind, x.port)); make(x.dir, x.token, x.bind, x.port).serve_forever()
