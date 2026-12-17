"""Einstellungsseiten neu (plaene/einstellungen-neu.md): one page frame for every settings page. The rows of a section
sit in one box (.sgrp), short fixed choices are segment buttons, the save bar stands at the bottom with one height,
and on phones the face no longer covers the switches. Static checks run everywhere, the browser checks where
Playwright and Chromium exist (container, GitHub "Tests"); no test reads the clock."""
import asyncio
import os
import re
import unittest

from tests import helpers
from tests.test_ui_browser import async_playwright, browser_ok, chromium

STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "panel", "static")


def read(*p):
    with open(os.path.join(STATIC, *p), encoding="utf-8") as f:
        return f.read()


class Static(unittest.TestCase):
    def test_page_frame_is_loaded_after_the_pages(self):
        html = read("index.html")
        self.assertIn('<script src="/static/js/seite.js"></script>', html)
        scripts = re.findall(r'<script src="/static/js/([\w]+)\.js"', html)
        # it groups what guides.js, admin.js and me.js put on the pages, so it comes after them
        for before in ("admin", "me", "guides", "notaus"):
            self.assertLess(scripts.index(before), scripts.index("seite"), before)

    def test_every_menu_page_has_its_symbol(self):
        """One style on every page with a second column (Dominik 2026-10-17: „durchgängigen Style verwenden“): each
        page of Zustand, Funktionen and Personen und Geräte has its symbol (seite.js IC 'z:<id>'), each group of
        Funktionen the symbol of the same group in Ich (MEG); every symbol is a name of icons.js (one source)."""
        base, seite, guides = read("js", "base.js"), read("js", "seite.js"), read("js", "guides.js")
        icons = read("js", "icons.js")
        names = set(re.findall(r"^  ([a-z_]+):'", icons, re.M)) | set(re.findall(r"\b([a-z_]+):'[a-z_]+'", icons[icons.index("Object.entries({"):]))
        for k, n in re.findall(r"'?([a-z:]+)'?:'([a-z_]+)'", seite[seite.index("const IC={"):seite.index("function icon(")]
                                + seite[seite.index("const MEG={"):seite.index("function featGroupIcons")]):
            self.assertIn(n, names, f"seite.js {k}: no symbol „{n}“ in icons.js")
        groups = base[base.index("const GROUPS={"):base.index("const lastSec")]
        for g in ("mon", "feat", "prof"):
            body = groups[groups.index(g + ":["):]
            body = body[:body.index("]],") + 2]
            for page in re.findall(r"\['([a-z]+)',t\(", body):
                self.assertIn(f"'z:{page}':'", seite, f"{g}/{page} without a symbol")
        meg = seite[seite.index("const MEG={"):seite.index("const MEI=")]
        for gid in re.findall(r"\['([a-z]+)','[^']+','[^']+'\]", guides[guides.index("const GGROUPS="):guides.index("const GSECT=")]):
            self.assertRegex(meg, r"\b" + gid + r":'", gid)
        self.assertIn("featGroupIcons();", seite)

    def test_people_list_is_tidy(self):
        """Personen und Geräte as a list like the others (Dominik 2026-10-17 „sieht nicht professionell aus“, since
        Klar 4 the ld- rows): initials on grey, counts in words (no „Gerät(e)“), the setup still open as a dot with a
        word, the whole row opens the person; no table and no names as HTML any more."""
        users = read("js", "users.js")
        rows = users[users.index("function pRow(u)"):users.index("function pOpen(")]
        self.assertIn("ldAva(u.name)", rows)
        self.assertIn("ldSt('warn'", rows)
        self.assertIn("act:()=>pOpen(u.id)", rows)
        self.assertNotIn("Gerät(e)", rows)
        self.assertNotIn("$('proflist').innerHTML", users)
        self.assertNotIn("<tr", users)

    def test_frame_only_changes_the_look(self):
        js = read("js", "seite.js")
        # no new requests, no HTML from data: buttons get their text with textContent
        self.assertNotIn("fetch(", js)
        self.assertNotIn("api(", js)
        self.assertNotRegex(js, r"innerHTML\s*=\s*[^'\"]")
        # lists filled from data (profiles, voices, models) never become segment buttons
        self.assertIn("voice|model", js)
        self.assertIn(".setpane .setrow select", js)

    def test_notaus_key_field_fits_its_row(self):
        # the field was 100 % wide next to its button and pushed it out of the page (V01.0.406)
        html = read("index.html")
        self.assertIn('<div class="ctl full"><input class="wide" id="nakeyname"', html)

    def test_text_fields_in_a_row_say_how_wide(self):
        # „Zeitserver im Heimnetz“ had a bare <input>: 100 % wide beside its text, which shrank to one word per line
        # (V01.1.160); a field directly in a setting row is a short number (num), a wide one (wide) or a switch/slider
        html = read("index.html")
        bare = [m.group(0)[:80] for m in re.finditer(r'<div class="setrow[^"]*"[^>]*><div class="lbl">.*?</div>(<input[^>]*>)', html)
                if not re.search(r'class="[^"]*\b(num|wide)\b|type="(checkbox|range|hidden|radio|file)"', m.group(1))]
        self.assertEqual(bare, [])

    def test_settings_are_where_they_belong(self):
        # plaene/einstellungen-anordnung.md: Update and Sicherung are two pages, the traffic light sits on
        # "Auf einen Blick", "Notaus von selbst" under Notaus, the live overview has its own section under Betrieb
        html = read("index.html")
        def pane(p):
            a = html.index(f'id="pane-{p}"')
            b = html.find('<div class="card pane"', a)
            return html[a:b if b > 0 else len(html)]
        self.assertIn('data-p="bak"', html)
        for el in ('id="bakgo"', 'id="offbox"'):
            self.assertIn(el, pane("bak"))
            self.assertNotIn(el, pane("upd"))
        self.assertIn('id="secglance"', pane("start"))
        self.assertNotIn('id="secglance"', pane("sec"))
        sec = pane("sec")
        self.assertLess(sec.index('<h3 class="sec">Notaus</h3>'), sec.index("notaus_auto"))
        self.assertIn('<h3 class="sec">Live-Übersicht</h3>', pane("sysc"))
        # every page of the menu has its symbol
        js = read("js", "seite.js")
        for p in re.findall(r'<button data-p="(\w+)"', html[html.index('id="cfgnav"'):html.index('id="cfgback"')]):
            self.assertRegex(js, rf"\b{p}:'[a-z_]+'", p)     # a name of icons.js (test_every_menu_page_has_its_symbol)

    def test_feature_groups_match(self):
        # the Funktionen page (guides.js) and the feature register (features.py, Gesperrte Funktionen, the apps) use the
        # same groups in the same order; the technical switches have their own group (Anordnung, Umzug 2)
        import features
        js = read("js", "guides.js")
        keys = re.findall(r"\['(\w+)','[^']+','[^']+'\]", js[js.index("const GGROUPS"):js.index("const GSECT")])
        self.assertEqual(keys, [g for g, _, _ in features.GROUPS])
        speed = {f.key for f in features.FEATURES if f.group == "speed"}
        self.assertEqual(speed, {"toolthink", "routing", "direct", "hoeren", "sofort", "gedkurz", "gleichzeitig", "verlaufkurz", "ack", "vorab", "einordnung", "einordnungpost", "einordnungtest",
                                 "einordnungrat", "einordnungcheck", "unbelegt", "einordnungklage", "weicheabstimmen", "weicheunklar",
                                 "helfer", "helferangriff"})
        for k in speed:
            self.assertIn(f"{{id:'{k}',grp:'speed'", js)

    def test_feature_detail_only_moves_rows(self):
        html = read("index.html")
        scripts = re.findall(r'<script src="/static/js/([\w]+)\.js"', html)
        self.assertLess(scripts.index("who"), scripts.index("fdetail"))
        self.assertLess(scripts.index("guides"), scripts.index("fdetail"))
        js = read("js", "fdetail.js")
        # who may use it: the same endpoints as the table, nothing new
        calls = re.findall(r"api\(`?'?(/api/[\w/]+)", js)
        self.assertTrue(calls)
        self.assertEqual({c.rstrip("/") for c in calls}, {"/api/admin/features"})
        self.assertNotRegex(js, r"innerHTML\s*=\s*[^'\"`]")
        self.assertIn("presetMove", read("js", "admin.js"))


