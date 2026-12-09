"""Daily look rotation. Offline, from the local date. Visual only: it never touches permissions, approvals or the kill switch.
Config key "theme": {"mode": "daily" | "fixed", "id": look id (fixed), "tone": "all"|"light"|"dark", "offset": int (skips), "skip_date": "YYYY-MM-DD"}"""
import datetime
from . import core
from .themes_data import THEMES

ORDER = ["fuji-dawn", "nz-lake", "iceland-dusk", "swiss-meadow", "japan-autumn", "swiss-winter", "hokkaido-lavender", "milford-mist", "iceland-waterfall", "kyoto-spring", "swiss-alpenglow", "tongariro-sunrise", "iceland-aurora", "shirakawa-snow", "matterhorn-lake"]
TONES = ("all", "light", "dark")
def _cfg():
    t = core.cfg().get("theme")
    t = t if isinstance(t, dict) else {}
    return {"mode": t.get("mode") if t.get("mode") in ("daily", "fixed") else "daily", "id": t.get("id") if t.get("id") in THEMES else ORDER[0],
            "tone": t.get("tone") if t.get("tone") in TONES else "all", "offset": t.get("offset") if isinstance(t.get("offset"), int) else 0}
def _save(t):
    c = core.cfg(); c["theme"] = t; core.save_cfg(c)
def pool(tone):
    p = [k for k in ORDER if tone == "all" or THEMES[k]["dark"] == (tone == "dark")]
    return p or list(ORDER)
def daily_id(day, tone="all", offset=0):
    p = pool(tone); return p[(day.toordinal() + offset) % len(p)]
def current(today=None):
    today = today or datetime.date.today(); t = _cfg()
    return t["id"] if t["mode"] == "fixed" else daily_id(today, t["tone"], t["offset"])
def state(today=None):
    today = today or datetime.date.today(); t = _cfg(); cur = current(today)
    return {"mode": t["mode"], "tone": t["tone"], "current": cur, "name": THEMES[cur]["name"], "looks": {k: THEMES[k]["name"] for k in ORDER}}
def pin(today=None):                       # keep the current look until unpinned
    t = _cfg(); t["id"] = current(today); t["mode"] = "fixed"; _save(t)
def unpin():
    t = _cfg(); t["mode"] = "daily"; _save(t)
def pick(look, today=None):
    if look not in THEMES: raise ValueError("unknown look")
    t = _cfg(); t["id"] = look; t["mode"] = "fixed"; _save(t)
def skip(today=None):                      # next look now; the daily sequence continues from there (no repeat tomorrow)
    t = _cfg()
    if t["mode"] == "fixed": t["id"] = ORDER[(ORDER.index(t["id"]) + 1) % len(ORDER)]
    else: t["offset"] += 1
    _save(t)
def set_tone(tone):
    if tone not in TONES: raise ValueError("bad tone")
    t = _cfg(); t["tone"] = tone; _save(t)
