"""Echtzeit-Antworten deutlich schneller (plan echtzeit-schneller):

1 Tempo-Test (tempotest.py): fixed reading questions the real way with the admin's own login, once without and once
  with „Schneller Antwortbeginn“; only the cookie of the admin's request goes along; the answers never count in the
  waiting times of Zustand → Prüfen (latency.py), whose answers now also keep the Panel-Vorbereitung ("p").
2 „Schneller Antwortbeginn“ is part of the Grundausstattung and shipped on.
No model, no clock.
"""
import asyncio
import json
import os
import unittest
from unittest import mock

from tests import helpers

helpers.start()
import panel  # noqa: E402
import features  # noqa: E402
import latency  # noqa: E402
import tempotest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

ADMIN = TestClient(panel.app)
ADMIN.post("/api/login", json={"password": "secret-admin"})
APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def profile(name):
    r = ADMIN.post("/api/admin/profiles", json={"name": name, "pin": "1234"})
    assert r.status_code in (200, 409), r.text
    c = TestClient(panel.app)
    assert c.post("/api/profile/login", json={"name": name, "pin": "1234"}).status_code == 200
    return c


def system_of(call):
    return next((m["content"] for m in call["messages"] if m["role"] == "system"), "")


class Verdict(unittest.TestCase):
    def test_faster_with_cache_says_switch_on(self):
        v = tempotest.verdict({"ohne": {"a": 2.4}, "mit": {"a": 1.1}})
        self.assertEqual(v["level"], "ok")
        self.assertTrue(v["on"])
        self.assertIn("Einstellungen → Sprachmodell → Schneller Antwortbeginn", v["de"])

    def test_slower_and_same_and_empty(self):
        self.assertEqual(tempotest.verdict({"ohne": {"a": 1.0}, "mit": {"a": 1.6}})["level"], "bad")
        self.assertEqual(tempotest.verdict({"ohne": {"a": 1.0}, "mit": {"a": 1.1}})["level"], "")
        self.assertEqual(tempotest.verdict({"ohne": {"a": None}, "mit": {"a": 1.1}})["level"], "")

    def test_summary_is_the_median_of_each_pass(self):
        rows = [{"ohne": {"a": 1.0, "p": 0.2}, "mit": {"a": 0.5}}, {"ohne": {"a": 3.0}, "mit": {"fehler": "zeit"}},
                {"ohne": {"a": 2.0}, "mit": {"a": 0.7}}]
        s = tempotest.summary(rows)
        self.assertEqual(s["ohne"]["a"], 2.0)
        self.assertEqual(s["ohne"]["p"], 0.2)
        self.assertEqual(s["mit"]["a"], 0.6)
        self.assertIsNone(s["mit"]["h"])

    def test_only_reading_sentences(self):
        """Nothing in the test may switch, send, save or set anything: no word of an action in its sentences."""
        for _, q in tempotest.SAETZE:
            self.assertNotRegex(q.lower(), r"\b(schalt|mach|stell|setz|send|schick|merk|lösch|erinner|trag|kauf)")


class Scope(unittest.TestCase):
    def test_only_the_login_goes_along(self):
        out = {}
        sc = tempotest._scope([(b"cookie", b"a=1"), (b"user-agent", b"x"), (b"x-forwarded-for", b"1.2.3.4"),
                               (b"authorization", b"Basic eA==")], ("10.0.0.2", 5), True, out)
        self.assertEqual(sc["headers"], [(b"cookie", b"a=1"), (b"user-agent", b"x")])
        self.assertEqual(sc["tempo"], {"cache": True, "out": out})

    def test_a_request_cannot_set_the_mark(self):
        """The mark lives in the scope the panel builds; a body field of that name is ignored."""
        helpers.keep_chat(self, "prompt_cache")
        helpers.set_config(prompt_cache=False)
        p = profile("Tempo2")
        helpers.LLM_CALLS.clear()
        p.post("/api/chat", json={"messages": [{"role": "user", "content": "Erzähl mir einen Witz"}],
                                  "tempo": {"cache": True}})
        call = next(c for c in helpers.LLM_CALLS if c.get("stream"))
        # off stays off: the clock is still in the system prompt
        self.assertRegex(system_of(call), r"\d{1,2}:\d{2}")


class RealWay(unittest.TestCase):
    def setUp(self):
        helpers.keep_chat(self, "prompt_cache")
        helpers.set_config(prompt_cache=False)
        self.p = profile("Tempo1")
        self.headers = [(b"cookie", "; ".join(f"{k}={v}" for k, v in self.p.cookies.items()).encode())]
        helpers.LLM_CALLS.clear()

    def test_both_passes_and_nothing_in_the_waiting_times(self):
        added = []
        with mock.patch.object(tempotest, "SAETZE", (("plaudern", "Erzähl mir einen Witz"),)), \
                mock.patch.object(latency, "add", lambda *a, **k: added.append(a)):
            asyncio.run(tempotest.run(self.headers, ("127.0.0.1", 0)))
        calls = [c for c in helpers.LLM_CALLS if c.get("stream")]
        self.assertGreaterEqual(len(calls), 2)
        off, on = system_of(calls[0]), system_of(calls[-1])
        self.assertNotEqual(off, on)                       # with the cache the clock went with the question
        self.assertFalse(added)                            # never in Zustand → Prüfen's waiting times
        res = tempotest.last()
        row = res["rows"][0]
        for p in tempotest.PASSES:
            self.assertIn("a", row[p], row)
            self.assertIn("p", row[p])
        self.assertNotIn("Witz", json.dumps(res["summary"]))
        self.assertFalse(tempotest.running())
        with open(os.environ["SPEECH_SPARK_CONFIG"]) as f:   # the saved setting stays as it was
            self.assertFalse(json.load(f)["chat"]["prompt_cache"])

    def test_endpoint_is_admin_only(self):
        self.assertIn(self.p.post("/api/tempo", json={}).status_code, (401, 403))
        self.assertIn(self.p.get("/api/tempo").status_code, (401, 403))
        r = ADMIN.get("/api/tempo")
        self.assertEqual(r.status_code, 200)
        self.assertIn("running", r.json())

    def test_prep_seconds_are_kept(self):
        self.assertTrue(latency.MEASURE["p"](0.4))
        self.assertFalse(latency.MEASURE["p"]("x"))


class Grundausstattung(unittest.TestCase):
    def test_prompt_cache_shipped_on(self):
        with open(os.path.join(APP, "config.default.json")) as f:
            self.assertIs(json.load(f)["chat"]["prompt_cache"], True)
        self.assertIn("chat.prompt_cache", features.GRUNDAUSSTATTUNG)


if __name__ == "__main__":
    unittest.main()