def rules(css, sel):
    """The bodies of every rule whose selector list names sel exactly (comments taken out)."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [b for s, b in re.findall(r"([^{}]+)\{([^{}]*)\}", css) if sel in [x.strip() for x in s.split(",")]]


class Klar5(unittest.TestCase):
    """Redesign Stufe 5 (Konfigurationsseiten, Tafel redesign/a-rechner-einstellung.png): grey grouped sections with
    hairlines, one look for switches, segments and fields, Funktionen as list and detail, a quiet save bar that stands."""

    def test_switch_and_segment_are_quiet(self):
        """The switch is one colour (no gradient), its knob a token; segments and filters lie on --fill, not as pills."""
        css = read("app.css")
        on = rules(css, ".tgl input:checked+i")
        self.assertTrue(on)
        self.assertTrue(all("gradient" not in b for b in on), on)
        self.assertIn("background:var(--on-acc)", "".join(rules(css, ".tgl i::after")))
        for sel in (".segc", ".ffilt"):
            self.assertIn("background:var(--fill)", "".join(rules(css, sel)), sel)

    def test_save_bar_stands_and_says_what_changed(self):
        """The save bar of a settings page always stands at the bottom with one height (nothing jumps when a value
        changes), a changed row gets a dot instead of moving, no dark floating box any more."""
        css = read("app.css")
        bar = "".join(rules(css, "#cfg .pane>.savebar"))
        for part in ("position:sticky", "min-height:var(--h-bar)", "background:var(--bg)"):
            self.assertIn(part, bar)
        self.assertEqual(rules(css, "#cfg .pane>.savebar.dirty"), [])
        dirty = "".join(rules(css, ".setrow.dirtyrow"))
        self.assertNotIn("margin-left", dirty)
        self.assertNotIn("padding-left", dirty)

    def test_list_and_detail_of_functions(self):
        """Wide, the list of Funktionen has the width --list-w and the open function the rest beside it; the page of
        settings is one column of at most --detail-max; the groups carry no shadow."""
        css = read("app.css")
        self.assertIn("var(--list-w)", "".join(rules(css, "#pane-feat.fsplit")))
        self.assertIn("var(--detail-max)", "".join(rules(css, "#cfg .pane:not(#pane-feat)")))
        for sel in (".sgrp", ".fdbody", ".fdin"):
            self.assertNotRegex("".join(rules(css, sel)), r"box-shadow:(?!none)", sel)


class Klar4(unittest.TestCase):
    """Redesign Stufe 4 (Listen-Seiten, Tafel redesign/a-rechner-funktionen.png): Personen und Geräte, Offen and Chats
    as list and detail from one set of building blocks (ld- in app.css, ldRow … in ichteile.js): rows of one height
    with initials or a symbol, the state as a dot with a word, filters as a segment, a quiet empty list with its symbol,
    placeholders of the row's height while loading; the old classes are gone."""

    def test_rows_have_one_height_and_a_quiet_state(self):
        css = read("app.css")
        row = "".join(rules(css, ".ld-row"))
        self.assertIn("min-height:var(--h-item)", row)
        self.assertIn("background:var(--acc)", "".join(rules(css, ".ld-row.on")))
        self.assertIn("background:var(--fill)", "".join(rules(css, ".ld-ico")))
        self.assertIn("border-radius:50%", "".join(rules(css, ".ld-st::before")))
        for kind in ("ok", "warn", "bad"):
            self.assertIn(f"background:var(--{kind})", "".join(rules(css, f".ld-st.{kind}::before")), kind)
        self.assertIn("min-height:var(--h-item)", "".join(rules(css, ".ld-list .lz-sk .lz-r")))
        self.assertIn("flex-direction:column", "".join(rules(css, ".ld-empty")))
        self.assertIn("var(--list-w)", css[css.index(".ld-split.ld-wide"):][:200])
        # one row, one hairline: no own border per row, no shadow in a list
        self.assertNotIn("border-bottom:1px", row)
        self.assertNotRegex("".join(rules(css, ".ld-detail")), r"box-shadow:(?!none)")

    def test_list_pages_use_the_building_blocks(self):
        js = {n: read("js", n) for n in ("users.js", "offen.js", "chats.js", "ichteile.js")}
        for name in ("ldRow", "ldSeg", "ldEmpty", "ldSt", "ldAva", "ldIco", "ldInit"):
            homes = [n for n in os.listdir(os.path.join(STATIC, "js")) if f"window.{name}=" in read("js", n)]
            self.assertEqual(homes, ["ichteile.js"], name)   # one source
        for n in ("users.js", "offen.js"):
            for part in ("ldRow(", "ldSeg(", "ldEmpty("):
                self.assertIn(part, js[n], (n, part))
        self.assertNotIn("icChip(", js["offen.js"])          # a segment, no pills
        self.assertIn("lzSkel(", js["offen.js"])             # placeholders until the first answer
        self.assertIn('class="ld-row', js["chats.js"])
        self.assertIn('class="ld-empty"', js["chats.js"])
        self.assertIn("lzSkel(", js["chats.js"])
        html = read("index.html")
        prof = html[html.index('<section id="prof">'):html.index("</section>", html.index('<section id="prof">'))]
        self.assertNotIn("<table", prof)
        self.assertIn('class="ld-split ld-wide"', prof)

    def test_old_list_classes_are_gone(self):
        css = read("app.css")
        for old in (".cx-row", ".cx-ava", ".cx-mid", ".pchev", ".psetup", ".psbar", ".pcard.split", "#proflist td", ".cic.pav"):
            self.assertNotIn(old, css, old)
        for n in ("chats.js", "users.js", "verbund.js"):
            self.assertNotRegex(read("js", n), r"cx-row|cx-ava|pchev|psetup", n)


