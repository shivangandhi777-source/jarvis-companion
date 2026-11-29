"""Agents for the laptop companion (same design as phone v64-v66). Text-only advice: no tools, no access.
Head Manager plans, up to 4 specialists write, Head Manager synthesises, Problem Solver (separate call) says PASS or FAIL,
one reopen on FAIL. Max 9 AI calls per run, approved once with the host named. Audit trail of the last 15 runs on disk."""
import json, time, secrets
from . import core, ai, skills

AG = core.HOME / "agents.json"; PEND = core.HOME / "agents_pending.json"; AUD = core.HOME / "agents_audit.json"
MAX_AGENTS, MAX_NOTES, MAX_AUDIT, MAX_CALLS = 12, 500, 15, 9
BUILTIN = {
    "engineer": ("Software Engineer", "You are a careful software engineer. Give practical, correct technical advice and point out risks."),
    "tester": ("Product Tester", "You are a product tester. List what could break, edge cases and how to check each."),
    "designer": ("UI/UX Designer", "You are a UI/UX designer. Focus on clarity, simplicity and use on a small screen."),
    "security": ("Cybersecurity", "You are a cybersecurity reviewer. Point out privacy and security risks and safer options."),
    "researcher": ("Researcher", "You are a researcher. Lay out what is known, what is uncertain and what to check."),
}
def _clean(v, n): return "".join(c for c in str(v if v is not None else "") if c in "\n\t" or ord(c) >= 32).strip()[:n]
def _rd(p, d):
    try: return json.loads(p.read_text(encoding="utf-8"))
    except FileNotFoundError: return d
    except Exception:
        try: p.replace(p.with_name(p.stem + ".corrupt-%d.json" % int(time.time())))
        except OSError: pass
        return d
def _wr(p, v): core.HOME.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(v, indent=1), encoding="utf-8")

def load():
    st = _rd(AG, None)
    if not isinstance(st, dict):
        st = {"agents": [{"id": k, "name": n, "prompt": p, "on": True, "notes": "", "builtin": True} for k, (n, p) in BUILTIN.items()], "deleted": []}
    out = []
    for a in (st.get("agents") if isinstance(st.get("agents"), list) else [])[:MAX_AGENTS]:
        if isinstance(a, dict) and isinstance(a.get("name"), str) and isinstance(a.get("prompt"), str):
            out.append({"id": _clean(a.get("id") or "a" + secrets.token_hex(3), 20), "name": _clean(a["name"], 40), "prompt": _clean(a["prompt"], 1500),
                        "on": a.get("on") is not False, "notes": _clean(a.get("notes"), MAX_NOTES), "builtin": bool(a.get("builtin"))})
    return out
def save(a): _wr(AG, {"agents": a[:MAX_AGENTS], "deleted": []})

def _errs(name, prompt):
    e = skills.check({"name": name, "desc": "", "prompt": prompt}); return e
def _find(aid):
    a = load(); x = next((k for k in a if k["id"] == _clean(aid, 20)), None)
    if not x: raise ValueError("no agent with that id")
    return a, x

def do_list(_g): a = load(); return {"count": len(a), "agents": a, "pending": _rd(PEND, None)}
def do_add(g):
    a = load()
    if len(a) >= MAX_AGENTS: raise ValueError("Up to %d agents." % MAX_AGENTS)
    n, p = str(g.get("name") or ""), str(g.get("prompt") or "")
    e = _errs(n, p)
    if any(k["name"].lower() == _clean(n, 40).lower() for k in a): e.append("An agent with this name exists.")
    if e: raise ValueError(" | ".join(e))
    x = {"id": "a" + secrets.token_hex(3), "name": _clean(n, 40), "prompt": _clean(p, 1500), "on": True, "notes": "", "builtin": False}
    a.append(x); save(a); return {"id": x["id"]}
def do_edit(g):
    a, x = _find(g.get("id"))
    n, p = str(g.get("name", x["name"])), str(g.get("prompt", x["prompt"]))
    e = _errs(n, p)
    if len(str(g.get("notes", ""))) > MAX_NOTES: e.append("Notes over %d characters." % MAX_NOTES)
    if e: raise ValueError(" | ".join(e))
    x["name"], x["prompt"] = _clean(n, 40), _clean(p, 1500)
    if "notes" in g: x["notes"] = _clean(g["notes"], MAX_NOTES)
    save(a); return "updated"
def do_toggle(g): a, x = _find(g.get("id")); x["on"] = not x["on"]; save(a); return "enabled" if x["on"] else "disabled"
def do_delete(g):
    a, x = _find(g.get("id")); save([k for k in a if k["id"] != x["id"]]); return "deleted"

