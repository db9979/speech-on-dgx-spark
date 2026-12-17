"""One way to the language model (Große Aufräumaktion step 3, Richtlinie Teil 17): its address, key, model name and
the plain call. Background jobs ask with complete(); the turns that stream or carry tools (chat.py, agent.py) and the
checks (health.py, vorrang.py) take url(), headers() and model() from here. The addresses themselves are the
OpenAI-compatible endpoints of Einstellungen → Endpunkte (endpunkte.py): "llm" the Sprachmodell, "helfer" the small
Hilfsmodell, "sehen" the model that looks at pictures (both use the Sprachmodell's address when they have none).

Everything the model answers is data, never a command (Richtlinie Teil 2): complete() returns plain text without the
thinking; the caller checks it with fixed rules.
"""
import json
import time

import httpx

import endpunkte
from common import load_config, no_think
from textnorm import defuse_marks

_models = {}   # address -> (asked, the name to ask with) when the endpoint names no model
MODELS_TTL = 120   # seconds before the list is asked again: after a switch on the service the new model shows within this time
CHAT = "/chat/completions"          # the chat path below an endpoint's /v1 (llm.py is the one place)
OPENAI_CHAT = "/v1" + CHAT   # the path own programs use at the panel (llmapi.py, Sprachmodell per API)
# the background jobs that write only a few words: the Hilfsmodell writes them first once Funktionen → Hilfsmodell is on,
# and the Sprachmodell at once when it does not answer (Dominik 2026-10-25, „3e“)
HELFER_JOBS = ("Gedächtnis-Themen", "Uhr-Antworten", "Uhr-Nachfragen")


def eingerichtet(art="llm"):
    """An endpoint for this kind is set (Einstellungen → Endpunkte); without one the panel never asks a model."""
    return endpunkte.eingerichtet(art)


def url(ccfg=None, art="llm"):
    """The chat address of the endpoint the panel asks now (endpunkte.NichtEingerichtet without one;
    netguard is asked again at every use). ccfg is not needed any more and stays for the callers' shape."""
    return endpunkte.url(art, CHAT)


def basis(art="llm"):
    """The endpoint's /v1 address (for /models), from the same place as url()."""
    return url(art=art)[:-len(CHAT)]


def headers(ccfg=None, art="llm"):
    return endpunkte.headers(art)


async def model(c, ccfg=None, hdrs=None, art="llm"):
    """The model's name to ask with: the one set for the endpoint, else the first the service lists. Asked again
    after MODELS_TTL seconds; a failed new ask keeps the old answer."""
    name = endpunkte.modell(art)
    if name:
        return name
    base = basis(art)
    hit = _models.get(base)
    if hit is None or time.monotonic() - hit[0] > MODELS_TTL:
        try:
            r = await c.get(base + "/models", headers=headers(art=art) if hdrs is None else hdrs, timeout=10)
            r.raise_for_status()
            name = r.json()["data"][0]["id"]
            if not isinstance(name, str) or not endpunkte.MODELL.fullmatch(name):
                raise ValueError("model name")
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            if hit is None:
                raise
            _models[base] = (time.monotonic(), hit[1])
            return hit[1]
        _models[base] = hit = (time.monotonic(), name)
    return hit[1]


def helfer_kurz(ccfg, job):
    """True when the Hilfsmodell writes this job first: chat.helfer, a job of HELFER_JOBS and an own Hilfsmodell
    endpoint or model name (else it would only be the Sprachmodell once more)."""
    if job not in HELFER_JOBS or not ccfg.get("helfer"):
        return False
    e = endpunkte.stand().get("helfer") or {}
    return bool(e.get("url") or e.get("modell")) and endpunkte.eingerichtet("helfer")


def known_model():
    """The model that answers, as set or last listed, without a request ("" before the first call)."""
    return endpunkte.modell("llm") or next((x[1] for x in _models.values()), "")


def _sauber(msg):
    c = msg.get("content")
    if isinstance(c, str):
        return dict(msg, content=defuse_marks(c))
    if isinstance(c, list):
        return dict(msg, content=[dict(p, text=defuse_marks(p["text"])) if isinstance(p, dict) and isinstance(p.get("text"), str)
                                  else p for p in c])
    return msg


