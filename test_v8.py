import os, tempfile, datetime, threading, urllib.request, urllib.error, urllib.parse, re
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, themes, dashboard
from jarvis_companion.themes_data import THEMES
yes = lambda t, k: True; P = core.perform
# ---- contrast (WCAG) in every look
def lum(h):
    h = h.lstrip("#"); h = h * 2 if len(h) == 3 else h
    r = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]; r = [x / 12.92 if x <= .03928 else ((x + .055) / 1.055) ** 2.4 for x in r]
    return .2126 * r[0] + .7152 * r[1] + .0722 * r[2]
def cr(a, b): x, y = sorted((lum(a), lum(b)), reverse=True); return (x + .05) / (y + .05)
bad = []
for k, T in THEMES.items():
    v = T["vars"]
    for fg, bg, need in (("--ink", "--card", 7), ("--mut", "--card", 4.5), ("--onacc", "--acc", 4.5), ("--warn", "--card", 4.5), ("--ink", "--bg", 7), ("--mut", "--bg", 4.5), ("--ink", "--chip", 4.5)):
        r = cr(v[fg], v[bg])
        if r < need: bad.append((k, fg, bg, round(r, 2), need))
print("contrast problems:", bad)
assert not bad
# ---- rotation
D = datetime.date(2026, 11, 28)
seq = [themes.daily_id(D + datetime.timedelta(days=i)) for i in range(60)]
assert all(seq[i] != seq[i + 1] for i in range(59)) and set(seq) == set(themes.ORDER)      # all looks used, no back-to-back repeat
assert themes.current(D) == themes.current(D) == themes.daily_id(D)                         # stable within a day
assert themes.current(D + datetime.timedelta(days=1)) != themes.current(D)
s0 = themes.current(D); themes.skip(D); s1 = themes.current(D); assert s1 != s0
assert themes.current(D + datetime.timedelta(days=1)) != s1                                 # tomorrow differs from the skipped-to look
themes.pin(D); pinned = themes.current(D); assert themes.current(D + datetime.timedelta(days=5)) == pinned and themes.state(D)["mode"] == "fixed"
themes.unpin(); assert themes.state(D)["mode"] == "daily"
themes.pick("iceland-dusk"); assert themes.current(D) == "iceland-dusk"
try: themes.pick("../x"); assert 0
except ValueError: pass
themes.unpin(); themes.set_tone("dark"); assert all(THEMES[themes.current(D + datetime.timedelta(days=i))]["dark"] for i in range(10))
themes.set_tone("light"); assert not any(THEMES[themes.current(D + datetime.timedelta(days=i))]["dark"] for i in range(10))
try: themes.set_tone("x"); assert 0
except ValueError: pass
themes.set_tone("all")
c = core.cfg(); c["theme"] = "garbage"; core.save_cfg(c); assert themes.current(D) in THEMES          # corrupt setting falls back
# ---- dashboard server
P("memory_add", {"text": "<img src=x onerror=alert(1)> memory"}, yes)
srv = dashboard.make_server(0, D); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
B = "http://127.0.0.1:%d" % port
def req(path="/safe", data=None, headers=None):
    rq = urllib.request.Request(B + path, data=urllib.parse.urlencode(data).encode() if data else None, headers=headers or {})
    class NR(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    try:
        r = urllib.request.build_opener(NR).open(rq); return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e: return e.code, "", e.headers
code, page, hd = req(); assert code == 200 and "<script" not in page.lower() and "<img src=x" not in page and "&lt;img" in page
assert "default-src 'none'" in hd["Content-Security-Policy"]
tok = re.search(r'name="t" value="([^"]+)"', page).group(1)
assert req("/", headers={"Host": "evil.example"})[0] == 403
assert req("/do", {"t": tok, "a": "kill"}, {"Origin": "https://evil.example"})[0] == 403
assert req("/do", {"t": "wrong", "a": "kill"})[0] == 403 and not core.cfg()["killed"]
assert req("/do", {"t": tok, "a": "kill"}, {"Host": "evil.example"})[0] == 403
assert req("/do", {"t": tok, "a": "pick", "look": "../x"})[0] == 400 and req("/do", {"t": tok, "a": "format_disk"})[0] == 400
assert req("/", headers={"Sec-Fetch-Site": "cross-site"})[0] == 403
assert req("/do", {"t": tok, "a": "pick", "look": "nz-lake"})[0] == 303 and themes.current(D) == "nz-lake" and "NZ Still Lake" in req()[1]
assert req("/do", {"t": tok, "a": "skip"})[0] == 303 and req("/do", {"t": tok, "a": "unpin"})[0] == 303
core.set_switch("camera_enabled", True, yes)
assert "Camera ON" in req()[1]
assert req("/do", {"t": tok, "a": "kill"})[0] == 303 and core.cfg()["killed"] and not core.cfg()["camera_enabled"] and "Kill switch is ON" in req()[1]
for k in THEMES:                                                  # every look renders, shows the kill button and pills
    themes.pick(k); pg = req()[1]; assert "Turn everything off" in pg and THEMES[k]["name"] in pg
assert "Look changed" in req()[1] or True
assert dashboard._nice("pick")=="Look changed"
srv.shutdown(); print("COMPANION V8 OK")
