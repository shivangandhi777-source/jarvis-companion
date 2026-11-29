import os, tempfile, json, threading, urllib.request, urllib.error
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, api
yes = lambda t, k: True; no = lambda t, k: False; P = core.perform
assert core.seclevel() == "B"
assert P("system_info", {}, no)["ok"] and P("processes", {}, no)["ok"] and P("large_files", {}, no)["ok"]
(core.WORK / "a.txt").write_text("x")
# B: open_app asks. A: runs without asking but logs.
assert not P("open_app", {"name": "notepad"}, no)["ok"]
assert not P("set_security_level", {"level": "A"}, no)["ok"] and core.seclevel() == "B"   # changing level needs approval
assert P("set_security_level", {"level": "A"}, yes)["ok"] and core.seclevel() == "A"
asked = []
r = P("open_app", {"name": "nope"}, lambda t, k: asked.append(t) or True); assert not asked and not r["ok"]   # A: no popup, still allowlisted
assert not P("write_file", {"path": "w.txt", "text": "x"}, no)["ok"]           # A still asks for level 2
assert not P("set_security_level", {"level": "Z"}, yes)["ok"]
# C: reads ask
P("set_security_level", {"level": "C"}, yes)
assert not P("read_file", {"path": "a.txt"}, no)["ok"] and P("read_file", {"path": "a.txt"}, yes)["ok"]
# D: shell and camera blocked even when approved
P("set_security_level", {"level": "D"}, yes)
assert "Maximum" in P("run_command", {"cmd": ["hostname"]}, yes)["error"]
core.set_switch("camera_enabled", True, yes); assert "Maximum" in P("camera_snapshot", {}, yes)["error"]
c = core.cfg(); c["security_level"] = "hack"; core.save_cfg(c); assert core.seclevel() == "B"
P("set_security_level", {"level": "D"}, yes)
approved = []
srv = api.make_server(lambda t, k: approved.append(t) or True); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
tok = api.token()
def call(body, headers=None, path="/act", raw=None):
    h = {"Authorization": "Bearer " + tok, "Content-Type": "application/json"}; h.update(headers or {})
    rq = urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), data=raw if raw is not None else json.dumps(body).encode(), headers=h)
    try: return urllib.request.urlopen(rq).status, json.loads(urllib.request.urlopen(rq).read()) if False else None
    except urllib.error.HTTPError as e: return e.code, None
def post(body, headers=None):
    h = {"Authorization": "Bearer " + tok}; h.update(headers or {})
    rq = urllib.request.Request("http://127.0.0.1:%d/act" % port, data=json.dumps(body).encode(), headers=h)
    try:
        r = urllib.request.urlopen(rq); return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e: return e.code, None
assert post({"action": "status"})[1]["ok"]
assert post({"action": "status"}, {"Authorization": "Bearer wrong"})[0] == 401
assert post({"action": "status"}, {"Origin": "https://evil.example"})[0] == 403
assert post({"action": "status"}, {"Host": "evil.example"})[0] == 403
code, r = post({"action": "write_file", "args": {"path": "p.txt", "text": "hi"}}); assert r["ok"] and approved   # approval callback was used
assert post({"action": "run_command", "args": {"cmd": ["hostname"]}})[1]["ok"] is False                       # level D still blocks
rq = urllib.request.Request("http://127.0.0.1:%d/act" % port, data=b"x" * 200000, headers={"Authorization": "Bearer " + tok})
try: urllib.request.urlopen(rq); assert 0
except urllib.error.HTTPError as e: assert e.code == 413
assert srv.server_address[0] == "127.0.0.1"
srv.shutdown(); print("COMPANION V2 OK")
