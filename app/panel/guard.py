"""Protection of the logins: lockout after wrong passwords or PINs, requests from foreign pages,
and the change log (who changed what, from where).

Lockout: after MAX_FAILS wrong attempts from one address within WINDOW seconds (or MAX_NAME_FAILS
for one profile name or the admin password, from anywhere), logins from there are refused for a
while; every new lockout doubles the wait, up to LOCK_MAX. On top, a name gets at most DAY_FAILS
wrong attempts in 24 hours. The locks of a name do not apply to addresses that logged in to it
before (KNOWN), nor for browsers that logged in to it before (cookie speech_known, only its hash is
kept; such a browser also passes the lock of its address), so a stranger guessing cannot lock
the owner out at home or on the phone. A correct login clears the counter. Kept in STATE/guard.json, so a restart of the panel does not reset the count; the
kept entries are pruned and capped (MAX_KEYS), so made-up names and changing addresses cannot grow it.

Reverse proxy: X-Forwarded-For is only taken from the addresses in panel.trusted_proxies (also a Docker
network on this host, for a proxy in a container: proxy_entry), or from a proxy on this host (loopback) while that
list is empty. Any other device could otherwise claim to be
any address and get around the lockout.

Foreign pages: a page from another site (also another port on the same host, e.g. another web app
on the Spark) must not use the browser's login cookies to change anything here. Changing requests
that carry a login cookie must come from the panel's own page (Origin or Sec-Fetch-Site).

Change log: STATE/audit.log, one JSON line per event (plan plaene/sicheres-ki-system, Dominik 2026-10-18 "1-3").
Every line carries "p", the SHA-256 of the line before it (also across files), so a line changed, taken out or put
in breaks the chain; verify() walks it, chain_daily() checks it once a day (journal line with the head, an alert
on the admin pages when it breaks) and offsite.py puts a sealed copy on the NAS next to the daily backup, which
"Protokoll prüfen" compares (offsite.compare_audit). At AUDIT_MAX bytes the file moves to audit.log.1, .2, …;
rotated files go after AUDIT_DAYS days, and never more than AUDIT_FILES are kept.
"""
import fcntl
import hashlib
import ipaddress
import json
import os
import threading
import time
from collections import deque
from urllib.parse import urlsplit

from fastapi import HTTPException
from fastapi.responses import JSONResponse

from common import STATE, write_json

MAX_FAILS, MAX_NAME_FAILS, WINDOW = 5, 10, 15 * 60
LOCK_FIRST, LOCK_MAX = 60, 3600
DAY_FAILS, KNOWN = 30, 20
MAX_KEYS = 2000
KNOWN_COOKIE = "speech_known"
_fails, _locks, _day, _known = {}, {}, {}, {}
BASIC = "\0basic"
ADMIN = "\0admin"
_lock = threading.Lock()

AUDIT = os.path.join(STATE, "audit.log")
AUDIT_MAX = 1_000_000   # one file; then it moves to audit.log.1 and the chain goes on in a new one
AUDIT_DAYS = 366        # a rotated file whose last line is older than this goes
AUDIT_FILES = 60        # and never more rotated files than this (60 MB)
GENESIS = "0" * 64      # "p" of the very first line
AUDIT_LOCK = os.path.join(STATE, "audit.log.lock")   # one writer at a time, also from the command line
SAVED = os.path.join(STATE, "guard.json")


def _k(key):
    return "|".join(key)


def _prune(now):
    """Forget what no longer counts, and cap what is kept (called with _lock held)."""
    for k in [k for k, q in _fails.items() if not q or now - q[-1] > WINDOW]:
        _fails.pop(k, None)
    for k in [k for k, v in _locks.items() if v[0] < now - LOCK_MAX * 4]:
        _locks.pop(k, None)
    for k in [k for k, q in _day.items() if not q or now - q[-1] > 86400]:
        _day.pop(k, None)
    for d, age in ((_fails, lambda q: q[-1]), (_locks, lambda v: v[0]), (_day, lambda q: q[-1])):
        if len(d) > MAX_KEYS:
            for k in sorted(d, key=lambda k: age(d[k]))[:len(d) - MAX_KEYS]:
                d.pop(k, None)


def _save():
    """Locks, the 24 hour counts and the known addresses survive a restart (called with _lock held)."""
    data = {"locks": {_k(k): v for k, v in _locks.items()}, "day": {_k(k): list(v) for k, v in _day.items()},
            "known": {_k(k): sorted(v) for k, v in _known.items()}}
    try:
        write_json(SAVED, data, mode=0o600)
    except OSError:
        pass


def _restore():
    try:
        with open(SAVED) as f:
            data = json.load(f)
        now = time.time()
        for k, v in data.get("locks", {}).items():
            if v[0] > now - LOCK_MAX * 4:  # an old level does not double new waits for ever
                _locks[tuple(k.split("|", 1))] = (float(v[0]), int(v[1]))
        for k, v in data.get("day", {}).items():
            _day[tuple(k.split("|", 1))] = deque((t for t in v if now - t < 86400), maxlen=DAY_FAILS)
        for k, v in data.get("known", {}).items():
            _known[tuple(k.split("|", 1))] = set(v[-KNOWN:])
    except (OSError, ValueError, TypeError, IndexError):
        pass


_restore()


def _proxies():
    try:
        from common import load_config
        return [str(x) for x in load_config().get("panel", {}).get("trusted_proxies", []) or []]
    except Exception:
        return []


# A reverse proxy in Docker on the panel's computer (Dominik 2026-12-03, the proxy moved from the NAS onto the Pi):
# its address in the Docker network can change with every restart, so panel.trusted_proxies also takes such a
# network. Only one inside DOCKER_NETS and at most DOCKER_HOSTS addresses large: a home network (192.168.x.x,
# 10.x.x.x) never fits in, else every device there could name any sender.
DOCKER_NETS = (ipaddress.ip_network("172.16.0.0/12"),)
DOCKER_PREFIX = 16      # a network /16 or smaller (Docker's own default size)


def proxy_entry(x):
    """One entry of panel.trusted_proxies: an IP address, or a Docker network (see DOCKER_NETS). The entry as
    ip_address or ip_network, None when it is neither."""
    x = str(x or "").strip()
    try:
        return ipaddress.ip_address(x)
    except ValueError:
        pass
    try:
        net = ipaddress.ip_network(x, strict=True)
    except ValueError:
        return None
    if net.version == 4 and net.prefixlen >= DOCKER_PREFIX and any(net.subnet_of(d) for d in DOCKER_NETS):
        return net
    return None


