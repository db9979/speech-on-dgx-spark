"""Zustand → Überblick → Rechner (Dominik 2026-10-16, Variante 1): this device's card, with a tile on top and curves
of the last 20 minutes. The models run behind the endpoints of Einstellungen → Endpunkte; their computers are theirs.

    probe()           every 3 s from the panel's sampler: measures this computer (rechner.messen), keeps the curves
                      and checks the warnings
    fuer_status()     /api/status "rechner": the card (numbers, fixed words, curves, level, warnings, the stalls of the
                      panel's loop, loopwacht.view)
    alerts()          the warnings for „Braucht dich“ (health.alerts), each with the way to the card
    for_live()        Zustand → Live: the box „Panel-Rechner“, numbers only

„Wer rechnet gerade“ (Dominik 2026-10-18 „1a 2a 3a 4b“): the card lists the services by their share of the computer's
CPU (rechner.dienste_cpu, systemd's counters), the panel with its parts (rechenteile.py), and the rest of the system;
„spitze“ names the biggest for the tile, Live and the Steuerzentrale, the curve „top“ keeps it every 3 s for the strip
of the last 20 minutes (below LEERLAUF_PCT nobody: idle). Names come only from DIENST_NAMEN and TEIL_NAMEN (de/en).
Since 2026-10-20 (Spiegel-Karten) the card's list „wer“ stands still: always ZEILEN lines in a fixed order, chosen over
the last 20 minutes, 0 % instead of gone, the rest always.

The warnings follow fixed rules (never a model): TEMP_WARN °C or warmer (back below TEMP_OK), throttled or
under-voltage now (the Raspberry Pi's firmware flags), less than RAM_MIN_GIB available memory, less than
PLATTE_MIN_PCT % free disk. One log line per change ("rechner: hinweis <art> an|aus").
"""
import os
import sys
import threading
import time
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import rechner  # noqa: E402
from rechner import DIENST_NAMEN  # noqa: E402
from common import run  # noqa: E402

VERLAUF = 400          # samples, one every 3 s (the sampler): 20 minutes
PUNKTE = 100           # points per curve on the page
FENSTER_S = 1200       # seconds a curve shows
TEMP_WARN, TEMP_OK = 80, 75      # °C (a Raspberry Pi throttles from 85 °C)
PLATTE_MIN_PCT = 10    # % free disk
RAM_MIN_GIB = 0.5      # GiB available memory
DIENSTE_S = 15         # seconds the unit states are kept
# this computer's own units shown as chips
PANEL_UNITS = {"turn": "speech-spark-turn", "notasr": "speech-spark-notasr", "nottts": "speech-spark-nottts",
               "gehaeuse": "speech-spark-gehaeuse",
               "schirm": "speech-spark-schirm", "guacd": "speech-spark-guacd"}
# the parts that run only for a job and then stop again: the stand-ins of the Notbetrieb (only while an endpoint is
# gone), the case's setup (Einrichten/Entfernen; the case itself runs in the panel), guacd (the panel starts it for a
# screen). Resting („inactive“) is their normal state, so the chip says BEREIT instead of looking like an outage
# (Dominik 2026-10-21); a Gehäuse with the switch off is not shown
ABRUF = ("notasr", "nottts", "gehaeuse", "guacd")
BEREIT = "bereit"
ZAHLEN = {"cpu": (0, 100), "kerne": (0, 4096), "last": (0, 10000), "ram_total": (0, 65536), "ram_frei": (0, 65536),
          "ram_cache": (0, 65536), "ram_pct": (0, 100), "swap": (0, 65536), "platte_total": (0, 1e6),
          "platte_frei": (0, 1e6), "platte_pct": (0, 100), "netz_rx": (0, 1e18), "netz_tx": (0, 1e18),
          "netz_mbit": (0, 1e6), "laeuft_s": (0, 1e10), "temp": (-50, 150), "strom": (0, 2 ** 32), "t": (0, 1e12)}
WORTE = ("name", "geraet", "system")
LEERLAUF_PCT = 5       # % of the whole CPU: below it the biggest service does not count as working (grey in the strip)
ZEILEN = 6             # services listed per card, the others count for the rest
DARIN = 3              # the panel's biggest parts in its line „darin“
REST_MIN = 0.5         # % below which no rest line is shown
# the parts inside the panel (rechenteile.py); a background job („bg:<job>“) shows its fixed name from the code
TEIL_NAMEN = {"anfragen": ("Anfragen und Seiten", "Requests and pages"), "bedeutungssuche": ("Bedeutungssuche", "Meaning search"),
              "nachsortieren": ("Nachsortieren", "Re-ranking"), "wissenmessen": ("Wissen messen", "Measuring knowledge"),
              "auslassen": ("Ordner auslassen", "Leaving out folders"),
              "loopwacht": ("Hänge-Wächter", "Stall watch"), "aufraeumen": ("Chat löschen", "Deleting a chat"),
              "halive": ("Home Assistant live", "Home Assistant live"),
              "weitere": ("Weitere Threads", "Other threads"), "uebrig": ("Kurze Programme und Rest", "Short programs and rest")}
