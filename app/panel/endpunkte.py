"""Endpunkte (Dominik 2026-12-17 „1a 2b 3a 4b 5a 6b“): every model the assistant uses comes from an OpenAI-compatible
service in the home network that the admin enters under Einstellungen → Endpunkte, one per kind (ARTEN):

    llm     Sprachmodell     OpenAI chat API (tools, streaming)
    helfer  Hilfsmodell      a second model for short background jobs; without an own address the Sprachmodell's
    sehen   Sehen            pictures in a question (image_url); without an own address the Sprachmodell's
    asr     Spracherkennung  /v1/audio/transcriptions
    tts     Sprachausgabe    /v1/audio/speech (a voice by its name, the service's own list)
    bild    Bilder           /v1/images/generations and /v1/images/edits
    musik   Musik            the Spark's own music protocol (/v1/musik …), there is no OpenAI standard for music

Fixed rules, the panel decides (Richtlinie Teil 2):
- an address is http(s)://<IP>:<port>/v1 with an IP in the home network or this computer (basis): never a name, so no
  name can point elsewhere later; netguard.allowed (HOME) is asked again at every use (url), which also refuses the
  panel's own ports (netguard.own_service);
- https with an own certificate: the admin enters its SHA-256 fingerprint, the check fetches the certificate and
  keeps it only when the fingerprint fits (pem); from then on exactly that certificate is trusted (common.pinned_context
  through the mounts of common._pin_models), else https checks the usual way;
- a key is kept only here (STATE/endpunkte.json, 0600), never in the configuration, on a page, in a log or a backup in
  plain text; a page sees only whether one is set;
- each kind may have an Ersatz, another endpoint, used only while the main one has not answered for GONE seconds (weg,
  from the look every LOOK_S seconds in tick); for asr/tts this computer can stand in as well (Parakeet and Pi-Stimme,
  their own admin switches, notbetrieb.py), url then points there;
- "geprueft" holds the signature of address and model the panel's own check passed with (endpunkteseite.pruefen); a
  change of either needs the check again; an unchecked endpoint is still used (the admin entered it), the page shows
  it as „nicht geprüft“.

Nothing set: the kind is missing (NichtEingerichtet, an httpx.ConnectError so every caller's error path holds) and the
assistant says so with its fixed sentences. Journal lines start with "endpunkt:" and carry the kind, fixed words and
numbers only, never an address with its key or a text.
"""
import hashlib
import ipaddress
import os
import re
import threading
import time
from urllib.parse import urlsplit

import httpx

import common
from common import STATE, read_json, write_json

# set by the modules above this one when they load (no import upwards, test_schichten): netguard.allowed for the home
# network check at every use (unset: every address is refused, fail closed) and stufe.headers for the stand-in's stage
PRUEFEN = None
STUFE_KOPF = None

DATEI = os.path.join(STATE, "endpunkte.json")
ARTEN = ("llm", "helfer", "sehen", "asr", "tts", "bild", "musik")
NAMEN = {"llm": ("Sprachmodell", "Language model"), "helfer": ("Hilfsmodell", "Helper model"),
         "sehen": ("Sehen", "Vision"), "asr": ("Spracherkennung", "Speech recognition"),
         "tts": ("Sprachausgabe", "Speech output"), "bild": ("Bilder", "Pictures"), "musik": ("Musik", "Music")}
WIE_LLM = ("helfer", "sehen")       # without an own address they use the Sprachmodell's address and key
MODELL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,127}$")     # Ollama "qwen3:30b-a3b", LM Studio "org/model"
STIMME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._ -]{0,63}$")
KEY = re.compile(r"^[\x21-\x7e]{1,200}$")
FP = re.compile(r"^[0-9A-F]{2}(:[0-9A-F]{2}){31}$")
STIMMEN_MAX = 60
GONE = 30            # seconds without an answer before the Ersatz takes over (and the assistant says it is missing)
LOOK_S = 15          # seconds between two looks at every endpoint
LOOK_TIMEOUT = 5
_lock = threading.Lock()
STATUS = {}          # base address -> {"ok", "t", "ok_t", "ms"}: the last looks, in memory, never a key or a text


class Fehler(ValueError):
    """A fixed word the page turns into a sentence (endpunkteseite.GRUND)."""


class NichtEingerichtet(httpx.ConnectError):
    """The kind has no endpoint (or netguard refuses it): every caller's httpx error path holds."""


