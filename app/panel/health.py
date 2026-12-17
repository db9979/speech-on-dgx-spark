"""Stability: a live check of the real services (LLM answers, TTS speaks, ASR understands what TTS said) and the
warnings every admin page shows on top.

The models run behind the endpoints of Einstellungen → Endpunkte (endpunkte.py looks at them every few seconds and
says when one is gone); this computer's memory, heat and disk are the card of Zustand → Überblick → Rechner
(rechnerblick.py).

Live check: after an update (and on request) the real services are tried once (LLM, its tool choice,
web search when switched on, TTS, ASR); the result is in
STATE/livecheck.json and on the page Zustand → Prüfen.
"""
import asyncio
import json
import os
import re
import sys
import time

import httpx

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import guard  # noqa: E402
import features  # noqa: E402
import schwachstellen_stand  # noqa: E402
import llm  # noqa: E402
import sprachweg  # noqa: E402
from common import STATE, load_config, write_json  # noqa: E402
from core import app_version  # noqa: E402
import verbrauch  # noqa: E402

READY_ARTEN = ("llm", "asr", "tts")   # ready(): the endpoints the live check needs


# ---------------------------------------------------------------- live check
LIVE_FILE = os.path.join(STATE, "livecheck.json")
LIVE_SENTENCE = "Heute ist ein schöner Tag, und der Spark spricht wieder."


class _Fehlt(Exception):
    """No endpoint for the language model: the step is skipped, not failed."""
_live_lock = asyncio.Lock()


CHECK_TOOL = {"type": "function", "function": {
    "name": "get_time", "description": "Gibt die aktuelle Uhrzeit zurück.",
    "parameters": {"type": "object", "properties": {}}}}


def tool_called(data):
    """(ok, detail) for the tool step of the live check: did the model call get_time?"""
    try:
        msg = data["choices"][0]["message"]
    except (TypeError, KeyError, IndexError):
        return False, "keine verwertbare Antwort"
    names = [str((x.get("function") or {}).get("name")) for x in msg.get("tool_calls") or [] if isinstance(x, dict)]
    if "get_time" in names:
        return True, "ruft das Werkzeug auf"
    if names:
        return False, "falsches Werkzeug: " + ", ".join(names)[:80]
    return False, "antwortet ohne Werkzeug (kann der Endpunkt Werkzeuge aufrufen?)"


