"""Shared helpers for the panel and the stand-in speech services on this device: config, state, gates, request stats."""
import asyncio
import functools
import json
import os
import re
import threading
import time
import traceback

CONFIG_PATH = os.environ.get("SPEECH_SPARK_CONFIG", "/etc/speech-spark/config.json")
# the state folder of this Spark (keys, shared state, marks): every module takes it from here (Richtlinie Teil 17);
# what lies in it is listed once in panel/dateien.py
STATE = os.environ.get("SPEECH_SPARK_STATE", "/var/lib/speech-spark/state")
PREFIX = os.environ.get("SPEECH_SPARK_PREFIX", "/opt/speech-spark")
# the TLS certificate of this machine (cert.pem, key.pem): the panel's https port
TLS_DIR = os.environ.get("SPEECH_SPARK_TLS", "/etc/speech-spark/tls")


DEFAULTS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.default.json")
_shipped = {"mtime": None, "cfg": {}}


def _share_tls():
    """httpx builds a new TLS context for every client, loading the whole CA bundle each time: about 40 ms of
    CPU on the event loop per request to a sibling service, the LLM or the web (measured, review 11.10.2026).
    Every client of this process that verifies with the default CAs now shares one context; a client with its
    own verify (False for a self-signed Home Assistant, a file, a context) or a client certificate is unchanged.
    tests/test_pruefung.py checks it still holds with the pinned httpx (requirements-panel.lock)."""
    try:
        import httpx._transports.default as transport
    except ImportError:
        return
    make = transport.create_ssl_context
    if getattr(make, "shared", False):
        return
    cache = {}
    lock = threading.Lock()

    def create_ssl_context(verify=True, cert=None, trust_env=True):
        if verify is not True or cert is not None:
            return make(verify=verify, cert=cert, trust_env=trust_env)
        with lock:
            if trust_env not in cache:
                cache[trust_env] = make(verify=True, cert=None, trust_env=trust_env)
            return cache[trust_env]
    create_ssl_context.shared = True
    transport.create_ssl_context = create_ssl_context


_share_tls()


def _merge(base, over):
    """Like jq's `*` in install.sh: objects merged key by key, everything else taken from `over`."""
    out = dict(base)
    for k, v in over.items():
        out[k] = _merge(base[k], v) if isinstance(v, dict) and isinstance(base.get(k), dict) else v
    return out


def shipped():
    """config.default.json (re-read when it changes, e.g. after an update)."""
    try:
        m = os.stat(DEFAULTS_PATH).st_mtime
        if m != _shipped["mtime"]:
            with open(DEFAULTS_PATH) as f:
                _shipped["cfg"], _shipped["mtime"] = json.load(f), m
    except (OSError, ValueError):
        pass
    return _shipped["cfg"]


def no_think(text):
    """An answer without the model's thinking. Qwen with thinking on gets "<think>" in the prompt, so a
    server that does not hand the thinking over apart sends it as text up to a lone "</think>": all of that
    goes, as does every "<think>...</think>" block."""
    text = re.sub(r"(?s)<think>.*?</think>", "", str(text or ""))
    return text.rsplit("</think>", 1)[-1].replace("<think>", "").strip()


