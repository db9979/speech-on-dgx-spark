"""Tempo-Test (plan „Echtzeit-Antworten deutlich schneller“, point 1): fixed sentences go the real way of a question,
step by step timed, once with „Schneller Antwortbeginn“ (chat.prompt_cache) off and once on.

Zustand → Prüfen → „Tempo-Test“ starts it (admin, POST /api/tempo, the routes at the end of this file: only panel.py
imports this module, so it stays out of the big import cycle, test_schichten). Each sentence of SAETZE is asked as the admin's
own browser would ask it: the panel builds the request itself with the cookie of the admin's own request (the same
login, nothing more), the client "web", text and sound (speak), and the same short history VERLAUF before it. Only
reading questions: nothing is switched, sent, saved or learned that a person would not get from the same question.
The request carries the scope mark "tempo" (set only here, never by a request from outside), which

    - sets chat.prompt_cache for this one turn (chat_turn._eingang), the saved settings stay as they are,
    - keeps the answer out of the waiting times of Zustand → Prüfen (chat.note_wait fills the mark instead of
      latency.add), so real answers are measured as before.

What is kept (STATE/tempotest.json, numbers and the fixed kind of each sentence only, never the answer): per sentence and
pass the seconds of the Panel-Vorbereitung ("p"), to the first character ("f"), the tools ("w"), the first sound ("a",
from the end of the preparation, like latency.py), the end ("e"), the share read from the model's cache ("h"), the
model rounds ("r"), the seconds of each stage of the preparation (stufen()); then the median of each pass and of each
stage, and a fixed verdict (verdict()).
Logs: "tempo: start …", "tempo: fertig …", "tempo: abgebrochen …" with fixed words and numbers.
"""
import asyncio
import json
import os
import statistics
import time

from starlette.requests import Request

import chat
import chat_turn
import notaus
import quality
import wartung
from common import STATE, write_json

RESULT = os.path.join(STATE, "tempotest.json")
# (kind, sentence): the kinds are fixed words for the table; the sentences only read (weather, calendar, mail, knowledge)
SAETZE = (
    ("plaudern", "Hallo, wie geht es dir heute?"),
    ("plaudern", "Erzähl mir kurz, warum der Himmel blau ist."),
    ("plaudern", "Was meinst du, lohnt sich ein E-Auto für die Stadt?"),
    ("wetter", "Wie wird das Wetter?"),
    ("wetter", "Brauche ich am Wochenende einen Schirm?"),
    ("kalender", "Welche Termine habe ich heute?"),
    ("kalender", "Was habe ich am Donnerstag vor?"),
    ("mail", "Habe ich neue Mails?"),
    ("wissen", "Wer hat die Glühbirne erfunden?"),
    ("rechnen", "Was ist 17 mal 23?"),
)
# the same short talk before each sentence, so the model reads a history as in a real conversation
VERLAUF = (
    {"role": "user", "content": "Ich plane gerade meine Woche."},
    {"role": "assistant", "content": "Gern. Sag mir einfach, wobei ich dir helfen kann: Termine, Wetter oder Erinnerungen."},
    {"role": "user", "content": "Später vielleicht noch ein paar Fragen zum Einkaufen."},
    {"role": "assistant", "content": "Alles klar, ich bin da, wenn du so weit bist."},
)
PASSES = ("ohne", "mit")     # chat.prompt_cache off, on
TURN_S = 90                  # one sentence at most this long, then the next
KEYS = ("p", "f", "w", "a", "e", "h", "r", "ack")


def stufen():
    """The names of the stages of the panel's preparation (chat_turn.STUFEN, the one list): where "p" goes (point 7)."""
    return tuple(f.__name__.strip("_") for f in chat_turn.STUFEN)
FASTER_S = 0.3               # the verdict calls a pass faster from this many seconds of the median to the first sound
_state = {"running": False, "done": 0, "total": 0, "t0": 0.0}


def running():
    return _state["running"]


def progress():
    return {"done": _state["done"], "total": _state["total"], "seconds": round(time.time() - _state["t0"], 1)} \
        if _state["running"] else None


def last():
    try:
        with open(RESULT) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else None
    except (OSError, ValueError):
        return None


def _scope(headers, client, cache, out):
    """The request of one sentence: the admin's own login (cookie, browser name) and nothing else from outside."""
    keep = [(k, v) for k, v in headers if k in (b"cookie", b"user-agent")]
    return {"type": "http", "method": "POST", "path": "/api/chat", "query_string": b"", "headers": keep,
            "client": client, "server": ("127.0.0.1", 0), "scheme": "http",
            "tempo": {"cache": cache, "out": out}}


