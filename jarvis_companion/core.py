"""JARVIS laptop companion core. Standard library only. Local only: no network, no accounts, no payments."""
import json, os, time, subprocess, hashlib, secrets, threading, pathlib, sys
HOME = pathlib.Path(os.environ.get("JARVIS_HOME", pathlib.Path.home() / "JarvisCompanion"))
WORK = HOME / "workspace"           # the only folder file actions may touch
LOG = HOME / "actions.log"
CFG = HOME / "config.json"
MAX_OUT = 20000
# Permission levels. 0 read only, 1 local reversible, 2 local change, 3 shell or anything external.
LEVELS = {"status": 0, "list_files": 0, "read_file": 0, "write_file": 2, "delete_file": 2,
          "open_app": 1, "run_command": 3, "system_info": 0, "large_files": 0, "processes": 0, "set_security_level": 2, "camera_snapshot": 2, "mic_listen": 2}
# Apps the open_app action may start (name -> command). Extend in config.json under "apps".
APPS = {"notepad": ["notepad.exe"], "calculator": ["calc.exe"], "browser": ["cmd", "/c", "start", "", "https://www.google.com"]}
DEFAULT_CFG = {"always_on": True, "camera_enabled": False, "mic_enabled": False, "screen_enabled": False, "input_enabled": False, "killed": False, "security_level": "B",
               "shell_allowlist": ["dir", "ipconfig", "whoami", "hostname", "systeminfo"], "apps": {}}
_lock = threading.Lock()

def _ensure():
    WORK.mkdir(parents=True, exist_ok=True)
    if not CFG.exists():
        CFG.write_text(json.dumps(DEFAULT_CFG, indent=2))
def cfg():
    _ensure()
    try:
        c = json.loads(CFG.read_text())
    except Exception:
        c = {}
    return {**DEFAULT_CFG, **c}
def save_cfg(c):
    _ensure(); CFG.write_text(json.dumps(c, indent=2))
def log(kind, detail, result):
    _ensure()
    with _lock, LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"t": time.strftime("%Y-%m-%d %H:%M:%S"), "kind": kind, "detail": str(detail)[:300], "result": str(result)[:200]}) + "\n")
import re as _re
_RESERVED = _re.compile(r"^(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?$", _re.I)
def check_name(raw):
    """Windows name tricks, refused before any path is resolved: stream names (file.txt:x), trailing dots or spaces (config.json.),
    8.3 short names (PROGRA~1), device names (nul, con), and \\\\?\\ or \\\\.\\ prefixes. A drive letter such as C: is allowed only as the first part.
    Applied on every system so behaviour is the same and testable. Not run on real Windows."""
    s = str(raw)
    if "\x00" in s: raise PermissionError("bad path")
    if s.startswith("\\\\") or s.startswith("//"): raise PermissionError("network, device and \\\\?\\ paths are not allowed")
    parts = [p for p in _re.split(r"[\\/]+", s) if p != ""]
    for i, p in enumerate(parts):
        if i == 0 and _re.fullmatch(r"[A-Za-z]:", p): continue
        if p in (".", ".."): continue
        if ":" in p: raise PermissionError("names with ':' are not allowed (hidden streams)")
        if p.endswith(".") or p.endswith(" "): raise PermissionError("names cannot end with a dot or space")
        if _re.search(r"~\d", p): raise PermissionError("short (8.3) names like PROGRA~1 are not allowed; use the full name")
        if _RESERVED.match(p): raise PermissionError("device names like nul or con are not allowed")
    return s
def safe_path(rel):
    """Resolve rel inside WORK. Rejects traversal, absolute paths, symlink escapes and Windows name tricks."""
    _ensure(); check_name(rel)
    p = (WORK / str(rel)).resolve()
    root = WORK.resolve()
    if p != root and root not in p.parents:
        raise PermissionError("path outside the workspace folder")
    return p
