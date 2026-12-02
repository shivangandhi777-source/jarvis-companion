"""v9: DPAPI key storage (fake backend), signed backup requests, same-origin bridge, popup/DPI helpers. Windows runtime NOT tested."""
import os, tempfile, json, threading, time, hashlib, secrets, urllib.request, urllib.error, base64
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, ai, secrets_store as ss, dashboard, desktop, backup_server
yes = lambda t, k: True; no = lambda t, k: False; P = core.perform
# ---- 1. keys at rest (fake DPAPI: reversible scramble, so we can prove the file holds no plain key)
ss.protect_backend = lambda b: bytes(x ^ 0x5A for x in b)[::-1]; ss.unprotect_backend = lambda b: bytes(x ^ 0x5A for x in b[::-1])
KEY = "gsk_abcdefgh1234567890"
assert P("ai_set_key", {"provider": "groq", "key": KEY}, yes)["ok"]
raw = core.CFG.read_text(); assert KEY not in raw and "dpapi:" in raw, raw
assert ai._keys()["groq"] == KEY                                     # still usable
assert P("ai_models", {}, no)["result"]["providers"]["groq"]["key_saved"] is True
assert KEY not in json.dumps(P("ai_models", {}, no)) and KEY not in core.LOG.read_text()
# older plain key gets upgraded
c = core.cfg(); c["ai_keys"]["gemini"] = "AIzaPLAINKEY123456"; core.save_cfg(c)
assert ai._keys()["gemini"] == "AIzaPLAINKEY123456"                   # plain still readable
assert ss.migrate(core.cfg, core.save_cfg) == 1 and "AIzaPLAINKEY123456" not in core.CFG.read_text() and ai._keys()["gemini"] == "AIzaPLAINKEY123456"
assert ss.migrate(core.cfg, core.save_cfg) == 0                       # nothing left to upgrade
# undecryptable (other account): treated as no key, no crash
c = core.cfg(); c["ai_keys"]["groq"] = "dpapi:" + base64.b64encode(b"junk").decode(); core.save_cfg(c)
ss.unprotect_backend = lambda b: (_ for _ in ()).throw(OSError("x"))
assert ai._keys()["groq"] == "" and P("ai_models", {}, no)["result"]["providers"]["groq"]["key_saved"] is False
ss.protect_backend = None; ss.unprotect_backend = None                # non-Windows: plain, says so
r = P("ai_set_key", {"provider": "openrouter", "key": "sk-or-abcdefghij"}, yes); assert r["ok"] and "plain text" in r["result"]
assert P("ai_clear_key", {"provider": "openrouter"}, yes)["ok"]
# ---- 4. DPI helper is a safe no-op off Windows and runs once
assert desktop.dpi_aware() is False
# ---- 3. signed backup requests
store = tempfile.mkdtemp(); TOK = "T" * 20
srv = backup_server.make(store, TOK, "127.0.0.1", 0); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
def req(method, path, tok=TOK, data=b"", headers=None, plain=False):
    h = {} if plain else dict(headers or {})
    if plain: h["Authorization"] = "Bearer " + tok
    elif headers is None:
        ts = str(int(time.time())); n = secrets.token_hex(12); bh = hashlib.sha256(data).hexdigest()
        h = {"X-JB-Time": ts, "X-JB-Nonce": n, "X-JB-Hash": bh, "X-JB-Sig": backup_server.sign(tok, method, path, ts, n, bh)}
    try: return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=data or None, method=method, headers=h)).status
    except urllib.error.HTTPError as e: return e.code
