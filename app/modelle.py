"""The small models this computer runs itself on its CPU (everything big comes from the Endpunkte, endpunkte.py): the
meaning search (docembed.py), Treffer nachsortieren (nachsortieren.py, two sizes) and Parakeet for the Notbetrieb
(parakeet.py, asr_proxy.py). One line each, read only here; every one on a pinned commit (Dominik 2026-10-18, Abgleich
sichere KI-Architektur Punkt 2), whose files the loaders check (embed_worker.py, parakeet.py).
"""
import re

ID = re.compile(r"^[a-z0-9][a-z0-9.-]{1,47}$")

KATALOG = {
    "parakeet-primeline": {"id": "parakeet-primeline", "art": "asr", "repo": "flozen1981/parakeet-primeline-onnx",
                           "revision": "d548e25b9bfe559aa274f361892dc4ed5d64743a", "lizenz": "CC-BY-4.0",
                           "name": {"de": "Parakeet (primeline, CPU)", "en": "Parakeet (primeline, CPU)"},
                           "platte_gb": 0.7, "need_gib": 1.5},
    "e5-small": {"id": "e5-small", "art": "klein", "rolle": "suche", "repo": "Xenova/multilingual-e5-small",
                 "revision": "761b726dd34fb83930e26aab4e9ac3899aa1fa78", "lizenz": "MIT",
                 "name": {"de": "multilingual-e5-small (Bedeutungssuche)", "en": "multilingual-e5-small (meaning search)"},
                 "platte_gb": 0.12, "need_gib": 0.3},
    "rerank-klein": {"id": "rerank-klein", "art": "klein", "rolle": "nachsortieren", "variante": "klein",
                     "repo": "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
                     "revision": "1427fd652930e4ba29e8149678df786c240d8825", "lizenz": "Apache-2.0",
                     "name": {"de": "mMiniLM (Nachsortieren, klein)", "en": "mMiniLM (re-ranking, small)"},
                     "platte_gb": 0.12, "need_gib": 4.0},
    "rerank-gross": {"id": "rerank-gross", "art": "klein", "rolle": "nachsortieren", "variante": "gross",
                     "repo": "onnx-community/bge-reranker-v2-m3-ONNX",
                     "revision": "6f5ff65298512715a1e669753bc754d2bc8f367b", "lizenz": "Apache-2.0",
                     "name": {"de": "bge-reranker-v2-m3 (Nachsortieren, groß)", "en": "bge-reranker-v2-m3 (re-ranking, large)"},
                     "platte_gb": 0.57, "need_gib": 6.0},
}

class Fehler(ValueError):
    """A fixed word."""


def eintrag(mid):
    if mid not in KATALOG:
        raise Fehler("unbekannt")
    return KATALOG[mid]


def zur_variante(art, v):
    """The entry of a small model's size (field "variante")."""
    return next((m for m in KATALOG.values() if m["art"] == art and v and m.get("variante") == v), None)
