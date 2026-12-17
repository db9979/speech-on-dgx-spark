"""Tonteile: the one helper that has the Spark's own speech output speak one part (plan open-notebook 5.3, Push 5a).

sprich(text, voice, stufe, frist, grenze, sprache, art) posts one part to the Sprachausgabe endpoint (Einstellungen →
Endpunkte, OpenAI POST /v1/audio/speech, response_format pcm, through sprachweg) and returns the bytes as they came:
16-bit mono PCM at 24 kHz, or a WAV when the endpoint ignores response_format. voice is a name the endpoint offers
(any other speaks with the default voice). stufe "hinten" goes along only to this device's stand-in (endpunkte.kopf):
there the speech output lets it wait behind every person and common.SpeechMark does not take it for speech
(common.signed_low, V01.1.336); an endpoint in the network never gets the stage.

art (the Hörstück as a discussion, V01.1.364) is a fixed English addition of the caller for how a part is spoken
("curious, lively and interested"), never a word of a model: it goes as OpenAI "instructions" (a model that does not
follow them ignores them). Without art the body has no instructions (the Dungeon's calls).

An error status of the speech output is RuntimeError("tts <status>"), with the endpoint's own word when it says
"busy" or "loading" (NICHT). Above grenze bytes the part is given up (RuntimeError("tts")).

Users: dungeon.ask_tts (a thin call) and hoerstueck.py (one line of a Hörstück per step).
"""
import re

NICHT = re.compile(r"\b(loading|busy)\b")   # why the speech output said 503, when it says it
GRENZE = 32 * 1024 * 1024    # bytes of one part at most (about 11 min of 24 kHz PCM)
FRIST = 150                  # seconds one part may take


async def sprich(text, voice="", stufe="", frist=FRIST, grenze=GRENZE, sprache="", art=""):
    """One part spoken by the Spark's speech output (bytes as they came; tests replace the callers' wrappers).
    sprache: "German" or "English" when the caller knows the part's language (the Hörstück), for preparing the text."""
    import httpx
    import sprachweg
    body = sprachweg.tts_body(text, voice=voice, instructions=art, sprache=sprache if sprache in ("German", "English") else "")
    if not body["input"]:
        raise RuntimeError("tts leer")
    out = bytearray()
    async with httpx.AsyncClient(timeout=httpx.Timeout(frist, connect=5)) as c:
        async with c.stream("POST", sprachweg.tts_url(), json=body, headers=sprachweg.tts_kopf(stufe)) as r:
            if r.status_code != 200:
                m = NICHT.search((await r.aread())[:400].decode("utf-8", "replace"))
                raise RuntimeError(f"tts {r.status_code}" + (f" {m.group(1)}" if m else ""))
            async for part in r.aiter_bytes():
                out += part
                if len(out) > grenze:
                    raise RuntimeError("tts")
    return bytes(out)