@unittest.skipUnless(browser_ok(), "no Playwright/Chromium here")
class Lists(unittest.TestCase):
    """Klar 4 in the browser: the rows stand still and have one height, the open entry sits beside the list on a
    computer and is a page of its own on a phone, an empty list says one sentence under its symbol."""
    @classmethod
    def setUpClass(cls):
        helpers.start()
        helpers.set_config(memory=True, reminders=True, vorgaenge=True, chats=True)
        import chats
        import profiles
        import vorgaenge
        cls.port = helpers._port()
        helpers.serve_panel(cls, cls.port)
        for n in ("Listen", "Listenpartner"):
            try:
                profiles.add_user(n, "4711")
            except Exception:
                pass
        ids = {x["name"]: x["id"] for x in profiles.names()}
        me, other = ids["Listen"], ids["Listenpartner"]
        for u in (me, other):
            profiles.save_settings(u, dict(profiles.settings(u), chats_on=True))
        vorgaenge.put(me, "erinnerung", "erinnerung:klar4a", "Erinnerung: Blumen gießen")
        vorgaenge.put(me, "fuerdich", "fuerdich:klar4b", "Rechnung Stadtwerke", zeile="84,20 €", frist="2099-12-31")
        # a proposal's key as vorgaenge builds it ("vorschlag:NAME:T"): "vorschlag:klar4c" alone broke sweep() for
        # every later test of the part that called vorgaenge.due() (test_gemerkt, test_vorgaenge, V01.1.305)
        vorgaenge.put(me, "vorschlag", "vorschlag:klar4c:0", "Termin eintragen", zeile="Do 9:00")
        if not any(d["name"] == "Klar4 Gerät" for d in profiles._load()["devices"]):
            profiles.add_device("Klar4 Gerät", me)
        cls.cid = chats.open_one(other, me)
        asyncio.run(chats.send(other, cls.cid, "Hallo, kommst du heute?"))

    @classmethod
    def tearDownClass(cls):
        helpers.set_config(vorgaenge=False, chats=False)   # reminders ship on: left as they are

    async def page(self, p, w, h):
        exe = chromium()
        br = await p.chromium.launch(**({"executable_path": exe} if exe else {}))
        ctx = await br.new_context(viewport={"width": w, "height": h}, locale="de-DE", bypass_csp=True)
        pg = await ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        base = f"http://127.0.0.1:{self.port}"
        await pg.goto(base + "/")
        self.assertEqual((await pg.request.post(base + "/api/login", data={"password": "secret-admin"})).status, 200)
        self.assertEqual((await pg.request.post(base + "/api/profile/login", data={"name": "Listen", "pin": "4711"})).status, 200)
        await pg.goto(base + "/")
        await pg.wait_for_function("typeof PROFILE!=='undefined'&&!!PROFILE&&PROFILE.name==='Listen'", timeout=20000)
        await pg.evaluate("document.getElementById('wizmodal')&&(document.getElementById('wizmodal').style.display='none')")
        return br, pg, errors

    HEIGHTS = "(sel=>[...document.querySelectorAll(sel)].filter(r=>r.offsetParent).map(r=>Math.round(r.getBoundingClientRect().height)))"

    async def same_height(self, pg, sel, where):
        hs = await pg.evaluate(self.HEIGHTS + f"({sel!r})")
        self.assertTrue(hs, where)
        self.assertLessEqual(max(hs) - min(hs), 1, (where, hs))
        self.assertTrue(50 <= min(hs) <= 56, (where, hs))   # --h-item (52 px) with room for fonts

    def test_lists_on_a_computer(self):
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 1440, 900)
                try:
                    await pg.evaluate("goSec('prof')")
                    await pg.wait_for_selector("#proflist [data-prow]")
                    await self.same_height(pg, "#proflist .ld-row", "Personen")
                    # height budget (Richtlinie „Höhe“): the page around the rows of people and devices stays small,
                    # whatever the number of profiles other tests made (25 a page)
                    rows = sum(await pg.evaluate(self.HEIGHTS + "('#proflist .ld-row,#devlist .ld-row')"))
                    tall = await pg.evaluate("document.documentElement.scrollHeight")
                    self.assertLess(tall - rows, 1500, f"{tall - rows}px around the rows")
                    # the place of the detail stands before a person is open: opening one moves nothing
                    self.assertTrue(await pg.is_visible("#pside .ld-empty svg"))
                    before = await pg.evaluate("JSON.stringify($('proflist').getBoundingClientRect())")
                    await pg.evaluate("document.querySelector('#proflist [data-prow]').click()")
                    await pg.wait_for_selector("#pside #pdetail .pdet")
                    self.assertEqual(await pg.evaluate("JSON.stringify($('proflist').getBoundingClientRect())"), before)
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#proflist .ld-row.on').length"), 1)
                    # the devices of the profiles shown (25 a page): with the profiles earlier tests of the part made,
                    # "Listen" and its device stood on a later page and the list was empty (V01.1.305)
                    await pg.evaluate("PL.q='Listen';PL.page=0;loadProf()")
                    await pg.wait_for_selector("#devlist .ld-row")
                    await self.same_height(pg, "#devlist .ld-row", "Geräte")
                    self.assertLess(await pg.evaluate("document.querySelector('#pbox').getBoundingClientRect().top+scrollY"), 300)   # the list comes first
                    # Offen: a segment instead of pills, rows of one height, an empty group says so under its symbol
                    await pg.evaluate("goSec('offen')")
                    await pg.wait_for_selector("#vgview .ld-row[data-vg]")
                    self.assertTrue(await pg.is_visible("#vgview .ld-seg"))
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#vgview .ld-chips,#vgview .ic-chip').length"), 0)
                    await self.same_height(pg, "#vgview .ld-row", "Offen")
                    self.assertTrue(await pg.evaluate("[...document.querySelectorAll('#vgview .ld-st')].some(s=>s.textContent.includes('fällig'))"))
                    await pg.evaluate("[...document.querySelectorAll('#vgview .ld-seg button')].find(b=>b.textContent.startsWith('Später')).click()")
                    await pg.wait_for_selector("#vgview .ld-list .ld-empty svg")
                    # Chats: the same rows
                    await pg.evaluate("goSec('chats')")
                    await pg.wait_for_selector(f"#cxlist .ld-row[data-cx='{self.cid}']")
                    await self.same_height(pg, "#cxlist .ld-row", "Chats")
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#cxlist .ld-ava').length>0"), True)
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())

    def test_lists_on_a_phone(self):
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 390, 844)
                try:
                    await pg.evaluate("goSec('offen')")
                    await pg.wait_for_selector("#vgview .ld-row[data-vg]")
                    self.assertFalse(await pg.is_visible("#vgview .vgdet"))   # nothing open: only the list
                    await pg.evaluate("document.querySelector('#vgview .ld-row[data-vg]').click()")
                    await pg.wait_for_selector("#vgview .vgdet .ld-back", state="visible")
                    self.assertFalse(await pg.is_visible("#vgview .ld-list"))
                    await pg.click("#vgview .vgdet .ld-back")
                    await pg.wait_for_selector("#vgview .ld-list", state="visible")
                    for sec in ("offen", "prof", "chats"):
                        await pg.evaluate(f"goSec('{sec}')")
                        await pg.wait_for_timeout(400)
                        self.assertLessEqual(await pg.evaluate("document.documentElement.scrollWidth-innerWidth"), 1, sec)
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())


