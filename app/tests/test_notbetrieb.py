"""Notbetrieb mit Parakeet (plan Raspberry-Pi split B5c, endpoints since V01.1.540): with the Spracherkennung endpoint
gone or not set, this device's own Parakeet hears only when the admin switched chat.notbetrieb_asr on; a few fixed commands work
by fixed rules without a model (Home Assistant through the panel's path, the time, the own reminders), everything else
keeps the fixed sentence; speakers hear the answers from files made before, never a name or a text of a profile.
No real models; the time is always given, never read from the clock."""
import asyncio
import datetime
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

import httpx

from tests import helpers

helpers.start()
import chat  # noqa: E402
import common  # noqa: E402
import endpunkte  # noqa: E402
import notbetrieb  # noqa: E402

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ZONE = datetime.timezone(datetime.timedelta(hours=2))


def run(coro):
    with redirect_stdout(io.StringIO()) as out:
        got = asyncio.run(coro)
    return got, out.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self.old = common.load_config()
        self.addCleanup(helpers.write_config, self.old)
        c = json.loads(json.dumps(self.old))
        c["chat"]["notbetrieb_asr"] = True
        helpers.write_config(c)
        self.cfg = c
        helpers.write_endpunkte(dict(helpers.ENDPUNKTE, asr={"url": "http://192.168.178.171:8000/v1"},
                                     tts={"url": "http://192.168.178.171:8001/v1"}))
        self.addCleanup(helpers.write_endpunkte)
        p = mock.patch.object(endpunkte, "weg_url", return_value=True)   # every endpoint gone
        p.start()
        self.addCleanup(p.stop)

    def turn(self, text, **kw):
        t = types.SimpleNamespace(who={"id": "u1", "name": "Dominik"}, messages=[{"role": "user", "content": text}],
                                  body={}, ha=None, ha_direct=None, src="browser", direct=None)
        for k, v in kw.items():
            setattr(t, k, v)
        return t


class Hoeren(Base):
    def test_off_by_default_means_the_fixed_sentence_only(self):
        self.cfg["chat"]["notbetrieb_asr"] = False
        helpers.write_config(self.cfg)
        self.assertFalse(notbetrieb.hoert())
        self.assertEqual(endpunkte.url("asr", "/x"), "http://192.168.178.171:8000/v1/x")

    def test_switched_on_the_recordings_go_to_this_computer(self):
        self.assertTrue(notbetrieb.hoert())
        self.assertEqual(endpunkte.url("asr", "/v1/audio/transcriptions"),
                         f"http://127.0.0.1:{common.NOTASR_PORT}/v1/audio/transcriptions")
        self.assertEqual(endpunkte.kopf("asr", "hinten").keys() - {"Authorization"}, {common.STAGE_HEADER, common.STAGE_KEY_HEADER},
                         "the stage goes along only to this device's stand-in")
        self.assertEqual(endpunkte.url("tts", "/x"), "http://192.168.178.171:8001/v1/x", "only the recognizer moves")

    def test_with_the_endpoint_there_nothing_changes(self):
        with mock.patch.object(endpunkte, "weg_url", return_value=False):
            self.assertFalse(notbetrieb.hoert())
            self.assertEqual(endpunkte.url("asr", "/x"), "http://192.168.178.171:8000/v1/x")
            self.assertEqual(endpunkte.kopf("asr", "hinten"), {}, "an endpoint in the network never gets the stage")

    def test_without_an_endpoint_the_switch_hears(self):
        helpers.write_endpunkte({"llm": helpers.ENDPUNKTE["llm"]})
        with mock.patch.object(endpunkte, "weg_url", return_value=False):
            self.assertTrue(notbetrieb.hoert())
            self.assertTrue(endpunkte.url("asr", "/x").startswith(f"http://127.0.0.1:{common.NOTASR_PORT}/"))
        self.assertIsNotNone(notbetrieb.for_live())


class Befehle(Base):
    def test_the_time_without_a_model(self):
        now = datetime.datetime(2026, 10, 15, 14, 20, tzinfo=ZONE)
        got, log = run(notbetrieb.antwort(self.turn("Wie spät ist es?"), False, now))
        self.assertEqual(got, "Es ist 14 Uhr 20.")
        self.assertIn("notbetrieb: uhrzeit", log)
        got, _ = run(notbetrieb.antwort(self.turn("What time is it?"), True, now.replace(minute=5)))
        self.assertEqual(got, "It is 14:05.")
        self.assertEqual(notbetrieb.uhrzeit(now.replace(minute=0))[1], ["es_ist", "h14"])

    def test_anything_else_keeps_the_fixed_sentence(self):
        got, log = run(notbetrieb.antwort(self.turn("Erzähl mir einen Witz über Pinguine"), False))
        self.assertIsNone(got)
        self.assertIn("notbetrieb: fester satz", log)

    def test_switching_through_the_panels_own_path(self):
        async def ok(*a):
            return True, "turned on light.wohnzimmer", ["Licht Wohnzimmer"], "home_assistant (Panel)", "", None
        with mock.patch.object(chat, "_ha_panel", ok):
            got, log = run(notbetrieb.antwort(self.turn("Mach das Licht an", ha={"url": "x"}, ha_direct="Mach das Licht an"), False))
        self.assertEqual(got, "Erledigt.", "a fixed sentence, never Home Assistant's text")
        self.assertIn("notbetrieb: befehl ok", log)
        self.assertNotIn("Wohnzimmer", log)

        async def gone(*a):
            raise httpx.ConnectError("x")
        with mock.patch.object(chat, "_ha_panel", gone):
            got, _ = run(notbetrieb.antwort(self.turn("Licht aus", ha={"url": "x"}, ha_direct="Licht aus"), True))
        self.assertEqual(got, notbetrieb.SAETZE["ha_weg"][1])

    def test_the_own_reminders_count_to_hear_list_as_text(self):
        items = [{"due": 1792000000000, "text": "Müll rausbringen"}, {"due": 1792003600000, "text": "Arzt anrufen"}]
        with mock.patch("profiles.reminders", return_value=items):
            got, log = run(notbetrieb.antwort(self.turn("Welche Erinnerungen habe ich?", direct="reminder_list"), False))
        self.assertTrue(got.startswith("Du hast 2 Erinnerungen.\n"))
        self.assertIn("Müll rausbringen", got)
        self.assertIn("notbetrieb: erinnerungen 2", log)
        self.assertNotIn("Müll", log, "the log holds numbers, never a text")
        text, blocks = notbetrieb.erinnerungen([], ZONE)
        self.assertEqual((text, blocks), (notbetrieb.SAETZE["keine"][0], ["keine"]))
        self.assertEqual(notbetrieb.erinnerungen(items * 6, ZONE)[1], ["viele"])


