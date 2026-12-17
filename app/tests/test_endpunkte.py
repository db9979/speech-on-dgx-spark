"""Einstellungen → Endpunkte (endpunkte.py, endpunkteseite.py, V01.1.540): the models run behind OpenAI-compatible
endpoints in the home network, never on a computer of their own. What must hold:

- an address is an IP of the home network or this computer with a port and nothing else (basis), never a name,
  never the internet, never one of the Spark's own services,
- the key is stored with mode 0600 and never leaves: not on the page, not in the Live view, not in a log line,
- without netguard (or when it refuses) there is no address at all: fail closed (NichtEingerichtet),
- the Ersatz answers only while the main endpoint has been gone for GONE seconds, then the main one again,
- the stage header of a person only goes to this device's own stand-in, never to an endpoint in the network,
- every route needs the admin; saving, deleting and the check ask for the code (admin_code),
- the check asks the endpoint itself with fixed rules and marks exactly this address and model as checked.
No clock: every time is passed in.
"""
import contextlib
import io
import json
import os
import stat
import tempfile
import unittest
import unittest.mock

from tests import helpers   # one copy of the test folder for every module (never `import helpers`: a second copy)

from fastapi.testclient import TestClient  # noqa: E402

import common  # noqa: E402
import core  # noqa: E402
import endpunkte  # noqa: E402
import endpunkteseite  # noqa: E402
import netguard  # noqa: E402
import panel  # noqa: E402

KEY = "sk-geheim-1234567890"


GUT_PORT = helpers._port()
SEEN = []


def gutes_modell():
    """An OpenAI-compatible model that answers in German and calls the tool when asked; it notes the headers."""
    from fastapi import FastAPI, Request as Req
    app = FastAPI()

    @app.get("/v1/models")
    def models():
        return {"data": [{"id": "gut-1"}]}

    @app.post("/v1/chat/completions")
    async def chat(request: Req):
        b = await request.json()
        SEEN.append(dict(request.headers))
        if b.get("tools"):
            return {"choices": [{"message": {"role": "assistant", "content": None, "tool_calls": [
                {"id": "c1", "type": "function", "function": {"name": "get_time", "arguments": "{}"}}]}}],
                "usage": {"completion_tokens": 5}}
        return {"choices": [{"message": {"role": "assistant", "content": "Der Himmel ist blau."}}],
                "usage": {"completion_tokens": 6}}
    return app


def setUpModule():
    helpers.start()   # the fake language model of the tests: it answers in English, so its check fails
    helpers._serve(gutes_modell(), GUT_PORT)
ADMIN = TestClient(panel.app)
ADMIN.post("/api/login", json={"password": "secret-admin"})