def set_switch(name, on, approve=None):
    """Camera and mic are off by default and only turn on after an explicit approval."""
    c = cfg()
    if name not in ("camera_enabled", "mic_enabled", "screen_enabled", "input_enabled"):
        raise ValueError("unknown switch")
    if on:
        if c["killed"]:
            raise PermissionError("kill switch is on; clear it first")
        if not approve or not approve("Turn on " + name.replace("_enabled", "") + " access? It stays on until you turn it off.", name):
            log("switch", name, "denied"); return False
    c[name] = bool(on); save_cfg(c); log("switch", name, "on" if on else "off"); return True
def kill():
    c = cfg(); c.update(camera_enabled=False, mic_enabled=False, screen_enabled=False, input_enabled=False, killed=True); save_cfg(c); log("kill", "camera+mic", "off")
def unkill(approve=None):
    if approve and approve("Clear the kill switch? Camera and mic stay off until you enable them.", "unkill"):
        c = cfg(); c["killed"] = False; save_cfg(c); log("unkill", "", "ok"); return True
    return False

SEC = {"A": "Basic", "B": "Advanced", "C": "Strict", "D": "Maximum"}
def seclevel():
    v = cfg().get("security_level", "B")
    return v if v in SEC else "B"
def needs_approval(action, lvl):
    """A: local reversible (level 1) runs at once and is logged. B: every level 1+ asks (default).
    C: reading files asks too. D: also asks for status-type reads of files; shell and camera/mic are off."""
    s = seclevel()
    if s == "A" and lvl == 1: return False
    if s in ("C", "D") and action in ("read_file", "fs_read"): return True
    return lvl >= 1
def perform(action, args, approve):
    """The single entry point. approve(text, key) -> bool shows a popup. Every call is logged."""
    args = args if isinstance(args, dict) else {}
    if action not in LEVELS:
        log(action, args, "unknown"); return {"ok": False, "error": "unknown action"}
    lvl = LEVELS[action]
    try:
        if action in ("camera_snapshot", "mic_listen"):
            c = cfg(); key = "camera_enabled" if action == "camera_snapshot" else "mic_enabled"
            if c["killed"] or not c[key]:
                raise PermissionError("switched off")
        if seclevel() == "D" and action in ("run_command", "camera_snapshot", "mic_listen", "ai_ask", "skill_run", "agent_run", "agent_suggest", "screenshot", "type_text", "press_key", "mouse_move_click"):
            raise PermissionError("turned off by the Maximum security level")
        desc = describe(action, args)
        if needs_approval(action, lvl) and not approve(desc, action):
            log(action, desc, "denied"); return {"ok": False, "error": "denied by user"}
        out = DISPATCH[action](args)
        log(action, desc, "ok"); return {"ok": True, "result": out}
    except Exception as e:
        # never log raw args: feature text (memory, skill prompts) must not reach the log
        try: d = describe(action, args)
        except Exception: d = action
        log(action, d, "error " + type(e).__name__); return {"ok": False, "error": str(e)[:200]}
def _host():
    try:
        from . import ai
        p = ai.provider(); return ai.PROVS[p]["host"] if p else "(no provider chosen)"
    except Exception: return "(unknown)"
