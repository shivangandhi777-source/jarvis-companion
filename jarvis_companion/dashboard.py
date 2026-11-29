"""Dashboard: a calm page on THIS laptop only (127.0.0.1). No JavaScript, no network, no accounts. Run: python -m jarvis_companion.dashboard
Shows status, memory, helpers and recent activity, with the daily look. Buttons: theme controls (visual only) and "Turn everything off" (kill switch).
Approvals still appear as Windows popups; they are not on this page."""
import html, json, hmac, secrets, time, urllib.parse, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import core, themes, memory, agents
from .themes_data import THEMES
from .dashboard_css import CSS
E = html.escape

def _today_log(n=5):
    try: lines = core.LOG.read_text(encoding="utf-8").splitlines()[-60:]
    except FileNotFoundError: return []
    out = []
    for l in reversed(lines):
        try: o = json.loads(l)
        except ValueError: continue
        if o.get("kind") in ("start", "status"): continue
        out.append((str(o.get("t", ""))[11:16], str(o.get("detail", ""))[:80], str(o.get("result", ""))[:30]))
        if len(out) >= n: break
    return out
RESULT = {"ok": "done", "denied": "you said no"}
NICE = {"pick": "Look changed", "skip": "Next look", "pin": "Look kept", "unpin": "Daily rotation on", "tone": "Look filter changed", "kill": "Everything turned off",
        "camera_enabled": "Camera switch", "mic_enabled": "Mic switch", "screen_enabled": "Screen switch", "input_enabled": "Keyboard switch"}
def _nice(d): return NICE.get(d, d)

def render(token, today=None):
    st = themes.state(today); T = THEMES[st["current"]]; c = core.cfg()
    v = "".join("%s:%s;" % kv for kv in T["vars"].items())
    css = CSS.replace("@@HEAD@@", T["head"]).replace("@@BODY@@", "'DejaVu Sans','Segoe UI',system-ui,sans-serif")
    def pill(label, on, good=False): return '<i class="%s">%s</i>' % ("ok" if on and good else "", E(label))
    pills = [pill("Brain ready" if c.get("ai_provider") else "No AI brain yet", bool(c.get("ai_provider")), True)]
    for k, n in (("camera_enabled", "Camera"), ("mic_enabled", "Mic"), ("screen_enabled", "Screen"), ("input_enabled", "Keyboard")): pills.append(pill("%s %s" % (n, "ON" if c.get(k) else "off"), False))
    pills.append(pill("Level " + core.seclevel(), False))
    note = '<p class="warnnote">Kill switch is ON. Everything is off.</p>' if c.get("killed") else ""
    mem = memory.load(); agl = agents.load(); log = _today_log()
    memh = "".join("<li>%s</li>" % E(m["text"][:70]) for m in mem[:3]) or "<li>Nothing saved yet</li>"
    agh = "".join('<li><b>%s</b><span>%s</span></li>' % (E(a["name"]), "ready" if a["on"] else "off") for a in agl[:4]) or "<li>No helpers</li>"
    logh = "".join('<li><time>%s</time>%s<em>%s</em></li>' % (E(t), E(_nice(d)), E(RESULT.get(r, r))) for t, d, r in log) or "<li>Nothing yet today</li>"
    tok = '<input type="hidden" name="t" value="%s">' % E(token)
    def form(act, label, cls="ghost", extra=""): return '<form method="post" action="/do">%s<input type="hidden" name="a" value="%s">%s<button class="%s">%s</button></form>' % (tok, act, extra, cls, E(label))
    opts = "".join('<option value="%s"%s>%s</option>' % (k, " selected" if k == st["current"] else "", E(n)) for k, n in st["looks"].items())
    tone = "".join('<option value="%s"%s>%s</option>' % (k, " selected" if k == st["tone"] else "", n) for k, n in (("all", "All looks"), ("light", "Light only"), ("dark", "Dark only")))
    bar = ('<div class="bar"><span>Today\'s look: <b>%s</b> (%s)</span>%s%s'
           '<form method="post" action="/do">%s<input type="hidden" name="a" value="pick"><select name="look" aria-label="Pick a look">%s</select><button class="ghost">Use this look</button></form>'
           '<form method="post" action="/do">%s<input type="hidden" name="a" value="tone"><select name="tone" aria-label="Which looks">%s</select><button class="ghost">Set</button></form>%s</div>') % (
        E(st["name"]), "kept until you change it" if st["mode"] == "fixed" else "changes every day",
        form("skip", "Next look"), form("pin", "Keep this look") if st["mode"] == "daily" else form("unpin", "Change daily again"),
        tok, opts, tok, tone, "")
    return ("<!doctype html><html lang=en><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'><meta http-equiv=refresh content=20><title>JARVIS</title>"
      "<style>:root{%s}%s</style><body><div class=wrap><aside class=side><div class=logo><span class=leaf>%s</span><b>Jarvis</b></div><nav><a class=on>Home</a><a>Memory</a><a>Agents</a><a>Skills</a><a>Files</a><a>Activity</a><a>Settings</a></nav><div class=foot>This laptop only</div></aside>"
      "<main><div class=hero>%s<div class=ht><h1>Good %s</h1><p class=sub>%s</p></div><div class=clock>%s<small>%s</small></div></div>%s"
      "<div class=grid><section class=card><h2>Right now</h2><div class=pills>%s</div>%s<p class=mut>Everything that changes something asks you first, in a popup window.</p>%s</section>"
      "<section class=card><h2>Waiting for you</h2><p class=mut>Nothing is shown here yet. Approvals appear as popup windows on this laptop.</p></section>"
      "<section class=card><h2>Memory (%d)</h2><ul>%s</ul></section>"
      "<section class=card><h2>Helpers</h2><ul class=ag>%s</ul></section>"
      "<section class='card wide'><h2>Recent</h2><ul class=log>%s</ul></section></div></main></div></body></html>") % (
        v, css, E(T["leaf"]), T["svg"], ("morning" if time.localtime().tm_hour < 12 else "afternoon" if time.localtime().tm_hour < 18 else "evening"), E(T["tag"]),
        time.strftime("%I:%M %p").lstrip("0").lower(), time.strftime("%A"), bar, "".join(pills), note, form("kill", "Turn everything off", "kill"), len(mem), memh, agh, logh)