class Adresse(unittest.TestCase):
    def test_only_home_network_ips_with_a_port(self):
        self.assertEqual(endpunkte.basis("http://192.168.178.50:8000"), "http://192.168.178.50:8000/v1")
        self.assertEqual(endpunkte.basis("https://10.0.0.7:443/v1/"), "https://10.0.0.7:443/v1")
        self.assertEqual(endpunkte.basis("http://127.0.0.1:31016/v1"), "http://127.0.0.1:31016/v1")
        self.assertEqual(endpunkte.basis("http://[fd00::5]:8080"), "http://[fd00::5]:8080/v1")
        for bad, why in (("http://8.8.8.8:80", "heimnetz"), ("https://api.openai.com:443/v1", "adresse"),
                         ("http://169.254.1.1:80", "heimnetz"), ("http://0.0.0.0:80", "heimnetz"),
                         ("http://192.168.1.5", "adresse"), ("ftp://192.168.1.5:21", "adresse"),
                         ("http://user:pw@192.168.1.5:80", "adresse"), ("http://192.168.1.5:80/v1?x=1", "adresse"),
                         ("http://192.168.1.5:80/v2", "adresse"), ("http://192.168.1.5:80/v1#a", "adresse"),
                         ("", "adresse"), (None, "adresse"), ("http://localhost:80", "adresse")):
            with self.assertRaises(endpunkte.Fehler, msg=bad) as cm:
                endpunkte.basis(bad)
            self.assertEqual(str(cm.exception), why, bad)

    def test_a_broken_entry_in_the_file_is_left_out(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.json")
            with open(path, "w") as f:
                json.dump({"llm": {"url": "http://8.8.8.8:80/v1"}, "asr": {"url": "http://192.168.1.5:80/v1", "key": "a b"},
                           "tts": {"url": "http://192.168.1.5:80/v1", "stimme": "x;rm"},
                           "bild": {"url": "http://192.168.1.6:80/v1", "ersatz": {"url": "http://1.1.1.1:80/v1"}},
                           "fremd": {"url": "http://192.168.1.5:80/v1"}}, f)
            got = endpunkte.stand(path)
            self.assertEqual(sorted(got), ["bild"])
            self.assertNotIn("ersatz", got["bild"])


class Speichern(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "endpunkte.json")

    def test_mode_0600_and_the_key_stays_or_goes(self):
        endpunkte.speichern("llm", "http://192.168.178.50:8000", KEY, modell="qwen3:30b", path=self.path)
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        self.assertEqual(endpunkte.stand(self.path)["llm"]["key"], KEY)
        endpunkte.speichern("llm", "http://192.168.178.50:8000", None, modell="qwen3:30b", path=self.path)
        self.assertEqual(endpunkte.stand(self.path)["llm"]["key"], KEY, "None keeps the stored key")
        endpunkte.speichern("llm", "http://192.168.178.50:8000", "", modell="qwen3:30b", path=self.path)
        self.assertNotIn("key", endpunkte.stand(self.path)["llm"], "an empty key deletes it")

    def test_wrong_values_are_refused(self):
        for kw, why in (({"art": "x"}, "art"), ({"modell": "a b"}, "modell"), ({"stimme": "ryan"}, "stimme"),
                        ({"key": "mit leer"}, "key"), ({"fp": "AB"}, "fp"), ({"url": ""}, "adresse")):
            args = dict(art="llm", url="http://192.168.1.5:80", key=None, path=self.path) | kw
            with self.assertRaises(endpunkte.Fehler, msg=kw) as cm:
                endpunkte.speichern(**args)
            self.assertEqual(str(cm.exception), why, kw)
        with self.assertRaises(endpunkte.Fehler):   # a fingerprint pins only https
            endpunkte.speichern("llm", "http://192.168.1.5:80", fp=":".join(["AB"] * 32), path=self.path)
        with self.assertRaises(endpunkte.Fehler):   # no Ersatz without a main endpoint
            endpunkte.speichern("asr", "http://192.168.1.5:80", ersatz=True, path=self.path)

    def test_the_check_vouches_for_exactly_this_address_and_model(self):
        endpunkte.speichern("llm", "http://192.168.1.5:80", modell="a", path=self.path)
        endpunkte.geprueft("llm", path=self.path)
        self.assertTrue(endpunkte.zeigen(self.path)[0]["haupt"]["geprueft"])
        endpunkte.speichern("llm", "http://192.168.1.5:80", modell="b", path=self.path)
        self.assertFalse(endpunkte.zeigen(self.path)[0]["haupt"]["geprueft"], "another model is not checked")

    def test_the_key_never_shows(self):
        endpunkte.speichern("tts", "http://192.168.1.5:80", KEY, stimmen=["ryan"], path=self.path)
        endpunkte.speichern("tts", "http://192.168.1.6:80", KEY + "x", ersatz=True, path=self.path)
        seen = json.dumps(endpunkte.zeigen(self.path)) + json.dumps(endpunkte.fuer_live(self.path))
        self.assertNotIn(KEY, seen)
        row = next(r for r in endpunkte.zeigen(self.path) if r["art"] == "tts")
        self.assertTrue(row["haupt"]["schluessel"])
        self.assertTrue(row["ersatz"]["schluessel"])

    def test_helfer_and_sehen_take_the_language_models_address(self):
        endpunkte.speichern("llm", "http://192.168.1.5:80", KEY, modell="gross", path=self.path)
        endpunkte.speichern("helfer", "", modell="klein", path=self.path)
        e = endpunkte.eintrag("helfer", self.path)
        self.assertEqual((e["url"], e["modell"], e.get("key")), ("http://192.168.1.5:80/v1", "klein", KEY))
        self.assertEqual(endpunkte.eintrag("sehen", self.path)["url"], "http://192.168.1.5:80/v1")
        self.assertIsNone(endpunkte.eintrag("asr", self.path), "asr and tts never borrow an address")


class Ersatz(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.path = os.path.join(self.dir.name, "endpunkte.json")
        endpunkte.speichern("asr", "http://192.168.1.5:80", path=self.path)
        endpunkte.speichern("asr", "http://192.168.1.6:80", ersatz=True, path=self.path)
        self.haupt, self.ers = "http://192.168.1.5:80/v1", "http://192.168.1.6:80/v1"
        old = dict(endpunkte.STATUS)
        self.addCleanup(lambda: (endpunkte.STATUS.clear(), endpunkte.STATUS.update(old)))
        endpunkte.STATUS.clear()

    def tick(self, t, haupt_ok, ersatz_ok=True):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            endpunkte.tick(now=t, path=self.path, look=lambda x: haupt_ok if x["url"] == self.haupt else ersatz_ok)
        return out.getvalue()

    def test_the_ersatz_answers_only_after_gone_and_gives_back(self):
        self.tick(1000, True)
        self.assertEqual(endpunkte.eintrag("asr", self.path)["url"], self.haupt)
        self.tick(1000 + endpunkte.GONE - 1, False)
        self.assertFalse(endpunkte.weg_url(self.haupt, 1000 + endpunkte.GONE - 1), "a short gap is no outage")
        log = self.tick(1000 + endpunkte.GONE + 1, False)
        self.assertEqual(log, "endpunkt: asr weg\n")
        self.assertTrue(endpunkte.weg_url(self.haupt, 1000 + endpunkte.GONE + 1))
        with unittest.mock.patch("time.monotonic", return_value=1000 + endpunkte.GONE + 1):
            self.assertEqual(endpunkte.eintrag("asr", self.path)["url"], self.ers)
        log = self.tick(1000 + endpunkte.GONE + 5, True)
        self.assertEqual(log, "endpunkt: asr wieder\n")
        with unittest.mock.patch("time.monotonic", return_value=1000 + endpunkte.GONE + 5):
            self.assertEqual(endpunkte.eintrag("asr", self.path)["url"], self.haupt)

    def test_a_good_last_look_is_never_gone_when_the_looks_stop(self):
        """The looks stop (a panel ends, a slow round): the last good look stays good, no Notbetrieb by itself
        (V01.1.541, GitHub red: every chat answer was „Der Spark macht gerade Pause.“ for a minute after a test panel)."""
        self.tick(1000, True)
        for t in (1000 + endpunkte.GONE + 1, 1000 + 2 * endpunkte.GONE, 1000 + 4 * endpunkte.LOOK_S + endpunkte.GONE - 1):
            self.assertFalse(endpunkte.weg_url(self.haupt, t), t)

    def test_an_ersatz_that_is_gone_too_does_not_take_over(self):
        self.tick(1000, False, False)
        self.tick(1000 + endpunkte.GONE + 1, False, False)
        with unittest.mock.patch("time.monotonic", return_value=1000 + endpunkte.GONE + 1):
            self.assertEqual(endpunkte.eintrag("asr", self.path)["url"], self.haupt)


class Sperre(unittest.TestCase):
    def test_without_netguard_there_is_no_address(self):
        e = {"url": "http://192.168.1.5:80/v1"}
        old = endpunkte.PRUEFEN
        self.addCleanup(setattr, endpunkte, "PRUEFEN", old)
        endpunkte.PRUEFEN = None
        with self.assertRaises(endpunkte.NichtEingerichtet):
            endpunkte.url("llm", "/chat/completions", e=e)
        endpunkte.PRUEFEN = lambda ip, port, level: "blocked"
        with self.assertRaises(endpunkte.NichtEingerichtet):
            endpunkte.url("llm", "/chat/completions", e=e)
        endpunkte.PRUEFEN = lambda ip, port, level: None
        self.assertEqual(endpunkte.url("llm", "/v1/chat/completions", e=e), "http://192.168.1.5:80/v1/chat/completions")
        self.assertIs(old, netguard.allowed, "netguard hands its rule to endpunkte (the hook, no import upwards)")

    def test_the_stage_header_only_goes_to_the_own_stand_in(self):
        old_hook, old_umweg = endpunkte.STUFE_KOPF, common.TTS_UMWEG
        self.addCleanup(setattr, endpunkte, "STUFE_KOPF", old_hook)
        self.addCleanup(setattr, common, "TTS_UMWEG", old_umweg)
        endpunkte.STUFE_KOPF = lambda lv: {"x-spark-stufe": lv}
        common.TTS_UMWEG = lambda: False
        self.assertNotIn("x-spark-stufe", endpunkte.kopf("tts", "2"))
        common.TTS_UMWEG = lambda: True
        self.assertEqual(endpunkte.kopf("tts", "2"), {"x-spark-stufe": "2"}, "the stand-in gets no key, only the stage")

    def test_pinned_certificates_only_for_https_with_a_fingerprint(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.json")
            endpunkte.speichern("llm", "http://192.168.1.5:80", path=path)
            self.assertIsNone(endpunkte.mounts(path=path))
            endpunkte.speichern("asr", "https://192.168.1.7:8443", fp=":".join(["AB"] * 32), path=path)
            self.assertEqual(list(endpunkte.mounts(path=path)), ["https://192.168.1.7:8443"])
        self.assertIs(common.MOUNTS_HOOK, endpunkte.mounts)


class Seite(unittest.TestCase):
    def setUp(self):
        path = endpunkte.DATEI
        with open(path) as f:
            old = json.load(f)
        self.addCleanup(helpers.write_endpunkte, old)

    def test_admin_only_and_the_code_for_changes(self):
        anon = TestClient(panel.app)
        for m, p in (("get", "/api/admin/endpunkte"), ("put", "/api/admin/endpunkte"),
                     ("delete", "/api/admin/endpunkte/llm"), ("post", "/api/admin/endpunkte/pruefen"),
                     ("post", "/api/admin/endpunkte/modelle"), ("post", "/api/admin/endpunkte/zertifikat")):
            self.assertIn(getattr(anon, m)(p).status_code, (401, 403), p)
        need = {r.path + " " + ",".join(sorted(r.methods)) for r in endpunkteseite.router.routes
                if r.path.startswith("/api/admin/endpunkte")
                and core.admin_code in [d.call for d in r.dependant.dependencies]}
        self.assertEqual(need, {"/api/admin/endpunkte PUT", "/api/admin/endpunkte/{art} DELETE",
                                "/api/admin/endpunkte/pruefen POST"})

    def test_save_refuses_the_internet_and_own_services_and_never_shows_the_key(self):
        for url in ("http://8.8.8.8:80", f"http://127.0.0.1:{core.load_config()['panel']['port']}"):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                r = ADMIN.put("/api/admin/endpunkte", json={"art": "bild", "url": url})
            self.assertEqual(r.status_code, 400, url)
            self.assertRegex(out.getvalue(), r"^endpunkt: bild speichern abgelehnt (heimnetz|port|netz)\n")
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r = ADMIN.put("/api/admin/endpunkte", json={"art": "bild", "url": "http://192.168.178.60:7860", "key": KEY})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertNotIn(KEY, r.text + out.getvalue() + ADMIN.get("/api/admin/endpunkte").text)
        self.assertEqual(out.getvalue().splitlines()[0], "endpunkt: bild gespeichert")
        with open(endpunkte.DATEI) as f:
            self.assertEqual(json.load(f)["bild"]["key"], KEY)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(ADMIN.delete("/api/admin/endpunkte/bild").status_code, 200)
        self.assertEqual(out.getvalue().splitlines()[0], "endpunkt: bild geloescht")
        self.assertNotIn("bild", endpunkte.stand())

    def test_the_check_asks_the_endpoint_itself(self):
        """A model that answers in German and calls the tool passes and is marked; the stage header and the key of
        the panel never reach it. The tests' own fake model answers otherwise: refused with a fixed word, unmarked."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r = ADMIN.post("/api/admin/endpunkte/pruefen", json={"art": "llm"})
        self.assertEqual(r.status_code, 400)
        self.assertEqual(r.json()["detail"], "Keine passende deutsche Antwort.")
        self.assertEqual(out.getvalue(), "endpunkt: llm pruefung satz\n")
        self.assertFalse(next(x for x in endpunkte.zeigen() if x["art"] == "llm")["haupt"]["geprueft"])
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ADMIN.put("/api/admin/endpunkte", json={"art": "llm", "url": f"http://127.0.0.1:{GUT_PORT}",
                                                                       "key": KEY}).status_code, 200)
        SEEN.clear()
        with contextlib.redirect_stdout(io.StringIO()) as out:
            r = ADMIN.post("/api/admin/endpunkte/pruefen", json={"art": "llm"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertRegex(out.getvalue(), r"^endpunkt: llm geprueft \d+ ms\n")
        row = next(x for x in r.json()["arten"] if x["art"] == "llm")
        self.assertTrue(row["haupt"]["geprueft"])
        self.assertIn("ms", r.json()["zahlen"])
        self.assertEqual(len(SEEN), 2, "one answer, one tool call")
        for h in SEEN:
            self.assertEqual(h.get("authorization"), "Bearer " + KEY)
            self.assertNotIn(common.STAGE_HEADER.lower(), h)
            self.assertNotIn(common.STAGE_KEY_HEADER.lower(), h)

    def test_the_check_of_an_unknown_kind_is_refused(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(ADMIN.post("/api/admin/endpunkte/pruefen", json={"art": "bild"}).status_code, 400)
            self.assertEqual(ADMIN.post("/api/admin/endpunkte/pruefen", json={"art": "wetter"}).status_code, 400)


if __name__ == "__main__":
    unittest.main()