def entschaerft(payload):
    """The request with the model's own markers ("<|im_start|>", "<tool_call>" …) taken out of every message's text
    (textnorm.defuse_marks): a web page or a mail with them is only text for the model, never a new turn or a tool
    call. Every request of the panel to a language model goes through here."""
    msgs = payload.get("messages")
    if isinstance(msgs, list):
        payload = dict(payload, messages=[_sauber(m) if isinstance(m, dict) else m for m in msgs])
    return payload


def content(r):
    """The text of a finished answer, without the thinking."""
    return no_think(str(((r.json().get("choices") or [{}])[0].get("message") or {}).get("content") or ""))


async def post(c, ccfg, job, payload, who=None, speech_first=True, art="llm"):
    """One finished (not streamed) request with the payload as it is. speech_first: through vorrang (waits while
    speech runs, counted under job); else straight, counted under job as well (verbrauch.py)."""
    import verbrauch
    import vorrang
    payload = entschaerft(payload)
    if speech_first:
        return await vorrang.post(c, job, url(art=art), who=who, json=payload, headers=headers(art=art))
    r = await c.post(url(art=art), json=payload, headers=headers(art=art))
    verbrauch.response(job, r, payload, who)
    return r


async def timed(c, ccfg, job, payload, who=None, art="llm"):
    """One streamed answer, timed for a measurement (Hilfsmodell vergleichen, quality.helfer_run): (seconds to the first
    word, seconds to the end, the text without the thinking). Straight, not through vorrang: the model's own pace is
    measured; counted under job (verbrauch.py). Raises httpx.HTTPStatusError on an error status (its text read)."""
    import verbrauch
    t0, first, parts, usage = time.monotonic(), None, [], None
    body = dict(entschaerft(payload), stream=True, stream_options={"include_usage": True})
    async with c.stream("POST", url(art=art), json=body, headers=headers(art=art)) as r:
        if r.status_code >= 400:
            await r.aread()
        r.raise_for_status()
        async for line in r.aiter_lines():
            if not line.startswith("data:") or line[5:].strip() == "[DONE]":
                continue
            try:
                d = json.loads(line[5:])
            except ValueError:
                continue
            usage = d.get("usage") or usage
            piece = str((((d.get("choices") or [{}])[0] or {}).get("delta") or {}).get("content") or "")
            if first is None and piece.strip():
                first = time.monotonic() - t0
            parts.append(piece)
    end = time.monotonic() - t0
    text = no_think("".join(parts))
    verbrauch.llm(job, usage, int(end * 1000), sum(len(str(m.get("content") or "")) for m in payload.get("messages") or []),
                  len(text), who)
    return first, end, text


async def complete(system, user, job, max_tokens, temperature=0.1, timeout=120, who=None, ccfg=None,
                   speech_first=True, thinking=False, messages=None, c=None, model_name=None, **extra):
    """The model's answer to one system prompt and one user text (or the given messages) as plain text without
    the thinking. Raises httpx.HTTPError (also on an error status) and ValueError/KeyError on a broken answer.
    thinking=None leaves the model's own default; model_name: a name already known (the turn's own), else asked;
    extra goes into the payload as it is (e.g. stream=False)."""
    ccfg = load_config("chat") if ccfg is None else ccfg
    msgs = messages if messages is not None else [{"role": "system", "content": system},
                                                   {"role": "user", "content": user}]

    async def ask(cl, art="llm"):
        name = (model_name if art == "llm" else None) or await model(cl, art=art)
        payload = {"model": name, "temperature": temperature,
                   "max_tokens": max_tokens, "messages": msgs}
        if thinking is not None:
            payload["chat_template_kwargs"] = {"enable_thinking": bool(thinking)}
        payload.update(extra)
        r = await post(cl, ccfg, job, payload, who=who, speech_first=speech_first, art=art)
        r.raise_for_status()
        return content(r)

    async def first(cl):
        if helfer_kurz(ccfg, job):   # the helper model first; loading (503), missing or broken: the language model
            import systemone
            try:
                out = await ask(cl, "helfer")
            except httpx.TimeoutException:
                systemone.kurz_note(job, False, "zu langsam")
            except httpx.HTTPStatusError as e:
                systemone.kurz_note(job, False, f"HTTP {e.response.status_code}")
            except httpx.HTTPError:
                systemone.kurz_note(job, False, "nicht erreichbar")
            except (ValueError, KeyError):
                systemone.kurz_note(job, False, "unlesbar")
            else:
                systemone.kurz_note(job, True)
                return out
        return await ask(cl)

    if c is not None:
        return await first(c)
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=5)) as cl:
        return await first(cl)
