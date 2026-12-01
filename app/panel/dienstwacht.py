"""Dienst-Wächter (plan plaene/dienst-ausfall-melden.md): the Spark looks at its services by itself and tells the
admins when one is gone and when it is back.

What is looked at (only what is switched on, every minute; mail, calendar and NAS every 5 minutes, after a failure
every minute): the language model (/models of the stored address), Hören and Sprechen (/health of the front ends),
the internet (two fixed public addresses), SearXNG (/healthz), the own Kiwix, Open WebUI (/health), Home Assistant,
the mail servers, the calendar servers and the NAS of the backup. A probe never sends a login: an HTTP answer below 500 (401 included)
counts as "answers", for mail the TLS greeting of the IMAP server. Home Assistant is asked for HA_PATH, which it
serves without a token: /api/ without a token is a failed login there (one line in its log a minute, and with
ip_ban_enabled it would lock the Spark out). Addresses come only from the stored settings,
never from a request, through netguard at the level each module uses (Kiwix, Home Assistant, NAS: home network;
mail and calendar: user rules; the internet: public), 5 seconds and 64 KB at most. Probes do not count on the
Live page's Wächter list and never start the Selbst-Notaus.

No flood of notes:
- "gone" only after FAIL_N failed probes in a row over at least FAIL_S seconds; "back" after OK_N good ones;
- one note about a service's outage per REPEAT seconds; one that comes and goes faster ("wackelt") is counted
  and told once with the number when the half hour is over and it is still gone;
- while the internet is gone the services behind it (mail, calendar, a Kiwix on a public address ...) get no
  note of their own: one note "Internet weg" names what is affected;
- everything that changes in one round is one note per admin; a note that does not get out (no internet for the
  iPhone's push) waits and goes with the next one, with times; at night (the profile's own switch) notes wait
  until 7 o'clock and come as one summary;
- nothing while the Spark updates, while it starts, or just after the watchdog restarted Hören or Sprechen.

Who hears it: the admin profiles (notaus.admin_uids: every profile with the role Admin, the main one first) whose own
preference svc_note is not switched off, on the device they chose (svc_device, push.send to=...). The words are fixed: the
service's name, times and what does not work; never an address, a host, a profile's name or an error text.

The admin pages show a banner (health.alerts, also in the iPhone app's "Spark verwalten"), Zustand → Dienste the
list with the outages of 7 days, the Live page a dot per service. With "Hinweis, wenn ein Dienst fehlt" (admin
switch, for every profile the admin did not block) a tool whose service is gone answers with a fixed sentence at once instead of waiting for it.
Admin switch chat.svc_watch (off), below it chat.svc_watch_users (off).
"""
import asyncio
import contextlib
import hashlib
import ipaddress
import os
import re
import socket
import ssl
import time
from typing import NamedTuple
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request

import features
import guard
import llm
import netguard
import profiles
import wartung
from common import STATE, load_config, write_json
from core import auth, json_body

router = APIRouter()

LOOP = 30                 # the loop wakes this often; each service has its own pace
EVERY, SLOW = 60, 300     # most services every minute; mail, calendar, NAS every 5 minutes (after a failure: EVERY)
FAIL_N, FAIL_S = 3, 180   # gone: this many failed probes in a row, over at least this many seconds
OK_N = 2                  # back: this many good probes in a row
REPEAT = 30 * 60          # at most one outage note per service in this time
TIMEOUT, MOST = 5, 64 * 1024
START_GRACE = 180         # after the panel started: services may still be loading
RESTART_GRACE = 300       # after the watchdog restarted Hören or Sprechen
KEEP_LOG = 7 * 86400
MAX_LOG, MAX_PARTS, MAX_QUEUE = 300, 10, 30
RETRY_GAP = 300           # a note that did not get out is tried again after this long
QUEUE_KEEP = 12 * 3600    # and given up after this long
NIGHT = (22, 7)           # "nachts sammeln": from 22 to 7 o'clock Spark time
# two fixed public addresses: the internet is gone only when neither answers
# never api.github.com: every question there counts against GitHub's 60 per hour, which the update check needs
INET = ("https://www.google.com/generate_204", "https://www.microsoft.com/", "https://cloudflare.com/cdn-cgi/trace")

