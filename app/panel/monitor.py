"""Monitoring: memory and CPU samples of this device, and the health of its stand-in speech services (Notbetrieb)."""
import os
import sys
from collections import deque

import httpx
import psutil

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from common import NOTASR_PORT, NOTTTS_PORT, mem_available_gib  # noqa: E402
history = deque(maxlen=400)  # one sample every 3 s, ~20 min
STAND_IN = {"asr": NOTASR_PORT, "tts": NOTTTS_PORT}   # core.SERVICES: this device's Parakeet and Pi-Stimme


def system_stats():
    """CPU and memory of this device (the models run behind the endpoints of Einstellungen → Endpunkte; their memory
    is the services' own business)."""
    out = {"cpu": psutil.cpu_percent(), "load": os.getloadavg()}
    vm = psutil.virtual_memory()
    return dict(out, mem_total_gib=round(vm.total / 2**30, 1), mem_avail_gib=round(mem_available_gib(), 1),
                mem_used_pct=vm.percent, mem_von="hier")


async def service_health(name, cfg=None):
    """/health of this device's stand-in for asr or tts (None while it does not run: they start only when needed)."""
    port = STAND_IN.get(name)
    if port is None:
        return None
    try:
        async with httpx.AsyncClient(timeout=2, trust_env=False) as c:
            return (await c.get(f"http://127.0.0.1:{port}/health")).json()
    except Exception:
        return None
