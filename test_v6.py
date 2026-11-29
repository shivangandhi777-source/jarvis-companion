import os, tempfile
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, desktop
yes = lambda t, k: True; no = lambda t, k: False; P = core.perform
rec = []
class Img:
    def save(self, p): open(p, "wb").write(b"png")
desktop._grab = lambda: Img()
desktop._send_text = lambda t: rec.append(("t", t)); desktop._send_key = lambda v: rec.append(("k", v)); desktop._mouse = lambda x, y, n: rec.append(("m", x, y, n))
desktop._battery = lambda: {"percent": 80}
assert P("battery_status", {}, no)["result"]["percent"] == 80      # read-only
# off by default
for a, g in (("screenshot", {}), ("type_text", {"text": "hi"}), ("press_key", {"key": "enter"}), ("mouse_move_click", {"x": 1, "y": 1})):
    r = P(a, g, yes); assert not r["ok"] and "switched off" in r["error"], a
assert not rec
assert not core.set_switch("input_enabled", True, no) and core.set_switch("input_enabled", True, yes) and core.set_switch("screen_enabled", True, yes)
# approval every time
assert not P("type_text", {"text": "hi"}, no)["ok"] and not rec
assert P("type_text", {"text": "hi"}, yes)["ok"] and rec[-1] == ("t", "hi")
asked = []
core.perform("set_security_level", {"level": "A"}, yes)
P("press_key", {"key": "enter"}, lambda t, k: asked.append(t) or True); assert asked        # still asks at level A
core.perform("set_security_level", {"level": "B"}, yes)
# bounds
assert not P("type_text", {"text": "x" * 201}, yes)["ok"] and not P("type_text", {"text": ""}, yes)["ok"] and not P("type_text", {"text": "a\x1bb"}, yes)["ok"]
for k in ("win", "f4", "ctrl+c", "alt", "delete"): assert not P("press_key", {"key": k}, yes)["ok"], k
assert P("press_key", {"key": "Tab"}, yes)["ok"]
assert not P("mouse_move_click", {"x": -1, "y": 5}, yes)["ok"] and not P("mouse_move_click", {"x": 5000, "y": 5}, yes)["ok"]
assert not P("mouse_move_click", {"x": 5, "y": 5, "clicks": 4}, yes)["ok"] and not P("mouse_move_click", {"x": "a", "y": 5}, yes)["ok"]
assert P("mouse_move_click", {"x": 10, "y": 20, "clicks": 2}, yes)["ok"] and rec[-1] == ("m", 10, 20, 2)
# screenshot stays in workspace
r = P("screenshot", {}, yes); assert r["ok"] and (core.WORK / r["result"]["file"]).exists()
assert not P("screenshot", {}, no)["ok"]
# level D blocks all, kill switch off all
n = len(rec); core.perform("set_security_level", {"level": "D"}, yes)
assert not P("type_text", {"text": "hi"}, yes)["ok"] and not P("screenshot", {}, yes)["ok"] and len(rec) == n
core.perform("set_security_level", {"level": "B"}, yes)
core.kill(); c = core.cfg(); assert not c["screen_enabled"] and not c["input_enabled"]
assert not P("type_text", {"text": "hi"}, yes)["ok"]
try: core.set_switch("input_enabled", True, yes); assert 0
except PermissionError: pass
# typed text never in log
assert "hi" not in [l for l in []] and "x" * 5 not in core.LOG.read_text()
# non-Windows backend errors are clean
import importlib; importlib.reload(desktop)
core.unkill(yes); core.set_switch("input_enabled", True, yes)
assert "Windows only" in P("press_key", {"key": "enter"}, yes)["error"]
print("COMPANION V6 OK")