# id: (name, name in English, what does not work while it is gone, pace, the Live page's node)
SVC = {
    "qwen": ("Sprachmodell", "Language model", "Der Assistent kann gerade nicht antworten.", EVERY, "qwen"),
    "asr": ("Hören", "Listening", "Gesprochene Fragen werden gerade nicht verstanden, Tippen geht weiter.", EVERY, "asr"),
    "tts": ("Sprechen", "Speaking", "Antworten kommen nur als Text, nicht gesprochen.", EVERY, "tts"),
    "inet": ("Internet", "Internet", "Alles, was ins Internet muss, geht gerade nicht. Das Heimnetz läuft weiter.", EVERY, "inet"),
    "web": ("Websuche (SearXNG)", "Web search (SearXNG)", "Die Websuche geht gerade nicht.", EVERY, "web"),
    "kiwix": ("Archiv (Kiwix)", "Archive (Kiwix)", "Fragen ans Archiv gehen gerade nicht.", EVERY, "kiwix"),
    # Open WebUI einbinden (openwebui.py): GET /health of its address in the home network, no login
    "openwebui": ("Open WebUI", "Open WebUI", "Open WebUI ist gerade nicht erreichbar; der Spark selbst läuft weiter.", SLOW,
                  "openwebui"),
    "ha": ("Home Assistant", "Home Assistant", "Schalten und Abfragen im Haus gehen gerade nicht.", EVERY, "ha"),
    "mail": ("Mail", "Mail", "Mails lesen und suchen geht gerade nicht.", SLOW, "mail"),
    "cal": ("Kalender", "Calendar", "Termine lesen und eintragen geht gerade nicht.", SLOW, "cal"),
    "nas": ("NAS (Sicherung)", "NAS (backup)", "Die Sicherung auf das NAS geht gerade nicht.", SLOW, "nas"),
    # Eigener Speicher (speicher.py): the WebDAV targets of the profiles, one part per address
    "store": ("Kopie meiner Daten", "Copy of my data", "Kopien an die Speicherorte warten; alles bleibt auf dem Spark.", SLOW,
              "speicher"),
    # Wissensordner (nasquelle.py): the places with a folder of the profiles, one part per address
    "wissen": ("Wissensordner", "Knowledge folders", "Neue Dateien aus den Wissensordnern kommen später; gefunden wird, was schon gelesen ist.",
               SLOW, "nasquelle"),
    # Ablage-Ordner (nasablage.py): the places with a filing folder of the profiles, one part per address
    "ablage": ("Ablage-Ordner", "Filing folder", "Ablegen auf der NAS und neue Dateien aus dem Eingang warten, bis sie zurück ist.",
               SLOW, "nasablage"),
    # Zustand der NAS (naszustand.py): its own SNMPv3 reading every few minutes; the probe only looks at the newest one
    "naszustand": ("Zustand der NAS", "NAS status", "Speicherplatz, RAID und Festplatten der NAS werden gerade nicht beobachtet.",
                   SLOW, "naszustand"),
    # Den Spark anrufen (telefon.py): signed in at the PBX; the SIP part renews it itself, the probe only looks at it
    "telefon": ("Telefonanlage", "Telephone system", "Anrufe beim Spark gehen gerade nicht; alles andere läuft weiter.", EVERY, "telefon"),
    # Gehäuse (gehaeuse.py): the display of the panel computer's case answers on I2C; the probe only looks at the loop
    "gehaeuse": ("Display am Gehäuse", "Display on the case", "Das Display am Gehäuse zeigt gerade nichts; alles andere läuft weiter.",
                 SLOW, "gehaeuse"),
    # Steuerzentrale (schirm.py): the screen program asks the panel once a second; the probe only looks when it last did
    "schirm": ("Steuerzentrale am Bildschirm", "Control centre on the screen", "Der Bildschirm am Panel-Rechner zeigt gerade nichts; alles andere läuft weiter.",
               SLOW, "schirm"),
    # Fernzugang (fernzugang.py): a paired server's anchor is connected; gone only after chat.fernzugang_offline_min
    # minutes away or with a changed host key (no question of its own, one part per server)
    "fernzugang": ("Fern-Server (Fernzugang)", "Remote server (remote access)", "Die Shell dieses Fern-Servers geht gerade nicht; alles andere läuft weiter.",
                   EVERY, "fernzugang"),
    # Spontanhilfe Steuern (spontansteuern.py, S2b): the program SparkHilfe is in the cache with its SHA-256 (no question of
    # its own; the cache fills from the CI release once a day)
    "sparkhilfe": ("Programm SparkHilfe", "Program SparkHilfe",
                   "Steuern bei der Spontanhilfe geht gerade nicht, ein Programm fehlt; Ansehen läuft weiter.", SLOW, "spontanhilfe"),
    # Rundlauf-Wächter (rundlauf.py): its own loop speaks, hears and asks the model; the probe only looks that the loop
    # runs, the step that hakt comes as a warning of its own (warn)
    "rundlauf": ("Rundlauf", "Round trip", "Der Probelauf durch Sprechen, Hören und Sprachmodell kommt nicht durch.", EVERY,
                 "rundlauf"),
    # Docling-Server (doclingdienst.py): /health needs no key
    "docling": ("Docling-Server", "Docling server", "Dokumente liest nur der Spark selbst, bis er zurück ist.", SLOW, "docling"),
    # Bilder malen (bild_server.py on 127.0.0.1): the service, not the engine; an engine unloaded after idling is no outage
    "bild": ("Bilder malen", "Painting pictures", "Bilder malen geht gerade nicht; alles andere läuft weiter.", EVERY, "bild"),
    # Musik machen (musik_server.py on 127.0.0.1): the service while it is installed; an unloaded engine is no outage
    "musik": ("Musik machen", "Making music", "Musik machen geht gerade nicht; alles andere läuft weiter.", SLOW, "musik"),
    # Chats mit anderen Sparks (verbund.py): the own address as other Sparks see it (its /.well-known/spark-verbund)
    "verbund": ("Erreichbar für andere Sparks", "Reachable for other Sparks",
                "Andere Sparks erreichen diesen Spark gerade nicht; ihre Nachrichten kommen später.", SLOW, "chats"),
    # Anrufe von unterwegs (anrufe.py): the Vermittler (coturn) runs with the settings the panel wrote
    "turn": ("Vermittler für Anrufe", "Relay for calls",
             "Anrufe von unterwegs kommen gerade nicht durch; im Heimnetz geht es weiter.", SLOW, "chats"),
}
# what needs the internet besides the watched services (for the note "Internet weg"): function -> name
NEEDS_NET = (("search", "Websuche"), ("weather", "Wetter"), ("parcels", "Pakete"),
             ("wiki", "Wikipedia"), ("remarkable", "reMarkable"), ("iphonepush", "Push ans iPhone"),
             ("chats", "Mitteilungen zu Chats"), ("verbund", "Chats mit anderen Sparks"))
# the tools whose service the assistant names when it is gone (dienstnutzer); the rest of chat_tools runs as before
TOOL_SVC = {"archive_search": "kiwix", "web_search": "web",
            "home_assistant": "ha", "home_assistant_action": "ha", "home_assistant_history": "ha",
            "home_assistant_states": "ha", "home_assistant_todo": "ha", "camera_describe": "ha",
            "mail_list": "mail", "mail_read": "mail", "mail_search": "mail", "mail_tidy_overview": "mail",
            "mail_tidy_propose": "mail", "calendar_events": "cal", "calendar_add": "cal", "calendar_change": "cal",
            "weather": "inet", "parcels": "inet", "wikipedia": "inet", "read_page": "inet"}
WORD = {"ok": "läuft", "wobble": "wackelt", "down": "antwortet nicht", "inet": "wegen Internet", "off": "nicht geprüft",
        "held": "Notaus: nicht geprüft", "blocked": "Prüfung vom Wächter nicht erlaubt", "new": "noch nicht geprüft",
        "misch": "aus im Mischbetrieb", "pause": "Wartungspause"}
STARTED = time.time()

profiles.NO_PRESET.update({"svc_night", "svc_device"})   # the admin's presets never set who hears what, and where


def admin_on(c=None):
    return features.admin_on("dienstwacht", c)


def _file():
    return os.path.join(STATE, "dienstwacht.json")


_mem = {"d": None}      # the state, read once (only this module writes it)
_due = {}               # id -> unix time of the next probe (in memory: after a start every service is due)


def _read():
    if _mem["d"] is None:
        import json
        try:
            with open(_file()) as f:
                d = json.load(f)
        except (OSError, ValueError):
            d = {}
        d = d if isinstance(d, dict) else {}
        _mem["d"] = {"skip": [s for s in d.get("skip", []) if s in SVC] if isinstance(d.get("skip"), list) else [],
                     "svc": {k: v for k, v in (d.get("svc") or {}).items() if k in SVC and isinstance(v, dict)}
                     if isinstance(d.get("svc"), dict) else {},
                     "log": [x for x in d.get("log", []) if isinstance(x, dict) and x.get("s") in SVC]
                     if isinstance(d.get("log"), list) else [],
                     "queue": {u: q for u, q in (d.get("queue") or {}).items() if isinstance(q, dict)}
                     if isinstance(d.get("queue"), dict) else {}}
    return _mem["d"]


def _write():
    try:
        write_json(_file(), _read())
    except OSError as e:
        print("dienstwacht: state not written", type(e).__name__, flush=True)


def reset():
    """For the self-tests: forget everything (file and memory)."""
    _mem["d"] = None
    _due.clear()
    with contextlib.suppress(OSError):
        os.remove(_file())


def _hm(t, now=None):
    """The time of day; with the date in front when now is given and t is on another day (an outage since yesterday
    must not read like one since this evening, Dominik 2026-12-01)."""
    if now is not None and time.localtime(t)[:3] != time.localtime(now)[:3]:
        return time.strftime("%d.%m. %H:%M", time.localtime(t))
    return time.strftime("%H:%M", time.localtime(t))


