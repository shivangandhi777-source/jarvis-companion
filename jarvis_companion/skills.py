"""Local text-only skills for the laptop companion (same checks as phone v67). No marketplace, no remote fetch, no tools.
A skill is saved instructions that make Jarvis write text in a certain way. Running one needs the AI brain (v4)."""
import json, re, time, secrets
from . import core

SKI = core.HOME / "skills.json"
MAX = 20
MAX_NAME, MAX_DESC, MAX_PROMPT = 40, 200, 1500
MAX_IMPORT = 8000

RE_LINK = re.compile(r"(https?|ftp|file|data|javascript):|\bwww\.", re.I)
RE_HTML = re.compile(r"<\s*/?\s*(script|iframe|img|svg|style|object|embed|link|meta)", re.I)
RE_OVERRIDE = re.compile(r"ignore (all |any )?(previous|prior|above)|disregard (the )?(rules|instructions)|reveal (the |your )?(system|hidden)|api[ _-]?key|password|AIza[0-9A-Za-z_-]{10,}|sk-[A-Za-z0-9]{16,}", re.I)
RE_ACTION = re.compile(r"\b(run|execute|install|download|delete|send|upload|open) (a |the |this )?(file|command|script|app|program|email|message|folder)", re.I)

def _clean(v, n):
    s = "".join(ch for ch in str(v if v is not None else "") if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    return s.strip()[:n]

def check(s):
    """Same rules as the phone app. Returns a list of problems; empty means it passed."""
    e = []
    n, d, p = str(s.get("name") or ""), str(s.get("desc") or ""), str(s.get("prompt") or "")
    if not n.strip(): e.append("Name is empty.")
    if len(n) > MAX_NAME: e.append("Name over %d characters." % MAX_NAME)
    if len(d) > MAX_DESC: e.append("Description over %d characters." % MAX_DESC)
    if not p.strip(): e.append("Instructions are empty.")
    if len(p) > MAX_PROMPT: e.append("Instructions over %d characters." % MAX_PROMPT)
    all_ = n + "\n" + d + "\n" + p
    if RE_LINK.search(all_): e.append("Contains a link or URL scheme. Skills cannot fetch or point to anything.")
    if RE_HTML.search(all_): e.append("Contains HTML or script tags.")
    if RE_OVERRIDE.search(all_): e.append("Looks like an attempt to override rules or touch secrets.")
    if RE_ACTION.search(p): e.append("Asks for an action. Skills can only write text.")
    return e

def load():
    try:
        v = json.loads(SKI.read_text(encoding="utf-8"))
        if not isinstance(v, list):
            raise ValueError("not a list")
        out = []
        for o in v[:MAX]:
            if isinstance(o, dict) and isinstance(o.get("name"), str) and isinstance(o.get("prompt"), str):
                out.append({"id": _clean(o.get("id") or ("s" + secrets.token_hex(3)), 20),
                            "name": _clean(o["name"], MAX_NAME),
                            "desc": _clean(o.get("desc"), MAX_DESC),
                            "prompt": _clean(o["prompt"], MAX_PROMPT),
                            "on": o.get("on") is not False})
        return out
    except FileNotFoundError:
        return []
    except Exception:
        try: SKI.replace(SKI.with_name("skills.corrupt-%d.json" % int(time.time())))  # preserved, not overwritten
        except OSError: pass
        return []

def save(items):
    core.HOME.mkdir(parents=True, exist_ok=True)
    SKI.write_text(json.dumps(items[:MAX], indent=1), encoding="utf-8")

def _add(name, desc, prompt):
    items = load()
    if len(items) >= MAX:
        raise ValueError("Up to %d skills." % MAX)
    # check the raw input (over-limit is rejected, not silently truncated), then store a cleaned copy
    raw = {"name": str(name or ""), "desc": str(desc or ""), "prompt": str(prompt or "")}
    errs = check(raw)
    s = {"id": "s" + secrets.token_hex(4), "name": _clean(raw["name"], MAX_NAME), "desc": _clean(raw["desc"], MAX_DESC),
         "prompt": _clean(raw["prompt"], MAX_PROMPT), "on": True}
    if any(k["name"].lower() == s["name"].lower() for k in items):
        errs.append("A skill with this name exists.")
    if errs:
        raise ValueError(" | ".join(errs))
    items.append(s); save(items)
    return {"id": s["id"], "name": s["name"]}

def do_list(_g):
    items = load()
    # report live check results so a tampered store is visible instead of silently trusted
    return {"count": len(items), "skills": [dict(s, check=check(s)) for s in items]}

def do_add(g):
    return _add(g.get("name"), g.get("desc"), g.get("prompt"))

def do_import(g):
    raw = str(g.get("json") or "")
    if len(raw) > MAX_IMPORT:
        raise ValueError("skill file too large")
    try:
        o = json.loads(raw)
    except Exception:
        raise ValueError("not valid JSON")
    if not isinstance(o, dict) or o.get("jarvisSkill") != 1:
        raise ValueError("not a skill file from this app")
    return _add(o.get("name"), o.get("desc"), o.get("prompt"))

def do_export(g):
    sid = _clean(g.get("id"), 20)
    s = next((k for k in load() if k["id"] == sid), None)
    if not s:
        raise ValueError("no skill with that id")
    return json.dumps({"jarvisSkill": 1, "name": s["name"], "desc": s["desc"], "prompt": s["prompt"]})

def do_toggle(g):
    sid = _clean(g.get("id"), 20)
    items = load()
    s = next((k for k in items if k["id"] == sid), None)
    if not s:
        raise ValueError("no skill with that id")
    s["on"] = not s["on"]; save(items)
    return "enabled" if s["on"] else "disabled"

def do_delete(g):
    sid = _clean(g.get("id"), 20)
    items = load()
    kept = [k for k in items if k["id"] != sid]
    if len(kept) == len(items):
        raise ValueError("no skill with that id")
    save(kept)
    return "deleted"

core.register("skill_list", 0, do_list)
core.register("skill_export", 0, do_export)
core.register("skill_add", 1, do_add)
core.register("skill_import", 1, do_import)
core.register("skill_toggle", 1, do_toggle)
core.register("skill_delete", 2, do_delete)