class Lautsprecher(Base):
    def setUp(self):
        super().setUp()
        self.dir = tempfile.mkdtemp(dir=helpers.TMP)
        self.addCleanup(shutil.rmtree, self.dir, True)
        p = mock.patch.object(notbetrieb, "CLIPS", self.dir)
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(endpunkte, "weg_url", return_value=False)   # the speech output answers
        p.start()
        self.addCleanup(p.stop)
        notbetrieb._clip_try["t"] = 0.0

    def test_nothing_is_made_while_the_speech_output_is_gone(self):
        async def speak(text):
            raise AssertionError("asked")
            yield b""
        with mock.patch.object(endpunkte, "weg_url", return_value=True):
            self.assertFalse(run(notbetrieb.make_clips(1000.0, speak))[0])
        helpers.write_endpunkte(dict(helpers.ENDPUNKTE, tts={"url": ""}))
        self.assertFalse(run(notbetrieb.make_clips(1000.0, speak))[0])
        self.assertEqual(os.listdir(self.dir), [])

    def test_files_are_made_a_few_at_a_time_and_build_the_answer(self):
        said = []

        async def speak(text):
            said.append(text)
            yield b"\x01\x00" * notbetrieb.RATE
        rounds = 0
        while run(notbetrieb.make_clips(1000.0, speak))[0]:
            rounds += 1
        have, need = notbetrieb.files_ready()
        self.assertEqual(have, need)
        self.assertGreater(rounds, 1, "never all files in one round of the loop")
        self.assertFalse([t for t in said if "Dominik" in t], "no name of a profile in a file")
        text = notbetrieb.merken(*notbetrieb.uhrzeit(datetime.datetime(2026, 1, 1, 7, 3, tzinfo=ZONE)))
        pcm = notbetrieb.ton(text)
        self.assertGreater(len(pcm), 3 * notbetrieb.RATE * 2)
        self.assertIsNone(notbetrieb.ton("Ein Satz, den der Notbetrieb nie sagt."))

    def test_a_missing_block_gives_no_half_sentence(self):
        text = notbetrieb.merken(*notbetrieb.satz("erledigt"))
        self.assertIsNone(notbetrieb.ton(text))

    def test_a_failed_speech_output_waits(self):
        async def broken(text):
            raise httpx.ConnectError("x")
            yield b""
        got, log = run(notbetrieb.make_clips(1000.0, broken))
        self.assertFalse(got)
        self.assertIn("notbetrieb: satzdateien fehlgeschlagen ConnectError 0", log)
        self.assertFalse(run(notbetrieb.make_clips(1000.0 + 60, broken))[0])
        self.assertEqual(os.listdir(self.dir), [])

    def test_nothing_is_made_with_the_switch_off(self):
        self.cfg["chat"]["notbetrieb_asr"] = False
        helpers.write_config(self.cfg)

        async def speak(text):
            yield b"\x01\x00" * notbetrieb.RATE
        self.assertFalse(run(notbetrieb.make_clips(1000.0, speak))[0])


class Dienst(unittest.TestCase):
    def test_the_front_end_in_notbetrieb(self):
        """asr_proxy.py: Parakeet, only 127.0.0.1 on NOTASR_PORT, not loaded at the start, only this machine may call."""
        code = ("import asr_proxy as a, common, inspect; print(a.local.status, 'NOTASR_PORT' in inspect.getsource(a),"
                " a.parakeet.NAME != '')")
        r = subprocess.run([sys.executable, "-c", code], cwd=APP, capture_output=True, text=True, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(r.stdout.split(), ["loading", "True", "True"])
        sys.path.insert(0, APP)
        import asr_proxy
        from fastapi.testclient import TestClient
        self.assertEqual(TestClient(asr_proxy.app, client=("192.168.178.20", 5000)).get("/v1/models").status_code, 401)
        self.assertEqual(TestClient(asr_proxy.app, client=("127.0.0.1", 5000)).get("/v1/models").status_code, 200)

    def test_unload_gives_the_memory_back(self):
        sys.path.insert(0, APP)
        import parakeet
        rec = parakeet.Recognizer()
        rec.rec, rec.status = object(), "ready"
        with redirect_stdout(io.StringIO()):
            rec.unload()
        self.assertEqual((rec.rec, rec.status), (None, "idle"))


if __name__ == "__main__":
    unittest.main()