# the warnings: kind -> level
ARTEN = {"heiss": "warn", "drossel": "warn", "strom": "bad", "ram": "bad", "platte": "warn"}

_lock = threading.Lock()
_verlauf = {"panel": deque(maxlen=VERLAUF)}
_letzt = {"panel": None}     # the last measurement
_netz = {"panel": (None, None)}   # MB/s received, sent
_dienste = {"t": 0.0, "d": []}
_warn = {}             # kind -> value while the warning is on

def _name(namen, i):
    if i.startswith("bg:"):
        return {"name": i[3:], "en": i[3:]}
    de, en = namen.get(i, (i, i))
    return {"name": de, "en": en}


def rechnen(k, m):
    """„Wer rechnet gerade“: the biggest services first (at most ZEILEN), the panel with its parts, then the rest of
    the computer's CPU; [] while not measured (first round)."""
    d = (m or {}).get("dienste_cpu")
    if not isinstance(d, dict):
        return []
    liste = [{"id": i, **_name(DIENST_NAMEN, i), "pct": v} for i, v in sorted(d.items(), key=lambda x: -x[1])[:ZEILEN]]
    teile = m.get("teile") if k == "panel" else None
    for x in liste:
        if x["id"] == "panel" and isinstance(teile, dict):
            x["teile"] = [{"id": i, **_name(TEIL_NAMEN, i), "pct": v} for i, v in teile.items()]
            uebrig = round(x["pct"] - sum(teile.values()), 1)
            if uebrig >= REST_MIN:
                x["teile"].append({"id": "uebrig", **_name(TEIL_NAMEN, "uebrig"), "pct": uebrig})
    cpu = m.get("cpu")
    rest = round(cpu - sum(x["pct"] for x in liste), 1) if isinstance(cpu, (int, float)) else None
    if rest is not None and rest >= REST_MIN:
        liste.append({"id": "rest", **_name(DIENST_NAMEN, "rest"), "pct": rest})
    return liste


def _reihe(i):
    """The fixed place of a service in „Wer rechnet gerade“: the order of DIENST_NAMEN, an unknown id after them."""
    keys = list(DIENST_NAMEN)
    return (keys.index(i), "") if i in keys else (len(keys), i)


def wer(k, m):
    """„Wer rechnet gerade“ that stands still (Dominik 2026-10-20 „so umsetzen“, plan rechner-karten/plan.md): always
    ZEILEN lines (None where nobody is), chosen by the share over the last 20 minutes and shown in the fixed order of
    DIENST_NAMEN, each with its share now (0 while it rests), then the rest of the system, always; on the panel
    computer its biggest DARIN parts for the line „darin“. A service that comes or goes only changes a line's name."""
    d = (m or {}).get("dienste_cpu")
    if not isinstance(d, dict):
        return {"gemessen": False, "zeilen": [None] * ZEILEN, "rest": None, "darin": []}
    with _lock:
        v = list(_verlauf[k])
    summe = dict(d)
    for x in v:
        for i, p in (x.get("d") or {}).items():
            summe[i] = summe.get(i, 0) + p
    wahl = sorted(sorted(summe, key=lambda i: (-summe[i], i))[:ZEILEN], key=_reihe)
    zeilen = [{"id": i, **_name(DIENST_NAMEN, i), "pct": d.get(i, 0.0)} for i in wahl]
    cpu = m.get("cpu")
    rest = max(0.0, round(cpu - sum(x["pct"] for x in zeilen), 1)) if isinstance(cpu, (int, float)) else None
    teile = m.get("teile") if k == "panel" and isinstance(m.get("teile"), dict) else {}
    darin = [{"id": i, **_name(TEIL_NAMEN, i), "pct": p} for i, p in sorted(teile.items(), key=lambda x: (-x[1], x[0]))[:DARIN]]
    return {"gemessen": True, "zeilen": zeilen + [None] * (ZEILEN - len(zeilen)),
            "rest": None if rest is None else {"id": "rest", **_name(DIENST_NAMEN, "rest"), "pct": rest}, "darin": darin}


