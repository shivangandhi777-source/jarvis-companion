"""P3 laptop items: screenshot, battery, bounded keyboard/mouse. Windows only at runtime (ctypes, optional Pillow).
Screenshot and input are OFF by default (own switches, approval to turn on), ask every time, blocked at level D, cleared by KILL.
Backends are small functions so tests can replace them; the Windows paths are NOT run on real Windows yet."""
import sys, time
from . import core

KEYS = {"enter": 0x0D, "tab": 0x09, "esc": 0x1B, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "backspace": 0x08, "space": 0x20,
        "pageup": 0x21, "pagedown": 0x22, "home": 0x24, "end": 0x23}  # no Win key, no Alt/Ctrl combos, no function keys
MAX_TYPE, MAX_CLICKS = 200, 3
WIN = sys.platform.startswith("win")

_dpi_done = [False]
def dpi_aware():
    """Make screen and mouse coordinates real pixels at 125%/150% display scaling. Windows only, once per run. Not run on real Windows yet."""
    if _dpi_done[0] or not WIN: return False
    _dpi_done[0] = True
    import ctypes
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2); return True
    except Exception:
        try: ctypes.windll.user32.SetProcessDPIAware(); return True
        except Exception: return False

def _need(sw):
    c = core.cfg()
    if c["killed"] or not c.get(sw): raise PermissionError("switched off")

# ---- backends (replaced in tests)
def _grab():
    try: from PIL import ImageGrab
    except ImportError: raise RuntimeError("screenshots need: pip install pillow")
    return ImageGrab.grab()
def _battery():
    if not WIN: raise RuntimeError("battery status is Windows only")
    import ctypes
    class S(ctypes.Structure): _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte), ("saver", ctypes.c_ubyte), ("life", ctypes.c_ulong), ("full", ctypes.c_ulong)]
    s = S()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(s)): raise RuntimeError("could not read battery")
    return {"percent": None if s.pct == 255 else s.pct, "plugged_in": {0: False, 1: True}.get(s.ac), "battery_saver": bool(s.saver), "minutes_left": None if s.life == 0xFFFFFFFF else s.life // 60}
def _send_text(t):
    if not WIN: raise RuntimeError("keyboard control is Windows only")
    import ctypes
    for ch in t:
        for up in (0, 2):  # KEYEVENTF_UNICODE = 4
            ctypes.windll.user32.keybd_event(0, ord(ch), 4 | up, 0)
def _send_key(vk):
    if not WIN: raise RuntimeError("keyboard control is Windows only")
    import ctypes
    ctypes.windll.user32.keybd_event(vk, 0, 0, 0); ctypes.windll.user32.keybd_event(vk, 0, 2, 0)
def _mouse(x, y, clicks):
    if not WIN: raise RuntimeError("mouse control is Windows only")
    import ctypes
    dpi_aware()
    u = ctypes.windll.user32; u.SetCursorPos(int(x), int(y))
    for _ in range(clicks): u.mouse_event(2, 0, 0, 0, 0); u.mouse_event(4, 0, 0, 0, 0)
def _screen_size():
    if not WIN: return (1920, 1080)
    import ctypes; dpi_aware(); u = ctypes.windll.user32; return (u.GetSystemMetrics(0), u.GetSystemMetrics(1))

# ---- actions
def do_battery(_g): return _battery()
def do_screenshot(_g):
    _need("screen_enabled")
    im = _grab(); p = core.safe_path("screenshot-" + time.strftime("%H%M%S") + ".png"); im.save(str(p))  # saved in the workspace only, never sent anywhere
    return {"file": p.name, "note": "Saved in the workspace folder. Not uploaded. It may show private things."}
def do_type(g):
    _need("input_enabled")
    t = str(g.get("text", ""))
    if not t or len(t) > MAX_TYPE: raise ValueError("text must be 1-%d characters" % MAX_TYPE)
    if any(ord(c) < 32 and c not in "\n\t" for c in t): raise ValueError("control characters are not allowed")
    _send_text(t.replace("\n", " ")); return "typed %d characters" % len(t)
def do_key(g):
    _need("input_enabled")
    k = str(g.get("key", "")).lower()
    if k not in KEYS: raise ValueError("key not allowed. Allowed: " + ", ".join(sorted(KEYS)))
    _send_key(KEYS[k]); return "pressed " + k
def do_mouse(g):
    _need("input_enabled")
    try: x, y, n = int(g.get("x")), int(g.get("y")), int(g.get("clicks", 0))
    except (TypeError, ValueError): raise ValueError("x, y and clicks must be whole numbers")
    w, h = _screen_size()
    if not (0 <= x < w and 0 <= y < h): raise ValueError("position is outside the screen")
    if not (0 <= n <= MAX_CLICKS): raise ValueError("clicks must be 0-%d" % MAX_CLICKS)
    _mouse(x, y, n); return "mouse at %d,%d, %d click(s)" % (x, y, n)

core.register("battery_status", 0, do_battery)
core.register("screenshot", 3, do_screenshot)
core.register("type_text", 3, do_type)
core.register("press_key", 3, do_key)
core.register("mouse_move_click", 3, do_mouse)