def _dur(secs):
    m = max(1, int(round(secs / 60)))
    return f"{m} min" if m < 60 else f"{m // 60} h" + (f" {m % 60} min" if m % 60 else "")


def _hour(now):
    return time.localtime(now).tm_hour


# ---------------------------------------------------------------- what is looked at
def _origin(url):
    u = urlsplit(str(url or ""))
    if u.scheme not in ("http", "https") or not u.hostname:
        return ""
    return f"{u.scheme}://{u.hostname}" + (f":{u.port}" if u.port else "")


def _key(x):
    return hashlib.sha256(str(x).encode()).hexdigest()[:12]


def _wo(p):
    """The device of a part as a short hash: the host of its address (lower case), "" for the Spark's own parts."""
    p = p if isinstance(p, dict) else {}
    h = urlsplit(str(p.get("url") or "")).hostname or str(p.get("host") or "")
    return _key(h.strip().lower()) if h.strip() else ""


def _json(path):
    import json
    try:
        with open(path) as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


HA_PATH = "/manifest.json"     # served by Home Assistant without a token; /api/ would count as a failed login


def _ha_parts():
    out = {}
    for uid in profiles.user_ids():
        d = _json(profiles._path(uid, "homeassistant.json"))     # read raw: the token is never opened here
        o = _origin(d.get("url")) if d.get("token") else ""
        if o:
            out.setdefault(_key(o), {"url": str(d["url"]).rstrip("/") + HA_PATH, "level": netguard.HOME,
                                     "verify": d.get("verify", True) is not False, "uids": []})["uids"].append(uid)
    return out


def _mail_parts():
    out = {}
    for uid in profiles.user_ids():
        for a in _json(profiles._path(uid, "mail.json")).get("accounts") or []:
            host = str((a or {}).get("host") or "").strip().lower() if isinstance(a, dict) else ""
            try:
                port = int(a.get("port") or 993)
            except (TypeError, ValueError):
                continue
            if host and re.fullmatch(r"[a-z0-9.-]{1,253}", host) and 0 < port < 65536:
                out.setdefault(_key(f"{host}:{port}"), {"host": host, "port": port, "uids": []})["uids"].append(uid)
    return out


def _cal_parts():
    out = {}
    for uid in profiles.user_ids():
        d = _json(profiles._path(uid, "calendar.json"))
        cals = d.get("calendars") if isinstance(d.get("calendars"), list) else ([{"url": d["url"]}] if d.get("url") else [])
        for c in cals:
            # a Spark-Kalender lives in the panel itself (sparkkalender.py, spark.invalid): nothing to reach
            o = _origin(c.get("url")) if isinstance(c, dict) and not c.get("spark") else ""
            if o:
                out.setdefault(_key(o), {"url": o + "/", "level": netguard.USER, "verify": True, "uids": []})["uids"].append(uid)
    return out


def active(c=None, cfg=None):
    """The services to look at now: id -> list of parts (one per address)."""
    cfg = cfg or load_config()
    c = cfg.get("chat", {}) if c is None else c
    out = {}
    url = str(c.get("llm_url") or "").rstrip("/")
    try:   # a foreign model service answers now (llm.fremd: „Für alle“, or „Ersatz“ in Notbetrieb and Mischbetrieb):
        fremd = llm.fremd(c)   # the language model is that one, so that one is looked at (home network, netguard)
    except Exception:
        fremd = None
    if fremd and _origin(fremd.get("url")):
        out["qwen"] = {"fremd": {"url": str(fremd["url"]).rstrip("/") + "/models", "level": netguard.HOME, "verify": True}}
    elif url.startswith(("http://", "https://")):
        out["qwen"] = {"llm": {"url": url + "/models", "key": llm.key(c, cfg)}}
    for name in ("asr", "tts"):
        if (cfg.get(name) or {}).get("enabled", True) and (cfg.get(name) or {}).get("port"):
            out[name] = {"own": {"name": name}}
    out["inet"] = {_key(u): {"url": u, "level": netguard.PUBLIC, "verify": True, "any": True} for u in INET}
    surl = str(c.get("search_url") or "").strip().rstrip("/")
    if features.admin_on("search", c) and _origin(surl):
        base = surl[:-len("/search")] if surl.endswith("/search") else surl
        out["web"] = {"searx": {"url": base + "/healthz", "level": netguard.HOME, "verify": True}}
    try:
        import kiwix
        if kiwix.admin_on() and kiwix.base():
            out["kiwix"] = {"kiwix": {"url": kiwix.base() + "/", "level": netguard.HOME, "verify": True}}
    except Exception:
        pass
    try:
        import openwebui
        p = openwebui.probes()
        if p:
            out["openwebui"] = p
    except Exception:
        pass
    for sid, fkey, parts in (("ha", "ha", _ha_parts), ("mail", "mail", _mail_parts), ("cal", "calendar", _cal_parts)):
        if features.admin_on(fkey, c):
            p = dict(list(parts().items())[:MAX_PARTS])
            if p:
                out[sid] = p
    try:
        import offsite
        d = offsite._read()
        if d.get("on") is True and _origin(d.get("url")):
            out["nas"] = {"nas": {"url": str(d["url"]), "level": netguard.HOME, "verify": True, "pin": d.get("cert") or ""}}
    except Exception:
        pass
    try:
        import naszustand
        p = naszustand.probes()
        if p:
            out["naszustand"] = p
    except Exception:
        pass
    try:
        import telefon
        p = telefon.probes()
        if p:
            out["telefon"] = p
    except Exception:
        pass
    try:
        import gehaeuse
        p = gehaeuse.probes()
        if p:
            out["gehaeuse"] = p
    except Exception:
        pass
    try:
        import schirm
        p = schirm.probes()
        if p:
            out["schirm"] = p
    except Exception:
        pass
    try:
        import fernzugang
        p = dict(list(fernzugang.probes(c).items())[:MAX_PARTS])
        if p:
            out["fernzugang"] = p
    except Exception:
        pass
    try:
        import spontansteuern
        p = spontansteuern.probes()
        if p:
            out["sparkhilfe"] = p
    except Exception:
        pass
    try:
        import rundlauf
        if rundlauf.an(c):
            out["rundlauf"] = {"own": {"rundlauf": True}}
    except Exception:
        pass
    try:
        import doclingdienst
        d = doclingdienst._read()
        if doclingdienst.admin_on(c) and _origin(d.get("url")):
            out["docling"] = {"docling": {"url": str(d["url"]) + "/health", "level": netguard.HOME, "verify": True,
                                          "pin": d.get("cert") or ""}}
    except Exception:
        pass
    try:
        import verbund
        if features.admin_on("verbund", c) and verbund.domain(c):
            # the own name often points into the home network from inside (the router or the NAS's proxy answers it
            # there): PUBLIC refused it and the box Chats read „vom Wächter nicht erlaubt“ (Dominik 2026-12-01); HOME
            # still refuses this machine's own ports, link-local and the like, and the address is the admin's own name
            out["verbund"] = {"own": {"url": "https://" + verbund.domain(c) + verbund.WELL_KNOWN, "level": netguard.HOME,
                                      "verify": True}}
    except Exception:
        pass
    try:
        import anrufe
        if anrufe.turn_on(c):
            out["turn"] = {"relay": {"turn": True, "host": anrufe.turn_host(c)}}
    except Exception:
        pass
    try:
        import speicher
        p = dict(list(speicher.probes().items())[:MAX_PARTS])
        if p:
            out["store"] = p
    except Exception:
        pass
    if features.admin_on("bilder", c):
        out["bild"] = {"own": {"bild": True}}
    if (c.get("music") or {}).get("enabled"):   # Musik machen, stage M0: installed on the model computer
        out["musik"] = {"own": {"musik": True}}
    try:
        import nasquelle
        p = dict(list(nasquelle.probes().items())[:MAX_PARTS])
        if p:
            out["wissen"] = p
    except Exception:
        pass
    try:
        import nasablage
        p = dict(list(nasablage.probes().items())[:MAX_PARTS])
        if p:
            out["ablage"] = p
    except Exception:
        pass
    skip = set(_read()["skip"])
    return {k: v for k, v in out.items() if k not in skip}


