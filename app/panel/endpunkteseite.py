"""Einstellungen → Endpunkte (Dominik 2026-12-17 „1a 2b 3a 4b 5a 6b“): the admin enters for each kind of model
(endpunkte.ARTEN) the OpenAI-compatible service in the home network that serves it, optionally a key, a model name,
the SHA-256 fingerprint of its own certificate and an Ersatz; the panel checks each one with fixed rules.

Fixed rules (Richtlinie Teil 2): the address is an IP in the home network or this computer (endpunkte.basis), the
Spark's own ports never (netguard.own_service), every connection goes through netguard (HOME). What a service answers
is data: the check looks only for fixed things (the model in its list, a German answer with a fixed word, a call of
the fixed tool, a sound, a picture, a transcript with a fixed word), never does what the text says. The key never
reaches a page or a log; journal lines start with "endpunkt:" and carry the kind, fixed words and numbers only.
"""
import base64
import io
import struct
import time
import wave
import zlib

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

import common
import core
import endpunkte
import guard
import netguard
from core import admin_code, auth

router = APIRouter()

MAX_BODY = 4096
TIMEOUT = 90           # seconds for one answer of the check (a big model may load first)
LISTE_MAX = 200        # model names shown from /v1/models
BILD_MAX = 8 * 1024 * 1024
SATZ = "Antworte mit genau einem kurzen deutschen Satz: Welche Farbe hat der Himmel an einem klaren Tag?"
SATZ_WORT = "blau"
SEHEN_FRAGE = "Welche Farbe hat dieses Bild? Antworte mit einem deutschen Wort."
HOER_SATZ = "Der Himmel ist blau."
BILD_PROMPT = "Ein blauer Kreis auf weißem Grund, schlicht."
WERKZEUG = {"type": "function", "function": {
    "name": "get_time", "description": "Gibt die aktuelle Uhrzeit zurück.",
    "parameters": {"type": "object", "properties": {}, "required": []}}}
WERKZEUG_FRAGE = "Wie spät ist es? Nutze dafür das Werkzeug."
GRUND = {
    "adresse": ("Die Adresse muss so aussehen: http://192.168.178.20:11434/v1 (eine IP im Heimnetz mit Port).",
                "The address must look like this: http://192.168.178.20:11434/v1 (an IP in the home network with "
                "a port)."),
    "heimnetz": ("Nur Adressen im Heimnetz (192.168.x.x, 10.x.x.x, 172.16-31.x.x) oder dieses Gerät.",
                 "Only addresses in the home network (192.168.x.x, 10.x.x.x, 172.16-31.x.x) or this device."),
    "port": ("Dieser Port gehört zu den eigenen Diensten des Spark.", "This port belongs to the Spark's own services."),
    "art": ("Diese Art gibt es nicht.", "There is no such kind."),
    "key": ("Der Schlüssel hat Zeichen, die nicht gehen (nur sichtbare ASCII-Zeichen, höchstens 200).",
            "The key has characters that do not work (visible ASCII only, at most 200)."),
    "modell": ("Diesen Modellnamen nimmt der Spark nicht.", "The Spark does not take this model name."),
    "stimme": ("Diesen Stimmennamen nimmt der Spark nicht.", "The Spark does not take this voice name."),
    "fp": ("Der Fingerabdruck muss so aussehen: 64 Hex-Zeichen in Paaren mit Doppelpunkt (AB:CD:…), nur mit https.",
           "The fingerprint must look like this: 64 hex characters in pairs with colons (AB:CD:…), https only."),
    "ohne": ("Erst den Haupt-Endpunkt eintragen, dann den Ersatz.", "Enter the main endpoint first, then the Ersatz."),
    "unbekannt": ("Diesen Endpunkt gibt es nicht (mehr).", "This endpoint is gone."),
    "netz": ("netguard lässt diese Adresse nicht zu.", "netguard does not allow this address."),
    "erreichbar": ("Der Dienst antwortet nicht.", "The service does not answer."),
    "schluessel": ("Der Dienst will einen anderen Schlüssel.", "The service wants another key."),
    "zertifikat": ("Der Dienst zeigt kein Zertifikat (nur bei https).", "The service shows no certificate (https only)."),
    "fingerabdruck": ("Das Zertifikat des Dienstes passt nicht zum Fingerabdruck.",
                      "The service's certificate does not fit the fingerprint."),
    "fehlt": ("Der Dienst nennt dieses Modell nicht.", "The service does not list this model."),
    "satz": ("Keine passende deutsche Antwort.", "No fitting German answer."),
    "werkzeug": ("Das Modell ruft kein Werkzeug auf.", "The model does not call a tool."),
    "sehen": ("Das Modell erkennt die Farbe des Testbilds nicht.", "The model does not see the test picture's colour."),
    "ton": ("Kein Ton zurück.", "No sound came back."),
    "abschrift": ("Die Abschrift passt nicht.", "The transcript does not fit."),
    "bild": ("Kein Bild zurück.", "No picture came back."),
    "antwort": ("Die Antwort des Dienstes ist nicht lesbar.", "The service's answer is not readable."),
}