def is_proxy(addr, proxies=None):
    """The address is one of the reverse proxies the admin listed (panel.trusted_proxies), also inside a listed
    Docker network."""
    try:
        ip = ipaddress.ip_address(str(addr or "").split("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    for x in (_proxies() if proxies is None else proxies):
        e = proxy_entry(x)
        if e is not None and (ip in e if isinstance(e, ipaddress.IPv4Network) else ip == e):
            return True
    return False


def client_ip(request):
    """The browser's address. Behind a reverse proxy in the LAN (the direct peer is a private or
    loopback address) the proxy's X-Forwarded-For says who it is, else every user would share the
    proxy's address and one bad guesser would lock everybody out."""
    peer = (request.client.host if request.client else "") or "?"
    fwd = request.headers.get("x-forwarded-for", "")
    if fwd and forward_trusted(request):
        return fwd.split(",")[-1].strip()[:64] or peer
    return peer


_hinted = set()


def forward_trusted(request):
    """X-Forwarded-For counts only from a listed proxy (or from this host while none is listed)."""
    peer = (request.client.host if request.client else "") or "?"
    proxies = _proxies()
    if proxies:
        return is_proxy(peer, proxies)
    try:
        if ipaddress.ip_address(peer).is_loopback:
            return True
    except ValueError:
        return False
    if _first_hint(peer):
        print(f"guard: X-Forwarded-For from {peer} ignored; enter the reverse proxy under "
              "Einstellungen -> Sicherheit (panel.trusted_proxies)", flush=True)
    return False


HINTED = os.path.join(STATE, "guard-xff-hinted.json")


def _first_hint(peer, now=None):
    """The hint above once per day and address, also across panel restarts (every update restarts the
    panel; the log on tars had it 39 times a day for the same proxy)."""
    day = time.strftime("%Y-%m-%d", time.localtime(time.time() if now is None else now))
    if not _hinted:
        try:
            with open(HINTED) as f:
                d = json.load(f)
            if isinstance(d, dict) and d.get("day") == day and isinstance(d.get("peers"), list):
                _hinted.update(str(x)[:64] for x in d["peers"][:20])
            _hinted.add("day:" + str(d.get("day") if isinstance(d, dict) else ""))
        except (OSError, ValueError):
            pass
    if "day:" + day not in _hinted:
        _hinted.clear()
        _hinted.add("day:" + day)
    if peer in _hinted or len(_hinted) > 20:
        return False
    _hinted.add(peer)
    try:
        write_json(HINTED, {"day": day, "peers": sorted(x for x in _hinted if not x.startswith("day:"))})
    except OSError:
        pass
    return True


def from_lan(request):
    """The direct peer is in the LAN (a reverse proxy there may set X-Forwarded-* headers)."""
    try:
        ip = ipaddress.ip_address(request.client.host if request.client else "")
        return ip.is_private or ip.is_loopback
    except ValueError:
        return False


def https(request):
    """The browser talks https to the panel or to the reverse proxy in front of it."""
    proto = request.headers.get("x-forwarded-proto", "") if from_lan(request) else ""
    return request.url.scheme == "https" or proto.split(",")[0].strip().lower() == "https"


def _keys(request, name=None):
    if name == BASIC:  # scripts with HTTP Basic: counted apart, so a stale browser login cannot lock the page
        return [("basic", client_ip(request))]
    keys = [("ip", client_ip(request))]
    if name:
        keys.append(("name", str(name).strip().lower()[:60]))
    return keys


def _browser(request):
    raw = request.cookies.get(KNOWN_COOKIE, "")
    if not raw or len(raw) > 100:
        return None
    return "b:" + hashlib.sha256(raw.encode()).hexdigest()


def _applies(k, ip, browser=None):
    """A name's lock does not hold for a browser that logged in to that name before. Only the browser
    counts, not the address: a housemate behind the same address (or with a profile of their own,
    whose browser is known for that other name) must not guess this name's PIN without any limit."""
    if browser and k[0] == "ip" and any(browser in v for v in _known.values()):
        return False  # a browser that logged in here before (e.g. all users behind one proxy address)
    return k[0] != "name" or not browser or browser not in _known.get(k, ())


def wait_left(request, name=None):
    """Seconds until a login from here (or for this name) is allowed again, 0 if it is now."""
    now = time.time()
    ip, browser = client_ip(request), _browser(request)
    with _lock:
        return max([int(_locks.get(k, (0, 0))[0] - now) + 1 for k in _keys(request, name)
                    if _locks.get(k, (0, 0))[0] > now and _applies(k, ip, browser)] or [0])


def check(request, name=None):
    """Raises 429 while logins from here (or for this name) are locked."""
    left = wait_left(request, name)
    if left:
        raise HTTPException(429, f"too many wrong attempts, try again in {_human(left)}",
                            headers={"Retry-After": str(left)})


def failed(request, name=None, what="login"):
    now = time.time()
    _watch(request, "login")
    locked = 0
    with _lock:
        for k in _keys(request, name):
            q = _fails.setdefault(k, deque(maxlen=MAX_NAME_FAILS))
            q.append(now)
            limit = MAX_NAME_FAILS if k[0] == "name" else MAX_FAILS
            recent = [t for t in q if now - t < WINDOW]
            if len(recent) >= limit:
                level = _locks.get(k, (0, 0))[1] + 1
                secs = min(LOCK_MAX, LOCK_FIRST * 2 ** (level - 1))
                _locks[k] = (now + secs, level)
                q.clear()
                locked = max(locked, secs)
            if k[0] == "name":
                day = _day.setdefault(k, deque(maxlen=DAY_FAILS))
                day.append(now)
                if len(day) >= DAY_FAILS and now - day[0] < 86400:  # the day's guesses are used up
                    until = day[0] + 86400
                    if until > _locks.get(k, (0, 0))[0]:
                        _locks[k] = (until, _locks.get(k, (0, 0))[1])
                        locked = max(locked, int(until - now))
        _prune(now)
        _save()
    log(what + "_failed", ip=client_ip(request), name="" if name in (BASIC, ADMIN) else name, locked=locked or None)
    try:   # Zustand → Live: the Eingang list (sender shortened, no name)
        import live
        live.refused(request, what, locked)
    except Exception:
        pass


def succeeded(request, name=None, response=None):
    """A correct login. With response, the browser gets the cookie that lets it past this name's
    lock next time (strangers' guesses then cannot lock it out, also from a new address)."""
    ip = client_ip(request)
    browser = _browser(request)
    if response is not None and name and name != BASIC:
        import secrets
        raw = request.cookies.get(KNOWN_COOKIE, "")
        if not browser:
            raw = secrets.token_urlsafe(24)
            browser = "b:" + hashlib.sha256(raw.encode()).hexdigest()
        response.set_cookie(KNOWN_COOKIE, raw, max_age=365 * 86400, httponly=True, samesite="strict")
    with _lock:
        for k in _keys(request, name):
            if k[0] == "name":
                known = _known.setdefault(k, set())
                known.add(ip)
                if response is not None and browser:
                    known.add(browser)
                while len(known) > KNOWN:
                    known.pop()
                continue  # strangers' failed guesses for this name keep counting
            _fails.pop(k, None)
            if k in _locks and _locks[k][0] <= time.time():
                _locks.pop(k, None)
        _save()


# ---------------------------------------------------------------- logged-out cookies
# A logout makes that browser's login cookie worthless on the server too (a copy of it no longer
# works); kept until the cookie would have expired anyway.
REVOKED = os.path.join(STATE, "revoked.json")
_revoked = None


def _rev():
    global _revoked
    if _revoked is None:
        try:
            with open(REVOKED) as f:
                _revoked = {k: float(v) for k, v in json.load(f).items()}
        except (OSError, ValueError, AttributeError):
            _revoked = {}
    return _revoked


def revoke(raw, ttl):
    if not raw:
        return
    now = time.time()
    with _lock:
        r = _rev()
        for k in [k for k, v in r.items() if v < now]:
            r.pop(k, None)
        r[hashlib.sha256(raw.encode()).hexdigest()] = now + ttl
        try:
            write_json(REVOKED, r, mode=0o600)
        except OSError:
            pass


def revoked(raw):
    r = _rev()
    return bool(r) and hashlib.sha256(raw.encode()).hexdigest() in r


def _human(secs):
    return f"{secs} s" if secs < 120 else f"{round(secs / 60)} min"


def reset():
    with _lock:
        _fails.clear()
        _locks.clear()
        _day.clear()
        _known.clear()
        _save()


# ---------------------------------------------------------------- requests from foreign pages
CHANGING = {"POST", "PUT", "PATCH", "DELETE"}


def same_origin(request, cookies):
    """False for a changing request that carries one of the login cookies and comes from another page."""
    if request.method not in CHANGING or not any(request.cookies.get(c) for c in cookies):
        return True
    # Browsers say themselves whether a request comes from the same page; this also holds behind a
    # reverse proxy, which may change the Host header.
    site = request.headers.get("sec-fetch-site")
    if site:
        return site in ("same-origin", "none")
    origin = request.headers.get("origin")
    if origin and origin != "null":
        host = request.headers.get("x-forwarded-host") or request.headers.get("host", "")
        return urlsplit(origin).netloc.lower() == host.lower()
    return True  # neither header: not a browser (scripts, old clients)


def foreign_page():
    return JSONResponse({"detail": "request from another page refused"}, status_code=403)


# ---------------------------------------------------------------- change log
_audit_lock = threading.Lock()
# changing requests that are normal use, not a change worth logging: each exact path or prefix with its reason
# (test_log_luecken.Structure). "/api/chat" is the assistant's chat only: before V01.0.493 the bare prefix also
# swallowed every /api/chats/ change, among them a Durchsage. Of the Chats only writing itself stays out.
QUIET_WHY = {
    "/api/chat/": "Bild zum Gespräch, Daumen: eigene Zeilen im Journal (chat:)",
    "/api/siri/": "Fragen per Siri: Logs → Anfragen",
    "/api/assistant/say": "Vorlesen einer Antwort: viele pro Minute",
    "/api/watch/": "Fragen von der Uhr: Logs → Anfragen",
    "/api/profile/convos": "Verlauf speichern: bei jeder Antwort",
    "/api/test/": "Tests von Spracherkennung und Sprachausgabe: nichts ändert sich",
    "/api/profile/calendar/test": "Kalender prüfen: nichts ändert sich",
    "/api/profile/mail/test": "Postfach prüfen: nichts ändert sich",
    "/api/profile/homeassistant/test": "Home Assistant prüfen: nichts ändert sich",
    "/api/login": "eigene Einträge login/login_failed",
    "/api/logout": "eigener Eintrag",
    "/api/profile/login": "eigene Einträge login/login_failed",
    "/api/profile/logout": "eigener Eintrag",
    "/api/profile/reminders": "Erinnerung gespielt oder gelöscht: eigene Zeilen im Journal (reminders:)",
    "/api/tasks/inbox": "Einkaufsliste ans iPhone: eigene Zeile im Journal (tasks:)",
    "/api/chats/send": "Schreiben im Chat: viele pro Minute, Zeilen im Journal (chats:)",
    "/api/chats/edit": "Schreiben im Chat",
    "/api/chats/back": "Schreiben im Chat",
    "/api/chats/react": "Schreiben im Chat",
    "/api/chats/read": "Lesen im Chat",
    "/api/chats/typing": "Tippen im Chat",
    "/api/chats/find": "Suchen im Chat: nichts ändert sich",
    "/api/chats/media": "Fotos und Dateien im Chat: Zeilen im Journal (chats:)",
    "/api/chats/open": "Chat zu zweit öffnen",
}
QUIET = tuple(QUIET_WHY)


def line_hash(line):
    """The chain value of one line (bytes, without its line end)."""
    return hashlib.sha256(line.rstrip(b"\n")).hexdigest()


def audit_files():
    """The files of the change log that exist, oldest first (audit.log.N … audit.log.1, audit.log)."""
    rotated = [f"{AUDIT}.{i}" for i in range(AUDIT_FILES, 0, -1)]
    return [p for p in rotated + [AUDIT] if os.path.exists(p)]


def _last_line(path):
    """The last full line of a file (bytes) or None; reads only the end."""
    try:
        with open(path, "rb") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - 65536))
            lines = [x for x in f.read().split(b"\n") if x.strip()]
    except OSError:
        return None
    return lines[-1] if lines else None


