"""Windows path-name guard (checked on any system; NOT run on real Windows)."""
import os, tempfile
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, files
yes = lambda t, k: True; P = core.perform
bad = ["a.txt:hidden", "a.txt::$DATA", "config.json.", "notes ", "dir./x.txt", "PROGRA~1/x", "SHIVAN~1\\AppData", "nul", "CON.txt", "com1", "lpt9.log",
       "\\\\?\\C:\\Windows", "\\\\.\\PhysicalDrive0", "\\\\server\\share\\x", "//server/x", "C:x:y", "x/C:/y", "..../x", "a\x00b"]
good = ["a.txt", "notes/today.md", "C:\\Users\\me\\docs", "C:/Users/me/docs", "x/../y.txt", ".trash", "my.file.name.txt", "tilde~name.txt", "console.txt", "a b.txt", ".hidden"]
for b in bad:
    try: core.check_name(b); raise SystemExit("not refused: %r" % b)
    except PermissionError: pass
for g in good: core.check_name(g)
# through the real actions
for b in ("a.txt:hidden", "config.json.", "PROGRA~1", "nul"):
    assert not P("write_file", {"path": b, "text": "x"}, yes)["ok"] and not P("fs_write", {"path": b, "text": "x"}, yes)["ok"] and not P("read_file", {"path": b}, yes)["ok"]
assert P("write_file", {"path": "ok.txt", "text": "hello"}, yes)["ok"] and P("read_file", {"path": "ok.txt"}, yes)["result"] == "hello"
assert P("fs_write", {"path": "ok2.txt", "text": "hi"}, yes)["ok"]
d = tempfile.mkdtemp(); assert not P("folder_allow", {"path": os.path.join(d, "x:y")}, yes)["ok"] and not P("folder_allow", {"path": d + "."}, yes)["ok"]
assert not os.path.exists(core.WORK / "a.txt:hidden") and not os.listdir(core.WORK / ".trash") if (core.WORK / ".trash").exists() else True
print("COMPANION V10 OK")