def _fehler(wort, lang="de"):
    raise HTTPException(400, GRUND.get(wort, GRUND["antwort"])[1 if lang == "en" else 0])


def _art(art, lang):
    if art not in endpunkte.ARTEN:
        _fehler("art", lang)
    return art


def _roh(art, ersatz):
    """The stored entry itself (address, key, model, fingerprint, pem) or None; helfer/sehen without an own
    address check the Sprachmodell's address with their own model name."""
    alle = endpunkte.stand()
    e = alle.get(art)
    if ersatz:
        return (e or {}).get("ersatz") if e else None
    if art in endpunkte.WIE_LLM and not (e or {}).get("url"):
        llm = alle.get("llm")
        if not llm:
            return None
        return dict({k: v for k, v in llm.items() if k in ("url", "key", "fp", "pem")}, modell=(e or {}).get("modell", ""))
    return e


def _darf(url):
    """The Spark's own services are never an endpoint, and netguard must allow the address (HOME)."""
    ip, port = endpunkte.ip_port(url)
    if netguard.own_service(ip, port):
        raise endpunkte.Fehler("port")
    if netguard.allowed(ip, port, netguard.HOME) is not None:
        raise endpunkte.Fehler("netz")


def _pem(e):
    """For an endpoint with a fingerprint: the certificate it shows now, when it fits (else Fehler)."""
    if not e.get("fp"):
        return None
    pem = endpunkte.zertifikat_holen(e["url"])
    if not pem:
        raise endpunkte.Fehler("zertifikat")
    if endpunkte.fingerabdruck(pem) != e["fp"]:
        raise endpunkte.Fehler("fingerabdruck")
    return pem


def _client(e, timeout, pem=None):
    """A client to exactly this endpoint: netguard HOME, the key only in the header, a pinned certificate when set."""
    _darf(e["url"])
    hdrs = {"Authorization": f"Bearer {e['key']}"} if e.get("key") else {}
    verify = common.pinned_context(pem) if e.get("fp") else True
    return netguard.client(netguard.HOME, headers=hdrs, timeout=httpx.Timeout(timeout, connect=5),
                           follow_redirects=False, verify=verify, max_bytes=BILD_MAX * 2)


def _wort(e):
    """A fixed word for what went wrong on the way to the service."""
    if isinstance(e, endpunkte.Fehler):
        return str(e)
    if isinstance(e, httpx.HTTPStatusError):
        return "schluessel" if e.response.status_code in (401, 403) else "antwort"
    if isinstance(e, netguard.Blocked):
        return "netz"
    if isinstance(e, httpx.HTTPError):
        return "erreichbar"
    return "antwort"


async def _modelle(c, e):
    r = await c.get(e["url"] + "/models")
    r.raise_for_status()
    data = r.json().get("data")
    if not isinstance(data, list):
        raise ValueError("data")
    return sorted({str(m.get("id")) for m in data
                   if isinstance(m, dict) and endpunkte.MODELL.match(str(m.get("id")))})[:LISTE_MAX]


def _text(d):
    return str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "")


def _tool_called(d):
    calls = ((d.get("choices") or [{}])[0].get("message") or {}).get("tool_calls") or []
    return any(isinstance(x, dict) and (x.get("function") or {}).get("name") == "get_time" for x in calls)


def testbild():
    """A tiny PNG, plain blue (16 x 16), made here: no file, no outside content."""
    zeile = b"\x00" + b"\x20\x40\xe0" * 16
    roh = zeile * 16

    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, 16, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(roh)) + chunk(b"IEND", b""))


def stille_wav(sekunden=1.0, rate=16000):
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(rate * sekunden))
    return buf.getvalue()


def _ton(data):
    """Looks like sound: a WAV/MP3/OGG/FLAC header, or enough raw PCM."""
    return isinstance(data, (bytes, bytearray)) and len(data) > 1000 and (
        data[:4] in (b"RIFF", b"OggS", b"fLaC") or data[:3] == b"ID3" or data[:2] in (b"\xff\xfb", b"\xff\xf3")
        or len(data) > 8000)