def describe(a, g):
    if a == "set_security_level": return "Change security level to " + str(g.get("level", ""))[:1]
    if a == "set_switch": return "Switch %s %s" % (str(g.get("name", ""))[:10], "ON" if g.get("on") else "off")
    if a == "large_files": return "Scan for large files"
    if a == "run_command": return "Run command: " + " ".join(map(str, g.get("cmd", [])))[:200]
    if a in ("write_file", "delete_file", "read_file"): return a.replace("_", " ") + ": " + str(g.get("path", ""))[:100]
    if a == "open_app": return "Open app: " + str(g.get("name", ""))[:40]
    # memory and skills: never put the user's text into the popup or the log, only which item
    if a == "ai_ask": return "Ask the AI (your text is sent to " + _host() + ")"
    if a in ("fs_write", "fs_delete", "fs_read", "fs_restore", "folder_allow", "folder_revoke"): return a.replace("_", " ") + ": " + str(g.get("path") or g.get("id") or "")[:120]
    if a == "backup_now": return "Encrypt memory, skills, agents and logs and send them to the backup laptop at " + str(g.get("host", ""))[:60]
    if a == "backup_restore": return "Restore from backup " + str(g.get("name", ""))[:60] + " (current files are moved to recovery first)"
    if a == "screenshot": return "Take a screenshot of your screen (saved in the workspace folder, not sent anywhere)"
    if a == "type_text": return "Type %d characters on your keyboard into whatever window is active" % len(str(g.get("text", "")))
    if a == "press_key": return "Press key: " + str(g.get("key", ""))[:12]
    if a == "mouse_move_click": return "Move the mouse to %s,%s and click %s time(s)" % (str(g.get("x"))[:6], str(g.get("y"))[:6], str(g.get("clicks", 0))[:2])
    if a == "agent_run": return "Run the Head Manager with specialists: up to 9 AI calls, your task text is sent to " + _host()
    if a == "agent_suggest": return "Ask the Head Manager to suggest a new specialist (1 AI call to " + _host() + ")"
    if a in ("agent_add", "agent_edit", "agent_toggle", "agent_delete", "agent_approve", "agent_reject"): return a.replace("_", " ") + ": " + str(g.get("name") or g.get("id") or "")[:40]
    if a == "skill_run": return "Run skill id " + str(g.get("id", ""))[:20] + " with AI (your text is sent to " + _host() + ")"
    if a in ("ai_set_key", "ai_clear_key", "ai_use"): return a.replace("_", " ") + ": " + str(g.get("provider", ""))[:20]
    if a == "memory_add": return "Add a memory (category " + str(g.get("category", "general"))[:12] + ")"
    if a in ("memory_edit", "memory_delete"): return a.replace("_", " ") + ": id " + str(g.get("id", ""))[:20]
    if a in ("skill_add", "skill_import"): return a.replace("_", " ") + ": " + str(g.get("name", "(from file)"))[:40]
    if a in ("skill_toggle", "skill_delete"): return a.replace("_", " ") + ": id " + str(g.get("id", ""))[:20]
    return a.replace("_", " ")

def do_status(_): c = cfg(); return {"always_on": c["always_on"], "camera": c["camera_enabled"], "mic": c["mic_enabled"], "killed": c["killed"], "time": time.ctime()}
def do_list(g): return sorted(x.name for x in safe_path(g.get("path", ".")).iterdir())[:200]
def do_read(g):
    p = safe_path(g["path"])
    if p.stat().st_size > 1_000_000: raise ValueError("file too large")
    return p.read_text(encoding="utf-8", errors="replace")[:MAX_OUT]
def do_write(g):
    p = safe_path(g["path"]); t = str(g.get("text", ""))
    if len(t) > 200000: raise ValueError("text too large")
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.exists(): p.replace(p.with_suffix(p.suffix + ".bak"))   # one level of undo
    p.write_text(t, encoding="utf-8"); return "written"
def do_delete(g):
    p = safe_path(g["path"])
    if p.is_dir(): raise ValueError("folders cannot be deleted")
    trash = safe_path(".trash"); trash.mkdir(exist_ok=True)       # moved, not erased
    p.replace(trash / (str(int(time.time())) + "-" + p.name)); return "moved to .trash"
def do_open(g):
    apps = {**APPS, **{k: v for k, v in cfg()["apps"].items() if isinstance(v, list)}}
    n = str(g.get("name", "")).lower()
    if n not in apps: raise ValueError("app not in allowlist")
    subprocess.Popen(apps[n], cwd=str(WORK)); return "started"
def do_cmd(g):
    cmd = g.get("cmd")
    if not isinstance(cmd, list) or not cmd or not all(isinstance(x, str) for x in cmd): raise ValueError("cmd must be a list of strings")
    if cmd[0].lower() not in [x.lower() for x in cfg()["shell_allowlist"]]: raise PermissionError("command not in allowlist")
    r = subprocess.run(cmd, cwd=str(WORK), capture_output=True, text=True, timeout=20, shell=False)  # never shell=True
    return (r.stdout + r.stderr)[:MAX_OUT]