def _torn_end(fd):
    """True when the file does not end with a line end (a line torn by a crash, a power cut or a full disk)."""
    size = os.fstat(fd).st_size
    return size > 0 and os.pread(fd, 1, size - 1) != b"\n"


def _rotate(now):
    """audit.log → .1, .1 → .2 …; drops files beyond AUDIT_FILES and older than AUDIT_DAYS (called under the lock)."""
    for i in range(AUDIT_FILES, 0, -1):
        src = f"{AUDIT}.{i}"
        if not os.path.exists(src):
            continue
        if i == AUDIT_FILES or now - os.path.getmtime(src) > AUDIT_DAYS * 86400:
            os.remove(src)
        else:
            os.replace(src, f"{AUDIT}.{i + 1}")
    os.replace(AUDIT, AUDIT + ".1")


def log(event, **detail):
    item = {"t": int(time.time()), "event": event}
    item.update({k: v for k, v in detail.items() if v not in (None, "") and k != "p"})
    try:
        with _audit_lock:
            os.makedirs(STATE, exist_ok=True)
            # the command line (speech-spark notzugang) writes here too: one writer at a time across processes;
            # a lock file that cannot be opened never keeps an entry out
            try:
                lk = os.open(AUDIT_LOCK, os.O_WRONLY | os.O_CREAT, 0o600)
                fcntl.flock(lk, fcntl.LOCK_EX)
            except OSError:
                lk = None
            try:
                if os.path.exists(AUDIT) and os.path.getsize(AUDIT) > AUDIT_MAX:
                    _rotate(time.time())
                prev = _last_line(AUDIT) or _last_line(AUDIT + ".1")
                item["p"] = line_hash(prev) if prev else GENESIS
                # bytes, so a lone surrogate from outside (JSON "\udcff" in a login name) is written escaped and
                # never keeps the entry out (UnicodeEncodeError); a line torn by a power cut or a full disk stays
                # a line of its own and this entry starts a new one; fsync: on the Pi's SD card a power cut can
                # otherwise leave a tail of zero bytes
                data = json.dumps(item, ensure_ascii=False).encode("utf-8", "backslashreplace") + b"\n"
                fd = os.open(AUDIT, os.O_RDWR | os.O_CREAT | os.O_APPEND, 0o600)
                try:
                    if _torn_end(fd):
                        data = b"\n" + data
                    while data:
                        data = data[os.write(fd, data):]
                    os.fsync(fd)
                finally:
                    os.close(fd)
            finally:
                if lk is not None:
                    os.close(lk)
    except OSError as e:
        print("audit:", type(e).__name__, flush=True)
    _to_live(event)
    import wachposten
    wachposten.seen(item)   # the Wachposten's fixed rules (wachposten.py): nothing while it is off, never raises