async def _llm(c, e, modell, mit_werkzeug):
    zahlen = {}
    t0 = time.monotonic()
    r = await c.post(e["url"] + "/chat/completions", json={
        "model": modell, "max_tokens": 200, "temperature": 0, "stream": False,
        "messages": [{"role": "user", "content": SATZ}]})
    r.raise_for_status()
    s = time.monotonic() - t0
    d = r.json()
    n = int(((d.get("usage") or {}).get("completion_tokens")) or 0)
    zahlen = {"ms": int(s * 1000), "tok_s": round(n / s, 1) if n and s > 0 else None}
    if SATZ_WORT not in _text(d).lower():
        return "satz", zahlen
    if mit_werkzeug:
        r = await c.post(e["url"] + "/chat/completions", json={
            "model": modell, "max_tokens": 300, "temperature": 0.1, "stream": False, "tools": [WERKZEUG],
            "tool_choice": "auto", "messages": [{"role": "user", "content": WERKZEUG_FRAGE}]})
        r.raise_for_status()
        if not _tool_called(r.json()):
            return "werkzeug", zahlen
    return "", zahlen


async def _sehen(c, e, modell):
    url = "data:image/png;base64," + base64.b64encode(testbild()).decode()
    t0 = time.monotonic()
    r = await c.post(e["url"] + "/chat/completions", json={
        "model": modell, "max_tokens": 50, "temperature": 0, "stream": False,
        "messages": [{"role": "user", "content": [{"type": "text", "text": SEHEN_FRAGE},
                                                  {"type": "image_url", "image_url": {"url": url}}]}]})
    r.raise_for_status()
    return ("" if SATZ_WORT in _text(r.json()).lower() else "sehen"), {"ms": int((time.monotonic() - t0) * 1000)}


async def _tts(c, e, modell):
    """A fixed sentence as WAV; and the voices the service names (GET /audio/voices, if it has one)."""
    body = {"input": HOER_SATZ, "response_format": "wav"}
    if modell:
        body["model"] = modell
    if e.get("stimme"):
        body["voice"] = e["stimme"]
    t0 = time.monotonic()
    r = await c.post(e["url"] + "/audio/speech", json=body)
    r.raise_for_status()
    zahlen = {"ms": int((time.monotonic() - t0) * 1000)}
    if not _ton(r.content):
        return "ton", zahlen, None
    stimmen = None
    try:
        v = await c.get(e["url"] + "/audio/voices")
        if v.status_code == 200:
            d = v.json()
            liste = d.get("voices") if isinstance(d, dict) else d
            if isinstance(liste, list):
                names = [str(x.get("id") or x.get("name") if isinstance(x, dict) else x) for x in liste]
                stimmen = [n for n in names if endpunkte.STIMME.match(n)][:endpunkte.STIMMEN_MAX]
    except (httpx.HTTPError, ValueError, TypeError, AttributeError):
        stimmen = None
    return "", zahlen, stimmen


async def _asr(c, e, modell):
    """The fixed sentence spoken by the Sprachausgabe (when one is set) must come back with its fixed word; without a
    Sprachausgabe a second of silence must come back as a readable transcript."""
    audio, wort = None, ""
    try:
        import sprachweg
        async with httpx.AsyncClient(timeout=httpx.Timeout(60, connect=5)) as tc:
            body = {"input": HOER_SATZ, "response_format": "wav"}
            m = endpunkte.modell("tts")
            if m:
                body["model"] = m
            r = await tc.post(sprachweg.tts_url(), json=body, headers=endpunkte.headers("tts"))
            if r.status_code == 200 and r.content[:4] == b"RIFF":
                audio, wort = r.content, SATZ_WORT
    except (httpx.HTTPError, ImportError, OSError, ValueError):
        audio = None
    form = {"response_format": "json", "language": "de"}
    if modell:
        form["model"] = modell
    t0 = time.monotonic()
    r = await c.post(e["url"] + "/audio/transcriptions", data=form,
                     files={"file": ("probe.wav", audio or stille_wav(), "audio/wav")})
    r.raise_for_status()
    zahlen = {"ms": int((time.monotonic() - t0) * 1000)}
    text = r.json().get("text")
    if not isinstance(text, str):
        return "antwort", zahlen
    return ("" if wort in text.lower() else "abschrift"), zahlen


