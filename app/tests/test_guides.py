"""Every service that can be switched on has a guide (static/js/guides.js) and sits in exactly one group."""
import html as html_lib
import os
import re
import unittest

STATIC = os.path.join(os.path.dirname(__file__), "..", "panel", "static")


def read(*p):
    with open(os.path.join(STATIC, *p), encoding="utf-8") as f:
        return f.read()


def guides():
    js = read("js", "guides.js")
    groups = re.findall(r"\['(\w+)','[^']+','[^']+'\]", js[js.index("const GGROUPS"):js.index("const GSECT")])
    body = js[js.index("const GUIDES=["):js.index("// ---------------------------------------------------------------- rendering")]
    out = []
    for chunk in re.split(r"\n\{(?=id:)", body)[1:]:
        g = dict(re.findall(r"\b(id|grp|sw|me):'([^']+)'", chunk.split("\n", 1)[0]))
        g["sections"] = set(re.findall(r"^ (\w+):", chunk, re.M))
        out.append(g)
    return groups, out


class Guides(unittest.TestCase):
    def test_every_switch_has_a_guide(self):
        html = read("index.html")
        feat = html[html.index('id="pane-feat"'):html.index('id="pane-ai"')]
        switches = set(re.findall(r'type="checkbox" id="(chat\.\w+)"', feat))
        self.assertTrue(switches)
        _, gs = guides()
        have = {g.get("sw") for g in gs}
        self.assertEqual(switches - have, set(), "Schalter ohne Anleitung")
        for g in gs:
            if g.get("sw"):
                self.assertIn(f'id="{g["sw"]}"', html, g["id"])

    def test_settings_of_a_switch_sit_below_it(self):
        # guidesFeat moves every block with data-show="<switch>" under that switch; a block for a
        # switch without a guide would stay loose at the top of the page
        html = read("index.html")
        feat = html[html.index('id="pane-feat"'):html.index('id="pane-ai"')]
        _, gs = guides()
        have = {g.get("sw") for g in gs}
        for sw in set(re.findall(r'data-show="([\w.]+)"', feat)):
            self.assertIn(sw, have, f"Einstellungen für {sw} hätten keinen Platz unter einem Schalter")

    def test_every_profile_page_has_a_guide(self):
        me = read("js", "me.js")
        pages = set(re.findall(r"\['(\w+box)',t\(", me[me.index("function meTabs"):]))
        _, gs = guides()
        have = {g.get("me") for g in gs}
        # sign-in, the log, the overview, "Los geht's" and "Mein Zustand" (an overview of the others) are no services
        self.assertEqual(pages - have - {"loginbox", "logbox", "overbox", "gobox", "bgbox"}, set(), "Seiten ohne Anleitung")

    def test_guides_complete_and_grouped(self):
        groups, gs = guides()
        self.assertEqual(len(groups), 8)
        ids = [g["id"] for g in gs]
        self.assertEqual(len(ids), len(set(ids)))
        for g in gs:
            self.assertIn(g.get("grp"), groups, g["id"])
            self.assertEqual(g["sections"] & {"what", "need", "setup", "say", "out", "off", "fix"},
                             {"what", "need", "setup", "say", "out", "off", "fix"}, g["id"])


if __name__ == "__main__":
    unittest.main()


class GuidePlaces(unittest.TestCase):
    """Code review 2026-11-11, point 10: the page of all guides is gone, so every guide needs a place where it is
    read: beside its switch, on its Ich page, or at the element its `at` names."""

    def test_every_guide_has_a_place(self):
        js = read("js", "guides.js")
        html = read("index.html")
        body = js[js.index("const GUIDES=["):js.index("// ---------------------------------------------------------------- rendering")]
        heads = [c.split("\n", 1)[0] for c in re.split(r"\n\{(?=id:)", body)[1:]]
        self.assertGreater(len(heads), 250)
        ats = []
        for h in heads:
            m = dict(re.findall(r"\b(id|sw|me|mep|at):'([^']+)'", h))
            self.assertTrue(m.get("sw") or m.get("me") or m.get("mep") or m.get("at"), m.get("id"))
            if m.get("at"):
                ats.append(m["id"])
                self.assertIn(f'id="{m["at"]}"', html, m["id"])
                self.assertFalse(m.get("sw") or m.get("me"), m["id"])   # one place, not two
        self.assertEqual(sorted(ats), ["apps", "endpunkte", "firmwarehand", "pebble", "siri"])
        # a guide that is no function of its own shows on the page its mep names
        self.assertIn("g.me===id||g.mep===id&&!g.sw", js)
        for gone in ("guidesAll", "guidelist", "goSec('int')"):
            for f in ("guides.js", "find.js", "way.js", "base.js", "coadmin.js", "hilfe.js", "systemupdates.js"):
                self.assertNotIn(gone, read("js", f), f)


