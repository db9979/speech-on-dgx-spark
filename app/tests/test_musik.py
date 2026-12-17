"""Musik machen, stages M0 and M1 (musik.py; plan plaene/musik.md, Dominik
2026-10-16 „1a 2a 3a 4a 5a“): off without a Musik-Endpunkt (Einstellungen → Endpunkte, own protocol, pick 4b of
2026-12-17); only the admin measures, never a profile or a guest; the measurement uses fixed songs only and keeps
numbers, never a caption or lyrics in the journal; only an MP3 with our ID3 tag is kept. M1 (Dominik 2026-10-16 „2a 3a“, „größeres Modell auswählen“): an own
admin switch, off by default; guests and blocked profiles never make music; fixed rules refuse (word list, artists,
secrets; names are fine); instrumental and 2 minutes unless asked; the picked model goes with every song; the
journal never names a wish or lyrics. The music service is faked (no GPU); nothing depends on the time."""
import asyncio
import base64
import contextlib
import io
import json
import os
import time
import unittest

from unittest import mock

from tests import helpers

helpers.start()
import panel  # noqa: E402,F401
import admin as admin_mod  # noqa: E402
import features  # noqa: E402
import intent  # noqa: E402
import musik  # noqa: E402
import notaus  # noqa: E402
import profiles  # noqa: E402
import wartung  # noqa: E402
from fastapi import HTTPException  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import endpunkte  # noqa: E402

HOME = ("192.168.178.20", 50000)
FRAME = b"\xff\xfb\x90\x64" + b"\x00" * 400        # an MPEG-1 Layer III frame header and some bytes


def client():
    return TestClient(panel.app, client=HOME)


def admin():
    c = client()
    assert c.post("/api/login", json={"password": "secret-admin"}).status_code == 200
    return c


def music(**kw):
    """enabled: a Musik-Endpunkt set or gone; model: the endpoint's model (the variant); the other keys are the
    panel's music settings."""
    on = kw.pop("enabled", None)
    if "model" in kw:
        model = kw.pop("model")
        if endpunkte.eingerichtet("musik") and on is not False:
            endpunkte.speichern("musik", "http://192.168.178.50:31004", modell=model)
    if on is True:
        endpunkte.speichern("musik", "http://192.168.178.50:31004")
    elif on is False:
        with contextlib.suppress(endpunkte.Fehler):
            endpunkte.loeschen("musik")
    if kw:
        with open(os.environ["SPEECH_SPARK_CONFIG"]) as f:
            c = json.load(f)
        c.setdefault("music", {}).update(kw)
        helpers.write_config(c)


def finish(raw, title):
    """What the music service sends back: the engine's MP3 behind its own ID3 tag (title only, here)."""
    t = b"\x01" + title.encode("utf-16")
    frame = b"TIT2" + len(t).to_bytes(4, "big") + b"\0\0" + t
    n = len(frame)
    size = bytes([(n >> 21) & 0x7F, (n >> 14) & 0x7F, (n >> 7) & 0x7F, n & 0x7F])
    return b"ID3\x03\x00\x00" + size + frame + raw


def wait_done():
    for _ in range(200):
        if not musik._run["run"]:
            return
        asyncio.run(asyncio.sleep(0.01))


