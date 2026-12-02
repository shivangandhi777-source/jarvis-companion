"""v11 merge: / serves the app with the session token, /safe keeps the zero-JS dashboard, panel actions, token rules. Browser part is test_v11_browser.js (headless Chrome, not Windows)."""
import os, tempfile, json, threading, urllib.request, urllib.error
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, dashboard, bridge
asked = []
def approve(t, k): asked.append(k); return True
srv = dashboard.make_server(0, approve=approve); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
O = "http://127.0.0.1:%d" % port
class NR(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k): return None
op = urllib.request.build_opener(NR)
def call(method, path, headers=None, data=None):
    try:
        r = op.open(urllib.request.Request(O + path, data=data, method=method, headers=headers or {})); return r.status, r.read().decode(), r.headers
    except urllib.error.HTTPError as e: return e.code, e.read().decode(), e.headers
st, page, _ = call("GET", "/"); assert st == 200 and 'name="companion-token"' in page and "Your JARVIS" in page and "__cpage" in page
tok = page.split('name="companion-token" content="')[1].split('"')[0]; assert len(tok) >= 40
assert page.count(tok) == 1                                         # token appears once, in the meta tag only
st, safe, _ = call("GET", "/safe"); assert st == 200 and "<script" not in safe.lower() and 'action="/safe/kill"' in safe and 'href="/"' in safe
st, _, h = call("GET", "/app"); assert st == 303 and h["Location"] == "/"
assert call("GET", "/safe", {"Host": "evil.example"})[0] == 403 and call("GET", "/", {"Host": "evil.example"})[0] == 403
assert call("GET", "/", {"Sec-Fetch-Site": "cross-site"})[0] == 403
J = {"Content-Type": "application/json", "X-Jarvis-Token": tok, "Origin": O}
def act(a, g=None, hd=None):
    s, b, _ = call("POST", "/act", hd or J, json.dumps({"action": a, "args": g or {}}).encode()); return s, (json.loads(b) if b.startswith("{") else b)
for bad in ({**J, "X-Jarvis-Token": "x" * 43}, {k: v for k, v in J.items() if k != "X-Jarvis-Token"}, {**J, "Origin": "http://evil.example"}):
    assert act("companion_status", hd=bad)[0] == 403                   # no panel action works without the token and own origin
# status: level, switches, log; never a key
core.perform("ai_set_key", {"provider": "groq", "key": "gsk_SECRETKEY1234567890"}, approve)
s, r = act("companion_status"); assert s == 200 and r["ok"] and r["result"]["level"] == "B" and set(r["result"]["switches"]) == {"camera", "mic", "screen", "input"}
assert "SECRETKEY" not in json.dumps(r) and "SECRETKEY" not in json.dumps(act("ai_models")[1]) and act("ai_models")[1]["result"]["providers"]["groq"]["key_saved"] is True
# switches ask first; kill never asks
asked.clear(); assert act("set_switch", {"name": "mic", "on": True})[1]["ok"] and "set_switch" in asked and core.cfg()["mic_enabled"] is True
asked.clear(); assert act("set_switch", {"name": "bogus", "on": True})[1]["ok"] is False
asked.clear(); r = act("companion_kill")[1]; assert r["ok"] and asked == [] and core.cfg()["mic_enabled"] is False and core.cfg()["killed"] is True
assert act("set_switch", {"name": "camera", "on": True})[1]["ok"] is False        # cannot switch on while killed
assert core.cfg()["camera_enabled"] is False
# /safe/kill works with the page token and not without
core.save_cfg({**core.cfg(), "killed": False, "mic_enabled": True})
ft = tok  # the /safe page has its own token
ft = safe.split('name="t" value="')[1].split('"')[0]
import urllib.parse
def post(path, d, hd=None): return call("POST", path, {"Content-Type": "application/x-www-form-urlencoded", "Origin": O, **(hd or {})}, urllib.parse.urlencode(d).encode())
assert post("/safe/kill", {"t": "wrong"})[0] == 403 and core.cfg()["mic_enabled"] is True
s, _, h = post("/safe/kill", {"t": ft}); assert s == 303 and h["Location"] == "/safe" and core.cfg()["mic_enabled"] is False
# panels: memory / skills / files round trip through /act
assert act("memory_add", {"text": "likes mountains", "category": "preference"})[1]["ok"]
items = act("memory_list")[1]["result"]["items"]; assert items[0]["text"] == "likes mountains"
assert act("memory_edit", {"id": items[0]["id"], "text": "likes lakes"})[1]["ok"] and act("memory_delete", {"id": items[0]["id"]})[1]["ok"]
r = act("skill_add", {"name": "Summarise", "desc": "short", "prompt": "Summarise the text in three lines."})[1]; assert r["ok"]
sid = r["result"]["id"]; ex = act("skill_export", {"id": sid})[1]["result"]; assert act("skill_toggle", {"id": sid})[1]["ok"] and act("skill_delete", {"id": sid})[1]["ok"]
assert act("skill_import", {"json": ex})[1]["ok"]
assert act("fs_write", {"path": "a.txt", "text": "hello"})[1]["ok"] and act("fs_read", {"path": "a.txt"})[1]["result"] == "hello" and "a.txt" in act("fs_list", {"path": "."})[1]["result"]
assert act("fs_delete", {"path": "a.txt"})[1]["ok"] and act("fs_recovery_list")[1]["result"]
rid = act("fs_recovery_list")[1]["result"][-1]["id"]; assert act("fs_restore", {"id": rid})[1]["ok"]
assert act("fs_read", {"path": "a.txt:hidden"})[1]["ok"] is False                 # v10 guard still applies through the panel
assert "folders_list" and act("folders_list")[1]["ok"]
assert act("set_security_level", {"level": "C"})[1]["ok"] and act("companion_status")[1]["result"]["level"] == "C"
assert not any("likes" in x["detail"] or "SECRET" in x["detail"] for x in bridge._log(200))   # log holds no memory text or keys
srv.shutdown(); print("COMPANION V11 OK")