class MenuPlaces(unittest.TestCase):
    """The endpoints are a settings page (Einstellungen → Endpunkte, Dominik 2026-12-17); the cloned voices went with
    the model computer; the main menu entry is "Personen und Geräte"."""

    def test_endpoints_under_settings(self):
        html = read("index.html")
        cfg = html[html.index('<section id="cfg">'):html.index('</section>', html.index('<section id="cfg">'))]
        self.assertIn('data-p="end"', cfg)
        self.assertIn('id="pane-end"', cfg)
        self.assertIn('id="epbox"', cfg)
        for gone in ('data-p="voices"', 'id="pane-voices"', 'id="vlist"'):
            self.assertNotIn(gone, html)
        self.assertIn('<i class="ni" data-ni="prof"></i>Personen und Geräte</button>', html)
        self.assertNotIn("'voices'", read("js", "base.js"))
        self.assertIn('<script src="/static/js/endpunkte.js"></script>', html)

    def test_endpoint_page_builds_no_html_from_text(self):
        # addresses, model and voice names come from services in the home network: they go in as text, never as HTML
        js = read("js", "endpunkte.js")
        self.assertNotIn("innerHTML", js)
        self.assertNotIn('onclick="', js)
        self.assertNotIn(".key", js.replace("o.key", ""))   # the page never reads a key, it only sends a new one

    def test_old_menu_paths_are_gone(self):
        for f in ("index.html", "js/guides.js", "js/extras.js", "js/wizard.js", "js/i18n.js", "js/me.js"):
            text = read(*f.split("/"))
            for old in ("Nutzer →", "Users →", "Reiter „Stimmen“", "Profil-Knopf → Stimme →"):
                self.assertNotIn(old, text, f)


class SettingsOrder(unittest.TestCase):
    """V01.0.123: every setting sits below its switch on Funktionen, one name per page, short rows,
    unsaved changes are shown and asked about."""

    def feat(self):
        html = read("index.html")
        return html, html[html.index('id="pane-feat"'):html.index('id="pane-ai"')]

    def test_feature_settings_below_their_switch(self):
        html, feat = self.feat()
        for el, sw in (("chat.search_url", "chat.search"), ("chat.weather_url", "chat.weather"),
                       ("chat.speaker_strictness", "chat.speaker_id")):
            self.assertIn(f'id="{el}"', feat, el)
            block = feat[:feat.index(f'id="{el}"')]
            self.assertEqual(block.rindex('data-show="'), block.rindex(f'data-show="{sw}"'), el)
        self.assertIn('id="chat.tool_thinking"', feat)
        self.assertNotIn('pane-know', html)
        self.assertNotIn('data-p="know"', html)

    def test_one_name_per_page(self):
        html = read("index.html")
        nav = html[html.index('id="cfgnav"'):html.index('</div>', html.index('id="cfgnav"'))]
        names = re.findall(r'data-p="\w+"[^>]*>([^<]+)<', nav)
        self.assertEqual(len(names), len(set(names)))
        for old in (">Assistent<", ">Gespräch<", ">System<", ">Websuche<"):
            self.assertNotIn(old, nav)
        for f in ("index.html", "js/guides.js", "js/extras.js", "js/me.js", "js/i18n.js", "js/chat.js"):
            text = read(*f.split("/"))
            for old in ("Profil-Knopf", "profile button", "Profile button", "Einstellungen → Websuche", "Einstellungen → Assistent"):
                self.assertNotIn(old, text, f)

    def test_feature_rows_are_short_and_translated(self):
        _, feat = self.feat()
        en = read("js", "i18n.js")
        for text in re.findall(r'<div class="lbl"><b>[^<]+</b><span>([^<]+)</span>', feat):
            self.assertLessEqual(len(text), 140, text)
            self.assertIn(json_str(text), en, text)

    def test_unsaved_changes_are_asked(self):
        js = read("js", "admin.js")
        self.assertIn("beforeunload", js)
        self.assertIn("Ungespeicherte Änderungen", js)
        self.assertIn("leaveOk()", js)


def json_str(s):
    import json
    return json.dumps(s, ensure_ascii=False)