def edit_distance(a, b, limit):
    """Edit distance of a and b, or limit + 1 once it is above limit (misheard or mistyped words)."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        if min(cur) > limit:
            return limit + 1
        prev = cur
    return prev[-1]


def load_config(section=None):
    """The configuration with the shipped default for every key that is missing (plan „Vereinheitlichen“,
    V01.0.268): one place for defaults instead of a `.get(key, default)` at every caller."""
    with open(CONFIG_PATH) as f:
        cfg = _merge(shipped(), json.load(f))
    return cfg[section] if section else cfg


def read_json(path, default=None):
    """The JSON in path, or a fresh copy of default when the file is missing, broken or of another kind than
    default (a dict where a list belongs). The one JSON reader next to write_json."""
    import copy
    try:
        with open(path) as f:
            d = json.load(f)
    except (OSError, ValueError):
        return copy.deepcopy(default)
    return d if default is None or isinstance(d, type(default)) else copy.deepcopy(default)


def beside(fn, *args, **kw):
    """Awaitable: fn(*args, **kw) in a thread beside the event loop, like asyncio.to_thread, but it still runs when
    the caller is cancelled (a speaker or a phone call that ends right after the answer): to_thread drops a job that
    still waits for a free thread, and the turn would be lost (code check 19.10. B6)."""
    return asyncio.shield(asyncio.get_running_loop().run_in_executor(None, functools.partial(fn, *args, **kw)))


def write_json(path, data, indent=None, mode=None, ensure_ascii=True, dir_mode=0o777):
    """Writes JSON atomically: a fresh temporary file next to it (never a fixed .tmp name two writers would share,
    never through a link), then rename. Keeps the file's mode, a new one gets 0600 (or mode); a missing folder is
    made with dir_mode. The one JSON writer (Richtlinie Teil 17, test_aufraeumen)."""
    import tempfile
    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, mode=dir_mode, exist_ok=True)
    if mode is None:
        try:
            mode = os.stat(path).st_mode & 0o777
        except FileNotFoundError:
            mode = 0o600
    fd, tmp = tempfile.mkstemp(prefix="." + os.path.basename(path) + ".", suffix=".tmp", dir=folder)
    try:
        # dumps, then one write: json.dump always takes the pure-Python encoder and is about six times slower
        # (600 KB: 53 against 9 ms; code check 19.10. B4)
        text = json.dumps(data, indent=indent, ensure_ascii=ensure_ascii)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, mode)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


class DayCounter(dict):
    """Numbers of today (Live page, Zustand → Technik): a dict with "day" (local date) and the counts, back to a
    fresh copy of the given zeros on a new local day. The one helper for every "today: n" counter in memory."""

    def __init__(self, **zero):
        import copy
        super().__init__(day="", **copy.deepcopy(zero))
        self._zero = zero

    @staticmethod
    def date(now=None):
        return time.strftime("%Y-%m-%d", time.localtime(now))

    def today(self, now=None):
        """Itself, reset first when the local date changed (now: epoch seconds, None = the clock)."""
        day = self.date(now)
        if self.get("day") != day:
            import copy
            self.clear()
            self.update(copy.deepcopy(self._zero), day=day)
        return self

    def bump(self, key, n=1, now=None):
        t = self.today(now)
        t[key] = t.get(key, 0) + n
        return t[key]

    def counts(self, now=None):
        """Today's counts without "day", read only: the zeros when nothing was counted today yet."""
        import copy
        if self.get("day") != self.date(now):
            return copy.deepcopy(self._zero)
        return {k: copy.deepcopy(v) for k, v in self.items() if k != "day"}


# Speech first (panel vorrang.py): every STT/TTS request touches this file, the panel holds its
# background work (and cancels its background requests to the language model) while it is fresh.
SPEECH_MARK = os.path.join(STATE, "speech-active")
_speech_marked = [0.0]


def speech_mark(now=None, path=None, end=False):
    """Notes "speech is running right now" for the panel; at most once a second (always at the end of
    a request, the panel's pause counts from there), never fails a request."""
    now = time.time() if now is None else now
    if not end and now - _speech_marked[0] < 1:
        return
    _speech_marked[0] = now
    path = path or SPEECH_MARK
    try:
        os.utime(path, (now, now))
    except FileNotFoundError:
        try:
            with open(path, "a"):
                pass
            os.utime(path, (now, now))
        except OSError:
            pass
    except OSError:
        pass


class SpeechMark:
    """ASGI middleware: speech_mark() while a speech request (POST /v1/audio/...) runs, also on every
    piece of a streamed answer, and once more at its end. Not for the panel's own background work (Abschrift,
    plan open-notebook Fund 0.1): a request with the stage "hinten" AND the valid key (signed_low) is no speech, else
    a transcription in the background would hold itself and every other background job. Without the key nothing
    changes: going down alone is open to any local caller, staying unmarked only to the panel."""

    def __init__(self, app, paths=("/v1/audio/",)):
        self.app, self.paths = app, tuple(paths)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope.get("method") != "POST" or not scope.get("path", "").startswith(self.paths):
            return await self.app(scope, receive, send)
        if signed_low(scope):
            return await self.app(scope, receive, send)
        speech_mark()

        async def sending(msg):
            if msg.get("type") == "http.response.body":
                speech_mark()
            await send(msg)
        try:
            await self.app(scope, receive, sending)
        finally:
            speech_mark(end=True)


