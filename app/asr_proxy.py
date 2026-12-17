"""Notbetrieb mit Parakeet: this computer's own speech recognition while the Spracherkennung endpoint is gone.

Switch chat.notbetrieb_asr, panel notbetrieb.py; the endpoint itself is under Einstellungen → Endpunkte. Runs as the unit
speech-spark-notasr with SPEECH_SPARK_NOTASR=1 on 127.0.0.1:NOTASR_PORT only, speaks the OpenAI form
(POST /v1/audio/transcriptions), loads parakeet-primeline (int8 ONNX on the CPU, parakeet.py) at the first recording and
unloads it after NOTASR_IDLE seconds without one. Only this computer may call it (common.api_key_dependency).
"""
import asyncio
import os
import time
from collections import deque

import uvicorn
from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response

import parakeet
from common import (dauerlauf, ASR_ISO, audio_rate_ok, BodyLimit, GateFull, PrioGate, inside, outside_view,
                    api_key_dependency, NOTASR_IDLE, NOTASR_PORT, quiet_access_log, SpeechMark, stage_of)

NAME_TO_ISO = {v.lower(): k for k, v in ASR_ISO.items()}
app = FastAPI(title="Notbetrieb: Parakeet")
# innermost: only requests that passed the size limit count as speech
app.add_middleware(SpeechMark)
app.add_middleware(BodyLimit, default=201 * 1024**2)
auth = [Depends(api_key_dependency())]
started = time.time()
stats = {"requests": 0, "failures": 0, "streams": 0, "last_error": None, "active": 0}
recent = deque(maxlen=50)  # (seconds, audio_seconds or None)
local = parakeet.Recognizer()
gate = PrioGate(2)
MAX_UPLOAD = 200 * 1024**2


def fail(msg):
    stats["failures"] += 1
    stats["last_error"] = {"time": time.time(), "error": msg}


def iso_language(lang):
    """'de', 'German', 'auto' or None -> ISO code or None (= the model's own)."""
    lang = str(lang or "auto").strip()
    if lang.lower() == "auto":
        return None
    return NAME_TO_ISO.get(lang.lower(), lang.lower())


@app.on_event("startup")
async def start():
    local.status = "idle"
    dauerlauf("asr", "leerlauf", idle_loop)


async def idle_loop():
    """The recognizer goes again when nobody spoke for NOTASR_IDLE seconds."""
    while True:
        await asyncio.sleep(30)
        if local.status == "ready" and not stats["active"] and time.monotonic() - local.used > NOTASR_IDLE:
            await asyncio.to_thread(local.unload)


async def wake_local():
    """The first recording loads the recognizer and waits for it (once, however many come at once)."""
    if local.status in ("idle", "error"):
        local.status = "loading"
        await asyncio.to_thread(local.load)
    while local.status == "loading":
        await asyncio.sleep(0.2)


@app.get("/health")
async def health(request: Request):
    if not inside(request):
        return outside_view({"service": "asr", "status": local.status})
    lat = [r[0] for r in recent]
    return {"service": "asr", "status": local.status, "error": local.error, "model": parakeet.NAME,
            "recognizer": "parakeet", "uptime_s": round(time.time() - started), "load_seconds": local.load_seconds,
            "requests": stats["requests"], "failures": stats["failures"], "streams": stats["streams"],
            "busy": stats["active"] > 0, "last_error": stats["last_error"],
            "avg_latency_s": round(sum(lat) / len(lat), 3) if lat else None, "queue": gate.view()}


@app.get("/v1/models", dependencies=auth)
def models():
    return {"object": "list", "data": [{"id": parakeet.NAME, "object": "model", "owned_by": "local"}]}


async def read_upload(upload):
    data = bytearray()   # appending to bytes copies everything each time
    while chunk := await upload.read(1 << 20):
        data += chunk
        if len(data) > MAX_UPLOAD:
            raise HTTPException(413, "audio file larger than 200 MB")
    return bytes(data)


@app.post("/v1/audio/transcriptions", dependencies=auth)
async def transcriptions(request: Request):
    form = await request.form()
    upload = form.get("file")
    if upload is None or isinstance(upload, str):
        raise HTTPException(400, "field 'file' is required")
    await wake_local()
    if local.status != "ready":
        raise HTTPException(503, f"Parakeet {local.status}: {local.error or ''}".strip())
    opts = {k: v for k, v in form.multi_items() if k != "file" and isinstance(v, str)}
    want = opts.get("response_format", "json")
    stream = str(opts.get("stream", "")).lower() in ("true", "1")
    if want not in ("json", "text", "verbose_json"):
        raise HTTPException(400, "response_format must be json, text or verbose_json")
    lang = iso_language(opts.get("language"))
    try:
        ticket = await gate.enter(stage_of(request))
    except GateFull:
        raise HTTPException(503, "ASR busy: too many recordings waiting")
    try:
        audio = await read_upload(upload)
        bad = await asyncio.to_thread(audio_rate_ok, audio)
        if bad:
            raise HTTPException(415, bad)
        stats["requests"] += 1
        return await local_transcription(upload, audio, want, stream, lang, time.time(), PrioGate.headers(ticket))
    finally:
        gate.leave(ticket)


async def local_transcription(upload, audio, want, stream, lang, t0, waited=None):
    import tempfile
    suffix = os.path.splitext(upload.filename or "")[1] or ".wav"
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(audio)  # read once above: a second read of the upload would be empty
        path = tmp.name
    stats["active"] += 1
    try:
        text, audio_s = await asyncio.to_thread(local.transcribe_file, path)
    except ValueError as e:
        fail(str(e))
        raise HTTPException(415, str(e))
    except Exception as e:
        fail(f"{type(e).__name__}: {e}")
        raise HTTPException(500, f"{type(e).__name__}: {e}")
    finally:
        stats["active"] -= 1
        os.unlink(path)
    dt = time.time() - t0
    recent.append((dt, audio_s or None))
    headers = {"X-Processing-Seconds": f"{dt:.3f}", **(waited or {})}
    if stream:
        stats["streams"] += 1
        return Response(parakeet.sse(text, audio_s), media_type="text/event-stream",
                        headers=dict(headers, **{"Cache-Control": "no-cache"}))
    if want == "text":
        return PlainTextResponse(text, headers=headers)
    if want == "verbose_json":
        return JSONResponse({"task": "transcribe", "language": lang or "de", "duration": audio_s,
                             "text": text, "segments": [], "processing_s": round(dt, 3)}, headers=headers)
    return JSONResponse({"text": text, "usage": {"type": "duration", "seconds": round(audio_s, 2)},
                         "processing_s": round(dt, 3)}, headers=headers)


if __name__ == "__main__":
    quiet_access_log()
    uvicorn.run(app, host="127.0.0.1", port=NOTASR_PORT)