# ---------------------------------------------------------------- probes
_glob = {}     # host -> (time, is a public address)


def _is_public(host):
    """Whether a name points to the internet (cached an hour); None when it cannot be told."""
    hit = _glob.get(host)
    if hit and time.time() - hit[0] < 3600:
        return hit[1]
    try:
        ip = ipaddress.ip_address(host)
        g = ip.is_global
    except ValueError:
        try:
            g = ipaddress.ip_address(socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)[0][4][0].split("%")[0]).is_global
        except (OSError, ValueError, IndexError):
            return hit[1] if hit else None
    _glob[host] = (time.time(), g)
    if len(_glob) > 200:
        _glob.pop(next(iter(_glob)))
    return g


class Probe(NamedTuple):
    ok: bool
    why: str = ""        # "", "notaus", "blocked" (a fixed word, never the error text)


async def _http(p):
    try:
        import zertpin           # a certificate the admin accepted (offsite, Eigener Speicher) counts, nothing else
        verify = zertpin.verify(p["pin"]) if p.get("pin") else p.get("verify", True)
        async with netguard.client(p["level"], max_bytes=MOST, verify=verify,
                                   timeout=httpx.Timeout(TIMEOUT, connect=TIMEOUT)) as c:
            async with c.stream("HEAD" if p.get("any") else "GET", p["url"]) as r:
                return Probe(r.status_code < 500)
    except netguard.Blocked as e:
        return Probe(False, "notaus" if "Notaus" in str(e) else "blocked")
    except (httpx.HTTPError, netguard.TooLarge, ssl.SSLError, OSError, ValueError):
        return Probe(False)


async def _llm(p):
    # the language model lives on this machine's ports, which netguard refuses on purpose (like admin.llm_models)
    headers = {"Authorization": f"Bearer {p['key']}"} if p.get("key") else {}
    try:
        async with httpx.AsyncClient(timeout=TIMEOUT, follow_redirects=False, trust_env=False) as c:
            async with c.stream("GET", p["url"], headers=headers) as r:
                return Probe(r.status_code < 500)
    except (httpx.HTTPError, OSError, ValueError):
        return Probe(False)


async def _own(p, cfg):
    from monitor import service_health
    h = await service_health(p["name"], cfg)
    return Probe(isinstance(h, dict) and h.get("status") not in ("blocked", "error"))


async def _imap(p):
    """The mail server answers with TLS on its port: no login, no command."""
    try:
        ip = await asyncio.to_thread(netguard.resolve, p["host"], p["port"], netguard.USER)
        ctx = ssl.create_default_context()
        r, w = await asyncio.wait_for(asyncio.open_connection(ip, p["port"], ssl=ctx, server_hostname=p["host"]), TIMEOUT)
        try:
            line = await asyncio.wait_for(r.readline(), TIMEOUT)
        finally:
            w.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(w.wait_closed(), 1)
        return Probe(line.startswith(b"* "))
    except netguard.Blocked as e:
        return Probe(False, "notaus" if "Notaus" in str(e) else "blocked")
    except (OSError, ssl.SSLError, asyncio.TimeoutError, httpx.HTTPError, ValueError):
        return Probe(False)


async def _tcp(p):
    """A server reached by its own protocol (Eigener Speicher: SFTP, SMB): the port answers, an SSH server greets
    with "SSH-". No login, no command."""
    try:
        ip = await asyncio.to_thread(netguard.resolve, p["host"], p["port"], p["level"])
        r, w = await asyncio.wait_for(asyncio.open_connection(ip, p["port"]), TIMEOUT)
        try:
            ok = True
            if p.get("ssh"):
                ok = (await asyncio.wait_for(r.readline(), TIMEOUT)).startswith(b"SSH-")
        finally:
            w.close()
            with contextlib.suppress(Exception):
                await asyncio.wait_for(w.wait_closed(), 1)
        return Probe(ok)
    except netguard.Blocked as e:
        return Probe(False, "notaus" if "Notaus" in str(e) else "blocked")
    except (OSError, asyncio.TimeoutError, httpx.HTTPError, ValueError):
        return Probe(False)


async def probe(sid, key, p, cfg):
    token = netguard.QUIET.set(True)   # a probe is no request: not on the Wächter list, no Selbst-Notaus
    try:
        if sid == "qwen" and "level" not in p:   # the own model; a foreign service goes through _http (netguard)
            return await _llm(p)
        if sid in ("asr", "tts"):
            return await _own(p, cfg)
        if p.get("bild"):
            import bilder
            return Probe((await bilder.health()).get("status") in ("off", "starting", "ready", "busy"))
        if p.get("musik"):
            import musik
            return Probe((await musik.health()).get("status") in ("off", "starting", "ready", "busy"))
        if sid == "mail":
            return await _imap(p)
        if p.get("snmp"):    # Zustand der NAS: the newest reading of naszustand.py, no question of its own
            import naszustand
            return Probe(naszustand.reachable())
        if p.get("sip"):     # Telefon: signed in at the PBX right now (telefon.py renews it), no question of its own
            import telefon
            return Probe(telefon.signed_in())
        if p.get("oled"):    # Gehäuse: the display answered in the panel's own loop (gehaeuse.py), no question of its own
            import gehaeuse
            return Probe(gehaeuse.oled_ok())
        if p.get("schirm"):  # Steuerzentrale: the screen asked the panel lately (schirm.sieht), no question of its own
            import schirm
            return Probe(schirm.sieht())
        if p.get("fernanker"):  # Fernzugang: the anchor is connected or not long away (fernzugang.anker_ok), no question
            import fernzugang
            return Probe(fernzugang.anker_ok(p["fernanker"]))
        if p.get("sparkhilfe"):  # Spontanhilfe Steuern: every program of this part's release matches its SHA-256 (a thread)
            import spontansteuern
            return Probe(await asyncio.to_thread(spontansteuern.vorhanden, p["sparkhilfe"]))
        if p.get("rundlauf"):  # Rundlauf: its own loop ran lately (rundlauf.lebt), no question of its own
            import rundlauf
            return Probe(rundlauf.lebt())
        if p.get("tcp"):
            return await _tcp(p)
        if p.get("turn"):    # Anrufe von unterwegs: the unit runs with the panel's settings (anrufe.relay_ok)
            import anrufe
            return Probe(await asyncio.to_thread(anrufe.relay_ok))
        return await _http(p)
    finally:
        netguard.QUIET.reset(token)