# what kind of break verify() found, fixed words for the pages, the journal and the alert
BREAK_WORDS = {
    "unlesbar": ("eine unlesbare Zeile (kein Eintrag, oft beim Schreiben abgebrochen, etwa Stromausfall oder volle "
                 "Karte, oder von Hand verändert)",
                 "an unreadable line (no entry; often a write cut off by a power cut or a full disk, or changed by hand)"),
    "ohne_kette": ("ein Eintrag ohne Kettenwert nach Beginn der Kette (von außen eingefügt)",
                   "an entry without chain value after the chain began (put in from outside)"),
    "vorgaenger": ("ein Eintrag, der nicht auf die Zeile davor zeigt (Zeile davor verändert, entfernt oder eingefügt)",
                   "an entry that does not point at the line before (that line changed, taken out or put in)"),
}


# why an admin confirms a break as checked (chain_break_ack, Dominik 2026-11-04 after a real power cut): fixed words,
# German and English; the one list for the server, the page (/api/audit/check "reasons") and the docs
ACK_REASONS = {"stromausfall": ("Stromausfall", "power cut"), "karte_voll": ("Karte voll", "disk full"),
               "unbekannt": ("Unbekannt", "unknown")}
ACK_EVENT = "chain_break_ack"
KEEP_BREAKS = 200   # breaks verify() keeps with their place (every one is counted in "breaks")


def _rot(name):
    """How often a file was rotated: audit.log 0, audit.log.N N (a line keeps its number when its file moves on)."""
    tail = name.rsplit(".", 1)[-1]
    return int(tail) if tail.isdigit() else 0


def _ack_fits(ack, b):
    """An acknowledgement holds only for exactly this break: the same kind, line number, SHA-256 of the broken line
    and of the line before it, in the same file or one it moved on to by rotation. A new or changed line is open."""
    return (ack.get("kind") == b["kind"] and ack.get("line") == b["line"] and ack.get("sha") == b["sha"]
            and ack.get("prev") == b["prev"] and isinstance(ack.get("file"), str)
            and ack["file"].split(".", 2)[:2] == ["audit", "log"] and _rot(ack["file"]) <= _rot(b["file"]))


def verify():
    """Walks the whole chain, oldest first. Lines from before the chain (no "p") count as "old" as long as no chained
    line came before them. The first line of the oldest kept file starts the chain (older files went by age).
    {"ok", "lines", "old", "files", "first", "last", "head", "breaks", "open",
     "broken": None | {"file", "line", "t", "kind", "before", "after_ok", "sha", "prev"}, "acked": [...]}:
    ok only when no line breaks; broken is the first break no admin confirmed (ack_break), its kind (BREAK_WORDS),
    the time of the last readable entry before it (an unreadable line has none of its own: t 0), whether every line
    after it fits again, and the SHA-256 of the line and of the line before it; acked the confirmed breaks with
    "ack" {"t", "reason"}. The chain itself is never changed: a confirmation is an entry of its own (ACK_EVENT), and
    counts only from a line that fits the chain, after the break."""
    out = {"ok": True, "lines": 0, "old": 0, "files": 0, "first": None, "last": None, "head": "", "breaks": 0,
           "open": 0, "broken": None, "acked": []}
    prev, chained, last_t, found, acks = None, False, 0, [], []
    for path in audit_files():
        out["files"] += 1
        try:
            with open(path, "rb") as f:
                data = f.read()
        except OSError:
            continue
        for no, line in enumerate(data.split(b"\n"), 1):
            if not line.strip():
                continue
            try:
                item = json.loads(line)
                p = item.get("p") if isinstance(item, dict) else None
                t = int(item.get("t") or 0)
            except (ValueError, TypeError, AttributeError):
                p, t, item = None, 0, None
            kind = ("unlesbar" if item is None else "ohne_kette" if p is None and chained
                    else "vorgaenger" if p is not None and prev is not None and p != line_hash(prev) else "")
            if kind:
                out["breaks"] += 1
                out["ok"] = False
                if len(found) < KEEP_BREAKS:
                    found.append({"file": os.path.basename(path), "line": no, "t": t, "kind": kind,
                                  "before": last_t or None, "sha": line_hash(line),
                                  "prev": line_hash(prev) if prev else GENESIS, "n": out["lines"]})
            elif p is not None and item.get("event") == ACK_EVENT and len(acks) < KEEP_BREAKS:
                acks.append((out["lines"], item))
            chained = chained or p is not None
            out["old"] += p is None and not chained
            out["lines"] += 1
            out["first"] = out["first"] or t or None
            out["last"] = t or out["last"]
            last_t = t or last_t
            prev = line
    last = found[-1]["n"] if found and out["breaks"] == len(found) else None
    for b in found:
        n = b.pop("n")
        a = next((a for m, a in acks if m > n and _ack_fits(a, b)), None)
        b["after_ok"] = n == last
        if a:
            b["ack"] = {"t": int(a.get("t") or 0), "reason": a.get("reason") if a.get("reason") in ACK_REASONS
                        else "unbekannt"}
            out["acked"].append(b)
        else:
            out["open"] += 1
            out["broken"] = out["broken"] or b
    out["open"] += out["breaks"] - len(found)   # beyond KEEP_BREAKS nothing is confirmed
    out["acked"] = out["acked"][-20:]
    out["head"] = line_hash(prev)[:16] if prev else ""
    return out


def ack_break(file, line, sha, reason, by=""):
    """An admin confirms the break the check reports right now as checked (Dominik 2026-11-04): only the first open
    break, only when file, line and SHA-256 are exactly what verify() finds here, only with a reason of ACK_REASONS.
    Writes one new entry (ACK_EVENT) with the place, the hashes, the kind, the reason and who; the chain is never
    changed or healed. Returns the kind confirmed, or a fixed word why not ("grund", "kein_bruch", "anders")."""
    if reason not in ACK_REASONS:
        return False, "grund"
    b = verify()["broken"]
    if not b:
        return False, "kein_bruch"
    if (b["file"], b["line"], b["sha"]) != (file, line, sha):
        return False, "anders"
    log(ACK_EVENT, file=b["file"], line=b["line"], sha=b["sha"], prev=b["prev"], kind=b["kind"], reason=reason, by=by,
        detail=f"{b['file']} Zeile {b['line']} {b['kind']} {reason}")
    return True, b["kind"]


_chain = {"t": 0, "bad": None}


def chain_due(now=None):
    return (time.time() if now is None else now) - _chain["t"] >= 86400


def chain_daily(now=None):
    """Once a day (and after a start, and after a break was confirmed): the chain checked, one journal line with its
    head (an anchor outside the file), and when a break no admin confirmed is there one entry and an alert on the admin
    pages until it is whole again or confirmed; a confirmed break stays silent, a new or changed one alerts again."""
    _chain["t"] = time.time() if now is None else now
    r = verify()
    b = r["broken"]
    state = "ok" if r["ok"] else "broken" if b else "confirmed"
    print(f"audit: chain {state} | {r['lines']} lines {r['files']} files | head {r['head']}"
          + (f" | break {b['kind']} {r['open']}x open" if b else "")
          + (f" | {len(r['acked'])} confirmed" if r["acked"] else ""), flush=True)
    was = _chain["bad"]
    _chain["bad"] = b
    if b and (not was or (b["line"], b["sha"]) != (was["line"], was.get("sha"))):
        log("audit_chain_broken", detail=f"{b['file']} Zeile {b['line']} {b['kind']}")
    return r


