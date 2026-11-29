"""Structured memory for the laptop companion (same shape as phone v62). Local JSON store, plain text, no AI involved."""
import json, time, secrets
from . import core

MEM = core.HOME / "memory.json"
CATS = ("general", "preference", "person", "project", "routine")
MAX_ITEMS = 60
MAX_TEXT = 300

def _clean(v, n):
    s = "".join(ch for ch in str(v if v is not None else "") if ch == "\n" or ch == "\t" or ord(ch) >= 32)
    return s.strip()[:n]

def load():
    try:
        v = json.loads(MEM.read_text(encoding="utf-8"))
        if not isinstance(v, list):
            raise ValueError("not a list")
        out = []
        for o in v[:MAX_ITEMS]:
            if isinstance(o, dict) and isinstance(o.get("text"), str):
                out.append({"id": _clean(o.get("id") or secrets.token_hex(4), 20),
                            "category": o.get("category") if o.get("category") in CATS else "general",
                            "text": _clean(o["text"], MAX_TEXT)})
        return out
    except FileNotFoundError:
        return []
    except Exception:
        try: MEM.replace(MEM.with_name("memory.corrupt-%d.json" % int(time.time())))  # preserved, not overwritten
        except OSError: pass
        return []

def save(items):
    core.HOME.mkdir(parents=True, exist_ok=True)
    MEM.write_text(json.dumps(items[:MAX_ITEMS], indent=1), encoding="utf-8")

def do_list(g):
    cat = g.get("category")
    items = load()
    if cat in CATS:
        items = [m for m in items if m["category"] == cat]
    return {"count": len(items), "items": items}

def do_search(g):
    q = _clean(g.get("query"), 100).lower()
    if not q:
        raise ValueError("query is empty")
    hits = [m for m in load() if q in m["text"].lower()]
    return {"count": len(hits), "items": hits[:20]}

def do_add(g):
    text = _clean(g.get("text"), MAX_TEXT)
    cat = g.get("category") if g.get("category") in CATS else "general"
    if not text:
        raise ValueError("text is empty")
    items = load()
    if len(items) >= MAX_ITEMS:
        raise ValueError("memory is full (%d items)" % MAX_ITEMS)
    m = {"id": "m" + secrets.token_hex(4), "category": cat, "text": text}
    items.append(m); save(items)
    return {"id": m["id"], "category": cat}

def do_edit(g):
    mid = _clean(g.get("id"), 20)
    items = load()
    m = next((x for x in items if x["id"] == mid), None)
    if not m:
        raise ValueError("no memory with that id")
    if "text" in g:
        t = _clean(g.get("text"), MAX_TEXT)
        if not t:
            raise ValueError("text is empty")
        m["text"] = t
    if g.get("category") in CATS:
        m["category"] = g["category"]
    save(items)
    return "updated"

def do_delete(g):
    mid = _clean(g.get("id"), 20)
    items = load()
    kept = [x for x in items if x["id"] != mid]
    if len(kept) == len(items):
        raise ValueError("no memory with that id")
    save(kept)
    return "deleted"

core.register("memory_list", 0, do_list)
core.register("memory_search", 0, do_search)
core.register("memory_add", 1, do_add)
core.register("memory_edit", 1, do_edit)
core.register("memory_delete", 2, do_delete)