def _host(sid, p):
    if sid == "mail" or p.get("tcp") or p.get("snmp") or p.get("turn") or p.get("sip"):
        return p.get("host", "")
    return urlsplit(p.get("url", "")).hostname or ""


# ---------------------------------------------------------------- one round
def _paused(now):
    """Nothing counts while the Spark updates or just started."""
    if now - STARTED < START_GRACE:
        return True
    try:
        import update
        if update.update_running():
            return True
    except Exception:
        pass
    return False


def _maintained(sid):
    """Wartungspause (wartung.py) of this service and its time not over: no outage, nobody hears of it."""
    try:
        return any(v[0] == sid and wartung.quiet(k) for k, v in wartung.PARTS.items())
    except Exception:
        return False


def _absicht(sid, parts):
    """Why a service that does not answer is off on purpose now, a state word, else "": "misch" while the model
    computer is in Mischbetrieb (its own language model off, Hören and Sprechen given away), "pause" in a Wartungspause.
    A foreign service that answers for the language model (part "fremd") is never off on purpose."""
    if "fremd" in parts or not _maintained(sid):
        return ""
    try:
        part = next(k for k, v in wartung.PARTS.items() if v[0] == sid)
        if wartung._pause(part):
            return "pause"
        return "misch" if part == "llm" and wartung.mischbetrieb() or part in ("asr", "tts") and wartung.stimme_frei() else "pause"
    except Exception:
        return "pause"


def _restarted(sid, now):
    if sid not in ("asr", "tts"):
        return False
    try:
        import health
        return any(str(e.get("unit", "")).lower().startswith(sid) and now - e.get("t", 0) < RESTART_GRACE for e in health.events)
    except Exception:
        return False


def saw(sid, ok=False):
    """A request found a service gone (web search, the language model): look at it in the next round."""
    if not ok and sid in SVC:
        _due[sid] = 0


def _entry(sid):
    return _read()["svc"].setdefault(sid, {"st": "new", "fails": 0, "oks": 0, "fail_t": 0, "since": 0, "checked": 0,
                                           "noted": 0, "told": False, "flaps": 0, "parts": {}, "net": None})


async def round_once(now=None, force=False):
    """Probes what is due, moves states and sends the notes. Returns the changes [(id, "down"|"up")]."""
    now = time.time() if now is None else now
    if not admin_on():
        return []
    import notaus
    if notaus.blocks("auto"):        # Notaus stage 2: nothing happens by itself
        return []
    cfg = load_config()
    act = active(cfg.get("chat", {}), cfg)
    d = _read()
    for sid in list(d["svc"]):        # a service switched off or no longer set up: off the list
        if sid not in act:
            e = d["svc"][sid]
            if e.get("st") == "down":
                _close(sid, now)
            d["svc"].pop(sid)
    if _paused(now) and not force:
        return []
    held = notaus.level() >= 1         # stage 1: nothing to the internet, so nothing out there is looked at
    todo = [(sid, k, p) for sid, parts in act.items() for k, p in parts.items()
            if (force or now >= _due.get(sid, 0)) and not (held and sid == "inet")]
    if held and "inet" in act:
        _entry("inet").update(st="held", fails=0, oks=0, checked=now)
    token = netguard.QUIET.set(True)   # probes are no request: not on the Wächter list, no Selbst-Notaus
    try:
        res = await asyncio.gather(*(asyncio.wait_for(probe(sid, k, p, cfg), TIMEOUT * 2) for sid, k, p in todo),
                                   return_exceptions=True)
        nets = await asyncio.gather(*(asyncio.to_thread(_is_public, _host(sid, p)) for sid, k, p in todo if sid not in ("qwen", "asr", "tts", "inet", "bild", "musik")),
                                    return_exceptions=True)
    finally:
        netguard.QUIET.reset(token)
    nets = iter(nets)
    seen = {}
    for (sid, k, p), r in zip(todo, res):
        r = r if isinstance(r, Probe) else Probe(False)
        g = None if sid in ("qwen", "asr", "tts", "inet", "bild", "musik") else next(nets, None)
        x = seen.setdefault(sid, {"ok": [], "bad": [], "why": set(), "net": []})
        (x["ok"] if r.ok else x["bad"]).append(k)
        if r.why:
            x["why"].add(r.why)
        if isinstance(g, bool):
            x["net"].append(g)
    inet_down = d["svc"].get("inet", {}).get("st") == "down"
    changes = []
    for sid in sorted(seen, key=lambda s: s != "inet"):      # the internet first: the others depend on it
        x, e = seen[sid], _entry(sid)
        parts = act[sid]
        e["checked"] = now
        _due[sid] = now + (EVERY if x["bad"] else SVC[sid][3])
        if x["net"]:
            e["net"] = all(x["net"])
        elif e.get("net") is None and sid in ("mail", "cal"):
            e["net"] = True
        if sid == "inet":
            good = bool(x["ok"])                        # one of the two fixed addresses is enough
        else:
            good = not x["bad"]
        e["parts"] = {k: (k not in x["bad"]) for k in parts}
        # which devices (a short hash of the host, never the address) the gone parts are on: alerts() puts services
        # gone on the same device into one row
        e["wo"] = sorted({_wo(parts[k]) for k in x["bad"] if k in parts} - {""})
        if not good and (held and ("notaus" in x["why"] or sid == "inet") or x["why"] == {"blocked"}):
            if e["st"] == "down":              # no longer looked at: the outage ends here, nobody waits for "back"
                _close(sid, now)
            e.update(st="held" if held else "blocked", fails=0, oks=0, told=False)
            continue
        why = "" if good else _absicht(sid, parts)
        if why:   # off on purpose (Mischbetrieb, Wartungspause): an outage from before ends here, no note, no „back“ later;
            if e["st"] == "down":   # it stayed „antwortet nicht seit …“ for days before (Dominik 2026-12-01)
                _close(sid, now)
                print(f"dienstwacht: {sid} aus mit absicht {why}", flush=True)
            e.update(st=why, fails=0, oks=0, told=False)
            continue
        if not good and _restarted(sid, now):
            continue
        if good:
            e["oks"] += 1
            e["fails"] = 0
            if e["st"] in ("down", "inet") and e["oks"] >= OK_N:
                if e["st"] == "down":
                    changes.append((sid, "up"))
                    _back(sid, e, now)
                e["st"] = "ok"
            elif e["st"] not in ("down", "inet"):
                e["st"] = "ok"
            continue
        e["oks"] = 0
        e["fails"] += 1
        if e["fails"] == 1:
            e["fail_t"] = now
        if e["st"] in ("down", "inet"):
            if e["st"] == "inet" and not (inet_down and e.get("net")):
                e["st"] = "down"                    # the internet is back, this one is still gone
                e["since"] = now
                _open(sid, now)
                changes.append((sid, "down"))
                _gone(sid, e, now)
            continue
        if e["fails"] >= FAIL_N and now - e["fail_t"] >= FAIL_S - 1:
            if sid != "inet" and inet_down and e.get("net"):
                e.update(st="inet", since=e["fail_t"])   # no note of its own: "Internet weg" names it
                continue
            e.update(st="down", since=e["fail_t"])
            _open(sid, e["fail_t"])
            changes.append((sid, "down"))
            _gone(sid, e, now)
            if sid == "inet":
                inet_down = True
        else:
            e["st"] = "wobble"
    _later(now)
    _write()
    if changes:
        await notes(now)
    else:
        await notes(now, only_due=True)
    return changes


