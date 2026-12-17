"""Zustand → Technik, Knoten-Seiten: the pages of outside services, internet, endpoints and development
(aussen, internet, endpunkte, entwickeln, post). Rules and placeholders as in technik_seiten.py; the engine and the order are in technik_knoten.py."""
from technik_seiten import S

SEITEN = {
    "aussen": {
        "stand": "64ba4c971a",
        "bezug": {
            "dienstwacht.TIMEOUT": ["s5"], "notaus.locked_tools": ["s3"], "dienstwacht.tool_down": ["s5"],
            "netguard.client": ["s8", "s9", "s10"], "netguard.IMAP4_SSL": ["s9"],
            "homeassistant._client": ["s7", "s9"], "mcp._client": ["s7", "s9", "s10"],
            "chat.web_search": ["s6", "s9"], "chat.web_search_own": ["s6"], "regeln": ["s7", "s8"], "regel:SearXNG": ["s6"],
            "regel:Wetter, Wikipedia": ["s6"], "regel:Sprachmodell": ["s6"],
        },
        "kurz": ("Dienste im Heimnetz sind, was der Spark im eigenen Netz fragt: Home Assistant, NAS, Kiwix, SearXNG und "
                 "MCP-Dienste, auf Wunsch auch Kalender, Kontakte und Mail. Adressen aus Einstellungen gehen über den "
                 "Wächter (netguard) mit einer festen Stufe; feste Dienste wie SearXNG gehen direkt. Der Weg eines "
                 "Werkzeugaufrufs ist derselbe wie für die Dienste im Internet (eigener Kasten).",
                 "Services at home are what the Spark asks in the own network: Home Assistant, NAS, Kiwix, SearXNG "
                 "and MCP services, on request also calendars, contacts and mail. Addresses from settings go through "
                 "the guard (netguard) with a fixed level; fixed services like SearXNG go directly. The way of a tool "
                 "call is the same as for the internet services (own box)."),
        "warum": ("Ein Werkzeugaufruf kommt vom Modell, und das Modell kann von fremdem Text gelenkt sein. Deshalb "
                  "prüft das Panel vor jedem Aufruf mit festen Regeln, ob er sein darf, und behandelt jede Antwort von "
                  "draußen als Daten.",
                  "A tool call comes from the model, and the model can be steered by outside text. So the panel "
                  "checks by fixed rules before every call whether it may happen, and treats every answer from "
                  "outside as data."),
        "ablauf": [
            S("s1", "start", ("Modell ruft ein Werkzeug", "Model calls a tool"),
              ("chat_tools.run", "chat_tools.run"),
              ("Das Modell nennt ein Werkzeug und Angaben dazu. Wer fragt, steht schon fest (Anmeldung); die "
               "Zugangsdaten des Dienstes liegen versiegelt beim Profil und gehen nie ans Modell.",
               "The model names a tool and details. Who asks is already known (login); the service's login data "
               "lies sealed with the profile and never goes to the model.")),
            S("s2", "frage", ("In dieser Runde angeboten?", "Offered in this round?"),
              ("sonst nicht ausgeführt", "else not run"),
              ("Nur Werkzeuge, die diese Runde angeboten hat, laufen. Ein anderer Name wird nicht ausgeführt.",
               "Only tools this round offered run. Another name is not run."),
              ("stop", "nein", ("Nicht angeboten", "Not offered"))),
            S("s3", "frage", ("Notaus hält es an?", "Kill switch holds it?"),
              ("ab Stufe {notaus.STAGE.internet} Internet, ab {notaus.STAGE.aktion} Handeln",
               "from stage {notaus.STAGE.internet} internet, from {notaus.STAGE.aktion} acting"),
              ("Der Notaus wird bei jedem Aufruf neu gelesen. Ab Stufe {notaus.STAGE.internet} sind die "
               "{notaus.INTERNET_TOOLS|anzahl} Werkzeuge gesperrt, die selbst ins Internet gehen (Websuche, Wetter, "
               "Wikipedia, Pakete, Seiten lesen); ab Stufe {notaus.STAGE.aktion} oder mit „Mein Notaus“ "
               "jedes Werkzeug, das etwas ändert.",
               "The kill switch is read again for every call. From stage {notaus.STAGE.internet} the "
               "{notaus.INTERNET_TOOLS|anzahl} tools that go to the internet by themselves are locked (web search, "
               "weather, Wikipedia, parcels, reading pages); from stage {notaus.STAGE.aktion} or with „My "
               "kill switch“ every tool that changes something."),
              ("stop", "ja", ("Gesperrt (Notaus)", "Blocked (kill switch)"))),
            S("s4", "frage", ("Schon Text von außen gelesen?", "Outside text read already?"),
              ("dann nichts mehr ändern", "then change nothing more"),
              ("Hat die Antwort schon Mails, Webseiten, Kalender, Dokumente oder ein Archiv gelesen, darf sie nichts "
               "mehr schalten, merken oder eintragen. Die Person muss das in einer neuen Nachricht selbst sagen. Ein "
               "Werkzeug ins Internet nimmt dann nur noch Wörter aus ihrer eigenen Nachricht oder aus dem, was eine Suche "
               "dieser Antwort brachte (ausleiten.py), damit nichts Privates als Suchwort hinausgeht.",
               "If the answer already read mail, web pages, calendar, documents or an archive, it may no longer "
               "switch, save or enter anything. The person has to say so in a new message. A tool to the internet then "
               "takes only words from their own message or from what a search of this answer brought (ausleiten.py), so "
               "nothing private goes out as a search word."),
              ("stop", "ja", ("Gesperrt nach Text von außen", "Blocked after outside text"))),
            S("s5", "frage", ("Dienst als weg bekannt?", "Service known to be gone?"),
              ("Hinweis, wenn ein Dienst fehlt", "note when a service is missing"),
              ("Sieht der Dienst-Wächter den Dienst dieses Werkzeugs als weg (und ist der Hinweis an), antwortet das "
               "Werkzeug sofort mit einem festen Satz, statt zu warten. Die Websuche versucht dann das eigene Kiwix.",
               "If the service watch sees this tool's service as gone (and the note is on), the tool answers at once "
               "with a fixed sentence instead of waiting. The web search then tries the own Kiwix."),
              ("stop", "ja", ("Fester Satz: gerade nicht erreichbar", "Fixed sentence: not reachable right now"))),
            S("s6", "frage", ("Fester eigener Weg?", "Fixed own way?"),
              ("netguard.DIRECT_OK", "netguard.DIRECT_OK"),
              ("Das Sprachmodell, SearXNG an der eingetragenen Adresse, Wetter, Wikipedia und feste Dienste "
               "wie Apple-Push laufen direkt, ohne Wächter. Welche Module das dürfen und warum, steht in "
               "netguard.DIRECT_OK; ein Selbsttest meldet jedes Modul, das direkt verbindet und dort fehlt. Fragt die "
               "Person nach Heutigem oder den letzten Tagen (feste Wörter, frisch.zeitraum), sucht SearXNG nur in diesem "
               "Zeitraum (bei Nachrichten auch in seiner Kategorie News); jeder Treffer trägt sein Datum, ältere fallen weg. "
               "Ein Thema der Morgenrunde ohne Treffer von heute nimmt dieselben Treffer der letzten Tage mit ihrem Tag. "
               "Die eigene Websuche des Panels bei „beides“ (Erst lokal) geht denselben Weg (chat.web_search_own), nur "
               "mit den eigenen Worten der Frage und nie bei Notaus oder ausgefallenem Dienst.",
               "The language model, SearXNG at the entered address, weather, Wikipedia and fixed services "
               "like Apple push go directly, without the guard. Which modules may do that and why is listed in "
               "netguard.DIRECT_OK; a self-test reports every module that connects directly and is missing there. When "
               "the person asks for today or the last days (fixed words, frisch.zeitraum), SearXNG searches only that "
               "period (for news also its news category); every hit carries its date, older ones are dropped. A "
               "topic of the morning briefing without a hit of today takes the same hits of the last days with their day. The "
               "panel's own web search for „both“ (local first) goes the same way (chat.web_search_own), only with the "
               "question's own words and never with the kill switch or a service gone."),
              ("ok", "ja", "s9")),
            S("s7", "schritt", ("Stufe des Dienstes", "Level of the service"),
              ("Heimnetz · Nutzer · nur Internet", "home · user · internet only"),
              ("Jedes Modul ruft den Wächter mit seiner festen Stufe: Home Assistant und Kiwix mit Heimnetz; Kalender, "
               "Kontakte, Aufgaben, Mail und MCP mit Nutzer; reMarkable und Seiten aus der Suche mit nur Internet. "
               "Die Live-Verbindung zu Home Assistant (halive) prüft ihre Adresse ebenso mit Heimnetz. "
               "Die Stufe steht im Code, nicht in den Einstellungen.",
               "Each module calls the guard with its fixed level: Home Assistant and Kiwix with home; calendars, "
               "contacts, tasks, mail and MCP with user; reMarkable and pages from search with internet only. The "
               "live connection to Home Assistant (halive) checks its address with home as well. The level is in the code, "
               "not in the settings.")),
            S("s8", "frage", ("Wächter erlaubt die Adresse?", "Guard allows the address?"),
              ("Kasten Wächter", "box Guard"),
              ("Der Wächter löst den Namen einmal auf und prüft jede Adresse: keine eigenen Dienste, kein 169.254, "
               "Heimnetz nur auf Stufe Heimnetz oder mit Schalter, im Notaus kein Internet. Danach verbindet er genau "
               "mit der geprüften Adresse.",
               "The guard resolves the name once and checks every address: no own services, no 169.254, home network "
               "only at level home or with the switch, no internet during the kill switch. Then it connects to "
               "exactly the checked address."),
              ("stop", "nein", ("Gesperrt", "Blocked"))),
            S("s9", "schritt", ("Anfrage an den Dienst", "Request to the service"),
              ("mit versiegeltem Zugang", "with sealed login"),
              ("Das Panel öffnet den Zugang des Profils (Token, Passwort) erst jetzt und schickt ihn nur an die "
               "eingetragene Seite. Mail geht über IMAP mit TLS an die geprüfte Adresse. Mit „Schnellere Websuche“ "
               "hat jede Trefferseite höchstens {chat.PAGE_SECONDS} s, bringt die zur Frage passenden Stellen, und "
               "dieselbe Suche kommt {chat.SEARCH_CACHE|min} Minuten lang aus dem Arbeitsspeicher.",
               "The panel unseals the profile's login (token, password) only now and sends it only to the entered "
               "site. Mail goes over IMAP with TLS to the checked address. With „Faster web search“ each result page "
               "gets at most {chat.PAGE_SECONDS} s, brings the parts that fit the question, and the same search comes "
               "from memory for {chat.SEARCH_CACHE|min} minutes.")),
            S("s10", "frage", ("Antwort zu groß?", "Answer too large?"),
              ("höchstens {netguard.MAX_BYTES|mb}, MCP {mcp.MAX_BYTES|mb}", "at most {netguard.MAX_BYTES|mb}, MCP {mcp.MAX_BYTES|mb}"),
              ("Über den Wächter wird jede Antwort an der Grenze des Moduls abgeschnitten, auch nach dem Entpacken.",
               "Through the guard each answer is cut at the module's limit, also after unpacking."),
              ("stop", "ja", ("Abbruch", "Stopped"))),
            S("s11", "schritt", ("Ergebnis für Mein Zustand und Live", "Result for My status and Live"),
              ("nur ob es antwortet", "only whether it answers"),
              ("Ob der Dienst geantwortet oder die Anmeldung abgelehnt hat, sieht das Profil unter Ich → Mein Zustand; "
               "die Live-Seite zählt, was der Wächter erlaubt oder gesperrt hat. Inhalte gehen nirgends hin.",
               "Whether the service answered or refused the login, the profile sees under Me → My status; the live "
               "page counts what the guard allowed or blocked. Contents go nowhere.")),
            S("s12", "ende", ("Antwort als Daten ans Modell", "Answer as data to the model"),
              ("Text von außen", "outside text"),
              ("Das Werkzeug gibt die Antwort als Daten zurück. Liest es fremden Text (Mail, Kalender, Archiv, "
               "Webseite, MCP im Lesemodus), gilt die Antwort ab jetzt als eine mit Text von außen; siehe Schritt 4.",
               "The tool returns the answer as data. If it reads someone else's text (mail, calendar, archive, web "
               "page, MCP in read mode), the answer counts from now on as one with outside text; see step 4.")),
        ],
        "beispiele": [
            (("Licht im Wohnzimmer an", "Living room light on"),
             ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "s12"],
             ("Home Assistant im Heimnetz über die Stufe Heimnetz; geschaltet.", "Home Assistant in the home network at level home; switched.")),
            (("Websuche", "Web search"), ["s1", "s2", "s3", "s4", "s5", "s6", "s6!", "s9", "s10", "s11", "s12"],
             ("SearXNG direkt; Seiten aus den Treffern gehen danach über den Wächter.",
              "SearXNG directly; pages from the results then go through the guard.")),
            (("Notaus Stufe 1, Wetter fragen", "Kill switch stage 1, ask weather"), ["s1", "s2", "s3", "s3!"],
             ("Gesperrt, bevor irgendetwas hinausgeht.", "Blocked before anything goes out.")),
            (("Licht schalten nach einer Mail", "Switch a light after a mail"), ["s1", "s2", "s3", "s4", "s4!"],
             ("Gesperrt: eine Mail darf nichts schalten.", "Blocked: a mail may not switch anything.")),
        ],
        "regeln": [
            [("Dienst", "Service"), ("Weg", "Way"), ("Stufe", "Level")],
            [("Home Assistant", "Home Assistant"), ("netguard.client", "netguard.client"), ("Heimnetz", "home")],
            [("Kiwix", "Kiwix"), ("netguard.client", "netguard.client"), ("Heimnetz", "home")],
            [("Kalender, Kontakte, Aufgaben", "Calendars, contacts, tasks"), ("netguard.client", "netguard.client"), ("Nutzer", "user")],
            [("Mail", "Mail"), ("netguard.IMAP4_SSL", "netguard.IMAP4_SSL"), ("Nutzer", "user")],
            [("MCP-Dienste", "MCP services"), ("netguard.client", "netguard.client"), ("Nutzer", "user")],
            [("reMarkable", "reMarkable"), ("netguard.client, nur erlaubte Hosts", "netguard.client, allowed hosts only"), ("nur Internet", "internet only")],
            [("SearXNG", "SearXNG"), ("direkt (netguard.DIRECT_OK)", "direct (netguard.DIRECT_OK)"), ""],
            [("Wetter, Wikipedia", "Weather, Wikipedia"), ("direkt, feste Adresse", "direct, fixed address"), ""],
            [("Sprachmodell", "Language model"), ("direkt (eigener Dienst)", "direct (own service)"), ""],
        ],
        "zahlen": [
            ("{netguard.MAX_BYTES|mb}", ("größte Antwort über den Wächter", "largest answer through the guard"), "netguard.MAX_BYTES"),
            ("{mcp.MAX_BYTES|mb}", ("größte Antwort eines MCP-Dienstes", "largest answer of an MCP service"), "mcp.MAX_BYTES"),
            ("{notaus.INTERNET_TOOLS|anzahl}", ("Werkzeuge, die ab Notaus-Stufe {notaus.STAGE.internet} ruhen", "tools that rest from kill switch stage {notaus.STAGE.internet}"), "notaus.INTERNET_TOOLS"),
            ("{dienstwacht.TIMEOUT} s", ("längste Probe des Dienst-Wächters", "longest probe of the service watch"), "dienstwacht.TIMEOUT"),
        ],
        "einstellen": [
            ("Einstellungen → Sicherheit → Heimnetz-Adressen erlauben: Kalender, Kontakte, Mail und MCP dürfen auch ins "
             "Heimnetz (Standard aus).",
             "Settings → Security → Allow home network addresses: calendars, contacts, mail and MCP may also go to the "
             "home network (default off)."),
            ("Funktionen → Aufträge → Dienste per MCP: welche Server und Werkzeuge angeboten werden.",
             "Features → Jobs → Services over MCP: which servers and tools are offered."),
            ("Funktionen → Dienst-Wächter: Ausfälle sehen, darunter der Hinweis an Nutzer, wenn ein Dienst fehlt.",
             "Features → Service watch: see outages, below it the note to users when a service is missing."),
        ],
        "sehen": [
            ("Zustand → Live: jede Verbindung nach außen als Linie, gesperrte mit Grund.",
             "Status → Live: every connection to the outside as a line, blocked ones with the reason."),
            ("Ich → Mein Zustand: ob der eigene Kalender, die Mail oder Home Assistant antwortet.",
             "Me → My status: whether the own calendar, mail or Home Assistant answers."),
            ("Zustand → Dienste: was gerade erreichbar ist.", "Status → Services: what is reachable right now."),
        ],
        "code": [
            ("chat_tools.run", ("angeboten, Notaus, Text von außen, Dienst weg", "offered, kill switch, outside text, service gone")),
            ("notaus.locked_tools", ("welche Werkzeuge der Notaus sperrt", "which tools the kill switch locks")),
            ("notaus.INTERNET_TOOLS", ("Werkzeuge, die selbst ins Internet gehen", "tools that go to the internet by themselves")),
            ("dienstwacht.tool_down", ("fester Satz, wenn der Dienst weg ist", "fixed sentence when the service is gone")),
            ("netguard.DIRECT_OK", ("wer direkt verbinden darf und warum", "who may connect directly and why")),
            ("netguard.client", ("der Zugang über den Wächter", "the way through the guard")),
            ("netguard.IMAP4_SSL", ("Mail an die geprüfte Adresse", "mail to the checked address")),
            ("homeassistant._client", ("Home Assistant mit Stufe Heimnetz", "Home Assistant at level home")),
            ("mcp._client", ("MCP-Server mit Stufe Nutzer", "MCP server at level user")),
            ("chat.web_search", ("SearXNG direkt", "SearXNG directly")),
            ("chat.web_search_own", ("eigene Websuche des Panels bei „beides“", "the panel's own web search for „both“")),
        ],
        "tests": ["test_waechter_umgehung", "test_notaus", "test_sperre_ueberall", "test_dienstwacht", "test_kiwix",
                  "test_meinmcp", "test_remarkable"],
        "heute": [("guard_ok", ("verbunden", "connected")), ("guard_bad", ("gesperrt", "blocked"))],
    },
    "internet": {
        "stand": "ecb6568038",
        "bezug": {
            "regeln": ["s3", "s4"], "regel:Seiten aus der Suche": ["s4", "s5"], "regel:Mail, Kalender, Kontakte": ["s4", "s5"],
            "regel:reMarkable": ["s4", "s5"], "regel:Wetter, Wikipedia": ["s3"], "regel:Telegram": ["s7"],
            "regel:Update-Prüfung": ["s7"], "regel:Apple-Push": ["s7"],
        },
        "kurz": ("Dienste im Internet sind alles, was der Spark außerhalb des Hauses fragt: Mail und Kalender beim Anbieter, "
                 "Seiten aus der Suche, Wetter, Wikipedia, reMarkable, dazu Telegram, Apple-Push und die "
                 "Update-Prüfung. Werkzeuge gehen über den Wächter oder eine feste Adresse; der Notaus schaltet sie ab.",
                 "Internet services are everything the Spark asks outside the house: mail and calendars at the provider, "
                 "pages from search, weather, Wikipedia, reMarkable, plus Telegram, Apple push and the update "
                 "check. Tools go through the guard or a fixed address; the kill switch turns them off."),
        "warum": ("Was ins Internet geht, verlässt das Haus. Deshalb nur mit festen Regeln, nur an geprüfte Adressen, mit "
                  "begrenzter Antwort, und ein Notaus, der alles Internet auf einmal anhält.",
                  "What goes to the internet leaves the house. So only by fixed rules, only to checked addresses, with a "
                  "limited answer, and a kill switch that stops all internet at once."),
        "ablauf": [
            S("s1", "start", ("Werkzeug will ins Internet", "A tool wants to the internet"),
              ("chat_tools.run", "chat_tools.run"),
              ("Das Modell hat ein angebotenes Werkzeug gerufen, das einen Dienst im Internet braucht. Welche Werkzeuge "
               "überhaupt angeboten werden, haben Rechte und Weiche schon entschieden.",
               "The model called an offered tool that needs a service on the internet. Which tools are offered at all "
               "was decided by the rights and the switch already.")),
            S("s2", "frage", ("Notaus hält das Internet an?", "Kill switch stops the internet?"),
              ("ab Stufe {notaus.STAGE.internet}", "from stage {notaus.STAGE.internet}"),
              ("Ab Stufe {notaus.STAGE.internet} ruhen die {notaus.INTERNET_TOOLS|anzahl} Werkzeuge, die selbst ins "
               "Internet gehen (notaus.INTERNET_TOOLS); notaus.locked_tools wird bei jedem Aufruf neu gelesen.",
               "From stage {notaus.STAGE.internet} the {notaus.INTERNET_TOOLS|anzahl} tools that go to the internet by "
               "themselves rest (notaus.INTERNET_TOOLS); notaus.locked_tools is read again for every call."),
              ("stop", "ja", ("Gesperrt (Notaus)", "Blocked (kill switch)"))),
            S("s3", "frage", ("Feste Adresse?", "Fixed address?"),
              ("netguard.DIRECT_OK", "netguard.DIRECT_OK"),
              ("Wetter und Wikipedia fragen eine feste Adresse aus dem Code oder den Admin-Einstellungen, nie "
               "eine aus fremdem Text. Welche Module direkt verbinden dürfen und warum, steht in netguard.DIRECT_OK.",
               "Weather and Wikipedia ask a fixed address from the code or the admin settings, never one from "
               "outside text. Which modules may connect directly and why is listed in netguard.DIRECT_OK."),
              ("ok", "ja", "s6")),
            S("s4", "schritt", ("Über den Wächter", "Through the guard"),
              ("netguard.client mit fester Stufe", "netguard.client with a fixed level"),
              ("Seiten aus der Suche, Links als Dokument und reMarkable fragen mit Stufe nur Internet (netguard.PUBLIC), "
               "Seiten und Dateien von einer Adresse dabei nur über netguard.hole_oeffentlich; Mail, Kalender und "
               "Kontakte mit Stufe Nutzer. Die Stufe steht im Code.",
               "Pages from search, links as documents and reMarkable ask at level internet only (netguard.PUBLIC), "
               "pages and files from an address only through netguard.hole_oeffentlich; mail, calendars and "
               "contacts at level user. The level is in the code.")),
            S("s5", "frage", ("Adresse erlaubt?", "Address allowed?"),
              ("Kasten Wächter", "box Guard"),
              ("netguard.allowed prüft jede aufgelöste Adresse: keine eigenen Dienste, kein 169.254, kein Heimnetz auf "
               "Stufe nur Internet.",
               "netguard.allowed checks every resolved address: no own services, no 169.254, no home network at level "
               "internet only."),
              ("stop", "nein", ("Gesperrt", "Blocked"))),
            S("s6", "ende", ("Antwort als Daten", "Answer as data"),
              ("höchstens {netguard.MAX_BYTES|mb}", "at most {netguard.MAX_BYTES|mb}"),
              ("Die Antwort wird an der Grenze abgeschnitten und geht als Daten ans Modell, nie als Befehl.",
               "The answer is cut at the limit and goes to the model as data, never as a command.")),
            S("s7", "schritt", ("Was der Spark selbst schickt", "What the Spark sends by itself"),
              ("Telegram, Push, Update", "Telegram, push, update"),
              ("Ohne Werkzeug gehen nur feste Wege hinaus: die Telegram-Bot-API, Apple- und Browser-Push an bekannte "
               "Dienste und die Update-Prüfung bei GitHub, jede mit Grund in netguard.DIRECT_OK. Dazu, nur auf Befehl "
               "eines Admins und nie aus dem Panel selbst: An GitHub geben (root schiebt einen Zweig opencode/… per ssh "
               "an GitHub, Kasten Entwickeln).",
               "Without a tool only fixed ways go out: the Telegram bot API, Apple and browser push to known services "
               "and the update check at GitHub, each with a reason in netguard.DIRECT_OK. Plus, only on an admin's "
               "command and never from the panel itself: Hand to GitHub (root pushes a branch opencode/… to GitHub over "
               "ssh, box Develop).")),
        ],
        "beispiele": [
            (("Seite aus der Suche lesen", "Read a page from search"), ["s1", "s2", "s3", "s4", "s5", "s6"],
             ("Über den Wächter mit Stufe nur Internet; gelesen.", "Through the guard at level internet only; read.")),
            (("Wetter fragen", "Ask the weather"), ["s1", "s2", "s3", "s3!", "s6"],
             ("Feste Adresse, ohne Wächter.", "Fixed address, without the guard.")),
            (("Notaus Stufe 1, Websuche", "Kill switch stage 1, web search"), ["s1", "s2", "s2!"],
             ("Gesperrt, nichts geht hinaus.", "Blocked, nothing goes out.")),
        ],
        "regeln": [
            [("Dienst", "Service"), ("Weg", "Way")],
            [("Seiten aus der Suche", "Pages from search"), ("Wächter, nur Internet", "guard, internet only")],
            [("Links als Dokument", "Links as documents"), ("Wächter, nur Internet, nur Adressen der Person", "guard, internet only, only the person's addresses")],
            [("YouTube-Links abschreiben (yt-dlp)", "Transcribe YouTube links (yt-dlp)"), ("netguard-Proxy, feste Host-Liste, Port 443", "netguard proxy, fixed host list, port 443")],
            [("Mail, Kalender, Kontakte", "Mail, calendars, contacts"), ("Wächter, Stufe Nutzer", "guard, level user")],
            [("reMarkable", "reMarkable"), ("Wächter, nur erlaubte Hosts", "guard, allowed hosts only")],
            [("Wetter, Wikipedia", "Weather, Wikipedia"), ("feste Adresse", "fixed address")],
            [("Telegram", "Telegram"), ("feste Adresse, Bot-API", "fixed address, bot API")],
            [("Update-Prüfung", "Update check"), ("GitHub, fest", "GitHub, fixed")],
            [("Apple-Push", "Apple push"), ("fest", "fixed")],
        ],
        "zahlen": [
            ("{notaus.INTERNET_TOOLS|anzahl}", ("Werkzeuge, die selbst ins Internet gehen", "tools that go to the internet by themselves"), "notaus.INTERNET_TOOLS"),
            ("{netguard.MAX_BYTES|mb}", ("größte Antwort über den Wächter", "largest answer through the guard"), "netguard.MAX_BYTES"),
        ],
        "einstellen": [
            ("Einstellungen → Sicherheit, Notaus: Stufe {notaus.STAGE.internet} hält alles Internet der Werkzeuge an.",
             "Settings → Security, kill switch: stage {notaus.STAGE.internet} stops all internet of the tools."),
        ],
        "sehen": [
            ("Zustand → Live: jeder Weg ins Internet in Bernstein, gesperrte mit Grund.",
             "Status → Live: every way to the internet in amber, blocked ones with the reason."),
        ],
        "code": [
            ("notaus.INTERNET_TOOLS", ("Werkzeuge, die selbst ins Internet gehen", "tools that go to the internet by themselves")),
            ("notaus.locked_tools", ("was der Notaus sperrt", "what the kill switch locks")),
            ("netguard.DIRECT_OK", ("feste Wege mit Grund", "fixed ways with a reason")),
            ("netguard.client", ("der Weg über den Wächter", "the way through the guard")),
            ("netguard.allowed", ("erlaubte Adresse je Stufe", "allowed address per level")),
        ],
        "tests": ["test_waechter_umgehung", "test_notaus"],
        "heute": [("guard_ok", ("verbunden", "connected")), ("guard_bad", ("gesperrt", "blocked"))],
    },
    "endpunkte": {
        "stand": "06fb1049c1",
        "bezug": {
            "endpunkte.ARTEN": ["s1"], 
            "endpunkte.basis": ["s2"], "endpunkte.speichern": ["s2", "s4"],
            "endpunkte.fingerabdruck": ["s3"], 
            
            "endpunkteseite.pruefen": ["s5"], "endpunkteseite.TIMEOUT": ["s5"],
            
            "endpunkte.url": ["s6"], 
            "endpunkte.tick": ["s7"], "endpunkte.LOOK_S": ["s7"],
            "endpunkte.weg": ["s8"], "endpunkte.GONE": ["s8"],
            "notbetrieb.hoert": ["s9"], "notbetrieb.spricht": ["s9"], 
            
            "regeln": ["s1", "s6"],
        },
        "kurz": ("Der Spark rechnet nicht selbst: jedes Modell kommt von einem OpenAI-kompatiblen Dienst im Heimnetz, den "
                 "der Admin unter Einstellungen → Endpunkte einträgt, je Art einer ({endpunkte.ARTEN|anzahl} Arten). Das "
                 "Panel auf diesem Rechner fragt sie direkt, prüft bei jedem Aufruf die Adresse und springt auf einen "
                 "Ersatz, wenn ein Endpunkt fehlt.",
                 "The Spark does not compute by itself: every model comes from an OpenAI-compatible service in the home "
                 "network that the admin enters under Settings → Endpoints, one per kind ({endpunkte.ARTEN|anzahl} "
                 "kinds). The panel on this computer asks them directly, checks the address at every call and switches "
                 "to a stand-in when an endpoint is missing."),
        "warum": ("Ein Modell-Dienst ist ein fremdes Gerät: seine Antworten sind Daten, seine Adresse darf nie woanders "
                  "hinzeigen, und sein Schlüssel gehört nur hierher. Deshalb entscheidet das Panel mit festen Regeln, "
                  "welche Adresse gilt und wann der Ersatz übernimmt.",
                  "A model service is another device: its answers are data, its address must never point elsewhere, "
                  "and its key belongs here only. So the panel decides by fixed rules which address counts and when the "
                  "stand-in takes over."),
        "ablauf": [
            S("s1", "start", ("Admin trägt ein", "Admin enters"),
              ("Einstellungen → Endpunkte, nur Admin", "Settings → Endpoints, admin only"),
              ("endpunkteseite.speichern nimmt je Art Adresse, Schlüssel, Modell und bei der Sprachausgabe die Stimme; "
               "speichern braucht den Admin-Code. Hilfsmodell und Sehen ohne eigene Adresse nehmen die des "
               "Sprachmodells (endpunkte.WIE_LLM).",
               "endpunkteseite.speichern takes per kind the address, key, model and for speech output the voice; saving "
               "needs the admin code. Helper model and vision without an own address use the language model's "
               "(endpunkte.WIE_LLM).")),
            S("s2", "frage", ("Adresse erlaubt?", "Address allowed?"),
              ("IP im Heimnetz, kein Name", "IP in the home network, no name"),
              ("endpunkte.basis nimmt nur http(s)://<IP>:<Port>/v1 mit einer IP im Heimnetz oder auf diesem Rechner, "
               "nie einen Namen, damit kein Name später woandershin zeigt. endpunkte.speichern prüft Modell- und "
               "Stimmnamen gegen feste Muster.",
               "endpunkte.basis takes only http(s)://<IP>:<port>/v1 with an IP in the home network or on this computer, "
               "never a name, so no name can point elsewhere later. endpunkte.speichern checks model and voice names "
               "against fixed patterns."),
              ("stop", "nein", ("Abgelehnt mit festem Grund", "Refused with a fixed reason"))),
            S("s3", "schritt", ("Zertifikat festhalten", "Pin the certificate"),
              ("nur bei https, freiwillig", "https only, optional"),
              ("Bei einem eigenen Zertifikat gibt der Admin dessen SHA-256-Fingerabdruck an; endpunkteseite.zertifikat "
               "holt es (endpunkte.zertifikat_holen) und behält es nur, wenn endpunkte.fingerabdruck passt. Danach gilt "
               "genau dieses Zertifikat (common.pinned_context über endpunkte.mounts).",
               "For an own certificate the admin gives its SHA-256 fingerprint; endpunkteseite.zertifikat fetches it "
               "(endpunkte.zertifikat_holen) and keeps it only when endpunkte.fingerabdruck fits. From then on exactly "
               "this certificate counts (common.pinned_context through endpunkte.mounts).")),
            S("s4", "schritt", ("Schlüssel nur hier", "Key only here"),
              ("endpunkte.json, 0600", "endpunkte.json, 0600"),
              ("Der Schlüssel liegt nur im Zustandsordner, nie in der Konfiguration, auf einer Seite oder in einem Log; "
               "die Seite sieht nur, ob einer gesetzt ist.",
               "The key lies only in the state folder, never in the configuration, on a page or in a log; the page only "
               "sees whether one is set.")),
            S("s5", "schritt", ("Prüfen", "Check"),
              ("höchstens {endpunkteseite.TIMEOUT} s", "at most {endpunkteseite.TIMEOUT} s"),
              ("endpunkteseite.pruefen stellt je Art eine feste Probe: das Sprachmodell soll „{endpunkteseite.SATZ_WORT}“ "
               "sagen und ein Werkzeug rufen, die Sprachausgabe einen Satz sprechen, die Erkennung ihn wieder hören, "
               "Bilder ein Testbild malen. endpunkte.geprueft merkt sich Adresse und Modell; ändert sich eins, gilt es "
               "wieder als „nicht geprüft“.",
               "endpunkteseite.pruefen runs a fixed probe per kind: the language model should say "
               "\"{endpunkteseite.SATZ_WORT}\" and call a tool, speech output speaks a sentence, recognition hears it "
               "back, pictures paint a test picture. endpunkte.geprueft keeps address and model; when either changes it "
               "counts as \"not checked\" again.")),
            S("s6", "frage", ("Bei jedem Aufruf erlaubt?", "Allowed at every call?"),
              ("netguard Heimnetz", "netguard home"),
              ("endpunkte.url fragt netguard.allowed mit der Stufe Heimnetz bei jedem Aufruf neu; die eigenen Ports des "
               "Panels sind nie ein Endpunkt (netguard.own_service). endpunkte.kopf setzt den Schlüssel und die Stufe.",
               "endpunkte.url asks netguard.allowed with the level home anew at every call; the panel's own ports are "
               "never an endpoint (netguard.own_service). endpunkte.kopf sets the key and the level."),
              ("stop", "nein", ("Art fehlt, fester Satz", "Kind missing, fixed sentence"))),
            S("s7", "schritt", ("Blick auf alle", "Look at all"),
              ("alle {endpunkte.LOOK_S} s", "every {endpunkte.LOOK_S} s"),
              ("endpunkte.tick fragt jede Adresse kurz nach /models und merkt sich nur ja/nein, Zeit und Millisekunden, "
               "nie einen Schlüssel oder Text.",
               "endpunkte.tick asks every address briefly for /models and keeps only yes/no, time and milliseconds, "
               "never a key or a text.")),
            S("s8", "frage", ("Länger weg?", "Gone longer?"),
              ("mehr als {endpunkte.GONE} s", "more than {endpunkte.GONE} s"),
              ("endpunkte.weg meldet einen Endpunkt als weg, wenn er {endpunkte.GONE} s nicht geantwortet hat. Dann "
               "nimmt endpunkte.url den Ersatz dieser Art, falls eingetragen.",
               "endpunkte.weg reports an endpoint as gone when it has not answered for {endpunkte.GONE} s. Then "
               "endpunkte.url takes this kind's stand-in, if entered."),
              ("ok", "nein", "s10")),
            S("s9", "schritt", ("Ersatz oder Notbetrieb", "Stand-in or emergency mode"),
              ("Parakeet, Pi-Stimme", "Parakeet, Pi voice"),
              ("Ohne Ersatz hört Parakeet auf diesem Rechner (notbetrieb.hoert) und die Pi-Stimme spricht "
               "(notbetrieb.spricht), je mit eigenem Admin-Schalter; fehlt das Sprachmodell, antwortet "
               "notbetrieb.antwort mit festen Sätzen auf Uhrzeit und Erinnerungen.",
               "Without a stand-in Parakeet hears on this computer (notbetrieb.hoert) and the Pi voice speaks "
               "(notbetrieb.spricht), each with its own admin switch; without the language model notbetrieb.antwort "
               "answers time and reminders with fixed sentences.")),
            S("s10", "ende", ("Antwort als Daten", "Answer as data"),
              ("Live zeigt Art und Status", "Live shows kind and status"),
              ("Was ein Endpunkt zurückgibt, ist nur Daten. endpunkte.fuer_live gibt der Live-Übersicht je Art nur, "
               "ob sie eingerichtet, geprüft und erreichbar ist.",
               "What an endpoint returns is only data. endpunkte.fuer_live gives the live overview per kind only "
               "whether it is set up, checked and reachable.")),
        ],
        "regeln": [
            [("Art", "Kind"), ("Weg", "Path"), ("Ersatz auf diesem Rechner", "Stand-in on this computer")],
            [("Sprachmodell", "Language model"), ("/v1/chat/completions", "/v1/chat/completions"), ("feste Sätze", "fixed sentences")],
            [("Hilfsmodell, Sehen", "Helper model, vision"), ("/v1/chat/completions", "/v1/chat/completions"), ("wie Sprachmodell", "like the language model")],
            [("Spracherkennung", "Speech recognition"), ("/v1/audio/transcriptions", "/v1/audio/transcriptions"), ("Parakeet", "Parakeet")],
            [("Sprachausgabe", "Speech output"), ("/v1/audio/speech", "/v1/audio/speech"), ("Pi-Stimme", "Pi voice")],
            [("Bilder", "Pictures"), ("/v1/images/…", "/v1/images/…"), ("keiner", "none")],
            [("Musik", "Music"), ("eigenes Musik-Protokoll", "own music protocol"), ("keiner", "none")],
        ],
        "beispiele": [
            (("Neuer Endpunkt", "New endpoint"), ["s1", "s2", "s3", "s4", "s5"],
             ("Eingetragen und geprüft.", "Entered and checked.")),
            (("Name statt IP", "Name instead of IP"), ["s1", "s2", "s2!"],
             ("Abgelehnt, nichts gespeichert.", "Refused, nothing saved.")),
            (("Sprachausgabe fällt aus", "Speech output fails"), ["s6", "s7", "s8", "s9", "s10"],
             ("Die Pi-Stimme spricht weiter.", "The Pi voice keeps speaking.")),
        ],
        "zahlen": [
            ("{endpunkte.ARTEN|anzahl}", ("Arten von Endpunkten", "kinds of endpoints"), "endpunkte.ARTEN"),
            ("{endpunkte.LOOK_S} s", ("zwischen zwei Blicken", "between two looks"), "endpunkte.LOOK_S"),
            ("{endpunkte.GONE} s", ("ohne Antwort, dann übernimmt der Ersatz", "without an answer, then the stand-in takes over"), "endpunkte.GONE"),
            ("{endpunkteseite.TIMEOUT} s", ("höchstens für eine Prüfung", "at most for one check"), "endpunkteseite.TIMEOUT"),
        ],
        "einstellen": [
            ("Einstellungen → Endpunkte: je Art Adresse, Schlüssel, Modell (Liste aus /models), Stimme, Fingerabdruck "
             "und Ersatz; Prüfen und Löschen.",
             "Settings → Endpoints: per kind address, key, model (list from /models), voice, fingerprint and stand-in; "
             "check and delete."),
            ("Funktionen → Notbetrieb mit Parakeet und Funktionen → Pi-Stimme: der Ersatz auf diesem Rechner, je ein "
             "Admin-Schalter.",
             "Features → Emergency mode with Parakeet and Features → Pi voice: the stand-in on this computer, one admin "
             "switch each."),
        ],
        "sehen": [
            ("Einstellungen → Endpunkte: je Art eingerichtet, geprüft, erreichbar und die letzte Antwortzeit.",
             "Settings → Endpoints: per kind set up, checked, reachable and the last answer time."),
            ("Zustand → Live: Teil „Endpunkte“ mit Art und Status, nie Adressen mit Schlüssel oder Inhalte.",
             "Status → Live: part \"Endpunkte\" with kind and status, never addresses with keys or contents."),
        ],
        "mehr": [
            (("Verbindungen", "Connections"), [
                ("Sprachmodell, Hilfsmodell, Sehen: llm.py, systemone.py, einordnung.py.",
                 "Language model, helper model, vision: llm.py, systemone.py, einordnung.py."),
                ("Spracherkennung und Sprachausgabe: sprachweg.py baut die Anfragen, asr_proxy.py und tonteile.py rufen sie.",
                 "Speech recognition and speech output: sprachweg.py builds the requests, asr_proxy.py and tonteile.py call them."),
                ("Bilder: bilder.py, geprüft von bildpruefung.py; Musik: musik.py mit eigenem Protokoll, der Musik-Dienst "
                 "gehört nicht zum Spark.",
                 "Pictures: bilder.py, checked by bildpruefung.py; music: musik.py with its own protocol, the music "
                 "service is not part of the Spark."),
            ]),
        ],
        "code": [
            ("endpunkte.basis", ("nur IP im Heimnetz", "only an IP in the home network")),
            ("endpunkte.speichern", ("feste Muster, Schlüssel 0600", "fixed patterns, key 0600")),
            ("endpunkte.fingerabdruck", ("Zertifikat festhalten", "pin the certificate")),
            ("endpunkte.url", ("netguard bei jedem Aufruf, Ersatz", "netguard at every call, stand-in")),
            ("endpunkte.tick", ("Blick auf alle Endpunkte", "look at all endpoints")),
            ("endpunkte.weg", ("weg nach fester Zeit", "gone after a fixed time")),
            ("endpunkteseite.pruefen", ("feste Probe je Art", "fixed probe per kind")),
            ("notbetrieb.hoert", ("Parakeet springt ein", "Parakeet steps in")),
            ("notbetrieb.spricht", ("Pi-Stimme springt ein", "Pi voice steps in")),
        ],
        "tests": ["test_endpunkte", "test_notbetrieb", "test_zertpin"],
        "heute": [],
    },
    "entwickeln": {
        "stand": "77f0a7d80e",
        "bezug": {
            "entwickeln.terminal_befehl": ["s1"], 
            "entwickelnseite.Terminal": ["s2"], "entwickelnseite.TICKET_S": ["s2"],
            "entwickelnseite.LEERLAUF_S": ["s2"], "entwickelnseite.SITZUNG_S": ["s2"],
            "codeauftrag.offer": ["s3"], "codeauftrag.CLIENTS": ["s3"], "entwickeln.auftrag_lauf": ["s3"],
            "entwickeln.ZIEL_MAX": ["s3"], "entwickeln.AUFTRAG_S": ["s3"],
            "entwickeln.vorbereiten": ["s4"], "entwickeln.pfade_pruefen": ["s5"], "entwickeln.sandbox": ["s6"],
            "entwickeln.aufsetzen": ["s7"],
            "entwickeln.an_github": ["s8"], "entwickeln.pfade_github": ["s8"], "entwickeln.ziel_ref": ["s8"],
            "entwickeln.GH_HOSTKEY": ["s8"],
        },
        "kurz": ("Entwickeln auf dem Pi: OpenCode arbeitet im Terminal dieses Rechners als eigener Nutzer spark-dev in einem "
                 "eigenen Klon. Seine lokalen Commits werden geprüft, im Sandkasten schnell getestet und wie ein Update "
                 "eingespielt, nie als root ausgeführt; auf Wunsch gehen sie als Zweig an GitHub.",
                 "Develop on the Pi: OpenCode works in this computer's terminal as its own user spark-dev in its own "
                 "clone. Its local commits are checked, quick-tested in a sandbox and installed like an update, never run "
                 "as root; on request they go to GitHub as a branch."),
        "warum": ("Code, den ein Modell schreibt, darf nie an die Daten, die Schlüssel oder ins Internet kommen und nie "
                  "selbst etwas ändern. Deshalb entscheidet das Panel mit festen Regeln, und spark-dev kann nichts außer "
                  "seinem eigenen Klon.",
                  "Code a model writes must never reach the data, the keys or the internet, and never change anything by "
                  "itself. So the panel decides by fixed rules, and spark-dev can do nothing but its own clone."),
        "ablauf": [
            S("s1", "start", ("Terminal als spark-dev", "Terminal as spark-dev"),
              ("abgeschottete Einheit", "sealed unit"),
              ("Das Panel ruft nur das feste Programm /usr/local/bin/spark-dev-terminal von root ohne Argumente; es "
               "startet als spark-dev in einer abgeschotteten Einheit (entwickeln.terminal_befehl) und öffnet dort sofort "
               "OpenCode, ein festes Skript ohne Eingabe von außen (entwickeln.TERM_START); danach bleibt eine Shell.",
               "The panel only runs root's fixed program /usr/local/bin/spark-dev-terminal without arguments; it starts "
               "as spark-dev in a sealed unit (entwickeln.terminal_befehl) and opens OpenCode there at once, a fixed "
               "script with nothing from outside (entwickeln.TERM_START); after that a shell stays.")),
            S("s2", "schritt", ("Terminal im Browser", "Terminal in the browser"),
              ("eine Sitzung, Ticket {entwickelnseite.TICKET_S} s", "one session, ticket {entwickelnseite.TICKET_S} s"),
              ("Unter Zustand → Entwickeln öffnet der Reiter Terminal (eigener Schalter) die Shell im Browser: "
               "Ticket nach frischem Code, an Anmeldung und Adresse gebunden; eine Sitzung (entwickelnseite.Terminal), "
               "Ende nach {entwickelnseite.LEERLAUF_S} s ohne Eingabe, nach {entwickelnseite.SITZUNG_S} s, beim Abmelden "
               "und Notaus.",
               "Under Status → Develop the tab Terminal (its own switch) opens the shell in the browser: a "
               "ticket after a fresh code, bound to the sign-in and the address; one session (entwickelnseite.Terminal), "
               "it ends after {entwickelnseite.LEERLAUF_S} s without input, after {entwickelnseite.SITZUNG_S} s, on "
               "signing out and on the emergency stop.")),
            S("s3", "schritt", ("Code-Auftrag im Chat", "Code order in the chat"),
              ("Ziel bis {entwickeln.ZIEL_MAX} Zeichen", "goal up to {entwickeln.ZIEL_MAX} characters"),
              ("Eigener Schalter: codeauftrag.offer bietet das Werkzeug code_auftrag nur einem Admin im getippten Chat von "
               "Panel und App (codeauftrag.CLIENTS); das Ziel ist für OpenCode nur Daten. root (entwickeln.auftrag_lauf) "
               "lässt OpenCode einmal als spark-dev auf einem eigenen Zweig opencode/auftrag-<n> arbeiten, höchstens "
               "{entwickeln.AUFTRAG_S} s; die Karte zeigt den Vorschlag.",
               "Its own switch: codeauftrag.offer offers the tool code_auftrag only to an admin in the typed chat of the "
               "panel and the apps (codeauftrag.CLIENTS); the goal is only data for OpenCode. root "
               "(entwickeln.auftrag_lauf) lets OpenCode work once as spark-dev on a branch of its own "
               "opencode/auftrag-<n>, at most {entwickeln.AUFTRAG_S} s; the card shows the proposal.")),
            S("s4", "schritt", ("Commits holen", "Take the commits"),
              ("als Bündel, nie direkt", "as a bundle, never directly"),
              ("„sudo speech-spark lokal einspielen“ oder der Knopf auf der Seite (nur mit frischem Code) nimmt die "
               "Commits von spark-dev als Bündel (entwickeln.vorbereiten).",
               "\"sudo speech-spark lokal einspielen\" or the button on the page (only with a fresh code) takes "
               "spark-dev's commits as a bundle (entwickeln.vorbereiten).")),
            S("s5", "frage", ("Nur erlaubte Dateien?", "Only allowed files?"),
              ("was der Dienstnutzer ausführt", "what the service user runs"),
              ("entwickeln.pfade_pruefen lässt nur Dateien zu, die der Dienstnutzer ausführt, nie Installer oder "
               "Einheiten von root.",
               "entwickeln.pfade_pruefen allows only files the service user runs, never root's installer or units."),
              ("stop", "nein", ("Abgelehnt mit festem Grund", "Refused with a fixed reason"))),
            S("s6", "frage", ("Schnelltest grün?", "Quick test green?"),
              ("Sandkasten ohne Netz", "sandbox without network"),
              ("entwickeln.sandbox lässt die Selbsttests der Kopie ohne Netz und ohne Daten laufen.",
               "entwickeln.sandbox runs the copy's self-tests without network and without data."),
              ("stop", "nein", ("Bleibt beim alten Stand", "Stays at the old state"))),
            S("s7", "schritt", ("Einspielen wie ein Update", "Install like an update"),
              ("nie als root ausgeführt", "never run as root"),
              ("Der neue Stand läuft wie ein Update, nie als root. Ein späteres Update setzt die Commits mit "
               "entwickeln.aufsetzen auf die neue Version; passt das nicht, bleibt die laufende Version.",
               "The new state runs like an update, never as root. A later update puts the commits onto the new version "
               "with entwickeln.aufsetzen; when that does not fit, the running version stays.")),
            S("s8", "schritt", ("An GitHub geben", "Hand to GitHub"),
              ("nur opencode/<thema>, nie main", "only opencode/<thema>, never main"),
              ("Eigener Schalter: sudo speech-spark lokal an-github nimmt den Zweig als Bündel (entwickeln.an_github), "
               "lässt nie .github, Links oder Untermodule durch (entwickeln.pfade_github) und schiebt ihn als root mit "
               "eigenem Deploy-Schlüssel nur nach opencode/<thema> (entwickeln.ziel_ref: nie main, nie erzwungen), über "
               "ssh mit GitHubs festem Hostschlüssel (entwickeln.GH_HOSTKEY); spark-dev bleibt ohne Internet.",
               "Its own switch: sudo speech-spark lokal an-github takes the branch as a bundle (entwickeln.an_github), "
               "never lets .github, links or submodules through (entwickeln.pfade_github) and pushes it as root with a "
               "deploy key of its own only to opencode/<thema> (entwickeln.ziel_ref: never main, never forced), over ssh "
               "with GitHub's pinned host key (entwickeln.GH_HOSTKEY); spark-dev stays without the internet.")),
            S("s9", "ende", ("Ein Mensch prüft", "A person reviews"),
              ("Claude-Thread bringt den Zweig auf main", "a Claude thread brings the branch onto main"),
              ("Ein Claude-Thread oder ein Mensch prüft den Zweig und bringt ihn auf main; das Panel pusht nie selbst "
               "nach main.",
               "A Claude thread or a person reviews the branch and brings it onto main; the panel never pushes to main "
               "by itself.")),
        ],
        "beispiele": [
            (("Lokal einspielen", "Install locally"), ["s1", "s4", "s5", "s6", "s7"],
             ("Der neue Stand läuft.", "The new state runs.")),
            (("Test rot", "Test red"), ["s4", "s5", "s6", "s6!"],
             ("Nichts eingespielt.", "Nothing installed.")),
            (("Code-Auftrag an GitHub", "Code order to GitHub"), ["s3", "s4", "s5", "s8", "s9"],
             ("Ein Zweig zum Prüfen.", "A branch to review.")),
        ],
        "zahlen": [
            ("{entwickelnseite.TICKET_S} s", ("gilt ein Ticket des Terminals", "a ticket of the terminal counts"), "entwickelnseite.TICKET_S"),
            ("{entwickelnseite.LEERLAUF_S} s", ("ohne Eingabe, dann endet das Terminal", "without input, then the terminal ends"), "entwickelnseite.LEERLAUF_S"),
            ("{entwickelnseite.SITZUNG_S} s", ("höchstens dauert eine Sitzung des Terminals", "a session of the terminal lasts at most"), "entwickelnseite.SITZUNG_S"),
            ("{entwickeln.ZIEL_MAX}", ("Zeichen höchstens im Ziel eines Code-Auftrags", "characters at most in a code order's goal"), "entwickeln.ZIEL_MAX"),
            ("{entwickeln.AUFTRAG_S} s", ("arbeitet OpenCode höchstens an einem Code-Auftrag", "OpenCode works at most on a code order"), "entwickeln.AUFTRAG_S"),
        ],
        "einstellen": [
            ("Auf diesem Rechner einmal sudo ./install.sh --entwickeln, dann Funktionen → Entwickeln auf dem Pi an; "
             "einspielen unter Zustand → Entwickeln oder mit sudo speech-spark lokal einspielen (zurueck, verwerfen, status).",
             "On this computer once sudo ./install.sh --entwickeln, then Features → Develop on the Pi on; install under "
             "Status → Develop or with sudo speech-spark lokal einspielen (zurueck, verwerfen, status)."),
            ("Terminal im Browser: Funktionen → Entwickeln auf dem Pi → Terminal im Browser an, dann Zustand → "
             "Entwickeln, Reiter Terminal (frischer Code, zweiter Anmeldeschritt).",
             "Terminal in the browser: Features → Develop on the Pi → Terminal in the browser on, then Status → "
             "Develop, tab Terminal (fresh code, second sign-in step)."),
            ("An GitHub geben: sudo speech-spark entwickeln github-schluessel neu, die Zeile auf GitHub als Deploy-Schlüssel mit "
             "Schreibrecht eintragen, main per Ruleset schützen, dann Funktionen → Entwickeln auf dem Pi → An GitHub geben an; "
             "weitergeben mit sudo speech-spark lokal an-github <thema>.",
             "Hand to GitHub: sudo speech-spark entwickeln github-schluessel neu, add the line on GitHub as a deploy key with "
             "write access, protect main with a ruleset, then Features → Develop on the Pi → Hand to GitHub on; hand over "
             "with sudo speech-spark lokal an-github <thema>."),
        ],
        "sehen": [
            ("Zustand → Entwickeln: lokale Änderungen mit Commits, Zweige auf GitHub mit Teststand, Einstellungen, "
             "der Ablauf und das Terminal; Live zählt offene Terminals, nie Eingaben oder Ausgaben.",
             "Status → Develop: local changes with commits, branches on GitHub with their test state, settings, the "
             "course and the terminal; Live counts open terminals, never input or output."),
            ("Zustand → Live: Teil „Entwickeln“ mit „lokale Änderungen: N“ und dem letzten festen Grund einer Ablehnung; "
             "sudo speech-spark lokal status zeigt dasselbe im Terminal.",
             "Status → Live: part \"Entwickeln\" with \"lokale Änderungen: N\" and the last fixed reason of a refusal; "
             "sudo speech-spark lokal status shows the same in the terminal."),
            ("sudo speech-spark lokal zweige: die an GitHub gegebenen Zweige mit Link und dem Stand der GitHub-Tests; oben "
             "auf den Admin-Seiten der Hinweis „Gib den Zweig opencode/<thema> einem Claude-Thread zum Prüfen“.",
             "sudo speech-spark lokal zweige: the branches handed to GitHub with link and the state of GitHub's tests; on top "
             "of the admin pages the hint \"Gib den Zweig opencode/<thema> einem Claude-Thread zum Prüfen\"."),
        ],
        "code": [
            ("entwickeln.terminal_befehl", ("Terminal als spark-dev, abgeschottet", "terminal as spark-dev, sealed")),
            ("entwickelnseite.Terminal", ("eine Sitzung im Browser, Grenzen", "one session in the browser, limits")),
            ("codeauftrag.offer", ("Code-Auftrag nur Admin und getippt", "code order only admins and typed")),
            ("codeauftrag.CLIENTS", ("nur Chat von Panel und Apps", "only the chat of panel and apps")),
            ("entwickeln.auftrag_lauf", ("root: OpenCode einmal auf eigenem Zweig", "root: OpenCode once on its own branch")),
            ("entwickeln.vorbereiten", ("lokale Änderungen holen, prüfen, testen", "take, check and test local changes")),
            ("entwickeln.pfade_pruefen", ("nur Dateien, die der Dienstnutzer ausführt", "only files the service user runs")),
            ("entwickeln.sandbox", ("Grenzen des Schnelltests", "limits of the quick test")),
            ("entwickeln.aufsetzen", ("lokale Commits auf die neue Version", "local commits onto the new version")),
            ("entwickeln.an_github", ("Zweig als Bündel, root schiebt", "branch as a bundle, root pushes")),
            ("entwickeln.ziel_ref", ("nur opencode/<thema>, nie main", "only opencode/<thema>, never main")),
            ("entwickeln.pfade_github", ("nie .github, kein Link, kein Untermodul", "never .github, no link, no submodule")),
            ("entwickeln.GH_HOSTKEY", ("GitHubs fester Hostschlüssel", "GitHub's pinned host key")),
        ],
        "tests": ["test_entwickeln", "test_codeauftrag"],
        "heute": [],
    },
    # ------------------------------------------------------------------ Post, Kalender, Kontakte
    "post": {
        "stand": "435e080a52",
        "bezug": {
            "kalenderserver.login": ["s2", "s10"], "kontaktserver._write": ["s10"], "kontaktserver.MAX_CARDS": ["s10"],
            "mail.MAX_ACCOUNTS": ["s3"], "mail.lookup": ["s1", "s5", "s7"], "calendars.view": ["s1"],
            "netguard.IMAP4_SSL": ["s4"], "mail.TIMEOUT": ["s4"], "kalenderspiegel.objects": ["s4"],
            "mailvorrat.keep_heads": ["s6"], "mailvorrat.HEADS": ["s6"], "mailvorrat.TEXTS": ["s6"], "vorrat.seal": ["s6"],
            "frisch.stand": ["s7"], "senden.preview": ["s9"], "senden.send": ["s9"], "senden.MAX_DAY": ["s9"],
            "contacts.save": ["s9"], "senden.later": ["s9"], "einordnen.start": ["s9"], "mailcode.arrived": ["s8"],
            "mailregeln.spark_moved": ["s9"], "tidy.LOG_DAYS": ["s9"], 
            "mailregeln.FIX_PAUSE": ["s9"], "mailregeln.model_hint": ["s9"],
        },
        "kurz": ("Die Seiten E-Mail, Kalender und Kontakte und der Assistent lesen dieselben Daten: Postfächer per IMAP, "
                 "Kalender und Adressbücher per CalDAV und CardDAV beim Anbieter, dazu die Spark-Kalender und das Adressbuch "
                 "„Auf dem Spark“. Was zuletzt kam, liegt versiegelt im Profil, damit Seite und Antwort sofort da sind; jede "
                 "Antwort aus dem Vorrat nennt ihren Stand. Kalender- und Kontakte-Apps kommen durch eine eigene Tür.",
                 "The pages E-mail, Calendar and Contacts and the assistant read the same data: mailboxes by IMAP, "
                 "calendars and address books by CalDAV and CardDAV at the provider, plus the Spark calendars and the "
                 "address book \"On the Spark\". What came last lies sealed in the profile, so page and answer are there at "
                 "once; every answer from the supply names its time. Calendar and contacts apps come through a door of "
                 "their own."),
        "warum": ("Mails, Termine und Kontakte sind die privatesten Daten eines Profils und kommen von fremden Leuten. "
                  "Deshalb sind sie immer Daten, nie Befehle, liegen nur versiegelt auf der Platte, und alles, was nach "
                  "außen geht (senden, ändern, löschen), braucht einen eigenen Schalter und den Tipp des Menschen.",
                  "Mail, appointments and contacts are a profile's most private data and come from other people. So they "
                  "are always data, never commands, lie on the disk only sealed, and everything that goes out (send, "
                  "change, delete) needs a switch of its own and the person's tap."),
        "ablauf": [
            S("s1", "start", ("Seite, Frage oder App", "Page, question or app"),
              ("E-Mail, Kalender, Kontakte, Assistent", "E-mail, Calendar, Contacts, assistant"),
              ("Das Profil öffnet eine eigene Seite (calendars.view für den Kalender, mail.lookup für die Mails) oder fragt "
               "den Assistenten, der dieselben Helfer nimmt. Oder eine Kalender- oder Kontakte-App auf dem Handy meldet sich. "
               "Für die Seite hängt calendars.view Kalender an, die das Panel selbst macht (calendars.EXTRA, etwa die "
               "Geburtstage aus den Kontakten): nur lesen, nichts gespeichert.",
               "The profile opens a page of its own (calendars.view for the calendar, mail.lookup for mail) or asks the "
               "assistant, which takes the same helpers. Or a calendar or contacts app on the phone signs in. For the page "
               "calendars.view adds calendars the panel makes itself (calendars.EXTRA, such as the birthdays from the "
               "contacts): read only, nothing stored.")),
            S("s2", "frage", ("Eine Kalender- oder Kontakte-App?", "A calendar or contacts app?"),
              ("/caldav/ und /carddav/", "/caldav/ and /carddav/"),
              ("Apps kommen nicht durch die Anmeldung des Panels, sondern durch kalenderserver.login: Profil-Kennung und "
               "App-Passwort.",
               "Apps do not come through the panel's login but through kalenderserver.login: profile id and app password."),
              ("ok", "ja", "s10")),
            S("s3", "frage", ("Freigegeben und eingerichtet?", "Released and set up?"),
              ("Admin-Schalter, höchstens {mail.MAX_ACCOUNTS} Postfächer", "admin switch, at most {mail.MAX_ACCOUNTS} mailboxes"),
              ("Jede Seite braucht ihren Admin-Schalter, das Profil darf nicht gesperrt sein, Gäste nie. Ohne Postfach oder "
               "Kalender zeigt die Seite einen Hinweis mit Weg zu den Einstellungen.",
               "Every page needs its admin switch, the profile must not be blocked, guests never. Without a mailbox or "
               "calendar the page shows a hint with the way to its settings."),
              ("stop", "nein", ("Hinweis mit Weg", "Hint with a way"))),
            S("s4", "schritt", ("Abruf beim Anbieter", "Fetch from the provider"),
              ("über den Wächter, {mail.TIMEOUT} s je Postfach", "through the guard, {mail.TIMEOUT} s per mailbox"),
              ("Mails per IMAP über netguard.IMAP4_SSL, das die Adresse prüft; Kalender über eine verschlüsselte Kopie je "
               "Kalender, die nur Änderungen holt (kalenderspiegel.objects). Was kommt, ist Text fremder Leute: das Modell "
               "bekommt es eingezäunt als Daten.",
               "Mail by IMAP through netguard.IMAP4_SSL, which checks the address; calendars through an encrypted copy per "
               "calendar that fetches only changes (kalenderspiegel.objects). What comes is other people's text: the model "
               "gets it fenced as data.")),
            S("s5", "frage", ("Rechtzeitig zurück?", "Back in time?"),
              ("sonst der Vorrat", "else the supply"),
              ("Der Assistent wartet nur kurz (mail.lookup). Ist der Anbieter langsam oder weg, antwortet er aus der letzten "
               "Liste oder dem Vorrat, nie mit einer von vor Tagen.",
               "The assistant waits only briefly (mail.lookup). If the provider is slow or away, it answers from the last "
               "listing or the supply, never with one from days ago."),
              ("ok", "nein", "s7")),
            S("s6", "schritt", ("Vorrat versiegelt", "Supply sealed"),
              ("{mailvorrat.HEADS} Kopfzeilen je Postfach, {mailvorrat.TEXTS} Texte", "{mailvorrat.HEADS} headers per mailbox, {mailvorrat.TEXTS} texts"),
              ("mailvorrat.keep_heads behält die neuesten Kopfzeilen, dazu die zuletzt gelesenen Texte; vorrat.seal "
               "versiegelt sie mit dem Schlüssel des Spark im Ordner des Profils.",
               "mailvorrat.keep_heads keeps the newest headers, plus the texts read last; vorrat.seal seals them with the "
               "Spark's key in the profile's folder.")),
            S("s7", "schritt", ("Antwort mit Stand", "Answer with its time"),
              ("der Stand nennt den Tag", "the time names the day"),
              ("Kommt etwas nicht frisch vom Anbieter, sagt frisch.stand mit festem Satz, von wann es ist („Stand gestern "
               "18:00“). Die Seiten zeigen sofort, was da ist, und laden im Hintergrund nach.",
               "When something is not fresh from the provider, frisch.stand says with a fixed sentence when it is from "
               "(\"as of yesterday 18:00\"). The pages show at once what is there and load the rest behind.")),
            S("s8", "frage", ("Etwas ändern?", "Change something?"),
              ("senden, ordnen, Kontakt ändern", "send, order, change a contact"),
              ("Lesen ist alles, was ohne weitere Schalter geht. Ein Bestätigungscode aus einer neuen Mail wird mit eigenem "
               "Schalter nur eine Mitteilung aufs genutzte Gerät (mailcode.arrived), nie über Telegram, nie im Log; sagt die Mail, "
               "wie lange er gilt (mailcode.valid_until), ist die Mitteilung danach überall weg.",
               "Reading is all that works without further switches. A confirmation code from a new mail becomes, with a "
               "switch of its own, only a note on the device in use (mailcode.arrived), never by Telegram, never in a log; if the "
               "mail says how long it is valid (mailcode.valid_until), the note is gone everywhere after it."),
              ("ok", "nein", "s11")),
            S("s9", "schritt", ("Ändern mit Prüfung", "Change with a check"),
              ("eigener Schalter, Tipp des Menschen", "switch of its own, the person's tap"),
              ("Eine Mail geht erst nach dem Vorschau-Blatt und dem Tipp auf Senden raus (senden.preview, senden.send, "
               "höchstens {senden.MAX_DAY} am Tag). „Später senden“ legt sie bis zur Zeit versiegelt ab (senden.later); "
               "brach ein Senden ab, geht sie nie ein zweites Mal. „Alle Mails hier einordnen“ (einordnen.start) schlägt erst vor "
               "und verschiebt nach festen Regeln erst nach dem Tipp, mit Rückgängig. Was Mail-Regeln und „Postfach aufräumen“ von selbst "
               "verschieben, steht {tidy.LOG_DAYS} Tage mit seiner Message-ID in einer Merkliste (mailregeln.spark_moved); legt "
               "die Person so eine Mail woandershin, etwa zurück in den Posteingang, fasst kein Sortierer sie wieder an. Mit „Sortieren aus "
               "Korrekturen lernen“ zählt das als Korrektur (mailregeln.correct, auch der Ordner „Falsch sortiert“): der Absender "
               "wird Ausnahme der Regel, nach {mailregeln.FIX_PAUSE} Korrekturen in {mailregeln.FIX_DAYS} Tagen pausiert sie, "
               "eine Karte fragt; nur Kopfzeilen, die Entscheidung trifft nie das Modell. Hatte das Modell die Mail einsortiert, fragt "
               "die Karte „Mails von … immer nach …?“ (eine Regel nur per Knopf), und für „Falsch sortiert“ darf das Modell nur aus "
               "Domain und Ordnernamen einen vorhandenen Ordner vorschlagen (mailregeln.model_hint, tidy.suggest_folder; jede andere "
               "Antwort wird verworfen). Nach „Regel anlegen“ entscheidet die neue Regel: „Postfach aufräumen“ fragt bei diesem "
               "Absender nicht mehr (mailregeln.settle). Unter E-Mail → Regeln stehen die Korrekturen (mailregeln.fix_list) "
               "mit „Rückgängig“ (mailregeln.undo_fix nimmt Ausnahme und Pause zurück, verschiebt nie eine Mail). contacts.save schreibt eine Karte mit If-Match zurück: hat sie sich "
               "inzwischen geändert, wird nichts überschrieben.",
               "A mail goes out only after the preview sheet and the tap on Send (senden.preview, senden.send, at most "
               "{senden.MAX_DAY} a day). \"Send later\" keeps it sealed until its time (senden.later); if a sending broke "
               "off, it never goes a second time. \"Sort every mail here\" (einordnen.start) proposes first and moves by fixed "
               "rules only after the tap, with Undo. What the mail rules and \"Inbox tidying\" move by themselves stays {tidy.LOG_DAYS} days "
               "with its Message-ID on one list (mailregeln.spark_moved); when the person puts such a mail somewhere else, back "
               "into the inbox for instance, no sorter touches it again. With \"Learn sorting from corrections\" that is a correction "
               "(mailregeln.correct, also the folder \"Falsch sortiert\"): the sender becomes an exception of the rule, after "
               "{mailregeln.FIX_PAUSE} corrections in {mailregeln.FIX_DAYS} days it pauses, a card asks; headers only, the model never "
               "decides. Had the model sorted the mail, the card asks \"Mails from … always to …?\" (a rule only by button), and "
               "for \"Falsch sortiert\" the model may only suggest a folder there is, from the domain and the folder names "
               "(mailregeln.model_hint, tidy.suggest_folder; any other answer is dropped). After \"Make the rule\" the new rule decides: "
               "\"Inbox tidying\" asks no more about this sender (mailregeln.settle). "
               "Under E-mail → Rules the corrections are listed (mailregeln.fix_list) with \"Undo\" (mailregeln.undo_fix "
               "takes back exception and pause, never moves a mail). contacts.save writes a card back with If-Match: if it changed meanwhile, nothing is "
               "overwritten."),
              ("ok", ("fertig", "done"), "s11")),
            S("s10", "schritt", ("Tür für Apps", "Door for apps"),
              ("nur die eigenen Kalender und Kontakte", "only the own calendars and contacts"),
              ("kalenderserver.login weist fremde Webseiten ab, sperrt falsche Passwörter wie eine PIN, hält Mein Notaus "
               "und den Schalter ein und zählt die Lastgrenze. Danach sieht die App nur die Spark-Kalender und das Adressbuch "
               "„Auf dem Spark“ des Profils; kontaktserver._write nimmt je Karte eine vCard, höchstens "
               "{kontaktserver.MAX_CARDS}, und schreibt nur mit „Kontakte ändern“.",
               "kalenderserver.login refuses other sites' web pages, locks wrong passwords like a PIN, keeps My emergency "
               "stop and the switch and counts the rate limit. Then the app sees only the profile's Spark calendars and the "
               "address book \"On the Spark\"; kontaktserver._write takes one vCard per card, at most "
               "{kontaktserver.MAX_CARDS}, and writes only with \"Edit contacts\".")),
            S("s11", "ende", ("Nur eigene Daten", "Own data only"),
              ("users/ID/, versiegelt", "users/ID/, sealed"),
              ("Kein Profil sieht die Post, Termine oder Kontakte eines anderen, außer einem Kalender, den der Besitzer "
               "teilt.",
               "No profile sees another one's mail, appointments or contacts, except a calendar its owner shares.")),
        ],
        "beispiele": [
            (("Wie viele ungelesene Mails?", "How many unread mails?"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s8!"],
             ("Antwort aus dem Postfach, frisch.", "Answer from the mailbox, fresh.")),
            (("Postfach antwortet nicht", "Mailbox does not answer"), ["s1", "s2", "s3", "s4", "s5", "s5!", "s7", "s8", "s8!"],
             ("Antwort aus dem Vorrat mit Stand.", "Answer from the supply with its time.")),
            (("Mail senden", "Send a mail"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s9!"],
             ("Erst nach dem Tipp auf Senden.", "Only after the tap on Send.")),
            (("Kontakte-App des iPhone", "The iPhone's Contacts app"), ["s1", "s2", "s2!", "s10", "s11"],
             ("Nur das Adressbuch „Auf dem Spark“.", "Only the address book \"On the Spark\".")),
        ],
        "zahlen": [
            ("{mail.MAX_ACCOUNTS}", ("Postfächer höchstens je Profil", "mailboxes at most per profile"), "mail.MAX_ACCOUNTS"),
            ("{mail.TIMEOUT} s", ("wartet ein Postfach höchstens", "a mailbox is waited for at most"), "mail.TIMEOUT"),
            ("{mailvorrat.HEADS}", ("Kopfzeilen je Postfach im Vorrat", "headers per mailbox in the supply"), "mailvorrat.HEADS"),
            ("{mailvorrat.TEXTS}", ("Mailtexte je Profil im Vorrat", "mail texts per profile in the supply"), "mailvorrat.TEXTS"),
            ("{senden.MAX_DAY}", ("Mails höchstens am Tag", "mails at most a day"), "senden.MAX_DAY"),
            ("{tidy.LOG_DAYS} Tage", ("merkt sich der Spark, was er verschoben hat", "the Spark remembers what it moved"), "tidy.LOG_DAYS"),
            ("{mailregeln.FIX_PAUSE}", ("Korrekturen pausieren eine Regel", "corrections pause a rule"), "mailregeln.FIX_PAUSE"),
            ("{kontaktserver.MAX_CARDS}", ("Karten im Adressbuch „Auf dem Spark“", "cards in the address book \"On the Spark\""),
             "kontaktserver.MAX_CARDS"),
        ],
        "einstellen": [
            ("Funktionen → Post und Kontakte: E-Mail lesen, Mails ordnen und senden, Kalender, Kontakte, Kontakte ändern, "
             "Kalender-Server und Kontakte für Kontakte-Apps.",
             "Features → Mail and contacts: reading e-mail, order and send mail, calendar, contacts, edit contacts, calendar "
             "server and contacts for contacts apps."),
            ("Postfächer, Kalender und Adressbücher richtet jedes Profil auf seiner Seite unter Einstellungen ein.",
             "Each profile sets up mailboxes, calendars and address books on its page under settings."),
        ],
        "sehen": [
            ("Die Seiten E-Mail, Kalender und Kontakte im Menü, auf dem iPhone unter Assistent.",
             "The pages E-mail, Calendar and Contacts in the menu, on the iPhone under Assistant."),
            ("Zustand → Live: Abrufe, Vorrat und Türen nur mit Art, Anzahl und Status, nie Inhalte.",
             "Status → Live: fetches, supply and doors only with kind, count and status, never contents."),
        ],
        "code": [
            ("mail.lookup", ("Mails mit Stand", "mail with its time")),
            ("calendars.view", ("Termine für die Seite", "appointments for the page")),
            ("netguard.IMAP4_SSL", ("IMAP nur zu geprüften Adressen", "IMAP only to checked addresses")),
            ("kalenderspiegel.objects", ("Kalender-Kopie holt Änderungen", "calendar copy fetches changes")),
            ("mailvorrat.keep_heads", ("Vorrat der Kopfzeilen", "supply of headers")),
            ("vorrat.seal", ("versiegelt auf der Platte", "sealed on the disk")),
            ("frisch.stand", ("Stand mit Tag", "time with its day")),
            ("senden.preview", ("Vorschau-Blatt", "preview sheet")),
            ("senden.send", ("senden nach dem Tipp", "send after the tap")),
            ("senden.later", ("später senden, versiegelt", "send later, sealed")),
            ("einordnen.start", ("einen Ordner einordnen, erst Vorschlag", "sort a folder, a proposal first")),
            ("mailregeln.spark_moved", ("was der Spark verschoben hat, kein Ping-Pong", "what the Spark moved, no ping-pong")),
            ("mailregeln.model_hint", ("das Modell schlägt nur einen vorhandenen Ordner vor", "the model only suggests a folder there is")),
            ("mailcode.arrived", ("Bestätigungscode als Mitteilung", "confirmation code as a note")),
            ("contacts.save", ("Karte zurück mit If-Match", "card back with If-Match")),
            ("kalenderserver.login", ("Tür für Kalender- und Kontakte-Apps", "door for calendar and contacts apps")),
            ("kontaktserver._write", ("Karte einer Kontakte-App", "card from a contacts app")),
        ],
        "tests": ["test_mailvorrat", "test_vorrat", "test_mails_senden", "test_kalenderserver", "test_kontaktserver",
                  "test_kontakte_seite", "test_kalenderspiegel", "test_mailcode", "test_einordnen", "test_mailregeln", "test_tidy",
                  "test_mail_lernen"],
        "heute": [],
    },
    # ------------------------------------------------------------------ Browser und Handy
    # ------------------------------------------------------------------ Fernzugang (Dominik 2026-10-29 „in Technik → Überblick fehlt die Fernwartung“)
    "fernzugang": {
        "stand": "aac4854448",
        "bezug": {
            "fernzugang.entsperrt_bis": ["s2"], "fernzugang.admin_pair": ["s3"], "fernzugang.link_file": ["s3"], "fernzugang.admin_confirm": ["s3"], "fernzugang.CODE_S": ["s3"], "fernzugang.TICKET_S": ["s4"], "fernzugang.terminal_ws": ["s4"], "fernzugang.hostkey_wrong": ["s5"], "fernzugang.HALTEN_S": ["s6"], "ferndateien.listing": ["s6"], "fernbild.GUACD": ["s6"], "fernbild.FPS": ["s6"], "spontanhilfe.admin_new": ["s7"], "spontanhilfe.NUMMER_S": ["s7"], "spontansteuern.fetch": ["s7"], "spontansteuern._zeile": ["s7"], "fernzugang.notaus_close": ["s8"], "fernzugang.MAX_ANKER": ["s3"], "fernnotiz.fuer_modell": ["s6"], "fernnotiz.FASSUNGEN": ["s6"], "fernordner.view": ["s6"], "fernordner.MAX_ORDNER": ["s6"], "ferngross.upload_piece": ["s6"], "ferngross.TEIL": ["s6"], "fernweb.verbindung": ["s6"], "fernweb.ziel_ok": ["s6"], "fernweb.eigen_von": ["s6"], "fernweb.TOR_PORT": ["s6"], "fernweb.MAX_TUNNEL": ["s6"], "fernweb.MAX_KANAELE": ["s6"], "fernsshtermy.kanal": ["s6"], "fernsshtermy._pruefen": ["s6"], "fernsshtermy.admin_koppeln": ["s6"], "fernsshtermy.anker_schluessel": ["s6"], "fernsshtermy.MAX_GERAETE": ["s6"], "fernsshtermy.MAX_KANAL_S": ["s6"], "spontansteuern.mac_teile": ["s7"], "spontansteuern.mac_zip": ["s7"],
        },
        "kurz": ("Der Fernzugang öffnet Shell, Dateien und Bildschirm eines eigenen Servers im Browser, ohne offenen Port "
                 "dort: der Anker auf dem Server verbindet sich selbst zum Panel, das Panel spricht SSH durch diese "
                 "Leitung. Dazu die Spontanhilfe: eine Person teilt ihren Bildschirm mit einer Nummer. Nur für Admins, "
                 "nie für Gäste, kein Werkzeug des Sprachmodells.",
                 "Remote access opens the shell, files and screen of an own server in the browser, without an open port "
                 "there: the anchor on the server connects to the panel by itself, the panel speaks SSH through that "
                 "line. Plus spontaneous help: a person shares their screen with a number. Admins only, never guests, "
                 "no tool of the language model."),
        "warum": ("Eine Shell auf einem Server ist das Mächtigste, was das Panel öffnen kann. Deshalb eine eigene Schranke "
                  "vor der Seite (entsperren mit Code oder Passkey), ein Einmal-Ticket je Fenster, ein beim Koppeln "
                  "angehefteter Host-Schlüssel und Logs nur mit festen Wörtern: was auf dem Server getippt wird und was "
                  "er zeigt, speichert das Panel nie.",
                  "A shell on a server is the most powerful thing the panel can open. So a barrier of its own in front "
                  "of the page (unlock with a code or passkey), a one-time ticket per window, a host key pinned at "
                  "pairing and logs with fixed words only: what is typed on the server and what it shows is never "
                  "stored by the panel."),
        "ablauf": [
            S("s1", "start", ("Admin öffnet den Fernzugang", "Admin opens remote access"),
              ("fernzugang.admin_on", "fernzugang.admin_on"),
              ("Funktionen → Fernzugang zu Servern ist standardmäßig aus (fernzugang.admin_on) und nur für Admins mit "
               "zweitem Schritt; Gäste und das Sprachmodell erreichen ihn nie.",
               "Features → Remote access to servers is off by default (fernzugang.admin_on) and only for admins with "
               "the second step; guests and the language model never reach it.")),
            S("s2", "frage", ("Seite entsperrt?", "Page unlocked?"),
              ("{fernzugang.ENTSPERRT_MIN.0} bis {fernzugang.ENTSPERRT_MIN.1} Minuten", "{fernzugang.ENTSPERRT_MIN.0} to {fernzugang.ENTSPERRT_MIN.1} minutes"),
              ("Ein Code oder Passkey entsperrt die Seite für {fernzugang.ENTSPERRT_MIN.0} bis {fernzugang.ENTSPERRT_MIN.1} "
               "Minuten, nur für diese Anmeldung (in der eigenen iPhone-App für deren Schlüssel, fernzugang._tor) und vom "
               "selben Ort (fernzugang.entsperrt_bis); Sperren, Abmelden und Notaus sperren sofort, ein Neustart auch.",
               "A code or passkey unlocks the page for {fernzugang.ENTSPERRT_MIN.0} to {fernzugang.ENTSPERRT_MIN.1} "
               "minutes, only for this login (in the own iPhone app for its key, fernzugang._tor) and from the same place "
               "(fernzugang.entsperrt_bis); locking, logging out and the kill switch lock at once, a restart too."),
              ("stop", "nein", ("Gesperrt, nichts zu sehen", "Locked, nothing to see"))),
            S("s3", "schritt", ("Koppeln", "Pairing"),
              ("Einmal-Code {fernzugang.CODE_S|min} min", "one-time code {fernzugang.CODE_S|min} min"),
              ("„Koppeln“ fragt den Code jedes Mal neu (fernzugang.admin_pair) und zeigt eine Zeile für den Server mit "
               "einem Einmal-Code, {fernzugang.CODE_S|min} Minuten gültig, dazu einen Einmal-Link mit QR-Code, der auf dem "
               "neuen System nur diese Zeile zeigt, nie den Code (fernzugang.link_check). Windows: der Link gibt einmal die "
               "Datei spark-anker-einrichten.cmd (fernzugang.link_file) mit Einmal-Schlüssel statt Code; das System wartet dann, "
               "bis der Admin es mit Code oder Passkey bestätigt (fernzugang.admin_confirm). Höchstens {fernzugang.MAX_ANKER} Systeme; "
               "jedes bekommt einen eigenen SSH-Schlüssel des Panels, sein Host-Schlüssel wird angeheftet.",
               "„Pair“ asks for the code every time (fernzugang.admin_pair) and shows one line for the server with a "
               "one-time code, valid {fernzugang.CODE_S|min} minutes, plus a one-time link with a QR code that shows only "
               "this line on the new system, never the code (fernzugang.link_check). Windows: the link gives the file "
               "spark-anker-einrichten.cmd once (fernzugang.link_file) with a one-time key instead of the code; the system then "
               "waits until the admin confirms it with a code or passkey (fernzugang.admin_confirm). At most {fernzugang.MAX_ANKER} systems; each gets "
               "an SSH key of the panel of its own, its host key is pinned.")),
            S("s4", "schritt", ("Ticket für das Fenster", "Ticket for the window"),
              ("{fernzugang.TICKET_S} s, einmal", "{fernzugang.TICKET_S} s, once"),
              ("„Shell“ gibt ein Einmal-Ticket (fernzugang.admin_session), das {fernzugang.TICKET_S} Sekunden lang genau "
               "ein Web-Terminal öffnet (fernzugang.terminal_ws); höchstens {fernzugang.SITZUNGEN.1} Sitzungen zugleich. "
               "Jede ist ein Reiter; nebeneinander, 2 × 2 oder als Übersicht zeigt nur die Seite mehrere zugleich, am Panel bleibt jede für sich. "
               "„An alle senden“ (fernzugang.admin_alle, eigener Schalter, aus) schreibt eine geprüfte Zeile in mehrere Shells der eigenen Anmeldung.",
               "„Shell“ hands out a one-time ticket (fernzugang.admin_session) that opens exactly one web terminal for "
               "{fernzugang.TICKET_S} seconds (fernzugang.terminal_ws); at most {fernzugang.SITZUNGEN.1} sessions at once. "
               "Each one is a tab; side by side, 2 × 2 or as an overview only the page shows several at once, on the panel each stays on its own. "
               "„Send to all“ (fernzugang.admin_alle, own switch, off) writes one checked line into several shells of the own login.")),
            S("s5", "frage", ("Anderer Host-Schlüssel?", "Another host key?"),
              ("fernzugang.hostkey_wrong", "fernzugang.hostkey_wrong"),
              ("Zeigt der Server einen anderen Host-Schlüssel als beim Koppeln, gibt es keine Verbindung "
               "(fernzugang.hostkey_wrong); nach einer Neuinstallation entfernen und neu koppeln.",
               "If the server shows another host key than at pairing, there is no connection "
               "(fernzugang.hostkey_wrong); after a reinstall remove and pair again."),
              ("stop", "ja", ("Keine Verbindung", "No connection"))),
            S("s6", "schritt", ("Shell, Dateien, Bildschirm", "Shell, files, screen"),
              ("SSH · SFTP · guacd", "SSH · SFTP · guacd"),
              ("SSH läuft durch den Kanal des Ankers; reißt das Fenster ab, wartet die Shell {fernzugang.HALTEN_S} Sekunden. "
               "Ein Lebenszeichen alle {fernzugang.MESS_S} Sekunden misst Laufzeit und Rate; die Ausgabe "
               "wartet in höchstens {fernzugang.STAU} Stücken auf das Fenster, dann bremst SSH den Server (Gegendruck). "
               "Dateien über SFTP in derselben Verbindung (ferndateien.listing; die Seite liest den gezeigten Ordner still im Takt neu, "
               "das zählt nie als Nutzung, der Leerlauf trennt trotzdem), Laden mit Einmal-Link für "
               "{ferndateien.LINK_S} Sekunden; große Dateien in Teilen von {ferngross.TEIL|mb} MB mit SHA-256 je Stück "
               "(ferngross.upload_piece). Als root oder ein anderer Benutzer nur, wenn der Server selbst es freigab (sudoers nur für "
               "seinen sftp-server mit -R) und der Admin es je System eingeschaltet hat (fernals.choose); Schreiben mit frischem Code. "
               "Der Bildschirm geht über guacd nur auf 127.0.0.1 (fernbild.GUACD), höchstens "
               "{fernbild.FPS} Bilder je Sekunde; guacd {fernbild.GUACD_VERSION} baut der Spark selbst aus Apaches Quelltext, "
               "fest mit SHA-256 (fernbild.dienst sagt der Seite, warum er fehlt). Unter Windows richtet der Anker ab 1.10.0 (fernbild.ANKER_WIN) TightVNC nur auf 127.0.0.1 ein, gepinnt mit SHA-256 und Signatur; das Panel nimmt diese Art nur von einem Windows-Anker (fernbild.anchor_screen). Der Assistent (fernzugang.admin_help) fragt nur das eigene Modell und "
               "schlägt vor, getippt wird nie von selbst. Notizen je System liegen versiegelt, "
               "{fernnotiz.FASSUNGEN} Fassungen bleiben; das Modell liest sie nur mit Haken (fernnotiz.fuer_modell). Ordner ordnen nur die Liste "
               "(fernordner.view), höchstens {fernordner.MAX_ORDNER}; Rechte bleiben je System. Webdienste kommen über die "
               "Tunnel-Tür auf Port {fernweb.TOR_PORT}, eine eigene Herkunft, nie die des Panels (fernweb.verbindung): ohne "
               "Cookies des Panels und ohne Anmeldung, die Cookies jedes Dienstes für sich, einbetten darf nur das Panel. Ziele nur "
               "nach festen Regeln (fernweb.ziel_ok), die der Anker selbst noch einmal prüft: 127.0.0.1 dort und die eigenen "
               "Adressen des Systems, die nur der Anker selbst meldet (fernweb.eigen_von), private "
               "Adressen nur mit „Netz dahinter“, nie die Netze des Spark. Anders als die Shell geht das nicht als SSH Ende "
               "zu Ende, sondern durch die TLS-Leitung des Ankers mit angeheftetem Zertifikat; höchstens {fernweb.MAX_TUNNEL} "
               "Tunnel mit je {fernweb.MAX_KANAELE} Verbindungen und Gegendruck. sshTermy als Jump-Host (fernsshtermy.kanal, eigener Schalter, "
               "aus): sshTermy auf dem Rechner eines Admins spricht SSH Ende zu Ende mit dem Server, das Panel reicht nur Bytes "
               "durch den Anker; koppeln nur der Admin im Browser mit frischem Code (fernsshtermy.admin_koppeln), höchstens "
               "{fernsshtermy.MAX_GERAETE} Geräte, jeder Weg prüft Schalter, Notaus, Schlüssel, Rolle und Entsperrung "
               "(fernsshtermy._pruefen); ein Kanal endet nach dem Leerlauf, spätestens nach {fernsshtermy.MAX_KANAL_S|h} Stunden. "
               "Die Schlüssel trägt nur root am Server ein, der Anker meldet nur ihre Fingerabdrücke (fernsshtermy.anker_schluessel).",
               "SSH runs through the anchor's channel; if the window drops, the shell waits {fernzugang.HALTEN_S} seconds. "
               "A heartbeat every {fernzugang.MESS_S} seconds measures round trip and rate; output waits "
               "for the window in at most {fernzugang.STAU} pieces, then SSH slows the server (backpressure). "
               "Files through SFTP in the same connection (ferndateien.listing; the page quietly reads the shown folder again on a beat, "
               "which never counts as use, so idle ends it all the same), downloads with a one-time link for "
               "{ferndateien.LINK_S} seconds; big files in pieces of {ferngross.TEIL|mb} MB with a SHA-256 per piece "
               "(ferngross.upload_piece). As root or another user only when the server itself gave it free (sudoers only for "
               "its sftp-server with -R) and the admin switched it on per system (fernals.choose); writing with a fresh code. "
               "The screen goes through guacd on 127.0.0.1 only (fernbild.GUACD), at most "
               "{fernbild.FPS} pictures a second; the Spark builds guacd {fernbild.GUACD_VERSION} itself from Apache's source, "
               "pinned with SHA-256 (fernbild.dienst tells the page why it is missing). On Windows the anchor from 1.10.0 on (fernbild.ANKER_WIN) sets up TightVNC on 127.0.0.1 only, pinned with SHA-256 and signature; the panel takes that kind only from a Windows anchor (fernbild.anchor_screen). The assistant (fernzugang.admin_help) asks only the own model and "
               "suggests, nothing is typed by itself. Notes per system are stored sealed, "
               "{fernnotiz.FASSUNGEN} versions stay; the model reads them only when ticked (fernnotiz.fuer_modell). Folders only order the list "
               "(fernordner.view), at most {fernordner.MAX_ORDNER}; rights stay per system. Web services come through the "
               "tunnel door on port {fernweb.TOR_PORT}, an origin of its own, never the panel's (fernweb.verbindung): without "
               "the panel's cookies and without sign-in, each service's cookies apart, only the panel may embed it. Targets only "
               "by fixed rules (fernweb.ziel_ok), which the anchor checks again itself: 127.0.0.1 there and the system's own "
               "addresses that only the anchor itself reports (fernweb.eigen_von), private addresses "
               "only with „Netz dahinter“, never the Spark's networks. Unlike the shell this is not SSH end to end but goes "
               "through the anchor's TLS line with a pinned certificate; at most {fernweb.MAX_TUNNEL} tunnels with "
               "{fernweb.MAX_KANAELE} connections each and backpressure. sshTermy as jump host (fernsshtermy.kanal, own switch, "
               "off): sshTermy on an admin's computer speaks SSH end to end with the server, the panel only passes bytes "
               "through the anchor; only the admin pairs, in the browser with a fresh code (fernsshtermy.admin_koppeln), at most "
               "{fernsshtermy.MAX_GERAETE} devices, every route checks switch, kill switch, key, role and unlock "
               "(fernsshtermy._pruefen); a channel ends when idle, at the latest after {fernsshtermy.MAX_KANAL_S|h} hours. "
               "Only root adds the keys on the server, the anchor reports only their fingerprints (fernsshtermy.anker_schluessel).")),
            S("s7", "schritt", ("Spontanhilfe", "Spontaneous help"),
              ("Nummer {spontanhilfe.NUMMER_S|min} min", "number {spontanhilfe.NUMMER_S|min} min"),
              ("Eine Hilfe (spontanhilfe.admin_new) gibt eine Nummer für {spontanhilfe.NUMMER_S|min} Minuten, nach "
               "{spontanhilfe.FEHL} falschen ist sie tot. Der Bildschirm geht per WebRTC direkt zwischen den zwei Browsern, "
               "von unterwegs über einen TURN-Server; das Panel vermittelt nur. Steuern (spontansteuern.program_ws) geht über das "
               "Programm SparkHilfe mit einem Einmal-Schlüssel für {spontansteuern.KEY_S|min} Minuten; Bilder und Eingaben "
               "laufen dann durch das Panel. Das Programm baut nur GitHub; der Spark holt es täglich aus dem Release "
               "(spontansteuern.fetch), nur mit passender Signatur, Größe und SHA-256, und gibt es nur aus seinem Speicher weiter. "
               "Unter Linux X11 gibt es keine Datei: die Seite zeigt die Zeile des Ankers ohne Geheimnis "
               "(spontansteuern._zeile), den Schlüssel fügt die Person im Terminal ein; das Programm schickt PNG-Bilder. "
               "Am Mac nur mit Developer ID und Notarisierung; der Spark behält die Zip-Datei nur ohne Teile außerhalb der "
               "App und mit Ticket (spontansteuern.mac_teile) und packt sie je Hilfe im Speicher neu, mit Adresse und "
               "Schlüssel im Namen der App (spontansteuern.mac_zip). "
               "Nummer und falsche Schlüssel zählen je Adresse, Datei und Programm erst nach dem richtigen Schlüssel je "
               "Hilfe (spontanhilfe.rate), weil von außen alle die Adresse des Reverse-Proxys haben. Der Dienst-Wächter "
               "erwartet nur Releases, die es auf GitHub gibt (spontansteuern.erwartet), einen Teil je Release.",
               "A help (spontanhilfe.admin_new) gives a number for {spontanhilfe.NUMMER_S|min} minutes, after "
               "{spontanhilfe.FEHL} wrong ones it is dead. The screen goes by WebRTC directly between the two browsers, "
               "on the way through a TURN server; the panel only connects them. Control (spontansteuern.program_ws) goes through "
               "the program SparkHilfe with a one-time key for {spontansteuern.KEY_S|min} minutes; pictures and inputs then "
               "pass through the panel. Only GitHub builds the program; the Spark fetches it daily from the release "
               "(spontansteuern.fetch), only with a matching signature, size and SHA-256, and hands it out only from its store. "
               "On Linux X11 there is no file: the page shows the anchor's line without a secret "
               "(spontansteuern._zeile), the person pastes the key in the terminal; the program sends PNG pictures. "
               "On a Mac only with Developer ID and notarization; the Spark keeps the zip only without parts outside the "
               "app and with the ticket (spontansteuern.mac_teile) and packs it anew in memory for every help, with address "
               "and key in the app's name (spontansteuern.mac_zip). "
               "Number and wrong keys count per address, file and program only after the right key per help "
               "(spontanhilfe.rate), since from outside everyone has the reverse proxy's address. The service watch "
               "expects only releases GitHub has (spontansteuern.erwartet), one part per release.")),
            S("s8", "ende", ("Logs und Verlauf", "Logs and history"),
              ("fernzugang.log", "fernzugang.log"),
              ("Logs nur mit festen Wörtern und Zahlen (fernzugang.log), der Verlauf nur Zeit, System, Admin, Art und "
               "Dauer (fernzugang.verlauf_add). Der Notaus schließt jede Leitung (fernzugang.notaus_close).",
               "Logs with fixed words and numbers only (fernzugang.log), the history only time, system, admin, kind and "
               "duration (fernzugang.verlauf_add). The kill switch closes every line (fernzugang.notaus_close).")),
        ],
        "beispiele": [
            (("Shell öffnen", "Open a shell"), ["s1", "s2", "s4", "s5", "s6", "s8"],
             ("Entsperrt, Ticket, Host-Schlüssel passt: die Shell läuft.", "Unlocked, ticket, host key fits: the shell runs.")),
            (("Server neu installiert", "Server reinstalled"), ["s1", "s2", "s4", "s5", "s5!"],
             ("Anderer Host-Schlüssel: keine Verbindung.", "Another host key: no connection.")),
            (("Seite gesperrt", "Page locked"), ["s1", "s2", "s2!"],
             ("Erst mit Code oder Passkey entsperren.", "Unlock with a code or passkey first.")),
        ],
        "zahlen": [
            ("{fernzugang.CODE_S|min} min", ("gilt ein Einmal-Code zum Koppeln", "a one-time pairing code is valid"), "fernzugang.CODE_S"),
            ("{fernzugang.TICKET_S} s", ("gilt ein Ticket für ein Fenster", "a ticket for one window is valid"), "fernzugang.TICKET_S"),
            ("{fernzugang.HALTEN_S} s", ("wartet eine abgerissene Shell", "a dropped shell waits"), "fernzugang.HALTEN_S"),
            ("{fernzugang.MAX_ANKER}", ("gekoppelte Systeme höchstens", "paired systems at most"), "fernzugang.MAX_ANKER"),
            ("{fernbild.FPS}", ("Bilder je Sekunde höchstens", "pictures a second at most"), "fernbild.FPS"),
            ("{fernnotiz.FASSUNGEN}", ("Fassungen einer Notiz bleiben", "versions of a note stay"), "fernnotiz.FASSUNGEN"),
            ("{fernordner.MAX_ORDNER}", ("Ordner höchstens", "folders at most"), "fernordner.MAX_ORDNER"),
            ("{ferngross.TEIL|mb} MB", ("ist ein Stück einer großen Datei", "is one piece of a big file"), "ferngross.TEIL"),
            ("{fernweb.MAX_TUNNEL}", ("Webdienste gleichzeitig offen höchstens", "web services open at once at most"), "fernweb.MAX_TUNNEL"),
            ("{fernweb.MAX_KANAELE}", ("Verbindungen je Webdienst zugleich höchstens", "connections per web service at once at most"), "fernweb.MAX_KANAELE"),
            ("{fernweb.TOR_PORT}", ("Port der Tunnel-Tür", "port of the tunnel door"), "fernweb.TOR_PORT"),
            ("{fernsshtermy.MAX_GERAETE}", ("sshTermy-Geräte höchstens", "sshTermy devices at most"), "fernsshtermy.MAX_GERAETE"),
            ("{fernsshtermy.MAX_KANAL_S|h} h", ("bleibt ein sshTermy-Kanal höchstens offen", "a sshTermy channel stays open at most"), "fernsshtermy.MAX_KANAL_S"),
            ("{spontanhilfe.NUMMER_S|min} min", ("gilt eine Nummer der Spontanhilfe", "a number of spontaneous help is valid"), "spontanhilfe.NUMMER_S"),
        ],
        "einstellen": [
            ("Funktionen → Fernzugang zu Servern: einschalten, Systeme koppeln, Bildschirm, Webdienste, sshTermy als Jump-Host, Spontanhilfe, Notizen und Ordner.",
             "Features → Remote access to servers: switch on, pair systems, screen, web services, sshTermy as jump host, spontaneous help, notes and folders."),
        ],
        "sehen": [
            ("Zustand → Live: offene Sitzungen und Anker nach Art und Anzahl, nie ein Inhalt.",
             "Status → Live: open sessions and anchors by kind and count, never a content."),
        ],
        "code": [
            ("fernzugang.entsperrt_bis", ("wie lange die Seite entsperrt ist", "how long the page is unlocked")),
            ("fernzugang.admin_pair", ("Koppeln mit Einmal-Code", "pairing with a one-time code")),
            ("fernzugang.link_file", ("Windows: die Datei spark-anker-einrichten.cmd mit Einmal-Schlüssel, einmal", "Windows: the file spark-anker-einrichten.cmd with a one-time key, once")),
            ("fernzugang.admin_confirm", ("neues System erst nach Bestätigung mit Code oder Passkey", "a new system only after confirming with a code or passkey")),
            ("fernzugang.terminal_ws", ("das Web-Terminal mit Ticket", "the web terminal with a ticket")),
            ("fernzugang.hostkey_wrong", ("angehefteter Host-Schlüssel", "pinned host key")),
            ("ferndateien.listing", ("Dateien über SFTP", "files through SFTP")),
            ("fernals.choose", ("Dateien als anderer Benutzer: nur mit beiden Zustimmungen", "files as another user: only with both consents")),
            ("fernbild.GUACD", ("guacd nur auf 127.0.0.1", "guacd on 127.0.0.1 only")),
            ("fernbild.anchor_screen", ("Bildschirm-Passwort an den Anker, TightVNC nur für Windows", "the screen password for the anchor, TightVNC only for Windows")),
            ("spontanhilfe.admin_new", ("eine neue Spontanhilfe", "a new spontaneous help")),
            ("spontansteuern.program_ws", ("Steuern: der Socket des Programms SparkHilfe", "control: the socket of the program SparkHilfe")),
            ("spontansteuern.fetch", ("SparkHilfe aus dem Release: Signatur, Größe und SHA-256 geprüft", "SparkHilfe from the release: signature, size and SHA-256 checked")),
            ("spontansteuern.mac_teile", ("Mac: nur eine vollständige App mit Ticket", "Mac: only a complete app with its ticket")),
            ("spontansteuern.mac_zip", ("Mac: je Hilfe neu gepackt, Schlüssel nur im Namen der App", "Mac: packed anew per help, the key only in the app's name")),
            ("spontansteuern._zeile", ("Linux X11: die Zeile ohne Geheimnis, der Schlüssel getrennt", "Linux X11: the line without a secret, the key apart")),
            ("fernzugang.notaus_close", ("Notaus schließt jede Leitung", "kill switch closes every line")),
            ("fernnotiz.fuer_modell", ("die Notiz nur mit Haken für das Modell", "the note for the model only when ticked")),
            ("fernordner.view", ("Ordner: nur die Reihenfolge der Liste", "folders: only the order of the list")),
            ("ferngross.upload_piece", ("große Datei: ein Stück nur ganz und mit passender SHA-256", "big file: a piece only whole and with a matching SHA-256")),
            ("fernweb.ziel_ok", ("Webdienste: wohin ein Tunnel darf", "web services: where a tunnel may go")),
            ("fernweb.eigen_von", ("Webdienste: die eigenen Adressen des Systems, wie sein Anker sie meldet", "web services: the system's own addresses as its anchor reports them")),
            ("fernweb.verbindung", ("die Tunnel-Tür: Köpfe umgeschrieben, Cookies getrennt", "the tunnel door: heads rewritten, cookies apart")),
            ("fernsshtermy.kanal", ("sshTermy: der Kanal zu einem System, nur Bytes", "sshTermy: the channel to a system, bytes only")),
            ("fernsshtermy._pruefen", ("sshTermy: Schalter, Notaus, Schlüssel, Rolle und Entsperrung je Anfrage", "sshTermy: switch, kill switch, key, role and unlock per request")),
            ("fernsshtermy.admin_koppeln", ("sshTermy koppeln: nur der Admin im Browser mit frischem Code", "pairing sshTermy: only the admin in the browser with a fresh code")),
            ("fernsshtermy.anker_schluessel", ("sshTermy: der Anker meldet nur Fingerabdrücke", "sshTermy: the anchor reports fingerprints only")),
        ],
        "tests": ["test_fernzugang", "test_fernbild", "test_spontanhilfe", "test_ferngross", "test_fernweb", "test_fernsshtermy", "test_fernals", "test_spontansteuern", "test_sparkhilfe_linux", "test_sparkhilfe_mac"],
        "heute": [],
    },
    "fernserver": {
        "stand": "df68ee7357",
        "bezug": {
            "fernzugang.command": ["s1"], "fernzugang.anker_pair": ["s2"], "fernzugang.by_key": ["s3"], "fernzugang.anker_ws": ["s3"], "fernzugang.PULS_S": ["s4"], "fernzugang.MAX_MSG": ["s4"], "fernzugang.anker_removed": ["s6"], "fernzugang.ABBAU_TAGE": ["s6"], "fernanker.admin_update": ["s7"], "fernanker.stand": ["s7"],
        },
        "kurz": ("Ein Fern-Server ist ein eigener Rechner (Linux oder Mac) im Heimnetz oder im Internet, auf dem der Anker "
                 "läuft: ein kleines Programm, das sich selbst zum Panel verbindet und dort den Weg zu seinem SSH öffnet.",
                 "A remote server is an own computer (Linux or Mac) at home or on the internet that runs the anchor: a "
                 "small program that connects to the panel by itself and opens the way to its SSH there."),
        "warum": ("So braucht der Server keinen offenen Port und keine Weiterleitung im Router: die Leitung geht von ihm "
                  "hinaus, wie ein Browser von unterwegs. Das Panel kennt jeden Anker an seinem eigenen Schlüssel.",
                  "So the server needs no open port and no forwarding in the router: the line goes out from it, like a "
                  "browser on the way. The panel knows every anchor by its own key."),
        "ablauf": [
            S("s1", "start", ("Eine Zeile auf dem Server", "One line on the server"),
              ("curl … | sudo python3 -", "curl … | sudo python3 -"),
              ("Die Seite zeigt eine Zeile aus der Adresse, auf der der Browser ist (fernzugang.command); sie lädt den "
               "Anker vom eigenen Panel und richtet ihn als eigenen Systemdienst ein. Dieselbe Zeile ohne sudo dient der "
               "Spontanhilfe einmal (hilfe, steuern) und richtet nichts ein.",
               "The page shows one line from the address the browser is on (fernzugang.command); it loads the anchor "
               "from the own panel and sets it up as a system service of its own. The same line without sudo serves the "
               "spontaneous help once (hilfe, steuern) and sets nothing up.")),
            S("s2", "schritt", ("Koppeln mit dem Einmal-Code", "Pairing with the one-time code"),
              ("fernzugang.anker_pair", "fernzugang.anker_pair"),
              ("Der Anker meldet sich einmal mit dem Code (fernzugang.anker_pair) und bekommt seinen Geräteschlüssel; das "
               "Panel behält davon nur den SHA-256, dazu Host-Schlüssel und Name. Im Heimnetz nennt das Panel dazu seine "
               "eigene Adresse dort mit der SHA-256 seines Zertifikats; der Anker versucht sie zuerst.",
               "The anchor signs in once with the code (fernzugang.anker_pair) and gets its device key; the panel keeps "
               "only its SHA-256, plus host key and name. At home the panel also names its own address there with the "
               "SHA-256 of its certificate; the anchor tries it first.")),
            S("s3", "frage", ("Schlüssel bekannt?", "Key known?"),
              ("fernzugang.by_key", "fernzugang.by_key"),
              ("Jede Verbindung des Ankers (fernzugang.anker_ws) zeigt den Geräteschlüssel; unbekannt oder entfernt heißt "
               "abgewiesen (fernzugang.by_key), mit Rate-Limit.",
               "Every connection of the anchor (fernzugang.anker_ws) shows the device key; unknown or removed means "
               "refused (fernzugang.by_key), with a rate limit."),
              ("stop", "nein", ("Abgewiesen", "Refused"))),
            S("s4", "schritt", ("Leitung nach draußen", "Line going out"),
              ("WSS · {fernzugang.PULS_S} s", "WSS · {fernzugang.PULS_S} s"),
              ("Der Anker hält eine WebSocket-Leitung mit TLS zum Panel, direkt im Heimnetz oder über den Reverse-Proxy, "
               "mit Lebenszeichen alle {fernzugang.PULS_S} Sekunden; jede Nachricht höchstens {fernzugang.MAX_MSG} Bytes.",
               "The anchor keeps a WebSocket line with TLS to the panel, directly at home or through the reverse proxy, "
               "with a heartbeat every {fernzugang.PULS_S} seconds; every message at most {fernzugang.MAX_MSG} bytes.")),
            S("s5", "schritt", ("Kanal zum eigenen SSH", "Channel to its own SSH"),
              ("127.0.0.1:22 · {fernzugang.USER}", "127.0.0.1:22 · {fernzugang.USER}"),
              ("Nur auf Bitte des Panels öffnet der Anker einen Kanal zu seinem sshd auf 127.0.0.1 (binnen "
               "{fernzugang.OPEN_S} Sekunden); angemeldet wird als Benutzer {fernzugang.USER} nur mit dem Schlüssel des "
               "Panels, sudo nur, wenn der Admin es dort einträgt.",
               "Only when the panel asks does the anchor open a channel to its sshd on 127.0.0.1 (within "
               "{fernzugang.OPEN_S} seconds); the login is user {fernzugang.USER} with the panel's key only, sudo only "
               "when the admin adds it there.")),
            S("s7", "schritt", ("Aktualisieren", "Update"),
              ("signiert, nie zurück", "signed, never back"),
              ("„Aktualisieren“ schickt einem Anker ab {fernanker.UPDATE_MIN.0}.{fernanker.UPDATE_MIN.1}.{fernanker.UPDATE_MIN.2}, "
               "der online und ohne offene Sitzung ist, die neue Version über seinen Kanal (fernanker.admin_update), nie "
               "einen Schritt zurück. Der Anker lädt das Programm nur vom eigenen Panel und prüft SHA-256 und die "
               "Unterschrift mit dem beim Koppeln angehefteten Schlüssel (fernanker.stand); erreicht die neue Version das "
               "Panel nicht, geht er zur alten zurück. Ältere Anker bekommen eine Zeile zum Einfügen.",
               "„Update“ sends an anchor from {fernanker.UPDATE_MIN.0}.{fernanker.UPDATE_MIN.1}.{fernanker.UPDATE_MIN.2} "
               "that is online and has no open session the new version over its channel (fernanker.admin_update), never a "
               "step back. The anchor loads the program from its own panel only and checks SHA-256 and the signature with "
               "the key pinned at pairing (fernanker.stand); if the new version does not reach the panel, it goes back to "
               "the old one. Older anchors get a line to paste.")),
            S("s6", "ende", ("Entfernen", "Remove"),
              ("fernzugang.anker_removed", "fernzugang.anker_removed"),
              ("„Entfernen“ lässt den Anker sich selbst abbauen und meldet es (fernzugang.anker_removed); ein entfernter, "
               "der nie wiederkommt, ist nach {fernzugang.ABBAU_TAGE} Tagen vergessen.",
               "„Remove“ lets the anchor take itself down and report it (fernzugang.anker_removed); a removed one that "
               "never comes back is forgotten after {fernzugang.ABBAU_TAGE} days.")),
        ],
        "beispiele": [
            (("Server einrichten", "Set up a server"), ["s1", "s2", "s3", "s4"],
             ("Gekoppelt und online.", "Paired and online.")),
            (("Alter Schlüssel nach dem Entfernen", "Old key after removal"), ["s3", "s3!"],
             ("Abgewiesen.", "Refused.")),
        ],
        "zahlen": [
            ("{fernzugang.PULS_S} s", ("Lebenszeichen auf der Leitung", "heartbeat on the line"), "fernzugang.PULS_S"),
            ("{fernzugang.MAX_MSG} Bytes", ("eine Nachricht höchstens", "one message at most"), "fernzugang.MAX_MSG"),
            ("{fernzugang.ABBAU_TAGE}", ("Tage, bis ein entfernter vergessen ist", "days until a removed one is forgotten"), "fernzugang.ABBAU_TAGE"),
        ],
        "einstellen": [
            ("Funktionen → Fernzugang zu Servern: Koppeln, Entfernen, Bildschirm einrichten.",
             "Features → Remote access to servers: pair, remove, set up the screen."),
        ],
        "sehen": [
            ("Funktionen → Dienst-Wächter: ein Anker, der zu lange offline ist.",
             "Features → Service watch: an anchor that is offline too long."),
        ],
        "code": [
            ("fernzugang.command", ("die eine Zeile", "the one line")),
            ("fernzugang.anker_pair", ("Koppeln des Ankers", "pairing of the anchor")),
            ("fernzugang.anker_ws", ("die Leitung des Ankers", "the anchor's line")),
            ("fernzugang.by_key", ("Anker am Schlüssel erkennen", "know an anchor by its key")),
            ("fernzugang.anker_removed", ("Abbau gemeldet", "removal reported")),
            ("fernanker.admin_update", ("Aktualisieren über den Kanal", "update over the channel")),
            ("fernanker.stand", ("signierter Stand des Programms", "signed state of the program")),
        ],
        "tests": ["test_fernzugang"],
        "heute": [],
    },
}