class Admin(unittest.TestCase):
    def tearDown(self):
        music(enabled=False, model="")
        wait_done()

    def test_only_the_admin_measures(self):
        self.assertEqual(client().post("/api/admin/musik-test").status_code, 401)
        self.assertEqual(client().get("/api/admin/musik-test").status_code, 401)
        self.assertEqual(client().get("/api/admin/musik-test/2b/1.mp3").status_code, 401)

    def test_not_installed_says_so(self):
        music(enabled=False)
        a = admin()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            r = a.post("/api/admin/musik-test")
            wait_done()
        self.assertEqual(r.status_code, 200)
        self.assertEqual(a.get("/api/admin/musik-test").json()["health"]["status"], "off_install")
        last = a.get("/api/admin/musik-test").json()["last"]
        self.assertEqual([t["why"] for run in last["runs"] for t in run["tests"]], ["missing", "missing"])
        self.assertFalse(last["ok"])
        for line in out.getvalue().splitlines():
            self.assertTrue(line.startswith("musik: "), line)

    def test_fixed_songs_numbers_and_files_for_every_installed_model(self):
        """Dominik 2026-10-16 („das größere Modell auch testen“): Musik testen measures each installed model with the
        same two fixed songs; the engine ends before each model, so its first song counts the loading too."""
        music(enabled=True)
        sent, stops = [], []

        async def fake(path, body=None, timeout=0):
            if path == "/health":
                return 200, {"service": "musik", "status": "ready", "installed": ["2b", "xl"], "variant": "2b"}
            if path == "/v1/musik/stop":
                stops.append(len(sent))
                return 200, {"ok": True}
            sent.append(body)
            mp3 = finish(FRAME, body["title"])
            return 200, {"mp3": base64.b64encode(mp3).decode(), "seconds": 12.5, "lm_s": 3.0, "synth_s": 9.5,
                         "peak_gib": 8.1, "length_s": body["seconds"], "variant": body["variant"]}

        a = admin()
        out = io.StringIO()
        with mock.patch.object(musik, "call", fake), contextlib.redirect_stdout(out):
            self.assertEqual(a.post("/api/admin/musik-test").status_code, 200)
            wait_done()
            d = a.get("/api/admin/musik-test").json()
        self.assertTrue(d["last"]["ok"], d)
        self.assertEqual([run["variant"] for run in d["last"]["runs"]], ["2b", "xl"])
        self.assertEqual([t["peak_gib"] for run in d["last"]["runs"] for t in run["tests"]], [8.1] * 4)
        self.assertEqual(stops, [0, 2])
        self.assertEqual([b["variant"] for b in sent], ["2b", "2b", "xl", "xl"])
        # the songs come from the fixed list only: nothing from a person or a model
        self.assertEqual([(b["caption"], b["lyrics"]) for b in sent], [(t["caption"], t["lyrics"]) for t in musik.TESTS] * 2)
        for v in ("2b", "xl"):
            r = a.get(f"/api/admin/musik-test/{v}/2.mp3")
            self.assertEqual((r.status_code, r.headers["content-type"]), (200, "audio/mpeg"))
            self.assertTrue(r.content.startswith(b"ID3"))
        self.assertEqual(a.get("/api/admin/musik-test/2b/3.mp3").status_code, 404)
        self.assertEqual(a.get("/api/admin/musik-test/gross/1.mp3").status_code, 404)
        # the journal names numbers and the model, never a caption or the lyrics
        log = out.getvalue()
        self.assertIn("musik: test xl 2 ok", log)
        for t in musik.TESTS:
            self.assertNotIn(t["caption"], log)
            self.assertNotIn("Morgen", log)
        live = musik.for_live()                    # Live: numbers only
        self.assertEqual((live["installed"], live["test_run"], live["test_ok"], live["test_total"]), (True, False, 4, 4))
        self.assertTrue(all(isinstance(x, (bool, int)) for x in live.values()), live)

    def test_a_maintenance_pause_waits(self):
        music(enabled=True)
        a = admin()
        asked = []

        async def fake(path, body=None, timeout=0):
            asked.append(path)
            return 200, {"service": "musik", "status": "ready", "installed": ["2b"]}

        with mock.patch.object(wartung, "paused", lambda part: part == "musik"), \
                mock.patch.object(musik, "call", fake), contextlib.redirect_stdout(io.StringIO()):
            a.post("/api/admin/musik-test")
            wait_done()
        self.assertEqual([t["why"] for run in musik.last_test()["runs"] for t in run["tests"]], ["pause", "pause"])
        self.assertNotIn("/v1/musik", asked, "no song during a Wartungspause")

    def test_limits_are_checked(self):
        a = admin()
        cfg = a.get("/api/config").json()
        for k, bad in (("day_limit", 0), ("day_limit", 101), ("store_mb", 10), ("max_s", 5), ("max_s", 3600),
                       ("day_limit", True)):
            new = json.loads(json.dumps(cfg))
            new["music"][k] = bad
            with self.assertRaises(HTTPException, msg=f"{k}={bad}"):
                admin_mod.validate(new)
        new = json.loads(json.dumps(cfg))
        new["music"].update(day_limit=3, store_mb=100, max_s=60)
        admin_mod.validate(new)
        self.assertEqual(new["music"]["max_s"], 60)

    def test_the_variant_is_the_endpoint_s_model(self):
        import endpunkte
        self.addCleanup(endpunkte._schreiben, endpunkte._roh())
        endpunkte.speichern("musik", "http://192.168.178.50:31004", modell="xl")
        self.assertEqual(musik.model(), "xl")
        endpunkte.speichern("musik", "http://192.168.178.50:31004", modell="ace-step-gross")
        self.assertEqual(musik.model(), "", "a name that is no variant: the service's own default")


