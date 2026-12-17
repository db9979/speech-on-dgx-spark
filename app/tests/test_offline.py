"""Ohne Internet (offline.py, Dominik 2026-10-23: „sind wir komplett offline fähig“).

Wächter against downloads at run time: no loader asks the Hub without being listed (from_pretrained only after an
offline switch, HF_HUB_OFFLINE in the Notbetrieb), a download call sits only where its reason is listed here
(DOWNLOADS), no packages or images are fetched while the Spark runs (only install.sh), and the pages load nothing from
outside. Then the check itself: the SNTP question and its
answer, the time server's address (only a private IPv4 address, the same check as install.sh), the clock rows, one
row per endpoint that is set (answers or not, never its address), the names from outside, the endpoint of the check
(admin only, one journal line with counts, never a name).
No test depends on the wall clock or the network: times and answers are passed in or faked.
"""
import ast
import asyncio
import glob
import io
import json
import os
import re
import socket
import struct
import tempfile
import sys
import threading
import time
import types
import unittest
from contextlib import redirect_stdout
from unittest import mock

from fastapi.testclient import TestClient

from tests import helpers

helpers.start()
import common  # noqa: E402
import offline  # noqa: E402
import panel  # noqa: E402
import parakeet  # noqa: E402
import endpunkte  # noqa: E402

APP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PANEL = os.path.join(APP, "panel")
ADMIN = TestClient(panel.app)
ADMIN.post("/api/login", json={"password": "secret-admin"})

# (file, function) -> why a download may happen there while the Spark runs; any other place is red
DOWNLOADS = {
    ("parakeet.py", "download"): "takes the files from the disk first (local_files_only), fetches only when one is missing",
    ("embed_worker.py", "hole"): "a pinned commit: huggingface_hub answers a file of a commit from the cache without asking",
}


def sources():
    """The Python files that run on the Spark (no tests, no terminal program for other computers)."""
    out = sorted(glob.glob(os.path.join(APP, "*.py")) + glob.glob(os.path.join(PANEL, "*.py")))
    return [f for f in out if os.path.basename(f) != "selftest.py"]


def calls_in_functions(path, names):
    """[(function, line, called name)] of the calls to one of names."""
    tree = ast.parse(open(path, encoding="utf-8").read())
    out = []
    for fn in ast.walk(tree):
        if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for n in ast.walk(fn):
            if isinstance(n, ast.Call):
                f = n.func
                name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
                if name in names:
                    out.append((fn, n.lineno, name))
    return out