def basis(url):
    """The endpoint's address as http(s)://<ip>:<port>/v1; an IP in the home network or this computer, a port."""
    try:
        u = urlsplit(str(url or "").strip())
        port = u.port
        ip = ipaddress.ip_address(u.hostname or "")
    except ValueError:
        raise Fehler("adresse")
    if u.scheme not in ("http", "https") or not port or u.username or u.password or u.query or u.fragment:
        raise Fehler("adresse")
    if u.path.rstrip("/") not in ("", "/v1"):
        raise Fehler("adresse")
    if not (ip.is_private or ip.is_loopback) or ip.is_link_local or ip.is_multicast or ip.is_unspecified:
        raise Fehler("heimnetz")
    host = f"[{ip}]" if ip.version == 6 else str(ip)
    return f"{u.scheme}://{host}:{port}/v1"


def ip_port(base):
    u = urlsplit(base)
    return u.hostname, u.port


def sig(e):
    """What the check vouches for: exactly this address and this model."""
    return hashlib.sha256(f"{e.get('url', '')}|{e.get('modell', '')}".encode()).hexdigest()[:16]


def _eintrag_gut(e, art):
    try:
        if not isinstance(e, dict) or basis(e.get("url")) != e.get("url"):
            return False
    except Fehler:
        return False
    st = e.get("stimmen", [])
    return ((not e.get("modell") or MODELL.match(str(e["modell"])))
            and (not e.get("key") or KEY.match(str(e["key"])))
            and (not e.get("stimme") or (art == "tts" and STIMME.match(str(e["stimme"]))))
            and isinstance(st, list) and len(st) <= STIMMEN_MAX and all(STIMME.match(str(s)) for s in st)
            and (not e.get("fp") or FP.match(str(e["fp"])))
            and isinstance(e.get("pem", ""), str))


def _wie_llm_gut(e):
    """helfer/sehen without an own address: only the model name (the Sprachmodell's address and key)."""
    return isinstance(e, dict) and not e.get("url") and (not e.get("modell") or MODELL.match(str(e["modell"])))


def stand(path=None):
    """{art: {"url", "key", "modell", "stimme", "stimmen", "fp", "pem", "geprueft", "ersatz": {...}}};
    a broken entry is left out."""
    d = read_json(path or DATEI, {})
    d = d if isinstance(d, dict) else {}
    out = {}
    for art in ARTEN:
        e = d.get(art)
        if not isinstance(e, dict):
            continue
        if not (_eintrag_gut(e, art) or (art in WIE_LLM and _wie_llm_gut(e))):
            continue
        e = dict(e)
        er = e.get("ersatz")
        if not (isinstance(er, dict) and _eintrag_gut(er, art)):
            e.pop("ersatz", None)
        out[art] = e
    return out


def _schreiben(d, path=None):
    write_json(path or DATEI, d, indent=1)
    try:
        os.chmod(path or DATEI, 0o600)
    except OSError:
        pass


def _roh(path=None):
    d = read_json(path or DATEI, {})
    return d if isinstance(d, dict) else {}


def speichern(art, url, key=None, modell="", stimme="", stimmen=None, fp="", ersatz=False, path=None):
    """Sets the endpoint of a kind (ersatz: its Ersatz); key None keeps the stored one, "" deletes it. url "" for
    helfer/sehen: the Sprachmodell's address with an own model name."""
    if art not in ARTEN:
        raise Fehler("art")
    modell = str(modell or "").strip()
    if modell and not MODELL.match(modell):
        raise Fehler("modell")
    stimme = str(stimme or "").strip()
    if stimme and (art != "tts" or not STIMME.match(stimme)):
        raise Fehler("stimme")
    st = [str(s).strip() for s in (stimmen or []) if str(s).strip()][:STIMMEN_MAX]
    if any(not STIMME.match(s) for s in st):
        raise Fehler("stimme")
    fp = str(fp or "").strip().upper()
    if fp and not FP.match(fp):
        raise Fehler("fp")
    if key not in (None, "") and not KEY.match(str(key)):
        raise Fehler("key")
    leer = not str(url or "").strip()
    if leer and (ersatz or art not in WIE_LLM):
        raise Fehler("adresse")
    base = "" if leer else basis(url)
    if base.startswith("http:") and fp:
        raise Fehler("fp")
    with _lock:
        d = _roh(path)
        haupt = d.get(art) if isinstance(d.get(art), dict) else {}
        alt = (haupt.get("ersatz") if isinstance(haupt.get("ersatz"), dict) else {}) if ersatz else haupt
        neu = {"url": base} if base else {}
        if modell:
            neu["modell"] = modell
        if stimme:
            neu["stimme"] = stimme
        if st:
            neu["stimmen"] = st
        if base:
            k = alt.get("key") if key is None else key
            if k:
                neu["key"] = str(k)
            if fp:
                neu["fp"] = fp
                if alt.get("fp") == fp and alt.get("url") == base and alt.get("pem"):
                    neu["pem"] = alt["pem"]
        if alt.get("geprueft") == sig(neu) and alt.get("url") == base:
            neu["geprueft"] = alt["geprueft"]
        if ersatz:
            if not haupt:
                raise Fehler("ohne")
            haupt["ersatz"] = neu
        else:
            if isinstance(haupt.get("ersatz"), dict):
                neu["ersatz"] = haupt["ersatz"]
            d[art] = neu
        _schreiben(d, path)