# ---------------------------------------------------------------- stage M1: Musik machen (Dominik 2026-10-16 „2a 3a“)
musik.BACKGROUND = False      # the tests run the job themselves


def block(uid, yes=True):
    with open(os.environ["SPEECH_SPARK_CONFIG"]) as f:
        deny = dict(json.load(f)["chat"].get("deny") or {})
    deny["musik"] = [u for u in deny.get("musik", []) if u != uid] + ([uid] if yes else [])
    helpers.set_config(deny=deny)


def profile(name, pin="1234"):
    a = admin()
    r = a.post("/api/admin/profiles", json={"name": name, "pin": pin})
    assert r.status_code in (200, 409), r.text
    c = client()
    assert c.post("/api/profile/login", json={"name": name, "pin": pin}).status_code == 200
    prof = next(u for u in profiles._load()["users"] if u["name"] == name)
    block(prof["id"], False)
    return c, prof


def fake_song(code=200, detail=None):
    """A stand-in for the music service's /v1/musik (musik.call)."""
    calls = []

    async def call(path, body=None, timeout=0):
        calls.append((path, body))
        if code != 200:
            return code, {"detail": detail}
        mp3 = finish(FRAME, body["title"])
        return 200, {"mp3": base64.b64encode(mp3).decode(), "seconds": 9.5, "length_s": body["seconds"],
                     "variant": body.get("variant") or "2b"}
    return call, calls


async def no_wait(job, sleep=None):
    return 0


def run(j):
    with mock.patch("vorrang.quiet", no_wait):
        asyncio.run(musik._work(j))


class On(unittest.TestCase):
    def setUp(self):
        helpers.set_config(musik=True)
        music(enabled=True)

    def tearDown(self):
        helpers.set_config(musik=False)
        music(enabled=False, model="")
        musik._jobs.clear()
        musik._recent.clear()


class Off(unittest.TestCase):
    def test_off_by_default_and_without_the_model(self):
        with open(os.path.join(helpers.APP, "config.default.json")) as f:
            d = json.load(f)
        self.assertFalse(d["chat"]["musik"])
        self.assertNotIn("enabled", d["music"])
        self.assertFalse(endpunkte.eingerichtet("musik"))
        self.assertNotIn("chat.musik", features.DEFAULT_ON)
        c, prof = profile("Musikerin Aus")
        self.assertEqual(c.get("/api/musik").status_code, 403)
        helpers.set_config(musik=True)            # switched on, but the model is not installed
        try:
            self.assertFalse(features.allowed(musik.KEY, prof["id"]))
            self.assertEqual(c.get("/api/musik").status_code, 403)
        finally:
            helpers.set_config(musik=False)
        o = musik.offer({"who": prof, "own": True, "text": "Mach mir ein Lied über unsere Katze"})
        self.assertEqual(o["tools"], [])          # asked while off: no tool, only where to switch it on
        self.assertIn("Musik machen", o["hint"])