class Downloads(unittest.TestCase):
    def test_every_loader_reads_only_its_disk(self):
        """from_pretrained (a question to the Hub that hangs without the internet) only after an offline switch
        (ohne_netz) in the same function; the big models are endpoints now, so none may be left without one."""
        def bad_in(paths):
            bad = []
            for path in paths:
                for fn, line, _ in calls_in_functions(path, {"from_pretrained"}):
                    before = [n for n in ast.walk(fn) if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
                              and n.func.attr == "ohne_netz" and n.lineno < line]
                    if not before:
                        bad.append(f"{os.path.basename(path)}:{line}")
            return bad
        self.assertEqual(bad_in(sources()), [], "from_pretrained without an offline switch before it")
        with tempfile.TemporaryDirectory() as d:          # the rule finds one
            probe = os.path.join(d, "probe.py")
            with open(probe, "w") as f:
                f.write("def a():\n    return X.from_pretrained('m')\n\ndef b():\n    m.ohne_netz()\n    return X.from_pretrained('m')\n")
            self.assertEqual(bad_in([probe]), ["probe.py:2"])

    def test_downloads_only_where_listed(self):
        found = {}
        for path in sources():
            for fn, line, _ in calls_in_functions(path, {"snapshot_download", "hf_hub_download"}):
                found.setdefault((os.path.basename(path), fn.name), line)
        self.assertEqual(sorted(set(found) - set(DOWNLOADS)), [], "a new download at run time: take it from the disk, "
                                                                  "or list it with its reason in DOWNLOADS")
        self.assertEqual(sorted(set(DOWNLOADS) - set(found)), [], "a listed download is gone: take its line away")
        for why in DOWNLOADS.values():
            self.assertGreater(len(why), 20)

    def test_the_notbetrieb_loads_offline(self):
        install = helpers.repo_file("install.sh")
        self.assertRegex(install, r"Environment=HF_HOME=\$VAR/hf HF_HUB_OFFLINE=1 SPEECH_SPARK_NOTASR=1")

    def test_no_packages_or_images_while_running(self):
        """pip, npm and docker pull only in install.sh, never while the Spark runs."""
        rx = re.compile(r"\bpip3?\s+install\b|[\"']pip3?[\"']\s*,\s*[\"']install|\bnpm\s+(install|ci)\b|\bnpx\s|docker\s+pull|[\"']pull[\"']")
        hits = []
        for path in sources() + sorted(glob.glob(os.path.join(APP, "*.sh"))):
            for i, line in enumerate(open(path, encoding="utf-8"), 1):
                if rx.search(line) and not line.lstrip().startswith("#"):
                    hits.append((os.path.basename(path), line.strip()))
        self.assertEqual(hits, [], "fetching packages or images while the Spark runs")

    def test_pages_load_nothing_from_outside(self):
        static = os.path.join(PANEL, "static")
        rx = re.compile(r"<(script|link|img|iframe|audio|video|source)\b[^>]*\b(src|href)=[\"'](https?:)?//|url\(\s*[\"']?(https?:)?//"
                        r"|@import\s+[\"']?(url\()?[\"']?https?:|\bimport\s*\(\s*[\"']https?:|from\s+[\"']https?:")
        bad = []
        for path in glob.glob(os.path.join(static, "**", "*.*"), recursive=True):
            if path.endswith((".html", ".css", ".js")):
                for i, line in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
                    if rx.search(line):
                        bad.append(f"{os.path.relpath(path, static)}:{i}")
        self.assertEqual(bad, [], "a page that loads from outside breaks without the internet")

    def test_the_rule_finds_what_it_should(self):
        rx = re.compile(r"url\(\s*[\"']?(https?:)?//")
        self.assertTrue(rx.search("src:url('https://fonts.example/x.woff2')"))
        self.assertFalse(rx.search("background:url(/static/x.png)"))

    def test_parakeet_takes_the_disk_first(self):
        folder = os.path.join(helpers.TMP, "parakeet-offline")
        os.makedirs(folder, exist_ok=True)
        calls = []

        def snap(repo, revision, allow_patterns, local_files_only=False):
            calls.append(local_files_only)
            return folder
        fake = types.SimpleNamespace(snapshot_download=snap)
        with mock.patch.dict(sys.modules, {"huggingface_hub": fake}):
            self.assertEqual(parakeet.download(), folder)
            self.assertEqual(calls, [True, False], "a file missing: fetched")
            for f in parakeet.FILES:
                open(os.path.join(folder, f), "w").close()
            calls.clear()
            self.assertEqual(parakeet.download(), folder)
            self.assertEqual(calls, [True], "all there: no question to the Hub")


def packet(server_t, li=0, mode=4, stratum=2):
    secs = int(server_t) + offline.NTP_1970
    frac = int((server_t - int(server_t)) * 2 ** 32)
    return bytes([(li << 6) | (4 << 3) | mode, stratum]) + 38 * b"\0" + struct.pack("!II", secs, frac)