def last_live():
    try:
        with open(LIVE_FILE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def _words(text):
    return set(re.findall(r"\w+", (text or "").lower()))


def heard_share(text):
    """How many of LIVE_SENTENCE's words came back (0 to 1), fixed words, no model."""
    want = _words(LIVE_SENTENCE)
    return len(want & _words(text)) / len(want)


async def livecheck(reason="manual"):
    """LLM, TTS and ASR once, with times; returns and stores the result. A kind without an endpoint is skipped."""
    if _live_lock.locked():
        return last_live()
    async with _live_lock:
        cfg = load_config()
        steps = []
        async with httpx.AsyncClient(timeout=httpx.Timeout(180, connect=5)) as c:
            # LLM
            t0 = time.time()
            ccfg = cfg.get("chat", {})
            try:
                if not llm.eingerichtet():
                    raise _Fehlt()
                headers = llm.headers()
                model = await llm.model(c, ccfg, headers)
                r = await c.post(llm.url(), headers=headers, json={
                    "model": model, "max_tokens": 200, "stream": False,
                    "messages": [{"role": "user", "content": "Antworte nur mit dem Wort OK."}]})
                verbrauch.response("Dienst prüfen", r)
                ok = r.status_code == 200
                text = (r.json()["choices"][0]["message"].get("content") or "").strip() if ok else r.text[:200]
                steps.append({"name": "llm", "ok": ok, "seconds": round(time.time() - t0, 2),
                              "detail": ((llm.known_model() or model) + ": " + text[:80]) if ok else f"HTTP {r.status_code}: {text}"})
            except _Fehlt:
                steps.append({"name": "llm", "ok": None, "seconds": 0, "detail": "skipped: no endpoint"})
            except Exception as e:
                steps.append({"name": "llm", "ok": False, "seconds": round(time.time() - t0, 2),
                              "detail": f"{type(e).__name__}: {e}"[:200]})
            # Tool choice: does the model call a tool when it has to? (the assistant's calendar, mail,
            # smart home and search all rest on this; a model or parser change can break it silently)
            if steps[-1]["ok"]:
                t0 = time.time()
                try:
                    r = await c.post(llm.url(), headers=headers, json={
                        "model": model, "max_tokens": 300, "stream": False, "temperature": 0.1,
                        "chat_template_kwargs": {"enable_thinking": False},
                        "tools": [CHECK_TOOL], "tool_choice": "auto",
                        "messages": [{"role": "user", "content": "Wie spät ist es? Nutze dafür das Werkzeug."}]})
                    verbrauch.response("Dienst prüfen", r)
                    ok, detail = tool_called(r.json() if r.status_code == 200 else None)
                    steps.append({"name": "tools", "ok": ok, "seconds": round(time.time() - t0, 2),
                                  "detail": detail if r.status_code == 200 else f"HTTP {r.status_code}"})
                except Exception as e:
                    steps.append({"name": "tools", "ok": False, "seconds": round(time.time() - t0, 2),
                                  "detail": type(e).__name__})
            # Web search: SearXNG answers and pages can be read (only when it is switched on)
            if ccfg.get("search") and ccfg.get("search_url"):
                t0 = time.time()
                try:
                    from chat import web_search
                    _, sources = await asyncio.wait_for(web_search(c, ccfg, "Wetter Deutschland heute"), 60)
                    steps.append({"name": "search", "ok": bool(sources), "seconds": round(time.time() - t0, 2),
                                  "detail": f"{len(sources)} Treffer" if sources else "keine Treffer"})
                except Exception as e:
                    steps.append({"name": "search", "ok": False, "seconds": round(time.time() - t0, 2),
                                  "detail": type(e).__name__})
            # TTS
            audio = None
            if sprachweg.endpunkte.eingerichtet("tts"):
                t0 = time.time()
                try:
                    code, audio, secs = await sprachweg.probe_wav(c, LIVE_SENTENCE)
                    steps.append({"name": "tts", "ok": audio is not None, "seconds": round(time.time() - t0, 2),
                                  "detail": f"{secs:.1f} s Audio" if audio is not None else f"HTTP {code}"})
                except Exception as e:
                    steps.append({"name": "tts", "ok": False, "seconds": round(time.time() - t0, 2),
                                  "detail": f"{type(e).__name__}: {e}"[:200]})
            # ASR: does it understand what TTS said?
            if sprachweg.endpunkte.eingerichtet("asr"):
                t0 = time.time()
                if audio is None:
                    steps.append({"name": "asr", "ok": None, "seconds": 0, "detail": "skipped: no audio from TTS"})
                else:
                    try:
                        code, text = await sprachweg.probe_text(c, audio)
                        share = heard_share(text)
                        steps.append({"name": "asr", "ok": code == 200 and share >= 0.6,
                                      "seconds": round(time.time() - t0, 2),
                                      "detail": f"„{text[:100]}“ ({round(share * 100)} % der Wörter)" if code == 200
                                      else f"HTTP {code}"})
                    except Exception as e:
                        steps.append({"name": "asr", "ok": False, "seconds": round(time.time() - t0, 2),
                                      "detail": f"{type(e).__name__}: {e}"[:200]})
        res = {"t": int(time.time()), "version": app_version(), "reason": reason,
               "ok": all(s["ok"] is not False for s in steps), "steps": steps}
        try:
            write_json(LIVE_FILE, res, ensure_ascii=False, mode=0o644)
        except OSError as e:
            print("livecheck:", e, flush=True)
        if not res["ok"]:
            guard.log("livecheck_failed", who="livecheck",
                      detail="; ".join(f"{s['name']}: {s['detail']}" for s in steps if s["ok"] is False))
        return res


def _bereit():
    """Every set endpoint of READY_ARTEN answered its last look (endpunkte.STATUS)."""
    import endpunkte
    for art in READY_ARTEN:
        e = endpunkte.eintrag(art)
        if e is not None and not (endpunkte.STATUS.get(e["url"]) or {}).get("ok"):
            return False
    return True


async def ready(cfg=None, minutes=20):
    """Waits until the set endpoints of the language model, the speech recognition and the speech output answer (or
    the time is up)."""
    end = time.time() + minutes * 60
    while time.time() < end:
        if _bereit():
            return True
        await asyncio.sleep(15)
    return False


def after_update_due(progress):
    """True when an update finished recently and this version has not been checked yet."""
    last = last_live() or {}
    return bool(progress and progress.get("done") and progress.get("ok")
                and time.time() - (progress.get("updated") or 0) < 3600 and last.get("version") != app_version())


# ---------------------------------------------------------------- what the page shows on top
ALERTS_S = 10   # alerts_cached: screens that ask every second (Steuerzentrale, the case's display)
_alerts_kept = {"t": 0.0, "a": []}


def alerts_cached(now=None):
    """alerts() at most every ALERTS_S seconds, for the screens that redraw every second (schirm.py, gehaeuse.py);
    a failing look keeps the last answer."""
    now = time.time() if now is None else now
    if not 0 <= now - _alerts_kept["t"] <= ALERTS_S:
        try:
            _alerts_kept["a"] = alerts()
        except Exception as e:   # noqa: BLE001 - a screen never fails because of a hint
            print("zustand: hinweise", type(e).__name__, flush=True)
        _alerts_kept["t"] = now
    return _alerts_kept["a"]


def alerts():
    out = endpunkt_alerts()
    live = last_live()
    if live and not live.get("ok") and time.time() - live["t"] < 86400:
        bad = ", ".join(s["name"].upper() for s in live["steps"] if s["ok"] is False)
        out.append({"kind": "livecheck", "level": "bad", "go": "Zustand → Prüfen → Funktionsprüfung", "text": f"Funktionsprüfung fehlgeschlagen: {bad}."})
    out += quality_alert()
    import latency
    slow = latency.summary()["warn"]
    if slow:
        import tracelog   # where the time goes, per request; without the recording: the switch for it
        out.append({"kind": "latency", "level": "warn", "text": slow,
                    "go": "Zustand → Logs → Anfragen" if tracelog.on() else "Einstellungen → Spark → Betrieb → Anfragen verfolgen"})
    import telegram
    out += telegram.alert()
    import dienstwacht
    out += dienstwacht.alerts()      # a service the Dienst-Wächter sees gone: what does not work
    import rechnerblick
    out += rechnerblick.alerts()     # this computer: heat, power, memory, disk
    import berater
    out += berater.alerts()          # proposals of the Einstellungs-Assistent waiting (level info: not a warning)
    import praxistest
    out += praxistest.alerts()       # points of the hands-on test still open (level info, Zustand → Praxistest)
    import rundlauf
    out += rundlauf.alerts()         # the round trip through the endpoints: the step that hakt, a step much slower
    out += guard.alerts()            # the change log changed afterwards (its chain breaks, guard.chain_daily)
    import loopwacht
    out += loopwacht.alerts()        # the panel's loop stood still (Hänge-Wächter): for an hour after it
    import siegel
    out += siegel.alerts()           # memory or conversations sealed with another key (set aside), or no cryptography
    import entwickelnseite
    out += entwickelnseite.alerts()  # local changes refused at an update or an install: the running version stayed
    import systemupdates
    out += systemupdates.alerts()    # security updates waiting, a restart needed (System-Updates)
    out += schwachstellen_stand.hinweise(features.admin_on("schwachstellen"))   # a critical or high hole
    return out


def endpunkt_alerts():
    """A set endpoint that does not answer (endpunkte.weg), or none set for the language model: fixed sentences with
    the way to Einstellungen → Endpunkte (never an address)."""
    import endpunkte
    out = []
    if not endpunkte.eingerichtet("llm"):
        out.append({"kind": "endpunkt", "level": "warn", "go": "Einstellungen → Endpunkte",
                    "text": "Für das Sprachmodell ist noch kein Endpunkt eingetragen: der Spark kann nicht antworten."})
    for art in endpunkte.ARTEN:
        if endpunkte.weg(art):
            out.append({"kind": "endpunkt", "level": "bad", "go": "Einstellungen → Endpunkte",
                        "text": f"Der Endpunkt {endpunkte.NAMEN[art][0]} antwortet seit über {endpunkte.GONE} s nicht"
                                + (", der Ersatz übernimmt." if (endpunkte.stand().get(art) or {}).get("ersatz") else ".")})
    return out


def quality_alert():
    """Questions of the quality test that passed in the run before and fail now (quality.py history):
    shown on every admin page for a week, so a worse model or update does not go unnoticed."""
    import quality
    res = quality.last()
    if not res or not res.get("cases") or time.time() - res.get("t", 0) > 7 * 86400:
        return []
    new = [x["q"] for x in res["cases"] if x.get("new")]
    if not new:
        return []
    return [{"kind": "quality", "level": "warn", "go": "Zustand → Prüfen → Qualitätstest",
             "text": f"Qualitätstest: {len(new)} Frage(n) neu kaputt, z. B. „{new[0][:80]}“ "
                     "(Zustand → Prüfen → Qualitätstest)."}]