class Access(On):
    def test_guests_and_blocked_profiles_never_make_music(self):
        self.assertIsNone(musik.offer({"who": None, "own": False, "text": "Mach mir ein Lied"}))
        self.assertIn(client().get("/api/musik").status_code, (401, 403))
        c, prof = profile("Musikerin Gesperrt")
        self.assertEqual(c.get("/api/musik").status_code, 200)
        block(prof["id"])
        try:
            self.assertFalse(features.allowed(musik.KEY, prof["id"]))
            self.assertEqual(c.get("/api/musik").status_code, 403)
            self.assertEqual(c.post("/api/musik", json={"wunsch": "Ein Lied"}).status_code, 403)
            self.assertEqual(musik.offer({"who": prof, "own": True, "text": "Mach mir ein Lied"})["tools"], [])
            with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                musik.start(prof, "calm piano", "Klavier")
        finally:
            block(prof["id"], False)

    def test_only_on_the_persons_own_words_and_locked_after_outside_text(self):
        _, prof = profile("Musikerin Worte")
        for no in ("Wie wird das Wetter morgen?", "Spiel Musik im Wohnzimmer", "Spiel das Lied von gestern nochmal",
                   "Mach die Musik aus", "Mach Musik an"):
            self.assertIsNone(musik.offer({"who": prof, "own": True, "text": no}), no)
        self.assertIsNone(musik.offer({"who": prof, "own": True, "text": "Mach mir ein Lied", "client": "mcp"}))
        self.assertIsNone(musik.offer({"who": prof, "own": True, "text": "Mach mir ein Lied", "private": False}))
        for yes in ("Mach mir ein Lied über unsere Katze", "Komponier ein Stück für Klavier",
                    "Kannst du einen Song zum Geburtstag schreiben?", "Make me a song about rain"):
            o = musik.offer({"who": prof, "own": True, "text": yes})
            self.assertEqual([t["function"]["name"] for t in o["tools"]], ["musik_machen"], yes)
        # a changing tool: chat.py locks it after mail, web or document text, the Notaus from stage 2 on
        self.assertIn("musik_machen", o["changes"])
        self.assertIn("musik_machen", notaus.locked_tools(2, o["changes"]))
        # a short yes after the wish keeps the tool; much later it does not
        self.assertIsNotNone(musik.offer({"who": prof, "own": True, "text": "ja, mit Gesang"}))
        musik._recent[prof["id"]] = 0
        self.assertIsNone(musik.offer({"who": prof, "own": True, "text": "ja, mit Gesang"}))

    def test_a_style_after_a_song_makes_a_new_one_and_nothing_is_promised(self):
        # Dominik 2026-10-16: „geht das in reggea style“ after a finished song: no tool, a promise, no song
        _, prof = profile("Musikerin Reggae")
        names = lambda o: [t["function"]["name"] for t in o["tools"]] if o else None   # noqa: E731
        musik._recent[prof["id"]] = time.time()          # a song just ended (_work sets it)
        for text in ("geht das in reggea style", "geht das in Reggae style", "Und als Rock-Version?",
                     "kannst du das als Jazz machen", "in a reggae style please"):
            self.assertEqual(names(musik.offer({"who": prof, "own": True, "text": text})), ["musik_machen"], text)
        # an answer about the song without a wish: no tool, and the model is told not to promise one
        o = musik.offer({"who": prof, "own": True, "text": "Wie lang ist das Lied?"})
        self.assertEqual(o["tools"], [])
        self.assertIn("sag nie, dass ein Lied", o["hint"])
        self.assertEqual(musik.offer({"who": prof, "own": True, "text": "Spiel das Lied nochmal im Wohnzimmer"})["tools"], [])
        self.assertIsNone(musik.offer({"who": prof, "own": True, "text": "Wie wird das Wetter morgen?"}))
        # much later the last answer about the song still counts, an unrelated one does not
        musik._recent[prof["id"]] = 0
        before = "Dein Lied ist fertig und liegt unter Ich → Musik."
        self.assertEqual(names(musik.offer({"who": prof, "own": True, "text": "geht das in reggae style",
                                            "before": before})), ["musik_machen"])
        self.assertIsNone(musik.offer({"who": prof, "own": True, "text": "geht das in reggae style",
                                       "before": "Morgen wird es sonnig."}))

    def test_track_words_and_a_song_after_a_web_answer(self):
        # Dominik 2026-10-16: „Musik Track, House Track, ... Track“ and „ein musik stück“ are wishes; after an answer
        # from a web search (chords for the OP-XY) the person's own wish makes the song, the chords stay data
        for yes in ("Mach mir einen Musik Track", "Erstell einen House Track mit Am7", "Kannst du einen Deep-House-Track "
                    "erstellen?", "Generier mir einen Musiktrack", "erstelle mir mit diesen infos ein musik stück",
                    "kannst du mir so ein musik style in dieser progression erstellen?", "Mach einen Beat für mich"):
            self.assertTrue(musik.wants(yes), yes)
        for no in ("Spiel den Track nochmal", "Wie lang ist der Track?", "Track meine Pakete", "Mach das Tracking an",
                   "Spiel einen Beat im Wohnzimmer"):
            self.assertFalse(musik.wants(no), no)
        c, prof = profile("Musikerin Akkorde")
        web = {"role": "assistant", "content": "Tonart A-Moll, Akkorde Am7 – Fmaj7 – Cmaj7 – G7.", "outside": True}
        helpers.LLM_CALLS.clear()
        r = c.post("/api/chat", json={"client": "web", "messages": [
            {"role": "user", "content": "Schlag mir Akkorde für House vor"}, web,
            {"role": "user", "content": "kannst du mir so ein musik style in dieser progression erstellen?"},
            {"role": "assistant", "content": "Das geht gerade nicht."}, {"role": "user", "content": "Danke"},
            {"role": "assistant", "content": "Gern."},
            {"role": "user", "content": "kannst du mir so ein musik style in dieser progression erstellen?"}]})
        self.assertEqual(r.status_code, 200, r.text)
        call = [b for b in helpers.LLM_CALLS if b.get("stream")][0]
        self.assertIn("Am7 – Fmaj7", json.dumps(call["messages"], ensure_ascii=False))   # kept as data
        self.assertIn("musik_machen", [t["function"]["name"] for t in call.get("tools") or []])
        # right after that answer the call itself runs: outside text does not lock a song the person asked for
        musik._jobs.clear()
        musik._recent[prof["id"]] = time.time()
        args = json.dumps({"beschreibung_en": "deep house in a minor style, Am7 Fmaj7 Cmaj7 G7, 124 bpm"})
        with contextlib.redirect_stdout(io.StringIO()):
            r = c.post("/api/chat", json={"client": "web", "messages": [
                {"role": "user", "content": "Schlag mir Akkorde für House vor"}, web,
                {"role": "user", "content": "TOOL musik_machen " + args}]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual([j["uid"] for j in musik._jobs.values()], [prof["id"]])
        self.assertTrue(musik.offer({"who": prof, "own": True, "text": "Mach mir einen House Track"})["own"])

    def test_weiche_keeps_making_music_apart(self):
        for q in ("Mach mir ein Lied über unsere Katze", "Komponier ein Stück für Klavier"):
            self.assertEqual(intent.classify(q).names, ["musik"], q)
        self.assertNotIn("musik", intent.classify("Spiel Musik im Wohnzimmer").names)
        self.assertNotIn("musik", intent.classify("Schreib mal eine Mail an Anna").names)


class Rules(On):
    def test_word_list_artists_and_secrets_refuse_names_are_fine(self):
        """Dominik 2026-10-16: „Du musst die Person nicht kennen, das sind einfach nur die Namen dazu“: a song may
        name people, also other profiles; the word list, artists and secrets still refuse."""
        _, prof = profile("Musikerin Regeln")
        _, other = profile("Gertrude Nachbar")
        uid = prof["id"]
        self.assertEqual(musik.refuse_text(uid, "a song about a naked man"), "wortliste")
        self.assertEqual(musik.refuse_text(uid, "pop im Stil von Helene Fischer"), "kuenstler")
        self.assertEqual(musik.refuse_text(uid, "ein Lied", "[verse]\nmein Passwort: abc123"), "geheim")
        self.assertEqual(musik.refuse_text(uid, "a birthday song for Gertrude", "[verse]\nGertrude und Musikerin"), "")
        self.assertEqual(musik.refuse_text(uid, "calm piano", "Ruhiges Klavier"), "")
        out = io.StringIO()
        with contextlib.redirect_stdout(out), self.assertRaises(ValueError):
            musik.start(prof, "a song about a naked man", "Nackter Mann")
        self.assertIn("musik: nicht gestartet wortliste", out.getvalue())
        self.assertNotIn("naked", out.getvalue())
        self.assertNotIn("Musikerin", out.getvalue())   # names only through profiles.log_name
        with contextlib.redirect_stdout(io.StringIO()):
            j = musik.start(prof, "a birthday song for Gertrude", "Geburtstagslied für Gertrude")
        self.assertEqual(j["state"], "wait")
        self.assertEqual(other["name"], "Gertrude Nachbar")

    def test_length_default_and_the_admin_limit(self):
        lim = musik.limits()
        self.assertEqual(lim["default_s"], 120)          # Dominik 3a: 2 minutes unless asked
        for asked, want in ((None, 120), (True, 120), ("90", 120), (-5, 120), (3, musik.MIN_S), (90, 90),
                            (99999, lim["max_s"])):
            self.assertEqual(musik.length(asked, lim), want, asked)
        # back afterwards: left at 60, test_ui_browser's music page later in the run found no 2-minute chip
        self.addCleanup(music, max_s=lim["max_s"])
        music(max_s=60)
        self.assertEqual(musik.limits()["default_s"], 60)

    def test_engine_answers_become_reasons(self):
        for code, detail, why in ((503, "memory", "memory"), (503, "missing", "missing"), (502, "engine", "engine"),
                                  (504, None, "zeit"), (500, None, "dienst"), (503, "<script>", "dienst")):
            call, _ = fake_song(code=code, detail=detail)
            with mock.patch.object(musik, "call", call), self.assertRaises(ValueError) as e:
                asyncio.run(musik.make({"caption": "x", "seconds": 30, "title": "x"}))
            self.assertEqual(str(e.exception), why)


class Jobs(On):
    def test_make_store_play_and_delete(self):
        c, prof = profile("Musikerin Ablage")
        uid = prof["id"]
        musik.clear(uid)
        music(model="xl")
        call, calls = fake_song()
        out = io.StringIO()
        with mock.patch.object(musik, "call", call), contextlib.redirect_stdout(out):
            j = musik.start(prof, "calm piano with strings", "Ruhiges Klavier", None, True, "de",
                            "[verse]\nLa la la", "chat")
            run(musik._jobs[j["id"]])
        body = calls[0][1]
        self.assertEqual((calls[0][0], body["variant"], body["seconds"], body["language"]), ("/v1/musik", "xl", 120, "de"))
        self.assertEqual(body["lyrics"], "[verse]\nLa la la")
        self.assertEqual(musik._jobs[j["id"]]["state"], "done")
        log = out.getvalue()
        self.assertIn("musik: auftrag 120 s gesang chat", log)
        self.assertIn("musik: gemacht 120 s gesang", log)
        for word in ("piano", "Klavier", "La la"):
            self.assertNotIn(word, log)
        d = c.get("/api/musik").json()
        self.assertEqual(len(d["songs"]), 1)
        s = d["songs"][0]
        self.assertEqual((s["wish"], s["caption"], s["sung"], s["model"], s["job"]),
                         ("Ruhiges Klavier", "calm piano with strings", True, "xl", j["id"]))
        self.assertEqual(c.get("/api/musik/job/" + j["id"]).json()["song"]["id"], s["id"])
        kept = profiles._att([{"k": "musik", "p": "calm piano", "j": j["id"]}, {"k": "musik", "p": "x", "j": "../etc"}])
        self.assertEqual(kept, [{"k": "musik", "p": "calm piano", "j": j["id"]}, {"k": "musik", "p": "x"}])
        musik._jobs.pop(j["id"])                 # an hour later: the kept song still answers for its job
        self.assertEqual(c.get("/api/musik/job/" + j["id"]).json()["song"]["id"], s["id"])
        r = c.get(f"/api/musik/{s['id']}/datei")
        self.assertEqual((r.status_code, r.headers["content-type"], r.headers["x-content-type-options"]),
                         (200, "audio/mpeg", "nosniff"))
        self.assertTrue(r.content.startswith(b"ID3"))
        self.assertIn("attachment", c.get(f"/api/musik/{s['id']}/datei?dl=1").headers["content-disposition"])
        # another profile never sees it
        c2, _ = profile("Musikerin Fremd")
        self.assertEqual(c2.get(f"/api/musik/{s['id']}/datei").status_code, 404)
        self.assertEqual(c2.get("/api/musik/job/" + j["id"]).status_code, 404)
        self.assertEqual(c2.delete(f"/api/musik/{s['id']}").status_code, 404)
        count, clear = features.OWN["musik"]
        self.assertEqual(count(uid), 1)
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.delete(f"/api/musik/{s['id']}").status_code, 200)
        self.assertEqual(c.get("/api/musik").json()["songs"], [])
        self.assertEqual(count(uid), 0)

    def test_without_a_picked_model_the_service_decides(self):
        _, prof = profile("Musikerin Standard")
        musik.clear(prof["id"])
        call, calls = fake_song()
        with mock.patch.object(musik, "call", call), contextlib.redirect_stdout(io.StringIO()):
            j = musik.start(prof, "calm piano", "Klavier")
            run(musik._jobs[j["id"]])
        self.assertNotIn("variant", calls[0][1])
        self.assertEqual((calls[0][1]["lyrics"], calls[0][1]["language"]), ("", ""))   # instrumental unless asked

    def test_page_makes_the_persons_own_wish(self):
        c, prof = profile("Musikerin Seite")
        musik.clear(prof["id"])
        with contextlib.redirect_stdout(io.StringIO()):
            r = c.post("/api/musik", json={"wunsch": "Ein ruhiges <b>Klavierstück</b>", "sekunden": 60})
        self.assertEqual(r.status_code, 200, r.text)
        j = musik._jobs[r.json()["id"]]
        self.assertEqual((j["caption"], j["seconds"], j["sung"], j["src"]), ("Ein ruhiges b Klavierstück /b", 60, False, "seite"))
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(c.post("/api/musik", json={"wunsch": "noch eins"}).status_code, 409)   # one at a time

    def test_limits_per_profile(self):
        _, prof = profile("Musikerin Grenzen")
        uid = prof["id"]
        musik.clear(uid)
        music(day_limit=1)
        call, _ = fake_song()
        with mock.patch.object(musik, "call", call), contextlib.redirect_stdout(io.StringIO()) as out:
            run(musik._jobs[musik.start(prof, "calm piano", "Klavier")["id"]])
            with self.assertRaises(ValueError):
                musik.start(prof, "calm piano", "Klavier")
        self.assertIn("musik: nicht gestartet tageslimit", out.getvalue())
        music(day_limit=10)
        musik.clear(uid)

    def test_an_admin_has_no_daily_limit(self):
        """Dominik 2026-10-24: Tageslimits gelten nicht für Admins (coadmin.unbegrenzt), auch nicht für eigene Dateien."""
        import coadmin
        c, prof = profile("Musikerin Admin")
        uid = prof["id"]
        musik.clear(uid)
        music(day_limit=1)
        call, _ = fake_song()
        try:
            with mock.patch.object(musik, "call", call), contextlib.redirect_stdout(io.StringIO()) as out, \
                    mock.patch.object(coadmin, "acts", lambda u: "admin" if u == uid else ""):
                for _ in range(2):
                    run(musik._jobs[musik.start(prof, "calm piano", "Klavier")["id"]])
                d = c.get("/api/musik").json()
                self.assertTrue(d["frei"])
                self.assertEqual(d["today"], 2)
            self.assertNotIn("tageslimit", out.getvalue())
            self.assertFalse(c.get("/api/musik").json()["frei"])
            with mock.patch.object(musik, "call", call), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(ValueError):
                musik.start(prof, "calm piano", "Klavier")
        finally:
            music(day_limit=10)
            musik.clear(uid)

    def test_notaus_and_maintenance_hold_new_songs(self):
        _, prof = profile("Musikerin Pause")
        with mock.patch.object(wartung, "paused", lambda part: part == "musik"), \
                contextlib.redirect_stdout(io.StringIO()) as out, self.assertRaises(ValueError):
            musik.start(prof, "calm piano", "Klavier")
        self.assertIn("musik: nicht gestartet wartung", out.getvalue())

    def test_a_failed_song_ends_with_a_reason(self):
        _, prof = profile("Musikerin Fehler")
        call, _ = fake_song(code=503, detail="memory")
        import schwer   # "memory" is waited out for MEM_WAIT_S (10 min of real sleeping); here it ends at once
        with mock.patch.object(musik, "call", call), mock.patch.object(schwer, "MEM_WAIT_S", 0), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            j = musik.start(prof, "calm piano", "Klavier")
            run(musik._jobs[j["id"]])
        self.assertEqual(musik._jobs[j["id"]]["error"], musik.REFUSED["memory"][0])
        self.assertIn("musik: nicht gemacht memory", out.getvalue())

    def test_live_shows_a_running_song_in_numbers(self):
        """Dominik 2026-10-16 „Musikbearbeitung sieht man nicht in den Monitoren“: a waiting or running song is in
        Live „Im Hintergrund“ and on its target (numbers only); the model computer's card names the music service."""
        import live
        _, prof = profile("Musikerin Live")
        musik.clear(prof["id"])
        with contextlib.redirect_stdout(io.StringIO()):
            j = musik.start(prof, "calm piano secret words", "Geheimer Wunsch")
        bg = [b for b in live._bg_now(musik._jobs[j["id"]]["t0"] + 5) if b["job"] == "Musik machen"]
        self.assertEqual(bg, [{"job": "Musik machen", "st": "wait", "secs": 5}])
        musik._jobs[j["id"]]["state"] = "run"
        snap = json.dumps(live.snapshot("admin"), ensure_ascii=False)
        self.assertIn('"job": "Musik machen", "st": "run"', snap)
        self.assertNotIn("Geheimer", snap)
        self.assertNotIn("secret", snap)
        musik._jobs[j["id"]]["state"] = "error"

    def test_tool_answers_with_fixed_sentences_and_a_card_only_in_the_panel(self):
        _, prof = profile("Musikerin Werkzeug")
        musik.clear(prof["id"])

        async def go(args, client="web"):
            q = asyncio.Queue()
            text = await musik.tool("musik_machen", args, {"who": prof, "client": client, "out": q})
            return text, [q.get_nowait() for _ in range(q.qsize())]

        with contextlib.redirect_stdout(io.StringIO()):
            text, events = asyncio.run(go({"beschreibung_en": "calm piano", "wunsch": "Klavier"}))
            self.assertTrue(text.startswith("Started: a 120 s song, instrumental"), text)
            self.assertEqual([e["type"] for e in events], ["musik"])
            musik._jobs.clear()
            text, events = asyncio.run(go({"beschreibung_en": "calm piano"}, client="iphone"))
            self.assertEqual(events, [])
            self.assertIn("Ich → Musik", text)
            musik._jobs.clear()
            text, _ = asyncio.run(go({"beschreibung_en": "pop im Stil von Helene Fischer"}))
        self.assertTrue(text.startswith("Not done:"), text)


class Markierung(unittest.TestCase):
    """Every song is marked as made or changed by an AI on this device: the Musik-Endpunkt is outside and may not."""

    def test_the_service_s_tag_goes_and_ours_comes_in_front(self):
        out = musik.markieren(finish(FRAME, "Fremder Titel"), "Ruhiges Klavier")
        self.assertTrue(out.startswith(b"ID3\x03") and out.endswith(FRAME))
        self.assertIn("KI-erzeugt".encode("utf-16")[2:], out)
        self.assertNotIn("Fremder".encode("utf-16")[2:], out)
        self.assertIn("KI-bearbeitet".encode("utf-16")[2:], musik.markieren(FRAME, "x", "edited"))
        own = musik.markieren(FRAME, "Eigene Datei", "")
        self.assertNotIn("KI-".encode("utf-16")[2:], own, "an own upload no model touched gets no AI mark")
        self.assertTrue(own.endswith(FRAME))

    def test_anything_else_is_refused(self):
        for bad in (b"", b"<html>", b"ID3", b"ID3\x03\x00\x00\x00\x00\x00\x00ID3xxxx", b"\xff" * 3,
                    FRAME + b"\0" * musik.MAX_MP3):
            with self.assertRaises(ValueError, msg=bad[:12]):
                musik.markieren(bad, "x")
        with self.assertRaises(ValueError):
            musik._mp3("nicht base64!", "x")

    def test_a_made_song_comes_back_marked(self):
        with mock.patch.object(musik, "call", lambda *a, **k: _done(200, {"mp3": base64.b64encode(FRAME).decode()})):
            mp3, _ = asyncio.run(musik.make({"caption": "piano", "seconds": 30, "title": "Klavier"}))
        self.assertTrue(mp3.startswith(b"ID3") and mp3.endswith(FRAME))
        self.assertIn("KI-erzeugt".encode("utf-16")[2:], mp3)


async def _done(code, d):
    return code, d


if __name__ == "__main__":
    unittest.main()