class DesignKlar(unittest.TestCase):
    """V01.0.145 design „Klar“: the main menu is Assistent and Ich for oneself, then "Spark verwalten" with
    Zustand, Einstellungen, Profile und Geräte, Einbinden; phones get a bar with the same first entries;
    no help text sends anyone to the old name "Übersicht"."""

    def test_menu_order(self):
        html = read("index.html")
        nav = html[html.index("<nav>"):html.index("</nav>")]
        # V01.0.265 plan „Bedienung gesamt“: Funktionen is its own entry, Einbinden is gone (guides under
        # Funktionen, apps under Personen und Geräte), the search comes first
        # Chats (plan messenger.md) right below the assistant, shown only to profiles that may use them;
        # Kalender and E-Mail (plan kalender-mail.md 1a 2a, V01.0.805, V01.0.809) after Chats, shown only with
        # the calendar or mail function; Listen (plan listen-teilen.md 1a) after E-Mail, shown only with the lists; Offen
        # (plan assistent-zentrale.md 7a) after Listen, shown only with „Alles Offene im Assistenten“; Kontakte
        # (Apple-Stil 6a) after Offen, shown only with Kontakte; Wissensbuch (plan wissensgraph 2a) after Kontakte;
        # Finden (plan such-index 1a) after the Wissensbuch, shown only with „Finden in allen Daten“
        self.assertEqual(re.findall(r'data-s="(\w+)"', nav), ["chat", "chats", "cal", "post", "listen", "offen", "kontakte", "wbuch", "finden", "mappen", "dungeon", "mon", "feat", "prof", "fern", "cfg"])
        self.assertLess(nav.index('id="findbtn"'), nav.index('data-s="chat"'))
        self.assertLess(nav.index('id="navme"'), nav.index("Spark verwalten"))
        self.assertLess(nav.index("Spark verwalten"), nav.index('data-s="mon"'))
        self.assertEqual(re.findall(r'data-m="(\w+)"', html), ["chat", "chats", "me", "mon", "more"])

    def test_no_second_admin_sign_in(self):
        """V01.0.541 (Dominik "A2 B1 C1"): no button "Spark verwalten" for a second admin sign-in any more; a profile
        with an admin role is admin in its own login, the panel password stays reachable only over #admin."""
        html = read("index.html")
        for gone in ('id="loginbtn"', 'id="milogin"', 'id="proflogadmin"', 'id="coadmon"'):
            self.assertNotIn(gone, html)
        css = read("app.css")
        self.assertNotIn("#loginbtn", css)
        self.assertNotIn("mayadm", css)
        start = read("js", "start.js")
        self.assertNotIn("mayadm", start)
        self.assertIn("location.hash==='#admin'", start)
        self.assertNotIn("milogin", read("js", "phone.js"))
        self.assertNotIn("/api/admin/elevate", read("js", "coadmin.js") + read("js", "me.js"))

    def test_no_old_page_name(self):
        for f in ("guides.js", "admin.js", "wizard.js"):
            self.assertNotIn("Übersicht →", read("js", f), f)
        self.assertNotIn("Overview →", read("js", "guides.js"))


class MenuStructure(unittest.TestCase):
    """V01.0.125: settings menu in three blocks, all checks under Übersicht → Prüfen, Einbinden only guides and
    apps, the Ich window starts with an overview and keeps the groups of the Funktionen page."""

    def test_settings_menu_blocks(self):
        html = read("index.html")
        nav = html[html.index('id="cfgnav"'):html.index('</div>\n    <div>', html.index('id="cfgnav"'))]
        # V01.0.207: Assistent (with Endpunkte since 2026-12-17), Sprache (the way of a sentence: hear, speak), Spark; first "Auf einen Blick"
        self.assertEqual(re.findall(r'class="cgrp">([^<]+)<', nav), ["Assistent", "Sprache", "Spark"])
        self.assertEqual(re.findall(r'data-p="(\w+)"', nav), ["start", "feat", "talk", "ai", "end", "asr", "tts", "sec", "sysc", "upd", "bak"])

    def test_checks_in_one_place(self):
        html = read("index.html")
        sec = lambda s: html[html.index(f'<section id="{s}">'):html.index("</section>", html.index(f'<section id="{s}">'))]
        for el in ("livesteps", "qlist", "asrfile", "ttstext"):
            self.assertIn(f'id="{el}"', sec("test"), el)
        upd = html[html.index('id="pane-upd"'):html.index('<section id="chat">')]   # Einstellungen → Update, Sicherung (V01.0.207, split later)
        for el in ("baklist", "updlog", "sysver", "updgo", "bakmove"):
            self.assertIn(f'id="{el}"', upd, el)
        self.assertNotIn('<section id="sys">', html)
        # code review 2026-11-11, point 10: no page of all guides any more (a guide stands at its switch, on its Ich
        # page or at its place, the search opens it there)
        self.assertNotIn('<section id="int">', html)
        self.assertNotIn('id="guidelist"', html)
        self.assertIn('id="int-pebble"', sec("apps"))
        base = read("js", "base.js")
        self.assertIn("['test',t('Prüfen'", base)
        self.assertIn("['apps',t('Apps und Schnittstellen'", base)

    def test_me_pages_follow_the_groups(self):
        me = read("js", "me.js")
        pages = re.findall(r"\['(\w+box)',t\(", me[me.index("function meAll"):me.index("// pages in the same groups")])
        self.assertEqual(pages[0], "overbox")
        groups, gs = guides()
        grp = {g["me"]: g["grp"] for g in gs if g.get("me") and g["id"] != "hands"}
        seen = [grp[p] for p in pages if p in grp]
        order = [g for i, g in enumerate(seen) if i == 0 or seen[i - 1] != g]
        self.assertEqual(len(order), len(set(order)), f"Gruppen im Ich-Fenster zerrissen: {order}")
        self.assertEqual(order, [g for g in groups if g in order], "andere Reihenfolge als auf Funktionen")
        self.assertIn('id="notebox"', read("index.html"))
        self.assertIn("showOver()", me)