def do_camera(g):
    try: import cv2
    except ImportError: raise RuntimeError("camera support needs: pip install opencv-python")
    cap = cv2.VideoCapture(0); ok, fr = cap.read(); cap.release()
    if not ok: raise RuntimeError("no camera frame")
    p = safe_path("snapshot-" + time.strftime("%H%M%S") + ".jpg"); cv2.imwrite(str(p), fr); return p.name
def do_mic(g): raise RuntimeError("mic wake-word listening is not in v1 (needs sounddevice and the wake-word model)")
def do_setlevel(g):
    n = str(g.get("level", "")).upper()[:1]
    if n not in SEC: raise ValueError("level must be A, B, C or D")
    c = cfg(); c["security_level"] = n; save_cfg(c); return n
def do_sysinfo(_):
    import shutil, platform
    d = shutil.disk_usage(str(HOME)); o = {"os": platform.platform(), "disk_free_gb": round(d.free / 1e9, 1), "disk_total_gb": round(d.total / 1e9, 1), "cpus": os.cpu_count()}
    if sys.platform.startswith("win"):
        import ctypes
        class M(ctypes.Structure): _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong), ("tp", ctypes.c_ulonglong), ("ap", ctypes.c_ulonglong), ("tpf", ctypes.c_ulonglong), ("apf", ctypes.c_ulonglong), ("tv", ctypes.c_ulonglong), ("av", ctypes.c_ulonglong), ("ae", ctypes.c_ulonglong)]
        m = M(); m.l = ctypes.sizeof(M); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
        o["ram_used_percent"] = m.load; o["ram_total_gb"] = round(m.tp / 1e9, 1)
    return o
def do_largefiles(g):
    """Read-only. Scans only the workspace, Downloads, Desktop and Documents. Lists, never deletes."""
    roots = [WORK] + [pathlib.Path.home() / n for n in ("Downloads", "Desktop", "Documents")]
    found, n = [], 0
    for r in roots:
        if not r.is_dir(): continue
        for dp, dn, fn in os.walk(r):
            for f in fn:
                n += 1
                if n > 50000: break
                try:
                    q = pathlib.Path(dp) / f
                    if q.is_symlink(): continue
                    sz = q.stat().st_size
                    if sz > 50_000_000: found.append((sz, str(q)))
                except OSError: pass
    found.sort(reverse=True)
    return [{"mb": round(a / 1e6), "path": b} for a, b in found[:20]]
def do_procs(_):
    cmd = ["tasklist", "/fo", "csv", "/nh"] if sys.platform.startswith("win") else ["ps", "-eo", "comm,rss", "--sort=-rss"]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=15, shell=False)
    return r.stdout.splitlines()[:15]
DISPATCH = {"system_info": do_sysinfo, "large_files": do_largefiles, "processes": do_procs, "set_security_level": do_setlevel, "status": do_status, "list_files": do_list, "read_file": do_read, "write_file": do_write, "delete_file": do_delete,
            "open_app": do_open, "run_command": do_cmd, "camera_snapshot": do_camera, "mic_listen": do_mic}

def register(action, level, fn):
    """Feature modules (memory, skills, ...) add their actions here. Same approval and log path for all."""
    LEVELS[action] = level
    DISPATCH[action] = fn

from . import memory as _memory   # registers memory_* actions
from . import skills as _skills   # registers skill_* actions
from . import ai as _ai           # registers ai_* actions and skill_run
from . import agents as _agents   # registers agent_* actions
from . import desktop as _desktop # registers screenshot, battery, input actions
from . import files as _files     # registers fs_* and folder_* actions
from . import backup as _backup   # registers backup_* actions
from . import bridge as _bridge   # registers companion_status, companion_kill, set_switch