class Uhr(unittest.TestCase):
    def test_sntp_answer(self):
        t0, t1 = 1_800_000_000.0, 1_800_000_000.2
        self.assertEqual(offline.sntp_answer(packet(t0 + 5.1), t0, t1), (5.0, 200))
        self.assertEqual(offline.sntp_answer(packet(t0 - 3.0), t0, t1)[0], -3.1)
        self.assertIsNone(offline.sntp_answer(packet(t0, li=3), t0, t1), "the server has no time itself")
        self.assertIsNone(offline.sntp_answer(packet(t0, stratum=0), t0, t1), "kiss of death")
        self.assertIsNone(offline.sntp_answer(packet(t0, mode=3), t0, t1), "no server answer")
        self.assertIsNone(offline.sntp_answer(b"\x24" * 20, t0, t1))

    def test_one_question_to_a_server_here(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        got = []

        def answer():
            data, addr = srv.recvfrom(512)
            got.append(data)
            srv.sendto(packet(time.time() + 4.0), addr)
        th = threading.Thread(target=answer, daemon=True)
        th.start()
        try:
            with mock.patch.object(offline, "NTP_PORT", port):
                ab, ms = offline.sntp("127.0.0.1", wait=5)
        finally:
            th.join(5)
            srv.close()
        self.assertAlmostEqual(ab, 4.0, delta=0.5)
        self.assertGreaterEqual(ms, 0)
        self.assertEqual(len(got[0]), 48)
        self.assertEqual(got[0][0], 0x1b, "client mode, version 3, nothing else sent")
        self.assertEqual(set(got[0][1:]), {0})

    def test_no_answer_is_none(self):
        srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        srv.bind(("127.0.0.1", 0))
        try:
            with mock.patch.object(offline, "NTP_PORT", srv.getsockname()[1]):
                self.assertIsNone(offline.sntp("127.0.0.1", wait=0.2))
        finally:
            srv.close()

    def test_only_a_private_ipv4_address(self):
        for ok in ("192.168.10.1", "192.168.178.1", "10.0.0.2", "172.16.4.1"):
            self.assertEqual(offline.zeitserver(ok), ok)
            self.assertEqual(offline.zeitserver(f" {ok} "), ok)
        for bad in ("", "8.8.8.8", "127.0.0.1", "169.254.1.1", "0.0.0.0", "224.0.0.1", "fritz.box", "192.168.1.1; reboot",
                    "192.168.1.1 8.8.8.8", "999.1.1.1", None, 5, "::1"):
            self.assertEqual(offline.zeitserver(bad), "", bad)

    def test_the_setting_is_checked_like_in_install_sh(self):
        cfg = ADMIN.get("/api/config").json()
        self.addCleanup(lambda: ADMIN.put("/api/config", json=dict(cfg, watch=dict(cfg["watch"], zeitserver=""))))
        for bad in ("8.8.8.8", "fritz.box", "192.168.1.1; reboot"):
            r = ADMIN.put("/api/config", json=dict(cfg, watch=dict(cfg["watch"], zeitserver=bad)))
            self.assertEqual(r.status_code, 400, bad)
        r = ADMIN.put("/api/config", json=dict(cfg, watch=dict(cfg["watch"], zeitserver=" 192.168.10.1 ")))
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(ADMIN.get("/api/config").json()["watch"]["zeitserver"], "192.168.10.1")
        install = helpers.repo_file("install.sh")
        self.assertIn("ZS=$(cfg '.watch.zeitserver // \"\"')", install)
        self.assertIn("a.is_private and not (a.is_loopback or a.is_link_local or a.is_unspecified or a.is_multicast)", install)

    def test_the_clock_rows(self):
        cfg = {"watch": {"zeitserver": "192.168.10.1"}}
        rows = {r["id"]: r for r in offline.uhr_rows(cfg, hier={"ntp": True}, server=(0.4, 3))}
        self.assertEqual([rows[k]["level"] for k in ("uhr", "zeitserver")], ["ok", "ok"])
        self.assertEqual(set(rows), {"uhr", "zeitserver"}, "this computer's clock and the time server, nothing else")
        self.assertIn("192.168.10.1", rows["zeitserver"]["de"])
        self.assertEqual(offline.uhr_rows(cfg, hier={"ntp": True}, server=(5.0, 1))[-1]["level"], "warn")
        self.assertEqual(offline.uhr_rows(cfg, hier={"ntp": True}, server=None)[-1]["level"], "bad")
        self.assertEqual(offline.uhr_rows(cfg, hier={"ntp": False}, server=(0, 1))[0]["level"], "warn")
        none = offline.uhr_rows({"watch": {}}, hier={"ntp": None}, server=None)
        self.assertEqual([r["id"] for r in none], ["zeitserver"], "no reading of this clock: no row for it")
        self.assertEqual(none[0]["way"], "zeit")
        for r in offline.uhr_rows(cfg, hier={"ntp": True}, server=(0.0, 1)):
            self.assertTrue(r["de"] and r["en"])

    def test_common_uhr(self):
        u = common.uhr()
        self.assertEqual(set(u), {"t", "ntp"})
        self.assertIn(u["ntp"], (True, False, None))
        self.assertIsInstance(u["t"], float)


class Endpunkte(unittest.TestCase):
    """One row per endpoint that is set: answers (its last look) or not; never its address or key."""
    def test_rows_of_the_endpoints(self):
        alle = {"llm": {"url": "http://192.168.178.40:8000/v1", "key": "geheim-123"},
                "tts": {"url": "http://192.168.178.41:8880/v1"}}
        st = {"http://192.168.178.40:8000/v1": {"ok": True, "t": 100.0, "ok_t": 100.0, "ms": 12},
              "http://192.168.178.41:8880/v1": {"ok": False, "t": 100.0, "ok_t": 0.0, "ms": None}}
        with mock.patch.object(endpunkte, "eintrag", lambda art: alle.get(art)), \
                mock.patch.dict(endpunkte.STATUS, st, clear=True), \
                mock.patch.object(endpunkte, "weg_url", lambda url, now=None: not st[url]["ok"]):
            rows = offline.endpunkt_rows()
        self.assertEqual([(r["id"], r["level"], r["way"]) for r in rows], [("llm", "ok", "endpunkte"), ("tts", "bad", "endpunkte")])
        text = json.dumps(rows, ensure_ascii=False)
        for bad in ("192.168", "geheim", "8000"):
            self.assertNotIn(bad, text)
        with mock.patch.object(endpunkte, "eintrag", lambda art: None):
            self.assertEqual(offline.endpunkt_rows(), [], "nothing set: no row")


class Check(unittest.TestCase):
    def setUp(self):
        for target, name, value in ((offline, "_where", lambda h: "net"), (offline, "sntp", lambda host, wait=1.5: (0.2, 4))):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def test_admin_only(self):
        self.assertIn(TestClient(panel.app).post("/api/admin/offline/check").status_code, (401, 403))

    def test_rows_counts_and_one_journal_line(self):
        out = io.StringIO()
        with redirect_stdout(out):
            r = ADMIN.post("/api/admin/offline/check", headers={"host": "spark.example.org"})
        self.assertEqual(r.status_code, 200, r.text)
        d = r.json()
        ids = [x["id"] for x in d["rows"]]
        self.assertIn("zeitserver", ids)
        self.assertIn("pause", ids)
        name = next(x for x in d["rows"] if x["id"] == "name")
        self.assertEqual(name["level"], "warn")
        self.assertIn("spark.example.org", name["de"])
        self.assertEqual(sum(d["count"].values()), sum(x["level"] != "info" for x in d["rows"]))
        for x in d["rows"]:
            self.assertIn(x["level"], ("ok", "warn", "bad", "info"))
            self.assertIn(x["way"], ("", "zeit", "endpunkte", "dienste"))
        lines = [ln for ln in out.getvalue().splitlines() if ln.startswith("offline:")]
        self.assertEqual(len(lines), 1)
        self.assertRegex(lines[0], r"^offline: pruefung \| \d+ ok \d+ warnung \d+ fehler \| \d+ ms$")
        self.assertNotIn("example", out.getvalue(), "no name in the journal")

    def test_names(self):
        req = types.SimpleNamespace(headers={"host": "Spark.Example.org:31443", "x-forwarded-host": "a.b.de, x"})
        cfg = {"chat": {"verbund_domain": "own.example.net"}}
        self.assertEqual(offline._names(req, cfg), ["own.example.net", "a.b.de", "spark.example.org"])
        req = types.SimpleNamespace(headers={"host": "192.168.178.20:31080"})
        self.assertEqual(offline._names(req, {"chat": {}}), [], "an address is no name")
        req = types.SimpleNamespace(headers={"host": "spark.local"})
        self.assertEqual(offline._names(req, {"chat": {}}), [])

    def test_a_name_in_the_home_network(self):
        with mock.patch.object(offline, "_where", lambda h: "lan"):
            rows = asyncio.run(offline._addresses(types.SimpleNamespace(headers={"host": "spark.example.org"}), {"chat": {}}))
        self.assertEqual([r["level"] for r in rows], ["ok"])


if __name__ == "__main__":
    unittest.main()