# Priority for people (panel stufe.py, plan plaene/vorrang-personen.md): the panel tells the ASR/TTS
# services how urgent a request is. Only the panel can: it sends the stage together with a key from
# STATE/vorrang-key (made by the panel, readable only by the service user) and only from this machine.
# Anybody else (Open WebUI, apps with the API key, other machines) is always "normal", except that any caller of this
# machine may put itself last ("0" without the key: going down never takes anything from anyone; the Werkstatt's
# sandbox, werkstatt.py, asks the LLM-Tor that way).
STAGE_LOW, STAGE_NORMAL, STAGE_HIGH = 0, 1, 2
STAGE_HEADER, STAGE_KEY_HEADER = "x-spark-stufe", "x-spark-vorrang"
# a follow-up sentence of an answer whose listener still has audio buffered: waits behind first sentences (PrioGate)
FOLGE_HEADER = "x-spark-folgesatz"
_stage_key = [None]


def stage_key_path():
    return os.path.join(STATE, "vorrang-key")


def stage_key(create=False):
    """The shared secret ("" while there is none). The panel creates it once (create=True)."""
    if _stage_key[0]:
        return _stage_key[0]
    path = stage_key_path()
    try:
        with open(path) as f:
            key = f.read().strip()
    except OSError:
        key = ""
    if not key and create:
        import secrets
        key = secrets.token_hex(32)
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                f.write(key)
            os.replace(path + ".tmp", path)
        except OSError:
            return ""
    if len(key) == 64:
        _stage_key[0] = key
        return key
    return ""


def _stage(get, host):
    """(stage, signed): the stage a request asks for and whether it came from this machine with the panel's key."""
    import hmac
    import ipaddress
    got = get(STAGE_HEADER, "")
    if got not in ("0", "2"):
        return STAGE_NORMAL, False
    try:
        local = ipaddress.ip_address(host or "").is_loopback
    except ValueError:
        local = False
    key = stage_key()
    signed = local and bool(key) and hmac.compare_digest(get(STAGE_KEY_HEADER, "").encode(), key.encode())
    if local and got == "0":
        return STAGE_LOW, signed
    return (int(got), True) if signed else (STAGE_NORMAL, False)


def stage_of(request):
    """The stage of a request to a speech service: what the panel says, last for any local caller that asks, else normal."""
    return _stage(request.headers.get, request.client.host if request.client else "")[0]


def signed_low(scope):
    """An ASGI request with the stage "hinten" and the panel's valid key from this machine (SpeechMark leaves it unmarked)."""
    heads = {}
    for k, v in scope.get("headers") or ():
        heads.setdefault(k.decode("latin-1").lower(), v.decode("latin-1"))
    client = scope.get("client") or ("", 0)
    stage, signed = _stage(lambda k, d="": heads.get(k, d), client[0] if client else "")
    return stage == STAGE_LOW and signed


