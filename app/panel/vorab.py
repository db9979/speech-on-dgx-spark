"""Vorab holen bei Rückfrage (plan „Anfrage aufteilen“, V01.0.307).

When an answer ends with a question back to the person ("Für welchen Tag?"), the panel already fetches the
data the next answer will most likely need, while the question is still being spoken: the calendar of the
next days, the newest mails, the weather at home, the parcels. It only warms the caches those modules keep
anyway (calendars, mail, weather, parcels), so the tool call in the next answer finds its data at once. Nothing
is said, shown, switched or stored elsewhere, and the language model never sees any of it unless it calls the
tool in the next answer, with the rights and locks of that answer.

What to fetch is decided by fixed rules: the groups of intent.classify on the person's own words, and on the
question back only when nothing from outside was read in this answer. Only reading jobs, only those whose tool
this turn offered the profile (the same rights), at most MAX_JOBS, each at most JOB_SECONDS. It runs right away,
not behind "Vorrang für Sprache" (vorrang.py): that would wait until the speaking is over, and these are
network calls to the profile's own services, nothing that loads the graphics card.

Off until the admin allows it (chat.prefetch, below Gezielte Werkzeugwahl); then on for every profile unless the
admin blocks one (Personen und Geräte → Gesperrte Funktionen). Guests never, a voice not recognised at a shared speaker never, a question from another
program over MCP never.

Since plan echtzeit-schneller (4 „Eine Runde statt zwei“, 3 „Schon in der Sprechpause anfangen“) the same jobs also
start at the beginning of every answer (at_question: the groups the Weiche found in the question, beside the model's
first round, except the tool the panel calls itself), and while the person still speaks (in_pause: the words of the
live transcript at a speaking pause, only with the tools the profile's last answer offered within OFFER_KEEP seconds,
only reading). Both only warm the same caches, both log "vorab: …" with fixed words.
"""
import asyncio
import datetime
import re
import time

import features

MAX_JOBS = 3
JOB_SECONDS = 5
MAX_RUNNING = 4         # prefetches at once on the whole Spark
KEEP_SECONDS = 90       # how long a prefetch counts as "ready" for the next answer (log only)
MAX_SAID = 400          # characters of the question back that are looked at

# group -> (the tool that must have been offered, label for the log)
JOBS = {"kalender": ("calendar_events", "Kalender"), "mail": ("mail_list", "Mails"),
        "wetter": ("weather", "Wetter"), "paket": ("parcels", "Pakete")}
# tool names whose call in the next answer uses a prefetch of that group
USES = {"calendar_events": "kalender", "daily_briefing": "kalender", "mail_list": "mail", "weather": "wetter",
        "parcels": "paket"}

OFFER_KEEP = 600        # the tools of the profile's last answer count this long for a speaking pause (in_pause)
_running = {}           # uid -> task
_offered = {}           # uid -> (time, the tools the last answer offered), RAM only
_ready = {}             # uid -> {group: time fetched}
SENTENCE_END = re.compile(r"(?<=[.!?…])\s+")


def admin_on(cfg=None):
    return features.admin_on("vorab", cfg)


def on(cfg, who):
    return bool(who and admin_on(cfg) and features.allowed("vorab", who["id"]))


def asks_back(said):
    """The answer ends with a question to the person (its last sentence ends with "?")."""
    text = str(said or "").strip()[-MAX_SAID:]
    parts = [p for p in SENTENCE_END.split(text) if p.strip()]
    return bool(parts) and parts[-1].rstrip(" \"'“”»«)").endswith("?")


def groups(turn, said, st, called):
    """The groups to fetch for: from the person's own words, and from the question back when this answer read
    nothing from outside (then its words come from the person and the profile's own data only)."""
    import intent
    names = list(getattr(turn, "route", None).names if getattr(turn, "route", None) else [])
    if not st.get("mail") and not st.get("outside") and not getattr(turn, "carry", None):
        names += intent.classify(str(said or "")[-MAX_SAID:]).names
    offered = getattr(turn, "offered_all", set()) or set()
    out = []
    for g in names:
        if g in JOBS and g not in out and JOBS[g][0] in offered and JOBS[g][0] not in called:
            out.append(g)
    return out[:MAX_JOBS]


async def _job(group, turn):
    import calendars
    import chat
    uid = turn.who["id"]
    if group == "kalender":
        zone = chat.user_zone(turn.body.get("tz"))
        start = datetime.datetime.combine(datetime.datetime.now(zone).date(), datetime.time(), zone)
        await calendars.events(uid, start, start + datetime.timedelta(days=8), zone)
    elif group == "mail":
        import mail
        await asyncio.to_thread(mail.find, uid, "", 7, False, 8)   # what mail_list asks for without details
    elif group == "wetter":
        import weather
        w = weather.get(uid)
        if w:
            await weather.forecast(w["lat"], w["lon"], 7, uid)
    elif group == "paket":
        import parcels
        await asyncio.to_thread(parcels.scan, uid)


