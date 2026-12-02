import os, tempfile, json, pathlib, threading, urllib.request, urllib.error
os.environ["JARVIS_HOME"] = tempfile.mkdtemp()
from jarvis_companion import core, files, backup, backup_server
yes = lambda t, k: True; no = lambda t, k: False; P = core.perform
# ---- files
assert P("folders_list", {}, no)["result"]["allowed"] == [str(core.WORK.resolve())]
assert not P("fs_write", {"path": "a.txt", "text": "one"}, no)["ok"]
assert P("fs_write", {"path": "a.txt", "text": "one"}, yes)["ok"]
r = P("fs_write", {"path": "a.txt", "text": "two"}, yes)["result"]; assert r["previous_version"]
assert P("fs_read", {"path": "a.txt"}, no)["result"] == "two"
for bad in ["../x", "/etc/passwd", "a/../../x"]: assert not P("fs_read", {"path": bad}, yes)["ok"], bad
(core.WORK / "lnk").symlink_to("/etc"); assert not P("fs_read", {"path": "lnk/hostname"}, yes)["ok"]
assert not P("fs_delete", {"path": "a.txt"}, no)["ok"] and (core.WORK / "a.txt").exists()
d = P("fs_delete", {"path": "a.txt"}, yes); assert d["ok"] and not (core.WORK / "a.txt").exists()
assert not P("fs_delete", {"path": "."}, yes)["ok"]
rec = P("fs_recovery_list", {}, no)["result"]; assert len(rec) == 2
rid = [x for x in rec if x["why"] == "deleted"][0]["id"]
assert P("fs_restore", {"id": rid}, yes)["ok"] and (core.WORK / "a.txt").read_text() == "two"
assert not P("fs_restore", {"id": rid}, yes)["ok"]                      # gone from recovery
rid2 = [x for x in P("fs_recovery_list", {}, no)["result"]][0]["id"]
assert not P("fs_restore", {"id": rid2}, yes)["ok"]                    # would overwrite existing
assert not P("fs_read", {"path": str(files.REC / rid2)}, yes)["ok"]     # recovery not directly addressable
# allowed folders
other = pathlib.Path(tempfile.mkdtemp()) / "Projects"; other.mkdir(); (other / "n.txt").write_text("hi")
assert not P("fs_read", {"path": str(other / "n.txt")}, yes)["ok"]      # not allowed yet
assert not P("folder_allow", {"path": str(other)}, no)["ok"]
assert P("folder_allow", {"path": str(other)}, yes)["ok"]
assert P("fs_read", {"path": str(other / "n.txt")}, no)["result"] == "hi"
assert P("fs_write", {"path": str(other / "m.txt"), "text": "x"}, yes)["ok"]
for bad in ["/", str(pathlib.Path.home()), str(core.HOME), "/usr", "C:\\Windows"]: assert not P("folder_allow", {"path": bad}, yes)["ok"], bad
assert P("folder_revoke", {"path": str(other)}, yes)["ok"] and not P("fs_read", {"path": str(other / "n.txt")}, yes)["ok"]
P("set_security_level", {"level": "C"}, yes); assert not P("fs_read", {"path": "a.txt"}, no)["ok"] and P("fs_read", {"path": "a.txt"}, yes)["ok"]; P("set_security_level", {"level": "B"}, yes)
assert "two" not in core.LOG.read_text()
# ---- backup (real receiver on loopback, real encryption)
core.HOME.mkdir(exist_ok=True)
P("memory_add", {"text": "secret memory text"}, yes); P("ai_set_key", {"provider": "groq", "key": "gsk_abcdefgh1234"}, yes)
store = tempfile.mkdtemp(); srv = backup_server.make(store, "T" * 20, "127.0.0.1", 0); port = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()
A = {"host": "127.0.0.1", "port": port, "token": "T" * 20, "passphrase": "correct horse battery"}
assert not P("backup_now", A, no)["ok"]
r = P("backup_now", A, yes); assert r["ok"], r; name = r["result"]["stored"]
blob = open(os.path.join(store, name), "rb").read()
assert b"secret memory" not in blob and b"gsk_" not in blob and blob[:4] == b"JBK1"      # encrypted, no key material inside
assert "gsk_abcdefgh1234" not in json.dumps({k: v.decode(errors="ignore") for k, v in backup.unpack(blob, A["passphrase"]).items()})  # config.json excluded
assert not P("backup_now", dict(A, passphrase="short"), yes)["ok"]
assert not P("backup_now", dict(A, token="x" * 20), yes)["ok"]
assert not P("backup_now", dict(A, host="8.8.8.8"), yes)["ok"] and not P("backup_now", dict(A, host="example.com"), yes)["ok"]
assert P("backup_list", A, yes)["result"]["backups"] == [name]
# restore: wrong passphrase touches nothing; right one restores, old copy goes to recovery
m = P("memory_list", {}, no)["result"]["items"][0]["id"]; P("memory_delete", {"id": m}, yes); assert P("memory_list", {}, no)["result"]["count"] == 0
assert not P("backup_restore", dict(A, name=name, passphrase="wrong passphrase!!"), yes)["ok"] and P("memory_list", {}, no)["result"]["count"] == 0
assert not P("backup_restore", dict(A, name="../../etc/passwd"), yes)["ok"]
assert not P("backup_restore", dict(A, name=name), no)["ok"]
r = P("backup_restore", dict(A, name=name), yes); assert r["ok"], r
assert P("memory_list", {}, no)["result"]["count"] == 1
# receiver rules
import hashlib, secrets as _sec, time as _t
from jarvis_companion.backup_server import sign
def hdr(method, path, tok, data=b""):
    ts = str(int(_t.time())); n = _sec.token_hex(12); bh = hashlib.sha256(data).hexdigest()
    return {"X-JB-Time": ts, "X-JB-Nonce": n, "X-JB-Hash": bh, "X-JB-Sig": sign(tok, method, path, ts, n, bh)}
def get(path, tok=None):
    h = hdr("GET", path, tok) if tok else {}
    try: return urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:%d%s" % (port, path), headers=h)).status
    except urllib.error.HTTPError as e: return e.code
assert get("/") == 200 and get("/list") == 401 and get("/get/" + name) == 401 and get("/get/../x", "T" * 20) == 404 and get("/jarvis") == 404
rq = urllib.request.Request("http://127.0.0.1:%d/backup" % port, data=b"x" * 100, method="POST", headers=hdr("POST", "/backup", "T" * 20, b"x" * 100))
try: urllib.request.urlopen(rq); assert 0
except urllib.error.HTTPError as e: assert e.code == 400                  # not a backup
for i in range(33): P("backup_now", A, yes)
assert len(os.listdir(store)) == 30                                       # rotation
assert "gsk_abcdefgh1234" not in core.LOG.read_text() and "correct horse" not in core.LOG.read_text()
srv.shutdown(); print("COMPANION V7 OK")