def loeschen(art, ersatz=False, path=None):
    with _lock:
        d = _roh(path)
        if art not in d:
            raise Fehler("unbekannt")
        if ersatz:
            if isinstance(d[art], dict):
                d[art].pop("ersatz", None)
        else:
            d.pop(art)
        _schreiben(d, path)


def geprueft(art, ersatz=False, modell=None, pem=None, path=None):
    """After the check passed: this address with this model is vouched for; pem: the certificate whose fingerprint
    fitted (kept for the pin)."""
    with _lock:
        d = _roh(path)
        e = d.get(art)
        if not isinstance(e, dict):
            raise Fehler("unbekannt")
        if ersatz:
            e = e.get("ersatz")
            if not isinstance(e, dict):
                raise Fehler("unbekannt")
        if modell is not None:
            if modell and not MODELL.match(str(modell)):
                raise Fehler("modell")
            e["modell"] = modell
        if pem is not None:
            e["pem"] = pem
        e["geprueft"] = sig(e)
        _schreiben(d, path)


# ---- use ------------------------------------------------------------------------------------------------------------

def _voll(art, e, alle):
    """An entry with address and key filled in (helfer/sehen without own address: the Sprachmodell's)."""
    if e is None:
        return None
    if e.get("url"):
        return e
    llm = alle.get("llm")
    if art in WIE_LLM and llm and llm.get("url"):
        out = {k: v for k, v in llm.items() if k in ("url", "key", "fp", "pem")}
        out["modell"] = e.get("modell") or ""
        out["wie_llm"] = True
        return out
    return None


def eintrag(art, path=None, alle=None):
    """The endpoint the panel asks now for this kind: the main one, its Ersatz while the main one is gone, or None.
    helfer/sehen fall back to the Sprachmodell (its address and model) when they have no entry at all."""
    alle = stand(path) if alle is None else alle
    e = alle.get(art)
    if e is None and art in WIE_LLM:
        e = {}
    haupt = _voll(art, e, alle)
    if haupt is None:
        return None
    er = (e or {}).get("ersatz")
    if isinstance(er, dict) and weg_url(haupt["url"]) and not weg_url(er["url"]):
        return er
    return haupt


def eingerichtet(art, path=None):
    return eintrag(art, path) is not None


def _strip(path):
    """Callers name paths as the OpenAI documents them ("/v1/audio/speech"); the base already ends with /v1."""
    path = str(path or "")
    return path[3:] if path.startswith("/v1/") or path == "/v1" else path


def url(art, path="", e=None):
    """The address of this kind's endpoint plus path, checked by netguard at this use; NichtEingerichtet when there is
    none or netguard refuses it. asr/tts while this computer's Ersatz hears or speaks: its own address (notbetrieb)."""
    if lokal(art):
        return f"http://127.0.0.1:{common.NOTASR_PORT if art == 'asr' else common.NOTTTS_PORT}/v1{_strip(path)}"
    e = eintrag(art) if e is None else e
    if e is None:
        raise NichtEingerichtet(f"endpunkt {art} fehlt")
    ip, port = ip_port(e["url"])
    if not erlaubt(ip, port):
        raise NichtEingerichtet(f"endpunkt {art} gesperrt")
    return e["url"] + _strip(path)


def erlaubt(ip, port):
    """netguard lets this address through at the level HOME now (False while netguard is not loaded)."""
    return PRUEFEN is not None and PRUEFEN(ip, port, "home") is None


def headers(art, e=None):
    """Authorization for this kind's endpoint (none without key; never for this computer's Ersatz)."""
    if lokal(art):
        return {}
    e = eintrag(art) if e is None else e
    k = (e or {}).get("key") or ""
    return {"Authorization": f"Bearer {k}"} if k else {}


