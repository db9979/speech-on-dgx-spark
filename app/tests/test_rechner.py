"""Zustand → Überblick → Rechner (Dominik 2026-10-16, Variante 1): this device's card. Its values are numbers and fixed
words only, the warnings follow fixed rules with one log line per change. No test depends on the time of day: every
time is given."""
import io
import json
import os
import tempfile
import unittest
from contextlib import redirect_stdout
from unittest import mock

from tests import helpers

helpers.start()
import health  # noqa: E402
import live  # noqa: E402
import rechenteile  # noqa: E402
import rechner  # noqa: E402
import rechnerblick  # noqa: E402

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GIB = 2 ** 30


def messung(t=100.0, **kw):
    """A measurement as rechner.messen gives it."""
    m = {"t": t, "name": "speech", "geraet": "Raspberry Pi 5 Model B Rev 1.0", "system": "Debian 12", "cpu": 4.0, "kerne": 4,
         "last": 0.8, "ram_total": 7.9, "ram_frei": 7.2, "ram_cache": 0.3, "ram_pct": 9.1, "swap": 0.0, "platte_total": 238.0,
         "platte_frei": 212.0, "platte_pct": 11.0, "netz_rx": 1_000_000, "netz_tx": 2_000_000, "netz_mbit": 10000,
         "laeuft_s": 780000, "temp": 45.0, "luefter": None, "strom": None}
    m.update(kw)
    return m


def leer():
    rechnerblick._verlauf["panel"].clear()
    rechnerblick._letzt["panel"] = None
    rechnerblick._netz["panel"] = (None, None)
    rechnerblick._warn.clear()
    rechnerblick._dienste.update(t=0.0, d=[])


class Messen(unittest.TestCase):
    def test_power_flags_in_words(self):
        self.assertEqual(rechner.strom_worte(0x50005), ("zu niedrig", "jetzt"))
        self.assertEqual(rechner.strom_worte(0x50000), ("war niedrig", "war an"))
        self.assertEqual(rechner.strom_worte(0), ("ok", "nein"))
        self.assertEqual(rechner.strom_worte(None), ("?", "?"))

    def test_temperature_fan_and_flags_from_the_reader(self):
        files = {f"{rechner.THERMAL}/thermal_zone0/temp": "52345\n", rechner.THROTTLED: "0x4\n"}

        def read(p):
            if p in files:
                return files[p]
            raise OSError(2, "missing")
        self.assertEqual(rechner.temp(read), 52.3)
        self.assertEqual(rechner.strom_flags(read), 4)
        self.assertIsNone(rechner.strom_flags(lambda p: (_ for _ in ()).throw(OSError(2, "missing"))))
        with tempfile.TemporaryDirectory() as d:
            os.makedirs(os.path.join(d, "cooling_device0"))
            for name, v in (("type", "pwm-fan\n"), ("cur_state", "2\n")):
                with open(os.path.join(d, "cooling_device0", name), "w") as f:
                    f.write(v)
            with mock.patch.object(rechner, "THERMAL", d):
                self.assertTrue(rechner.luefter())
            with open(os.path.join(d, "cooling_device0", "type"), "w") as f:
                f.write("cpufreq\n")
            with mock.patch.object(rechner, "THERMAL", d):
                self.assertIsNone(rechner.luefter())

    def test_a_measurement_holds_numbers_and_plain_words_only(self):
        rechner.cpu_pct()
        m = rechner.messen()
        for k, v in m.items():
            if k in rechnerblick.WORTE:
                self.assertIsInstance(v, str)
                self.assertRegex(v, r"^[A-Za-z0-9 .()+_-]*$")
            elif k == "luefter":
                self.assertIn(v, (True, False, None))
            elif k == "dienste_cpu":     # {service id: %}, None without systemd's counters (a container in the tests)
                self.assertTrue(v is None or all(rechner.DIENST_ID.fullmatch(i) and 0 <= x <= 100 for i, x in v.items()), v)
            else:
                self.assertTrue(v is None or isinstance(v, (int, float)) and not isinstance(v, bool), k)
        self.assertGreater(m["ram_total"], 0)
        self.assertLessEqual(m["ram_frei"], m["ram_total"])
        self.assertTrue(set(rechnerblick.ZAHLEN) <= set(m), set(rechnerblick.ZAHLEN) - set(m))

    def test_the_cpu_load_has_its_own_baseline(self):
        """psutil.cpu_percent(None) is shared with every other caller; the own one is not reset by them."""
        import psutil
        rechner._cpu.clear()
        self.assertIsNone(rechner.cpu_pct())
        psutil.cpu_percent(None)
        v = rechner.cpu_pct()
        self.assertTrue(v is None or 0 <= v <= 100)

