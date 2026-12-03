"""Recovery ids never collide, even when several saves land in the same millisecond."""
import os, tempfile
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, files
yes = lambda t, k: True; P = core.perform
files.time.time = lambda: 1000.0                                   # freeze the clock: every save is in the same millisecond
for t in ("one", "two", "three"): assert P("fs_write", {"path": "a.txt", "text": t}, yes)["ok"]
assert P("fs_delete", {"path": "a.txt"}, yes)["ok"]
rec = P("fs_recovery_list", {}, yes)["result"]
ids = [x["id"] for x in rec]; assert len(ids) == 3 and len(set(ids)) == 3, ids
assert len(os.listdir(files.REC)) == 4                              # 3 saved copies + manifest: nothing overwritten
texts = sorted((files.REC / i).read_text() for i in ids); assert texts == ["one", "three", "two"], texts
dele = [x for x in rec if x["why"] == "deleted"][0]["id"]
assert P("fs_restore", {"id": dele}, yes)["ok"] and len(P("fs_recovery_list", {}, yes)["result"]) == 2      # restoring one leaves the others
print("COMPANION V12 OK")