async def _bild(c, e, modell):
    body = {"prompt": BILD_PROMPT, "n": 1, "size": "256x256", "response_format": "b64_json"}
    if modell:
        body["model"] = modell
    t0 = time.monotonic()
    r = await c.post(e["url"] + "/images/generations", json=body)
    r.raise_for_status()
    zahlen = {"ms": int((time.monotonic() - t0) * 1000)}
    try:
        raw = base64.b64decode(str((r.json().get("data") or [{}])[0].get("b64_json") or ""), validate=False)
    except (ValueError, TypeError, AttributeError, IndexError):
        return "bild", zahlen
    ok = raw[:8] == b"\x89PNG\r\n\x1a\n" or raw[:3] == b"\xff\xd8\xff" or raw[:4] == b"RIFF"
    return ("" if ok else "bild"), zahlen


async def _musik(c, e):
    t0 = time.monotonic()
    r = await c.get(e["url"][:-3] + "/health")
    r.raise_for_status()
    return "", {"ms": int((time.monotonic() - t0) * 1000)}


async def pruefen(art, e, modell):
    """The panel's own check of one endpoint (fixed rules). Returns (word or "", numbers, voices or None, pem)."""
    zahlen, stimmen, pem = {}, None, None
    try:
        pem = _pem(e)
        async with _client(e, TIMEOUT, pem) as c:
            if art in ("llm", "helfer", "sehen"):
                namen = await _modelle(c, e)
                if modell and modell not in namen:
                    return "fehlt", zahlen, None, pem
                modell = modell or (namen[0] if namen else "")
                if art == "sehen":
                    wort, zahlen = await _sehen(c, e, modell)
                else:
                    wort, zahlen = await _llm(c, e, modell, art == "llm")
            elif art == "tts":
                wort, zahlen, stimmen = await _tts(c, e, modell)
            elif art == "asr":
                wort, zahlen = await _asr(c, e, modell)
            elif art == "bild":
                wort, zahlen = await _bild(c, e, modell)
            else:
                wort, zahlen = await _musik(c, e)
    except (httpx.HTTPError, netguard.Blocked, endpunkte.Fehler, ValueError, KeyError, TypeError,
            AttributeError, IndexError) as x:
        return _wort(x), zahlen, None, pem
    return wort, zahlen, stimmen, pem


def _seite():
    return {"arten": endpunkte.zeigen(), "weg_s": endpunkte.GONE}


def _ersatz(body):
    return body.get("ersatz") is True


@router.get("/api/admin/endpunkte", dependencies=[Depends(auth)])
def liste(request: Request):
    """Every kind with its endpoint and Ersatz: address, model, voices, whether a key is set (never the key)."""
    guard.limit(request, "endpunkte", None, True)
    return _seite()


@router.put("/api/admin/endpunkte", dependencies=[Depends(auth), Depends(admin_code)])
async def speichern(request: Request, lang: str = "de"):
    """Sets one endpoint: art, ersatz, url, key (absent keeps it, "" deletes it), modell, stimme, fp."""
    guard.limit(request, "endpunkte", None, True)
    body = await core.json_body(request, MAX_BODY)
    art = _art(str(body.get("art") or ""), lang)
    try:
        url = str(body.get("url") or "").strip()
        if url:
            _darf(endpunkte.basis(url))
        endpunkte.speichern(art, url, body["key"] if isinstance(body.get("key"), str) else None,
                            modell=body.get("modell") or "", stimme=body.get("stimme") or "",
                            stimmen=body.get("stimmen") if isinstance(body.get("stimmen"), list) else
                            (_roh(art, _ersatz(body)) or {}).get("stimmen"),
                            fp=body.get("fp") or "", ersatz=_ersatz(body))
    except endpunkte.Fehler as x:
        print(f"endpunkt: {art} speichern abgelehnt {x}", flush=True)
        _fehler(str(x), lang)
    print(f"endpunkt: {art}{' ersatz' if _ersatz(body) else ''} gespeichert", flush=True)
    guard.log("endpunkte", detail=f"{art}{' Ersatz' if _ersatz(body) else ''} gespeichert")
    return _seite()


