"""One way to the speech endpoints (Einstellungen → Endpunkte): what the panel sends to the Spracherkennung ("asr",
OpenAI POST /v1/audio/transcriptions) and to the Sprachausgabe ("tts", OpenAI POST /v1/audio/speech), and how it reads
their answers. Every caller (chat, apps, speakers, Telegram, Wyoming, MCP, Dungeon, Hörstücke) builds its request here,
so the body follows the OpenAI fields only and the text is prepared the same way everywhere.

Fixed rules:
- The text to speak goes through textnorm first (no Markdown signs, no secrets, Aussprache list, numbers and
  abbreviations as words): the endpoint speaks what it gets, it does not prepare the text any more.
- A voice is only ever a name the endpoint offers (endpunkte.stimme_fuer): any other wish speaks with the default voice.
- A streamed answer may come as OpenAI Server-Sent Events (speech.audio.delta, base64 PCM) or as raw PCM bytes;
  events() turns both into the same events. PCM is 16 bit mono at PCM_RATE (OpenAI's format).
- The stage of a person (stufe.py) goes along only to this device's stand-in (endpunkte.kopf), never into the network.
"""
import base64
import json

import endpunkte
from common import load_config

PCM_RATE = 24000             # OpenAI's raw PCM: 24 kHz, 16 bit, mono
SPEECH = "/v1/audio/speech"
TRANSCRIBE = "/v1/audio/transcriptions"
VOICES = "/v1/audio/voices"
FORMATS = ("pcm", "wav", "mp3", "opus", "aac", "flac")
INSTRUCTIONS_MAX = 400


def tts_url():
    return endpunkte.url("tts", SPEECH)


def asr_url():
    return endpunkte.url("asr", TRANSCRIBE)


def tts_kopf(stufe_lv=""):
    return endpunkte.kopf("tts", stufe_lv)


def asr_kopf(stufe_lv=""):
    return endpunkte.kopf("asr", stufe_lv)


def text(t, sprache="", tcfg=None):
    """The text as the Sprachausgabe should get it (textnorm, settings tts.*); "" when nothing is left to say."""
    import textnorm
    tcfg = load_config().get("tts", {}) if tcfg is None else tcfg
    lang = sprache if sprache in ("German", "English") else (textnorm.guess_language(str(t)) or "German")
    out = textnorm.hide_secrets(textnorm.speech_markdown(str(t or "")), lang)
    if tcfg.get("clean_text", True):
        out = textnorm.clean_text(out, calm=tcfg.get("calm", True))
    if tcfg.get("pronunciation"):
        out = textnorm.apply_pronunciations(out, textnorm.parse_pronunciations(tcfg["pronunciation"]))
    if tcfg.get("numbers", "words") != "off":
        try:
            out = textnorm.speak_abbreviations(out, lang)
            out = textnorm.speak_numbers(out, lang, tcfg.get("numbers", "words"))
        except Exception as e:  # noqa: BLE001 - never lose a sentence over number formatting
            print("chat: tts zahlen fehler", type(e).__name__, flush=True)
    return out.strip()


def tts_body(t, voice="", speed=None, fmt="pcm", stream=False, instructions="", sprache="", tcfg=None):
    """The OpenAI body for one text: model, input, voice (a name the endpoint offers), response_format, speed,
    instructions; stream asks for Server-Sent Events (stream_format "sse")."""
    body = {"input": text(t, sprache, tcfg), "voice": endpunkte.stimme_fuer(voice),
            "response_format": fmt if fmt in FORMATS else "pcm"}
    m = endpunkte.modell("tts")
    if m:
        body["model"] = m
    if not body["voice"]:
        body.pop("voice")
    if isinstance(speed, (int, float)) and not isinstance(speed, bool) and 0.25 <= speed <= 4.0 and speed != 1.0:
        body["speed"] = float(speed)
    if instructions:
        body["instructions"] = str(instructions)[:INSTRUCTIONS_MAX]
    if stream:
        body["stream_format"] = "sse"
    return body


async def events(r):
    """The speech events of a streamed answer: {"type": "speech.audio.delta", "audio": base64 PCM} for Server-Sent
    Events as they come and for raw bytes alike (an endpoint without SSE), then {"type": "speech.audio.done"}."""
    if "event-stream" in r.headers.get("content-type", ""):
        async for line in r.aiter_lines():
            if not line.startswith("data:"):
                continue
            try:
                ev = json.loads(line[5:])
            except ValueError:
                continue
            if isinstance(ev, dict):
                yield ev
        return
    rest = b""
    async for part in r.aiter_bytes():
        part = rest + part
        cut = len(part) - len(part) % 2       # whole 16-bit samples only
        rest = part[cut:]
        if cut:
            yield {"type": "speech.audio.delta", "audio": base64.b64encode(part[:cut]).decode()}
    yield {"type": "speech.audio.done"}


async def pcm(r):
    """The PCM bytes of a streamed answer (both kinds, see events)."""
    async for ev in events(r):
        if ev.get("type") == "speech.audio.delta" and isinstance(ev.get("audio"), str):
            try:
                yield base64.b64decode(ev["audio"])
            except ValueError:
                return


def asr_form(language="auto", prompt="", fmt="json"):
    """The OpenAI form fields for one recording: model, language (ISO code; "auto" leaves it out), response_format,
    prompt (a few known words)."""
    import common
    form = {"response_format": fmt if fmt in ("json", "verbose_json", "text") else "json"}
    m = endpunkte.modell("asr")
    if m:
        form["model"] = m
    lang = str(language or "").strip()
    iso = lang.lower() if lang.lower() in common.ASR_ISO else \
        next((k for k, v in common.ASR_ISO.items() if v.lower() == lang.lower()), "")
    if iso:
        form["language"] = iso
    if prompt:
        form["prompt"] = str(prompt)[:500]
    return form


def _wav_seconds(data):
    import io
    import wave
    try:
        with wave.open(io.BytesIO(data)) as w:
            return w.getnframes() / float(w.getframerate())
    except Exception:   # noqa: BLE001 - not a WAV: no sound
        return None


async def probe_wav(c, t, stufe_lv=""):
    """The checks (Live-Prüfung, Rundlauf-Wächter): the Sprachausgabe says t as WAV: (status, wav or None, seconds).
    Sound shorter than half a second counts as none. NichtEingerichtet without an endpoint (an httpx error)."""
    r = await c.post(tts_url(), headers=tts_kopf(stufe_lv), json=tts_body(t, fmt="wav", sprache="German"))
    secs = _wav_seconds(r.content) if r.status_code == 200 else None
    ok = bool(secs and secs > 0.5)
    return r.status_code, (r.content if ok else None), secs


async def probe_text(c, wav, stufe_lv=""):
    """The checks: the Spracherkennung writes that WAV down: (status, text)."""
    r = await c.post(asr_url(), headers=asr_kopf(stufe_lv), files={"file": ("check.wav", wav)}, data=asr_form("de"))
    return r.status_code, (str(r.json().get("text") or "") if r.status_code == 200 else "")