def alerts():
    """For health.alerts: the change log was changed afterwards (found by chain_daily)."""
    b = _chain["bad"]
    if not b:
        return []
    return [{"kind": "audit", "level": "bad", "go": "Zustand → Logs → Änderungen",
             "text": f"Das Änderungsprotokoll wurde nachträglich verändert: die Kette bricht in {b['file']}, Zeile "
                     f"{b['line']}, {BREAK_WORDS.get(b.get('kind'), ('',))[0] or 'Art unbekannt'}"
                     f"{'; danach ist sie wieder heil' if b.get('after_ok') else ''}. "
                     "Unter Zustand → Logs → Änderungen „Protokoll prüfen“ zeigt mehr."}]


# What the audit log notes shows on Zustand → Live under "Ereignisse" (live.py), in fixed words: never who,
# which device, which address or any detail. Kinds that report there themselves (Notaus, watchdog, monitors)
# and the generic "change" are left out.
LIVE_WORDS = {
    "profile_login": ("Eingang", "Anmeldung eines Profils"), "admin_login": ("Eingang", "Admin-Anmeldung"),
    "handoff_login": ("Eingang", "Anmeldung per Übergabe"), "trusted_browser": ("Eingang", "neuer vertrauter Browser"),
    "trusted_browser_removed": ("Eingang", "vertrauter Browser entfernt"),
    "admin_profile_login": ("Eingang", "Anmeldung eines Admin-Profils"), "admin_role_refused": ("Eingang", "Admin-Rolle abgewiesen"),
    "admin_main": ("Eingang", "Haupt-Admin gewählt"),
    # before V01.0.541 (the admin mode): only for older entries
    "admin_mode_on": ("Eingang", "Admin-Modus geöffnet"), "admin_mode_off": ("Eingang", "Admin-Modus beendet"),
    "admin_mode_failed": ("Eingang", "Admin-Modus abgewiesen"), "notzugang_cli": ("Eingang", "Notzugang auf dem Spark zurückgesetzt"), "passkey_added": ("Eingang", "Passkey angelegt"),
    "passkey_removed": ("Eingang", "Passkey entfernt"), "invite_used": ("Eingang", "Einladung benutzt"),
    "chat_key_added": ("Eingang", "Gerät für private Chats eingetragen"), "chat_key_removed": ("Eingang", "Gerät für private Chats entfernt"),
    "chat_history_shared": ("Eingang", "Verlauf privater Chats an neues Gerät übertragen"),
    "verbund_code": ("Eingang", "Kopplungs-Code für einen anderen Spark erstellt"), "verbund_paired": ("Eingang", "Mit einem anderen Spark gekoppelt"),
    "fernzugang_code": ("Eingang", "Kopplungs-Code für einen Fern-Server erstellt"), "fernzugang_paired": ("Eingang", "Fern-Server gekoppelt"),
    "fernzugang_koppeln_failed": ("Eingang", "Fern-Server mit falschem Code abgewiesen"), "fernzugang_anker_failed": ("Eingang", "Anker mit unbekanntem Schlüssel abgewiesen"),
    "fernzugang_hostkey": ("Wächter", "Host-Schlüssel eines Fern-Servers geändert, keine Verbindung"), "fernzugang_revoked": ("Eingang", "Fern-Server entfernt"),
    "fernzugang_removed": ("Eingang", "Fern-Server hat seinen Anker abgebaut"), "fernzugang_allow": ("Eingang", "Fern-Server zugelassen oder gesperrt"),
    "fernzugang_confirm": ("Eingang", "Fern-Server aus der Windows-Datei bestätigt"),
    "fernzugang_als": ("Eingang", "Fern-Dateien als anderer Benutzer eingeschaltet"),
    "fernzugang_sshtermy_code": ("Eingang", "Kopplungszeile für sshTermy erstellt"), "fernzugang_sshtermy_paired": ("Eingang", "sshTermy gekoppelt"),
    "fernzugang_sshtermy_removed": ("Eingang", "sshTermy entfernt"), "fernzugang_sshtermy_failed": ("Eingang", "sshTermy mit falschem Code oder Schlüssel abgewiesen"),
    "fernzugang_web_netz": ("Eingang", "Netz hinter einem Fern-Server für Webdienste an- oder abgeschaltet"),
    "fernzugang_alle": ("Eingang", "Eine Zeile an mehrere Fern-Server zugleich gesendet"),
    "verbund_peer_allow": ("Eingang", "Anderen Spark erlaubt"), "verbund_peer_block": ("Eingang", "Anderen Spark gesperrt"),
    "verbund_peer_remove": ("Eingang", "Anderen Spark entfernt"),
    "invite_made": ("Eingang", "Einladung erstellt"), "invite_revoked": ("Eingang", "Einladung zurückgezogen"),
    "review_made": ("Eingang", "Prüfzugang für die iPhone-App erstellt"), "review_deleted": ("Eingang", "Prüfzugang gelöscht"),
    "review_used": ("Eingang", "iPhone mit Prüf-Code gekoppelt"),
    "invite_app": ("Eingang", "Einladung in der App angenommen"), "profile_device_removed": ("Eingang", "Gerät entfernt"),
    "profile_logout_all": ("Eingang", "Profil überall abgemeldet"), "profile_session_end": ("Eingang", "Sitzung beendet"),
    "llmapi_key": ("Eingang", "Schlüssel fürs Sprachmodell angelegt"), "llmapi_remove": ("Eingang", "Schlüssel fürs Sprachmodell gelöscht"),
    "openwebui_connect": ("Eingang", "Open WebUI verbunden"), "openwebui_remove": ("Eingang", "Open WebUI getrennt"),
    "mcp_connect": ("Eingang", "Programm per MCP verbunden"), "mcp_remove": ("Eingang", "MCP-Zugang entfernt"),
    "mcp_action": ("MCP", "Aktion entschieden"), "remarkable_pair": ("Geräte", "reMarkable gekoppelt"),
    "remarkable_unpair": ("Geräte", "reMarkable entkoppelt"), "speaker_code_set": ("Sprechererkennung", "Codewort gesetzt"),
    "telefon_pin_set": ("Sicherheit", "Telefon-PIN gesetzt"), "telefon_pin_removed": ("Sicherheit", "Telefon-PIN entfernt"),
    "profile_mfa_on": ("Sicherheit", "zweiter Schritt an (Profil)"), "profile_mfa_off": ("Sicherheit", "zweiter Schritt aus (Profil)"),
    "admin_mfa_on": ("Sicherheit", "zweiter Schritt an (Admin)"), "admin_mfa_off": ("Sicherheit", "zweiter Schritt aus (Admin)"),
    "admin_password_changed": ("Sicherheit", "Admin-Passwort geändert"),
    "admin_logout_everywhere": ("Sicherheit", "Admin überall abgemeldet"), "admin_role": ("Sicherheit", "Rolle geändert"),
    "config_switch": ("Einstellungen", "Schalter geändert"), "config_weiche": ("Einstellungen", "Weiche geändert"), "config_sensitive": ("Einstellungen", "Sicherheitseinstellung geändert"),
    "config_undo": ("Einstellungen", "Änderung zurückgenommen"), "feature_profile": ("Einstellungen", "Funktion für ein Profil gesperrt oder erlaubt"),
    "backup": ("Sicherung", "Sicherung erstellt"), "backup_failed": ("Sicherung", "Sicherung fehlgeschlagen"),
    "backup_download": ("Sicherung", "Sicherung heruntergeladen"), "restore": ("Sicherung", "Sicherung eingespielt"),
    "profile_export": ("Sicherung", "eigene Daten heruntergeladen"),
    "offsite_backup": ("Sicherung", "Sicherung nach außen übertragen"), "offsite_failed": ("Sicherung", "Sicherung nach außen fehlgeschlagen"),
    "offsite_log_failed": ("Sicherung", "Kopie des Änderungsprotokolls nicht auf den NAS gekommen"),
    "audit_chain_broken": ("Sicherheit", "Änderungsprotokoll nachträglich verändert"),
    "chain_break_ack": ("Sicherheit", "Bruch im Änderungsprotokoll als geprüft bestätigt"),
    "rollback": ("Update", "Rückkehr zur vorigen Version gestartet"), "update_from_app": ("Update", "Update aus der App gestartet"),
    "livecheck_failed": ("Dienste", "Funktionsprüfung fehlgeschlagen"), "memory_low": ("Dienste", "Speicher knapp"),
    "room_end": ("Raum-Modus", "Zuhören beendet"), "foreign_page_refused": ("Wächter", "fremde Seite abgewiesen"),
    "profile_memory_tidied": ("Hintergrund", "Gedächtnis aufgeräumt"), "person_priority": ("Vorrang", "Vorrang eines Profils geändert"), "profile_daily_limit": ("Personen", "Tageslimit eines Profils geändert"),
    # added 2026-10-12 (Dominik: everything on the live page; test_live checks every kind here or in LIVE_SKIP)
    "admin_mfa_recovery": ("Sicherheit", "neue Wiederherstellungscodes"), "admin_mfa_forget": ("Sicherheit", "vertraute Browser vergessen"),
    "profile_mfa_reset": ("Sicherheit", "zweiter Schritt eines Profils zurückgesetzt"),
    "notaus_key_new": ("Sicherheit", "Notaus-Schlüssel angelegt"), "notaus_key_delete": ("Sicherheit", "Notaus-Schlüssel gelöscht"),
    "report_token": ("Sicherheit", "Token für Meldungen geändert"), "github_token": ("Sicherheit", "GitHub-Token für Updates geändert"), "ha_code_set": ("Sicherheit", "Home-Assistant-Codewort geändert"),
    "invite_pin": ("Eingang", "Einladung mit PIN geöffnet"), "handoff_ok": ("Eingang", "Übergabe-Code bestätigt"),
    "handoff_wrong": ("Eingang", "Übergabe-Code falsch"), "live_monitor_code": ("Eingang", "Code für einen Live-Monitor"),
    "live_monitor_paired": ("Eingang", "Live-Monitor gekoppelt"), "live_monitor_deleted": ("Eingang", "Live-Monitor gelöscht"),
    "mcp_change": ("Eingang", "MCP-Zugang geändert"),
    "admin_roles_switch": ("Rechte", "Rollen geändert"), "iphone_update_rights": ("Rechte", "Update-Recht der App geändert"),
    "agent_level": ("Rechte", "Stufe der Aufträge geändert"),
    "backup_move": ("Sicherung", "Sicherungsort geändert"), "offsite_settings": ("Sicherung", "Sicherung nach außen eingestellt"),
    "docling_settings": ("Dokumente", "Docling-Server eingestellt"), "docling_test": ("Dokumente", "Docling-Server geprüft"),
    "naszustand_settings": ("NAS", "Zustand der NAS eingerichtet oder vergessen"),
    "gehaeuse": ("Spark", "Gehäuse eingerichtet, entfernt oder neu gestartet"),
    "sysup_einspielen": ("System-Updates", "Betriebssystem-Updates eingespielt oder angestoßen"),
    "sysup_neustart": ("System-Updates", "Neustart eines Rechners nach Updates angestoßen"),
    "sysup_pruefbitte": ("System-Updates", "Prüfbitte für einen Claude-Thread angelegt oder gelöscht"),
    "spark_clients": ("Spark-Clients", "Dienste für andere Clients geöffnet oder geschlossen"),
    "spark_client": ("Spark-Clients", "Client angelegt, geändert oder gelöscht"),
    "spark_koppeln": ("Spark-Konsole", "Kopplungscode für einen Assistenten gezeigt"),
    "spark_koppeln_pi": ("Spark", "Kopplung mit einem Spark gestartet"),
    "schwach_melden": ("Schwachstellen", "Fund oder Prüfbitte als Issue gemeldet (Nummer)"),
    "schwach_hinnehmen": ("Schwachstellen", "Fund bewusst hingenommen (Tage) oder zurückgenommen"),
    "devup_resume": ("Geräte-Updates", "Geräte-Updates fortgesetzt"), "svcwatch": ("Dienste", "Dienst-Wächter, Dienst von der Liste genommen oder zurück"), "wartung": ("Dienste", "Wartungspause an, verlängert oder beendet"), "modelle_wechsel": ("Dienste", "Modellwechsel angefragt (Art und Modell)"), "modelle_messen": ("Dienste", "Messung angefragt (Modell)"), "werkstatt_auftrag": ("Dienste", "Werkstatt-Auftrag gestartet (Art)"), "entwickeln_lokal": ("Dienste", "Lokale Änderungen eingespielt, zurück oder verworfen (Entwickeln auf dem Pi)"), "entwickeln_github": ("Dienste", "Zweig an GitHub gegeben (Entwickeln auf dem Pi, nur Zweige opencode)"), "entwickeln_terminal": ("Dienste", "Terminal als spark-dev geöffnet (Entwickeln auf dem Pi)"), "entwickeln_auftrag": ("Dienste", "Code-Auftrag gestartet, übernommen oder verworfen (Entwickeln auf dem Pi)"), "werkstatt_weg": ("Dienste", "Werkstatt-Ergebnis verworfen"), "weiche_abstimmen": ("Einstellungen", "Wörter aus Weiche abstimmen übernommen (Anzahl)"), "weiche_unklar_weg": ("Einstellungen", "Unklare Fragen der Weiche gelöscht (Anzahl)"), "modelle_eigen": ("Dienste", "Eigenes Modell hinzugefügt oder gelöscht"), "modelle_fremd": ("Dienste", "Fremder Modell-Dienst gespeichert, geprüft, genutzt oder gelöscht"), "berater_take": ("Verbessern", "Vorschlag übernommen"), "berater_undo": ("Verbessern", "Vorschlag zurückgenommen"), "berater_reject": ("Verbessern", "Vorschlag abgelehnt"), "berater_issue": ("Verbessern", "Fall als Meldung vorbereitet"), "berater_idea": ("Verbessern", "Idee als gut markiert"), "berater_analyse": ("Verbessern", "Fall vom Modell analysiert"), "berater_regel": ("Verbessern", "Regel entfernt"), "berater_me": ("Verbessern", "Profil hat einen Vorschlag übernommen"), "storage_add": ("Speicher", "Kopie eingeschaltet"), "nas_add": ("NAS", "Speicherort verbunden"), "nas_change": ("NAS", "Speicherort geändert"), "nas_remove": ("NAS", "Speicherort entfernt"), "nasquelle_add": ("NAS", "Wissensordner hinzugefügt"), "nasquelle_change": ("NAS", "Wissensordner geändert"), "nasquelle_remove": ("NAS", "Wissensordner entfernt"), "auslassen_add": ("Dokumente", "Ordner oder Name ausgelassen (Art)"), "auslassen_remove": ("Dokumente", "Ordner oder Name wieder zugelassen (Art)"), "storage_change": ("Speicher", "Kopie geändert"),
    "storage_remove": ("Speicher", "Kopie ausgeschaltet"), "remarkable_send": ("Geräte", "aufs reMarkable geschickt"),
    "remarkable_calibration": ("Geräte", "Abgleich-Blatt aufs reMarkable gelegt"), "remarkable_sort": ("Geräte", "reMarkable eingeräumt"),
    "remarkable_undo": ("Geräte", "reMarkable-Kästchen zurückgenommen"),
    "remarkable_tasks": ("Geräte", "Aufgabenblatt aufs reMarkable gelegt"),
    "remarkable_task_undo": ("Geräte", "Punkt vom Aufgabenblatt zurückgenommen"),
    "doc_quota": ("Dokumente", "Platz für Dokumente geändert"), "doc_unshare": ("Dokumente", "Freigabe beendet"),
    "join_settings": ("Einstellungen", "Einladungen eingestellt"), "join_packs": ("Einstellungen", "Einladungspakete geändert"),
    "setup_remind": ("Einstellungen", "Erinnerung an die Einrichtung geschickt"), "quality_case": ("Hilfe", "Korrektur in den Qualitätstest"),
    "tipp_ask": ("Hilfe", "Tipp gefragt"),
}
# kinds the live page shows in its own way (so not as a line from here): the Notaus banner, Probleme melden,
# the update card, the watchdog (live.watchdog), Hilfe cards (hilfe._live) and every changing request ("change")
LIVE_SKIP = {"notaus_on", "notaus_off", "notaus_mine_on", "notaus_mine_off", "report_sent", "update_night", "watchdog",
             "hilfe_applied", "hilfe_undone", "change"}