def spitze(k, m):
    """The biggest service (the panel: its biggest part) when it takes at least LEERLAUF_PCT % of the CPU, else None."""
    liste = [x for x in rechnen(k, m) if x["id"] != "rest"]
    if not liste or liste[0]["pct"] < LEERLAUF_PCT:
        return None
    x = liste[0]
    t = max(x.get("teile") or [], key=lambda y: y["pct"], default=None)
    if t is None:
        return {"id": x["id"], "name": x["name"], "en": x["en"], "pct": x["pct"]}
    return {"id": "panel/" + t["id"], "name": "Panel · " + t["name"], "en": "Panel · " + t["en"], "pct": t["pct"]}


def _rate(alt, neu):
    """MB/s received and sent between two measurements, None without both."""
    try:
        dt = neu["t"] - alt["t"]
        if dt <= 0 or neu["netz_rx"] < alt["netz_rx"] or neu["netz_tx"] < alt["netz_tx"]:
            return None, None
        return round((neu["netz_rx"] - alt["netz_rx"]) / dt / 1e6, 2), round((neu["netz_tx"] - alt["netz_tx"]) / dt / 1e6, 2)
    except (TypeError, KeyError):
        return None, None


def _nehmen(k, m, now):
    with _lock:
        alt = _letzt[k]
        if alt is not None and alt.get("t") == m.get("t"):
            return False                   # the same measurement again
        if alt is not None:
            _netz[k] = _rate(alt, m)
        _letzt[k] = m
        rx, tx = _netz[k]
        sp = spitze(k, m)
        _verlauf[k].append({"t": now, "cpu": m.get("cpu"), "frei": m.get("ram_frei"), "temp": m.get("temp"),
                            "netz": round(rx + tx, 2) if rx is not None else None,
                            "top": sp and sp["id"], "top_name": sp and (sp["name"], sp["en"]),
                            "d": dict(m["dienste_cpu"]) if isinstance(m.get("dienste_cpu"), dict) else None})
    return True


def probe(now=None, mono=None):
    """One round of the sampler."""
    now = time.time() if now is None else now
    import rechenteile
    p = rechner.messen()
    p["teile"] = rechenteile.messen()        # the parts inside the panel
    _nehmen("panel", p, now)
    warnungen(mono)
    return True


def _setzen(art, wert):
    with _lock:
        war = art in _warn
        if wert is None:
            _warn.pop(art, None)
        else:
            _warn[art] = wert
    if war != (wert is not None):
        print(f"rechner: hinweis {art} {'an' if wert is not None else 'aus'}", flush=True)


def warnungen(mono=None):
    """The fixed rules over the last values (one log line per change)."""
    with _lock:
        p = dict(_letzt["panel"] or {})
        heiss = "heiss" in _warn
    t = p.get("temp")
    _setzen("heiss", t if t is not None and (t >= TEMP_WARN or heiss and t >= TEMP_OK) else None)
    flags = p.get("strom")
    _setzen("drossel", True if flags is not None and flags & 0x4 else None)
    _setzen("strom", True if flags is not None and flags & 0x1 else None)
    frei = p.get("ram_frei")
    _setzen("ram", frei if frei is not None and frei < RAM_MIN_GIB else None)
    pct = p.get("platte_pct")
    _setzen("platte", (p.get("platte_frei"), pct) if pct is not None and 100 - pct < PLATTE_MIN_PCT else None)


def alerts():
    """The warnings for „Braucht dich“: fixed sentences with numbers, the way to the card."""
    with _lock:
        w = dict(_warn)
    texte = {
        "heiss": lambda v: f"Der Panel-Rechner ist {v:.0f} °C warm (Hinweis ab {TEMP_WARN} °C, ein Raspberry Pi drosselt ab 85 °C).",
        "drossel": lambda v: "Der Panel-Rechner drosselt gerade: zu warm oder zu wenig Strom.",
        "strom": lambda v: "Der Panel-Rechner bekommt zu wenig Strom: Netzteil oder Kabel sind zu schwach.",
        "ram": lambda v: f"Der Panel-Rechner hat nur noch {v:.1f} GiB Arbeitsspeicher frei.",
        "platte": lambda v: f"Auf dem Panel-Rechner sind nur noch {v[0]:g} GB frei ({v[1]:.0f} % belegt).",
    }
    return [{"kind": "rechner", "level": ARTEN[a], "go": "Zustand → Überblick → Rechner", "text": texte[a](v)}
            for a, v in w.items() if a in texte]


def _zustand(teil, st):
    """The chip's state: systemd's word, a resting on-demand part (ABRUF) as BEREIT."""
    return BEREIT if teil in ABRUF and st == "inactive" else st


