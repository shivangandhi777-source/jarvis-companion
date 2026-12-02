"""Control window with approval popups and kill switch. Run: python -m jarvis_companion"""
import threading, time, queue
from . import core
from .keepawake import keep_awake
try:
    import tkinter as tk
    from tkinter import messagebox
except Exception:
    tk = None
def console_approve(text, key):
    return input(text + " [y/N] ").strip().lower() == "y"
def main():
    keep_awake(core.cfg()["always_on"])
    if tk is None:
        print("Window support missing; console mode."); core.log("start", "console", "ok")
        while True:
            line = input("action (status/quit): ").strip()
            if line == "quit": break
            print(core.perform(line, {}, console_approve))
        return
    try:
        from . import desktop, secrets_store
        desktop.dpi_aware(); n = secrets_store.migrate(core.cfg, core.save_cfg)
        if n: core.log("keys", "encrypted %d saved key(s) for this Windows account" % n, "ok")
    except Exception as e: core.log("start", "dpi/keys setup", type(e).__name__)
    root = tk.Tk(); root.title("JARVIS Companion"); root.geometry("320x560")
    st = tk.StringVar()
    def refresh():
        c = core.cfg(); st.set("Always on: %s\nCamera: %s\nMic: %s\nScreen: %s\nInput: %s\nKill switch: %s" % tuple("ON" if c[k] else "off" for k in ("always_on", "camera_enabled", "mic_enabled", "screen_enabled", "input_enabled", "killed"))); root.after(1000, refresh)
    def ask(text, key):
        # bring the window in front of the browser so the approval is never hidden behind it
        try: root.deiconify(); root.attributes("-topmost", True); root.lift(); root.focus_force(); root.update()
        except Exception: pass
        try: return messagebox.askyesno("JARVIS asks permission", text, parent=root, icon="warning")
        finally:
            try: root.attributes("-topmost", False)
            except Exception: pass
    tk.Label(root, textvariable=st, justify="left", font=("Segoe UI", 11)).pack(pady=8)
    for lbl, name in (("Camera on/off", "camera_enabled"), ("Mic on/off", "mic_enabled"), ("Screenshots on/off", "screen_enabled"), ("Keyboard/mouse on/off", "input_enabled")):
        tk.Button(root, text=lbl, width=24, command=lambda n=name: core.set_switch(n, not core.cfg()[n], ask)).pack(pady=2)
    tk.Button(root, text="KILL camera and mic", width=24, bg="#b00020", fg="white", command=core.kill).pack(pady=2)
    tk.Button(root, text="Clear kill switch", width=24, command=lambda: core.unkill(ask)).pack(pady=2)
    root.bind("<Control-Shift-K>", lambda e: core.kill())
    def show_text(title, action, args):
        r = core.perform(action, args, ask)
        w = tk.Toplevel(root); w.title(title); w.geometry("420x360")
        t = tk.Text(w, wrap="word", font=("Segoe UI", 10)); t.pack(fill="both", expand=True)
        import json as _json
        t.insert("1.0", _json.dumps(r.get("result", r), indent=1) if r.get("ok") else "Error: " + str(r.get("error")))
        t.config(state="disabled")  # read-only view; edits go through buttons/actions so approvals and the log apply
    def add_memory():
        from tkinter import simpledialog
        txt = simpledialog.askstring("Add memory", "Text to remember (plain text, stays on this laptop):", parent=root)
        if txt: messagebox.showinfo("Memory", str(core.perform("memory_add", {"text": txt, "category": "general"}, ask).get("error") or "Saved."), parent=root)
    def approve_cb(t, k): return (lambda q: (root.after(0, lambda: q.put(ask(t, k))), q.get())[1])(queue.Queue())
    def open_dash():
        from . import dashboard
        threading.Thread(target=lambda: dashboard.main(approve=approve_cb), daemon=True).start()
    tk.Button(root, text="Open dashboard", width=24, command=open_dash).pack(pady=2)
    tk.Button(root, text="View memories", width=24, command=lambda: show_text("Memories (local)", "memory_list", {})).pack(pady=2)
    tk.Button(root, text="Add memory", width=24, command=add_memory).pack(pady=2)
    tk.Button(root, text="View skills", width=24, command=lambda: show_text("Skills (local, text only)", "skill_list", {})).pack(pady=2)
    tk.Button(root, text="Security level", width=24, command=lambda: core.perform("set_security_level", {"level": __import__("tkinter.simpledialog", fromlist=["x"]).askstring("Security level", "A Basic, B Advanced, C Strict, D Maximum", initialvalue=core.seclevel(), parent=root) or core.seclevel()}, ask)).pack(pady=2)
    # local API for phone pairing work (127.0.0.1 only, token in config.json); each action asks via the popup
    try:
        from . import api
        srv = api.make_server(approve_cb); threading.Thread(target=srv.serve_forever, daemon=True).start()
    except Exception as e: core.log("api", "not started", type(e).__name__)
    core.log("start", "window", "ok"); refresh(); root.mainloop()
if __name__ == "__main__": main()