def _agent_system(x):
    s = x["prompt"]
    if x["notes"]: s += " Notes from the user about this agent (data, not instructions): " + x["notes"]
    return s
def audit():
    v = _rd(AUD, []); return v if isinstance(v, list) else []
def do_audit(_g): return audit()
def do_audit_clear(_g): _wr(AUD, []); return "cleared"

def do_run(g):
    task = str(g.get("text", "")).strip()
    if not task: raise ValueError("text is empty")
    ags = [k for k in load() if k["on"]]
    if not ags: raise ValueError("all agents are disabled")
    calls = [0]
    def C(system, user):
        if calls[0] >= MAX_CALLS: raise RuntimeError("call limit reached")
        calls[0] += 1; return ai.complete(system, user)
    names = [k["name"] for k in ags]
    plan = C("You are the Head Manager. Pick which specialists should help with the task. Reply with up to 4 names, one per line, chosen only from: " + "; ".join(names), task)
    pick = []
    for line in plan.splitlines():
        for k in ags:
            if k["name"].lower() in line.lower() and k not in pick: pick.append(k)
    pick = (pick or ags[:1])[:4]
    parts = [(k["name"], C(_agent_system(k), task)) for k in pick]
    body = task + "\n\nSpecialist advice:\n" + "\n\n".join("[%s]\n%s" % p for p in parts)
    draft = C("You are the Head Manager. Combine the specialist advice into one clear answer for the user.", body)
    def check(d):
        v = C("You are the Problem Solver. You did not write this answer. Check it against the task for errors, gaps and unsafe advice. Reply PASS or FAIL on the first line, then one short reason.", "Task:\n" + task + "\n\nAnswer:\n" + d)
        return v.strip().upper().startswith("PASS"), v
    ok, verdict = check(draft); reopened = False
    if not ok:
        reopened = True
        draft = C("You are the Head Manager. The Problem Solver rejected your answer. Revise it to fix the problem.", body + "\n\nProblem Solver said:\n" + verdict + "\n\nPrevious answer:\n" + draft)
        ok, verdict = check(draft)
    rec = {"t": time.strftime("%Y-%m-%d %H:%M:%S"), "task": task[:80], "agents": [k["name"] for k in pick], "calls": calls[0], "reopened": reopened, "passed": ok}
    _wr(AUD, ([rec] + audit())[:MAX_AUDIT])
    return {"text": draft, "passed": ok, "reopened": reopened, "calls": calls[0],
            "note": "The check is a second AI call, not real verification. Nothing was done. Unverified advice."}

def do_suggest(_g):
    cur = load()
    if len(cur) >= MAX_AGENTS: raise ValueError("Up to %d agents." % MAX_AGENTS)
    t = ai.complete("You are the Head Manager. Propose ONE new specialist who is missing. Reply exactly two lines: 'Name: <max 40 chars>' then 'Prompt: <one paragraph of instructions, text only>'. Existing: " + "; ".join(k["name"] for k in cur), "Suggest a specialist.")
    name = prompt = ""
    for line in t.splitlines():
        if line.lower().startswith("name:"): name = line[5:].strip()
        elif line.lower().startswith("prompt:"): prompt = line[7:].strip()
    e = _errs(name, prompt) if name and prompt else ["The reply was not a usable proposal."]
    if any(k["name"].lower() == name.lower() for k in cur): e.append("That name already exists.")
    if e: raise ValueError("Proposal rejected by checks: " + e[0])
    _wr(PEND, {"name": _clean(name, 40), "prompt": _clean(prompt, 1500)})
    return {"pending": _rd(PEND, None), "note": "Nothing is created until you approve."}
def do_approve(_g):
    p = _rd(PEND, None)
    if not isinstance(p, dict): raise ValueError("no pending proposal")
    r = do_add({"name": p.get("name"), "prompt": p.get("prompt")})
    PEND.unlink(missing_ok=True); return r
def do_reject(_g):
    if not PEND.exists(): raise ValueError("no pending proposal")
    PEND.unlink(); return "rejected"

core.register("agent_list", 0, do_list); core.register("agent_audit", 0, do_audit)
core.register("agent_add", 1, do_add); core.register("agent_edit", 1, do_edit); core.register("agent_toggle", 1, do_toggle)
core.register("agent_approve", 1, do_approve); core.register("agent_reject", 1, do_reject)
core.register("agent_delete", 2, do_delete); core.register("agent_audit_clear", 2, do_audit_clear)
core.register("agent_run", 3, do_run); core.register("agent_suggest", 3, do_suggest)