def _dienste_panel(now):
    """This computer's own units that are installed: the panel itself, TURN, Notbetrieb, Gehäuse (only with its
    switch on), Steuerzentrale."""
    with _lock:
        if now - _dienste["t"] < DIENSTE_S:
            return list(_dienste["d"])
    out = [{"id": "panel", "state": "active", **_name(DIENST_NAMEN, "panel")}]
    code, txt = run(["systemctl", "show", *PANEL_UNITS.values(), "-p", "Id,ActiveState,LoadState"])
    seen = {}
    for block in txt.split("\n\n") if code == 0 else []:
        props = dict(x.split("=", 1) for x in block.splitlines() if "=" in x)
        seen[props.get("Id", "").removesuffix(".service")] = props
    import gehaeuse as case
    gehaeuse = case.admin_on()
    for teil, unit in PANEL_UNITS.items():
        props = seen.get(unit) or {}
        st = props.get("ActiveState", "")
        if teil == "gehaeuse" and not gehaeuse and st != "failed":
            continue
        if props.get("LoadState") == "loaded" and st.replace("-", "").isalpha() and len(st) <= 20:
            out.append({"id": teil, "state": _zustand(teil, st), **_name(DIENST_NAMEN, teil)})
    with _lock:
        _dienste.update(t=now, d=out)
    return out


def kurven(k):
    with _lock:
        v = list(_verlauf[k])
    v = [x for x in v if x["t"] >= v[-1]["t"] - FENSTER_S] if v else v
    v = v[::max(1, -(-len(v) // PUNKTE))]
    keys = ("cpu", "frei", "temp", "netz", "top")
    return {key: [x.get(key) for x in v] for key in keys}


def namen(k):
    """The names (de, en) of the ids in the strip „top“ of the last 20 minutes."""
    with _lock:
        v = list(_verlauf[k])
    return {x["top"]: list(x["top_name"]) for x in v if x.get("top") and x.get("top_name")}


def karte(k, now=None, mono=None):
    """This computer's card: numbers, fixed words, curves, level and its warnings (kinds)."""
    now = time.time() if now is None else now
    with _lock:
        m = dict(_letzt[k] or {})
        rx, tx = _netz[k]
        w = {a for a in _warn if a in ARTEN}
    out = {"id": k, **{x: m.get(x) for x in (*ZAHLEN, *WORTE, "luefter") if x not in ("t", "netz_rx", "netz_tx", "strom")},
           "netz_rx_mbs": rx, "netz_tx_mbs": tx, "hinweise": sorted(w), "kurven": kurven(k),
           "wer": wer(k, m), "spitze": spitze(k, m), "namen": namen(k)}
    flags = m.get("strom")
    out["strom"] = None if flags is None else dict(zip(("spannung", "drossel"), rechner.strom_worte(flags)))
    from core import app_version
    import loopwacht
    out.update(ok=bool(m), stumm_s=None, version=app_version(), temp_warn=TEMP_WARN,
               dienste=_dienste_panel(time.monotonic() if mono is None else mono),
               haenger=loopwacht.view(now))   # the Hänge-Wächter: stalls of the panel's loop, numbers only
    import geraetebild
    out["bild"] = geraetebild.fuer_karte(k, m.get("geraet"))    # the drawing that fits, or the admin's own photo
    lv = {ARTEN[a] for a in w}
    out["stufe"] = "bad" if "bad" in lv or not out["ok"] else "warn" if "warn" in lv else "ok"
    return out


def last(k):
    """The last CPU and RAM load of this computer in % ("panel"), None where not measured yet: the OLED page "Pi"
    (gehaeuse.py, Dominik 2026-10-17 "1a")."""
    with _lock:
        m = dict(_letzt.get(k) or {})
    tot, frei = m.get("ram_total"), m.get("ram_frei")
    ram = round(100 * (tot - frei) / tot) if isinstance(tot, (int, float)) and isinstance(frei, (int, float)) and tot > 0 else None
    return {"cpu": m.get("cpu"), "ram": ram}


def fuer_status(now=None, mono=None):
    """/api/status "rechner": this computer's card."""
    return {"an": True, "liste": [karte("panel", now, mono)]}


def for_live():
    """Zustand → Live: the box „Panel-Rechner“, numbers only (no name, no address)."""
    with _lock:
        p = dict(_letzt["panel"] or {})
    belegt = (p["ram_total"] - p["ram_frei"]) if p.get("ram_total") is not None and p.get("ram_frei") is not None else None
    import loopwacht
    return {"on": True, "panel": {"cpu": p.get("cpu"), "belegt": belegt, "total": p.get("ram_total"), "temp": p.get("temp"),
                                  "platte": p.get("platte_pct"), "haenger": loopwacht.view()["n"], "spitze": spitze("panel", p)}}