@unittest.skipUnless(browser_ok(), "no Playwright/Chromium here")
class Frame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        helpers.start()
        helpers.set_config(memory=True, documents=True, search=True, calendar=True, weather=True)
        import panel
        import profiles
        cls.port = helpers._port()
        helpers.serve_panel(cls, cls.port)
        try:
            profiles.add_user("Rahmen", "4711")
        except Exception:
            pass

    async def page(self, p, w, h):
        exe = chromium()
        br = await p.chromium.launch(**({"executable_path": exe} if exe else {}))
        ctx = await br.new_context(viewport={"width": w, "height": h}, locale="de-DE", bypass_csp=True)
        pg = await ctx.new_page()
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        base = f"http://127.0.0.1:{self.port}"
        await pg.goto(base + "/")
        self.assertEqual((await pg.request.post(base + "/api/login", data={"password": "secret-admin"})).status, 200)
        self.assertEqual((await pg.request.post(base + "/api/profile/login", data={"name": "Rahmen", "pin": "4711"})).status, 200)
        await pg.goto(base + "/")
        await pg.wait_for_timeout(800)
        await pg.evaluate("document.getElementById('wizmodal')&&(document.getElementById('wizmodal').style.display='none')")
        return br, pg, errors

    async def panes(self, pg):
        await pg.evaluate("goSec('cfg')")
        await pg.wait_for_function("!!window.lzIdle&&lzIdle()", timeout=20000)   # the settings are there (laden.js)
        return await pg.evaluate("[...document.querySelectorAll('#cfgnav button[data-p]')].map(b=>b.dataset.p).filter(p=>p!=='feat')")

    async def open_pane(self, pg, p_id):
        await pg.evaluate("goSec('cfg')")
        await pg.wait_for_function("!!window.lzIdle&&lzIdle()", timeout=20000)
        await pg.evaluate(f"document.querySelector('#cfgnav button[data-p={p_id}]').click()")
        await pg.wait_for_timeout(250)

    def test_rows_sit_in_boxes(self):
        """Every visible setting row of a settings page is in a box (or in Erweitert), none floats loose on the page."""
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 1280, 900)
                try:
                    for p_id in await self.panes(pg):
                        await self.open_pane(pg, p_id)
                        loose = await pg.evaluate(f"""[...document.querySelectorAll('#pane-{p_id} .setrow')]
                            .filter(r=>r.offsetParent&&!r.closest('.sgrp,details.adv,.sglance')).map(r=>r.textContent.trim().slice(0,40))""")
                        self.assertEqual(loose, [], p_id)
                        boxes = await pg.evaluate(f"document.querySelectorAll('#pane-{p_id} .sgrp').length")
                        self.assertGreater(boxes, 0, p_id)
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())

    def test_text_beside_a_field_keeps_its_width(self):
        """Every setting row at 390, 820 (box narrow beside both menus) and 1440 px: the text keeps at least 120 px
        (or the whole row), no field lies over it and none sticks out of its row or the page (V01.1.160)."""
        check = """(p=>[...document.querySelectorAll('#pane-'+p+' .setrow')].filter(r=>r.offsetParent&&r.closest('.sgrp')).map(r=>{
            const l=r.querySelector(':scope>.lbl');if(!l||!l.querySelector('b'))return null;
            const R=r.getBoundingClientRect(),L=l.getBoundingClientRect(),name=l.querySelector('b').textContent.trim().slice(0,30);
            if(L.width<Math.min(120,R.width-1))return name+': text '+Math.round(L.width)+' px';
            for(const e of r.querySelectorAll(':scope>:not(.lbl)')){if(!e.offsetParent)continue;const b=e.getBoundingClientRect();
              if(!b.width)continue;
              if(b.left<L.right-1&&b.right>L.left+1&&b.top<L.bottom-1&&b.bottom>L.top+1)return name+': field over the text';
              if(b.right>R.right+1||b.left<R.left-1)return name+': field out of the row'}
            return null}).filter(Boolean))"""
        async def go():
            async with async_playwright() as p:
                for w in (390, 820, 1440):
                    br, pg, errors = await self.page(p, w, 900)
                    try:
                        for p_id in await self.panes(pg):
                            await self.open_pane(pg, p_id)
                            await pg.evaluate(f"document.querySelectorAll('#pane-{p_id} details.adv').forEach(d=>d.open=true)")
                            rows = await pg.evaluate(f"document.querySelectorAll('#pane-{p_id} .sgrp .setrow').length")
                            bad = await pg.evaluate(check, p_id)
                            self.assertEqual(bad, [], f"{w} px {p_id} ({rows} rows)")
                        self.assertEqual(errors, [])
                    finally:
                        await br.close()
        asyncio.run(go())

    def test_segments_follow_the_select(self):
        """Empfindlichkeit under Vorgaben: segment buttons; a click sets the select (and marks the page unsaved),
        setting the value from code moves the buttons; the select itself stays for saving."""
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 1280, 900)
                try:
                    await self.open_pane(pg, "talk")
                    await pg.wait_for_timeout(400)
                    sel = await pg.evaluate("(()=>{const s=document.querySelector('#chatdefaults select.segsel');return s&&s.id})()")
                    self.assertTrue(sel, "no segment buttons under Vorgaben")
                    opts = await pg.evaluate(f"[...document.getElementById('{sel}').options].map(o=>o.value)")
                    await pg.evaluate(f"document.getElementById('{sel}').previousElementSibling.querySelectorAll('button')[{len(opts) - 1}].click()")
                    self.assertEqual(await pg.evaluate(f"document.getElementById('{sel}').value"), opts[-1])
                    self.assertTrue(await pg.evaluate("$('pane-talk').classList.contains('dirty')"))
                    self.assertTrue(await pg.evaluate("$('pane-talk').querySelector('.savebar').classList.contains('dirty')"))
                    self.assertTrue(await pg.evaluate("!!$('pane-talk').querySelector('.setrow.dirtyrow')"))
                    await pg.evaluate(f"document.getElementById('{sel}').value='{opts[0]}'")
                    on = await pg.evaluate(f"document.getElementById('{sel}').previousElementSibling.querySelector('button.on').dataset.v")
                    self.assertEqual(on, opts[0])
                    # profile lists (data) stay a select
                    self.assertFalse(await pg.evaluate("$('coadmnotify')&&$('coadmnotify').classList.contains('segsel')"))
                    await pg.evaluate("loadCfg()")
                    await pg.wait_for_timeout(500)
                    self.assertFalse(await pg.evaluate("$('pane-talk').classList.contains('dirty')"))
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())

    def test_save_bar_stands_still(self):
        """Redesign Stufe 5: the save bar of a settings page stands at the bottom with one height before and after a
        change (it no longer appears as a floating box), says what changed, and the changed row does not move
        (a dot in front of its title instead of a line that shifted it). Computer and phone."""
        async def go():
            async with async_playwright() as p:
                for w, h in ((1280, 900), (390, 844)):
                    br, pg, errors = await self.page(p, w, h)
                    try:
                        await self.open_pane(pg, "talk")
                        await pg.wait_for_timeout(400)
                        sel = await pg.evaluate("(()=>{const s=document.querySelector('#chatdefaults select.segsel');return s&&s.id})()")
                        self.assertTrue(sel, w)
                        box = ("(()=>{const b=$('pane-talk').querySelector(':scope>.savebar'),r=document.getElementById('" + sel +
                               "').closest('.setrow').getBoundingClientRect(),c=b.getBoundingClientRect();"
                               "return [getComputedStyle(b).position,Math.round(c.height),Math.round(r.left),Math.round(r.width),Math.round(r.height)]})()")
                        before = await pg.evaluate(box)
                        self.assertEqual(before[0], "sticky", w)
                        await pg.evaluate(f"document.getElementById('{sel}').previousElementSibling.querySelector('button:not(.on)').click()")
                        await pg.wait_for_timeout(100)
                        after = await pg.evaluate(box)
                        self.assertEqual(after, before, f"{w}: the bar or the row moved")
                        self.assertTrue(await pg.is_visible("#pane-talk>.savebar .unsaved"), w)
                        self.assertTrue(await pg.is_visible("#pane-talk>.savebar .undo"), w)
                        await pg.evaluate("loadCfg()")
                        await pg.wait_for_timeout(500)
                        self.assertEqual((await pg.evaluate(box))[:2], before[:2], f"{w}: the bar after discarding")
                        self.assertEqual(errors, [])
                    finally:
                        await br.close()
        asyncio.run(go())

    def test_phone_face_and_title_leave_room(self):
        """Phone (app view): on settings pages the face sits in the top bar, not over a switch or button of the page,
        and the back label never runs into the title."""
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 390, 844)
                try:
                    for p_id in await self.panes(pg):
                        await self.open_pane(pg, p_id)
                        hit = await pg.evaluate(f"""(()=>{{const f=document.querySelector('#fab .fabface');if(!f||!f.offsetParent)return [];
                            const a=f.getBoundingClientRect();
                            return [...document.querySelectorAll('#pane-{p_id} .tgl,#pane-{p_id} button,#pane-{p_id} input,#pane-{p_id} select')]
                              .filter(e=>e.offsetParent).map(e=>[e,e.getBoundingClientRect()])
                              .filter(([e,b])=>b.width&&b.left<a.right&&b.right>a.left&&b.top<a.bottom&&b.bottom>a.top).map(([e])=>e.id||e.textContent.trim())}})()""")
                        self.assertEqual(hit, [], p_id)
                        clash = await pg.evaluate("""(()=>{const b=$('apback'),t=$('aptitle');if(!b||b.hidden||!t.textContent)return 0;
                            return b.querySelector('span').getBoundingClientRect().right-t.getBoundingClientRect().left})()""")
                        self.assertLessEqual(clash, 0, p_id)
                        await pg.evaluate("$('cfgback').click()")
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())


    def test_feature_detail_on_the_right(self):
        """Funktionen on a computer: the open function shows on the right with its settings and "Wer darf es", one at a
        time; closing puts the rows back. The preset of "Rückfrage ohne Weckwort" sits there, not under Vorgaben, and
        saving Funktionen keeps it. On a phone the function opens below its line as before."""
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 1280, 900)
                try:
                    # the way people get there: Funktionen in the sidebar (no settings menu, the page takes the width)
                    await pg.evaluate("goSec('feat')")
                    await pg.wait_for_function("!!window.lzIdle&&lzIdle()", timeout=20000)
                    self.assertGreater(await pg.evaluate("$('pane-feat').getBoundingClientRect().width"), 700)
                    self.assertTrue(await pg.evaluate("$('pane-feat').classList.contains('fsplit')"))
                    # code review 2026-11-11, point 8: no empty right half at the start, the first function of the list is
                    # open (once: closed with × the hint „Funktion antippen“ stands there), its sentence in the list has
                    # two lines, the save bar lies under list and detail
                    await pg.wait_for_function("document.querySelectorAll('#pane-feat .fitem.open').length===1", timeout=20000)
                    self.assertTrue(await pg.evaluate("document.querySelector('#pane-feat .fgrp:not([hidden])>.fitem:not([hidden])').classList.contains('open')"))
                    self.assertFalse(await pg.is_visible("#fdet .fdempty"))
                    self.assertEqual(await pg.evaluate("getComputedStyle(document.querySelector('#pane-feat .fitem:not(.open)>.setrow .lbl>span')).webkitLineClamp"), "2")
                    bar = await pg.evaluate("(()=>{const b=$('pane-feat').querySelector(':scope>.savebar').getBoundingClientRect(),d=$('fdet').getBoundingClientRect();return [b.right,d.right,b.top,$('fdet').firstElementChild.getBoundingClientRect().bottom]})()")
                    self.assertLess(abs(bar[0] - bar[1]), 12, bar)        # as wide as the page, not only the list
                    self.assertLessEqual(bar[3], bar[2] + 1, bar)        # the detail ends above the bar
                    await pg.click("#fdet .fdx")
                    await pg.wait_for_selector("#fdet .fdempty", timeout=20000)
                    await pg.set_viewport_size({"width": 1300, "height": 900})   # a new width opens nothing again
                    await pg.wait_for_timeout(300)
                    self.assertTrue(await pg.is_visible("#fdet .fdempty"))
                    await pg.evaluate("featOpen($('chat.search').closest('.fitem'),true)")
                    await pg.wait_for_timeout(400)
                    self.assertTrue(await pg.evaluate("$('fdet').contains($('chat.search_url'))"))
                    self.assertTrue(await pg.is_visible("#chat\\.search_url"))
                    self.assertTrue(await pg.evaluate("!!document.querySelector('#fdet .fwho:not([hidden])')"))
                    # a second one replaces the first, which gets its rows back
                    await pg.evaluate("featOpen($('chat.follow_up').closest('.fitem'),true)")
                    await pg.wait_for_timeout(400)
                    self.assertTrue(await pg.evaluate("$('chat.search').closest('.fitem').contains($('chat.search_url'))"))
                    self.assertFalse(await pg.evaluate("$('chat.search').closest('.fitem').classList.contains('open')"))
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#pane-feat .fitem.open').length"), 1)
                    self.assertTrue(await pg.evaluate("$('fdet').contains($('set_chatdefaults_follow'))"))
                    self.assertFalse(await pg.evaluate("$('pane-talk').contains($('set_chatdefaults_echo'))"))
                    opts = await pg.evaluate("[...$('set_chatdefaults_follow').options].map(o=>o.value)")
                    await pg.evaluate(f"const s=$('set_chatdefaults_follow');s.value='{opts[-1]}';s.dispatchEvent(new Event('change',{{bubbles:true}}))")
                    self.assertTrue(await pg.evaluate("$('pane-feat').classList.contains('dirty')"))
                    await pg.evaluate("$('pane-feat').querySelector('.savebtn').click()")
                    await pg.wait_for_timeout(800)
                    cfg = await pg.evaluate("fetch('/api/config').then(r=>r.json())")
                    self.assertEqual(str(cfg["chat"]["defaults"]["follow"]), opts[-1])
                    await pg.evaluate("loadCfg()")
                    await pg.wait_for_timeout(500)
                    # loaded again (twice): still in the detail, once
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#set_chatdefaults_follow').length"), 1)
                    self.assertTrue(await pg.evaluate("$('pane-feat').contains($('set_chatdefaults_follow'))"))
                    await pg.evaluate("document.querySelector('#fdet .fdx').click()")
                    self.assertTrue(await pg.evaluate("$('chat.follow_up').closest('.fitem').contains($('set_chatdefaults_follow'))"))
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
                br, pg, errors = await self.page(p, 390, 844)
                try:
                    await self.open_pane(pg, "feat")
                    self.assertFalse(await pg.evaluate("$('pane-feat').classList.contains('fsplit')"))
                    await pg.evaluate("featOpen($('chat.search').closest('.fitem'),true)")
                    self.assertTrue(await pg.evaluate("$('chat.search').closest('.fitem').contains($('chat.search_url'))"))
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())

    def test_who_may_use_it_is_one_line(self):
        """Dominik 2026-10-16 option 1: "Wer darf es" in the function's detail is one line („alle Profile“ and who is
        blocked); the profile chips show only after a tap, once for the function. A chip blocks the profile at once
        (the Spark holds it, the line names it), tapped again it lifts the block. On a computer and on a phone."""
        import features
        import profiles
        me = next(u["id"] for u in profiles._load()["users"] if u["name"] == "Rahmen")
        self.addCleanup(helpers.set_config, deny={})

        def denied():
            return {k for k, v in (features.chat_cfg().get("deny") or {}).items() if me in v}

        async def go():
            async with async_playwright() as p:
                for w, h in ((1280, 900), (390, 844)):
                    helpers.set_config(deny={})
                    br, pg, errors = await self.page(p, w, h)
                    try:
                        await self.open_pane(pg, "feat")
                        await pg.evaluate("featOpen($('chat.weather').closest('.fitem'),true)")
                        await pg.wait_for_selector(".fwho:not([hidden]) .fwline")
                        line = await pg.text_content(".fwho:not([hidden]) .fwline")
                        self.assertIn("Wer darf es: alle Profile", line)
                        self.assertNotIn("gesperrt:", line)
                        self.assertFalse(await pg.query_selector(".fwho .fwc"), w)   # the chips only after a tap
                        await pg.click(".fwho:not([hidden]) .fwline .wlink")
                        chip = ".fwho:not([hidden]) .fwc[aria-label^='Wetter – Rahmen']"
                        await pg.wait_for_selector(chip)
                        await pg.click(chip)
                        await pg.wait_for_function("(document.querySelector('.fwho:not([hidden]) .fwblk')||{}).textContent==='gesperrt: Rahmen'",
                                                   timeout=10000)
                        self.assertEqual(denied(), {"weather"}, w)
                        await pg.click(chip)
                        await pg.wait_for_function("!document.querySelector('.fwho:not([hidden]) .fwblk')", timeout=10000)
                        self.assertEqual(denied(), set(), w)
                        await pg.click(".fwho:not([hidden]) .fwline .wlink")     # Fertig: the chips fold away again
                        await pg.wait_for_function("!document.querySelector('.fwho .fwc')", timeout=10000)
                        over = await pg.evaluate("document.documentElement.scrollWidth-window.innerWidth")
                        self.assertLessEqual(over, 1, w)
                        self.assertEqual(errors, [])
                    finally:
                        await br.close()
        asyncio.run(go())

    def test_me_is_a_page_with_sections(self):
        """Ich → Gespräch: no tabs, the groups one below the other in boxes, no switch for what the admin releases (it
        works at once), what the admin switched off collected at the bottom; symbols in the column, no "Schließen"."""
        helpers.set_config(routing=True, telegram=False, wiki=False)
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 1280, 900)
                try:
                    await pg.evaluate("openMe('setbox')")
                    await pg.wait_for_selector("#setform details.megrp>summary")
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#setform .ptabs').length"), 0)
                    # Code-Prüfung D9: every group folds, only the first is open, the summary names what is inside
                    heads = await pg.evaluate("[...document.querySelectorAll('#setform details.megrp')].filter(d=>!d.hidden).map(d=>[d.querySelector(':scope>summary').firstChild.textContent,d.open,d.querySelector(':scope>summary>span').textContent])")
                    self.assertEqual([h[0] for h in heads[:2]], ["Zuhören", "Antwort"])
                    self.assertEqual([h[1] for h in heads], [True] + [False] * (len(heads) - 1))
                    self.assertTrue(all(h[2] for h in heads), heads)
                    self.assertEqual(await pg.evaluate("[...document.querySelectorAll('#setform .setrow')].filter(r=>!r.closest('details')).length"), 0)
                    # a jump to a row in a folded group unfolds it (way.js wayOpen, as Sprung-Links and the search do)
                    self.assertIs(await pg.evaluate("(()=>{const r=$('set_setform_length').closest('.setrow');const d=r.closest('details.megrp');if(d.open)return 'open';wayOpen(r);return d.open&&r.getBoundingClientRect().height>0})()"), True)
                    loose = await pg.evaluate("[...document.querySelectorAll('#setform .setrow')].filter(r=>!r.closest('.sgrp')).length")
                    self.assertEqual(loose, 0)
                    # Freigabe vereinfachen (Dominik 2026-10-13): what the admin releases works at once, so Ich has
                    # no switch for it any more (Gezielte Werkzeugwahl, Wikipedia direkt); an empty group stays hidden
                    gone = await pg.evaluate("[!!$('set_setform_route'),!!$('set_setform_wiki_on'),!!$('set_setform_chats_on')]")
                    self.assertEqual(gone, [False, False, False])
                    self.assertFalse(await pg.evaluate("[...document.querySelectorAll('#setform details.mefold')].some(d=>!d.hidden&&!d.querySelector('.setrow'))"))
                    # what the admin switched off stays visible, locked, in the box at the bottom, with its reason
                    locked = await pg.evaluate("[...document.querySelectorAll('#setform .setrow.locked')].map(r=>[!!r.closest('details.melockrows'),!!r.querySelector('em.why'),[...r.querySelectorAll('input,select,textarea')].every(e=>e.disabled)])")
                    self.assertTrue(all(x == [True, True, True] for x in locked), locked)
                    self.assertTrue(await pg.evaluate("[...document.querySelectorAll('#ptabs button[data-t]')].every(b=>b.querySelector('.cic'))"))
                    self.assertFalse(await pg.is_visible("#profclose"))
                    self.assertEqual(await pg.text_content("#mepage"), "Gespräch")
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        try:
            asyncio.run(go())
        finally:
            helpers.set_config(routing=False)

    def test_people_list_and_detail_and_app_tiles(self):
        """Personen und Geräte: wide, the open person sits beside the list (with the space for uploads); narrow it
        opens as a page of its own with „‹ Personen“ (Klar 4). Apps und Schnittstellen: a tile per app, one opens over the full width, the function
        tiles show their switch."""
        async def go():
            async with async_playwright() as p:
                br, pg, errors = await self.page(p, 1280, 900)
                try:
                    await pg.evaluate("goSec('prof')")
                    await pg.wait_for_selector("#proflist [data-prow]")
                    await pg.evaluate("document.querySelector('#proflist [data-prow]').click()")
                    await pg.wait_for_selector("#pside #pdetail .pdet")
                    self.assertTrue(await pg.evaluate("!!$('pside').querySelector('#pquota')"))
                    # beside the list, not below it
                    side = await pg.evaluate("[$('proflist').getBoundingClientRect().right,$('pside').getBoundingClientRect().left]")
                    self.assertLessEqual(side[0], side[1])
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#proflist #pdetail').length"), 0)
                    await pg.evaluate("goSec('apps')")
                    await pg.wait_for_selector(".atile[data-sw] .atstate")
                    n = await pg.evaluate("document.querySelectorAll('#apps .atile').length")
                    self.assertGreaterEqual(n, 5)   # the speech services' own addresses, curl and Python went with the model computer (V01.1.540)
                    self.assertFalse(await pg.is_visible("#int-pebble"))
                    tall = await pg.evaluate("document.documentElement.scrollHeight")
                    self.assertLess(tall, 1500)   # was about 4000 px
                    await pg.evaluate("$('int-pebble').closest('.atile').querySelector('.atbtn').click()")
                    self.assertTrue(await pg.is_visible("#int-pebble"))
                    self.assertEqual(await pg.evaluate("document.querySelectorAll('#apps .atile.open').length"), 1)
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
                br, pg, errors = await self.page(p, 390, 844)
                try:
                    await pg.evaluate("goSec('prof')")
                    await pg.wait_for_selector("#proflist [data-prow]")
                    await pg.evaluate("document.querySelector('#proflist [data-prow]').click()")
                    await pg.wait_for_selector("#pside #pdetail .pdet")
                    # a phone opens the person as a page: the list goes, „‹ Personen“ brings it back
                    self.assertFalse(await pg.is_visible("#proflist"))
                    await pg.click("#pside .ld-back")
                    await pg.wait_for_selector("#proflist [data-prow]", state="visible")
                    self.assertEqual(errors, [])
                finally:
                    await br.close()
        asyncio.run(go())

if __name__ == "__main__":
    unittest.main()