def lokal(art):
    """True while this device's own stand-in answers for asr/tts (Notbetrieb): only then the panel's stage key may go
    along (stufe.headers); an endpoint in the network never gets it."""
    return (art == "asr" and common.ASR_UMWEG is not None and bool(common.ASR_UMWEG())) or (
        art == "tts" and common.TTS_UMWEG is not None and bool(common.TTS_UMWEG()))


def kopf(art, stufe_lv=""):
    """headers(art) plus the stage of the person who asks (stufe.py), the latter only for this device's stand-in."""
    h = headers(art)
    if stufe_lv and lokal(art) and STUFE_KOPF is not None:
        h.update(STUFE_KOPF(stufe_lv))
    return h


def modell(art, e=None):
    """The model name to send ("" lets the service pick its own)."""
    e = eintrag(art) if e is None else e
    return str((e or {}).get("modell") or "")


def stimme(e=None):
    """The voice the Sprachausgabe speaks with when nobody asks for another (the admin's pick or the first listed)."""
    e = eintrag("tts") if e is None else e
    e = e or {}
    return str(e.get("stimme") or next(iter(e.get("stimmen") or []), "") or "")


def stimmen(e=None):
    """The voices the Sprachausgabe offers (the admin's list, filled from the service where it lists them)."""
    e = eintrag("tts") if e is None else e
    return list((e or {}).get("stimmen") or [])


def stimme_fuer(wunsch, e=None):
    """A voice the service knows: the wish when it is one of its voices, else the default one."""
    e = eintrag("tts") if e is None else e
    w = str(wunsch or "").strip()
    return w if w and w in stimmen(e) else stimme(e)


# ---- pinned certificates ------------------------------------------------------------------------------------------

def mounts(sync=False, path=None):
    """httpx mounts for every https endpoint with a pinned certificate: only exactly that certificate is trusted
    (common.pinned_context, the name is not compared); None when there is none. common._pin_models asks this."""
    alle = stand(path)
    out = {}
    for e in list(alle.values()) + [x.get("ersatz") for x in alle.values()]:
        if isinstance(e, dict) and e.get("url", "").startswith("https:") and e.get("fp"):
            host = e["url"][:-3]       # https://ip:port/v1 -> https://ip:port/
            kind = httpx.HTTPTransport if sync else httpx.AsyncHTTPTransport
            out[host.rstrip("/")] = kind(verify=_ctx(e.get("pem", ""), e["fp"]), retries=0)
    return out or None


_ctx_cache = {}


def _ctx(pem, fp):
    k = (pem, fp)
    if k not in _ctx_cache:
        if pem and fingerabdruck(pem) != fp:
            pem = ""                    # a stored certificate that no longer fits its fingerprint trusts nothing
        _ctx_cache.clear()
        _ctx_cache[k] = common.pinned_context(pem)
    return _ctx_cache[k]


def fingerabdruck(pem):
    """SHA-256 of a certificate like browsers show it (AB:CD:…)."""
    import ssl
    try:
        der = ssl.PEM_cert_to_DER_cert(pem)
    except (ValueError, TypeError):
        return ""
    return ":".join(f"{b:02X}" for b in hashlib.sha256(der).digest())


def zertifikat_holen(base, timeout=5):
    """The certificate the endpoint shows (PEM), without trusting it; "" when it shows none."""
    import ssl
    ip, port = ip_port(base)
    try:
        return ssl.get_server_certificate((ip, port), timeout=timeout)
    except (OSError, ValueError):
        return ""


common.MOUNTS_HOOK = mounts


# ---- looking ------------------------------------------------------------------------------------------------------

def _alle_adressen(alle):
    """(art, entry, ersatz?) for every endpoint with an own address (each address once)."""
    seen, out = set(), []
    for art in ARTEN:
        e = alle.get(art) or {}
        for x, er in ((e, False), (e.get("ersatz"), True)):
            if isinstance(x, dict) and x.get("url") and x["url"] not in seen:
                seen.add(x["url"])
                out.append((art, x, er))
    return out


def weg_url(base, now=None):
    """True when this address was looked at lately, its last look failed and it has not answered for GONE seconds
    (a good last look is never gone, even when the looks stopped: V01.1.541, the test panels' loops end with them)."""
    now = time.monotonic() if now is None else now
    st = STATUS.get(base)
    if not st or st.get("ok", True):
        return False
    return now - st.get("t", 0) < 4 * LOOK_S + GONE and now - st.get("ok_t", 0) > GONE