def warn(sid, words, bad, now=None):
    """A problem a watched service reports by itself (naszustand.py: a full volume, a degraded RAID …): told to the
    admins once when it starts (bad) and once when it is gone, through the same queue as outages (night, device).
    words: fixed words and numbers made by the caller, never an outside text."""
    now = time.time() if now is None else now
    if sid not in SVC or not admin_on():
        return
    words = re.sub(r"[^\w %°.,:()/+\-]", "", str(words))[:80]
    _queue_all({"k": "warn" if bad else "fine", "s": sid, "w": words, "t": now}, now)
    _write()
    import live
    live.event("Dienste", f"{SVC[sid][0]}: {words}" if bad else f"{SVC[sid][0]}: wieder in Ordnung")


def _gone(sid, e, now):
    """The service is gone: a note now, or (it went and came within REPEAT) counted and told later."""
    import live
    live.event("Dienste", f"{SVC[sid][0]} antwortet nicht")
    if now - (e.get("noted") or 0) >= REPEAT:
        n = int(e.get("flaps") or 0)          # outages since the last note that nobody heard of
        e.update(noted=now, told=True, flaps=0)
        _queue_all({"k": "down", "s": sid, "t": e["since"], "n": n}, now)
    else:
        e["flaps"] = int(e.get("flaps") or 0) + 1
        e["told"] = False


def _back(sid, e, now):
    import live
    live.event("Dienste", f"{SVC[sid][0]} wieder da nach {_dur(now - (e.get('since') or now))}")
    _close(sid, now)
    if e.get("told"):
        _queue_all({"k": "up", "s": sid, "t": now, "a": e.get("since") or now}, now)
    e["told"] = False


def _later(now):
    """A service that wobbled and is still gone when its half hour is over: one note with the count."""
    for sid, e in _read()["svc"].items():
        if e.get("st") == "down" and not e.get("told") and now - (e.get("noted") or 0) >= REPEAT:
            n = int(e.get("flaps") or 0)
            e.update(noted=now, told=True, flaps=0)
            _queue_all({"k": "down", "s": sid, "t": e.get("since") or now, "n": n}, now)


def _open(sid, t):
    log = _read()["log"]
    log.append({"s": sid, "a": int(t), "b": None})


def _close(sid, now):
    for x in reversed(_read()["log"]):
        if x["s"] == sid and x.get("b") is None:
            x["b"] = int(now)
            break


def _prune(now):
    d = _read()
    d["log"] = [x for x in d["log"] if (x.get("b") or now) > now - KEEP_LOG][-MAX_LOG:]


# ---------------------------------------------------------------- notes
def recipients():
    import notaus
    return [u for u in notaus.admin_uids() if features.allowed("dienstwacht", u)]


# the Dienst-Wächter's part of a service as a fixed word in its sentence (sparkhilfe: one part per release)
PART_WORDS = {"sparkhilfe": {"windows": "Windows", "mac": "Mac"}}


def impact(sid, e=None):
    """What does not work while sid is gone: SVC's sentence, for SparkHilfe with the kind that is missing (fixed words)."""
    words = PART_WORDS.get(sid)
    parts = (e or {}).get("parts") or {}
    bad = [w for k, w in (words or {}).items() if parts.get(k) is False]
    if bad:
        return (f"Steuern bei der Spontanhilfe geht gerade nicht für {' und '.join(bad)}: das Programm fehlt oder passt "
                "nicht zur Prüfsumme; Ansehen läuft weiter.")
    return SVC[sid][2]


def _queue_all(item, now):
    import vorgaenge
    q = _read()["queue"]
    for uid in recipients():
        x = q.setdefault(uid, {"items": [], "tried": 0})
        x["items"] = (x["items"] + [dict(item, q=now)])[-MAX_QUEUE:]
        key = "dienst:" + item["s"]     # its card under Offen (admins only): a fixed sentence, closed when fine again
        if item["k"] in ("down", "warn"):
            vorgaenge.put(uid, "dienst", key, SVC[item["s"]][0] + (" ist ausgefallen" if item["k"] == "down" else " meldet ein Problem"),
                          impact(item["s"], (_read().get("svc") or {}).get(item["s"])), daten={"weg": "Zustand → Überblick"}, now=now, wieder=True)
        else:
            vorgaenge.done(uid, key, "wieder_da")


def night(uid, now):
    if profiles.settings(uid).get("svc_night") is not True:
        return False
    h = _hour(now)
    return h >= NIGHT[0] or h < NIGHT[1]


def _affected(c):
    """For "Internet weg": what does not work (the watched services behind it and the functions that need it)."""
    names = [SVC[s][0] for s, e in _read()["svc"].items() if s != "inet" and e.get("net") and s in active(c)]
    for key, name in NEEDS_NET:
        try:
            if features.admin_on(key, c) and name not in names and not (key == "search" and "Websuche (SearXNG)" in names):
                names.append(name)
        except KeyError:
            pass
    return names