def _to_live(event):
    w = LIVE_WORDS.get(event)
    if w:
        try:
            import live
            live.mark(*w)
        except Exception:
            pass


def read(limit=300, user=None):
    """Newest first; with user only the entries about that profile id."""
    out = []
    for path in reversed(audit_files()):
        try:
            with open(path) as f:
                lines = f.readlines()
        except OSError:
            continue
        for line in reversed(lines):
            try:
                item = json.loads(line)
            except ValueError:
                continue
            if user and item.get("uid") != user:
                continue
            item.pop("p", None)   # the chain value is for verify(), not for the pages
            out.append(item)
            if len(out) >= limit:
                return out
    return out


def logged(path, method):
    return method in CHANGING and path.startswith("/api/") and path != "/api/chat" and not path.startswith(QUIET)


# ---------------------------------------------------------------- load limits
# Chat, speech recognition and watch answers cost GPU time. Per caller (profile, else address) only
# so many requests per minute, and only so many at once for callers without a profile (guests, when
# the assistant is open without login), so one page or script cannot take the Spark for itself.
_rate, _busy = {}, {}
_rate_lock = threading.Lock()
RATE = {"chat": (30, 120), "dungeon": (0, 120), "dungeongast": (150, 150), "dungeonohr": (20, 30), "dungeonprobe": (10, 20), "dungeonplan": (0, 10), "dungeongeschichte": (0, 60), "dungeonauto": (0, 60), "dungeonbild": (10, 10), "dungeonmusik": (40, 60), "dungeonnervt": (10, 10), "dungeongefaellt": (10, 10), "dungeonding": (200, 600), "dungeontisch": (20, 30), "dungeonton": (0, 240), "dungeontippt": (30, 30), "dungeonwurf": (20, 30), "dungeonecht": (20, 30), "dungeonknapp": (20, 30), "dungeonfluester": (10, 20), "dungeonwunsch": (10, 20), "dungeonkonto": (10, 10), "dungeonregel": (0, 120), "dungeonpruef": (0, 20), "dungeonpdf": (0, 10), "asr": (60, 240), "logs": (1, 60), "pair": (10, 10), "watchsync": (0, 30), "watchrem": (0, 30), "doc": (0, 10), "docsuche": (0, 40), "image": (0, 10), "route": (0, 60), "weichesave": (0, 20), "room": (0, 60), "kiwix": (0, 10), "offline": (0, 10), "lokal": (0, 20), "pruef": (0, 30), "unbelegt": (0, 60), "wmessen": (0, 6), "wbuch": (0, 30), "fund": (0, 60), "mappe": (0, 60), "hoerstueck": (0, 20), "hoerstueckton": (0, 120), "hoerstuecktg": (0, 5), "hoerstuecksofort": (0, 5), "hoerstueckprobe": (0, 10), "stimmdesign": (0, 60), "stimmprobe": (0, 12), "auswertung": (0, 60), "docaudio": (0, 10), "doklink": (0, 10), "fundtag": (0, 120), "fundneu": (0, 5), "funddok": (0, 10), "wkarte": (0, 120), "spiel": (0, 60), "features": (30, 120), "owndata": (0, 10), "tipps": (0, 30),
        "rmpair": (0, 3), "rm": (0, 30), "rmsync": (0, 2), "rmsend": (0, 6), "rmpic": (0, 20), "handoff": (60, 60), "bg": (0, 30), "vorrang": (0, 60), "undo": (0, 20), "llmmodels": (0, 30), "offsite": (0, 10), "docling": (0, 10), "naszustand": (0, 30), "naszustandnow": (0, 6), "trust": (10, 30), "android": (0, 20), "androidwait": (0, 90), "applangsam": (0, 6),
        "mcp": (0, 60), "llmapi": (0, 30), "openwebui": (0, 20), "mcpask": (0, 10), "mcpreg": (10, 10), "mcptoken": (20, 20),
        "convos": (0, 120), "convostream": (0, 30), "chats": (0, 240), "chatsstream": (0, 30), "chatstyping": (0, 40), "chatsfind": (0, 20), "chatsmedia": (0, 20), "chatsinvite": (0, 6), "chatskeys": (0, 60), "verbund": (0, 60), "anrufe": (0, 600), "verbundin": (120, 120), "verbundadmin": (0, 30), "chatsget": (0, 600), "live": (0, 150), "livemon": (90, 90), "schirm": (90, 90), "hilfe": (0, 30), "write": (0, 20), "mailstil": (0, 30), "mailstillearn": (0, 2), "fuerdich": (0, 60), "fuerdichlesen": (0, 6), "vorgaenge": (0, 120), "vorgaengestream": (0, 30), "vorgaengeact": (0, 60), "desk": (0, 20), "deskask": (0, 10), "deskupd": (0, 6), "deskfile": (0, 10), "deskhear": (0, 40), "deskact": (0, 20), "deskwait": (0, 20), "deskframe": (0, 300), "deskviewin": (0, 900), "viewstart": (0, 20), "viewframe": (0, 300), "viewinput": (0, 600),
        "zustellung": (0, 30), "mitteilung": (0, 30), "deskspeak": (0, 20), "deskinbox": (0, 60), "desksend": (0, 20), "deskagenda": (0, 30), "desknote": (0, 30), "deskpost": (0, 30), "deskoffen": (0, 30), "deskfund": (0, 20), "deskcapture": (0, 60), "deskbusy": (0, 30),
        "deskmeet": (0, 20), "deskhome": (0, 30), "deskdaily": (0, 10), "deskapps": (0, 6), "deskoffice": (0, 10),
        "haev": (0, 30), "hamelden": (0, 30), "hament": (0, 40), "notaus": (30, 60), "notausset": (0, 10), "notausoff": (0, 10), "notausha": (10, 10),
        "systemone": (0, 10), "changelog": (0, 30), "mymcp": (0, 30), "devup": (0, 20), "sysup": (0, 30), "sysup_tun": (0, 10), "sparkclients": (0, 30), "rechnerbild": (0, 60), "modellgenau": (0, 90), "rechnerbild_tun": (0, 10), "report": (0, 30),
        "make": (0, 60), "bilder": (0, 60), "bildmalen": (0, 6), "bildfoto": (0, 20), "bildschnell": (0, 30), "bildjob": (0, 120), "bilddatei": (0, 120), "bildtest": (0, 3), "musiktest": (0, 3), "musikdatei": (0, 60), "musik": (0, 60), "musikmachen": (0, 6), "musiktext": (0, 10), "musikhochladen": (0, 6), "musikjob": (0, 120), "makejob": (0, 120), "makefile": (0, 30), "makesend": (0, 10), "maketmpl": (0, 10),
        "makedl": (20, 30), "svcwatch": (0, 30), "svcwatchnow": (0, 4), "wartung": (0, 20),
        "rate": (0, 30), "zuordnung": (0, 60), "zuordnungset": (0, 30), "berater": (0, 60), "beraterset": (0, 30), "beraterrun": (0, 4),
        "storage": (0, 60), "storagenow": (0, 6), "export": (0, 6), "exportget": (0, 10), "ghtoken": (0, 20), "memory": (0, 60), "technik": (0, 30), "modelle": (0, 30), "modelle_wechsel": (0, 6), "modelle_messen": (0, 6), "werkstatt": (0, 60), "entwickeln": (0, 60), "entwickeln_einspielen": (0, 6), "entwickeln_github": (0, 6), "entwickeln_terminal": (0, 6), "entwickeln_auftrag": (0, 10), "werkstatt_auftrag": (0, 10), "fernzugang": (0, 60), "fernzugang_datei": (10, 10), "fernzugang_dateien": (0, 120), "fernzugang_hoch": (0, 30), "fernzugang_code": (0, 6), "fernzugang_sitzung": (0, 10), "fernzugang_alle": (0, 20), "fernzugang_update": (0, 10), "fernzugang_hilfe": (0, 30), "fernzugang_notiz": (0, 120), "fernzugang_ordner": (0, 120), "fernzugang_gross": (0, 120), "fernzugang_web": (0, 240), "fernzugang_teil": (0, 900), "fernzugang_koppeln": (10, 10), "fernzugang_sshtermy": (0, 120), "fernzugang_sshtermy_koppeln": (10, 10), "fernzugang_laden": (10, 10), "fernzugang_link": (10, 10), "fernzugang_anker": (30, 30), "spontanhilfe": (0, 60), "spontanhilfe_neu": (0, 10), "spontanhilfe_start": (10, 10), "spontanhilfe_programm": (10, 10), "spontanhilfe_steuern": (10, 10), "weiche_abstimmen": (0, 6), "gehaeuse": (0, 60), "gehaeuse_wunsch": (0, 6), "modelle_eigen": (0, 10), "modelle_fremd": (0, 10), "praxistest": (0, 60), "technikseite": (0, 90),
        "aufgaben": (0, 60), "listen": (0, 120), "mitschreib": (20, 20), "kalender": (0, 60), "kalenderteilen": (0, 20), "geteilt": (0, 60), "teilen": (0, 20), "caldav": (0, 240), "kalenderserver": (0, 20), "kalenderaendern": (0, 30), "kontakte": (0, 60), "einladung": (0, 30), "post": (0, 60), "postmehr": (0, 30), "postbild": (0, 240), "postordnen": (0, 60), "mailsenden": (0, 30), "mailvorschlag": (0, 30), "aufgabenrun": (0, 6), "telefon": (0, 60), "telefonsuchen": (0, 6), "telefonich": (0, 20), "verbrauch": (0, 60), "verbrauchset": (0, 20)}  # per minute: (guest, profile or admin)