class Karten(unittest.TestCase):
    def setUp(self):
        leer()
        self.addCleanup(leer)
        self.pi = messung(t=50.0, cpu=3.0, temp=52.0, luefter=True, strom=0)
        p = mock.patch.object(rechner, "messen", side_effect=lambda **kw: dict(self.pi))
        p.start()
        self.addCleanup(p.stop)
        p = mock.patch.object(rechnerblick, "run", return_value=(0, "Id=speech-spark-turn.service\nActiveState=active\n"
                                                                   "LoadState=loaded\n\nId=speech-spark-notasr.service\n"
                                                                   "ActiveState=inactive\nLoadState=not-found\n"))
        p.start()
        self.addCleanup(p.stop)

    def runde(self, now, **pi):
        self.pi.update(pi)
        with redirect_stdout(io.StringIO()) as out:
            rechnerblick.probe(now=now, mono=now)
        return out.getvalue()

    def test_the_card_of_this_device(self):
        self.runde(1000.0)
        self.runde(1003.0, t=53.0, netz_rx=4_000_000, netz_tx=2_300_000)
        d = rechnerblick.fuer_status(now=1003.0, mono=1003.0)
        self.assertTrue(d["an"])
        [p] = d["liste"]
        self.assertEqual(p["id"], "panel")
        self.assertEqual((p["netz_rx_mbs"], p["netz_tx_mbs"]), (1.0, 0.1))
        self.assertEqual([(x["id"], x["state"]) for x in p["dienste"]], [("panel", "active"), ("turn", "active")])
        self.assertEqual((p["dienste"][1]["name"], p["dienste"][1]["en"]), ("Anrufe (TURN)", "Calls (TURN)"))   # names from here
        self.assertEqual(p["stufe"], "ok")
        self.assertEqual(p["temp_warn"], rechnerblick.TEMP_WARN)
        self.assertEqual(len(p["kurven"]["cpu"]), 2)
        self.assertNotIn("gpu", p["kurven"])

    def test_parts_on_demand_rest_ready_not_grey(self):
        """Dominik 2026-10-21: parts stood grey under „7 von 9 laufen“. A part that starts only for a job
        (rechnerblick.ABRUF: the stand-ins of the Notbetrieb, Gehäuse, guacd) and rests says „bereit“; the Gehäuse only
        with its switch on, but always when its setup failed."""
        show = ("Id=speech-spark-gehaeuse.service\nActiveState={}\nLoadState=loaded\n\n"
                "Id=speech-spark-turn.service\nActiveState=inactive\nLoadState=loaded\n")
        import gehaeuse
        for an, st, want in ((True, "inactive", "bereit"), (False, "inactive", None), (False, "failed", "failed"),
                             (True, "activating", "activating")):
            rechnerblick._dienste.update(t=0.0, d=[])
            with mock.patch.object(rechnerblick, "run", return_value=(0, show.format(st))), \
                    mock.patch.object(gehaeuse, "admin_on", return_value=an):
                d = dict((x["id"], x["state"]) for x in rechnerblick._dienste_panel(5000.0))
            self.assertEqual(d.get("gehaeuse"), want, (an, st))
            self.assertEqual(d["turn"], "inactive", "only the parts on demand rest ready")

    def test_the_same_measurement_counts_once(self):
        self.runde(1000.0)
        self.runde(1003.0)
        self.assertEqual(len(rechnerblick._verlauf["panel"]), 1)
        self.runde(1006.0, t=53.0)
        self.assertEqual(len(rechnerblick._verlauf["panel"]), 2)

    def test_a_curve_has_at_most_its_points(self):
        for i in range(rechnerblick.VERLAUF + 30):
            self.runde(1000.0 + 3 * i, t=50.0 + i)
        k = rechnerblick.kurven("panel")
        self.assertLessEqual(len(k["cpu"]), rechnerblick.PUNKTE)
        self.assertGreater(len(k["cpu"]), rechnerblick.PUNKTE / 2)
        rechnerblick._verlauf["panel"].append({"t": 1000.0 + 3 * rechnerblick.VERLAUF + 5000, "cpu": 9.0})
        self.assertEqual(rechnerblick.kurven("panel")["cpu"], [9.0])     # older than FENSTER_S: not shown
        self.assertEqual(len(rechnerblick._verlauf["panel"]), rechnerblick.VERLAUF)

    def test_warnings_follow_fixed_rules_with_one_line_per_change(self):
        out = self.runde(1000.0, temp=rechnerblick.TEMP_WARN + 1.0)
        self.assertEqual(out, "rechner: hinweis heiss an\n")
        self.assertEqual(self.runde(1003.0, t=51.0, temp=rechnerblick.TEMP_OK + 1.0), "")    # still warm: stays on
        self.assertEqual(self.runde(1006.0, t=52.0, temp=rechnerblick.TEMP_OK - 1.0), "rechner: hinweis heiss aus\n")
        out = self.runde(1009.0, t=53.0, strom=0x5, ram_frei=0.3, platte_pct=95.0, platte_frei=12.0)
        self.assertEqual(sorted(out.splitlines()), ["rechner: hinweis drossel an", "rechner: hinweis platte an",
                                                    "rechner: hinweis ram an", "rechner: hinweis strom an"])
        al = rechnerblick.alerts()
        self.assertEqual({a["kind"] for a in al}, {"rechner"})
        self.assertEqual({a["go"] for a in al}, {"Zustand → Überblick → Rechner"})
        self.assertIn({"kind": "rechner", "level": "bad", "go": "Zustand → Überblick → Rechner",
                       "text": "Der Panel-Rechner hat nur noch 0.3 GiB Arbeitsspeicher frei."}, al)
        self.assertEqual(rechnerblick.karte("panel", mono=1009.0)["stufe"], "bad")
        self.assertIn("Auf dem Panel-Rechner sind nur noch 12 GB frei (95 % belegt).", [a["text"] for a in al])
        self.assertTrue(any(a["kind"] == "rechner" for a in health.alerts()))

    def test_no_address_and_no_process_in_a_card(self):
        self.runde(1000.0)
        txt = json.dumps(rechnerblick.fuer_status(now=1000.0, mono=1000.0))
        self.assertNotRegex(txt, r"\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
        self.assertNotIn("pid", txt)
        self.assertNotIn("processes", txt)

    def test_live_shows_the_card_in_numbers(self):
        self.runde(1000.0)
        d = rechnerblick.for_live()
        self.assertEqual(d["panel"], {"cpu": 3.0, "belegt": 7.9 - 7.2, "total": 7.9, "temp": 52.0, "platte": 11.0,
                                      "haenger": 0, "spitze": None})   # no stall (loopwacht.view), nothing measured yet
        self.assertNotIn("modell", d)
        self.assertIn("panelrechner", live.TARGETS)
        self.assertEqual(live._n(7.25, 1), "7,2")
        self.assertEqual(live._n(None), "-")
        self.assertEqual(set(live._sys()), {"cpu", "free", "temp", "hist"})   # this computer only, no GPU

    def test_the_status_shows_this_computers_memory(self):
        import monitor
        s = monitor.system_stats()
        self.assertEqual(s["mem_von"], "hier")
        self.assertGreater(s["mem_total_gib"], 0)


class WerRechnet(unittest.TestCase):
    """„Wer rechnet gerade“ (Dominik 2026-10-18 „1a 2a 3a 4b“): the services' share of the CPU from systemd's counters,
    the panel's parts from its threads, the biggest for the tile, Live and the Steuerzentrale, the strip of 20 minutes."""
    def setUp(self):
        leer()
        self.addCleanup(leer)
        rechner._dienst.clear()
        rechenteile._alt.clear()
        self.addCleanup(rechner._dienst.clear)
        self.addCleanup(rechenteile._alt.clear)

    def cgroup(self, werte):
        d = tempfile.mkdtemp()
        self.addCleanup(__import__("shutil").rmtree, d, True)
        for name, usec in werte.items():
            os.makedirs(os.path.join(d, name))
            with open(os.path.join(d, name, "cpu.stat"), "w") as f:
                f.write(f"usage_usec {usec}\nuser_usec 1\nsystem_usec 1\n")
        return d

    def test_each_service_from_systemds_counters(self):
        d = self.cgroup({"speech-spark-panel.service": 0, "speech-spark-notasr.service": 0, "fremd-dienst.service": 0,
                         "docker-abc.scope": 0, "ssh.service": 0, "speech-spark-nottts.service": 5_000_000})
        self.assertEqual(rechner.dienste_cpu(base=d, now=100.0, kerne=4), {})          # the first round: no baseline
        d2 = self.cgroup({"speech-spark-panel.service": 6_000_000, "speech-spark-notasr.service": 1_200_000,
                          "fremd-dienst.service": 30_000, "docker-abc.scope": 600_000, "ssh.service": 9_000_000,
                          "speech-spark-nottts.service": 100})                            # nottts started again: counts 0
        got = rechner.dienste_cpu(base=d2, now=103.0, kerne=4)
        self.assertEqual(got, {"panel": 50.0, "notasr": 10.0})                        # foreign units count as rest
        self.assertEqual(list(got), ["panel", "notasr"])                              # the biggest first
        self.assertIsNone(rechner.dienste_cpu(base=os.path.join(d, "fehlt")))           # no counters (cgroup v1)

    def test_the_panels_parts_from_its_threads(self):
        self.assertEqual(rechenteile.teil_von("MainThread", haupt=True), "anfragen")
        self.assertEqual(rechenteile.teil_von("asyncio_3"), "anfragen")
        self.assertEqual(rechenteile.teil_von("bg-Mail sortieren"), "bg:Mail sortieren")
        self.assertEqual(rechenteile.teil_von("auslassen"), "auslassen")
        self.assertEqual(rechenteile.teil_von("irgendwas"), "weitere")
        runde = [{("t", 1): ("anfragen", 100), ("t", 2): ("bg:Suchindex", 50), ("p", 9): ("bedeutungssuche", 10)},
                 {("t", 1): ("anfragen", 130), ("t", 2): ("bg:Suchindex", 50), ("p", 9): ("bedeutungssuche", 250),
                  ("t", 3): ("auslassen", 400)}]                                          # a new thread: next round
        self.assertEqual(rechenteile.messen(now=10.0, lesen=lambda: runde[0], kerne=4, hz=100), {})
        self.assertEqual(rechenteile.messen(now=13.0, lesen=lambda: runde[1], kerne=4, hz=100),
                         {"bedeutungssuche": 20.0, "anfragen": 2.5})
        self.assertTrue(all(isinstance(v, int) for v in rechenteile._lesen().values() for v in v[1:]))   # this process

    def test_who_computes_lists_rest_and_parts(self):
        m = messung(cpu=46.0, dienste_cpu={"panel": 39.0, "notasr": 4.0, "schirm": 2.0},
                    teile={"bedeutungssuche": 31.0, "anfragen": 6.0})
        r = rechnerblick.rechnen("panel", m)
        self.assertEqual([(x["id"], x["pct"]) for x in r], [("panel", 39.0), ("notasr", 4.0), ("schirm", 2.0), ("rest", 1.0)])
        self.assertEqual([(x["id"], x["name"], x["pct"]) for x in r[0]["teile"]],
                         [("bedeutungssuche", "Bedeutungssuche", 31.0), ("anfragen", "Anfragen und Seiten", 6.0),
                          ("uebrig", "Kurze Programme und Rest", 2.0)])
        self.assertEqual(rechnerblick.spitze("panel", m), {"id": "panel/bedeutungssuche", "name": "Panel · Bedeutungssuche",
                                                           "en": "Panel · Meaning search", "pct": 31.0})
        self.assertEqual(rechnerblick.spitze("panel", messung(cpu=38.0, dienste_cpu={"notasr": 29.0, "turn": 7.0}))["name"],
                         "Notbetrieb-Erkennung")
        self.assertIsNone(rechnerblick.spitze("panel", messung(cpu=4.0, dienste_cpu={"notasr": rechnerblick.LEERLAUF_PCT - 1})))
        self.assertEqual(rechnerblick.rechnen("panel", messung()), [])                # nothing measured yet
        many = {f"d{i}": 10.0 - i for i in range(9)}
        r = rechnerblick.rechnen("panel", messung(cpu=60.0, dienste_cpu=many))
        self.assertEqual(len(r), rechnerblick.ZEILEN + 1)                               # the others count for the rest
        self.assertEqual(r[-1], {"id": "rest", "name": "System und Rest", "en": "System and rest", "pct": 15.0})

    def test_the_list_stands_still(self):
        """Spiegel-Karten (Dominik 2026-10-20): „wer“ has always ZEILEN lines in the fixed order of DIENST_NAMEN, chosen
        over the last 20 minutes; a service that rests stays at 0 %, a short peak of another does not push it out,
        the rest is always there, the panel's biggest parts go to „darin“. Not measured: empty places, no guess."""
        self.assertEqual(rechnerblick.wer("panel", messung()), {"gemessen": False, "zeilen": [None] * rechnerblick.ZEILEN,
                                                                 "rest": None, "darin": []})
        if True:
            runden = [{"panel": 20.0, "notasr": 3.0, "schirm": 1.0}] * 5 + [{"panel": 9.0, "turn": 30.0}]
            for i, d in enumerate(runden):
                pi = messung(t=50.0 + i, cpu=sum(d.values()) + 2, dienste_cpu=d)
                with mock.patch.object(rechner, "messen", return_value=pi), \
                        mock.patch.object(rechenteile, "messen", return_value={"anfragen": 5.0, "loopwacht": 0.1, "weitere": 2.0, "bg:Suchindex": 1.0}):
                    rechnerblick.probe(now=1000.0 + 3 * i, mono=1000.0 + 3 * i)
            w = rechnerblick.karte("panel", now=1018.0, mono=1018.0)["wer"]
        self.assertTrue(w["gemessen"])
        self.assertEqual(len(w["zeilen"]), rechnerblick.ZEILEN)
        ids = [x and x["id"] for x in w["zeilen"]]
        self.assertEqual(ids, ["panel", "notasr", "turn", "schirm", None, None])           # DIENST_NAMEN order, places kept
        self.assertEqual([x["pct"] for x in w["zeilen"][:4]], [9.0, 0.0, 30.0, 0.0])       # resting: 0, not gone
        self.assertEqual(w["rest"], {"id": "rest", "name": "System und Rest", "en": "System and rest", "pct": 2.0})
        self.assertEqual([x["id"] for x in w["darin"]], ["anfragen", "weitere", "bg:Suchindex"])   # the DARIN biggest
        many = {f"d{i}": 10.0 - i for i in range(9)}
        rechnerblick._verlauf["panel"].clear()
        w = rechnerblick.wer("panel", messung(cpu=60.0, dienste_cpu=many))
        self.assertEqual([x["id"] for x in w["zeilen"]], [f"d{i}" for i in range(rechnerblick.ZEILEN)])
        self.assertEqual(w["rest"]["pct"], 15.0)
        self.assertEqual(w["darin"], [])                                                # no parts measured

    def test_the_strip_keeps_who_worked_most(self):
        if True:
            for i, (pct, teile) in enumerate([(1.0, {}), (30.0, {"anfragen": 25.0}), (40.0, {"bg:Suchindex": 35.0})]):
                pi = messung(t=50.0 + i, cpu=pct + 2, dienste_cpu={"panel": pct})
                with mock.patch.object(rechner, "messen", return_value=pi), mock.patch.object(rechenteile, "messen", return_value=teile):
                    rechnerblick.probe(now=1000.0 + 3 * i, mono=1000.0 + 3 * i)
            k = rechnerblick.karte("panel", now=1006.0, mono=1006.0)
        self.assertEqual(k["kurven"]["top"], [None, "panel/anfragen", "panel/bg:Suchindex"])   # idle grey first
        self.assertEqual(k["namen"], {"panel/anfragen": ["Panel · Anfragen und Seiten", "Panel · Requests and pages"],
                                      "panel/bg:Suchindex": ["Panel · Suchindex", "Panel · Suchindex"]})
        self.assertEqual(k["spitze"]["id"], "panel/bg:Suchindex")
        txt = json.dumps(k)
        self.assertNotIn("pid", txt)
        self.assertNotIn("/proc", txt)

    def test_every_own_service_and_thread_has_a_name(self):
        """Guideline part 5: every speech-spark-<name>.service of install.sh has its name de/en, every fixed thread of
        the panel its part with a name."""
        import re
        units = set(re.findall(r"speech-spark-([a-z][a-z0-9-]*)\.service", helpers.repo_file("install.sh")))
        self.assertTrue(units)
        stumm = {"entwickeln-fw"}   # oneshots that only load firewall rules: never takes CPU worth a line
        self.assertEqual(units - set(rechnerblick.DIENST_NAMEN) - stumm, set())
        for teil in (*rechenteile.THREADS.values(), *rechenteile.PROZESSE.values(), rechenteile.ANFRAGEN, "weitere", "uebrig"):
            self.assertIn(teil, rechnerblick.TEIL_NAMEN)
        for de, en in (*rechnerblick.DIENST_NAMEN.values(), *rechnerblick.TEIL_NAMEN.values()):
            self.assertTrue(de and en)

    def test_live_and_the_screen_name_the_biggest(self):
        sp = {"id": "notasr", "name": "Notbetrieb-Erkennung", "en": "Emergency recognition", "pct": 29.0}
        self.assertEqual(live._spitze(sp), " · am meisten Notbetrieb-Erkennung 29 %")
        self.assertEqual(live._spitze(None), "")
        rechnerblick._letzt["panel"] = messung(cpu=3.0, dienste_cpu={"panel": 2.0})
        self.assertIsNone(rechnerblick.for_live()["panel"]["spitze"])                    # idle: nobody named
        rechnerblick._letzt["panel"] = messung(cpu=38.0, dienste_cpu={"notasr": 29.0})
        self.assertEqual(rechnerblick.for_live()["panel"]["spitze"]["name"], "Notbetrieb-Erkennung")


class Seite(unittest.TestCase):
    def read(self, *p):
        with open(os.path.join(APP, "panel", *p), encoding="utf-8") as f:
            return f.read()

    def test_the_page_has_its_place_and_its_way(self):
        html, js = self.read("static", "index.html"), self.read("static", "js", "admin.js")
        self.assertIn('<h3 class="zsec" id="zrechnerh" hidden>Rechner', html)
        self.assertIn('id="zrechner"', html)
        self.assertIn("function zRechner(R)", js)
        self.assertIn("s.rechner", js)
        self.assertIn("function zRWer(c)", js)            # „Wer rechnet gerade“ with its strip
        self.assertNotIn("ZR_DIENST", js)                 # the services' names come only from rechnerblick.py