def text(items, now, c=None):
    """(title, body) from the queued items: fixed words, names of services, times. Never an address or error."""
    c = features.chat_cfg() if c is None else c
    svc = _read()["svc"]
    per, warns = {}, []
    for it in items:
        if it.get("k") in ("warn", "fine"):     # a problem a service reports (warn): fixed words and numbers
            warns.append(it)
        else:
            per.setdefault(it["s"], []).append(it)
    gone, back, lines = [], [], []
    for s in SVC:
        its = per.get(s)
        if not its:
            continue
        last, downs = its[-1], [i for i in its if i["k"] == "down"]
        name = SVC[s][0]
        if last["k"] == "down" and (svc.get(s) or {}).get("st") == "down":
            gone.append(s)
            if s == "inet":
                aff = _affected(c)
                lines.insert(0, f"Internet weg seit {_hm(last['t'])}." + (f" Betroffen: {', '.join(aff)}." if aff else "")
                             + " Das Heimnetz läuft weiter.")
            else:
                n = max(int(i.get("n") or 0) for i in downs)
                wob = f" Wackelt: {n + 1} Ausfälle in der letzten halben Stunde." if n else ""
                lines.append(f"{name} antwortet seit {_hm(last['t'])} nicht. {impact(s, svc.get(s))}{wob}")
            continue
        back.append(s)
        up = last if last["k"] == "up" else {"t": now, "a": last["t"]}
        if downs:
            a = downs[0]["t"]
            more = f" {len(downs)} Ausfälle." if len(downs) > 1 else ""
            lines.append(f"{name} war von {_hm(a)} bis {_hm(up['t'])} weg ({_dur(up['t'] - a)}), läuft wieder.{more}")
        else:
            lines.append(f"{name} läuft wieder, war {_dur(up['t'] - up.get('a', up['t']))} weg.")
    still = [SVC[s][0] for s in SVC if (svc.get(s) or {}).get("st") == "down" and s not in gone]
    names = lambda ids: ", ".join(SVC[s][0] for s in ids)   # noqa: E731
    if gone:
        title = "⚠️ Internet weg" if gone == ["inet"] else "⚠️ " + names(gone) + " nicht erreichbar"
        if back:
            title += " · ✅ " + names(back) + " wieder da"
        if still:
            lines.append("Weiter weg: " + ", ".join(still) + ".")
    elif back:
        title = "✅ Wieder da: " + names(back)
        lines.append("Noch weg: " + ", ".join(still) + "." if still else "Alles läuft wieder.")
    else:
        bad = [it for it in warns if it["k"] == "warn"]
        title = ("⚠️ " + SVC[bad[-1]["s"]][0] + ": " + bad[-1]["w"]) if bad else "✅ " + SVC[warns[-1]["s"]][0] + " wieder in Ordnung"
    lines = [f"{SVC[it['s']][0]}: {it['w']}." if it["k"] == "warn" else f"{SVC[it['s']][0]}: wieder in Ordnung ({it['w']})."
             for it in warns] + lines
    return title[:120], " ".join(lines)[:600]


async def notes(now=None, only_due=False):
    """Sends what waits for each admin: one note per admin. At night (svc_night) it waits until 7 o'clock and then
    comes as one summary; one that did not get out is tried again every RETRY_GAP. Returns the number sent."""
    now = time.time() if now is None else now
    import live
    import notaus
    import push
    d, sent = _read(), 0
    allowed = set(recipients())
    for uid in list(d["queue"]):
        x = d["queue"][uid]
        x["items"] = [i for i in x.get("items", []) if isinstance(i, dict) and i.get("s") in SVC and now - i.get("q", now) < QUEUE_KEEP]
        if uid not in allowed or not x["items"]:
            d["queue"].pop(uid)
            continue
        if night(uid, now) or notaus.blocks("auto", uid):
            x["night"] = x.get("night") or (night(uid, now) and now)
            continue
        if only_due and not x.get("night") and now - (x.get("tried") or 0) < RETRY_GAP:
            continue
        if not push.reachable(uid, False):
            print("dienstwacht: admin profile without a device for notes, note dropped", flush=True)
            d["queue"].pop(uid)
            continue
        title, body = text(x["items"], now)
        if x.get("night"):
            title = "🌙 Heute Nacht: " + title.lstrip("⚠️✅ ")
        dev = str(profiles.settings(uid).get("svc_device") or "")
        try:
            n = await push.send(uid, title, body, tag="svc", private=False, to=dev if dev in profiles.CHOICES["svc_device"] else "")
        except Exception as e:
            print("dienstwacht: note", type(e).__name__, flush=True)
            n = 0
        if n:
            sent += 1
            d["queue"].pop(uid)
        else:
            x["tried"] = now
    if sent:
        live.event("Dienste", f"Ausfall-Hinweis an {sent} Admin{'s' if sent > 1 else ''}")
    _prune(now)
    _write()
    return sent


# ---------------------------------------------------------------- what pages, Live and the assistant see
def down(sid):
    e = _read()["svc"].get(sid)
    return bool(e and e.get("st") == "down" and admin_on())


# services that hang on the NAS by their nature (offsite, naszustand, nasquelle, nasablage: all reach it through nas.py):
# gone together they are one row even when one names the NAS by its address and another by its name
NAS_SVC = ("nas", "naszustand", "wissen", "ablage")


def gruppen(down):
    """Services gone on the same device (Dominik 2026-11-15 „meldungen oben sind zu arg“): lists of ids, in the order
    of SVC; two belong together when they share a device (e["wo"]) or both hang on the NAS (NAS_SVC)."""
    out = []
    for sid in [s for s in SVC if s in down]:
        wo, hit = set(down[sid].get("wo") or ()), None
        for g in out:
            if any(wo & set(down[o].get("wo") or ()) or (sid in NAS_SVC and o in NAS_SVC) for o in g):
                hit = g
                break
        if hit is None:
            out.append([sid])
        else:
            hit.append(sid)
    return out


def alerts(now=None):
    """The notes of every admin page (health.alerts): what is gone and what does not work; services gone on the same
    device as one row with what they take along."""
    if not admin_on():
        return []
    now = time.time() if now is None else now
    out = []
    down = {sid: e for sid, e in _read()["svc"].items() if e.get("st") == "down" and sid in SVC}
    for g in gruppen(down):
        since = min(down[s].get("since") or 0 for s in g)
        if len(g) == 1:
            sid = g[0]
            text = f"Gerade eingeschränkt: {SVC[sid][0]} antwortet seit {_hm(since, now)} nicht. {impact(sid, down[sid])}"
        else:
            wer = "Die NAS" if all(s in NAS_SVC for s in g) else "Ein Server"
            text = (f"Gerade eingeschränkt: {wer} antwortet seit {_hm(since, now)} nicht. Betroffen: "
                    + ", ".join(SVC[s][0] for s in g) + ".")
        out.append({"kind": "service", "level": "bad", "go": "Zustand → Dienste", "text": text})
    try:          # what a service reports by itself and the admins were told of (naszustand.py)
        import naszustand
        if "naszustand" not in _read()["skip"]:
            out += naszustand.alerts()
    except Exception:
        pass
    return out


def _state(e):
    st = e.get("st", "new")
    if st == "ok" and e.get("fails"):
        st = "wobble"
    return st


def for_live(now=None):
    """Live: a dot per service (fixed words), and the warnings at their node."""
    now = time.time() if now is None else now
    if not admin_on():
        return {}, []
    svc, hints = {}, []
    act = active()                                   # not set up or taken off the list: no dot, no line (Live shows only what exists)
    dot = {"ok": "ok", "wobble": "load", "down": "down", "inet": "down", "held": "off", "blocked": "off", "new": "load", "off": "off",
           "misch": "off", "pause": "pause"}
    rank = {"down": 3, "load": 2, "pause": 1, "off": 1, "ok": 0}   # two services at one node (Chats: verbund, turn): the worse
    for sid, e in _read()["svc"].items():
        if sid not in act:
            continue
        st = _state(e)
        node = SVC[sid][4]
        x = {"st": dot.get(st, "off"), "word": WORD.get(st, st), "ago": int(max(0, now - (e.get("checked") or now)))}
        if node not in svc or rank[x["st"]] > rank[svc[node]["st"]]:
            svc[node] = x
        if st == "down":   # at the service's own box only (the Spark column's step shows its dot, not the word twice)
            hints.append({"at": node, "level": "bad", "word": f"antwortet nicht seit {_hm(e.get('since') or now, now)}"})
        elif st == "inet":
            hints.append({"at": node, "level": "warn", "word": "wegen Internet weg"})
    return svc, hints


