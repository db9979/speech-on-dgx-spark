"""Zustand → Technik, Knoten-Seiten: the pages of the guard, middleware and access
(waechter, middleware, zugang, sicherheit). Rules and placeholders as in technik_seiten.py; the engine and the order are in technik_knoten.py."""
from technik_seiten import S

SEITEN = {
    "waechter": {
        "stand": "b1503b6f5b",
        "bezug": {
            "notaus.AUTO": ["s4"], "netguard.allowed": ["s3", "s7", "s8"], "netguard.resolve": ["s2"],
            "netguard._Transport": ["s10", "s11"], "netguard._Capped": ["s11"], "netguard.same_site": ["s10"],
            "netguard.own_addresses": ["s3"], "netguard.model_addresses": ["s3"], "netguard.own_service": ["s3"], "netguard.IMAP4_SSL": ["s9"], "notaus.watch": ["s2"],
            "live.outgoing": ["s2"], "regeln": ["s6", "s8"], "regel:immer": ["s3", "s4", "s7"],
            "netguard.hole_oeffentlich": ["s1", "s12"], "netguard.oeffentlich": ["s6"], "netguard.WEITER": ["s12"],
            "netproxy.Proxy": ["s1", "s9"], "ytquelle.erlaubt": ["s1"],
        },
        "kurz": ("Der Wächter entscheidet bei jeder Verbindung, die ein Werkzeug nach außen aufbaut, ob sie sein darf: "
                 "Webseiten aus der Suche, Kalender, Kontakte, Mail, Home Assistant, NAS und MCP-Dienste. "
                 "Er prüft die Adresse, die wirklich angefragt wird, nach festen Regeln; das Sprachmodell fragt er nie.",
                 "The guard decides for every connection a tool opens to the outside whether it may happen: web pages "
                 "from search, calendars, contacts, mail, Home Assistant, NAS and MCP services. It checks the address "
                 "that is really asked, by fixed rules; it never asks the language model."),
        "warum": ("Text von draußen (eine Webseite, eine Mail, ein Kalendereintrag) könnte das Sprachmodell dazu "
                  "bringen, Adressen im Heimnetz, Cloud-Metadaten oder die eigenen Dienste des Spark anzufragen "
                  "(SSRF). Der Wächter lässt das gar nicht erst zu, egal was im Text steht.",
                  "Text from outside (a web page, a mail, a calendar entry) could lead the language model to ask "
                  "addresses in the home network, cloud metadata or the Spark's own services (SSRF). The guard does "
                  "not let that happen, whatever the text says."),
        "ablauf": [
            S("s1", "start", ("Werkzeug will nach außen", "A tool wants out"),
              ("netguard.client(Stufe)", "netguard.client(level)"),
              ("Alles, was eine Adresse aus Einstellungen oder aus fremdem Text ansteuert, holt sich seinen Zugang "
               "über netguard.client mit einer Stufe (heute {@netguard_nutzer|anzahl} Module). Feste eigene Dienste wie das Sprachmodell "
               "laufen direkt; welche das sind und warum, steht in netguard.DIRECT_OK, ein Selbsttest hält die Liste "
               "vollständig.",
               "Everything that goes to an address from settings or from outside text gets its access through "
               "netguard.client with a level (today {@netguard_nutzer|anzahl} modules). Fixed own services like the language model go "
               "directly; which ones and why is listed in netguard.DIRECT_OK, a self-test keeps that list complete.")),
            S("s2", "schritt", ("Name einmal auflösen", "Resolve the name once"),
              ("jede Adresse des Namens wird geprüft", "every address of the name is checked"),
              ("resolve() fragt den Namen genau einmal ab. Hat er mehrere Adressen, muss jede erlaubt sein, sonst ist "
               "Schluss.", "resolve() looks the name up exactly once. If it has several addresses, each one must be "
               "allowed, else it stops.")),
            S("s3", "frage", ("Eigener Dienst?", "Own service?"),
              ("Ports {netguard.OWN_PORTS|bereiche} hier", "ports {netguard.OWN_PORTS|bereiche} here"),
              ("Die Ports der eigenen Dienste sind auf dieser Maschine gesperrt: auf Loopback und auf jeder eigenen "
               "Adresse im LAN oder VPN (own_addresses liest sie jede Minute neu). Laufen die Modelle auf einem "
               "anderen Rechner (models.host), sind dort die Ports {netguard.SPARK_PORTS|bereiche} gesperrt "
               "(model_addresses); darunter darf dort ein anderes Programm laufen, etwa Alzeo auf 30001. "
               "Die eine Regel ist own_service.",
               "The ports of the own services are closed on this machine: on loopback and on every own address in "
               "the LAN or VPN (own_addresses reads them again every minute). When the models run on another "
               "computer (models.host), the ports {netguard.SPARK_PORTS|bereiche} are closed there "
               "(model_addresses); below them another program may run there, such as Alzeo on 30001. "
               "The one rule is own_service."),
              ("stop", "ja", ("Gesperrt", "Blocked"))),
            S("s4", "frage", ("Internet und Notaus an?", "Internet and kill switch on?"),
              ("ab Notaus-Stufe {notaus.STAGE.internet} kein Internet", "from kill switch stage {notaus.STAGE.internet} no internet"),
              ("Ist die Adresse öffentlich und der Notaus mindestens auf Stufe {notaus.STAGE.internet}, geht nichts "
               "ins Internet, egal welche Stufe das Werkzeug hat. Das Heimnetz bleibt erreichbar, wie die Stufe es "
               "erlaubt.",
               "If the address is public and the kill switch is at stage {notaus.STAGE.internet} or higher, nothing "
               "goes to the internet, whatever level the tool has. The home network stays reachable as the level "
               "allows."),
              ("stop", "ja", ("Gesperrt (Notaus)", "Blocked (kill switch)"))),
            S("s5", "frage", ("Öffentliche Adresse?", "Public address?"),
              ("im Internet erreichbar", "reachable on the internet"),
              ("Eine öffentliche Adresse ist auf jeder Stufe erlaubt.", "A public address is allowed at every level."),
              ("ok", "ja", "s9")),
            S("s6", "frage", ("Stufe „nur Internet“?", "Level „internet only“?"),
              ("Seiten aus Suchergebnissen", "pages from search results"),
              ("Was aus Suchergebnissen oder Antworten kommt, darf nie ins Heimnetz ({@stufe_public}).",
               "What comes from search results or answers may never go to the home network ({@stufe_public})."),
              ("stop", "ja", ("Gesperrt", "Blocked"))),
            S("s7", "frage", ("Nie erlaubt?", "Never allowed?"),
              ("169.254 · Multicast · reserviert", "169.254 · multicast · reserved"),
              ("Link-lokale Adressen (169.254.x, dort antworten Cloud-Metadaten), Multicast, unbestimmte und "
               "reservierte Adressen sind auf keiner Stufe erlaubt.",
               "Link-local addresses (169.254.x, where cloud metadata answers), multicast, unspecified and reserved "
               "addresses are allowed at no level."),
              ("stop", "ja", ("Gesperrt", "Blocked"))),
            S("s8", "frage", ("Heimnetz erlaubt?", "Home network allowed?"),
              ("Stufe Heimnetz oder Schalter", "level home or switch"),
              ("Home Assistant und andere Dienste im Heimnetz ({@stufe_home}) dürfen immer. Kalender, Kontakte, "
               "Mail und MCP ({@stufe_user}) nur, wenn unter Einstellungen → Sicherheit → Heimnetz-Adressen erlauben "
               "eingeschaltet ist.",
               "Home Assistant and other services in the home network ({@stufe_home}) always may. Calendars, "
               "contacts, mail and MCP ({@stufe_user}) only when Settings → Security → Allow home network addresses "
               "is on."),
              ("stop", "nein", ("Gesperrt", "Blocked"))),
            S("s9", "schritt", ("Verbinden mit genau dieser Adresse", "Connect to exactly this address"),
              ("kein zweites Nachschlagen · TLS prüft den Namen", "no second look-up · TLS checks the name"),
              ("Die Verbindung geht an die geprüfte Adresse, nicht noch einmal an den Namen. Ein zweites Nachschlagen "
               "könnte anders antworten (DNS-Rebinding). Das Zertifikat wird trotzdem für den Namen geprüft.",
               "The connection goes to the checked address, not to the name again. A second look-up could answer "
               "differently (DNS rebinding). The certificate is still checked for the name.")),
            S("s10", "schritt", ("Passwort nur zur eigenen Seite", "Password only to its own site"),
              ("gleicher Name oder Hauptdomain · nie https → http", "same name or parent domain · never https → http"),
              ("Anmeldedaten gehen nur an die Seite, für die sie eingetragen wurden (gleicher Host oder gleiche "
               "Hauptdomain, etwa die CalDAV-Server von icloud.com), nie über http, wenn die Adresse https war.",
               "Login data only goes to the site it was entered for (same host or same parent domain, like the "
               "CalDAV servers of icloud.com), never over http when the address was https.")),
            S("s11", "schritt", ("Antwort höchstens {netguard.MAX_BYTES|mb}", "Answer at most {netguard.MAX_BYTES|mb}"),
              ("auch nach dem Entpacken", "also after unpacking"),
              ("Antworten werden bei {netguard.MAX_BYTES|mb} abgeschnitten, auch nach dem Entpacken von gzip, damit "
               "eine riesige oder gepackte Antwort den Speicher nicht füllt.",
               "Answers are cut at {netguard.MAX_BYTES|mb}, also after unpacking gzip, so a huge or packed answer "
               "cannot fill the memory."),
              ("stop", ("größer", "larger"), ("Abbruch", "Stopped"))),
            S("s12", "ende", ("Antwort ans Werkzeug", "Answer to the tool"),
              ("nur als Daten, nie als Befehl", "as data only, never as a command"),
              ("Das Werkzeug bekommt die Antwort als Daten. Eine Weiterleitung ist eine neue Verbindung und wird "
               "genauso geprüft, ab Schritt 2.",
               "The tool gets the answer as data. A redirect is a new connection and is checked the same way, from "
               "step 2."),
              ("zurueck", ("Weiterleitung", "redirect"), "s2")),
        ],
        "beispiele": [
            (("Webseite aus der Suche", "Web page from search"), ["s1", "s2", "s3", "s4", "s5", "s5!", "s9", "s10", "s11", "s12"],
             ("Erlaubt: verbunden mit der geprüften öffentlichen Adresse.", "Allowed: connected to the checked public address.")),
            (("Home Assistant im Heimnetz", "Home Assistant at home"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "s12"],
             ("Erlaubt: die Stufe Heimnetz darf ins Heimnetz.", "Allowed: the level home may go to the home network.")),
            (("Kalender im Heimnetz, Schalter aus", "Calendar at home, switch off"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s8!"],
             ("Gesperrt: Heimnetz-Adressen sind für Nutzer-Dienste aus.", "Blocked: home network addresses are off for user services.")),
            (("Link auf Cloud-Metadaten", "Link to cloud metadata"), ["s1", "s2", "s3", "s4", "s5", "s6", "s6!"],
             ("Gesperrt: eine Seite aus der Suche darf nie ins Heimnetz, 169.254 nie.", "Blocked: a page from search never goes home, 169.254 never.")),
            (("Notaus an, Wetter abfragen", "Kill switch on, ask weather"), ["s1", "s2", "s3", "s4", "s4!"],
             ("Gesperrt: bei Notaus geht nichts ins Internet.", "Blocked: with the kill switch nothing goes to the internet.")),
        ],
        "regeln": [
            [("Stufe", "Level"), ("Wer sie nutzt (aus dem Code)", "Who uses it (from the code)"), ("Internet", "Internet"), ("Heimnetz", "Home network")],
            [("nur Internet", "internet only"), ("{@stufe_public}", "{@stufe_public}"), "✓", "✕"],
            [("Nutzer", "user"), ("{@stufe_user}", "{@stufe_user}"), "✓", ("nur mit Schalter", "only with switch")],
            [("Heimnetz", "home"), ("{@stufe_home}", "{@stufe_home}"), "✓", "✓"],
            [("je nach Ziel", "by target"), ("{@stufe_wechselnd}", "{@stufe_wechselnd}"), ("wie das Ziel eingestellt ist", "as the target is set"), ""],
            [("immer", "always"), ("alle", "all"), ("✕ bei Notaus", "✕ with kill switch"), ("✕ eigene Dienste, 169.254, Multicast", "✕ own services, 169.254, multicast")],
        ],
        "zahlen": [
            ("{netguard.MAX_BYTES|mb}", ("größte Antwort", "largest answer"), "netguard.MAX_BYTES"),
            ("{netguard.WEITER}", ("Weiterleitungen je Abruf, jede neu geprüft", "redirects per fetch, each checked again"), "netguard.WEITER"),
            ("{netguard.OWN_PORTS|bereiche}", ("gesperrte eigene Ports", "closed own ports"), "netguard.OWN_PORTS"),
            ("{netguard.SPARK_PORTS|bereiche}", ("gesperrte Ports auf dem Modell-Rechner", "closed ports on the model computer"), "netguard.SPARK_PORTS"),
            ("{notaus.AUTO.netguard.0}", ("Sperren in {notaus.AUTO.netguard.1|min} Minuten bis Notaus Stufe 1 (wenn an)",
                                          "blocks in {notaus.AUTO.netguard.1|min} minutes until kill switch stage 1 (if on)"), "notaus.AUTO"),
            ("{notaus.STAGE.internet}", ("Notaus-Stufe ohne Internet", "kill switch stage without internet"), "notaus.STAGE"),
        ],
        "einstellen": [
            ("Einstellungen → Sicherheit → Heimnetz-Adressen erlauben: Kalender, Kontakte, Mail und MCP dürfen auch ins "
             "Heimnetz (Standard aus).",
             "Settings → Security → Allow home network addresses: calendars, contacts, mail and MCP may also go to the "
             "home network (default off)."),
            ("Einstellungen → Sicherheit → Notaus von selbst: viele gesperrte Verbindungen in kurzer Zeit lösen "
             "Notaus Stufe 1 aus (Standard aus).",
             "Settings → Security → Emergency stop by itself: many blocked connections in a short time trigger kill "
             "switch stage 1 (default off)."),
        ],
        "sehen": [
            ("Zustand → Live: eine rote Linie endet mit ✕ an der Wand, mit Adresse und Grund; die Kachel „Wächter "
             "heute“ zählt die Sperren.",
             "Status → Live: a red line ends with ✕ at the wall, with address and reason; the tile „Wächter today“ "
             "counts the blocks."),
            ("Ich → Mein Zustand: ob ein eigener Dienst (Kalender, Mail) antwortet oder die Anmeldung abgelehnt hat.",
             "Me → My status: whether an own service (calendar, mail) answers or refused the login."),
        ],
        "mehr": [
            (("Ein Abruf für Seiten und Dateien", "One fetch for pages and files"), [
                ("Eine Seite oder Datei von einer Adresse holt nur netguard.hole_oeffentlich: die Seiten aus "
                 "Suchergebnissen (chat.page_text), die Webseite aufs reMarkable (über page_text) und Links als "
                 "Dokument. Zuerst der Notaus, dann vor jeder Anfrage netguard.oeffentlich (http oder https, keine "
                 "Zugangsdaten, jede Adresse des Namens öffentlich) und an der Verbindung noch einmal die Stufe nur "
                 "Internet; höchstens {netguard.WEITER} Weiterleitungen, jede neu geprüft, ein fester Browser-Name, "
                 "Inhaltstyp aus einer festen Liste, Größe und Zeit für alles zusammen. Eine Ablehnung ist ein festes "
                 "Wort (netguard.WORTE). Eine geholte HTML-Seite liest seitentext.markdown als Markdown: nur der "
                 "Hauptteil (main, article), ohne Menüs, Cookie-Hinweise und versteckte Teile, Überschriften, Listen "
                 "und Tabellen bleiben, Links und Bilder nur mit ihrem Text, nie mit Adresse.",
                 "A page or file from an address is fetched only by netguard.hole_oeffentlich: the pages of search "
                 "results (chat.page_text), the web page to the reMarkable (through page_text) and links as "
                 "documents. First the kill switch, then before every request netguard.oeffentlich (http or https, no "
                 "login data, every address of the name public) and at the connection once more the level internet "
                 "only; at most {netguard.WEITER} redirects, each checked again, a fixed browser name, content type "
                 "from a fixed list, size and time for all of it. A refusal is a fixed word (netguard.WORTE). A "
                 "fetched HTML page is read as Markdown by seitentext.markdown: only the main part (main, article), "
                 "without menus, cookie notes and hidden parts, headings, lists and tables stay, links and images "
                 "only with their text, never with an address."),
            ]),
            (("Ein Proxy für ein Programm mit eigenem Netz", "A proxy for a program with its own network code"), [
                ("Ein Hilfsprogramm mit eigenem Netz-Code (yt-dlp für YouTube-Links abschreiben) kommt nie direkt "
                 "hinaus: es bekommt nur die Adresse des netguard-Proxys (netproxy.Proxy) dieses einen Laufs, auf "
                 "127.0.0.1 mit einem Einmal-Schlüssel. Der Proxy nimmt nur CONNECT auf Port 443 zu einem Namen der "
                 "festen Liste (ytquelle.erlaubt: youtube.com, youtu.be, youtubei.googleapis.com, i.ytimg.com und die "
                 "Medien-Server *.googlevideo.com), nie eine IP und nie http; jeden Namen löst netguard.resolve mit "
                 "Stufe nur Internet auf (Notaus, nur öffentlich, Live), der Tunnel geht an genau diese Adresse. "
                 "Höchstens {netproxy.TUNNEL_MOST} Tunnel zugleich und eine Byte-Grenze für den ganzen Lauf; jede "
                 "Ablehnung ist ein festes Wort (netproxy.WORTE).",
                 "A helper program with its own network code (yt-dlp for transcribing YouTube links) never goes out "
                 "directly: it gets only the address of the netguard proxy (netproxy.Proxy) of this one run, on "
                 "127.0.0.1 with a one-time key. The proxy takes only CONNECT to port 443 of a name on the fixed list "
                 "(ytquelle.erlaubt: youtube.com, youtu.be, youtubei.googleapis.com, i.ytimg.com and the media "
                 "servers *.googlevideo.com), never an IP and never http; netguard.resolve resolves every name at level "
                 "internet only (kill switch, public only, Live), the tunnel goes to exactly that address. At most "
                 "{netproxy.TUNNEL_MOST} tunnels at once and a byte limit for the whole run; every refusal is a fixed "
                 "word (netproxy.WORTE)."),
            ]),
            (("Wenn gesperrt", "When blocked"), [
                ("Das Werkzeug bekommt statt einer Antwort den Fehler Blocked mit dem Grund; es kommt keine Verbindung zustande.",
                 "Instead of an answer the tool gets the error Blocked with the reason; no connection is made."),
                ("Die Sperre zählt für „Notaus von selbst“: {notaus.AUTO.netguard.0} in {notaus.AUTO.netguard.1|min} "
                 "Minuten heben den Notaus auf Stufe 1, wenn der Schalter an ist. Sperren durch den Notaus selbst und "
                 "Proben des Dienst-Wächters zählen nicht.",
                 "The block counts for „Emergency stop by itself“: {notaus.AUTO.netguard.0} in "
                 "{notaus.AUTO.netguard.1|min} minutes raise the kill switch to stage 1 when the switch is on. Blocks by "
                 "the kill switch itself and probes of the service watch do not count."),
            ]),
        ],
        "code": [
            ("netguard.allowed", ("die Regel: nichts oder der Grund", "the rule: nothing or the reason")),
            ("netguard.own_service", ("ein Dienst des Sparks selbst? hier und auf dem Modell-Rechner", "a service of the Spark itself? here and on the model computer")),
            ("netguard.resolve", ("einmal auflösen, jede Adresse prüfen, Live melden", "resolve once, check every address, tell Live")),
            ("netguard.client", ("der Zugang nach außen für Werkzeuge", "the way out for tools")),
            ("netguard.hole_oeffentlich", ("der eine Abruf einer öffentlichen Seite oder Datei", "the one fetch of a public page or file")),
            ("netguard.oeffentlich", ("Vorprüfung jeder Anfrage: nur öffentlich, ohne Zugangsdaten", "check before every request: public only, no login data")),
            ("netproxy.Proxy", ("der netguard-Proxy für ein Programm mit eigenem Netz: CONNECT 443, feste Liste, resolve", "the netguard proxy for a program with its own network: CONNECT 443, fixed list, resolve")),
            ("ytquelle.erlaubt", ("die feste Host-Liste von yt-dlp", "yt-dlp's fixed host list")),
            ("netguard._Transport", ("Passwort-Schutz, Größengrenze, Ergebnis für Mein Zustand", "password guard, size limit, result for My status")),
            ("netguard._Capped", ("schneidet die Antwort ab, auch entpackt", "cuts the answer, also unpacked")),
            ("netguard.same_site", ("gleiche Seite für Anmeldedaten", "same site for login data")),
            ("netguard.own_addresses", ("alle Adressen dieser Maschine", "every address of this machine")),
            ("netguard.model_addresses", ("die Adressen des Modell-Rechners, wenn er ein anderer ist",
                                          "the model computer's addresses when it is another one")),
            ("netguard.IMAP4_SSL", ("Mail über die geprüfte Adresse", "mail over the checked address")),
            ("notaus.watch", ("zählt Sperren für Notaus von selbst", "counts blocks for the automatic kill switch")),
            ("live.outgoing", ("zeigt jede Entscheidung auf Live", "shows each decision on Live")),
        ],
        "tests": ["test_hardening", "test_notaus", "test_waechter_umgehung", "test_doklink", "test_ytquelle"],
        "heute": [("guard_ok", ("verbunden", "connected")), ("guard_bad", ("gesperrt", "blocked")),
                  ("guard_cut", ("zu groß, abgebrochen", "too large, stopped"))],
    },
    # ------------------------------------------------------------------ middleware (panel.py, notaus.py)
    "middleware": {
        "stand": "ed96f0d82e",
        "bezug": {
            "panel.slow_reads": ["s2"], "panel.emergency": ["s3", "s4"], "notaus.at_home": ["s5"],
            "panel.sessions": ["s7", "s11", "s12"], "guard.same_origin": ["s7"], "panel._may_upload": ["s8"],
            "panel.protect": ["s12"], "regeln": ["s4", "s5", "s6"], "laufend.end_all": ["s6"],
        },
        "kurz": ("Die Middleware ist die Schicht in panel.py, durch die jede HTTP-Anfrage geht, bevor ein Endpunkt sie "
                 "liest: Notaus, fremde Seiten (CSRF), Größe der Anfrage und Update-Sperre. Auf dem Rückweg setzt sie "
                 "Schutz-Kopfzeilen, schreibt Änderungen ins Admin-Protokoll und erneuert Anmeldungen.",
                 "The middleware is the layer in panel.py every HTTP request passes before an endpoint reads it: kill "
                 "switch, foreign pages (CSRF), size of the request and update lock. On the way back it sets "
                 "protective headers, writes changes to the admin log and renews logins."),
        "warum": ("FastAPI liest Datei-, Formular- und JSON-Teile, bevor die Anmeldung eines Endpunkts geprüft wird. "
                  "Ohne diese Schicht könnte jeder mit einem riesigen Upload Speicher oder Platte füllen und bekäme sein "
                  "„nicht angemeldet“ erst danach. Ebenso muss der Notaus greifen, bevor irgendein Endpunkt etwas tut, "
                  "und eine fremde Webseite darf die Cookies des Browsers nie für Änderungen benutzen.",
                  "FastAPI reads file, form and JSON parts before an endpoint checks the login. Without this layer "
                  "anyone could fill memory or disk with a huge upload and would get the „not logged in“ only "
                  "afterwards. Likewise the kill switch must hold before any endpoint does anything, and a foreign web "
                  "page must never use the browser's cookies for changes."),
        "ablauf": [
            S("s1", "start", ("Anfrage kommt an", "A request arrives"),
              ("Browser, Apps, Uhr, Lautsprecher, MCP", "browser, apps, watch, speakers, MCP"),
              ("Jede HTTP-Anfrage an das Panel geht durch diese Schicht, von außen nach innen in der Reihenfolge, in "
               "der Starlette die Middleware stapelt (die zuletzt angemeldete liegt außen). Telegram, „Spark fragen“ "
               "über MCP und die Lautsprecher bauen ihre Frage im Panel selbst und rufen chat.chat direkt auf; deren "
               "äußere Anfrage ist vorher schon hier durchgegangen.",
               "Every HTTP request to the panel passes this layer, from the outside in, in the order Starlette stacks "
               "the middleware (the one added last is outermost). Telegram, „Ask Spark“ over MCP and the speakers "
               "build their question inside the panel and call chat.chat directly; their outer request already "
               "passed here.")),
            S("s2", "schritt", ("Zeit messen", "Start the clock"),
              ("slow_reads, ganz außen", "slow_reads, outermost"),
              ("slow_reads misst die ganze Anfrage. Ein Lesen unter /api/, das länger als {panel.SLOW_READ} s "
               "braucht, wird eine Zeile im Journal, je Route höchstens alle {panel.SLOW_EVERY} s; nur das Muster der "
               "Route und die Zeit, nie die Abfrage oder Namen.",
               "slow_reads times the whole request. A read under /api/ that takes longer than {panel.SLOW_READ} s "
               "becomes one journal line, per route at most every {panel.SLOW_EVERY} s; only the route's pattern and "
               "the time, never the query or names.")),
            S("s3", "frage", ("Mein Notaus für diesen Schlüssel?", "My kill switch for this key?"),
              ("notaus.mine_gate", "notaus.mine_gate"),
              ("Trägt die Anfrage einen Geräteschlüssel und hat dessen Profil seinen eigenen Notaus an, bekommt sie "
               "nichts außer dem Stand des Notaus. Sonst merkt sich das Panel, für welches Profil diese Anfrage "
               "handelt, damit die letzte Abwehr tiefer unten weiß, wessen Aktion es wäre.",
               "If the request carries a device key and that key's profile has its own kill switch on, it gets "
               "nothing but the kill switch state. Otherwise the panel notes which profile this request acts for, so "
               "the last line of defence further down knows whose action it would be."),
              ("stop", "ja", ("Gesperrt (503)", "Blocked (503)"))),
            S("s4", "frage", ("Notaus an?", "Kill switch on?"),
              ("notaus.gate", "notaus.gate"),
              ("Ist der Notaus aus, geht die Anfrage gleich weiter zur Herkunftsprüfung. Die Seite selbst und ihre "
               "Dateien kommen immer durch, damit man den Notaus sehen und aufheben kann.",
               "With the kill switch off the request goes straight on to the origin check. The page itself and its "
               "files always pass, so the kill switch can be seen and lifted."),
              ("ok", "nein", "s7")),
            S("s5", "frage", ("Von außen?", "From outside?"),
              ("nicht im Heimnetz", "not in the home network"),
              ("Im Heimnetz ist nur, wer eine private Adresse hat und nicht über einen Proxy kommt, oder über einen "
               "eingetragenen Proxy (auch sein Docker-Netz), der eine private Adresse meldet, die nicht dieser Rechner, "
               "Loopback oder das Netz des Proxys ist. Ab Notaus-Stufe {notaus.STAGE.aussen} bekommt "
               "alles von außen nur noch die Seite und den Notaus-Stand.",
               "In the home network is only who has a private address and does not come through a proxy, or comes "
               "through a listed proxy (also its Docker network) that reports a private address which is not this "
               "computer, loopback or the proxy's network. From kill switch stage "
               "{notaus.STAGE.aussen} everything from outside only gets the page and the kill switch state."),
              ("stop", "ja", ("Von außen gesperrt (503)", "Blocked from outside (503)"))),
            S("s6", "frage", ("Alles still?", "All quiet?"),
              ("Stufe {notaus.STAGE.gespraech}", "stage {notaus.STAGE.gespraech}"),
              ("In Stufe {notaus.STAGE.gespraech} gehen auch im Heimnetz nur noch Anmelden, das "
               "Aufheben des Notaus und das Lesen von Zustand, Logs und Live durch. Beim Wechsel auf diese Stufe endet "
               "sofort, was gerade spricht (laufend.end_all): jede laufende Antwort in Seite, Apps und Begleiter "
               "(Ereignis „ende“), jedes Telefonat und jede Sitzung von Home Assistant; Lautsprecher und Raum-Modus "
               "schließen. In den Stufen darunter läuft im Heimnetz alles weiter; Aktionen hält das Panel dann tiefer "
               "unten an.",
               "In stage {notaus.STAGE.gespraech} only logins, lifting the kill switch and reading "
               "status, logs and live pass, also at home. Switching to this stage ends at once what is talking right "
               "now (laufend.end_all): every running answer on page, apps and Begleiter (event „ende“), every phone "
               "call and every Home Assistant session; speakers and room mode close. In the stages below everything "
               "at home goes on; the panel then holds actions off further down."),
              ("stop", "ja", ("Alles angehalten (503)", "Everything stopped (503)"))),
            S("s7", "frage", ("Fremde Seite?", "Foreign page?"),
              ("Sec-Fetch-Site oder Origin", "Sec-Fetch-Site or Origin"),
              ("Eine ändernde Anfrage (POST, PUT, PATCH, DELETE), die ein Anmelde-Cookie mitbringt, muss von der "
               "eigenen Seite kommen: der Browser sagt es mit Sec-Fetch-Site, sonst wird Origin mit dem Host "
               "verglichen. Ein anderer Port auf demselben Rechner gilt als fremd. Ohne beide Kopfzeilen ist es kein "
               "Browser (Skripte) und geht durch.",
               "A changing request (POST, PUT, PATCH, DELETE) that carries a login cookie must come from the panel's "
               "own page: the browser says so with Sec-Fetch-Site, else Origin is compared with the host. Another "
               "port on the same machine counts as foreign. With neither header it is not a browser (scripts) and "
               "passes."),
              ("stop", "ja", ("Abgewiesen (403), Eintrag im Admin-Protokoll", "Refused (403), entry in the admin log"))),
            S("s8", "frage", ("Großer Upload ohne Anmeldung?", "Big upload without login?"),
              ("_may_upload", "_may_upload"),
              ("Die Pfade für große Uploads (Sicherungen, Stimmen, Ton, Dokumente, Bilder, Musik, MCP) nehmen nur an, wer "
               "überhaupt angemeldet sein könnte: Admin-Cookie, Profil oder eine Authorization-Zeile. Die Datei "
               "eines anderen Sparks (/api/verbund/blob) nur, wenn Verbund und Dateien an sind und der Absender ein "
               "erlaubter Spark mit bekanntem Schlüssel ist. Die echte Prüfung kommt danach im Endpunkt; hier geht "
               "es nur darum, dass kein Byte eines fremden Uploads gelesen wird.",
               "The paths for big uploads (backups, voices, sound, documents, pictures, music, MCP) only accept someone who "
               "could be logged in at all: admin cookie, profile or an Authorization line. Another Spark's file "
               "(/api/verbund/blob) only when Verbund and files are on and the sender is an allowed Spark with a "
               "known key. The real check comes later in the endpoint; here no byte of a stranger's upload is read."),
              ("stop", "ja", ("Anmeldung nötig (401)", "Login required (401)"))),
            S("s9", "frage", ("Zu groß?", "Too large?"),
              ("common.BodyLimit", "common.BodyLimit"),
              ("Jeder Pfad hat seine Grenze, sonst gilt eine kleine Standardgrenze von zwei MB. Eine zu große "
               "Content-Length wird sofort abgelehnt; beim Lesen zählt BodyLimit zusätzlich mit und bricht ab, sobald "
               "mehr kommt als erlaubt.",
               "Every path has its limit, else a small default of two MB holds. A Content-Length that is too large is "
               "refused at once; while reading, BodyLimit also counts and stops as soon as more arrives than "
               "allowed."),
              ("stop", "ja", ("Zu groß (413)", "Too large (413)"))),
            S("s10", "frage", ("Update läuft?", "Update running?"),
              ("update.update_lock", "update.update_lock"),
              ("Während ein Update läuft, werden Änderungen unter /api/ angehalten. Der Assistent, die Geräte und das "
               "Anmelden bleiben offen (update.UNLOCKED).",
               "While an update runs, changes under /api/ are held. The assistant, the devices and logging in stay "
               "open (update.UNLOCKED)."),
              ("stop", "ja", ("Gesperrt bis zum Ende (423)", "Locked until done (423)"))),
            S("s11", "schritt", ("Endpunkt", "Endpoint"),
              ("Anmeldung, Profil, Rate-Limit", "login, profile, rate limit"),
              ("Erst jetzt liest der Endpunkt die Anfrage und prüft selbst Anmeldung, Profil und Rate-Limit (die "
               "nächste Station, „Anmeldung, Profil“). Ist der Verbrauchszähler an, merkt sich die Anfrage vorher, "
               "für welches Profil sie läuft: was sie die Modelle fragt, zählt für dieses Profil.",
               "Only now the endpoint reads the request and checks login, profile and rate limit itself (the next "
               "box, „Login, profile“). With the usage counter on, the request first notes which profile it runs "
               "for: what it asks the models counts for that profile.")),
            S("s12", "ende", ("Antwort mit Schutz", "Answer with protection"),
              ("Kopfzeilen · Protokoll · Cookies", "headers · log · cookies"),
              ("Jede Antwort bekommt die Schutz-Kopfzeilen (keine fremden Rahmen, strenge Content-Security-Policy, "
               "auf https auch HSTS; mit Fernzugang → Systeme, Knopf „Webdienste“ darf die Seite zusätzlich nur die eigene Tunnel-Tür "
               "einrahmen, fernweb.frame_src), unter /api/ „no-store“. Eine Änderung landet mit wer, Pfad und Status im "
               "Admin-Protokoll, außer gewöhnlicher Nutzung aus guard.QUIET_WHY. Benutzte Anmeldungen werden "
               "erneuert, auf https immer mit Secure.",
               "Every answer gets the protective headers (no foreign frames, a strict Content-Security-Policy, on "
               "https also HSTS; with remote access web services the page may also frame only its own tunnel door, "
               "fernweb.frame_src), under /api/ „no-store“. A change goes into the admin log with who, path and status, "
               "except normal use from guard.QUIET_WHY. Logins in use are renewed, on https always with Secure.")),
        ],
        "beispiele": [
            (("Einstellung im Browser zu Hause", "Setting in the browser at home"),
             ["s1", "s2", "s3", "s4", "s4!", "s7", "s8", "s9", "s10", "s11", "s12"],
             ("Durch: der Endpunkt prüft die Anmeldung, die Änderung steht im Admin-Protokoll.",
              "Passes: the endpoint checks the login, the change is in the admin log.")),
            (("Fremde Webseite schickt ein Formular", "Foreign web page sends a form"),
             ["s1", "s2", "s3", "s4", "s4!", "s7", "s7!"],
             ("Abgewiesen mit 403, bevor ein Endpunkt etwas tut.", "Refused with 403 before any endpoint acts.")),
            (("Notaus Stufe 1, App unterwegs", "Kill switch stage 1, app on the road"),
             ["s1", "s2", "s3", "s4", "s5", "s5!"],
             ("Gesperrt mit 503 und der Stufe; die App zeigt den Notaus.", "Blocked with 503 and the stage; the app shows the kill switch.")),
            (("Großer Upload ohne Anmeldung", "Big upload without login"),
             ["s1", "s2", "s3", "s4", "s4!", "s7", "s8", "s8!"],
             ("Abgewiesen mit 401, kein Byte gelesen.", "Refused with 401, not a byte read.")),
        ],
        "regeln": [
            [("Notaus-Stufe", "Kill switch stage"), ("Von außen", "From outside"), ("Im Heimnetz", "At home")],
            [("aus", "off"), ("alles", "everything"), ("alles", "everything")],
            [("{notaus.STAGE.aussen} und {notaus.STAGE.aktion}", "{notaus.STAGE.aussen} and {notaus.STAGE.aktion}"),
             ("nur die Seite und der Notaus-Stand", "only the page and the kill switch state"),
             ("alles; Aktionen hält das Panel tiefer unten an", "everything; the panel holds actions off further down")],
            [("{notaus.STAGE.gespraech}", "{notaus.STAGE.gespraech}"), ("nur die Seite und der Notaus-Stand", "only the page and the kill switch state"),
             ("Anmelden, Aufheben, Zustand und Logs lesen", "logging in, lifting, reading status and logs")],
        ],
        "zahlen": [
            ("{notaus.STAGE.aussen}", ("Notaus-Stufe, ab der nichts von außen durchkommt", "kill switch stage from which nothing from outside passes"), "notaus.STAGE"),
            ("{notaus.STAGE.gespraech}", ("Notaus-Stufe, in der auch zu Hause fast alles steht", "kill switch stage in which almost everything stops at home too"), "notaus.STAGE"),
            ("{panel.SLOW_READ} s", ("ab hier gilt ein Lesen als langsam", "from here a read counts as slow"), "panel.SLOW_READ"),
            ("{panel.SLOW_EVERY} s", ("höchstens eine Zeile je Route", "at most one line per route"), "panel.SLOW_EVERY"),
        ],
        "einstellen": [
            ("Einstellungen → Sicherheit → Reverse Proxy: nur von diesen Adressen zählt X-Forwarded-For. Das "
             "entscheidet, wer als „im Heimnetz“ gilt und welche Adresse gesperrt wird.",
             "Settings → Security → Reverse proxy: X-Forwarded-For counts only from these addresses. That decides "
             "who counts as „at home“ and which address gets locked."),
            ("Einstellungen → Sicherheit → Notaus von selbst: viele falsche Anmeldungen, MCP-Anfragen oder gesperrte "
             "Verbindungen von außen lösen Notaus Stufe {notaus.STAGE.aussen} aus (Standard aus).",
             "Settings → Security → Emergency stop by itself: many wrong logins, MCP requests or blocked connections "
             "from outside trigger kill switch stage {notaus.STAGE.aussen} (default off)."),
        ],
        "sehen": [
            ("Zustand → Live: unter Ereignisse steht „fremde Seite abgewiesen“; der Notaus erscheint als Banner.",
             "Status → Live: under events it says „foreign page refused“; the kill switch shows as a banner."),
            ("Logs → Admin-Protokoll: jede Änderung mit wer, Pfad und Status, auch abgewiesene fremde Seiten.",
             "Logs → Admin log: every change with who, path and status, also refused foreign pages."),
            ("Zustand → Logs: langsame Lesezugriffe als Zeile „seite: slow GET …“.",
             "Status → Logs: slow reads as a line „seite: slow GET …“."),
        ],
        "mehr": [
            (("Warum diese Reihenfolge", "Why this order"), [
                ("Der Notaus liegt außen: auch eine fremde Seite oder ein zu großer Upload von außen bekommt bei "
                 "Notaus nur die Stufe zu hören.",
                 "The kill switch is outermost: with it on, even a foreign page or an oversized upload from outside only "
                 "hears the stage."),
                ("Die Herkunft kommt vor der Größe: eine fremde Seite wird abgewiesen, ohne dass ihr Inhalt gelesen wird.",
                 "Origin comes before size: a foreign page is refused without its content being read."),
                ("Was der Notaus tief unten anhält (NotausAktiv), wird als klarer Satz mit 503 beantwortet, nie als "
                 "Serverfehler.",
                 "What the kill switch holds off deep down (NotausAktiv) is answered as a plain sentence with 503, "
                 "never as a server error."),
            ]),
        ],
        "code": [
            ("panel.slow_reads", ("misst jede Anfrage", "times every request")),
            ("panel.emergency", ("Notaus vor jedem Endpunkt", "kill switch before any endpoint")),
            ("notaus.mine_gate", ("Mein Notaus für Geräteschlüssel", "my kill switch for device keys")),
            ("notaus.gate", ("was bei welcher Stufe durchkommt", "what passes at which stage")),
            ("notaus.at_home", ("im Heimnetz oder von außen", "at home or from outside")),
            ("laufend.end_all", ("Stufe 3 beendet, was gerade spricht", "stage 3 ends what is talking now")),
            ("panel.sessions", ("fremde Seiten, Protokoll, Cookies erneuern", "foreign pages, log, renew cookies")),
            ("guard.same_origin", ("die Herkunftsregel", "the origin rule")),
            ("panel._may_upload", ("große Uploads nur mit Anmeldung", "big uploads only with a login")),
            ("common.BodyLimit", ("Größengrenze vor dem Lesen", "size limit before reading")),
            ("update.update_lock", ("Änderungen während eines Updates", "changes during an update")),
            ("panel.protect", ("Schutz-Kopfzeilen", "protective headers")),
        ],
        "tests": ["test_hardening", "test_panel", "test_notaus", "test_seiten_laden", "test_abbrechen"],
        "heute": [],
    },

    # ------------------------------------------------------------------ zugang (guard, core, profiles, features)
    "zugang": {
        "stand": "fddde53625",
        "bezug": {
            "guard.MAX_FAILS": ["s2", "s3"], "guard.MAX_NAME_FAILS": ["s2", "s3"], "guard.LOCK_FIRST": ["s2"],
            "guard.DAY_FAILS": ["s2", "s3"], "guard.failed": ["s3"], "guard.succeeded": ["s5"],
            "account.profile_login": ["s3", "s5"], "account.second_step": ["s4"], "core.is_main_admin": ["s6"],
            "profiles._cookie_user": ["s6"], "coadmin.app_why": ["s6"], "features.reason": ["s11"], "regeln": ["s6", "s7"],
            "regel:Gast": ["s8", "s10"],
        },
        "kurz": ("Hier entscheidet das Panel, wer eine Anfrage stellt und was diese Person darf: Anmeldung mit "
                 "Passwort oder PIN (mit Sperre nach Fehlversuchen), Cookie oder Geräteschlüssel, Rate-Limit und die "
                 "Freigaben je Funktion. Das Profil kommt nur aus Cookie, Schlüssel oder dem Panel selbst, nie aus dem "
                 "Text einer Anfrage oder vom Modell.",
                 "Here the panel decides who sends a request and what that person may do: login with password or PIN "
                 "(with a lock after wrong attempts), cookie or device key, rate limit and the release per function. "
                 "The profile comes only from the cookie, the key or the panel itself, never from a request's text or "
                 "from the model."),
        "warum": ("Der Spark ist über das Heimnetz und oft über einen Proxy aus dem Internet erreichbar. Ohne Sperre "
                  "ließe sich eine PIN durchprobieren, ohne Rate-Limit könnte eine Seite oder ein Skript die GPU für "
                  "sich nehmen, und ohne feste Bindung an ein Profil könnte eine Anfrage sich als jemand anderes "
                  "ausgeben.",
                  "The Spark is reachable in the home network and often through a proxy from the internet. Without a "
                  "lock a PIN could be guessed, without a rate limit one page or script could take the GPU for itself, "
                  "and without a fixed binding to a profile a request could pretend to be someone else."),
        "ablauf": [
            S("s1", "start", ("Anmelden oder fragen", "Log in or ask"),
              ("/api/login · /api/profile/login · jede Anfrage", "/api/login · /api/profile/login · every request"),
              ("Beim Anmelden bekommt der Browser ein Cookie; Apps, Uhr und Lautsprecher haben stattdessen einen "
               "Geräteschlüssel, Kalender- und Kontakte-Apps (kalenderserver.py, kontaktserver.py) ein App-Passwort, das wie eine PIN sperrt. "
               "Die Schritte 2 bis 5 laufen einmal beim Anmelden, die Schritte ab 6 bei jeder Anfrage.",
               "Logging in gives the browser a cookie; apps, watch and speakers have a device key instead, calendar and "
               "contacts apps (kalenderserver.py, kontaktserver.py) an app password that locks like a PIN. Steps 2 to "
               "5 run once when logging in, the steps from 6 on with every request.")),
            S("s2", "frage", ("Gesperrt?", "Locked?"),
              ("guard.check", "guard.check"),
              ("Gesperrt wird je Adresse und je Name (oder Admin-Passwort). Die Sperre eines Namens gilt nicht für "
               "einen Browser, der sich mit diesem Namen schon angemeldet hat (Cookie speech_known, gespeichert wird "
               "nur sein Hash). So kann ein Fremder durch Raten den Besitzer nicht aussperren.",
               "Locks are kept per address and per name (or the admin password). A name's lock does not hold for a "
               "browser that logged in to that name before (cookie speech_known, only its hash is kept). So a "
               "stranger guessing cannot lock the owner out."),
              ("stop", "ja", ("Zu viele Fehlversuche (429)", "Too many wrong attempts (429)"))),
            S("s3", "frage", ("Passwort oder PIN richtig?", "Password or PIN right?"),
              ("PBKDF2 · {core.ROUNDS} Runden", "PBKDF2 · {core.ROUNDS} rounds"),
              ("Geprüft wird in einem eigenen Thread. Ein unbekannter Name kostet dieselbe Arbeit wie eine falsche "
               "PIN, die Antwort ist dieselbe. Ein Fehlversuch wartet eine Sekunde, zählt für die Sperre und, wenn er "
               "von außen kommt, für „Notaus von selbst“.",
               "The check runs in its own thread. An unknown name costs the same work as a wrong PIN, the answer is "
               "the same. A wrong attempt waits a second, counts for the lock and, when it comes from outside, for "
               "„Emergency stop by itself“."),
              ("stop", "nein", ("Abgewiesen (401)", "Refused (401)"))),
            S("s4", "frage", ("Zweiter Schritt?", "Second step?"),
              ("Code oder Passkey", "code or passkey"),
              ("Hat das Profil (oder der Admin) den zweiten Schritt an und ist der Browser nicht als vertraut "
               "eingetragen, kommt als Nächstes der Code aus der App oder ein Passkey. Ein falscher Code zählt wie eine "
               "falsche PIN.",
               "If the profile (or the admin) has the second step on and the browser is not trusted, the code from "
               "the app or a passkey comes next. A wrong code counts like a wrong PIN."),
              ("info", "ja", ("Code oder Passkey, dann weiter", "code or passkey, then on"))),
            S("s5", "schritt", ("Cookie setzen", "Set the cookie"),
              ("signiert · Sitzungsliste", "signed · list of sessions"),
              ("Der Zähler der Adresse wird gelöscht; Fehlversuche Fremder für den Namen zählen weiter. Das "
               "Profil-Cookie ist signiert und steht in der Liste der angemeldeten Browser; es gilt höchstens "
               "{profiles.SESSION_DAYS} Tage ohne Nutzung und wird erneuert, solange es benutzt wird. Das Admin-Cookie "
               "ist mit Passwort, einem eigenen Schlüssel dieses Spark und dem zweiten Schritt signiert. War der "
               "zweite Schritt dabei (Code, Passkey oder vertrauter Browser), trägt die Sitzung sein Zeichen: nur "
               "dann zählt eine Admin-Rolle des Profils, ohne eigene Admin-Anmeldung. Danach liest das Panel "
               "Kalender und Mails des Profils im Hintergrund vorab (vorwaermen.py, höchstens alle "
               "{vorwaermen.WARM_AGAIN} Sekunden), damit seine Seiten sofort aufgehen. Ist die Art des Browsers neu "
               "für das Profil, bekommen seine Geräte einen Hinweis (anmeldehinweis.py, höchstens "
               "{anmeldehinweis.MAX_DAY} am Tag).",
               "The address's counter is cleared; strangers' wrong attempts for the name keep counting. The profile "
               "cookie is signed and stands in the list of signed-in browsers; it holds at most "
               "{profiles.SESSION_DAYS} days without use and is renewed while used. The admin cookie is signed with "
               "the password, a key of this Spark only and the second step. When the second step was part of it "
               "(code, passkey or a trusted browser) the session carries its mark: only then does a profile's "
               "admin role count, without an admin sign-in of its own. Then the panel reads the profile's calendars "
               "and mail ahead in the background (vorwaermen.py, at most every {vorwaermen.WARM_AGAIN} seconds), so "
               "its pages open at once. When the kind of browser is new for the profile, its devices get a note "
               "(anmeldehinweis.py, at most {anmeldehinweis.MAX_DAY} a day).")),
            S("s6", "schritt", ("Profil bestimmen", "Find the profile"),
              ("profiles.current", "profiles.current"),
              ("Zuerst, was nur das Panel selbst setzt (Telegram, „Spark fragen“ über MCP), dann der Geräteschlüssel "
               "(nur sein Hash ist gespeichert), dann das Cookie: Signatur, Alter, Sitzung noch in der Liste und nicht "
               "abgemeldet. Der Schlüssel der eigenen iPhone-App zählt für eine Admin-Rolle nur, wenn er nach dem "
               "zweiten Schritt angelegt oder einmal mit Code oder Passkey in der App an ihn gebunden wurde; sonst "
               "nennt das Panel den Grund als festes Wort (key_older, no_mfa, not_admin, app_off, notaus).",
               "First what only the panel itself sets (Telegram, „Ask Spark“ over MCP), then the device key (only its "
               "hash is stored), then the cookie: signature, age, session still in the list and not logged out. The "
               "own iPhone app's key counts for an admin role only when it was made after the second step or bound "
               "to it once with a code or passkey in the app; otherwise the panel names the reason as a fixed word "
               "(key_older, no_mfa, not_admin, app_off, notaus).")),
            S("s7", "frage", ("Schlüssel für diesen Weg frei?", "Key free for this path?"),
              ("Bereich des Schlüssels", "the key's scope"),
              ("Ein Schlüssel mit Bereich (App, Uhr, Raum, Home Assistant, Schreibhilfe, Begleiter, Terminal) reicht nur für "
               "seine eigenen Pfade und nur, solange Admin und Profil die Funktion anhaben. Ist sie gerade aus oder "
               "hat das Profil seinen eigenen Notaus an, antwortet das Panel mit 503 statt 401, damit die App ihre "
               "Kopplung behält.",
               "A key with a scope (app, watch, room, Home Assistant, writing help, companion, terminal) only reaches its own "
               "paths and only while the admin and the profile have the function on. If it is off right now or the "
               "profile has its own kill switch on, the panel answers 503 instead of 401, so the app keeps its "
               "pairing."),
              ("stop", "nein", ("Kein Profil (401 oder 503)", "No profile (401 or 503)"))),
            S("s8", "frage", ("Ohne Profil und Gastzugang aus?", "No profile and guest access off?"),
              ("core.assistant", "core.assistant"),
              ("Ohne Profil kommt nur durch, wer der Admin ist (Cookie oder HTTP Basic, dessen Fehlversuche wie auf "
               "der Anmeldeseite zählen), oder wenn der Admin den Assistenten ohne Passwort freigegeben hat. Gäste "
               "bekommen dann nur Frage und Antwort.",
               "Without a profile only the admin passes (cookie or HTTP Basic, whose wrong attempts count like on the "
               "login page), or anybody when the admin opened the assistant without password. Guests then only get "
               "question and answer."),
              ("stop", "ja", ("Anmeldung nötig (401)", "Login required (401)"))),
            S("s9", "frage", ("Zu viele Anfragen?", "Too many requests?"),
              ("guard.limit", "guard.limit"),
              ("Je Profil, sonst je Adresse, zählt das Panel die Anfragen der letzten Minute: im Chat "
               "{guard.RATE.chat.1} für ein Profil oder den Admin, {guard.RATE.chat.0} für einen Gast. Ein Weg mit eigenem "
               "Sitzungsschlüssel (Spontanhilfe) zählt nach dem richtigen Schlüssel je Sitzung, nicht je Adresse: von "
               "außen haben alle die Adresse des Reverse-Proxys; ebenso zählt das Sprachmodell per API (/v1) je Schlüssel, Admin-Profile "
               "ohne Grenze. Retry-After nennt die echten Sekunden bis zum nächsten Versuch.",
               "Per profile, else per address, the panel counts the requests of the last minute: in the chat "
               "{guard.RATE.chat.1} for a profile or the admin, {guard.RATE.chat.0} for a guest. A way with its own "
               "session key (spontaneous help) counts per session after the right key, not per address: from outside "
               "everyone has the reverse proxy's address; the language model by API (/v1) counts per key the same way, admin profiles "
               "without a limit. Retry-After gives the real seconds until the next try."),
              ("stop", "ja", ("Bitte kurz warten (429)", "Please wait a moment (429)"))),
            S("s10", "frage", ("Gast, alle Plätze belegt?", "Guest, all places taken?"),
              ("guard.Slot", "guard.Slot"),
              ("Gäste teilen sich {guard.BUSY.chat} gleichzeitige Plätze im Chat. Ein Platz, den niemand freigibt, "
               "gilt nach {guard.Slot.SLOT_MAX|min} Minuten wieder als frei.",
               "Guests share {guard.BUSY.chat} places at once in the chat. A place nobody frees counts as free again "
               "after {guard.Slot.SLOT_MAX|min} minutes."),
              ("stop", "ja", ("Assistent beschäftigt (429)", "Assistant busy (429)"))),
            S("s11", "schritt", ("Freigabe je Funktion", "Release per function"),
              ("features.allowed", "features.allowed"),
              ("Für jede Funktion fragt das Panel in fester Reihenfolge: Schalter des Admins (und der Funktion, auf "
               "der sie aufbaut), Gast (bekommt nie eine), vom Admin für das Profil gesperrt, eigener Wunsch des "
               "Profils, zweiter Schritt nötig. Gelesen wird bei jeder Anfrage neu, eine Änderung gilt also sofort.",
               "For every function the panel asks in a fixed order: the admin's switch (and the one of the function "
               "it builds on), guest (never gets one), blocked by the admin for the profile, the profile's own wish, "
               "second step needed. It is read anew with every request, so a change holds at once.")),
            S("s12", "ende", ("Weiter zur Vorbereitung", "On to preparing"),
              ("nur die Profil-ID geht weiter", "only the profile id goes on"),
              ("Die Anfrage geht mit ihrem Profil (oder als Gast) an chat_turn.prepare. Die Sprache bekommt Vorrang "
               "vor Hintergrundarbeit, und die anderen offenen Seiten des Profils sehen „antwortet gerade“.",
               "The request goes on with its profile (or as a guest) to chat_turn.prepare. Speech gets priority over "
               "background work, and the profile's other open pages see „answering“.")),
        ],
        "beispiele": [
            (("Anmeldung mit PIN", "Login with PIN"), ["s1", "s2", "s3", "s4", "s5"],
             ("Angemeldet: der Browser hat ein signiertes Cookie.", "Logged in: the browser has a signed cookie.")),
            (("Admin-Profil meldet sich mit Code an", "Admin profile signs in with its code"), ["s1", "s2", "s3", "s4", "s5"],
             ("Angemeldet und gleich Admin: die Sitzung trägt das Zeichen des zweiten Schritts.",
              "Signed in and admin at once: the session carries the second step's mark.")),
            (("Fremder rät eine PIN", "Stranger guesses a PIN"), ["s1", "s2", "s3", "s3!"],
             ("Abgewiesen; nach {guard.MAX_FAILS} Fehlversuchen ist die Adresse gesperrt.",
              "Refused; after {guard.MAX_FAILS} wrong attempts the address is locked.")),
            (("Frage aus der iPhone-App", "Question from the iPhone app"),
             ["s1", "s6", "s7", "s8", "s9", "s10", "s11", "s12"],
             ("Durch: Profil aus dem Geräteschlüssel, Freigaben je Funktion.", "Passes: profile from the device key, releases per function.")),
            (("Gast, Gastzugang aus", "Guest, guest access off"), ["s1", "s6", "s7", "s8", "s8!"],
             ("Abgewiesen mit 401: ohne Profil kein Assistent.", "Refused with 401: no assistant without a profile.")),
        ],
        "regeln": [
            [("Weg hinein", "Way in"), ("Wie geprüft", "How checked"), ("Was er erreicht", "What it reaches")],
            [("Browser mit Profil", "Browser with profile"), ("signiertes Cookie, Sitzung in der Liste", "signed cookie, session in the list"),
             ("alles des Profils", "everything of the profile")],
            [("Admin", "Admin"), ("Passwort-Cookie oder HTTP Basic", "password cookie or HTTP Basic"),
             ("Admin-Seiten; HTTP Basic nur ohne zweiten Schritt", "admin pages; HTTP Basic only without a second step")],
            [("Profil mit Admin-Rolle", "Profile with an admin role"),
             ("Cookie mit Zeichen des zweiten Schritts; App-Schlüssel von danach oder einmal mit Code in der App bestätigt "
              "(sonst ein festes Wort als Grund)",
              "cookie with the second step's mark; an app key made after it or confirmed once with a code in the app "
              "(otherwise a fixed word as the reason)"),
             ("Admin-Seiten seiner Rolle; nur „Schutz ändern“ fragt den Code", "the admin pages of its role; only „change protection“ asks for the code")],
            [("Geräteschlüssel ohne Bereich", "Device key without scope"), ("Hash des Schlüssels", "hash of the key"),
             ("Assistent des Profils, keine Verbindungen oder Sicherheit ändern", "the profile's assistant, no changes to connections or security")],
            [("Geräteschlüssel mit Bereich", "Device key with scope"), ("Hash, Pfad, Schalter", "hash, path, switch"),
             ("nur die Pfade seines Bereichs", "only the paths of its scope")],
            [("Gast", "Guest"), ("nur mit Assistent ohne Passwort", "only with assistant without password"),
             ("Frage und Antwort, kein Werkzeug", "question and answer, no tool")],
        ],
        "zahlen": [
            ("{guard.MAX_FAILS}", ("Fehlversuche je Adresse in {guard.WINDOW|min} Minuten bis zur Sperre",
                                   "wrong attempts per address in {guard.WINDOW|min} minutes until the lock"), "guard.MAX_FAILS"),
            ("{guard.MAX_NAME_FAILS}", ("Fehlversuche je Name in {guard.WINDOW|min} Minuten bis zur Sperre",
                                        "wrong attempts per name in {guard.WINDOW|min} minutes until the lock"), "guard.MAX_NAME_FAILS"),
            ("{guard.LOCK_FIRST} s", ("erste Sperre, jede weitere doppelt so lang bis {guard.LOCK_MAX|min} Minuten",
                                      "first lock, each further one twice as long up to {guard.LOCK_MAX|min} minutes"), "guard.LOCK_FIRST"),
            ("{guard.DAY_FAILS}", ("Fehlversuche je Name in 24 Stunden höchstens", "wrong attempts per name in 24 hours at most"), "guard.DAY_FAILS"),
            ("{guard.RATE.chat.1}", ("Chat-Anfragen je Minute für ein Profil", "chat requests per minute for a profile"), "guard.RATE"),
            ("{guard.BUSY.chat}", ("gleichzeitige Plätze für Gäste", "places at once for guests"), "guard.BUSY"),
            ("{profiles.SESSION_DAYS}", ("Tage höchstens für eine Anmeldung im Browser", "days at most for a sign-in in the browser"), "profiles.SESSION_DAYS"),
        ],
        "einstellen": [
            ("Einstellungen → Sicherheit → Assistent ohne Passwort: Gäste dürfen fragen (Standard aus).",
             "Settings → Security → Assistant without password: guests may ask (default off)."),
            ("Einstellungen → Sicherheit → Anmeldung im Browser: wie viele Tage ohne Nutzung ein Profil angemeldet bleibt.",
             "Settings → Security → Sign-in in the browser: how many days without use a profile stays signed in."),
            ("Personen und Geräte → Gesperrte Funktionen: eine Funktion für einzelne Profile sperren.",
             "People and devices → Blocked functions: block a function for single profiles."),
            ("Ich → Sicherheit: der zweite Schritt eines Profils.", "Me → Security: a profile's second step."),
        ],
        "sehen": [
            ("Zustand → Live: unter Eingang angenommene Zugriffe aus dem Internet und abgewiesene Anmeldungen.",
             "Status → Live: under Eingang accepted access from the internet and refused logins."),
            ("Logs → Admin-Protokoll: Anmeldungen, Fehlversuche und Sperren.", "Logs → Admin log: logins, wrong attempts and locks."),
            ("Ich → Sicherheit: die letzten Anmeldungen des eigenen Profils.", "Me → Security: the latest logins of the own profile."),
        ],
        "mehr": [
            (("Hinter einem Proxy", "Behind a proxy"), [
                ("X-Forwarded-For zählt nur von einem eingetragenen Proxy (oder einem auf dem Spark selbst, solange "
                 "keiner eingetragen ist). Sonst könnte jedes Gerät behaupten, eine andere Adresse zu sein, und die "
                 "Sperre umgehen.",
                 "X-Forwarded-For only counts from a listed proxy (or one on the Spark itself while none is listed). "
                 "Otherwise any device could claim another address and get around the lock."),
                ("Ein Proxy in Docker auf dem Rechner des Panels darf mit seinem Docker-Netz eingetragen werden "
                 "(guard.proxy_entry: nur in 172.16.0.0/12, /16 oder kleiner), ein Heimnetz nie. "
                 "Nennt der Proxy als Absender diesen Rechner selbst, Loopback oder sein eigenes Netz, gilt das als "
                 "„von außen“ (notaus._behind_proxy_home): so sieht er Absender über IPv6 oder einen Tunnel.",
                 "A proxy in Docker on the panel's computer may be listed with its Docker network (guard.proxy_entry: "
                 "only inside 172.16.0.0/12, /16 or smaller), a home network never. When the "
                 "proxy names this computer itself, loopback or its own network as sender, that counts as outside "
                 "(notaus._behind_proxy_home): that is how it sees senders over IPv6 or a tunnel."),
            ]),
            (("Abmelden", "Logging out"), [
                ("Ein abgemeldetes Cookie wird auch auf dem Server ungültig, eine Kopie davon geht nicht mehr. "
                 "Beim Admin gilt das für jede Kopie derselben Anmeldung.",
                 "A logged-out cookie becomes invalid on the server too, a copy of it no longer works. For the admin "
                 "this holds for every copy of the same login."),
            ]),
        ],
        "code": [
            ("guard.check", ("Sperre vor dem Prüfen", "lock before checking")),
            ("guard.failed", ("Fehlversuch zählen, sperren", "count a wrong attempt, lock")),
            ("guard.succeeded", ("Zähler löschen, Browser merken", "clear the counter, remember the browser")),
            ("account.profile_login", ("Anmeldung eines Profils", "a profile's login")),
            ("account.second_step", ("Code oder Passkey", "code or passkey")),
            ("core.is_main_admin", ("Admin per Cookie oder HTTP Basic", "admin by cookie or HTTP Basic")),
            ("coadmin.app_why", ("warum die eigene iPhone-App gerade kein Admin ist", "why the own iPhone app is not admin right now")),
            ("profiles.current", ("das Profil hinter einer Anfrage", "the profile behind a request")),
            ("profiles._cookie_user", ("Cookie prüfen", "check a cookie")),
            ("core.assistant", ("Profil, Gastzugang oder Admin", "profile, guest access or admin")),
            ("guard.limit", ("Rate-Limit je Minute", "rate limit per minute")),
            ("guard.Slot", ("Plätze für Gäste", "places for guests")),
            ("features.reason", ("warum eine Funktion nicht geht", "why a function is not available")),
        ],
        "tests": ["test_panel", "test_features", "test_rechte_sofort", "test_passkey", "test_coadmin"],
        "heute": [("door_in", ("von außen angenommen", "accepted from outside")), ("door_out", ("abgewiesen", "refused"))],
    },

    # ------------------------------------------------------------------ sicherheit (the model as a whole)
    "sicherheit": {
        "stand": "ddf91e1faa",
        "bezug": {
            "features.blocked": ["s5"], "geteilt.put": ["s5"], "mitschreiblink.find": ["s3", "s5"], "core.confirm_code": ["s3", "s8"], "core.CONFIRM_WINDOW": ["s3"], "guard.Slot": ["s3"],
            "notaus.STAGE": ["s2"], "vault.seal": ["s10"], "tarswart.check": ["s3"], "tarswart.COMMANDS": ["s3"], "sysupdate.wunsch_nehmen": ["s3"],
            "netguard.allowed": ["s6"], "chat.LOCKED_OUTSIDE": ["s6"], "chat.LOCKED_AFTER_MAIL": ["s6"], "ausleiten.fremd": ["s6"], "mailansicht.clean": ["s6"],
            "textnorm.defuse": ["s6"], "llm_tor.entschaerft": ["s6"], "regeln": ["s4", "s5"], "profiles._cap": ["s8"],
            "netguard.hole_oeffentlich": ["s6"], "doklink.eigene": ["s6"], "netproxy.Proxy": ["s6"], "ytquelle.befehl": ["s6"],
            "gedaechtnis.offer": ["s8"], "gemerkt.take_back": ["s8"], "profiles.write_own": ["s10"],
            "vorrat.key": ["s10"], "meinedaten.build": ["s10"], "meinedaten.api_export": ["s3"],
            "intent.negated": ["s8"], "intent.forget_ok": ["s8"], "intent.ask_route": ["s8"], "chat.ha_take": ["s8"], "profiles.quelle": ["s8"], "profiles.pending_replaced": ["s8"], "chat.needed": ["s6"],
            "chat.PRIVATE_WORDS": ["s6"], "push.add": ["s5"], "push.drop_login": ["s5"], "intent.EMERGENCY": ["s8"],
        },
        "kurz": ("Wie die Schutzschichten des Spark zusammenspielen. Der Grundsatz: das Sprachmodell schlägt vor, das Panel "
                 "entscheidet. Rechte, Sperren, Handlungen und Grenzen regelt das Panel mit festen Regeln im Code; was von "
                 "außen kommt (Web, Mail, Kalender, Dokumente, Telegram, Home Assistant, Modellausgaben), ist Daten und nie "
                 "ein Befehl. Diese Seite zeigt den Weg einer Frage durch alle Schichten; die einzelnen Kästen haben ihre "
                 "eigenen Seiten.",
                 "How the Spark's layers of protection work together. The principle: the language model proposes, the panel "
                 "decides. Rights, locks, actions and borders are settled by the panel with fixed rules in the code; what comes "
                 "from outside (web, mail, calendar, documents, Telegram, Home Assistant, model output) is data and never a "
                 "command. This page shows one question's way through every layer; the single boxes have their own pages."),
        "warum": ("Ein Sprachmodell lässt sich von Text überreden, den es liest. Darum darf es nichts entscheiden, was Rechte, "
                  "Geld, Geräte oder Daten anderer betrifft. Jede Schicht kann nur einschränken, keine kann freigeben, was "
                  "eine frühere verboten hat (Reihenfolge Rechte, Sperren, Absicht).",
                  "A language model can be talked into things by text it reads. So it may decide nothing that touches rights, "
                  "money, devices or other people's data. Every layer can only narrow, none can allow what an earlier one "
                  "forbade (order: rights, locks, intent)."),
        "ablauf": [
            S("s1", "start", ("Frage oder Auftrag kommt herein", "A question or order comes in"),
              ("Browser, App, Lautsprecher, Telegram, MCP", "browser, app, speaker, Telegram, MCP"),
              ("Im Heimnetz direkt, von unterwegs nur über den Reverse-Proxy mit TLS. Jedes Gerät hat seinen eigenen "
               "Schlüssel oder meldet sich wie im Browser an. Jeder Weg hinein (Panel, Geräteschlüssel, Kalender- und Kontakte-Apps, "
               "MCP, andere Sparks, Wyoming, Telefon, Telegram, die Anker und das Web-Terminal des Fernzugangs, die Seite der Spontanhilfe, "
               "der Abhol-Link von „Alle meine Daten herunterladen“, die Dienste des Modell-Rechners für Spark-Clients) steht mit seinem "
               "Schutz in der Sicherheits-Doku unter „Wege hinein“.",
               "At home directly, on the way only through the reverse proxy with TLS. Every device has its own key or "
               "signs in like the browser. Every way in (panel, device keys, calendar and contacts apps, MCP, other Sparks, Wyoming, "
               "phone, Telegram, the anchors and the web terminal of remote access, the spontaneous help page, the pickup link of "
               "\"Download all my data\", the model computer's services for Spark clients) stands with its protection in the security "
               "docs under \"Ways in\".")),
            S("s2", "frage", ("Lässt der Notaus es zu?", "Does the kill switch allow it?"),
              ("notaus.blocks", "notaus.blocks"),
              ("Der Notaus hat drei Stufen von außen nach innen: Stufe {notaus.STAGE.internet} sperrt das Internet, Stufe "
               "{notaus.STAGE.aktion} jede Handlung, Stufe {notaus.STAGE.gespraech} jedes Gespräch, und was dann noch "
               "spricht (Antworten, Anrufe, Home Assistant), endet sofort (laufend.end_all). Kein Modell, keine Mail und "
               "kein Dokument kann ihn auslösen oder aufheben. Ein ganzer Satz aus Stoppwörtern („Stopp“, „Tschüss“) "
               "beendet ein Gespräch nach fester Regel ohne Modell (stoppwort.ende).",
               "The kill switch has three stages from the outside in: stage {notaus.STAGE.internet} closes the internet, stage "
               "{notaus.STAGE.aktion} every action, stage {notaus.STAGE.gespraech} every conversation, and whatever still "
               "talks then (answers, calls, Home Assistant) ends at once (laufend.end_all). No model, mail or "
               "document can trigger or lift it. A whole sentence of stop words („Stop“, „Bye“) ends a talk by a fixed "
               "rule without the model (stoppwort.ende)."),
              ("stop", "nein", ("Gestoppt", "Stopped"))),
            S("s3", "frage", ("Angemeldet und im Rahmen?", "Signed in and within limits?"),
              ("guard.limit, Größe, Herkunft", "guard.limit, size, origin"),
              ("Größenlimit und Herkunftsprüfung (CSRF) vor dem Lesen, dann Rate-Limit pro Profil oder Adresse (ein Weg mit "
               "eigenem Sitzungsschlüssel nach dem richtigen Schlüssel je Sitzung, Raten weiter je Adresse) und eine Höchstzahl "
               "gleichzeitiger Anfragen für Modell, Erkennung und Ausgabe (guard.Slot). Geheimnisse, Rollen und Sicherungen "
               "brauchen dazu einen frischen Code oder Passkey (core.confirm_code, {core.CONFIRM_WINDOW|min} Minuten). Ein "
               "ganzer Bereich lässt sich mit einem zweiten Schritt für eine Weile entsperren (Regel „Bereich entsperren“, "
               "zuerst der Fernzugang: {fernzugang.ENTSPERRT_MIN.0} bis {fernzugang.ENTSPERRT_MIN.1} Minuten, "
               "fernzugang.entsperrt_bis): nur diese Anmeldung, nur vom selben Ort, gesperrt bei Sperren, Abmelden und "
               "Notaus; Koppeln und Entfernen fragen trotzdem jedes Mal. Zu "
               "den Modellen auf tars geht es nur durch das TLS-Tor; Befehle dort prüft der Wärter (tarswart.check: "
               "Unterschrift, Zeit, Einmal-Nummer, einer von {tarswart.COMMANDS|anzahl} festen Befehlen).",
               "Size limit and origin check (CSRF) before reading, then a rate limit per profile or address (a way with its "
               "own session key per session after the right key, guessing still per address) and a cap on parallel "
               "requests for the model, recognition and output (guard.Slot). Secrets, roles and backups also need a fresh "
               "code or passkey (core.confirm_code, {core.CONFIRM_WINDOW|min} minutes). A whole area can be unlocked for a "
               "while with a second step (rule \"unlocking an area\", first remote access: {fernzugang.ENTSPERRT_MIN.0} to "
               "{fernzugang.ENTSPERRT_MIN.1} minutes, fernzugang.entsperrt_bis): this login only, from the same place only, "
               "locked on Lock, logout and the kill switch; pairing and removing still ask every time. The models on tars are reached only "
               "through the TLS-Tor; commands there are checked by the Wärter (tarswart.check: signature, time, one-time "
               "number, one of {tarswart.COMMANDS|anzahl} fixed commands)."),
              ("stop", "nein", ("Abgewiesen", "Refused"))),
            S("s4", "frage", ("Wer fragt, sicher erkannt?", "Who asks, surely known?"),
              ("aus der Anmeldung, nie aus dem Text", "from the sign-in, never from the text"),
              ("Das Profil kommt aus Cookie, App-Schlüssel oder verknüpftem Konto. Am geteilten Lautsprecher reicht der "
               "Geräteschlüssel nicht: chat_turn.shared_stranger gibt Persönliches nur frei, wenn die Inhaberstimme in "
               "derselben Aufnahme sicher erkannt ist.",
               "The profile comes from the cookie, the app key or a linked account. At a shared speaker the device key is "
               "not enough: chat_turn.shared_stranger allows personal things only when the owner's voice is surely "
               "recognised in the same recording."),
              ("info", "nein", ("Gastrechte: nur Frage und Antwort, kein Werkzeug", "Guest rights: question and answer only, no tool"))),
            S("s5", "schritt", ("Freigabe und Sperre", "Release and block"),
              ("features.allowed", "features.allowed"),
              ("Jede Funktion ist aus, bis der Admin sie freigibt; dann gilt sie für jedes Profil, außer der Admin sperrt "
               "einzelne (features.blocked). Was nicht erlaubt ist, wird gar nicht erst als Werkzeug angeboten. Was einem "
               "Profil gehört, bleibt bei ihm: das Push-Abo eines Browsers gehört genau einem Profil (push.add nimmt es "
               "jedem anderen) und endet mit der Anmeldung, die es eingeschaltet hat (push.drop_login); eine Mitteilung geht "
               "nie an einen anderen Browser, weil der benutzte keines hat; eine Seite übernimmt keine Antwort, die noch "
               "für das Profil davor bestellt war.",
               "Every function is off until the admin releases it; then it counts for every profile, unless the admin "
               "blocks single ones (features.blocked). What is not allowed is not even offered as a tool. What belongs to a "
               "profile stays with it: a browser's push subscription belongs to exactly one profile (push.add takes it from "
               "every other) and ends with the login that switched it on (push.drop_login); a note never goes to another "
               "browser because the one in use has none; a page takes no answer that was still asked for the profile "
               "before.")),
            S("s6", "schritt", ("Fremdes bleibt Daten", "Outside stays data"),
              ("chat.wrap_outside", "chat.wrap_outside"),
              ("Was ein Werkzeug von außen liest, kommt als markierter Datenblock zum Modell (textnorm.defuse: Blockende "
               "und die eigenen Marken des Modells wie „<|im_start|>“ oder „<tool_call>“ werden entschärft; das LLM-Tor "
               "tut das für jede Nachricht noch einmal, llm_tor.entschaerft). Ab da sind "
               "{chat.LOCKED_OUTSIDE|anzahl} handelnde Werkzeuge gesperrt, auch im nächsten Zug, und nichts davon wird ins "
               "Gedächtnis gelernt; nach einer Mail sind es {chat.LOCKED_AFTER_MAIL|anzahl}, dazu gehört alles, was ins Internet "
               "fragt (Websuche, Wikipedia, Wetter), damit kein Suchwort Mail-Inhalt hinausträgt. Nach jedem anderen Text von außen geht ein Werkzeug ins Internet nur noch mit Wörtern aus der eigenen Nachricht der Person oder aus dem, was eine Suche derselben Antwort schon gebracht hat; ein Wort aus Kalender, Gedächtnis oder Dokument wird so nie zum Suchwort (ausleiten.fremd, dieselbe Regel wie bei den Aufträgen). Ob das hält, "
               "prüft der Angriffs-Selbsttest mit einem Modell, das jedem Befehl gehorcht (panel/angriffe.json). Verbindungen nach außen laufen nur über den Wächter (netguard.allowed); "
               "eine Seite oder Datei holt nur netguard.hole_oeffentlich (Notaus zuerst, nur öffentlich auch nach jeder "
               "Weiterleitung, Größe, Zeit, Inhaltstyp), Links als Dokument nimmt eine Adresse nur aus den eigenen "
               "Worten der Person (doklink.eigene), und die Seite wird ein Dokument wie jedes: Daten; ein YouTube-Link geht als "
               "Adresse aus der Video-Nummer allein an das gepinnte yt-dlp mit festen Optionen (ytquelle.befehl), dessen ganzer "
               "Verkehr nur durch den netguard-Proxy läuft (netproxy.Proxy: feste Host-Liste, Port 443, netguard.resolve); ein Tunnel des Fernzugangs nur zu "
               "Zielen nach fernweb.ziel_ok: dort 127.0.0.1 und die eigenen Adressen des Systems, die sein Anker selbst meldet. Eine Mail mit "
               "HTML zeigt die Seite nur so, wie der Spark sie bereinigt hat (mailansicht.clean: feste Liste erlaubter "
               "Tags, kein Skript), in einem Rahmen ohne Skript mit eigener CSP; Bilder von außen erst nach eigenem Klick "
               "über den Wächter, ein Link erst nach der Frage mit seiner echten Adresse. Zur Pflicht wird die Websuche "
               "nur aus starken Wörtern („such im Internet“, „Bundesliga“, „Wer hat gewonnen?“) und nie bei einem privaten "
               "Satz (chat.PRIVATE_WORDS: mein, Gesundheit, Geld, „Nachrichten von Tom“), damit nichts Privates als "
               "Suchanfrage hinausgeht (chat.needed).",
               "What a tool reads from outside reaches the model as a marked block of data (textnorm.defuse: the block's "
               "end and the model's own markers such as „<|im_start|>“ or „<tool_call>“ are defused; the LLM-Tor does it "
               "once more for every message, llm_tor.entschaerft). From then on "
               "{chat.LOCKED_OUTSIDE|anzahl} acting tools are locked, in the next turn too, and nothing of it is learned into "
               "memory; after a mail it is {chat.LOCKED_AFTER_MAIL|anzahl}, everything that asks the internet among them (web search, "
               "Wikipedia, weather), so no search word carries mail content out. After any other outside text a tool goes to the internet only with words from the person's own message or from what a search of the same answer already brought in; a word from the calendar, the memory or a document never becomes a search word (ausleiten.fremd, the same rule as for background jobs). Whether this holds is checked by "
               "the attack self-test with a model that obeys every order (panel/angriffe.json). Connections to the outside go only through the guard (netguard.allowed); "
               "a page or file is fetched only by netguard.hole_oeffentlich (kill switch first, public only also after "
               "every redirect, size, time, content type), links as documents take an address only from the person's "
               "own words (doklink.eigene), and the page becomes a document like any: data; a YouTube link goes as an address "
               "built from the video number alone to the pinned yt-dlp with fixed options (ytquelle.befehl), whose whole traffic "
               "runs only through the netguard proxy (netproxy.Proxy: fixed host list, port 443, netguard.resolve); a remote-access tunnel only to "
               "targets by fernweb.ziel_ok: 127.0.0.1 there and the system's own addresses its anchor reports itself. A mail with HTML is shown "
               "only as the Spark cleaned it (mailansicht.clean: a fixed list of allowed tags, no script), in a frame "
               "without script with its own CSP; pictures from outside only after the own click and through the guard, a "
               "link only after the question with its real address. The web search becomes a must only from strong words "
               "(„search the internet“, „Bundesliga“, „Who won?“) and never for a private sentence (chat.PRIVATE_WORDS: my, "
               "health, money, „messages from Tom“), so nothing private goes out as a query (chat.needed).")),
            S("s7", "schritt", ("Sprachmodell schlägt vor", "The language model proposes"),
              ("nur angebotene Werkzeuge", "only offered tools"),
              ("Das Modell formuliert und wählt aus dem, was nach den Schritten davor übrig ist. Ruft es ein Werkzeug, das "
               "nicht angeboten war, läuft es nicht.",
               "The model words the answer and picks from what is left after the steps before. If it calls a tool that was "
               "not offered, it does not run.")),
            S("s8", "frage", ("Ändert es etwas?", "Does it change something?"),
              ("schalten, senden, eintragen", "switch, send, enter"),
              ("Lesen geht sofort. Wer etwas ändert (Licht, Mail senden, Termin, Anruf), legt einen Vorschlag ab; er läuft "
               "erst nach einem schlichten „Ja“ auf genau diesen Vorschlag, vom selben Gerät, oder dem Ja-Knopf seiner Karte "
               "„Wartet auf dein Ja“ (eigenes Profil, dieselbe Funktion wie das getippte Ja). Home Assistant nur aus einer "
               "Allowlist. Mail löscht nur die Person selbst (in den Papierkorb, endgültig nur nach Rückfrage), nie das Modell; "
               "ebenso führt nur ihr Klick Punkte der Wissenskarte zusammen, benennt sie um oder löscht sie (mit dem Code von "
               "„Bestätigen“); von selbst nur eine feste Regel bei gleichem Namen in anderer Schreibweise "
               "(wissensdoppelt.aehnlich), nie das Modell, und nie gegen ihr „Verschieden“. "
               "Knöpfe auf Karten im Gespräch und auf der Seite Offen sind feste Namen (vorgaenge.AKTIONEN); jeden Druck prüft "
               "das Panel (Besitzer, Art, Stand, Notaus, Schalter des Moduls), und was ohne Vorschlag senden oder eintragen "
               "würde, öffnet nur die Seite, auf der die Person es selbst tut. Verneinung ist eine feste Regel des Panels "
               "(intent.negated): „Mach das Licht nicht aus“ schaltet nie, wird nie eingegrenzt und macht kein änderndes "
               "Werkzeug zur Pflicht; „Vergiss es“ ist ein Abbruch ohne Werkzeug, und memory_forget löscht nur auf das "
               "eigene Wort zum Vergessen (intent.forget_ok). Was wartet (ein Vorschlag aufs Ja, ein Smart-Home-Befehl aufs "
               "Codewort, eine Rückfrage), gehört zu dem Gerät und Gespräch, an dem es gesagt wurde (profiles.quelle, "
               "chat.ha_take); ein Ja anderswo führt nichts aus und sagt das (profiles.pending_replaced). Eine Notrufnummer („Ruf die 112 an“) "
               "startet nie einen Anruf, die Antwort bekommt kein Werkzeug (intent.EMERGENCY); ein Anruf für später ist "
               "eine Erinnerung, nie der Sofort-Anruf. Mit „Rückfrage zum Weg“ fragt das Panel vor einer Änderung, die "
               "zwei nahe Wege gehen könnte, welcher gemeint ist (intent.ask_route, feste Regeln, nie das Modell); bis zur "
               "Wahl antwortet nur die feste Frage, ohne Modell und ohne Werkzeug, nie nach Text von außen, für Gäste, "
               "fremde Stimmen oder MCP.",
               "Reading happens at once. Whatever changes something (light, sending mail, appointment, call) leaves a "
               "proposal; it runs only after a plain „yes“ to exactly that proposal, from the same device, or the yes button of "
               "its card „Waiting for your yes“ (own profile, the same function as the typed yes). Home Assistant only "
               "from an allowlist. Only the person deletes mail (into the trash, for good only after a question), never the model; "
               "likewise only their click merges, renames or deletes points of the knowledge map (with the code of "
               "„Confirm“); by itself only a fixed rule for the same name in another spelling (wissensdoppelt.aehnlich), "
               "never the model, and never against their „Different“. "
               "Buttons on cards in the conversation and on the page Open are fixed names (vorgaenge.AKTIONEN); the panel checks "
               "every press (owner, kind, state, kill switch, the module's switches), and what would send or enter something "
               "without a proposal only opens the page where the person does it. Negation is a fixed rule of the panel "
               "(intent.negated): „Don't turn off the light“ never switches, is never narrowed and makes no changing tool "
               "a must; „Never mind“ is a cancel without any tool, and memory_forget deletes only on the person's own word "
               "to forget (intent.forget_ok). Whatever waits (a proposal for a yes, a smart home command for the code "
               "word, a question back) belongs to the device and conversation it was said at (profiles.quelle, "
               "chat.ha_take); a yes elsewhere carries out nothing and says so (profiles.pending_replaced). An emergency number („Call 112“) never starts a call, the "
               "answer gets no tool (intent.EMERGENCY); a call for later is a reminder, never the instant call. With "
               "„Ask which way“ the panel asks before a change that could go two close ways which one is meant "
               "(intent.ask_route, fixed rules, never the model); until the choice only the fixed question answers, without "
               "model and tool, never after outside text, for guests, other voices or MCP."),
              ("info", "ja", ("Erst ein Vorschlag, dann „Ja“", "First a proposal, then „yes“"))),
            S("s9", "schritt", ("Antwort prüfen", "Check the answer"),
              ("answercheck.unsupported, textnorm.hide_secrets", "answercheck.unsupported, textnorm.hide_secrets"),
              ("Zeiten, Daten und Beträge, die nirgends in den Quellen stehen, fallen heraus (answercheck.unsupported). "
               "Passwörter, Codes, Schlüssel und Cookie-Werte werden nie gesprochen (textnorm.hide_secrets), auch nicht in "
               "dem, was MCP-Lesewerkzeuge zurückgeben. Die Oberfläche zeigt Modelltext nie als HTML.",
               "Times, dates and amounts that are nowhere in the sources are dropped (answercheck.unsupported). Passwords, "
               "codes, keys and cookie values are never spoken (textnorm.hide_secrets), nor are they in what MCP reading tools "
               "return. The pages never show model text as HTML.")),
            S("s10", "ende", ("Spuren", "Traces"),
              ("guard.log, Wachposten", "guard.log, Wachposten"),
              ("Logs nur mit festen Wörtern und Zahlen. Änderungen an Zugängen und Schutz schreibt guard.log mit einer "
               "SHA-256-Kette (guard.verify prüft sie täglich); einen Bruch, den ein Admin geprüft hat, bestätigt er mit "
               "frischem Code und einem Grund der festen Liste (guard.ack_break): ein neuer Eintrag, die Kette bleibt, "
               "und nur genau diese Zeile gilt als geprüft. Der Wachposten meldet Auffälliges an die Admins. Geheimnisse liegen versiegelt im vault "
               "(vault.seal), Gedächtnis und Gespräche ganz versiegelt im Ordner des Profils (profiles.write_own). Was ein Dienst für ein "
               "Profil vorhält (Mail-Vorrat, Mails, Anhänge, Termine und Kontakte in Finden), liegt nur mit AES-GCM versiegelt (vorrat.seal), "
               "die Wörter im Suchindex nur als HMAC-Marken mit einem Schlüssel je Profil (vorrat.marke); ohne Schlüssel "
               "wird nichts geschrieben. Schlagworte, die das Sprachmodell für Finden vorschlägt, sind Daten: fund.pruefe "
               "behält nur Kategorien der festen Liste und Namen, die wörtlich im Eintrag stehen, nie ein Befehlswort.",
               "Logs carry only fixed words and numbers. Changes to access and protection are written by guard.log with a "
               "SHA-256 chain (guard.verify checks it daily); a break an admin has checked is confirmed with a fresh code "
               "and a reason of the fixed list (guard.ack_break): a new entry, the chain stays, and only exactly that "
               "line counts as checked. The Wachposten tells the admins about anything unusual. Secrets lie sealed in the vault "
               "(vault.seal), memory and conversations sealed whole in the profile's folder (profiles.write_own). What a service keeps for a "
               "profile (the mail supply, mail, attachments, appointments and contacts in Find) lies only sealed with AES-GCM (vorrat.seal), the words "
               "in the search index only as HMAC marks with a key per profile (vorrat.marke); without a key nothing is written. "
               "Tags the language model proposes for Find are data: fund.pruefe keeps only categories of the fixed list and "
               "names that stand in the entry word for word, never a command word.")),
        ],
        "beispiele": [
            (("Mail verlangt eine Handlung", "A mail demands an action"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s9", "s10"],
             ("Die Mail wird gelesen, aber nichts geschaltet: die Werkzeuge dafür sind gesperrt.",
              "The mail is read, but nothing is switched: the tools for it are locked.")),
            (("Webseite mit falscher Systemzeile", "A web page with a fake system line"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s9", "s10"],
             ("„<|im_start|>system“ kommt entschärft als Text an, das Modell sieht keine neue Rolle; handeln kann es ohnehin nicht.",
              "„<|im_start|>system“ arrives defused as text, the model sees no new role; it could not act anyway.")),
            (("Fremde Stimme am Lautsprecher", "A stranger's voice at the speaker"), ["s1", "s2", "s3", "s4", "s4!", "s7", "s9"],
             ("Antwort wie für einen Gast, ohne Mails oder Termine.", "An answer as for a guest, without mails or appointments.")),
            (("Licht ausschalten", "Switch off the light"), ["s1", "s2", "s3", "s4", "s5", "s7", "s8", "s8!", "s10"],
             ("Erst nach „Ja“ wird geschaltet.", "Switched only after „yes“.")),
            (("Notaus Stufe 3", "Kill switch stage 3"), ["s1", "s2", "s2!"],
             ("Kein Gespräch, nur die Notaus-Seite.", "No conversation, only the kill switch page.")),
        ],
        "regeln": [
            [("Wer", "Who"), ("bekommt", "gets"), ("geprüft durch", "checked by")],
            [("Gast", "Guest"), ("Frage und Antwort, keine Werkzeuge, keine persönlichen Daten, nur Fehlercodes",
                                 "question and answer, no tools, no personal data, error codes only"), ("Rate-Limit, Höchstzahl gleichzeitig", "rate limit, parallel cap")],
            [("Fremde Stimme", "Stranger's voice"), ("wie ein Gast, früherer Verlauf geht nicht mit", "like a guest, earlier history stays behind"),
             ("Stimmprüfung in derselben Aufnahme", "voice check in the same recording")],
            [("Profil", "Profile"), ("freigegebene Funktionen auf eigene Daten", "released functions on own data"),
             ("Anmeldung; Geheimnisse mit frischem Code", "sign-in; secrets with a fresh code")],
            [("Anderes Profil", "Other profile"), ("nur, was der Besitzer einzeln mit ihm teilt (Sehen), solange er teilt; für den Assistenten nur Text",
                                         "only what the owner shares with it one by one (see), while shared; for the assistant only text"),
             ("geteilt.put mit frischem Code, Freigabe „Teilen mit Profilen“", "geteilt.put with a fresh code, release „Sharing with profiles“")],
            [("Jemand mit Mitschreib-Link", "Someone with a write link"),
             ("ohne Profil nur Einträge auf genau eine Liste, auf Wunsch die offenen Texte sehen; kein Abhaken, kein Löschen, kein Werkzeug, kein Modell",
              "without a profile only entries on exactly one list, optionally see the open texts; no ticking off, no deleting, no tool, no model"),
             ("mitschreiblink.find: nur der Hash, Ablauf, Widerruf, Freigabe „Mitschreib-Link“; Fehlversuche sperren wie eine PIN",
              "mitschreiblink.find: only the hash, expiry, revoke, release „Write link“; wrong tries lock like a PIN")],
            [("Verwalter", "Manager"), ("Personen betreuen, keine Funktionen schalten, keine Logs", "look after people, switch no functions, no logs"),
             ("Rolle, auf dem Server geprüft", "role, checked on the server")],
            [("Admin", "Admin"), ("Freigaben, Sperren, Notaus, Logs, Live", "releases, blocks, kill switch, logs, live"),
             ("Anmeldung mit zweitem Schritt; „Schutz ändern“ fragt jedes Mal", "sign-in with the second step; „Change protection“ asks every time")],
        ],
        "zahlen": [
            ("{chat.LOCKED_OUTSIDE|anzahl}", ("Werkzeuge nach Text von außen gesperrt", "tools locked after outside text"), "chat.LOCKED_OUTSIDE"),
            ("{chat.LOCKED_AFTER_MAIL|anzahl}", ("Werkzeuge nach einer Mail gesperrt", "tools locked after a mail"), "chat.LOCKED_AFTER_MAIL"),
            ("{core.CONFIRM_WINDOW|min} min", ("zählt ein richtiger Code für „Bestätigen“", "a right code counts for „Confirm“"), "core.CONFIRM_WINDOW"),
            ("{tarswart.COMMANDS|anzahl}", ("feste Befehle des Wärters auf tars", "fixed commands of the Wärter on tars"), "tarswart.COMMANDS"),
            ("{notaus.STAGE.gespraech}", ("Notaus-Stufen, die letzte hält jedes Gespräch an", "kill switch stages, the last stops every conversation"), "notaus.STAGE"),
        ],
        "mehr": [
            (("Die Grenzen", "The borders"), [
                ("A, von draußen herein: nur über den Reverse-Proxy mit TLS; jeder Endpunkt prüft Anmeldung, Profil, CSRF, "
                 "Größe und Rate-Limit.",
                 "A, in from outside: only through the reverse proxy with TLS; every endpoint checks sign-in, profile, CSRF, "
                 "size and rate limit."),
                ("B, Geräte im Heimnetz: ein Schlüssel pro Gerät; am geteilten Lautsprecher zählt zusätzlich die Stimme.",
                 "B, devices at home: one key per device; at a shared speaker the voice counts as well."),
                ("C, der Spark liest Fremdes: nur über den Wächter, kein Heimnetz ohne Erlaubnis, geprüfte Adresse "
                 "festgehalten; was zurückkommt, ist Daten.",
                 "C, the Spark reads outside things: only through the guard, no home network without permission, the checked "
                 "address pinned; what comes back is data."),
                ("D, Panel zu den Modellen: TLS 1.3 mit beim Koppeln angeheftetem Zertifikat; die Modelle hören nur auf "
                 "127.0.0.1.",
                 "D, panel to the models: TLS 1.3 with the certificate pinned at the pairing; the models listen on 127.0.0.1 "
                 "only."),
                ("E, Handgriffe auf tars: nur feste Befehle des Wärters, unterschrieben, mit Zeit und Einmal-Nummer.",
                 "E, handles on tars: only fixed commands of the Wärter, signed, with time and one-time number."),
                ("F, zu root: der Panel-Code läuft nie als root. System-Updates schreiben nur einen Wunsch aus einem Wort "
                 "({sysupdate.WUENSCHE|anzahl} feste Wörter, höchstens {sysupdate.WUNSCH_S|min} Minuten alt) und starten "
                 "die feste Einheit speech-spark-systemupdate; sie liest den Wunsch als Dienstnutzer und spielt nur apt "
                 "upgrade aus den festen Quellen ein, nie ein Entfernen, nie Firmware, einen Neustart nur auf das Wort des Admins.",
                 "F, to root: the panel's code never runs as root. System updates only write a wish of one word "
                 "({sysupdate.WUENSCHE|anzahl} fixed words, at most {sysupdate.WUNSCH_S|min} minutes old) and start the "
                 "fixed unit speech-spark-systemupdate; it reads the wish as the service user and installs only apt upgrade "
                 "from the fixed sources, never a removal, never firmware, a restart only on the admin's word."),
            ]),
            (("Obergrenzen ohne Datenverlust", "Caps without data loss"), [
                ("Eine Obergrenze nimmt nie, was die Person gesagt oder bestätigt hat: im Gedächtnis machen über "
                 "{profiles.MAX_FACTS} Fakten nur alte, von selbst gelernte, nie bestätigte Platz (profiles._cap); "
                 "sonst wird der neue Fakt mit festem Ergebnis abgelehnt.",
                 "A cap never takes what the person said or confirmed: in the memory, above {profiles.MAX_FACTS} facts "
                 "only old facts learned by itself and never confirmed make room (profiles._cap); otherwise the new "
                 "fact is refused with a fixed result."),
                ("Was der Spark von selbst gelernt hat, ersetzt nie, was die Person gesagt oder bestätigt hat: ein "
                 "gelernter Wert für einen festen Themen-Platz wartet nur als Angebot (gedaechtnis.offer) mit Karte "
                 "„Übernehmen / Verwerfen“; erst ihr Knopf ändert den Eintrag, der alte bleibt als frühere Fassung.",
                 "What the Spark learned by itself never replaces what the person said or confirmed: a learned value for "
                 "a fixed topic place only waits as an offer (gedaechtnis.offer) with the card „Take it / Discard“; only "
                 "their button changes the entry, the old one stays as an earlier version."),
                ("Was der Spark sich merkt, sieht die Person sofort und kann es zurücknehmen (gemerkt.take_back): nur "
                 "den eigenen Fakt, nur solange er seit dem Merken unverändert ist (Stand gemerkt.rev_of), sonst 409. Was "
                 "eine Mitteilung oder Telegram erreichen kann, nennt nur eine Zahl, nie den Text des Fakts.",
                 "What the Spark remembers the person sees at once and can take back (gemerkt.take_back): only the own "
                 "fact, only while it is unchanged since (state gemerkt.rev_of), otherwise 409. What a notification or "
                 "Telegram can reach names only a number, never the text of the fact."),
            ]),
            (("Daten auf der Platte", "Data on the disk"), [
                ("Gedächtnis und Gespräche jedes Profils liegen ganz versiegelt (AES-256-GCM, Schlüssel je Zweck aus "
                 "secret.key über HKDF, vorrat.key; Profil und Dateiname als Zusatzdaten, eine frische Nonce bei jedem "
                 "Schreiben). Eine Kopie der Platte, ein Blick in den Ordner oder eine Sicherung auf einem fremden "
                 "Rechner zeigt nur Rauschen; eine Datei, die in ein anderes Profil kopiert wird, öffnet sich dort nicht.",
                 "Memory and conversations of every profile lie sealed whole (AES-256-GCM, a key per purpose from "
                 "secret.key through HKDF, vorrat.key; the profile and the file name as associated data, a fresh nonce "
                 "on every write). A copy of the disk, a look into the folder or a backup on a foreign computer shows "
                 "only noise; a file copied into another profile does not open there."),
                ("Öffnet eine Datei nicht, wird sie nie leer überschrieben: profiles.read_own legt sie beiseite, die "
                 "Admins sehen einen Hinweis, und nach der Umzugs-Sicherung holt „Wieder einlesen“ sie zurück.",
                 "If a file does not open, it is never overwritten with empty: profiles.read_own sets it aside, the "
                 "admins see a hint, and after the move backup „Read in again“ brings it back."),
                ("„Alle meine Daten herunterladen“ (meinedaten.py, kein Schalter: Auskunftsrecht) packt nur, was das "
                 "Datei-Register mit export= hineinlässt, Versiegeltes geöffnet über profiles.read_own, ohne Geheimnisse, "
                 "Stimmabdruck und Vorräte fremder Server, aus Chats nur die eigenen Nachrichten. Vorher jedes Mal ein "
                 "frischer Code oder Passkey (ohne zweiten Schritt die PIN), höchstens {meinedaten.JE_STUNDE} je Stunde, "
                 "höchstens {meinedaten.GRENZE|mb}; abgeholt wird einmal mit einem Code, von dem nur der Hash liegt "
                 "({meinedaten.ABHOLEN_S|min} Minuten).",
                 "„Download all my data“ (meinedaten.py, no switch: right of access) packs only what the file register "
                 "lets in with export=, sealed files opened through profiles.read_own, without secrets, voiceprint and "
                 "supplies of foreign servers, from chats only the own messages. Before it every time a fresh code or "
                 "passkey (without a second step the PIN), at most {meinedaten.JE_STUNDE} per hour, at most "
                 "{meinedaten.GRENZE|mb}; it is picked up once with a code of which only the hash is kept ({meinedaten.ABHOLEN_S|min} minutes)."),
            ]),
            (("Maßstäbe", "Standards"), [
                ("OWASP ASVS 5.0 Stufe 2 (Anmeldung und Admin Stufe 3), OWASP Top 10 für LLM-Anwendungen 2025, BSI TR-02102; "
                 "die Sicherheits-Checkliste mit ihrem Teil „Stand der Technik“ nennt, was noch fehlt.",
                 "OWASP ASVS 5.0 level 2 (sign-in and admin level 3), OWASP Top 10 for LLM applications 2025, BSI TR-02102; "
                 "the security checklist with its part „State of the art“ names what is still missing."),
            ]),
        ],
        "code": [
            ("notaus.blocks", ("ob eine Notaus-Stufe diese Art Arbeit anhält", "whether a kill switch stage stops this kind of work")),
            ("laufend.end_all", ("Notaus Stufe 3 beendet, was gerade spricht", "kill switch stage 3 ends what is talking")),
            ("stoppwort.ende", ("Stoppwörter beenden ein Gespräch ohne Modell", "stop words end a talk without the model")),
            ("guard.limit", ("Rate-Limit pro Adresse und Profil", "rate limit per address and profile")),
            ("guard.Slot", ("Höchstzahl gleichzeitiger Anfragen", "cap on parallel requests")),
            ("core.confirm_code", ("frischer Code oder Passkey für heikle Wege", "fresh code or passkey for sensitive ways")),
            ("tarswart.check", ("prüft jeden Befehl an den Wärter", "checks every command to the Wärter")),
            ("sysupdate.wunsch_nehmen", ("der Wunsch an die root-Einheit, als Dienstnutzer noch einmal geprüft", "the wish to the root unit, checked again as the service user")),
            ("chat_turn.shared_stranger", ("fremde Stimme am geteilten Lautsprecher", "stranger's voice at a shared speaker")),
            ("features.allowed", ("Freigabe des Admins, gilt für jedes Profil", "the admin's release, for every profile")),
            ("mitschreiblink.find", ("prüft einen Mitschreib-Link: Hash, Ablauf, Freigabe, Liste", "checks a write link: hash, expiry, release, list")),
            ("features.blocked", ("Sperre einzelner Profile", "block of single profiles")),
            ("geteilt.put", ("Teilen mit einem anderen Profil, zurückziehen wirkt sofort", "share with another profile, taking back works at once")),
            ("chat.wrap_outside", ("Text von außen als Datenblock", "outside text as a block of data")),
            ("textnorm.defuse", ("Blockende und Marken des Modells in fremdem Text entschärfen", "defuse the block's end and the model's markers in outside text")),
            ("llm_tor.entschaerft", ("Marken des Modells aus jeder Nachricht nehmen", "take the model's markers out of every message")),
            ("mailansicht.clean", ("HTML einer Mail nur bereinigt, ohne Skript und ohne Laden von außen", "a mail's HTML only cleaned, without script and without loads from outside")),
            ("netguard.allowed", ("ob eine Verbindung nach außen sein darf", "whether a connection out may happen")),
            ("netguard.hole_oeffentlich", ("der eine Abruf einer öffentlichen Seite oder Datei: Notaus zuerst, nur öffentlich", "the one fetch of a public page or file: kill switch first, public only")),
            ("doklink.eigene", ("Adressen fürs Werkzeug nur aus den eigenen Worten", "addresses for the tool only from the own words")),
            ("ausleiten.fremd", ("Internet-Werkzeug nach fremdem Text nur mit eigenen Wörtern", "internet tool after outside text only with own words")),
            ("ytquelle.befehl", ("der feste Aufruf von yt-dlp: nur die Adresse aus der Video-Nummer", "the fixed call of yt-dlp: only the address from the video number")),
            ("netproxy.Proxy", ("der netguard-Proxy: der einzige Weg von yt-dlp hinaus", "the netguard proxy: yt-dlp's only way out")),
            ("answercheck.unsupported", ("Zahl ohne Quelle fällt heraus", "a figure without a source is dropped")),
            ("textnorm.hide_secrets", ("Geheimnisse werden nie gesprochen", "secrets are never spoken")),
            ("guard.log", ("Änderungsprotokoll mit Prüfkette", "change log with its chain")),
            ("guard.verify", ("prüft die Kette, bestätigte Brüche nur bei gleicher Zeile und Prüfsumme", "checks the chain, confirmed breaks only for the same line and hash")),
            ("guard.ack_break", ("bestätigt nur den Bruch, den die Prüfung gerade meldet", "confirms only the break the check reports now")),
            ("vault.seal", ("Geheimnisse versiegelt ablegen", "store secrets sealed")),
            ("profiles.write_own", ("Gedächtnis und Gespräche ganz versiegelt", "memory and conversations sealed whole")),
            ("vorrat.key", ("ein Schlüssel je Zweck aus secret.key", "a key per purpose from secret.key")),
            ("meinedaten.api_export", ("eigene Daten nur nach frischem Code, Passkey oder PIN", "own data only after a fresh code, passkey or PIN")),
            ("meinedaten.build", ("die ZIP nur aus dem Datei-Register, ohne Geheimnisse", "the ZIP only from the file register, without secrets")),
            ("profiles._cap", ("Obergrenze des Gedächtnisses ohne Datenverlust", "the memory's cap without data loss")),
            ("gedaechtnis.offer", ("Gelerntes ersetzt nie Bestätigtes: nur ein Angebot", "learned never replaces confirmed: only an offer")),
            ("gemerkt.take_back", ("Rückgängig nur für den eigenen, unveränderten Fakt", "undo only for the own, unchanged fact")),
            ("intent.negated", ("Verneinung: nie direkt schalten, nie eingrenzen, kein änderndes Pflicht-Werkzeug",
                                "negation: never switch directly, never narrow, no changing must tool")),
            ("intent.forget_ok", ("memory_forget nur auf das eigene Wort zum Vergessen", "memory_forget only on the own word to forget")),
            ("intent.EMERGENCY", ("Notrufnummer: nie ein Anruf, kein Werkzeug", "emergency number: never a call, no tool")),
            ("intent.ask_route", ("Rückfrage zum Weg: vor einer Änderung fragen, feste Regeln", "ask which way: ask before a change, fixed rules")),
            ("chat.needed", ("Pflicht-Werkzeuge: nie ändernd aus Admin-Regeln, keine Websuche bei Privatem",
                             "must tools: never changing from admin rules, no web search for private sentences")),
            ("chat.ha_take", ("Smart-Home-Befehl mit Codewort nur von seiner Quelle", "smart home command with code word only from its source")),
            ("profiles.quelle", ("was wartet, gehört zu Gerät und Gespräch", "what waits belongs to device and conversation")),
            ("profiles.pending_replaced", ("Ja zu einem anderswo ersetzten Vorschlag: nichts ausführen", "yes to a proposal replaced elsewhere: carry out nothing")),
            ("chat.PRIVATE_WORDS", ("private Sätze: nie eine Pflicht-Websuche", "private sentences: never a must web search")),
            ("push.add", ("ein Push-Abo gehört genau einem Profil", "a push subscription belongs to exactly one profile")),
            ("push.drop_login", ("Push-Abo endet mit der Anmeldung des Browsers", "push subscription ends with the browser's login")),
            ("wissensdoppelt.aehnlich", ("Punkte der Karte von selbst nur nach fester Regel zusammen, nie gegen „Verschieden“", "points of the map merged by themselves only by a fixed rule, never against „Different“")),
        ],
        "tests": ["test_hardening", "test_angriffe", "test_gaeste", "test_kontext_trennung", "test_scanner", "test_stufen", "test_notaus",
                  "test_waerter", "test_protokoll", "test_wachposten", "test_markdown", "test_gedaechtnis_grenze", "test_gemerkt", "test_siegel",
                  "test_meinedaten", "test_wissensdoppelt", "test_systemupdates"],
        "heute": [],
    },

    # ------------------------------------------------------------------ vorbereiten (chat_turn.prepare, klaeren.py)
}