BUSY = {"chat": 4, "asr": 3}  # at once, guests together


def _watch(request, kind):
    """Selbst-Notaus (notaus.watch): only what comes from outside the home network counts; never raises."""
    try:
        import notaus
        if not notaus.at_home(request):
            notaus.watch(kind)
    except Exception as e:
        print("guard: watch", type(e).__name__, flush=True)


def caller(request, uid=None):
    return ("u", uid) if uid else ("ip", client_ip(request))


def limit(request, what, uid=None, admin=False):
    """Raises 429 when this caller asked too often in the last minute; Retry-After says the seconds until the oldest
    request of this minute drops out (the person's page of the Spontanhilfe counts it down)."""
    now = time.time()
    key = (what,) + caller(request, uid or ("admin" if admin else None))
    most = RATE[what][1 if uid or admin else 0]
    with _rate_lock:
        q = _rate.get(key)
        if q is None:
            if len(_rate) > MAX_KEYS:
                for k in [k for k, v in _rate.items() if not v or now - v[-1] > 60]:
                    _rate.pop(k, None)
            q = _rate[key] = deque(maxlen=most)
        flood = len(q) >= most and now - q[0] < 60
        wait = min(60, max(1, int(60 - (now - q[0])) + 1)) if flood else 0
        if not flood:
            q.append(now)
    if flood:
        if what.startswith("mcp"):
            _watch(request, "mcp")
        raise HTTPException(429, "too many requests, please wait a moment", headers={"Retry-After": str(wait)})


class Slot:
    """One of the few places guests share (BUSY); free it with release() (safe to call twice). A place
    nobody released (a stream that never started) counts as free again after SLOT_MAX seconds."""
    SLOT_MAX = 600

    def __init__(self, what):
        self.what, self.id = what, object()
        now = time.time()
        with _rate_lock:
            held = _busy.setdefault(what, {})
            for k in [k for k, t in held.items() if now - t > self.SLOT_MAX]:
                held.pop(k, None)
            if len(held) >= BUSY[what]:
                raise HTTPException(429, "the assistant is busy, please try again in a moment",
                                    headers={"Retry-After": "10"})
            held[self.id] = now

    def release(self):
        with _rate_lock:
            _busy.get(self.what, {}).pop(self.id, None)