async def _run(turn, todo):
    uid = turn.who["id"]
    t0 = time.time()
    res = await asyncio.gather(*(asyncio.wait_for(_job(g, turn), JOB_SECONDS) for g in todo), return_exceptions=True)
    done = [g for g, r in zip(todo, res) if not isinstance(r, BaseException)]
    failed = [f"{JOBS[g][1]} ({type(r).__name__})" for g, r in zip(todo, res) if isinstance(r, BaseException)]
    now = time.time()
    _ready[uid] = {g: now for g in done}
    print(f"vorab: geholt {', '.join(JOBS[g][1] for g in done) or 'nichts'}"
          + (f" | fehlgeschlagen {', '.join(failed)}" if failed else "") + f" | {now - t0:.1f} s", flush=True)


def after(turn, said, st, calls, tr=None):
    """Called once at the end of an answer (chat.py). Starts the prefetch in the background and returns at once."""
    try:
        who = getattr(turn, "who", None)
        if not (who and getattr(turn, "own_browser", False) and getattr(turn, "private_ok", False)):
            return None
        if getattr(turn, "mcp", None):   # "Spark fragen" from another program: its question is outside text
            return None
        if not on(getattr(turn, "ccfg", None), who) or not asks_back(said):
            return None
        # "mail_list (Panel)": what the panel fetched itself in this answer (Eindeutiges direkt abrufen) counts too
        todo = groups(turn, said, st, {str(c.get("name") or "").split(" ")[0] for c in calls or []})
        if not todo:
            return None
        task = _running.get(who["id"])
        if task and not task.done():
            return None
        if tr:   # Logs → Anfragen and Zustand → Live: one step per service, under the tool's own name
            for g in todo:
                tr.step("tool", JOBS[g][0] + " (Panel)", time.time(), time.time(), panel=True, vorab=True)
        return _start(who["id"], todo, lambda: _run(turn, todo), "rueckfrage")
    except Exception as e:   # a prefetch must never break an answer
        print("vorab:", type(e).__name__, flush=True)
        return None


def used(uid, name, now=None):
    """The next answer calls a tool whose data was prefetched: logged once (to see whether it pays off)."""
    group = USES.get(name)
    got = _ready.get(uid) or {}
    if not group or group not in got:
        return False
    fresh = (now or time.time()) - got.pop(group) < KEEP_SECONDS
    if fresh:
        print(f"vorab: genutzt {JOBS[group][1]}", flush=True)
    return fresh


def _start(uid, todo, run, why):
    """One prefetch per profile at a time (run makes it), at most MAX_RUNNING on the whole Spark; returns todo or None."""
    task = _running.get(uid)
    if task and not task.done():
        return None
    for k in [k for k, v in _running.items() if v.done()]:
        _running.pop(k, None)
    if len(_running) >= MAX_RUNNING:
        print("vorab: zu viele gleichzeitig, ausgelassen", flush=True)
        return None
    print(f"vorab: start {why} {', '.join(JOBS[g][1] for g in todo)}", flush=True)
    _running[uid] = asyncio.get_running_loop().create_task(run())
    return todo


def at_question(turn, tr=None):
    """At the start of an answer (chat.py): the groups of the question go at once, beside the model's first round, so
    the tool it then calls finds its data. Never the tool the panel calls itself (intent.DIRECT)."""
    try:
        who = getattr(turn, "who", None)
        if not (who and getattr(turn, "own_browser", False) and getattr(turn, "private_ok", False)) or getattr(turn, "mcp", None):
            return None
        if not on(getattr(turn, "ccfg", None), who):
            return None
        offered = set(getattr(turn, "offered_all", set()) or set())
        _offered[who["id"]] = (time.time(), offered)
        route = getattr(turn, "route", None)
        skip = getattr(turn, "direct", None)
        todo = [g for g in (route.names if route else []) if g in JOBS and JOBS[g][0] in offered and JOBS[g][0] != skip]
        todo = list(dict.fromkeys(todo))[:MAX_JOBS]
        if not todo:
            return None
        if tr:
            for g in todo:
                tr.step("tool", JOBS[g][0] + " (Panel)", time.time(), time.time(), panel=True, vorab=True)
        return _start(who["id"], todo, lambda: _run(turn, todo), "frage")
    except Exception as e:   # a prefetch must never break an answer
        print("vorab:", type(e).__name__, flush=True)
        return None


class _Pause:
    """What _job needs of a turn, for a speaking pause (in_pause): the profile and its time zone, nothing else."""
    def __init__(self, who, tz):
        self.who, self.body = who, {"tz": tz}


def in_pause(who, groups, tz="", cfg=None, now=None):
    """While the person speaks (the live transcript at a pause, asr): the groups of the words so far (the caller asks
    intent.classify, so this module stays below the Weiche), only with the tools the profile's last answer offered
    (same rights), only reading. Nothing when there was no answer lately."""
    try:
        if not who or not on((cfg or {}).get("chat") if cfg else None, who):
            return None
        last = _offered.get(who["id"])
        now = time.time() if now is None else now
        if not last or now - last[0] > OFFER_KEEP:
            return None
        todo = [g for g in (groups or []) if g in JOBS and JOBS[g][0] in last[1]]
        todo = list(dict.fromkeys(todo))[:MAX_JOBS]
        if not todo:
            return None
        return _start(who["id"], todo, lambda: _run(_Pause(who, tz), todo), "pause")
    except Exception as e:
        print("vorab:", type(e).__name__, flush=True)
        return None