def overview(now=None):
    now = time.time() if now is None else now
    d = _read()
    c = features.chat_cfg()
    on = admin_on(c)
    act = active(c) if on else {}
    day = time.strftime("%Y-%m-%d", time.localtime(now))
    rows = []
    for sid, (de, en, what, pace, _) in SVC.items():
        e = d["svc"].get(sid) or {}
        parts = e.get("parts") or {}
        today = sum(1 for x in d["log"] if x["s"] == sid and time.strftime("%Y-%m-%d", time.localtime(x["a"])) == day)
        rows.append({"id": sid, "name": [de, en], "what": what, "watched": sid not in d["skip"], "set": sid in act or sid in d["skip"] and sid in active_all(c),
                     "st": (_state(e) if sid in act else "off"), "since": e.get("since") if e.get("st") in ("down", "inet") else None,
                     "checked": e.get("checked"), "today": today, "every": pace // 60,
                     "parts": {"n": len(parts), "bad": sum(1 for v in parts.values() if not v)} if len(parts) > 1 and sid != "inet" else None})
    log = [{"id": x["s"], "name": [SVC[x["s"]][0], SVC[x["s"]][1]], "a": x["a"], "b": x.get("b")}
           for x in reversed(d["log"]) if (x.get("b") or now) > now - KEEP_LOG][:20]
    return {"on": on, "paused": on and _paused(now), "services": rows, "log": log, "words": WORD,
            "admins": len(recipients()) if on else 0}


def active_all(c):
    """What could be looked at (also the ones the admin took off the list)."""
    d = _read()
    skip, d["skip"] = d["skip"], []
    try:
        return active(c)
    finally:
        d["skip"] = skip


# ---------------------------------------------------------------- the assistant (Hinweis, wenn ein Dienst fehlt)
class Down(RuntimeError):
    pass


def _mine(sid, uid):
    """Whether the profile's own address of that service is the one that is gone (Home Assistant, mail, calendar)."""
    e = _read()["svc"].get(sid) or {}
    parts = e.get("parts") or {}
    if sid == "ha":
        keys = [k for k, p in _ha_parts().items() if uid in p["uids"]]
    elif sid == "mail":
        keys = [k for k, p in _mail_parts().items() if uid in p["uids"]]
    elif sid == "cal":
        keys = [k for k, p in _cal_parts().items() if uid in p["uids"]]
    else:
        return True
    return bool(keys) and all(parts.get(k) is False for k in keys)


def _tool_gone(name, uid):
    """(service id, since) when the Dienst-Wächter sees this tool's service gone for this profile, else None. Only
    with the switches; never for guests."""
    sid = TOOL_SVC.get(name)
    if not sid or not uid or not features.allowed("dienstnutzer", uid):
        return None
    e = _read()["svc"].get(sid) or {}
    inet = (_read()["svc"].get("inet") or {}).get("st") == "down"
    if e.get("st") == "down" and _mine(sid, uid):
        return sid, e.get("since")
    if inet and (sid in ("inet", "web") or e.get("st") == "inet" or e.get("net")):
        return "inet", _read()["svc"]["inet"].get("since")
    return None


def tool_gone(name, uid):
    """Whether the Dienst-Wächter sees this tool's service gone for this profile (no log line)."""
    return bool(_tool_gone(name, uid))


def down_sentence(name, uid, en=False):
    """The person's sentence for a tool whose service is gone ("Mail ist gerade nicht erreichbar (seit 09:12).
    Versuch es bitte später noch einmal."), else ''. One source for tool_down (the model's instruction) and
    gesperrt.py (the panel's fixed answer before any model)."""
    g = _tool_gone(name, uid)
    if not g:
        return ""
    svc, since = g
    print(f"dienstwacht: {name} not tried, {svc} is gone", flush=True)
    if en:
        return f"{SVC[svc][1]} is not reachable right now (since {_hm(since or time.time())}). Please try again later."
    return f"{SVC[svc][0]} ist gerade nicht erreichbar (seit {_hm(since or time.time())}). Versuch es bitte später noch einmal."


def tool_down(name, uid):
    """The model's instruction for a tool whose service the Dienst-Wächter sees gone, else ''."""
    g = _tool_gone(name, uid)
    if not g:
        return ""
    de = down_sentence(name, uid)
    return (f"Not done: the service {SVC[g[0]][1]} is not reachable right now, the Spark's service watch sees it gone. "
            f"Tell the user exactly this in one or two short sentences, in their language: \"{de}\" Do not guess an "
            "answer, do not try again, do not offer a workaround.")


# ---------------------------------------------------------------- loop
async def loop():
    while True:
        await asyncio.sleep(LOOP)
        try:
            await round_once()
        except Exception as e:
            print("dienstwacht: loop", type(e).__name__, flush=True)


# ---------------------------------------------------------------- routes (admin)
@router.get("/api/admin/svcwatch", dependencies=[Depends(auth)])
def admin_get(request: Request):
    guard.limit(request, "svcwatch", admin=True)
    return overview()


@router.post("/api/admin/svcwatch/check", dependencies=[Depends(auth)])
async def admin_check(request: Request):
    """Zustand → Dienste → „Jetzt prüfen“: every service once now (counts like a normal round)."""
    guard.limit(request, "svcwatchnow", admin=True)
    if not admin_on():
        raise HTTPException(409, "Der Dienst-Wächter ist aus (Funktionen → Dienst-Wächter).")
    await round_once(force=True)
    return overview()


@router.put("/api/admin/svcwatch/{sid}", dependencies=[Depends(auth)])
async def admin_watch(sid: str, request: Request):
    """Takes a service off the list (or back on): it is not looked at and nobody hears of it."""
    guard.limit(request, "svcwatch", admin=True)
    if sid not in SVC:
        raise HTTPException(404, "no such service")
    on = (await json_body(request, 64)).get("on")
    if not isinstance(on, bool):
        raise HTTPException(400, "on: true or false")
    d = _read()
    d["skip"] = [s for s in d["skip"] if s != sid] + ([] if on else [sid])
    if not on and (d["svc"].get(sid) or {}).get("st") == "down":
        _close(sid, time.time())
    if not on:
        d["svc"].pop(sid, None)
    _due.pop(sid, None)
    _write()
    elev = None if request.scope.get("speech_main_admin") else request.scope.get("speech_coadmin")
    guard.log("svcwatch", by="main" if not elev else elev["id"], detail=f"Dienst-Wächter: {SVC[sid][0]} {'an' if on else 'aus'}")
    return overview()