async def _ask(headers, client, text, cache):
    """One sentence the real way (chat.chat); its numbers, or {"fehler": word}."""
    out = {}
    data = json.dumps({"messages": list(VERLAUF) + [{"role": "user", "content": text}], "client": "web",
                       "speak": True}).encode()

    async def receive():
        return {"type": "http.request", "body": data, "more_body": False}
    t = time.time()
    got = {}
    try:
        response = await chat.chat(Request(_scope(headers, client, cache, out), receive))
        async for chunk in response.body_iterator:
            for line in (chunk.decode() if isinstance(chunk, bytes) else chunk).split("\n"):
                if not line.startswith("data:"):
                    continue
                try:
                    ev = json.loads(line[5:])
                except ValueError:
                    continue
                if ev.get("type") == "timing" and isinstance(ev.get("first_ack"), (int, float)):
                    got["ack"] = ev["first_ack"]
            if time.time() - t > TURN_S:
                return {"fehler": "zeit"}
    except Exception as e:   # a turn that failed is a result too (the next sentence still runs)
        print("tempo: satz fehler", type(e).__name__, flush=True)
        return {"fehler": "fehler"}
    m = dict(out.get("measure") or {})
    m.update(got)
    if "a" not in m:
        m["fehler"] = "ohne Ton"
    res = {k: m[k] for k in KEYS + ("fehler",) if k in m}
    st = {k: v for k, v in (out.get("stufen") or {}).items() if k in stufen() and isinstance(v, (int, float))}
    if st:
        res["stufen"] = st
    return res


def _median(rows, k):
    xs = [r[k] for r in rows if isinstance(r.get(k), (int, float))]
    return round(statistics.median(xs), 2) if xs else None


def summary(rows):
    """The median of each pass over all sentences that brought sound, and of each stage of the preparation."""
    out = {p: {k: _median([r[p] for r in rows if isinstance(r.get(p), dict)], k) for k in KEYS} for p in PASSES}
    st = [r[p]["stufen"] for r in rows for p in PASSES if isinstance(r.get(p), dict) and isinstance(r[p].get("stufen"), dict)]
    out["stufen"] = {k: _median(st, k) for k in stufen() if _median(st, k) is not None}
    return out


def verdict(summ):
    """A fixed sentence (de, en) and its level: is the pass with the cache faster to the first sound?"""
    a, b = (summ.get("ohne") or {}).get("a"), (summ.get("mit") or {}).get("a")
    if a is None or b is None:
        return {"level": "", "de": "Zu wenige Antworten mit Ton für einen Vergleich.",
                "en": "Too few answers with sound to compare."}
    d = round(a - b, 2)
    if d >= FASTER_S:
        return {"level": "ok", "on": True, "de": f"Mit Zwischenspeicher {str(d).replace('.', ',')} s schneller bis zum ersten Ton: "
                f"Einstellungen → Sprachmodell → Schneller Antwortbeginn einschalten.",
                "en": f"With the cache {d} s faster to the first sound: switch on Settings → Language model → Faster first words."}
    if d <= -FASTER_S:
        return {"level": "bad", "on": False, "de": f"Mit Zwischenspeicher {str(-d).replace('.', ',')} s langsamer: "
                f"Schneller Antwortbeginn besser aus lassen.",
                "en": f"With the cache {-d} s slower: better leave Faster first words off."}
    return {"level": "", "de": "Kaum ein Unterschied mit und ohne Zwischenspeicher.",
            "en": "Hardly any difference with and without the cache."}


async def run(headers, client):
    """All sentences, first without, then with the cache; the result goes to STATE/tempotest.json."""
    if _state["running"]:
        return
    _state.update(running=True, done=0, total=len(SAETZE) * len(PASSES), t0=time.time())
    print(f"tempo: start saetze={len(SAETZE)} durchgaenge={len(PASSES)}", flush=True)
    rows = [{"art": k, "q": q} for k, q in SAETZE]
    try:
        for p in PASSES:
            for r in rows:
                if wartung.paused("llm") or notaus.blocks("gespraech"):
                    print("tempo: abgebrochen grund=pause", flush=True)
                    return
                r[p] = await _ask(headers, client, r["q"], p == "mit")
                _state["done"] += 1
        summ = summary(rows)
        res = {"t": round(time.time()), "version": chat.app_version(), "rows": rows, "summary": summ,
               "verdict": verdict(summ)}
        await asyncio.to_thread(write_json, RESULT, res)
        print(f"tempo: fertig ohne={summ['ohne']['a']} mit={summ['mit']['a']} sekunden={round(time.time() - _state['t0'])}",
              flush=True)
    finally:
        _state["running"] = False


# ---------------------------------------------------------------- routes (Zustand → Prüfen → „Tempo-Test“)
from fastapi import APIRouter, Depends  # noqa: E402

import guard  # noqa: E402
from core import auth, json_body, spawn  # noqa: E402

router = APIRouter()


@router.get("/api/tempo", dependencies=[Depends(auth)])
def tempo_result():
    """The last result and, while it runs, how far it is."""
    return {"running": running(), "progress": progress(), "last": last()}


@router.post("/api/tempo", dependencies=[Depends(auth)])
async def tempo_now(request: Request):
    """Starts the Tempo-Test with the admin's own login (the cookie of this request, nothing else)."""
    guard.limit(request, "pruef", admin=True)
    await json_body(request, 200, lenient=True)
    if not running() and not quality.running():
        spawn(run(list(request.scope.get("headers") or []), request.scope.get("client") or ("127.0.0.1", 0)))
        await asyncio.sleep(0.1)
    return tempo_result()
