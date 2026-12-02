"""Protect API keys at rest in config.json. Standard library only.
On Windows a key is encrypted with DPAPI (CryptProtectData), so only this Windows user account on this laptop can decrypt it.
Stored form: "dpapi:" + base64. Older plain keys still work and are upgraded by migrate(). Not Windows: keys stay plain (nothing to use) and a note says so.
The Windows path was NOT run on real Windows yet. Tests use a fake backend."""
import base64, sys
WIN = sys.platform.startswith("win")
PREFIX = "dpapi:"

def _win_protect(b):
    import ctypes
    from ctypes import wintypes
    class BLOB(ctypes.Structure): _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(b, len(b)); i = BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))); o = BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(ctypes.byref(i), "JARVIS", None, None, None, 0, ctypes.byref(o)): raise OSError("DPAPI protect failed")
    try: return ctypes.string_at(o.pbData, o.cbData)
    finally: ctypes.windll.kernel32.LocalFree(o.pbData)
def _win_unprotect(b):
    import ctypes
    from ctypes import wintypes
    class BLOB(ctypes.Structure): _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = ctypes.create_string_buffer(b, len(b)); i = BLOB(len(b), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char))); o = BLOB()
    if not ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(i), None, None, None, None, 0, ctypes.byref(o)): raise OSError("DPAPI unprotect failed")
    try: return ctypes.string_at(o.pbData, o.cbData)
    finally: ctypes.windll.kernel32.LocalFree(o.pbData)

# backends (replaced in tests)
protect_backend = _win_protect if WIN else None
unprotect_backend = _win_unprotect if WIN else None

def available(): return protect_backend is not None
def protect(key):
    """Return the form to store. Plain key if DPAPI is not available here."""
    if not protect_backend: return key
    return PREFIX + base64.b64encode(protect_backend(key.encode("utf-8"))).decode("ascii")
def reveal(stored):
    """Return the plain key for use. Plain (older) values pass through. Returns '' if it cannot be decrypted."""
    if not isinstance(stored, str): return ""
    if not stored.startswith(PREFIX): return stored
    if not unprotect_backend: return ""
    try: return unprotect_backend(base64.b64decode(stored[len(PREFIX):])).decode("utf-8")
    except Exception: return ""
def is_protected(stored): return isinstance(stored, str) and stored.startswith(PREFIX)
def migrate(cfg_get, cfg_save):
    """Encrypt any plain keys already in config.json. Returns how many were upgraded."""
    if not available(): return 0
    c = cfg_get(); ks = c.get("ai_keys")
    if not isinstance(ks, dict): return 0
    n = 0
    for p, v in list(ks.items()):
        if isinstance(v, str) and v and not is_protected(v):
            try: ks[p] = protect(v); n += 1
            except Exception: pass
    if n: c["ai_keys"] = ks; cfg_save(c)
    return n