def weg(art, now=None, path=None):
    """The kind's main endpoint does not answer (Notbetrieb for asr/tts, a fixed sentence for the others); False
    when it was never set (then eingerichtet says it)."""
    alle = stand(path)
    e = _voll(art, alle.get(art) if alle.get(art) is not None or art not in WIE_LLM else {}, alle)
    return bool(e) and weg_url(e["url"], now)


def irgendwo_weg(now=None, path=None):
    """Any set endpoint is gone (the Live view and the overview say so)."""
    return any(weg_url(x["url"], now) for _a, x, _e in _alle_adressen(stand(path)))


def _blick(x, timeout=LOOK_TIMEOUT):
    """One look: GET /models with the key; any answer below 500 counts (a 401 is a reachable service with another key,
    a 404 one without a model list)."""
    ip, port = ip_port(x["url"])
    if not erlaubt(ip, port):
        return False
    k = x.get("key")
    try:
        with httpx.Client(timeout=timeout, trust_env=False, follow_redirects=False) as c:
            r = c.get(x["url"] + "/models", headers={"Authorization": f"Bearer {k}"} if k else {})
        return r.status_code < 500
    except (httpx.HTTPError, OSError, ValueError):
        return False


def tick(now=None, path=None, look=None):
    """Looks at every endpoint once; one journal line when one goes or comes back."""
    look = look or _blick
    for art, x, er in _alle_adressen(stand(path)):
        t0 = time.monotonic() if now is None else now
        ok = look(x)
        t1 = time.monotonic() if now is None else now
        with _lock:
            st = STATUS.setdefault(x["url"], {"ok_t": t1})
            war = "t" in st and weg_url(x["url"], st["t"])     # as it stood at the last look
            st.update(t=t1, ok=ok, ms=int((t1 - t0) * 1000))
            if ok:
                st["ok_t"] = t1
            jetzt = weg_url(x["url"], t1)
        if jetzt != war:
            print(f"endpunkt: {art}{' ersatz' if er else ''} {'weg' if jetzt else 'wieder'}", flush=True)


async def tick_loop():
    import asyncio
    while True:
        try:
            await asyncio.to_thread(tick)
        except Exception as e:   # noqa: BLE001 - the look never stops
            print("endpunkt: blick fehler", type(e).__name__, flush=True)
        await asyncio.sleep(LOOK_S)


# ---- for pages and the Live view ----------------------------------------------------------------------------------

def _zeigen_eins(art, e):
    if not isinstance(e, dict):
        return None
    st = STATUS.get(e.get("url", "")) or {}
    return {"url": e.get("url", ""), "https": e.get("url", "").startswith("https:"), "schluessel": bool(e.get("key")),
            "modell": e.get("modell", ""), "stimme": e.get("stimme", ""), "stimmen": list(e.get("stimmen") or []),
            "fp": e.get("fp", ""), "gepinnt": bool(e.get("fp") and e.get("pem")),
            "geprueft": bool(e.get("url")) and e.get("geprueft") == sig(e),
            "ok": st.get("ok"), "ms": st.get("ms"), "weg": weg_url(e.get("url", ""))}


def zeigen(path=None):
    """For the page: never the key, only whether one is set."""
    alle = stand(path)
    out = []
    for art in ARTEN:
        e = alle.get(art)
        row = {"art": art, "name": list(NAMEN[art]), "wie_llm": art in WIE_LLM and not (e or {}).get("url")}
        row["haupt"] = _zeigen_eins(art, e) if e and e.get("url") else None
        if art in WIE_LLM and not (e or {}).get("url"):
            row["modell"] = (e or {}).get("modell", "")
        er = (e or {}).get("ersatz")
        row["ersatz"] = _zeigen_eins(art, er)
        row["eingerichtet"] = eintrag(art, alle=alle) is not None
        out.append(row)
    return out


def fuer_live(path=None, now=None):
    """Zustand → Live, box „Endpunkte“: how many kinds are set, answer, are gone; numbers only."""
    alle = stand(path)
    gesetzt = [a for a in ARTEN if eintrag(a, alle=alle) is not None]
    adressen = _alle_adressen(alle)
    return {"on": bool(gesetzt), "arten": len(gesetzt), "adressen": len(adressen),
            "erreichbar": sum(1 for _a, x, _e in adressen if (STATUS.get(x["url"]) or {}).get("ok")),
            "weg": sum(1 for _a, x, _e in adressen if weg_url(x["url"], now))}
