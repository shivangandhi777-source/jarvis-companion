"""File tool (v7): save, change, delete files inside an allowed-folder list. Starts with ONE folder: the JARVIS workspace.
Every change asks first. Delete and overwrite move the old file to a recovery folder; nothing is erased. Restore never overwrites."""
import json, time, shutil, pathlib, os, secrets
from . import core

REC = core.HOME / "recovery"; MANIFEST = REC / "manifest.json"
MAX_FILE = 5_000_000; MAX_READ = 1_000_000
BLOCKED_NAMES = {"windows", "program files", "program files (x86)", "programdata", "system32", "appdata"}

def allowed():
    extra = core.cfg().get("allowed_folders", [])
    out = [core.WORK.resolve()]
    for e in extra if isinstance(extra, list) else []:
        try: out.append(pathlib.Path(str(e)).resolve())
        except Exception: pass
    return out
def _inside(p, root): return p == root or root in p.parents
def resolve(path):
    """Absolute or relative (relative = inside the JARVIS workspace). Must resolve inside an allowed folder; symlinks are followed first."""
    core._ensure(); core.check_name(path)
    raw = pathlib.Path(str(path))
    p = (raw if raw.is_absolute() else core.WORK / raw).resolve()
    if _inside(p, REC.resolve()): raise PermissionError("the recovery folder is managed by JARVIS")
    if not any(_inside(p, r) for r in allowed()): raise PermissionError("path is outside the allowed folders")
    return p

def _man():
    try:
        v = json.loads(MANIFEST.read_text(encoding="utf-8")); return v if isinstance(v, list) else []
    except Exception: return []
def _keep(p, why):
    """Move p into the recovery folder and record where it came from."""
    REC.mkdir(parents=True, exist_ok=True)
    rid = "%d-%s-%s" % (int(time.time() * 1000), secrets.token_hex(3), p.name); dest = REC / rid   # random part: two saves in one millisecond never share an id
    shutil.move(str(p), str(dest))
    m = _man(); m.append({"id": rid, "from": str(p), "why": why, "t": time.strftime("%Y-%m-%d %H:%M:%S")}); MANIFEST.write_text(json.dumps(m[-500:], indent=1), encoding="utf-8")
    return rid

def do_folders(_g): return {"allowed": [str(x) for x in allowed()]}
def do_allow(g):
    core.check_name(g.get("path", ""))
    p = pathlib.Path(str(g.get("path", ""))).expanduser()
    if not p.is_absolute(): raise ValueError("give a full folder path")
    p = p.resolve()
    if not p.is_dir(): raise ValueError("that folder does not exist")
    if p.parent == p or len(p.parts) <= 2 or p == pathlib.Path.home().resolve(): raise ValueError("too broad: choose a specific folder, not a drive root or your whole home folder")
    if any(x.lower() in BLOCKED_NAMES for x in p.parts): raise ValueError("system folders cannot be allowed")
    if _inside(p, core.HOME.resolve()) or _inside(core.HOME.resolve(), p): raise ValueError("JARVIS's own settings folder cannot be allowed (it holds keys)")
    c = core.cfg(); L = [x for x in c.get("allowed_folders", []) if isinstance(x, str)]
    if str(p) not in L: L.append(str(p))
    c["allowed_folders"] = L[:10]; core.save_cfg(c); return {"allowed": [str(x) for x in allowed()]}
def do_revoke(g):
    p = str(pathlib.Path(str(g.get("path", ""))).resolve()); c = core.cfg(); L = [x for x in c.get("allowed_folders", []) if isinstance(x, str)]
    if p not in L: raise ValueError("not in the extra allowed folders (the JARVIS folder is always allowed)")
    L.remove(p); c["allowed_folders"] = L; core.save_cfg(c); return "removed"
def do_ls(g):
    p = resolve(g.get("path", ".")); return sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir())[:200]
def do_read(g):
    p = resolve(g["path"])
    if not p.is_file() or p.stat().st_size > MAX_READ: raise ValueError("not a readable file under 1 MB")
    return p.read_text(encoding="utf-8", errors="replace")[:core.MAX_OUT]
def do_write(g):
    p = resolve(g["path"]); t = str(g.get("text", ""))
    if len(t.encode()) > MAX_FILE: raise ValueError("text too large")
    if p.is_dir(): raise ValueError("that is a folder")
    p.parent.mkdir(parents=True, exist_ok=True)
    kept = None
    if p.exists(): kept = _keep(p, "overwritten")   # old version recoverable, not just one .bak
    p.write_text(t, encoding="utf-8"); return {"written": p.name, "previous_version": kept}
def do_delete(g):
    p = resolve(g["path"])
    if not p.is_file(): raise ValueError("only single files can be deleted")
    return {"moved_to_recovery": _keep(p, "deleted")}
def do_recovery(_g): return _man()[-50:]
def do_restore(g):
    rid = str(g.get("id", "")); e = next((x for x in _man() if x["id"] == rid), None)
    if not e: raise ValueError("no recovery item with that id")
    src = REC / rid
    if not src.exists(): raise ValueError("recovery file is missing")
    dest = pathlib.Path(e["from"]).resolve()
    if not any(_inside(dest, r) for r in allowed()): raise PermissionError("original folder is no longer allowed")
    if dest.exists(): raise ValueError("a file already exists at the original path; restore never overwrites")
    dest.parent.mkdir(parents=True, exist_ok=True); shutil.move(str(src), str(dest))
    MANIFEST.write_text(json.dumps([x for x in _man() if x["id"] != rid], indent=1), encoding="utf-8"); return "restored to " + str(dest)

core.register("folders_list", 0, do_folders); core.register("fs_list", 0, do_ls); core.register("fs_recovery_list", 0, do_recovery)
core.register("fs_read", 0, do_read)
core.register("folder_allow", 2, do_allow); core.register("folder_revoke", 2, do_revoke)
core.register("fs_write", 2, do_write); core.register("fs_delete", 2, do_delete); core.register("fs_restore", 2, do_restore)
