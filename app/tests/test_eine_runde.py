"""Echtzeit-Antworten deutlich schneller, Paket B (plan echtzeit-schneller):

4 Eine Runde statt zwei: every time phrase of a fixed list (intent.WHEN: heute, morgen, am <Wochentag>, Wochenende,
  diese/nächste Woche, die nächsten Tage) lets the panel fetch weather and appointments itself, with the date and the
  days it works out (intent.when, no clock in the rule); a place or a person still goes to the model. The data of the
  question's groups is fetched beside the model's first round (vorab.at_question), never the tool the panel calls itself.
3 Schon in der Sprechpause anfangen: the words of a pause snapshot start the same prefetch (vorab.in_pause), only with
  the tools the profile's last answer offered, only for a while after it, never for a guest.
No model, no clock.
"""
import asyncio
import datetime
import os
import unittest
from unittest import mock

from tests import helpers

helpers.start()
import intent  # noqa: E402
import vorab  # noqa: E402

TUE = datetime.date(2026, 12, 1)    # a Tuesday
SAT = datetime.date(2026, 12, 5)
SUN = datetime.date(2026, 12, 6)


class When(unittest.TestCase):
    def test_days(self):
        for text, today, first, days in (
                ("morgen", TUE, "2026-12-02", 1), ("übermorgen", TUE, "2026-12-03", 1),
                ("am Donnerstag", TUE, "2026-12-03", 1), ("am Dienstag", TUE, "2026-12-01", 1),
                ("am Montag", TUE, "2026-12-07", 1), ("am Wochenende", TUE, "2026-12-05", 2),
                ("am Wochenende", SAT, "2026-12-05", 2), ("am Wochenende", SUN, "2026-12-06", 1),
                ("nächste Woche", TUE, "2026-12-07", 7), ("diese Woche", TUE, "2026-12-01", 6),
                ("in den nächsten Tagen", TUE, "2026-12-01", 3)):
            got, n = intent.when(text, today)
            self.assertEqual((got.isoformat(), n), (first, days), (text, today))
        self.assertEqual(intent.when("Wie ist das Wetter?", TUE), (None, None))

    def test_direct_with_a_time_phrase(self):
        off = {"weather", "calendar_events"}
        for text, tool, args in (
                ("Brauche ich am Wochenende einen Schirm?", "weather", {"date": "2026-12-05", "days": 2}),
                ("Regnet es morgen?", "weather", {"date": "2026-12-02"}),
                ("Wie warm wird es am Freitag?", "weather", {"date": "2026-12-04"}),
                ("Wie wird das Wetter in den nächsten Tagen?", "weather", {"date": "2026-12-01", "days": 3}),
                ("Was habe ich am Donnerstag vor?", "calendar_events", {"date": "2026-12-03"}),
                ("Hab ich diese Woche noch Termine?", "calendar_events", {"date": "2026-12-01", "days": 6}),
                ("Welche Termine habe ich nächste Woche?", "calendar_events", {"date": "2026-12-07", "days": 7}),
                ("Was hab ich heute vor?", "calendar_events", {})):
            self.assertEqual(intent.direct(text, off), tool, text)
            self.assertEqual(intent.direct_args(text, TUE, tool), args, text)

    def test_places_persons_and_wishes_stay_with_the_model(self):
        off = {"weather", "calendar_events"}
        for text in ("Wie wird das Wetter morgen in Berlin?", "Welche Termine hat Anna am Freitag?",
                     "Brauche ich am Wochenende einen Schirm in Rom?", "Trag am Donnerstag einen Termin ein",
                     "Was habe ich am Donnerstag mit Anna vor?"):
            self.assertIsNone(intent.direct(text, off), text)
        self.assertIsNone(intent.direct("Regnet es morgen?", {"calendar_events"}))   # only what the turn offers


class _Route:
    def __init__(self, names):
        self.names = names


class _Turn:
    def __init__(self, names, offered, direct=None):
        self.who, self.own_browser, self.private_ok, self.mcp = {"id": "u_aaaaaaaaaaaa"}, True, True, None
        self.ccfg, self.route, self.offered_all, self.direct, self.body = {"prefetch": True}, _Route(names), offered, direct, {}


async def _fake_run(turn, todo):
    return None


class AtQuestion(unittest.TestCase):
    def setUp(self):
        vorab._running.clear()
        vorab._offered.clear()
        p = mock.patch.object(vorab, "_run", _fake_run)
        p.start()
        self.addCleanup(p.stop)
        p2 = mock.patch.object(vorab, "on", lambda cfg, who: True)
        p2.start()
        self.addCleanup(p2.stop)

    def run_async(self, f):
        async def go():
            r = f()
            await asyncio.sleep(0)
            return r
        return asyncio.run(go())

    def test_groups_of_the_question_start(self):
        r = self.run_async(lambda: vorab.at_question(_Turn(["kalender", "wetter"], {"calendar_events", "weather"})))
        self.assertEqual(r, ["kalender", "wetter"])

    def test_not_the_tool_the_panel_calls_itself_and_only_offered(self):
        self.assertIsNone(self.run_async(lambda: vorab.at_question(
            _Turn(["kalender"], {"calendar_events"}, direct="calendar_events"))))
        self.assertIsNone(self.run_async(lambda: vorab.at_question(_Turn(["kalender"], {"weather"}))))

    def test_never_for_guests_or_mcp(self):
        t = _Turn(["kalender"], {"calendar_events"})
        t.who = None
        self.assertIsNone(self.run_async(lambda: vorab.at_question(t)))
        t = _Turn(["kalender"], {"calendar_events"})
        t.mcp = "x"
        self.assertIsNone(self.run_async(lambda: vorab.at_question(t)))

    def test_pause_only_with_the_last_answers_tools_and_for_a_while(self):
        who = {"id": "u_aaaaaaaaaaaa"}
        self.assertIsNone(self.run_async(lambda: vorab.in_pause(who, intent.classify("Was habe ich morgen im Kalender").names)))   # no answer yet
        vorab._offered[who["id"]] = (1000.0, {"calendar_events"})
        self.assertEqual(self.run_async(lambda: vorab.in_pause(who, intent.classify("Welche Termine habe ich morgen").names, now=1100.0)),
                         ["kalender"])
        vorab._running.clear()
        self.assertIsNone(self.run_async(lambda: vorab.in_pause(who, intent.classify("Wie wird das Wetter morgen").names, now=1100.0)))  # not offered
        self.assertIsNone(self.run_async(lambda: vorab.in_pause(who, intent.classify("Welche Termine habe ich morgen").names,
                                                                now=1000.0 + vorab.OFFER_KEEP + 1)))
        self.assertIsNone(self.run_async(lambda: vorab.in_pause(None, intent.classify("Welche Termine habe ich morgen").names, now=1100.0)))


class PauseField(unittest.TestCase):
    def test_the_page_says_pause(self):
        panel = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "panel")
        with open(os.path.join(panel, "static", "js", "chat.js")) as f:
            js = f.read()
        self.assertIn("if(pause)fd.append('pause','1')", js)
        with open(os.path.join(panel, "admin.py")) as f:
            src = f.read()
        self.assertIn('if me and pause == "1":', src)


if __name__ == "__main__":
    unittest.main()