def make_server(port=0, today=None):
    token = secrets.token_urlsafe(24)
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass
        def _ok_host(self):
            h = (self.headers.get("Host") or "").split(":")[0]
            return h in ("127.0.0.1", "localhost") and self.headers.get("Sec-Fetch-Site", "same-origin") in ("same-origin", "none", "same-site")
        def _send(self, code, body, ctype="text/html; charset=utf-8", extra=()):
            b = body.encode(); self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(b)))
            self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
            self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store")
            for k, v in extra: self.send_header(k, v)
            self.end_headers(); self.wfile.write(b)
        def do_GET(self):
            if not self._ok_host(): return self._send(403, "forbidden", "text/plain")
            if self.path != "/": return self._send(404, "not found", "text/plain")
            self._send(200, render(token, today))
        def do_POST(self):
            if not self._ok_host() or self.path != "/do": return self._send(403, "forbidden", "text/plain")
            o = self.headers.get("Origin")
            if o and o not in ("http://127.0.0.1:%d" % self.server.server_address[1], "http://localhost:%d" % self.server.server_address[1]): return self._send(403, "forbidden", "text/plain")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > 2000: return self._send(413, "bad size", "text/plain")
            f = {k: v[0] for k, v in urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace")).items()}
            if not hmac.compare_digest(f.get("t", "").encode(), token.encode()): return self._send(403, "forbidden", "text/plain")
            a = f.get("a")
            try:
                if a == "kill": core.kill()
                elif a == "skip": themes.skip(today)
                elif a == "pin": themes.pin(today)
                elif a == "unpin": themes.unpin()
                elif a == "pick": themes.pick(f.get("look", ""), today)
                elif a == "tone": themes.set_tone(f.get("tone", ""))
                else: return self._send(400, "bad action", "text/plain")
            except ValueError: return self._send(400, "bad value", "text/plain")
            core.log("dashboard", a, "ok")
            self._send(303, "", "text/plain", [("Location", "/")])
    return ThreadingHTTPServer(("127.0.0.1", port), H)

def main(port=8770):
    """Start the page (or just reopen it if it is already running) and open the browser."""
    try: s = make_server(port)
    except OSError:
        webbrowser.open("http://127.0.0.1:%d/" % port); return
    url = "http://127.0.0.1:%d/" % s.server_address[1]
    print("JARVIS dashboard at", url, "(this laptop only). Ctrl+C to stop."); webbrowser.open(url); s.serve_forever()

if __name__ == "__main__":
    main()
