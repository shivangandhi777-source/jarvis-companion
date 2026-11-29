import os, tempfile, json, pathlib
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core
yes = lambda t, k: True; no = lambda t, k: False
P = core.perform
assert P("status", {}, no)["ok"]                                   # read-only needs no approval
assert not P("write_file", {"path": "a.txt", "text": "hi"}, no)["ok"]  # denied
assert not (core.WORK / "a.txt").exists()
assert P("write_file", {"path": "a.txt", "text": "hi"}, yes)["ok"]
assert P("write_file", {"path": "a.txt", "text": "v2"}, yes)["ok"] and (core.WORK / "a.txt.bak").read_text() == "hi"
assert P("read_file", {"path": "a.txt"}, no)["result"] == "v2"
for bad in ["../x", "/etc/passwd", "..\\..\\x", "a/../../x"]:
    assert not P("read_file", {"path": bad}, yes)["ok"], bad
(core.WORK / "link").symlink_to("/etc")
assert not P("read_file", {"path": "link/hostname"}, yes)["ok"]     # symlink escape
assert P("delete_file", {"path": "a.txt"}, yes)["ok"] and not (core.WORK / "a.txt").exists() and list((core.WORK / ".trash").iterdir())
assert not P("run_command", {"cmd": ["rm", "-rf", "/"]}, yes)["ok"]  # allowlist
assert not P("run_command", {"cmd": "whoami; rm x"}, yes)["ok"]      # not a list
assert P("run_command", {"cmd": ["hostname"]}, no)["error"] == "denied by user"
assert not P("camera_snapshot", {}, yes)["ok"] and "switched off" in P("camera_snapshot", {}, yes)["error"]
assert not P("bogus", {}, yes)["ok"]
assert not core.set_switch("camera_enabled", True, no) and not core.cfg()["camera_enabled"]
assert core.set_switch("camera_enabled", True, yes) and core.cfg()["camera_enabled"]
assert core.set_switch("mic_enabled", True, yes)
core.kill(); c = core.cfg(); assert not c["camera_enabled"] and not c["mic_enabled"] and c["killed"]
try: core.set_switch("mic_enabled", True, yes); assert 0
except PermissionError: pass
assert core.unkill(yes) and not core.cfg()["camera_enabled"]       # stays off after clearing
assert not P("open_app", {"name": "powershell"}, yes)["ok"]
lines = [json.loads(l) for l in core.LOG.read_text().splitlines()]
assert len(lines) > 15 and all({"t", "kind", "result"} <= set(l) for l in lines)
print("COMPANION TESTS OK", len(lines), "log lines")
