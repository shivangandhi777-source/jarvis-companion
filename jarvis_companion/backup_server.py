"""Receiver for the OLD laptop (low memory, stdlib only, no AI). Stores encrypted backups it cannot read, and shows a simple status page.
Run:  python -m jarvis_companion.backup_server --dir D:\\JarvisBackups --token SECRET --bind 192.168.1.20
Only private home-network clients are accepted. Optional screen view: put a JARVIS index.html in <dir>/site/ and open /jarvis."""
import argparse, hmac, hashlib, ipaddress, os, re, secrets, time, html
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
MAGIC = b"JBK1"; MAX = 20_000_000; KEEP = 30; SKEW = 120   # signed requests must be within 2 minutes
NAME = re.compile(r"jarvis-\d{8}-\d{6}-[0-9a-f]{6}\.jbk")

def sign(token, method, path, ts, nonce, body_hash):
    """Signature that proves the sender knows the token without sending the token itself."""
    return hmac.new(token.encode(), ("%s\n%s\n%s\n%s\n%s" % (method, path, ts, nonce, body_hash)).encode(), hashlib.sha256).hexdigest()

def make(dirpath, token, bind="127.0.0.1", port=8765, legacy_bearer=False):
    os.makedirs(dirpath, exist_ok=True)
    seen = {}   # nonce -> time, blocks replay of a sniffed request
    def names(): return sorted(n for n in os.listdir(dirpath) if NAME.fullmatch(n))
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _s(self, code, body, ctype="application/json"):
            b = body if isinstance(body, bytes) else body.encode(); self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
            self.send_header("X-Content-Type-Options", "nosniff"); self.end_headers(); self.wfile.write(b)
        def _lan(self):
            try: ip = ipaddress.ip_address(self.client_address[0]); return ip.is_private or ip.is_loopback
            except ValueError: return False
        def _auth(self, method):
            """Signed request: X-JB-Time, X-JB-Nonce, X-JB-Hash (sha256 of body), X-JB-Sig. The token never crosses the network.
            The old plain Bearer header is refused unless the server was started with --allow-legacy-bearer."""
            h = self.headers
            if legacy_bearer and h.get("Authorization") and hmac.compare_digest(h.get("Authorization").removeprefix("Bearer ").encode(), token.encode()): return True
            ts, nonce, bh, sig = h.get("X-JB-Time") or "", h.get("X-JB-Nonce") or "", h.get("X-JB-Hash") or "", h.get("X-JB-Sig") or ""
            if not (ts.isdigit() and 8 <= len(nonce) <= 64 and re.fullmatch(r"[0-9a-f]{64}", bh) and sig): return False
            now = time.time()
            if abs(now - int(ts)) > SKEW: return False
            if not hmac.compare_digest(sign(token, method, self.path, ts, nonce, bh), sig): return False
            for k in [k for k, t in seen.items() if now - t > 2 * SKEW]: del seen[k]
            if nonce in seen: return False
            seen[nonce] = now; self._bh = bh; return True
        def do_GET(self):
            if not self._lan(): return self._s(403, '{"error":"home network only"}')
            if self.path == "/":
                n = names(); last = html.escape(n[-1]) if n else "none yet"
                return self._s(200, "<!doctype html><meta charset=utf-8><title>JARVIS home</title><h1>JARVIS home (old laptop)</h1><p>Encrypted backups stored: %d</p><p>Latest: %s</p><p><a href='/jarvis'>Open JARVIS screen view</a></p><p>Backups are encrypted on the other laptop. This one cannot read them.</p>" % (len(n), last), "text/html; charset=utf-8")
            if self.path == "/jarvis":
                p = os.path.join(dirpath, "site", "index.html")
                return self._s(200, open(p, "rb").read(), "text/html; charset=utf-8") if os.path.isfile(p) else self._s(404, "Put a JARVIS index.html in the site folder.", "text/plain")
            if not self._auth("GET"): return self._s(401, '{"error":"unauthorized"}')
            if self.path == "/list": return self._s(200, '{"backups": %s}' % __import__("json").dumps(names()))
            m = re.fullmatch(r"/get/(.+)", self.path)
            if m and NAME.fullmatch(m.group(1)): return self._s(200, open(os.path.join(dirpath, m.group(1)), "rb").read(), "application/octet-stream")
            self._s(404, '{"error":"not found"}')
        def do_POST(self):
            if not self._lan(): return self._s(403, '{"error":"home network only"}')
            if not self._auth("POST"): return self._s(401, '{"error":"unauthorized"}')
            if self.path != "/backup": return self._s(404, '{"error":"not found"}')
            n = int(self.headers.get("Content-Length") or 0)
            if n < 40 or n > MAX: return self._s(413, '{"error":"bad size"}')
            blob = self.rfile.read(n)
            if getattr(self, "_bh", None) and hashlib.sha256(blob).hexdigest() != self._bh: return self._s(400, '{"error":"body does not match signature"}')
            if blob[:4] != MAGIC: return self._s(400, '{"error":"not a JARVIS backup"}')
            name = "jarvis-%s-%s.jbk" % (time.strftime("%Y%m%d-%H%M%S"), secrets.token_hex(3))
            with open(os.path.join(dirpath, name), "wb") as f: f.write(blob)
            for old in names()[:-KEEP]: os.remove(os.path.join(dirpath, old))   # keep the newest 30
            self._s(200, '{"stored": "%s", "bytes": %d}' % (name, n))
    return ThreadingHTTPServer((bind, port), H)
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--dir", required=True); a.add_argument("--token", required=True); a.add_argument("--bind", default="127.0.0.1"); a.add_argument("--port", type=int, default=8765); a.add_argument("--allow-legacy-bearer", action="store_true", help="also accept the old plain Bearer header (not recommended)")
    x = a.parse_args()
    if len(x.token) < 16: raise SystemExit("token must be at least 16 characters")
    print("Backup receiver on %s:%d (encrypted blobs only). Ctrl+C to stop." % (x.bind, x.port)); make(x.dir, x.token, x.bind, x.port, x.allow_legacy_bearer).serve_forever()
