"""Encrypted backup of JARVIS memory/skills/agents/logs to the old laptop over the home network, and restore.
Encrypted on THIS laptop (AES-256-GCM, key from your passphrase via scrypt) before it leaves; the receiver never sees the passphrase.
Never included: config.json (API keys). Target must be a private home-network IP. Needs: pip install cryptography."""
import io, json, os, time, ipaddress, tarfile, hashlib, urllib.request, urllib.error, urllib.parse
from . import core, files

MAGIC = b"JBK1"; MAX_BLOB = 20_000_000; MAX_MEMBER = 5_000_000
INCLUDE = ("memory.json", "skills.json", "agents.json", "agents_audit.json", "actions.log")

def _aes():
    try: from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    except ImportError: raise RuntimeError("backups need: pip install cryptography")
    return AESGCM
def _key(pw, salt):
    if len(pw) < 10: raise ValueError("passphrase must be at least 10 characters")
    return hashlib.scrypt(pw.encode(), salt=salt, n=2**15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
def _target(host, port):
    try: ip = ipaddress.ip_address(str(host))
    except ValueError: raise ValueError("host must be an IP address on your home network, like 192.168.1.20")
    if not (ip.is_private or ip.is_loopback) or ip.is_link_local and False: raise ValueError("only home-network (private) addresses are allowed")
    port = int(port)
    if not 1 <= port <= 65535: raise ValueError("bad port")
    return "http://%s:%d" % (ip, port)
def pack(pw):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as t:
        for n in INCLUDE:
            p = core.HOME / n
            if p.is_file(): t.add(str(p), arcname=n)
    salt, nonce = os.urandom(16), os.urandom(12)
    return MAGIC + salt + nonce + _aes()(_key(pw, salt)).encrypt(nonce, buf.getvalue(), MAGIC)
def unpack(blob, pw):
    if blob[:4] != MAGIC or len(blob) < 40: raise ValueError("not a JARVIS backup")
    salt, nonce, ct = blob[4:20], blob[20:32], blob[32:]
    try: raw = _aes()(_key(pw, salt)).decrypt(nonce, ct, MAGIC)
    except Exception as e:
        if isinstance(e, RuntimeError): raise
        raise ValueError("wrong passphrase or the backup was changed")
    out = {}
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as t:
        for m in t.getmembers():
            if m.name not in INCLUDE or not m.isfile() or m.size > MAX_MEMBER: raise ValueError("unexpected content in backup")
            out[m.name] = t.extractfile(m).read()
    return out
def _http(method, url, token, data=None):
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k): return None
    # signed request: the token is never sent, only a signature of the method, path, time, nonce and body hash
    import hashlib, secrets, time as _t
    from .backup_server import sign
    path = urllib.parse.urlsplit(url).path; ts = str(int(_t.time())); nonce = secrets.token_hex(12); bh = hashlib.sha256(data or b"").hexdigest()
    rq = urllib.request.Request(url, data=data, method=method, headers={"X-JB-Time": ts, "X-JB-Nonce": nonce, "X-JB-Hash": bh, "X-JB-Sig": sign(token, method, path, ts, nonce, bh)})
    try:
        with urllib.request.build_opener(NoRedirect).open(rq, timeout=30) as r: return r.read(MAX_BLOB + 1000)
    except urllib.error.HTTPError as e: raise RuntimeError("backup laptop said HTTP %d" % e.code)
    except (urllib.error.URLError, TimeoutError): raise RuntimeError("could not reach the backup laptop")

def do_now(g):
    base = _target(g.get("host"), g.get("port", 8765)); blob = pack(str(g.get("passphrase", "")))
    if len(blob) > MAX_BLOB: raise ValueError("backup too large")
    return json.loads(_http("POST", base + "/backup", str(g.get("token", "")), blob))
def do_list(g):
    base = _target(g.get("host"), g.get("port", 8765)); return json.loads(_http("GET", base + "/list", str(g.get("token", ""))))
def do_restore(g):
    base = _target(g.get("host"), g.get("port", 8765)); name = str(g.get("name", ""))
    import re
    if not re.fullmatch(r"jarvis-\d{8}-\d{6}-[0-9a-f]{6}\.jbk", name): raise ValueError("bad backup name")
    data = unpack(_http("GET", base + "/get/" + name, str(g.get("token", ""))), str(g.get("passphrase", "")))  # fully decrypted and validated before touching anything
    moved = []
    for n, b in data.items():
        p = core.HOME / n
        if p.exists() and n != "actions.log": moved.append(files._keep(p, "replaced by backup restore"))
        if n == "actions.log": continue   # the live log is never overwritten
        p.write_bytes(b)
    return {"restored": [n for n in data if n != "actions.log"], "previous_versions_in_recovery": moved}

core.register("backup_now", 3, do_now); core.register("backup_list", 3, do_list); core.register("backup_restore", 3, do_restore)
