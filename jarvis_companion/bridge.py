"""Actions for the laptop app's panels: one read-only status, an instant kill (never waits for a popup), and the hardware switches (ask first)."""
import json
from . import core
SWITCHES = {"camera": "camera_enabled", "mic": "mic_enabled", "screen": "screen_enabled", "input": "input_enabled"}
def _log(n=40):
    try: lines = core.LOG.read_text(encoding="utf-8").splitlines()[-300:]
    except FileNotFoundError: return []
    out = []
    for l in reversed(lines):
        try: o = json.loads(l)
        except ValueError: continue
        out.append({"t": str(o.get("t", ""))[:19], "kind": str(o.get("kind", ""))[:30], "detail": str(o.get("detail", ""))[:120], "result": str(o.get("result", ""))[:40]})
        if len(out) >= n: break
    return out
def do_status(_g):
    c = core.cfg()
    return {"level": core.seclevel(), "levels": core.SEC, "killed": bool(c.get("killed")),
            "switches": {k: bool(c.get(v)) for k, v in SWITCHES.items()}, "log": _log(),
            "ai_provider": c.get("ai_provider") or None}      # never the keys: ai_models reports only saved yes/no
def do_kill(_g): core.kill(); return "everything off"
def do_switch(g):
    n = str(g.get("name", "")); on = bool(g.get("on"))
    if n not in SWITCHES: raise ValueError("unknown switch")
    c = core.cfg()
    if on and c.get("killed"): raise PermissionError("the kill switch is on; clear it first in the companion window")
    c[SWITCHES[n]] = on; core.save_cfg(c); return n + (" on" if on else " off")
core.register("companion_status", 0, do_status)
core.register("companion_kill", 0, do_kill)
core.register("set_switch", 2, do_switch)