def _zahl(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v < 10 ** 9 else None


class GateFull(Exception):
    """Too many requests wait already."""


class PrioGate:
    """At most `slots` requests at once go on to an engine (as many as it takes, engine_max_seqs); the
    others wait here instead of in the engine's own first-come queue. Who waits goes by stage (2
    Vorrang, 1 normal, 0 hinten), then by arrival; a request never stops one that already runs. Every
    `age` seconds of waiting move a request one stage up, so nobody starves. Within a stage the first sentence of an
    answer goes before a follow-up sentence (FOLGE_HEADER, sent only while its listener still has audio buffered),
    for at most `folge` seconds of the follow-up's waiting; marking oneself a follow-up only ever lowers one's own
    place, so the header needs no key. A slot is given back at
    the end of the request, at the latest after `lease` seconds (a stream the client dropped before it
    began must not block the engine for good). One gate per engine and process (asyncio only)."""

    def __init__(self, slots, age=4.0, lease=90.0, most=64, clock=time.monotonic, folge=2.0):
        self.slots, self.age, self.lease, self.most, self.clock = max(1, int(slots)), age, lease, most, clock
        self.folge = folge
        self.running = {}       # ticket -> start
        self.tickets = {}       # ticket id -> ticket of the running ones
        self.waiting = []       # [stage, arrival, seq, future, ticket, fest, folge]
        self.seq = 0
        self.stats = {"waited": 0, "overtook": 0, "waited_max_ms": 0, "full": 0, "first_ahead": 0}

    def _busy(self):
        now = self.clock()
        for t, s in list(self.running.items()):
            if now - s > self.lease:
                del self.running[t]
                self.tickets.pop(t, None)
        return len(self.running)

    def _rank(self, w, now):
        stage = min(STAGE_HIGH, w[0] + int((now - w[1]) // self.age)) if self.age and not w[5] else w[0]
        return stage, 0 if w[6] and now - w[1] < self.folge else 1, -w[2]

    def _grant(self):
        while self.waiting and self._busy() < self.slots:
            now = self.clock()
            best = max(self.waiting, key=lambda w: self._rank(w, now))
            self.waiting.remove(best)
            if best[3].done():          # given up while waiting
                continue
            best[4]["overtook"] = sum(1 for w in self.waiting if w[2] < best[2])
            if not best[6]:
                best[4]["first_ahead"] = sum(1 for w in self.waiting if w[6] and w[2] < best[2])
            self.running[best[4]["id"]] = now
            self.tickets[best[4]["id"]] = best[4]
            best[3].set_result(True)

    async def enter(self, stage=STAGE_NORMAL, fest=False, folge=False):
        """Waits for a slot. Returns the ticket: {"id", "waited_ms", "overtook"}; pass it to leave(). fest: the stage
        never rises while waiting."""
        import asyncio
        self.seq += 1
        stage = stage if stage in (STAGE_LOW, STAGE_NORMAL, STAGE_HIGH) else STAGE_NORMAL
        ticket = {"id": self.seq, "waited_ms": 0, "overtook": 0, "stufe": stage, "folge": folge is True}
        if not self.waiting and self._busy() < self.slots:
            self.running[ticket["id"]] = self.clock()
            self.tickets[ticket["id"]] = ticket
            return ticket
        if len(self.waiting) >= self.most:
            self.stats["full"] += 1
            raise GateFull()
        t0 = self.clock()
        fut = asyncio.get_running_loop().create_future()
        self.waiting.append([stage, t0, self.seq, fut, ticket, fest is True, folge is True])
        self._grant()
        while not fut.done():   # a slot whose lease ran out frees itself: look again now and then
            try:
                await asyncio.wait({fut}, timeout=1.0)   # (never cancels fut itself)
                if not fut.done():
                    self._grant()
            except asyncio.CancelledError:
                if fut.done():
                    self.leave(ticket)
                else:
                    fut.cancel()
                    self.waiting = [w for w in self.waiting if w[3] is not fut]
                raise
        ticket["waited_ms"] = int((self.clock() - t0) * 1000)
        self.stats["waited"] += 1
        self.stats["overtook"] += ticket["overtook"]
        self.stats["waited_max_ms"] = max(self.stats["waited_max_ms"], ticket["waited_ms"])
        if ticket.get("first_ahead"):
            self.stats["first_ahead"] += 1
            print(f"vorrang: erster Satz vor {ticket['first_ahead']} Folgesatz/Folgesätzen, wartete "
                  f"{ticket['waited_ms'] / 1000:.1f} s", flush=True)
        elif ticket["overtook"]:
            print(f"vorrang: Stufe {stage} überholt {ticket['overtook']} wartende Anfrage(n), wartete "
                  f"{ticket['waited_ms'] / 1000:.1f} s", flush=True)
        return ticket

    def leave(self, ticket):
        """Gives the slot back (twice is harmless)."""
        if ticket and self.running.pop(ticket["id"], None) is not None:
            self.tickets.pop(ticket["id"], None)
            self._grant()

    def view(self):
        return dict(self.stats, running=self._busy(), waiting=len(self.waiting), slots=self.slots)

    @staticmethod
    def headers(ticket):
        """For the response: how long this request waited and how many it overtook (Logs → Anfragen)."""
        return {"X-Spark-Wait-Ms": str(ticket["waited_ms"]), "X-Spark-Overtook": str(ticket["overtook"])}


# ASR languages by ISO 639-1 code (OpenAI clients send codes, some recognizers want names).
ASR_ISO = {"zh": "Chinese", "en": "English", "yue": "Cantonese", "ar": "Arabic", "de": "German",
           "fr": "French", "es": "Spanish", "pt": "Portuguese", "id": "Indonesian", "it": "Italian",
           "ko": "Korean", "ru": "Russian", "th": "Thai", "vi": "Vietnamese", "ja": "Japanese",
           "tr": "Turkish", "hi": "Hindi", "ms": "Malay", "nl": "Dutch", "sv": "Swedish", "da": "Danish",
           "fi": "Finnish", "pl": "Polish", "cs": "Czech", "fil": "Filipino", "fa": "Persian",
           "el": "Greek", "ro": "Romanian", "hu": "Hungarian", "mk": "Macedonian"}


def fehler_stelle(e):
    """Where an exception stopped, in fixed words (kind, file, function, line) for a log line, never its message (it
    may name a profile's file or words); with the exception it came from ("aus ...") when there is one."""
    f = traceback.extract_tb(e.__traceback__)[-1] if e.__traceback__ is not None else None
    out = type(e).__name__ + (f" {os.path.basename(f.filename)} {f.name} {f.lineno}" if f else "")
    c = e.__context__
    if c is not None and c.__traceback__ is not None:
        g = traceback.extract_tb(c.__traceback__)[-1]
        out += f" | aus {type(c).__name__} {os.path.basename(g.filename)} {g.name} {g.lineno}"
    return out


def mem_available_gib(key="MemAvailable"):
    """GiB from /proc/meminfo: what is free for new work (MemAvailable), or with key="MemTotal" all of it."""
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith(key + ":"):
                return int(line.split()[1]) / 1024 / 1024
    return 0.0


# All speech-spark units log into their own journal namespace, capped by install.sh
# (/etc/systemd/journald@speech-spark.conf), so speech logs cannot fill the disk.
JOURNAL_NAMESPACE = "speech-spark"


def journal(unit, lines, fmt="cat"):
    """Last lines a unit logged, from its own namespace. The system journal only when this computer has no
    namespace yet (install from before it): every unit with logs has LogNamespace, so what the system journal
    still holds about it is from before the switch, weeks old, and must not show up as the current state
    (13.11.2026: an ASR error from 06.10 looked like a fresh one, because the engine had logged nothing new)."""
    import subprocess
    base = ["journalctl", "-u", unit, "-n", str(lines), "--no-pager", "-o", fmt]
    for cmd in (base[:1] + [f"--namespace={JOURNAL_NAMESPACE}"] + base[1:], base):
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        except Exception:
            continue
        if "No journal files" not in (r.stderr or ""):
            return r.stdout
    return ""


def quiet_access_log(paths=("/health", "/api/status", "/api/update", "/api/bench", "/api/logs/", "/api/logfilter")):
    """Drop the access-log lines of successful status polls (the panel asks every few seconds)."""
    import logging

    class Polls(logging.Filter):
        def filter(self, record):
            msg = record.getMessage()
            return not ('" 200' in msg and any(f'"GET {p}' in msg for p in paths))
    logging.getLogger("uvicorn.access").addFilter(Polls())


# ---------------------------------------------------------------- audio sample rate
# The engines resample every recording to 16 kHz. A header that claims "1 Hz" turns a 2 MB file into
# tens of GB on the way (and a full disk then stops the services), so the rate is checked before
# anything is decoded. Up to 192 kHz is fine: resampling down never grows the audio.
RATE_MIN, RATE_MAX = 8000, 192000


def _wav_rate(data):
    pos = 12
    while pos + 8 <= min(len(data), 1 << 16):
        cid, size = data[pos:pos + 4], int.from_bytes(data[pos + 4:pos + 8], "little")
        if cid == b"fmt " and pos + 16 <= len(data):
            return int.from_bytes(data[pos + 12:pos + 16], "little")
        pos += 8 + size + (size & 1)
    return None


def _ogg_rate(head):
    if b"OpusHead" in head:
        return 48000   # Opus always decodes at 48 kHz, whatever the header says it was recorded at
    i = head.find(b"\x01vorbis")
    if i >= 0 and i + 16 <= len(head):
        return int.from_bytes(head[i + 12:i + 16], "little")
    return None


def _probe_rate(data):
    """Sample rate of any other container (mp4/m4a from Safari, mp3, webm with another codec) by
    ffprobe on a temporary file (an m4a keeps its index at the end, so a pipe would not do)."""
    import shutil
    import subprocess
    import tempfile
    if not shutil.which("ffprobe"):
        print("audio: ffprobe is missing, the sample rate of this file is not checked", flush=True)
        return RATE_MIN
    with tempfile.NamedTemporaryFile(suffix=".audio") as f:
        f.write(data)
        f.flush()
        try:
            p = subprocess.run(["ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-select_streams", "a", "-show_entries", "stream=sample_rate",
                                "-of", "csv=p=0", f.name], capture_output=True, text=True, timeout=20)
        except (OSError, subprocess.TimeoutExpired):
            return None
    rates = [int(x) for x in p.stdout.split() if x.strip().isdigit()]
    return min(rates) if rates and p.returncode == 0 else None


def audio_rate(data):
    """The sample rate an audio file will be decoded at, or None when it cannot be found out.
    Reads only the header for WAV, FLAC, Ogg and WebM/Opus; anything else asks ffprobe."""
    head = bytes(data[:1 << 16])
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return _wav_rate(head)
    if head[:4] == b"fLaC" and len(head) >= 21:
        return (head[18] << 12) | (head[19] << 4) | (head[20] >> 4)
    if head[:4] == b"OggS":
        rate = _ogg_rate(head)
        if rate:
            return rate
    if head[:4] == b"\x1a\x45\xdf\xa3" and b"A_OPUS" in head:
        return 48000   # WebM with Opus (what browsers record)
    return _probe_rate(data)


def audio_rate_ok(data):
    """"" when the recording may go to an engine, else why not (for a 415)."""
    rate = audio_rate(data)
    if rate is None:
        return "cannot read this audio"
    if not RATE_MIN <= rate <= RATE_MAX:
        return f"unsupported sample rate {rate} Hz (allowed {RATE_MIN}-{RATE_MAX})"
    return ""


# Notbetrieb mit Parakeet on this device (panel/notbetrieb.py): asr_proxy.py with SPEECH_SPARK_NOTASR=1
NOTASR_PORT = 31009
NOTASR_IDLE = 600      # seconds without a recording before Parakeet gives its memory back
ASR_UMWEG = None       # set by panel/notbetrieb.py: callable() -> True while this computer's Parakeet hears
# Pi-Stimme (pistimme.py): the Piper voice Thorsten on this computer's CPU speaks while the Sprachausgabe endpoint is gone
# (Notbetrieb, Einstellungen → Endpunkte)
NOTTTS_PORT = 31022
NOTTTS_IDLE = 600      # seconds without a sentence before the voice gives its memory back
TTS_UMWEG = None       # set by panel/notbetrieb.py: callable() -> True while this computer's voice speaks


def ist_pistimme(url):
    """The address goes to this computer's Pi-Stimme (its sound is never kept as another voice's)."""
    return str(url).startswith(f"http://127.0.0.1:{NOTTTS_PORT}/")
WARTUNG_FILE = os.path.join(STATE, "wartung.json")   # the Wartungspause (panel/wartung.py)


def installed_version():
    """What update.sh / install.sh installed (PREFIX/VERSION.json: commit, short, subject, date, …)."""
    try:
        with open(os.path.join(PREFIX, "VERSION.json")) as f:
            return json.load(f)
    except Exception:
        return {"commit": None, "subject": "unknown"}


try:
    _START_DIR = os.getcwd()   # where this process was started (systemd: WorkingDirectory)
except OSError:
    _START_DIR = None


def fester_ordner():
    """An existing working folder for a program this process starts (common.run). install.sh swaps app/ for a new
    copy and deletes the old one; when a run stops half way (before it restarts the panel), the panel keeps running
    in the deleted folder, and git refuses to start there ("Unable to read current working directory", V01.1.315:
    Update → "Jetzt prüfen" broke). Then the process moves back to the folder it was started in (the new copy has
    the same path), else to /, and says so once in fixed words."""
    try:
        return os.getcwd()
    except OSError:
        pass
    for d, wort in ((_START_DIR, "startordner"), ("/", "wurzel")):
        if d and os.path.isdir(d):
            try:
                os.chdir(d)
                print(f"zustand: arbeitsordner fehlte, jetzt {wort}", flush=True)
                return d
            except OSError:
                continue
    return "/"


def run(cmd, timeout=10, env=None):
    """A command without a shell: (exit code, stdout+stderr); any failure is (1, its text). It always starts in an
    existing folder (fester_ordner), never in one an update deleted."""
    import subprocess
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, env=env, cwd=fester_ordner())
        return p.returncode, (p.stdout + p.stderr).strip()
    except Exception as e:
        return 1, str(e)


def uhr():
    """This computer's clock (Ohne Internet, offline.py): {"t": seconds since 1970, "ntp": whether a time server set it}.
    "ntp" is the kernel's own word (adjtimex: not TIME_ERROR), the same timedatectl shows as "NTP synchronized", for
    timesyncd and chrony alike, read without a program; None where it cannot be read (no Linux)."""
    ntp = None
    try:
        import ctypes
        import ctypes.util
        buf = ctypes.create_string_buffer(512)   # struct timex with modes 0: only read, never set
        state = ctypes.CDLL(ctypes.util.find_library("c") or "libc.so.6", use_errno=True).adjtimex(buf)
        ntp = None if state < 0 else state != 5   # 5 = TIME_ERROR: the clock is not synchronised
    except (OSError, AttributeError, TypeError):
        pass
    return {"t": time.time(), "ntp": ntp}


def unit_exists(unit):
    code, out = run(["systemctl", "list-unit-files", unit + ".service", "--no-legend"])
    return code == 0 and out.startswith(unit + ".service")


# the language model's fixed name in /v1/models of the panel's own /v1 (Dominik 2026-11-10 „1“): the same
# whatever model runs behind it; the real one goes along only as the extra field "modell"
LLM_ALIAS = "sprachmodell"


def pinned_context(pem, minimum=None):
    """An SSLContext that trusts exactly this one certificate (PEM), checked inside the handshake; the name is not
    compared, the certificate itself must match. A missing or broken PEM trusts nothing (every handshake fails)."""
    import ssl
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.minimum_version = minimum or ssl.TLSVersion.TLSv1_2
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_REQUIRED
    ctx.verify_flags |= ssl.VERIFY_X509_PARTIAL_CHAIN     # the pinned (leaf) certificate is the only anchor
    if pem:
        try:
            ctx.load_verify_locations(cadata=pem)
        except (ssl.SSLError, ValueError, TypeError):
            pass
    return ctx


# set by endpunkte.py: mounts(sync) -> {"https://IP:port": transport} for endpoints with a pinned certificate
MOUNTS_HOOK = None


def _pin_models():
    """Every httpx client of this process that does not bring its own transport, mounts or verify reaches an
    endpoint with a pinned certificate (Einstellungen → Endpunkte) only through that certificate (MOUNTS_HOOK): one
    place instead of a mount at each of the ~50 clients that talk to speech, pictures or the language model.
    netguard.client brings its own transport, so a tool never gets this way. tests/test_endpunkte.py checks it."""
    try:
        import httpx
    except ImportError:
        return
    for cls, sync in ((httpx.AsyncClient, False), (httpx.Client, True)):
        init = cls.__init__
        if getattr(init, "pinned", False):
            continue

        def __init__(self, *args, _init=init, _sync=sync, **kw):
            if kw.get("transport") is None and kw.get("mounts") is None and kw.get("verify", True) is True:
                try:
                    m = MOUNTS_HOOK(sync=_sync) if MOUNTS_HOOK else None
                except (OSError, ValueError, KeyError):
                    m = None
                if m:
                    kw["mounts"] = m
            _init(self, *args, **kw)
        __init__.pinned = True
        cls.__init__ = __init__


def _loopback(host):
    import ipaddress
    try:
        return ipaddress.ip_address(host or "").is_loopback
    except ValueError:
        return False


def api_key_dependency():
    """FastAPI dependency for the stand-in services on this device (Parakeet, Pi-Stimme): only this machine itself
    may call them; the panel is their only caller."""
    from fastapi import HTTPException, Request

    def dep(request: Request):
        if not _loopback(request.client.host if request.client else ""):
            raise HTTPException(401, "only this machine may call")
    return dep


class _TooLarge(Exception):
    pass


class BodyLimit:
    """ASGI middleware: refuses request bodies over a per-path limit before anything reads them.
    FastAPI parses File/Form/JSON parameters before it runs the login check, so without this anyone
    could fill the disk or memory with a big upload that only gets its 401 afterwards. `limits` is
    [(path prefix, bytes or a function returning them)], first match wins; `gate(scope)` may refuse a big upload from someone who is
    clearly not logged in (False -> 401) before a byte of it is read."""

    def __init__(self, app, limits=(), default=2 * 1024**2, gate=None, gated=()):
        self.app, self.limits, self.default, self.gate, self.gated = app, list(limits), default, gate, tuple(gated)

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        path = scope.get("path", "")
        limit = next((n for p, n in self.limits if path.startswith(p)), self.default)
        limit = limit() if callable(limit) else limit       # a limit the admin sets (documents)
        cl = dict(scope.get("headers") or []).get(b"content-length", b"")
        if cl.isdigit() and int(cl) > limit:
            return await self._reply(send, 413, "request too large")
        if self.gate and path.startswith(self.gated) and not self.gate(scope):
            return await self._reply(send, 401, "login required")
        seen, started = 0, False

        async def recv():
            nonlocal seen
            msg = await receive()
            if msg["type"] == "http.request":
                seen += len(msg.get("body", b""))
                if seen > limit:
                    raise _TooLarge()
            return msg

        async def snd(msg):
            nonlocal started
            if msg["type"] == "http.response.start":
                started = True
            await send(msg)

        try:
            await self.app(scope, recv, snd)
        except _TooLarge:
            if not started:
                await self._reply(send, 413, "request too large")

    @staticmethod
    async def _reply(send, status, text):
        import json as _json
        body = _json.dumps({"detail": text}).encode()
        await send({"type": "http.response.start", "status": status,
                    "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]})
        await send({"type": "http.response.body", "body": body})


def inside(request):
    """The caller may see details (errors, model, voices): only this machine itself."""
    return _loopback(request.client.host if request.client else "")


def outside_view(out):
    """What /health shows to anybody else: whether the service is up, nothing more."""
    return {"service": out.get("service"), "status": out.get("status")}


_pin_models()


# ---------------------------------------------------------------- update progress (update.sh, install.sh)
# update.sh and install.sh write it to STATE/update-progress.json; the panel shows it (update.py) and the case's display.
UPDATE_PROGRESS = os.path.join(STATE, "update-progress.json")
# install.sh sections -> (share of the bar, German label)
# the first steps come before install.sh: the panel at the click (update.begin), then update.sh
UPDATE_STEPS = [("Sicherung vor dem Update", 1, "Sicherung vor dem Update"), ("Update startet", 2, "Update startet"),
                ("Lädt und prüft", 3, "Lädt und prüft die neue Version"), ("Neue Version", 5, "Neue Version geladen"),
                ("System packages", 10, "Systempakete"),
                ("Service user", 14, "Dienstkonto und Ordner"), ("Git clone", 16, "Git-Kopie"),
                ("config.json", 20, "Einstellungen übernehmen"),
                ("certificate", 24, "Zertifikat"), ("Checking ports", 26, "Ports prüfen"),
                ("Python env for the panel", 38, "Python-Umgebung Panel"),
                ("Downloading", 62, "Ersatzmodelle prüfen"), ("Installing application files", 72, "Programmdateien installieren"),
                ("Self-test", 76, "Selbsttest"),
                ("systemd units", 80, "Dienste einrichten"), ("Starting services", 86, "Dienste neu starten und laden"),
                ("Smoke test", 95, "Kurztest"), ("Fertig", 100, "Fertig")]


def update_anteil(text):
    """(percent, German label) of an update step text: the last of UPDATE_STEPS it names, else 3 % and the text."""
    pct, label = 3, str(text)
    for key, share, name in UPDATE_STEPS:
        if key.lower() in str(text).lower():
            pct, label = share, name
    return pct, label


# ---------------------------------------------------------------- background loops of the model services
DAUERLAUF_PAUSE = 30     # seconds before a background loop that ended with an error starts again
_dauerlaeufe = set()     # asyncio keeps only a weak reference: an unreferenced task can vanish mid-way


def dauerlauf(bereich, name, make, pause=DAUERLAUF_PAUSE):
    """Starts a background loop of a model service (endpoint checks, stand-ins) that must never
    end: keeps the task, and when the loop ends with an error writes one line ("<bereich>: hintergrundlauf <name>
    fehler | <Type> | neu in 30 s") and starts it again. Before (code review 2026-11-11, point 5) such a loop was an
    unreferenced asyncio.create_task without a catch: one error and the loop stopped for good
    again, or an engine never warmed up, without a word in the log. make: a function returning the loop's coroutine.
    The panel's own tasks use core.spawn."""
    async def lauf():
        while True:
            try:
                await make()
                return
            except asyncio.CancelledError:
                raise
            except Exception as e:   # noqa: BLE001  (a loop must survive whatever one round threw)
                print(f"{bereich}: hintergrundlauf {name} fehler | {type(e).__name__} | neu in {int(pause)} s", flush=True)
                await asyncio.sleep(pause)
    task = asyncio.get_running_loop().create_task(lauf(), name=f"{bereich}-{name}")
    _dauerlaeufe.add(task)
    task.add_done_callback(_dauerlaeufe.discard)
    return task