@router.delete("/api/admin/endpunkte/{art}", dependencies=[Depends(auth), Depends(admin_code)])
def loeschen(art: str, request: Request, ersatz: bool = False, lang: str = "de"):
    """The endpoint (with its Ersatz) or only the Ersatz is gone, with its key."""
    guard.limit(request, "endpunkte", None, True)
    art = _art(art, lang)
    try:
        endpunkte.loeschen(art, ersatz)
    except endpunkte.Fehler as x:
        print(f"endpunkt: {art} loeschen {x}", flush=True)
        _fehler(str(x), lang)
    print(f"endpunkt: {art}{' ersatz' if ersatz else ''} geloescht", flush=True)
    guard.log("endpunkte", detail=f"{art}{' Ersatz' if ersatz else ''} gelöscht")
    return _seite()


@router.post("/api/admin/endpunkte/modelle", dependencies=[Depends(auth)])
async def modelle(request: Request, lang: str = "de"):
    """The model names the endpoint lists itself, to pick one."""
    guard.limit(request, "endpunkte", None, True)
    body = await core.json_body(request, MAX_BODY)
    art = _art(str(body.get("art") or ""), lang)
    e = _roh(art, _ersatz(body))
    if not e:
        _fehler("unbekannt", lang)
    try:
        pem = _pem(e)
        async with _client(e, 15, pem) as c:
            names = await _modelle(c, e)
    except Exception as x:   # noqa: BLE001 - every way it fails is one fixed word
        print(f"endpunkt: {art} liste {_wort(x)}", flush=True)
        _fehler(_wort(x), lang)
    print(f"endpunkt: {art} liste {len(names)}", flush=True)
    return {"modelle": names}


@router.post("/api/admin/endpunkte/zertifikat", dependencies=[Depends(auth)])
async def zertifikat(request: Request, lang: str = "de"):
    """The SHA-256 fingerprint of the certificate an https address shows now, for the admin to compare with the one
    the service itself names (nothing is trusted by this; pinning needs the fingerprint saved and the check)."""
    guard.limit(request, "endpunkte", None, True)
    body = await core.json_body(request, MAX_BODY)
    try:
        base = endpunkte.basis(body.get("url"))
        _darf(base)
    except endpunkte.Fehler as x:
        print(f"endpunkt: zertifikat {x}", flush=True)
        _fehler(str(x), lang)
    if not base.startswith("https:"):
        _fehler("zertifikat", lang)
    import asyncio
    pem = await asyncio.to_thread(endpunkte.zertifikat_holen, base)
    fp = endpunkte.fingerabdruck(pem) if pem else ""
    print(f"endpunkt: zertifikat {'gelesen' if fp else 'keines'}", flush=True)
    if not fp:
        _fehler("zertifikat", lang)
    return {"fp": fp}


@router.post("/api/admin/endpunkte/pruefen", dependencies=[Depends(auth), Depends(admin_code)])
async def pruefen_route(request: Request, lang: str = "de"):
    """The check on exactly this address and model; passed: the endpoint counts as checked (endpunkte.geprueft),
    a fitting certificate is kept for the pin, the voices of a Sprachausgabe are filled in."""
    guard.limit(request, "endpunkte", None, True)
    body = await core.json_body(request, MAX_BODY)
    art = _art(str(body.get("art") or ""), lang)
    ersatz = _ersatz(body)
    e = _roh(art, ersatz)
    if not e:
        _fehler("unbekannt", lang)
    modell = str(body.get("modell") if isinstance(body.get("modell"), str) else e.get("modell") or "")
    if modell and not endpunkte.MODELL.match(modell):
        _fehler("modell", lang)
    wort, zahlen, stimmen, pem = await pruefen(art, e, modell)
    if wort:
        print(f"endpunkt: {art}{' ersatz' if ersatz else ''} pruefung {wort}", flush=True)
        _fehler(wort, lang)
    try:
        if stimmen and art == "tts":
            endpunkte.speichern(art, e["url"], None, modell=e.get("modell", ""), stimme=e.get("stimme", ""),
                                stimmen=stimmen, fp=e.get("fp", ""), ersatz=ersatz)
        if art not in endpunkte.WIE_LLM or ersatz or art in endpunkte.stand():
            endpunkte.geprueft(art, ersatz, modell=modell or None,
                               pem=pem if (ersatz or (endpunkte.stand().get(art) or {}).get("url")) else None)
    except endpunkte.Fehler as x:
        print(f"endpunkt: {art} pruefung {x}", flush=True)
        _fehler(str(x), lang)
    print(f"endpunkt: {art}{' ersatz' if ersatz else ''} geprueft {zahlen.get('ms', 0)} ms", flush=True)
    guard.log("endpunkte", detail=f"{art}{' Ersatz' if ersatz else ''} geprüft")
    return _seite() | {"zahlen": zahlen}