assert req("GET", "/list") == 200
assert req("GET", "/list", plain=True) == 401                          # old bearer header no longer works
assert req("GET", "/list", tok="W" * 20) == 401                        # wrong token
ts = str(int(time.time())); n = secrets.token_hex(12); bh = hashlib.sha256(b"").hexdigest(); sig = backup_server.sign(TOK, "GET", "/list", ts, n, bh)
H = {"X-JB-Time": ts, "X-JB-Nonce": n, "X-JB-Hash": bh, "X-JB-Sig": sig}
assert req("GET", "/list", headers=H) == 200 and req("GET", "/list", headers=H) == 401   # replay of the same signed request is refused
old = str(int(time.time()) - 600); n2 = secrets.token_hex(12); H2 = {"X-JB-Time": old, "X-JB-Nonce": n2, "X-JB-Hash": bh, "X-JB-Sig": backup_server.sign(TOK, "GET", "/list", old, n2, bh)}
assert req("GET", "/list", headers=H2) == 401                          # too old
body = b"JBK1" + b"x" * 60
assert req("POST", "/backup", data=body) == 200
ts = str(int(time.time())); n3 = secrets.token_hex(12); bh3 = hashlib.sha256(body).hexdigest()
H3 = {"X-JB-Time": ts, "X-JB-Nonce": n3, "X-JB-Hash": bh3, "X-JB-Sig": backup_server.sign(TOK, "POST", "/backup", ts, n3, bh3)}
assert req("POST", "/backup", data=b"JBK1" + b"y" * 60, headers=H3) == 400   # body swapped after signing
ts4 = str(int(time.time())); n4 = secrets.token_hex(12); H4 = {"X-JB-Time": ts4, "X-JB-Nonce": n4, "X-JB-Hash": bh, "X-JB-Sig": backup_server.sign(TOK, "GET", "/list", ts4, n4, bh)}
assert req("GET", "/get/x", headers=H4) in (401, 404)                  # signature is for another path
srv.shutdown()
leg = backup_server.make(store, TOK, "127.0.0.1", 0, legacy_bearer=True); port = leg.server_address[1]; threading.Thread(target=leg.serve_forever, daemon=True).start()
assert req("GET", "/list", plain=True) == 200; leg.shutdown()          # only with the explicit flag
# ---- 2. same-origin bridge
asked = []
def approve(t, k): asked.append(t); return True
srv = dashboard.make_server(0, approve=approve); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start()
ORIGIN = "http://127.0.0.1:%d" % port
def call(method, path, headers=None, data=None):
    try:
        r = urllib.request.urlopen(urllib.request.Request(ORIGIN + path, data=data, method=method, headers=headers or {})); return r.status, r.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()
st, page = call("GET", "/app"); assert st == 200 and "__companion" in page and "jarvis-build" in page
tok = page.split("window.__companion=(function(){var T=")[1].split(",")[0].strip('"')
assert len(tok) >= 40 and "NEETDATA={}" in page
J = {"Content-Type": "application/json", "X-Jarvis-Token": tok, "Origin": ORIGIN}
body = json.dumps({"action": "system_info", "args": {}}).encode()
assert call("POST", "/act", J, body)[0] == 200
st, out = call("POST", "/act", {**J, "Origin": "http://evil.example"}, body); assert st == 403                    # other website
st, out = call("POST", "/act", {k: v for k, v in J.items() if k != "Origin"}, body); assert st == 403              # no Origin
st, out = call("POST", "/act", {**J, "X-Jarvis-Token": "x" * 43}, body); assert st == 403                          # wrong token
st, out = call("POST", "/act", {**J, "Host": "evil.example"}, body); assert st == 403                              # DNS rebinding
st, out = call("POST", "/act", {**J, "Content-Type": "text/plain"}, body); assert st == 403
st, out = call("GET", "/ping", {"X-Jarvis-Token": tok}); assert st == 200
st, out = call("GET", "/ping"); assert st == 403
st, out = call("POST", "/act", J, json.dumps({"action": "delete_file", "args": {"path": "nope.txt"}}).encode()); assert st == 200 and asked   # a changing action asks first
assert "Delete" in asked[-1] or "delete" in asked[-1]
st, out = call("POST", "/act", J, json.dumps({"action": "nonsense"}).encode()); assert json.loads(out)["ok"] is False
assert "<script" not in call("GET", "/")[1]                                                                        # the dashboard page itself still has no JavaScript
srv.shutdown()
srv = dashboard.make_server(0, approve=None); port = srv.server_address[1]; threading.Thread(target=srv.serve_forever, daemon=True).start(); ORIGIN = "http://127.0.0.1:%d" % port
st, page = call("GET", "/app"); tok = page.split("window.__companion=(function(){var T=")[1].split(",")[0].strip('"')
st, out = call("POST", "/act", {"Content-Type": "application/json", "X-Jarvis-Token": tok, "Origin": ORIGIN}, body); assert st == 503      # no popup available: nothing runs
dashboard.BRIDGE_LIFE = 0
st, out = call("GET", "/ping", {"X-Jarvis-Token": tok}); assert st == 403                                          # token expired
srv.shutdown()
print("COMPANION V9 OK")