SAME_IN_EN = {"Port", "Seed", "Reserve", "Logs", "Text", "Update", "Version", "Backend:", "Engine (vllm-omni)", "Engine (vLLM)", "wav, mp3, m4a, …", "–"}


class BuildingBlocks(unittest.TestCase):
    """V01.0.207: every settings page is built from the same blocks (docs/de/technik.md „Bausteine“): title and one
    sentence, sections as h3.sec, rows with the control on the right (switches, no tick boxes), at most one
    sentence of help per row with the rest behind „Mehr“, „Erweitert“ folded, every text translated."""

    def panes(self):
        html = read("index.html")
        cfg = html[html.index('<section id="cfg">'):html.index('<section id="chat">')]
        parts = re.split(r'(?=<div class="card pane[^"]*" id="pane-)', cfg)[1:]
        return cfg, {re.search(r'id="pane-(\w+)"', p).group(1): p for p in parts}

    def test_every_page_has_title_and_one_sentence(self):
        _, panes = self.panes()
        self.assertEqual(set(panes), {"start", "feat", "ai", "talk", "end", "tts", "asr", "sec", "sysc", "upd", "bak"})
        for name, p in panes.items():
            self.assertRegex(p, r'^<div class="card pane[^"]*" id="pane-\w+"><h2 class="pt">[^<]+</h2><div class="pintro">', name)

    def test_same_controls_everywhere(self):
        cfg, panes = self.panes()
        self.assertNotIn('class="chk"', cfg)                       # switches, not tick boxes
        for name, p in panes.items():
            self.assertNotRegex(p, r'<h2(?! class="pt")', name)     # sections are h3.sec
            self.assertNotRegex(p, r'<h2 class="pt">(?:(?!</h2>).)*</h2>.*<h2 class="pt">', name)
            for m in re.finditer(r'>Erweitert<|>Erweitert ', p):
                self.assertEqual(p[m.start() - 30:m.start()].rsplit("<", 1)[-1], "summary", name)
        # a setting row has its control on the right: label-over-field stays only inside Funktionen details
        for name, p in panes.items():
            if name in ("feat",):
                continue
            self.assertNotRegex(p, r'<label>[^<]+</label><(input|select)', name)

    def test_short_help_and_more(self):
        cfg, panes = self.panes()
        en = read("js", "i18n.js")
        self.assertEqual(cfg.count('class="fh more" hidden'), cfg.count('class="mlink"'))
        for name, p in panes.items():
            if name == "feat":
                continue   # its rows are checked by SettingsOrder
            missing = []
            for b, span in re.findall(r'<div class="lbl"><b>([^<]+)(?:<span class="mtag">[^<]*</span>)?</b><span[^>]*>([^<]*)', p):
                self.assertLessEqual(len(span), 140, span)
                missing += [x for x in (b, html_lib.unescape(span)) if x and x not in SAME_IN_EN and json_str(x) not in en]
            missing += [x.strip() for x in re.findall(r'<h3 class="sec">([^<]+?)\s*(?:<|$)', p) if x.strip() not in SAME_IN_EN and json_str(x.strip()) not in en]
            self.assertEqual(missing, [], f"pane-{name}: ohne Übersetzung in i18n.js")

    def test_zustand_and_einbinden_like_einstellungen(self):
        # V01.0.207: pages of a group sit in a second column (computer) or a list that opens the page (phone)
        base = read("js", "base.js")
        self.assertNotIn("['sys',", base)
        self.assertIn("classList.toggle('hassub'", base)
        self.assertIn("'sublist'", base)
        css = read("app.css")
        self.assertIn("main.hassub>#subnav", css)
        self.assertIn("main.sublist>#subnav", css)
        self.assertIn('id="subback"', read("index.html"))
