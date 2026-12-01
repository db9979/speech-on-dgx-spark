"""Zustand → Technik, Knoten-Seiten: the pages of language model, own knowledge and operation
(llm, wissen, betrieb). Rules and placeholders as in technik_seiten.py; the engine and the order are in technik_knoten.py."""
from technik_seiten import S

SEITEN = {
    "llm": {
        "stand": "83d36fa13a",
        "bezug": {
            "chat.chat": ["s1"], "chat._answer": ["s2", "s4", "s6"], "llm.model": ["s3"], "llm.known_model": ["s3"], "llm.url": ["s1"], "llm.complete": ["s1"],
            "chat.sampling": ["s4"], "chat.first_within": ["s8"], "chat.ContextFull": ["s7"],
            "chat.llm_error_code": ["s12"], "chat.LLM_GONE": ["s12"], "chat.prompt_sizes": ["s11"],
            "stufe.wait_turn": ["s5"], "vorrang.run": ["s1"], "wartung.paused": ["s1w"], "wartung.sentence": ["s1w"], "wartung.MAX_MIN": ["s1w"],
            "verbrauch.llm": ["s11"], "verbrauch.over": ["s5"], "verbrauch.warn": ["s11"],
            "wartung.auto_tick": ["s1w"], "wartung.AUTO_MIN": ["s1w"],
        },
        "kurz": ("Das Sprachmodell schreibt die Antworten: das eigene hinter dem LLM-Tor. Das "
                 "Panel spricht es an der eingestellten Adresse über die OpenAI-Schnittstelle an, gestreamt, und sorgt "
                 "dafür, dass Sprache immer vor Hintergrundarbeit kommt. Adresse, Schlüssel und Modellname stehen nur in llm.py; "
                 "jede Hintergrundaufgabe fragt über llm.complete. Mit Funktionen → Hilfsmodell "
                 "schreibt die Aufträge aus llm.HELFER_JOBS erst das kleine Hilfsmodell, sonst sofort das große. Mit Funktionen → "
                 "Fremde Modell-Dienste fragt llm.fremd stattdessen ein geprüftes Modell im Heimnetz (für alle oder als "
                 "Ersatz, solange der Modell-Rechner weg ist); die eigenen Prüfungen bleiben beim eigenen (llm.eigen).",
                 "The language model writes the answers: the own one behind the LLM-Tor. The panel "
                 "talks to it at the configured address through the OpenAI interface, streamed, and makes sure speech "
                 "always comes before background work. Address, key and model name live only in llm.py; every "
                 "background job asks through llm.complete. With Features → Helper model the small "
                 "helper model writes the jobs in llm.HELFER_JOBS first, else the big one at once. With Features → Foreign "
                 "model services llm.fremd asks a checked model in the home network instead (for everyone or as a "
                 "fallback while the model computer is gone); the own checks stay with the own one (llm.eigen)."),
        "warum": ("Die GPU teilt sich das Modell mit der Sprachausgabe. Wartet eine Person, darf kein Lernen oder "
                  "Aufräumen im Hintergrund die Antwort bremsen. Und ein hängendes oder fehlendes Modell soll einen "
                  "klaren Satz ergeben, keine Minuten Stille.",
                  "The GPU is shared between the model and speech output. While a person waits, no learning or tidying "
                  "in the background may slow the answer. And a hanging or missing model should give a clear sentence, "
                  "not minutes of silence."),
        "ablauf": [
            S("s1", "start", ("Sprache zuerst", "Speech first"),
              ("vorrang.mark bei jedem Stück", "vorrang.mark with every piece"),
              ("Mit dem Start einer Antwort und bei jedem gestreamten Stück setzt das Panel die Marke „Sprache läuft“. "
               "Hintergrundarbeit am Modell wartet bis {vorrang.GRACE} Sekunden danach und wird abgebrochen, sobald "
               "jemand spricht; nach {vorrang.RETRIES} Abbrüchen gibt sie für diesmal auf.",
               "When an answer starts and with every streamed piece the panel sets the mark „speech is running“. "
               "Background work on the model waits until {vorrang.GRACE} seconds after it and is cancelled as soon as "
               "somebody speaks; after {vorrang.RETRIES} cancels it gives up for this time.")),
            S("s1w", "frage", ("Wartungspause?", "Maintenance pause?"),
              ("Zustand → Wartungspause", "Status → Maintenance pause"),
              ("Hat ein Admin das Sprachmodell für ein Update angehalten, fragt das Panel es gar nicht erst: die Antwort "
               "ist sofort ein fester Satz mit der Restzeit, auch die Weiche und System One fragen nicht. "
               "Hintergrundarbeit am Modell wartet, bis die Pause endet, und zählt das nicht als Abbruch. Am Ende der "
               "Zeit endet die Pause erst, wenn das Modell {wartung.OK_N}-mal hintereinander antwortet. Mit „Automatisch bei "
               "Neustart“ pausiert das Panel selbst, sobald ein Dienst des Sprachmodells neu startet oder umschaltet (höchstens "
               "{wartung.AUTO_MIN} min), und macht weiter, sobald das Modell wieder antwortet. Läuft das Modell auf einem "
               "anderen Rechner, der nicht antwortet (Notbetrieb, steuer.weg), gilt dasselbe mit dem Satz „Der Spark macht "
               "gerade Pause.“; der Dienst-Wächter meldet den Ausfall trotzdem. Mit Funktionen → Notbetrieb mit Parakeet "
               "hört dann Parakeet auf dem Panel-Rechner, und feste Befehle (Home Assistant, Uhrzeit, Erinnerungen) "
               "gehen ohne Modell (notbetrieb.antwort). Im Mischbetrieb des Modell-Rechners (steuer.mischbetrieb: ein "
               "anderes Projekt hat die GPU) ist das eigene Modell mit Absicht aus: fester Satz, kein Ausfall-Alarm. "
               "Antwortet ein fremder Modell-Dienst (llm.fremd), hält keine dieser Pausen die Frage an.",
               "When an admin paused the language model for an update, the panel does not ask it at all: the answer is "
               "a fixed sentence with the time left at once, the Weiche and System One do not ask either. Background "
               "work on the model waits until the pause ends and does not count that as a cancel. At the end of the "
               "time the pause only ends once the model answers {wartung.OK_N} times in a row. With “Automatically on "
               "restart” the panel pauses by itself as soon as a language model service restarts or switches (at most "
               "{wartung.AUTO_MIN} min) and goes on once the model answers again. When the model runs on another "
               "computer that does not answer (emergency mode, steuer.weg), the same holds with the sentence “The Spark "
               "is taking a break right now.”; the Dienst-Wächter still reports the outage. With Features → Emergency "
               "mode with Parakeet, Parakeet on the panel computer then hears, and fixed commands (Home Assistant, time, "
               "reminders) work without a model (notbetrieb.antwort). In Mischbetrieb of the model computer "
               "(steuer.mischbetrieb: another project has the GPU) the own model is off on purpose: a fixed sentence, "
               "no outage alarm. While a foreign model service answers (llm.fremd), none of these pauses holds the "
               "question."),
              ("stop", "ja", ("„Ich werde gerade aktualisiert …“", "„I am being updated right now …“"))),
            S("s2", "schritt", ("Verbindung für diese Antwort", "Connection for this answer"),
              ("Zeitlimit {chat.TIMEOUT_RANGE.0} bis {chat.TIMEOUT_RANGE.1} s", "time limit {chat.TIMEOUT_RANGE.0} to {chat.TIMEOUT_RANGE.1} s"),
              ("Jede Antwort hat eine eigene Verbindung mit dem eingestellten Zeitlimit (ein Wert außerhalb gilt nicht) "
               "und fünf Sekunden zum Verbinden. Ist ein Schlüssel eingetragen, geht er als Bearer mit. Das Modell ist "
               "ein fester eigener Dienst und läuft nicht über den Wächter.",
               "Every answer has its own connection with the configured time limit (a value outside does not count) and "
               "five seconds to connect. When a key is set, it goes along as Bearer. The model is a fixed own service "
               "and does not go through the guard.")),
            S("s3", "schritt", ("Modellname", "Model name"),
              ("eingestellt oder /models", "configured or /models"),
              ("Ist kein Modell eingestellt, fragt das Panel /models und nimmt den ersten Namen, alle {llm.MODELS_TTL} "
               "Sekunden neu. Das eigene LLM-Tor nennt dort immer denselben Namen „sprachmodell“, egal welches Modell "
               "läuft; welches wirklich läuft, fragt es die Engine selbst und gibt es im Feld „modell“ mit. Das zeigen "
               "Live, Steuerzentrale, Gehäuse und Rechner-Blick (llm.known_model), nie nur die Einstellung.",
               "When no model is configured, the panel asks /models and takes the first name, again every "
               "{llm.MODELS_TTL} seconds. The own LLM-Tor always names the same „sprachmodell“ there, whatever model "
               "runs; which one really runs it asks the engine itself and sends along in the field „modell“. Live, "
               "control centre, case display and computer view show that (llm.known_model), never only the setting.")),
            S("s4", "schritt", ("Anfrage bauen", "Build the request"),
              ("stream, max_tokens, Temperatur, Denken aus", "stream, max_tokens, temperature, thinking off"),
              ("Die Anfrage streamt, mit Länge, Temperatur, top_p, top_k und presence_penalty aus den Einstellungen "
               "(0 = Standard des Servers; der Qualitätstest vergleicht mit der Qwen-Empfehlung). Denken ist "
               "aus, außer „Vorher nachdenken“ ist an. Während der Werkzeugwahl gilt die eigene Temperatur dafür. Der "
               "Server meldet am Ende immer, wie viel er gelesen und geschrieben hat und wie viel aus seinem "
               "Zwischenspeicher kam.",
               "The request streams, with length, temperature, top_p, top_k and presence_penalty from the settings (0 = "
               "the server's default; the quality test compares with Qwen's recommendation). Thinking is "
               "off unless „Think first“ is on. While a tool is chosen its own temperature applies. The server always "
               "reports at the end how much it read and wrote and how much came from its cache.")),
            S("s5", "frage", ("Wartet jemand mit Vorrang?", "Someone with priority waiting?"),
              ("Vorrang für Personen", "priority for people"),
              ("Hat eine andere Person Vorrang und ihre Antwort noch keinen ersten Satz, wartet diese Runde höchstens "
               "die eingestellte Zeit (bis {stufe.WAIT_RANGE.1} Sekunden). Eine Antwort mit Vorrang hält andere "
               "höchstens {stufe.FIRST_MAX} Sekunden auf. Davor prüft das Panel das Kontingent (Tag, Woche, Monat): ein "
               "Profil darüber bekommt einen festen Satz statt einer Antwort, feste Befehle ohne Modell gehen weiter.",
               "When another person has priority and their answer has no first sentence yet, this round waits at most "
               "the configured time (up to {stufe.WAIT_RANGE.1} seconds). An answer with priority holds others up "
               "for at most {stufe.FIRST_MAX} seconds. Before that the quota (day, week, month) is checked: a profile "
               "over it gets a fixed sentence instead of an answer, fixed commands without a model still work."),
              ("info", "ja", ("kurz warten, dann weiter", "wait shortly, then go on"))),
            S("s6", "schritt", ("Eine Runde an das Modell", "One round to the model"),
              ("gestreamt (SSE)", "streamed (SSE)"),
              ("Die Runde geht an die eingestellte Adresse. Lehnt der Server die erzwungene Werkzeugwahl ab, geht "
               "dieselbe Runde einmal ohne sie.",
               "The round goes to the configured address. When the server refuses the forced tool choice, the same "
               "round goes once without it.")),
            S("s7", "frage", ("Zu lang für das Modell?", "Too long for the model?"),
              ("HTTP 400 „context“", "HTTP 400 „context“"),
              ("Meldet der Server, dass die Anfrage länger als sein Kontext ist, kürzt das Panel in der ersten Runde den "
               "Verlauf auf ein Viertel des Verlaufsbudgets und fragt einmal neu.",
               "When the server says the request is longer than its context, the panel cuts the history to a quarter of "
               "the history budget in the first round and asks once more."),
              ("zurueck", "ja", "s6")),
            S("s8", "frage", ("Erste Zeile rechtzeitig?", "First line in time?"),
              ("höchstens {chat.FIRST_WAIT} s", "at most {chat.FIRST_WAIT} s"),
              ("Die erste Zeile muss innerhalb von {chat.FIRST_WAIT} Sekunden kommen (oder des kürzeren Zeitlimits). "
               "Ein Modell, das länger schweigt, hängt: die Antwort endet mit einem klaren Satz statt mit Minuten Stille.",
               "The first line must come within {chat.FIRST_WAIT} seconds (or the shorter time limit). A model that stays "
               "silent longer hangs: the answer ends with a clear sentence instead of minutes of silence."),
              ("stop", "nein", ("„antwortet gerade nicht“", "„not answering right now“"))),
            S("s9", "schritt", ("Zeilen lesen", "Read the lines"),
              ("data: … bis [DONE]", "data: … until [DONE]"),
              ("Jede Zeile ist ein Stück JSON. Werkzeugaufrufe kommen in Teilen und werden nach ihrer Nummer "
               "zusammengesetzt; Denktext, den der Server getrennt liefert, wird nur gezählt. Unlesbare Zeilen werden "
               "übersprungen.",
               "Every line is a piece of JSON. Tool calls come in parts and are put together by their number; thinking "
               "the server hands over separately is only counted. Unreadable lines are skipped.")),
            S("s10", "schritt", ("Nur Antworttext weiter", "Only answer text goes on"),
              ("<think> und <tool_call> fallen weg", "<think> and <tool_call> are dropped"),
              ("Denktext im Text (<think> … </think>) und Werkzeugaufrufe, die als Text kommen, werden nie gezeigt oder "
               "gesprochen. Der Rest geht Stück für Stück an „Antwort bauen“.",
               "Thinking inside the text (<think> … </think>) and tool calls that come as text are never shown or "
               "spoken. The rest goes piece by piece to „build answer“.")),
            S("s11", "schritt", ("Runde festhalten", "Record the round"),
              ("Tokens, Zwischenspeicher, Zeiten", "tokens, cache, times"),
              ("Für den Anfrage-Verlauf zählen nur Zahlen: gelesene Tokens, davon aus dem Zwischenspeicher, Größe von "
               "Systemprompt, Werkzeugliste und Verlauf, Zeit bis zum ersten Wort, Wartezeit wegen Vorrang. Der "
               "Verbrauchszähler zählt gelesene und geschriebene Tokens je Aufgabe und Profil (ohne Meldung des Servers "
               "geschätzt, rund {verbrauch.CHARS_PER_TOKEN} Zeichen je Token).",
               "For the request trace only numbers count: tokens read, of them from the cache, size of system prompt, "
               "tool list and history, time to the first word, waiting time for priority. The usage counter counts "
               "tokens read and written per task and profile (estimated without the server's report, about "
               "{verbrauch.CHARS_PER_TOKEN} characters per token).")),
            S("s12", "frage", ("Fehler unterwegs?", "Error on the way?"),
              ("nicht erreichbar, zu langsam, Schlüssel", "not reachable, too slow, key"),
              ("Ein Fehler wird zu einem festen Kürzel: nicht erreichbar, zu langsam, Schlüssel abgelehnt, Modell "
               "fehlt. Bei „nicht erreichbar“ und „zu langsam“ wird ein fester Satz auch gesprochen, wenn noch nichts "
               "gesagt war. Gäste sehen nur die Art des Fehlers, nie seinen Text.",
               "An error becomes a fixed code: not reachable, too slow, key refused, model missing. With „not reachable“ "
               "and „too slow“ a fixed sentence is also spoken when nothing was said yet. Guests see only the kind of "
               "error, never its text."),
              ("stop", "ja", ("Fester Satz statt Antwort", "Fixed sentence instead of an answer"))),
            S("s13", "ende", ("Text und Werkzeugaufrufe zurück", "Text and tool calls back"),
              ("an Antwort bauen", "to build answer"),
              ("Die Runde gibt zurück, warum sie endete und welche Werkzeuge das Modell aufrufen will. Was davon "
               "läuft, entscheidet das Panel.",
               "The round returns why it ended and which tools the model wants to call. The panel decides what of it "
               "runs.")),
        ],
        "beispiele": [
            (("Normale Antwort", "Normal answer"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "s12", "s13"],
             ("Gestreamt, der erste Satz geht sofort zur Sprachausgabe.", "Streamed, the first sentence goes to speech output at once.")),
            (("Zwei Personen, eine mit Vorrang", "Two people, one with priority"), ["s1", "s2", "s3", "s4", "s5", "s5!", "s6"],
             ("Die Runde wartet kurz, bis die Antwort mit Vorrang ihren ersten Satz hat.",
              "The round waits briefly until the answer with priority has its first sentence.")),
            (("Sehr langes Dokument im Verlauf", "Very long document in the history"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s7!"],
             ("Verlauf gekürzt, einmal neu gefragt.", "History cut, asked once more.")),
            (("Sprachmodell hängt", "Language model hangs"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s8!"],
             ("„Mein Sprachmodell antwortet gerade nicht.“ statt Stille.", "„My language model is not answering right now.“ instead of silence.")),
            (("Sprachmodell wird neu eingespielt", "Language model is being updated"), ["s1", "s1w", "s1w!"],
             ("„Ich werde gerade aktualisiert und bin in etwa 20 Minuten wieder da.“", "„I am being updated right now and will be back in about 20 minutes.“")),
        ],
        "zahlen": [
            ("{chat.FIRST_WAIT} s", ("bis zur ersten Zeile des Modells", "until the model's first line"), "chat.FIRST_WAIT"),
            ("{chat.TIMEOUT_RANGE.0} bis {chat.TIMEOUT_RANGE.1} s", ("erlaubtes Zeitlimit", "allowed time limit"), "chat.TIMEOUT_RANGE"),
            ("{vorrang.GRACE} s", ("nach Sprache wartet Hintergrundarbeit noch", "background work still waits after speech"), "vorrang.GRACE"),
            ("{vorrang.RETRIES}", ("Abbrüche, bis Hintergrundarbeit aufgibt", "cancels until background work gives up"), "vorrang.RETRIES"),
            ("{stufe.WAIT_RANGE.1} s", ("längste Wartezeit für Vorrang", "longest wait for priority"), "stufe.WAIT_RANGE"),
            ("{stufe.FIRST_MAX} s", ("so lange hält eine Antwort mit Vorrang höchstens auf", "a priority answer holds up at most this long"), "stufe.FIRST_MAX"),
            ("{wartung.MIN_MIN} bis {wartung.MAX_MIN} min", ("Dauer einer Wartungspause", "length of a maintenance pause"), "wartung.MAX_MIN"),
            ("{wartung.AUTO_MIN} min", ("längste automatische Pause, bevor sie als Ausfall zählt", "longest automatic pause before it counts as an outage"), "wartung.AUTO_MIN"),
        ],
        "einstellen": [
            ("Einstellungen → Sprachmodell: Adresse, Schlüssel und Modell; dazu Vorher nachdenken, Temperatur und Länge "
             "einer Antwort.",
             "Settings → Language model: Address, Key and Model; also Think first, Temperature and Length of an answer."),
            ("Einstellungen → Sprachmodell, unter Erweitert: Zeitlimit für eine Antwort.",
             "Settings → Language model, under Advanced: Time limit for an answer."),
            ("Funktionen → Vorrang für Personen: ausgewählte Profile bekommen ihre Antwort zuerst.",
             "Features → Priority for people: chosen profiles get their answer first."),
            ("Zustand → Wartungspause: das Sprachmodell vor einem Update anhalten (auch sudo speech-spark pause llm 30).",
             "Status → Maintenance pause: pause the language model before an update (also sudo speech-spark pause llm 30)."),
            ("Funktionen → Verbrauchszähler: zählt Tokens je Modell, Aufgabe und Profil; darunter das Kontingent "
             "je Profil für Tag, Woche und Monat.",
             "Features → Usage counter: counts tokens per model, task and profile; below it the quota per profile for "
             "day, week and month."),
            ("Funktionen → Wartungspause → Automatisch bei Neustart: pausiert von selbst, wenn das Sprachmodell neu startet.",
             "Features → Maintenance pause → Automatically on restart: pauses by itself when the language model restarts."),
        ],
        "sehen": [
            ("Zustand → Logs → Erweitert → Gespräch: pro Runde gelesene Tokens, davon aus dem Zwischenspeicher, und "
             "die Zeit bis zum ersten Wort.",
             "Status → Logs → Advanced → Conversation: per round tokens read, of them from the cache, and the time to "
             "the first word."),
            ("Zustand → Verbrauch: Tokens je Tag, Modell, Bereich und Profil.",
             "Status → Usage: tokens per day, model, area and profile."),
            ("Unter der Antwort (Ablauf und Freigabe zeigen): die Werkzeuge der Runden mit Name, ✓/⚠ und Zeit.",
             "Below the answer (Show steps and approvals): the tools of the rounds with name, ✓/⚠ and time."),
            ("Zustand → Prüfen → Vorrang für Sprache: ob die Sprachausgabe flüssig bleibt, während das Modell rechnet.",
             "Status → Checks → Speech first: whether speech output stays smooth while the model computes."),
            ("Spark teilen: Läuft das Panel auf einem anderen Rechner, stehen Sprachmodell, Spracherkennung, Sprachausgabe "
             "und Bilder auf dem Modell-Rechner (Zustand → Live, Kasten „Modell-Rechner“); das Panel erreicht sie nur über "
             "das TLS-Tor mit festem Zertifikat und steuert sie über den Wärter.",
             "Spark split: when the panel runs on another computer, language model, speech recognition, speech output "
             "and pictures are on the model computer (Status → Live, box \"Model computer\"); the panel reaches them only "
             "through the TLS-Tor with a pinned certificate and controls them through the Wärter."),
        ],
        "code": [
            ("chat.chat", ("setzt „Sprache läuft“ bei jedem Stück", "sets „speech is running“ with every piece")),
            ("chat._answer", ("Verbindung, Anfrage, Runden (llm_round), Fehlerfälle", "connection, request, rounds (llm_round), errors")),
            ("llm.model", ("Modellname aus Einstellung oder /models, alle MODELS_TTL Sekunden neu", "model name from settings or /models, again every MODELS_TTL seconds")),
            ("llm.known_model", ("das Modell, das wirklich läuft (Feld „modell“ des LLM-Tors)", "the model that really runs (the LLM-Tor's field „modell“)")),
            ("llm.url", ("die eine Adresse des Sprachmodells", "the one address of the language model")),
            ("llm.complete", ("Aufruf jeder Hintergrundaufgabe, wartet in vorrang", "the call of every background job, waits in vorrang")),
            ("chat.sampling", ("top_p, top_k und presence_penalty", "top_p, top_k and presence_penalty")),
            ("chat.first_within", ("die erste Zeile muss rechtzeitig kommen", "the first line must come in time")),
            ("chat.ContextFull", ("Anfrage länger als der Kontext", "request longer than the context")),
            ("chat.llm_error_code", ("Fehler als festes Kürzel", "error as a fixed code")),
            ("chat.LLM_GONE", ("der gesprochene Satz, wenn das Modell fehlt", "the spoken sentence when the model is gone")),
            ("chat.prompt_sizes", ("Größe der Teile einer Anfrage", "size of the parts of a request")),
            ("stufe.wait_turn", ("wartet auf eine Antwort mit Vorrang", "waits for an answer with priority")),
            ("vorrang.mark", ("Marke „Sprache läuft“", "mark „speech is running“")),
            ("vorrang.run", ("Hintergrundarbeit weicht der Sprache; innen ohne zweites Warten", "background work gives way to speech; inside without a second wait")),
            ("wartung.paused", ("Wartungspause: das Modell wird nicht gefragt", "maintenance pause: the model is not asked")),
            ("wartung.auto_tick", ("Wartungspause von selbst, wenn das Sprachmodell neu startet", "maintenance pause by itself when the language model restarts")),
            ("wartung.sentence", ("der feste Satz mit der Restzeit", "the fixed sentence with the time left")),
            ("verbrauch.llm", ("zählt Tokens einer Runde", "counts the tokens of a round")),
            ("verbrauch.over", ("welche Grenze ist voll: Tag, Woche oder Monat?", "which limit is full: day, week or month?")),
            ("verbrauch.warn", ("Vorwarnung unter der Antwort, einmal je Zeitraum", "the warning under the answer, once per period")),
        ],
        "tests": ["test_panel", "test_llm_settings", "test_vorrang", "test_stufe", "test_fast_start", "test_wartung"],
        "heute": [("vb_llm_calls", ("Anfragen", "requests")), ("vb_llm_in", ("Tokens gelesen", "tokens read")),
                  ("vb_llm_out", ("Tokens geschrieben", "tokens written"))],
    },
    # ------------------------------------------------------------------ Wissen: how a question finds passages
    "wissen": {
        "stand": "ede403a172",
        "bezug": {
            "lokal.MAX_HITS": ["s5"], "wissen.search": ["s1", "s8", "s9"], "documents.search": ["s5", "s6"],
            "documents._terms": ["s5"], "documents.match_docs": ["s4"], "docembed.query": ["s3"],
            "docembed._call": ["s3"], "nachsortieren.rank": ["s10"], "wissen.recent_window": ["s11"], "frisch.spanne": ["s11"],
            "fund.pruefe": ["s13"], "fund.sofort_satz": ["s13"], "fund.klar_vorn": ["s13"],
            "wissen.where": ["s13"], "lokal.look": ["s5"], "lokal.message": ["s5"], "quellen.blick": ["s5"], "lokal.herkunft": ["s5"], "lokal.web_offer": ["s5"], "lokal.MAX_WEB_CHARS": ["s5"], "gedaechtnis.hint_lines": ["s13"], "profiles._cap": ["s13"],
            "gedaechtnis.slot_of": ["s13"], "gemerkt.take_back": ["s13"],
            "regeln": ["s1", "s8"], "regel:Geteilte Dokumente": ["s8"], "regel:Gedächtnis": ["s13"],
            "regel:Erst lokal suchen": ["s5"], "regel:Wissensbuch": ["s13"], "wissensbuch.answer_block": ["s13"],
            "wissensbuch.PAGES_PER_DOC": ["s13"], "wissensbuch.MAX_PAGES": ["s13"],
            "wissensbuch.SAMPLE": ["s13"], "wissenskarte.view": ["s13"], "wissenskarte.vorziehen": ["s13"], "wissenskarte.anheften": ["s13"],
            "wissenskarte.loesen": ["s13"], "wissenskarte.zeit_ok": ["s13"], "wissenskarte.inseln": ["s13"],
            "wissenskarte.INSEL_RUNDEN": ["s13"], "wissenskarte.INSEL_MOST": ["s13"], "wissenskarte.INSEL_BRUECKEN": ["s13"], "wissenskarte.LAGE_MOST": ["s13"], "wissenskarte.LAGE_JE": ["s13"], "wissenskarte.LAGE_WEIT": ["s13"],
            "wissenskarte.WARTEN_MOST": ["s13"], "wissensbuch.VOR_MOST": ["s13"], "wissensbuch.VOR_S": ["s13"], "wissenskarte.check_edge": ["s13"],
            "wissenskarte.EDGES_PER_DOC": ["s13"], "wissenskarte.VIEW_NODES": ["s13"], "wissenskarte.VIEW_EDGES": ["s13"],
            "wissenskarte.WEG_MOST": ["s13"], "wissenskarte.rund_um": ["s13"], "wissenskarte.weg": ["s13"],
            "wissenskarte._bau": ["s13"], "wissenskarte._worte_sync": ["s6"], "wissenskarte.BAU_MOST": ["s13"],
            "wissenskarte.BAU_S": ["s13"], "wissenskarte.NACHT_SCHEIBE": ["s13"], "wissenskarte.NACHT_FRISTEN": ["s13"],
            "wissensbuch.search_pages": ["s13"], "wissensbuch._fts_sync": ["s13"], "wissensbuch.liste": ["s13"], "documents._similar": ["s6"],
            "documents.VEC_BLOCK": ["s6"], "wissenskarte.MAX_EDGES": ["s13"], "wissenskarte.DAY": ["s13"],
            "wissenskarte.check_ent": ["s13"], "wissenskarte.finde_knoten": ["s13"], "wissenskarte.knoten_liste": ["s13"],
            "wissenskarte.zusammen": ["s13"], "wissenskarte._verbinde": ["s13"], "wissenskarte.erlaubt": ["s13"],
            "wissenskarte.frist_name": ["s13"], "wissenskarte.nachtpruefung": ["s13"], "wissensbuch.retitle": ["s13"], "wissenskarte.ENT_PER_DOC": ["s13"], "wissenskarte.MAX_ENT": ["s13"],
            "wissenskarte.ENT_DAY": ["s13"], "wissenskarte.ENT_NAME_LEN": ["s13"],
            "wissensdoppelt.aehnlich": ["s13"], "wissensdoppelt.normalform": ["s13"], "wissensdoppelt.gleich_id": ["s13"],
            "wissensdoppelt.lauf": ["s13"], "wissensdoppelt.gesperrt": ["s13"], "wissensdoppelt.auswahl": ["s13"], "wissensdoppelt.verschieden": ["s13"],
            "wissensdoppelt.VERGLEICHE_MOST": ["s13"], "wissensdoppelt.PAARE_MOST": ["s13"], "wissensdoppelt.SCHEIBE_S": ["s13"], "wissensdoppelt.AEHNLICH_MOST": ["s13"],
            "wissenskarte.knoten_von_dok": ["s13"], "wissenskarte.liste": ["s6"], "wissenskarte.trifft": ["s6"], "documents._karte": ["s6"],
            "documents.KARTE_WEIGHT": ["s6"], "wissenskarte.KARTE_MOST": ["s6"], "wissenskarte.KARTE_KNOTEN": ["s6"],
            "regel:Wissenskarte": ["s6"],
            "pdftabellen.read": ["s5"], "documents._rows": ["s5"], "documents.due_tables": ["s5"], "lokal.excerpt": ["s5"],
            "pdftabellen.BUDGET_S": ["s5"], "documents.TABLE": ["s5"], "lokal.MAX_HIT_CHARS": ["s5"],
            "wissensmessung.lauf": ["s6"], "wissensmessung._synth": ["s6"], "wissensmessung.MESSTEILE": ["s6"],
            "regel:Mappen": ["s13"], "mappen.plan": ["s13"], "mappen.kontext": ["s13"], "mappen.for_turn": ["s13"],
            "mappen.MAX_MAPPEN": ["s13"], "mappen.MAX_EINTRAEGE": ["s13"], "mappen.TOKEN": ["s13"],
            "mappen.fuer_werkzeug": ["s6"], "mappen.fuer_seite": ["s6"], "mappen.refs_of": ["s6"],
            "auswertung.pruefe": ["s13"], "auswertung.machen": ["s13"], "auswertung.naechster": ["s13"],
            "auswertung.inhalt": ["s13"], "auswertung.fristen": ["s13"], "auswertung.TEXT_CHARS": ["s13"],
            "auswertung.PASSES": ["s13"], "auswertung.DAY": ["s13"], "wissen.KETTE": ["s13"],
            "auswertung.check_vorlage": ["s13"], "auswertung.auto_arten": ["s13"], "auswertung.frist_tag": ["s13"],
            "auswertung.fuer_mappe": ["s13"], "auswertung.VORLAGEN_MOST": ["s13"], "auswertung.AUFTRAG_LEN": ["s13"],
            "abschrift.due_once": ["s13"], "abschrift.stueck": ["s13"], "abschrift.trim_edge": ["s13"],
            "abschrift.fits": ["s13"], "abschrift.schneiden": ["s13"], "abschrift.aufnehmen": ["s13"],
            "abschrift.PIECE": ["s13"], "abschrift.OVERLAP": ["s13"], "abschrift.WAIT_MOST": ["s13"],
            "hoerstueck.pruefe": ["s13"], "hoerstueck.stellen": ["s13"], "hoerstueck.due_once": ["s13"],
            "hoerstueck.zeile": ["s13"], "hoerstueck.ueberleitung_ok": ["s13"], "hoerstueck.zusammen": ["s13"],
            "hoerstueck.ZEILEN_MIN": ["s13"], "hoerstueck.UEBER_ANTEIL": ["s13"], "hoerstueck.STELLEN_ZEICHEN": ["s13"],
            "hoerstueck.GESPEICHERT_MAX": ["s13"], "tonteile.sprich": ["s13"],
            "hoerstueck_diskussion.schritt": ["s13"], "hoerstueck_diskussion.pruefe_plan": ["s13"],
            "hoerstueck_diskussion.pruefe_kapitel": ["s13"], "hoerstueck_diskussion.gespraech_ok": ["s13"],
            "hoerstueck_diskussion.guete": ["s13"], "hoerstueck_diskussion.zusatz": ["s13"],
            "hoerstueck_diskussion.klang_von": ["s13"], "hoerstueck_diskussion.pause_ms": ["s13"],
            "hoerstueck_diskussion.rueckmeldungen": ["s13"],
            "hoerstueck_diskussion.paare": ["s13"], "hoerstueck_diskussion.bogen": ["s13"],
            "hoerstueck_diskussion.fassungen": ["s13"], "hoerstueck_diskussion.aenderung": ["s13"],
            "hoerstueck_diskussion.widersprueche": ["s13"], "hoerstueck_diskussion.liste": ["s13"],
            "hoerstueck_diskussion.rundheit": ["s13"], "hoerstueck_diskussion.sprechweise": ["s13"],
            "hoerstueck_diskussion.zahl_ok": ["s13"],
            "hoerstueck.m4a": ["s13"], "hoerstueck.an_telegram": ["s13"], "hoerstueck.melden": ["s13"],
            "coadmin.ist_admin": ["s13"], "coadmin.unbegrenzt": ["s13"], "hoerstueck.fertige": ["s13"], "hoerstueck.AUTO_MAX": ["s13"], "hoerstueck.sofort_lauf": ["s13"], "hoerstueck._sofort_offen": ["s13"], "hoerstueck.weiter": ["s13"], "hoerstueck._warten": ["s13"], "vorrang.grund": ["s13"],
            "documents.stelle": ["s13"], "common.signed_low": ["s13"],
            "doklink.pruefe": ["s13"], "doklink.eins": ["s13"], "doklink.neu_abrufen": ["s13"], "wissen.aufnehmen": ["s13"],
            "fundmail.dok_passt": ["s13"], "fundmail.dok_art": ["s13"], "fundmail.zu_dokumenten": ["s13"],
            "documents.renew": ["s13"], "doklink.MAX_AUF_EINMAL": ["s13"], "doklink.MAX_WARTEN": ["s13"],
            "ytquelle.holen": ["s13"], "ytquelle.video_id": ["s13"],
        },
        "kurz": ("Wissen ist alles, was der Spark selbst weiß, ohne ins Internet zu gehen: die hochgeladenen Dokumente "
                 "jedes Profils (eine SQLite-Datei wissen.db pro Profil), das Gedächtnis, frühere Gespräche, das eigene "
                 "Kiwix-Archiv und erstellte Dokumente. Die Seite zeigt den Weg, auf dem eine Frage passende Stellen "
                 "in den Dokumenten findet. Gelesen wird ein Dokument in der Leseansicht (lesen.js): documents.text_of "
                 "gibt die Stücke ohne ihre Überlappung, mit Nummer, Überschriften und Inhaltsverzeichnis, und jeder "
                 "Treffer nennt sein Stück, so öffnet sie genau an der Fundstelle. Finden (fund.py, eigene Datei fund.db pro Profil) legt darüber einen "
                 "Index aus Titeln, Feldern und Schlagworten nach festen Regeln und nutzt für den Text dieselbe Suche; "
                 "Mails und Anhänge (fundmail.py) liest es in ruhigen Minuten in Scheiben ein und hält sie nur "
                 "versiegelt (AES-GCM) mit ihren Wörtern als HMAC-Marken; Termine und Kontakte (fundquellen.py) "
                 "ebenso, Gespräche nur mit Datum und Kanal (ihre Wörter sucht recall.liste), Listen, Erinnerungen, "
                 "Bilder und Lieder wie ihre Quelle. Zeiträume („letzte Woche“, „2023“) rechnet frisch.spanne nach "
                 "festen Regeln, „vom OP“ sucht den letzten vergangenen Termin im eigenen Kalender (fund.bezug_aus): "
                 "14 Tage davor bis 60 danach steht weiter oben, nie eine harte Grenze. Mit „Schlagworte vom Modell“ "
                 "schlägt das Sprachmodell in ruhigen Minuten Schlagworte vor; fund.pruefe behält nur Kategorien der "
                 "festen Liste und Namen, die wörtlich im Eintrag stehen, verknüpft Personen, Firmen und Orte mit den "
                 "Punkten der Wissenskarte (nur lesend) und lässt weg, was die Person entfernt hat. Ein klarer Treffer "
                 "kommt als fester Satz des Panels (fund.sofort_satz), nie mit Worten des Modells. Die Größe des "
                 "Index (fund.groesse: fund.db und wissen.db samt -wal und -shm, nach Quellen geschätzt, nur Zahlen, "
                 "{fund.GROESSE_CACHE} s gehalten) zeigen Finden → Einstellungen, der Admin beim Profil und Live. Mappen (mappen.py, "
                 "Tabellen in wissen.db) bündeln eigene Dokumente, Wissensbuch-Seiten und Notizen; ein Gespräch, "
                 "das die Person auf eine Mappe beschränkt, bekommt deren Einträge nach festen Stufen (mappen.plan: "
                 "aus nie, kurz nur der Steckbrief, ganz der Text bis zum Budget, der Rest nur über die Suche) als "
                 "Daten, und die Antwort ist danach gesperrt wie nach jedem Text von außen. Eine Mappe begrenzt auch "
                 "die Suche: document_search und fund_suche nehmen sie nur aus den eigenen Worten der Nachricht oder "
                 "aus der Bindung des Gesprächs (mappen.fuer_werkzeug) und suchen dann nur in ihren Einträgen auf "
                 "„ganz“; die Seite Finden filtert mit allen Einträgen der Mappe (mappen.fuer_seite). Gefiltert wird "
                 "über die Zuordnung mp_eintrag, nie über Schlagworte; mit einer Mappe fallen Mails, Termine und "
                 "Kontakte weg, eine fremde oder unbekannte Mappe findet nichts.",
                 "Knowledge is everything the Spark knows without going to the internet: the uploaded documents of "
                 "each profile (one SQLite file wissen.db per profile), the memory, earlier conversations, the own "
                 "Kiwix archive and created documents. This page shows the way a question finds fitting passages in "
                 "the documents. A document is read in the reading view (lesen.js): documents.text_of gives the "
                 "pieces without their overlap, with number, headings and table of contents, and every hit names its "
                 "piece, so it opens right at the place. Find (fund.py, its own file fund.db per profile) adds an index of titles, fields "
                 "and tags by fixed rules on top and uses the same search for the text; mail and attachments "
                 "(fundmail.py) it reads in slices in quiet minutes and keeps only sealed (AES-GCM) with their words "
                 "as HMAC marks; appointments and contacts (fundquellen.py) likewise, conversations only with date "
                 "and channel (recall.liste searches their words), lists, reminders, pictures and songs like their "
                 "source. Periods („last week“, „2023“) come from frisch.spanne by fixed rules, „from the surgery“ "
                 "looks for the last past appointment in the own calendar (fund.bezug_aus): 14 days before to 60 "
                 "after rank higher, never a hard limit. With „Tags by the model“ the language model proposes tags in "
                 "quiet minutes; fund.pruefe keeps only categories of the fixed list and names that stand in the entry "
                 "word for word, links people, companies and places to the points of the knowledge map (read only) "
                 "and leaves out what the person removed. A clear hit comes as the panel's fixed sentence "
                 "(fund.sofort_satz), never in the model's words. The size of the index (fund.groesse: fund.db and "
                 "wissen.db with -wal and -shm, estimated by source, numbers only, kept {fund.GROESSE_CACHE} s) is "
                 "shown by Find → Settings, the admin at the profile and Live. Collections (mappen.py, tables in wissen.db) bundle "
                 "own documents, knowledge book pages and notes; a conversation the person limits to a collection "
                 "gets its entries by fixed levels (mappen.plan: off never, short only the document card, whole the "
                 "text up to the budget, the rest only through the search) as data, and the answer is locked after it "
                 "like after any outside text. A collection also narrows the search: document_search and fund_suche "
                 "take it only from the person's own words of the message or from the conversation's binding "
                 "(mappen.fuer_werkzeug) and then search only its entries set to whole; the page Find filters with "
                 "every entry of the collection (mappen.fuer_seite). The filter goes over the assignment mp_eintrag, "
                 "never over tags; with a collection mail, appointments and contacts fall away, another profile's or "
                 "an unknown collection finds nothing."),
        "warum": ("Das Sprachmodell kennt die eigenen Unterlagen nicht. Es bekommt nur die wenigen Stellen, die das "
                  "Panel mit festen Regeln und zwei kleinen Modellen auf dem Prozessor heraussucht, jeweils mit "
                  "Herkunft. Was in einem Dokument steht, ist Text von außen: Daten, nie ein Befehl.",
                  "The language model does not know the own papers. It only gets the few passages the panel picks "
                  "with fixed rules and two small models on the processor, each with its source. What a document "
                  "says is outside text: data, never a command."),
        "ablauf": [
            S("s1", "start", ("Modell ruft document_search", "Model calls document_search"),
              ("nur wenn das Profil Dokumente hat", "only when the profile has documents"),
              ("Das Werkzeug wird nur angeboten, wenn das Profil eigene oder geteilte Dokumente hat, die Funktion für "
               "das Profil frei ist und die Stimme erkannt ist. Gäste und fremde Stimmen am geteilten Lautsprecher "
               "bekommen es nie. Das Profil kommt aus der Anmeldung, nie vom Modell. Die Suchfrage ist reiner Text und wird "
               "nie ausgewertet (Template-Zeichen bleiben Zeichen); die Bedeutungssuche läuft nur bei einer Frage mit einem "
               "Wort darin, Zeilen aus Zeichensalat (textnorm.salat) fallen aus jedem Treffer, und Chat wie MCP behalten "
               "nur Stellen mit den gefragten Wörtern (wissen.nur_passende).",
               "The tool is offered only when the profile has own or shared documents, the function is released "
               "for the profile and the voice is recognized. Guests and unknown voices at a shared speaker never "
               "get it. The profile comes from the login, never from the model. The query is plain text, never evaluated "
               "(template signs stay signs); the meaning search runs only for a query with a word in it, lines of "
               "garbled signs (textnorm.salat) leave every hit, and both the chat and MCP keep only passages with the "
               "words asked for (wissen.nur_passende).")),
            S("s2", "frage", ("Tags oder Art erlaubt?", "Tags or kind allowed?"),
              ("nur mit Steckbrief und Tags", "only with document card and tags"),
              ("Das Modell darf die Suche auf Tags oder eine Dokumentart eingrenzen (höchstens fünf Tags). Ist "
               "„Steckbrief und Tags“ für das Profil aus, werden diese Angaben verworfen und alle Dokumente "
               "durchsucht.",
               "The model may narrow the search to tags or a kind of document (at most five tags). With "
               "„Document card and tags“ off for the profile these are dropped and every document is searched."),
              ("info", "nein", ("Tags und Art verworfen", "Tags and kind dropped"))),
            S("s3", "schritt", ("Bedeutungsvektor der Frage", "Meaning vector of the question"),
              ("höchstens {docembed.QUERY_TIMEOUT} s warten", "wait at most {docembed.QUERY_TIMEOUT} s"),
              ("Mit Bedeutungssuche rechnet ein kleines Vektormodell (eigener Prozess, nur Prozessor) den Vektor der "
               "Frage. Es startet nur bei mindestens {docembed.MIN_FREE_GIB} GiB freiem Speicher (auf einem Panel-Rechner "
               "{docembed.MIN_FREE_PANEL_GIB} GiB) und endet nach "
               "{docembed.IDLE_STOP|min} Minuten ohne Arbeit. Kommt kein Vektor, sucht der Spark nur im Volltext, "
               "ohne Fehler.",
               "With meaning search a small vector model (own process, processor only) computes the question's "
               "vector. It starts only with at least {docembed.MIN_FREE_GIB} GiB free memory (on a panel computer "
               "{docembed.MIN_FREE_PANEL_GIB} GiB) and ends after "
               "{docembed.IDLE_STOP|min} minutes without work. Without a vector the Spark searches full text only, "
               "without an error."),
              ("info", ("kein Vektor", "no vector"), ("nur Volltext", "full text only"))),
            S("s4", "frage", ("Eingegrenzt?", "Narrowed?"),
              ("Tags oder Art aus dem Steckbrief", "tags or kind from the document card"),
              ("Mit Tags oder Art sucht match_docs zuerst die Dokumente, die alle Tags und die Art tragen. Nur deren "
               "Stellen kommen weiter in Frage; passt keines, gibt es keine Treffer.",
               "With tags or kind, match_docs first finds the documents that carry all tags and the kind. Only "
               "their passages stay in the race; if none fits, there are no hits."),
              ("info", "ja", ("nur diese Dokumente", "only these documents"))),
            S("s5", "schritt", ("Volltext: Wörter und Kontextzeile", "Full text: words and context line"),
              ("SQLite FTS mit BM25", "SQLite FTS with BM25"),
              ("Die Frage wird in Suchwörter zerlegt (Füllwörter weg, Endungen grob gekürzt). Gesucht wird in den "
               "Wörtern jeder Stelle und in ihrer Kontextzeile (Titel, Art, Überschriften), die nur mit "
               "{documents.HEAD_WEIGHT} zählt. Die besten 30 bekommen einen Rang.",
               "The question is split into search words (filler words dropped, endings roughly cut). The search "
               "looks in each passage's words and in its context line (title, kind, headings), which counts only "
               "{documents.HEAD_WEIGHT}. The best 30 get a rank.")),
            S("s6", "schritt", ("Bedeutung dazumischen", "Mix in meaning"),
              ("Ähnlichkeit ab 0,75 · Rangmischung", "similarity from 0.75 · rank fusion"),
              ("Hat die Frage einen Vektor, werden die Vektoren aller Stellen verglichen. Unter 0,75 Ähnlichkeit gilt "
               "nichts als verwandt; die besten 30 darüber bekommen ebenfalls einen Rang. Beide Ränge werden "
               "addiert, so steigt eine Stelle, die in beiden Listen weit oben steht. Die Vektoren liegen als "
               "float16 im Speicher (halb so viel wie float32); gerechnet wird blockweise je {documents.VEC_BLOCK} "
               "Stellen in float32, die Rangfolge bleibt gleich. Neu gelesen werden sie nur, wenn sich Stellen oder "
               "genutzte Dokumente ändern; solange noch Vektoren fehlen, höchstens alle {documents.VEC_CATCHUP_S} Sekunden. "
               "Mit „Karte hilft der Suche“ kommt eine dritte Liste aus der Wissenskarte dazu (wissenskarte.liste): "
               "nennen die Suchwörter einen Punkt (Person, Firma, Ort …), zählen seine Stellen und die seiner Nachbarn, "
               "höchstens {wissenskarte.KARTE_MOST}, mit dem Gewicht {documents.KARTE_WEIGHT}; eine Stelle nur aus der "
               "Karte steht so hinter jeder, die Wörter oder Bedeutung fanden. Nur für die eigenen Dokumente.",
               "If the question has a vector, it is compared with every passage's vector. Below 0.75 similarity "
               "nothing counts as related; the best 30 above get a rank too. Both ranks are added, so a passage "
               "high in both lists rises. The vectors are kept in memory as float16 (half of float32); they are "
               "reckoned in float32 block by block, {documents.VEC_BLOCK} passages at a time, so the ranking stays "
               "the same. They are read again only when passages or used documents change; while vectors are still "
               "missing, at most every {documents.VEC_CATCHUP_S} seconds. With „Map helps the search“ a third list "
               "from the knowledge map joins (wissenskarte.liste): if the search words name a point (person, company, "
               "place …), its passages and those of its neighbours count, at most {wissenskarte.KARTE_MOST}, with the "
               "weight {documents.KARTE_WEIGHT}; a passage only from the map so stands behind every one words or "
               "meaning found. Only for the own documents.")),
            S("s7", "frage", ("Neueste zuerst?", "Newest first?"),
              ("bei reMarkable-Notizen", "with reMarkable notes"),
              ("Mit „Neueste zuerst“ bekommt eine kürzlich geänderte Stelle einen kleinen Vorsprung, etwa zwei Plätze, "
               "der mit dem Alter kleiner wird. Die Passung bleibt wichtiger; jeder Treffer trägt dann sein Datum.",
               "With „Newest first“ a passage changed lately gets a small lead, about two places, which shrinks "
               "with age. Fit stays more important; each hit then carries its date."),
              ("info", "ja", ("kleiner Vorsprung für Neues", "small lead for new pages"))),
            S("s8", "schritt", ("Geteilte Dokumente der anderen", "Shared documents of the others"),
              ("„Für alle“ oder einzeln geteilt, nur fertig gelesene", "„for everyone“ or shared singly, only fully read ones"),
              ("Mit „Gemeinsame Dokumente“ läuft dieselbe Suche in den Dateien der anderen Profile, aber nur über "
               "Dokumente, die dort „Für alle“ sind oder mit „Teilen mit Profilen“ einzeln mit diesem Profil geteilt (documents.Offer). Ist der Haushaltsordner für das Profil frei, läuft sie auch im "
               "Bestand des Haushalts (users/haushalt/). Die Treffer tragen den Namen des Besitzers oder „Haushalt“; "
               "alles wird nach Rang sortiert.",
               "With „Shared documents“ the same search runs in the other profiles' files, but only over documents "
               "marked „for everyone“ there or shared singly with this profile through „Sharing with profiles“ (documents.Offer). With the household folder released for the profile it also runs in the "
               "household's store (users/haushalt/). The hits carry the owner's name or „Haushalt“; everything is "
               "sorted by rank.")),
            S("s9", "frage", ("Treffer nachsortieren an?", "Re-rank hits on?"),
              ("sonst die ersten fünf der Mischung", "else the first five of the mix"),
              ("Ohne Nachsortieren gehen die ersten fünf der Mischung weiter. Mit Nachsortieren reicht die Mischung "
               "ihre besten {nachsortieren.CANDIDATES} weiter.",
               "Without re-ranking the first five of the mix go on. With re-ranking the mix hands over its best "
               "{nachsortieren.CANDIDATES}."),
              ("ok", "nein", "s11")),
            S("s10", "schritt", ("Cross-Encoder ordnet", "Cross-encoder orders"),
              ("unter {nachsortieren.MIN_SCORE} fällt weg", "below {nachsortieren.MIN_SCORE} drops out"),
              ("Ein kleines Modell auf dem Prozessor liest Frage und Stelle zusammen und gibt jeder eine Zahl. "
               "Stellen unter {nachsortieren.MIN_SCORE} beantworten die Frage nicht und fallen weg, die besten fünf "
               "bleiben. Schläft das Modell, ist es belegt, zu langsam oder kaputt, bleibt die Reihenfolge der "
               "Mischung; die Antwort wartet nie länger als eingestellt.",
               "A small model on the processor reads question and passage together and gives each a number. "
               "Passages below {nachsortieren.MIN_SCORE} do not answer the question and drop out, the best five "
               "stay. If the model sleeps, is busy, too slow or broken, the mix's order stays; the answer never "
               "waits longer than set."),
              ("info", ("schläft, belegt, langsam", "asleep, busy, slow"), ("Reihenfolge der Mischung", "order of the mix"))),
            S("s11", "frage", ("„Was habe ich zuletzt notiert?“", "„What did I note lately?“"),
              ("feste Regel auf den eigenen Worten", "fixed rule on the person's own words"),
              ("Fragt die Person mit eigenen Worten nach dem, was sie zuletzt, heute oder diese Woche notiert hat, "
               "kommen die zuletzt geänderten Seiten zuerst. Ist in der Zeit nichts geändert, sagt das Werkzeug das, "
               "statt zu raten.",
               "If the person asks in their own words what they noted lately, today or this week, the pages changed "
               "last come first. If nothing changed in that time, the tool says so instead of guessing."),
              ("info", "ja", ("neueste Seiten zuerst", "newest pages first"))),
            S("s12", "frage", ("Keine Stelle gefunden?", "No passage found?"),
              ("mit Tags: wenigstens die Dokumente", "with tags: at least the documents"),
              ("Eine Stelle geht nur weiter, wenn sie mindestens {lokal.COVER} der Suchwörter enthält (Füllwörter wie "
               "„Informationen“ oder „Archiv“ zählen nicht); eine Händlerliste mit nur „Dresden“ ist keine Antwort zur "
               "Frauenkirche. Fällt so alles weg, sagt ein fester Satz: nichts Passendes, sag das und such im Archiv "
               "oder im Web, wenn angeboten. Findet die Suche nichts, waren aber Tags oder Art genannt, bekommt das "
               "Modell die Steckbrief-Zeilen der passenden Dokumente. Sonst heißt es: nichts gefunden, sag das, rate nicht.",
               "A passage only goes on when it holds at least {lokal.COVER} of the search words (filler words like "
               "„information“ or „archive“ do not count); a dealer list with only „Dresden“ is no answer about the "
               "Frauenkirche. If all drop out so, a fixed sentence says: nothing fitting, say so and look in the archive "
               "or on the web if offered. If the search finds nothing but tags or a kind were given, the model gets the "
               "card lines of the fitting documents. Otherwise: nothing found, say so, do not guess."),
              ("stop", "ja", ("Nichts gefunden, nicht raten", "Nothing found, do not guess"))),
            S("s13", "ende", ("Stellen mit Herkunft ans Modell", "Passages with source to the model"),
              ("als Text von außen", "as outside text"),
              ("Jede Stelle geht mit Dokument, Seite und Abschnitt ans Modell. Ab jetzt gilt die Antwort als eine, "
               "die Text von außen gelesen hat: Schalten, Merken und Erinnerungen sind in ihr gesperrt. Das Gerät "
               "zeigt die Quellen.",
               "Each passage goes to the model with document, page and section. From now on the answer counts as "
               "one that read outside text: switching, saving to memory and reminders are locked in it. The device "
               "shows the sources.")),
        ],
        "beispiele": [
            (("Frage nach einer Vertragsklausel", "Question about a contract clause"),
             ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "s12", "s13"],
             ("Gefunden: die Klausel und zwei Nachbarstellen, nachsortiert, mit Seite.",
              "Found: the clause and two neighbouring passages, re-ranked, with page.")),
            (("Vektormodell schläft noch", "Vector model still asleep"),
             ["s1", "s2", "s3", "s3!", "s4", "s5", "s7", "s8", "s9", "s9!", "s11", "s12", "s13"],
             ("Gefunden über den Volltext allein; die Antwort hat nicht gewartet.",
              "Found by full text alone; the answer did not wait.")),
            (("Rechnungen mit Tag, Wörter passen nicht", "Invoices with a tag, words do not fit"),
             ["s1", "s2", "s3", "s4", "s4!", "s5", "s6", "s7", "s8", "s9", "s9!", "s11", "s12", "s12!"],
             ("Keine Stelle, aber die Liste der Dokumente mit dem Tag.", "No passage, but the list of documents with the tag.")),
        ],
        "regeln": [
            [("Quelle", "Source"), ("Wie sie gefunden wird", "How it is found"), ("Wer", "Who")],
            [("Eigene Dokumente", "Own documents"), ("document_search: Volltext, Bedeutung, Nachsortieren", "document_search: full text, meaning, re-ranking"), ("eigenes Profil", "own profile")],
            [("Geteilte Dokumente", "Shared documents"), ("dieselbe Suche, nur „Für alle“ oder einzeln geteilt", "the same search, only „for everyone“ or shared singly"), ("andere Profile, nie Gäste", "other profiles, never guests")],
            [("Gedächtnis", "Memory"), ("wird nicht gesucht: steht in drei Blöcken im Systemprompt", "not searched: stands in three blocks in the system prompt"), ("eigenes Profil", "own profile")],
            [("Frühere Gespräche", "Earlier conversations"), ("history_search über Wörter", "history_search by words"), ("eigenes Profil", "own profile")],
            [("Kiwix", "Kiwix"), ("archive_search und wikipedia über das eigene Kiwix im Heimnetz", "archive_search and wikipedia via the own Kiwix in the home network"), ("alle Profile, nie Gäste", "all profiles, never guests")],
            [("Erst lokal suchen", "Look locally first"), ("Volltext ohne Warten auf Modelle, vor der ersten Runde", "full text without waiting for models, before the first round"), ("wie die Werkzeuge der Anfrage", "as the request's tools")],
            [("Wissensbuch", "Knowledge book"), ("document_search: passende Seiten vor den Stellen", "document_search: fitting pages before the passages"), ("eigenes Profil, nur eigene Dokumente", "own profile, own documents only")],
            [("Wissenskarte", "Knowledge map"), ("dritte Trefferliste: Punkte, die die Frage nennt, und ihre Nachbarn", "third list of hits: points the question names and their neighbours"), ("eigenes Profil, nur eigene Dokumente in der Suche", "own profile, own documents in the search only")],
            [("Mappen", "Collections"), ("vom Panel vor der ersten Runde nach Stufen: kurz, ganz bis zum Budget, sonst Suche", "by the panel before the first round by level: short, whole up to the budget, else search"), ("eigenes Profil, nur eigene Einträge", "own profile, own entries only")],
        ],
        "zahlen": [
            ("{nachsortieren.CANDIDATES}", ("Kandidaten für das Nachsortieren", "candidates for re-ranking"), "nachsortieren.CANDIDATES"),
            ("{nachsortieren.MIN_SCORE}", ("Untergrenze des Cross-Encoders", "cross-encoder's lower limit"), "nachsortieren.MIN_SCORE"),
            ("{documents.HEAD_WEIGHT}", ("Gewicht der Kontextzeile", "weight of the context line"), "documents.HEAD_WEIGHT"),
            ("{docembed.QUERY_TIMEOUT} s", ("längstes Warten auf den Fragevektor", "longest wait for the question vector"), "docembed.QUERY_TIMEOUT"),
            ("{docembed.MIN_FREE_GIB} GiB", ("freier Speicher, damit das Vektormodell startet", "free memory for the vector model to start"), "docembed.MIN_FREE_GIB"),
            ("{docembed.MIN_FREE_PANEL_GIB} GiB", ("dasselbe auf einem Panel-Rechner (Spark teilen)", "the same on a panel computer (Spark teilen)"), "docembed.MIN_FREE_PANEL_GIB"),
            ("{lokal.MAX_HITS}", ("Treffer höchstens bei „Erst lokal suchen“", "hits at most with „Look locally first“"), "lokal.MAX_HITS"),
            ("{lokal.MAX_HIT_CHARS}", ("Zeichen je Treffer bei „Erst lokal suchen“, um die Suchwörter", "characters per hit with „Look locally first“, around the search words"), "lokal.MAX_HIT_CHARS"),
            ("{lokal.MAX_WEB_CHARS}", ("Zeichen höchstens aus der Websuche des Panels bei „Erst lokal suchen“", "characters at most from the panel's web search with „Look locally first“"), "lokal.MAX_WEB_CHARS"),
            ("{documents.TABLE}", ("Zeichen, bis zu denen eine Tabelle eine Stelle bleibt", "characters up to which a table stays one passage"), "documents.TABLE"),
            ("{pdftabellen.BUDGET_S} s", ("längste Zeit je PDF für das Lesen der Tabellen", "longest time per PDF for reading its tables"), "pdftabellen.BUDGET_S"),
            ("{wissensbuch.PAGES_PER_DOC}", ("Seiten, die ein Dokument im Wissensbuch ändern darf", "pages one document may change in the knowledge book"), "wissensbuch.PAGES_PER_DOC"),
            ("{wissensbuch.MAX_PAGES}", ("Seiten im Wissensbuch pro Profil", "pages in the knowledge book per profile"), "wissensbuch.MAX_PAGES"),
            ("{wissensbuch.SAMPLE}", ("Sätze, die das Modell nachts gegen ihre Quelle prüft (Standard)", "sentences the model checks against their source at night (default)"), "wissensbuch.SAMPLE"),
            ("{wissenskarte.EDGES_PER_DOC}", ("Verbindungen, die ein Dokument in die Wissenskarte bringen darf", "connections one document may bring into the knowledge map"), "wissenskarte.EDGES_PER_DOC"),
            ("{wissenskarte.MAX_EDGES}", ("Verbindungen in der Wissenskarte pro Profil", "connections in the knowledge map per profile"), "wissenskarte.MAX_EDGES"),
            ("{wissenskarte.VIEW_NODES}", ("Punkte, die die Karte auf einmal zeigt", "points the map shows at once"), "wissenskarte.VIEW_NODES"),
            ("{wissenskarte.VIEW_EDGES}", ("Verbindungen, die die Karte auf einmal zeigt", "connections the map shows at once"), "wissenskarte.VIEW_EDGES"),
            ("{wissenskarte.LAGE_MOST}", ("angeheftete Punkte je Profil", "pinned points per profile"), "wissenskarte.LAGE_MOST"),
            ("{wissenskarte.LAGE_JE}", ("Punkte, die eine Anfrage höchstens anheftet", "points one request pins at most"), "wissenskarte.LAGE_JE"),
            ("{wissenskarte.LAGE_WEIT}", ("so weit liegt eine Lage höchstens von der Mitte", "a place lies at most this far from the middle"), "wissenskarte.LAGE_WEIT"),
            ("{wissenskarte.INSEL_RUNDEN}", ("Runden der Inseln-Regel höchstens", "rounds of the island rule at most"), "wissenskarte.INSEL_RUNDEN"),
            ("{wissenskarte.INSEL_MOST}", ("Inseln, die die Übersicht nennt", "islands the overview names"), "wissenskarte.INSEL_MOST"),
            ("{wissenskarte.INSEL_BRUECKEN}", ("Verbindungen zwischen Inseln in der Übersicht", "connections between islands in the overview"), "wissenskarte.INSEL_BRUECKEN"),
            ("{wissenskarte.WARTEN_MOST}", ("wartende Dokumente, die die Karte nennt", "waiting documents the map names"), "wissenskarte.WARTEN_MOST"),
            ("{wissensbuch.VOR_MOST}", ("Wünsche „Zuerst einarbeiten“ je Profil", "wishes „Work in first“ per profile"), "wissensbuch.VOR_MOST"),
            ("{wissensbuch.VOR_S} s", ("so lange gilt ein Wunsch „Zuerst einarbeiten“ höchstens", "a wish „Work in first“ holds this long at most"), "wissensbuch.VOR_S"),
            ("{wissenskarte.WEG_MOST}", ("Schritte, die wissenskarte.weg höchstens sucht", "steps wissenskarte.weg looks for at most"), "wissenskarte.WEG_MOST"),
            ("{wissenskarte.BAU_MOST}", ("Aufbauten der Karte, die das Panel im Speicher behält", "builds of the map the panel keeps in memory"), "wissenskarte.BAU_MOST"),
            ("{wissenskarte.BAU_S} s", ("so lange bleibt ein Aufbau höchstens", "a build stays this long at most"), "wissenskarte.BAU_S"),
            ("{wissenskarte.NACHT_SCHEIBE}", ("Verbindungen je Scheibe der Nachtprüfung", "connections per slice of the nightly check"), "wissenskarte.NACHT_SCHEIBE"),
            ("{wissenskarte.NACHT_FRISTEN}", ("Fristen ohne Zahl, die eine Scheibe höchstens entfernt", "deadlines without a number one slice removes at most"), "wissenskarte.NACHT_FRISTEN"),
            ("{documents.VEC_BLOCK}", ("Stellen je Block beim Vergleich der Vektoren", "passages per block when comparing vectors"), "documents.VEC_BLOCK"),
            ("{wissenskarte.DAY}", ("Dokumente am Tag für die Wissenskarte (Standard)", "documents a day for the knowledge map (default)"), "wissenskarte.DAY"),
            ("{wissenskarte.ENT_PER_DOC}", ("Personen, Firmen, Orte, Verträge, Konten und Fristen, die ein Dokument bringen darf", "people, companies, places, contracts, accounts and deadlines one document may bring"), "wissenskarte.ENT_PER_DOC"),
            ("{wissenskarte.MAX_ENT}", ("solche Punkte pro Profil", "such points per profile"), "wissenskarte.MAX_ENT"),
            ("{wissenskarte.ENT_NAME_LEN}", ("Zeichen, die der Name eines solchen Punktes höchstens hat", "characters the name of such a point has at most"), "wissenskarte.ENT_NAME_LEN"),
            ("{wissenskarte.ENT_DAY}", ("Dokumente am Tag für diese Punkte (Standard)", "documents a day for these points (default)"), "wissenskarte.ENT_DAY"),
            ("{wissensdoppelt.VERGLEICHE_MOST}", ("Paare, die ein Lauf der Doppelten je Profil höchstens vergleicht", "pairs one run for doubles compares per profile at most"), "wissensdoppelt.VERGLEICHE_MOST"),
            ("{wissensdoppelt.PAARE_MOST}", ("offene Vorschläge „Vielleicht doppelt“ je Profil", "open suggestions „Maybe double“ per profile"), "wissensdoppelt.PAARE_MOST"),
            ("{wissensdoppelt.AEHNLICH_MOST}", ("ähnlichste Punkte oben in „Zusammenführen mit …“", "most similar points on top of „Merge with …“"), "wissensdoppelt.AEHNLICH_MOST"),
            ("{wissensdoppelt.SCHEIBE_S} s", ("höchstens je Scheibe des ruhigen Laufs der Doppelten", "at most per slice of the quiet run for doubles"), "wissensdoppelt.SCHEIBE_S"),
            ("{wissenskarte.KARTE_MOST}", ("Stellen, die die Karte der Suche höchstens nennt", "passages the map names to the search at most"), "wissenskarte.KARTE_MOST"),
            ("{wissenskarte.KARTE_KNOTEN}", ("Punkte, die die Suchwörter höchstens treffen", "points the search words hit at most"), "wissenskarte.KARTE_KNOTEN"),
            ("{documents.KARTE_WEIGHT}", ("Gewicht der Liste aus der Karte", "weight of the list from the map"), "documents.KARTE_WEIGHT"),
            ("{mappen.MAX_MAPPEN}", ("Mappen pro Profil", "collections per profile"), "mappen.MAX_MAPPEN"),
            ("{mappen.MAX_EINTRAEGE}", ("Einträge je Mappe", "entries per collection"), "mappen.MAX_EINTRAEGE"),
            ("{mappen.TOKEN}", ("Token einer Mappe ans Modell (Standard)", "tokens of a collection to the model (default)"), "mappen.TOKEN"),
            ("{auswertung.TEXT_CHARS}", ("Zeichen der Stellen je Durchgang einer Auswertung", "characters of places per pass of an analysis"), "auswertung.TEXT_CHARS"),
            ("{auswertung.PASSES}", ("Durchgänge eines langen Dokuments höchstens", "passes of a long document at most"), "auswertung.PASSES"),
            ("{auswertung.DAY}", ("Auswertungen pro Profil und Tag (Standard)", "analyses per profile and day (default)"), "auswertung.DAY"),
            ("{auswertung.VORLAGEN_MOST}", ("eigene Arten (Vorlagen) des Admins höchstens", "own kinds (templates) of the admin at most"), "auswertung.VORLAGEN_MOST"),
            ("{auswertung.AUFTRAG_LEN}", ("Zeichen eines Auftrags einer Vorlage höchstens", "characters of a template's task at most"), "auswertung.AUFTRAG_LEN"),
            ("{abschrift.PIECE}", ("Sekunden je Stück einer Aufnahme", "seconds per piece of a recording"), "abschrift.PIECE"),
            ("{abschrift.OVERLAP}", ("Sekunden Überlappung vor einem Stück", "seconds of overlap in front of a piece"), "abschrift.OVERLAP"),
            ("{abschrift.WAIT_MOST}", ("Aufnahmen je Profil, die auf ihre Abschrift warten, höchstens", "recordings per profile waiting for their transcription at most"), "abschrift.WAIT_MOST"),
            ("{hoerstueck.STELLEN_ZEICHEN}", ("Zeichen an Stellen, die ein Hörstück dem Modell gibt, höchstens", "characters of places an audio overview gives the model at most"), "hoerstueck.STELLEN_ZEICHEN"),
            ("{hoerstueck.ZEILEN_MIN}", ("geprüfte Zeilen, ohne die kein Hörstück entsteht", "checked lines without which no audio overview is made"), "hoerstueck.ZEILEN_MIN"),
            ("{hoerstueck.UEBER_ANTEIL}", ("Anteil der Überleitungen an den Zeilen höchstens", "share of transitions among the lines at most"), "hoerstueck.UEBER_ANTEIL"),
            ("{hoerstueck.GESPEICHERT_MAX}", ("Hörstücke je Profil höchstens", "audio overviews per profile at most"), "hoerstueck.GESPEICHERT_MAX"),
            ("{hoerstueck.AUTO_MAX}", ("fertige Hörstücke in der Liste im Auto höchstens", "finished audio overviews in the car's list at most"), "hoerstueck.AUTO_MAX"),
            ("{doklink.MAX_AUF_EINMAL}", ("Adressen auf einmal bei Links als Dokument", "addresses at once for links as documents"), "doklink.MAX_AUF_EINMAL"),
            ("{doklink.MAX_WARTEN}", ("Adressen je Profil, die auf ihren Abruf warten, höchstens", "addresses per profile waiting to be fetched at most"), "doklink.MAX_WARTEN"),
        ],
        "einstellen": [
            ("Funktionen → Eigene Dokumente und darunter Bedeutungssuche an: Stellen bekommen einen Bedeutungsvektor "
             "(Standard aus).",
             "Features → Own documents and below it Meaning search on: passages get a meaning vector (default off)."),
            ("Funktionen → Eigene Dokumente und darunter Treffer nachsortieren an: dazu Modellgröße und wie lange "
             "höchstens gewartet wird.",
             "Features → Own documents and below it Re-rank hits on: with model size and the longest wait."),
            ("Funktionen → Eigene Dokumente und darunter Steckbrief und Tags an: Suche nach Tags und Art.",
             "Features → Own documents and below it Document card and tags on: search by tags and kind."),
            ("Funktionen → Eigene Dokumente und darunter Gemeinsame Dokumente an: Dokumente „Für alle“.",
             "Features → Own documents and below it Shared documents on: documents „for everyone“."),
            ("Funktionen → Eigene Dokumente und darunter Wissensbuch an: Seiten aus den eigenen Dokumenten, dazu "
             "wie viele Dokumente am Tag.",
             "Features → Own documents and below it Knowledge book on: pages from the own documents, with how many "
             "documents a day."),
            ("Funktionen → Eigene Dokumente → Wissensbuch und darunter Wissenskarte an: Verbindungen zwischen den "
             "Seiten, zu sehen im Menü Wissensbuch auf der Seite Karte, dazu wie viele Dokumente am Tag (eigene Grenze).",
             "Features → Own documents → Knowledge book and below it Knowledge map on: connections between the "
             "pages, shown in the menu Knowledge book on the page Map, with how many documents a day (own limit)."),
            ("Funktionen → Eigene Dokumente → Wissensbuch → Wissenskarte und darunter Personen, Firmen und Fristen an: "
             "eigene Punkte aus den Dokumenten auf der Karte, dazu wie viele Dokumente am Tag (eigene Grenze).",
             "Features → Own documents → Knowledge book → Knowledge map and below it People, companies and deadlines "
             "on: points of their own from the documents on the map, with how many documents a day (own limit)."),
            ("Funktionen → Eigene Dokumente → Wissensbuch → Wissenskarte → Personen, Firmen und Fristen und darunter "
             "Karte hilft der Suche an: die Karte als dritte Trefferliste der Dokumentsuche (Standard aus).",
             "Features → Own documents → Knowledge book → Knowledge map → People, companies and deadlines and below it "
             "Map helps the search on: the map as third list of hits of the document search (default off)."),
            ("Funktionen → Eigene Dokumente und darunter Auswertungen an: das Blatt Auswertungen im Detail jedes "
             "eigenen Dokuments, dazu wie viele Auswertungen am Tag.",
             "Features → Own documents and below it Analyses on: the sheet Analyses in the details of every own "
             "document, with how many analyses a day."),
            ("Funktionen → Eigene Dokumente und darunter Aufnahmen abschreiben an: Ton- und Videodateien unter Ich → "
             "Dokumente, dazu Größe, Länge und Minuten am Tag.",
             "Features → Own documents and below it Transcribe recordings on: audio and video files under Me → "
             "Documents, with size, length and minutes a day."),
            ("Funktionen → Eigene Dokumente und darunter Links als Dokument an: „Link hinzufügen“ unter Ich → "
             "Dokumente, dazu Größe je Seite und Abrufe am Tag.",
             "Features → Own documents and below it Links as documents on: „Add link“ under Me → Documents, with "
             "size per page and fetches a day."),
            ("Funktionen → Eigene Dokumente und darunter Mappen an: die Seite Mappen im Menü, dazu wie viele Token "
             "eine Mappe dem Modell höchstens gibt.",
             "Features → Own documents and below it Collections on: the page Collections in the menu, with how many "
             "tokens a collection gives the model at most."),
            ("Funktionen → Eigene Dokumente → Mappen und darunter Hörstück aus einer Mappe an: der Teil Hörstück in "
             "jeder Mappe, dazu wie viele am Tag und die drei Stimmen.",
             "Features → Own documents → Collections and below it Audio overview on: the part Audio overview in "
             "every collection, with how many a day and the three voices."),
        ],
        "sehen": [
            ("Zustand → Logs → Anfragen: der Schritt „Nachsortieren“ mit Zahl der Kandidaten, behaltenen Stellen und "
             "Zustand des Modells.",
             "Status → Logs → Requests: the step „Nachsortieren“ with the number of candidates, kept passages and "
             "the model's state."),
            ("Zustand → Logs → Diagnose, Bereich Wissen: Zeilen von wissen, docembed, lokal und kiwix, nur feste "
             "Wörter und Zahlen.",
             "Status → Logs → Diagnosis, area Wissen: lines of wissen, docembed, lokal and kiwix, fixed words and "
             "numbers only."),
        ],
        "mehr": [
            (("Wissensbuch", "Knowledge book"), [
                ("In ruhigen Minuten bekommt das Sprachmodell ein eigenes Dokument in nummerierten Stellen und höchstens "
                 "{wissensbuch.CANDIDATES} bestehende Seiten, die das Panel nach gemeinsamen Wörtern mit Titel, "
                 "Absender und Tags auswählt. Das Modell schlägt Sätze als JSON vor, jeden mit der Nummer seiner Stelle.",
                 "In quiet minutes the language model gets an own document in numbered passages and at most "
                 "{wissensbuch.CANDIDATES} existing pages the panel picks by words shared with title, sender and tags. "
                 "The model proposes sentences as JSON, each with the number of its passage."),
                ("Das Panel behält einen Satz nur, wenn seine Stelle existiert, jede Zahl und jedes Datum darin in der "
                 "Stelle steht, er höchstens {wissensbuch.MAX_LEN} Zeichen hat und weder Link noch Befehl enthält. Sagt "
                 "er dasselbe wie ein Satz der Seite mit anderer Zahl, bleiben beide als Widerspruch stehen. Ein Dokument "
                 "ändert höchstens {wissensbuch.PAGES_PER_DOC} Seiten.",
                 "The panel keeps a sentence only when its passage exists, every number and date in it stands in the "
                 "passage, it has at most {wissensbuch.MAX_LEN} characters and holds neither link nor command. If it "
                 "says the same as a sentence of the page with another number, both stay as a contradiction. One "
                 "document changes at most {wissensbuch.PAGES_PER_DOC} pages."),
                ("Bei einer Frage legt document_search die passendsten Seiten vor die Stellen, jeder Satz mit Quelle. "
                 "Die Seiten sind Text von außen wie die Dokumente.",
                 "On a question document_search puts the best fitting pages before the passages, each sentence with "
                 "its source. The pages are outside text like the documents."),
                ("Die passenden Seiten findet ein eigener Suchindex (SQLite FTS5, Tabelle wb_fts: Titel und Sätze "
                 "jeder Seite als Suchwörter). Feste SQL-Trigger merken sich jede Seite, deren Titel oder Sätze sich "
                 "ändern, und vor jedem Speichern schreibt das Panel ihre Zeile neu (wissensbuch._fts_sync); ein "
                 "Buch von vorher bekommt den Index einmal. Gezählt wird wie bisher: gemeinsame Wörter, der Titel "
                 "dreifach. Fehlt FTS5, zählt das Panel die Wörter aller Seiten wie früher. Andere Teile des Panels "
                 "lesen über wissensbuch.liste nur Seiten-Ids mit Rang (höchstens {wissensbuch.LISTE_MOST}, nur das "
                 "eigene Profil, nur wenn das Wissensbuch für es frei ist).",
                 "The fitting pages are found by an own search index (SQLite FTS5, table wb_fts: title and sentences "
                 "of each page as search words). Fixed SQL triggers note every page whose title or sentences change, "
                 "and before each save the panel writes its row again (wissensbuch._fts_sync); a book from before gets "
                 "the index once. The count is as before: shared words, the title three times. Without FTS5 the panel "
                 "counts the words of all pages as it used to. Other parts of the panel read only page ids with their "
                 "rank through wissensbuch.liste (at most {wissensbuch.LISTE_MOST}, only the own profile, only when "
                 "the knowledge book is allowed for it)."),
                ("Nachts (im Fenster der Suchprüfung, einmal je Profil) prüft das Panel mit festen Regeln: ein neu "
                 "gelesenes Dokument wird neu eingearbeitet, Sätze verschwundener Dokumente gehen, gedaechtnis.check "
                 "markiert vorbeigegangene Daten und alte Zeitwörter als „veraltet?“. Danach beantwortet das Modell für "
                 "bis zu {wissensbuch.SAMPLE} Sätze nur „steht das so in der Stelle?“; ein Nein entfernt den Satz. "
                 "Gelöschte oder ausgelassene Dokumente nehmen ihre Sätze sofort mit (documents.on_gone).",
                 "At night (in the search check's window, once per profile) the panel checks by fixed rules: a document "
                 "read again is worked in again, sentences of vanished documents go, gedaechtnis.check marks passed "
                 "dates and old time words as „out of date?“. Then the model answers for up to {wissensbuch.SAMPLE} "
                 "sentences only „does the passage say so?“; a no removes the sentence. Deleted or left-out documents "
                 "take their sentences at once (documents.on_gone)."),
                ("Stützt sich eine Antwort auf mindestens {wissensbuch.OFFER_MIN} Quellen (Dokumente oder Kiwix-Artikel), "
                 "merkt sich das Panel sie eine Stunde im Speicher; erst der Klick „Ins Wissensbuch“ legt sie als Seite "
                 "„Antwort“ ab. Jeder Satz braucht eine Stelle aus diesen Quellen mit allen seinen Zahlen und genug "
                 "gemeinsamen Wörtern. Export als Obsidian-Ordner (ZIP); nachts eine Kopie in den Ablage-Ordner, wenn "
                 "das Profil automatisch ablegt und sich das Buch geändert hat.",
                 "When an answer rests on at least {wissensbuch.OFFER_MIN} sources (documents or Kiwix articles), the "
                 "panel keeps it in memory for an hour; only the click „To the knowledge book“ files it as a page "
                 "„Answer“. Every sentence needs a passage from these sources with all its numbers and enough shared "
                 "words. Export as Obsidian folder (ZIP); at night a copy into the filing folder when the profile files "
                 "automatically and the book changed."),
            ]),
            (("Wissenskarte", "Knowledge map"), [
                ("Ist die Wissenskarte an, bekommt das Sprachmodell nach dem Wissensbuch dasselbe Dokument noch einmal "
                 "mit höchstens {wissenskarte.NODES_PER_DOC} Seiten, die das Panel auswählt (die Seiten des Dokuments "
                 "und Seiten, deren Titel es nennt). Das Modell schlägt Verbindungen als JSON vor, jede mit einer Art "
                 "aus einer festen Liste und der Nummer ihrer Stelle.",
                 "When the knowledge map is on, the language model gets the same document again after the knowledge "
                 "book, with at most {wissenskarte.NODES_PER_DOC} pages the panel picks (the document's pages and "
                 "pages whose title it names). The model proposes connections as JSON, each with a kind from a fixed "
                 "list and the number of its passage."),
                ("Das Panel behält eine Verbindung nur, wenn beide Seiten angeboten waren, beide in der Stelle genannt "
                 "sind, jede Zahl des Zusatzes in der Stelle steht und eine Ursache (führte zu, verursacht, erhöht, "
                 "senkt) ein Wort des Grundes in der Stelle hat. Höchstens {wissenskarte.EDGES_PER_DOC} je Dokument; "
                 "„Stimmt nicht“ bringt dieselbe Verbindung aus demselben Dokument nie wieder.",
                 "The panel keeps a connection only when both pages were offered, both are named in the passage, "
                 "every number of the detail stands in the passage and a cause (led to, causes, raises, lowers) has a "
                 "word of reason in the passage. At most {wissenskarte.EDGES_PER_DOC} per document; „Not right“ never "
                 "brings the same connection back from the same document."),
                ("Die Karte zeichnen Browser und App mit eigenem Code aus Namen und Arten, nie aus SVG, Mermaid oder "
                 "DOT des Modells. Das Panel liefert nur den sichtbaren Teil mit höchstens {wissenskarte.VIEW_NODES} "
                 "Punkten; der Export als Mermaid- oder Graphviz-Text entsteht aus festem Code mit gereinigten Namen.",
                 "Browser and app draw the map with their own code from names and kinds, never from SVG, Mermaid or "
                 "DOT of the model. The panel only answers the visible part with at most {wissenskarte.VIEW_NODES} "
                 "points; the export as Mermaid or Graphviz text comes from fixed code with cleaned names."),
                ("Zuerst einarbeiten: Die Karte nennt bis zu {wissenskarte.WARTEN_MOST} Dokumente, die sie noch nicht "
                 "hat. Zieht die Besitzerin oder der Besitzer eines davon auf die Karte (oder tippt „Zuerst“), prüft "
                 "wissenskarte.vorziehen: eigenes, durchsuchbares, fertiges Dokument, von der Karte noch nicht "
                 "eingearbeitet, vom Wissensbuch nicht abgelehnt; dann steht es in wb_vor, und Wissensbuch, Karte und "
                 "Punkte nehmen es vor allen anderen (wissensbuch.VOR_ORDER). Die Tagesgrenzen bleiben; höchstens "
                 "{wissensbuch.VOR_MOST} Wünsche je Profil, jeder höchstens {wissensbuch.VOR_S} s. Hat eine Seite im "
                 "Wissensbuch Sätze mit der Marke „widerspruch“, liefert die Karte ihre Zahl (w) und der Punkt ist rot "
                 "umrandet. Ein gezogener Punkt wird angeheftet (wissenskarte.anheften, Tabelle wk_lage): nur Punkte der "
                 "Karte, Zahlen innerhalb ±{wissenskarte.LAGE_WEIT}, höchstens {wissenskarte.LAGE_JE} je Anfrage und "
                 "{wissenskarte.LAGE_MOST} je Profil; view liefert die Lagen der gezeigten Punkte mit, wissenskarte.loesen "
                 "gibt einen oder alle frei. Zeitfilter (wissenskarte.zeit_ok): von und bis als JJJJ-MM oder JJJJ-MM-TT "
                 "gegen das Datum des Dokuments (Steckbrief, sonst der Tag, an dem es kam), neu nur aus "
                 "wissenskarte.ZEIT_NEU Tagen gegen wk_edges.made; jede Verbindung trägt Datum und Frist ihres Dokuments "
                 "für die Zeitleiste. Themen-Inseln (wissenskarte.inseln): Label-Propagation im Aufbau der Karte, "
                 "höchstens {wissenskarte.INSEL_RUNDEN} Runden in fester Reihenfolge, bei Gleichstand die Insel, deren "
                 "erster Punkt zuerst kommt; die Übersicht nennt höchstens {wissenskarte.INSEL_MOST} Inseln und "
                 "{wissenskarte.INSEL_BRUECKEN} Verbindungen zwischen ihnen und kommt von selbst, wenn die Karte mehr "
                 "Punkte hat, als eine Antwort zeigt.",
                 "Work in first: the map names up to {wissenskarte.WARTEN_MOST} documents it does not have yet. When "
                 "the owner drags one of them onto the map (or taps „First“), wissenskarte.vorziehen checks: an own, "
                 "searched, ready document, not yet worked in by the map, not refused by the knowledge book; then it "
                 "stands in wb_vor, and the knowledge book, the map and the points take it before all others "
                 "(wissensbuch.VOR_ORDER). The daily limits stay; at most {wissensbuch.VOR_MOST} wishes per profile, "
                 "each for {wissensbuch.VOR_S} s at most. When a page of the knowledge book has sentences marked "
                 "„widerspruch“, the map hands their number (w) and the point has a red border. A dragged point is pinned "
                 "(wissenskarte.anheften, table wk_lage): only points of the map, numbers within "
                 "±{wissenskarte.LAGE_WEIT}, at most {wissenskarte.LAGE_JE} per request and {wissenskarte.LAGE_MOST} per "
                 "profile; view hands the places of the points shown, wissenskarte.loesen frees one or all. Time filter "
                 "(wissenskarte.zeit_ok): von and bis as YYYY-MM or YYYY-MM-DD against the document's date (Steckbrief, "
                 "else the day it came), neu only of wissenskarte.ZEIT_NEU days against wk_edges.made; every connection "
                 "carries the date and deadline of its document for the timeline. Topic islands (wissenskarte.inseln): "
                 "label propagation in the build of the map, at most {wissenskarte.INSEL_RUNDEN} rounds in a fixed order, "
                 "on a tie the island whose first point comes first; the overview names at most "
                 "{wissenskarte.INSEL_MOST} islands and {wissenskarte.INSEL_BRUECKEN} connections between them and comes "
                 "by itself when the map has more points than one answer shows."),
                ("Den Aufbau der Karte (Namen, Verbindungen je Punkt und Dokument, wer neben wem steht) holt eine "
                 "feste Abfrage aus SQLite und das Panel behält ihn im Speicher, solange sich nichts ändert: Trigger "
                 "zählen jede Änderung der Tabellen in wissenskarte.STAND_TABELLEN in wk_stand, höchstens "
                 "{wissenskarte.BAU_MOST} Aufbauten und {wissenskarte.BAU_S} s lang. Jede Antwort wählt daraus nur "
                 "ihren Teil, höchstens {wissenskarte.VIEW_EDGES} Verbindungen. Zwei feste Abfragen mit Werten nur "
                 "als Parameter, nie aus Text des Modells: wissenskarte.rund_um (Punkte um einen Punkt, je Schritt "
                 "eine Abfrage über die Indizes für den ganzen Ring, jeder Punkt nur einmal, ein Ring läuft also nie "
                 "weiter) und wissenskarte.weg (kürzester Weg, höchstens {wissenskarte.WEG_MOST} Schritte, von beiden "
                 "Enden zugleich, endet, sobald sie sich treffen). Die Liste für die Suche findet ihre Punkte über "
                 "den Wortindex wk_entwort (Trigger merken neue und geänderte Punkte, wissenskarte._worte_sync "
                 "schreibt sie mit jedem Speichern), nie über alle Punkte. Die Nachtprüfung läuft in Scheiben von "
                 "{wissenskarte.NACHT_SCHEIBE} Verbindungen und {wissenskarte.NACHT_FRISTEN} Fristen.",
                 "The build of the map (names, connections per point and document, who stands next to whom) comes "
                 "from one fixed query in SQLite and the panel keeps it in memory while nothing changes: triggers "
                 "count every change of the tables in wissenskarte.STAND_TABELLEN in wk_stand, at most "
                 "{wissenskarte.BAU_MOST} builds for {wissenskarte.BAU_S} s. Each answer only picks its part from it, "
                 "at most {wissenskarte.VIEW_EDGES} connections. Two fixed queries with values only as parameters, "
                 "never from the model's text: wissenskarte.rund_um (points around a point, one query over the "
                 "indexes per step for the whole ring, each point only once, so a ring never runs on) and "
                 "wissenskarte.weg (shortest way, at most {wissenskarte.WEG_MOST} steps, from both ends at once, "
                 "ending as soon as they meet). The list for the search finds its points over the word index "
                 "wk_entwort (triggers mark new and changed points, wissenskarte._worte_sync writes them with every "
                 "commit), never over all points. The nightly check runs in slices of {wissenskarte.NACHT_SCHEIBE} "
                 "connections and {wissenskarte.NACHT_FRISTEN} deadlines."),
            ]),
            (("Personen, Firmen und Fristen", "People, companies and deadlines"), [
                ("Ist der Schalter unter der Wissenskarte an, schlägt das Sprachmodell nach den Verbindungen je Stelle "
                 "eines Dokuments nur JSON vor: Personen, Firmen, Orte, Verträge, Konten und Fristen mit Art und "
                 "Nummer der Stelle. Das Panel behält einen Namen nur nach festen Regeln (wissenskarte.check_ent): die "
                 "Art aus der festen Liste, der Name steht in der Stelle (klein, ohne Akzente, Leerzeichen "
                 "zusammengezogen), 2 bis {wissenskarte.ENT_NAME_LEN} Zeichen ohne Link, Auszeichnung oder Befehl, eine "
                 "Frist nur mit Datum oder Zahl mit Zeiteinheit im Namen, ein Konto nur als IBAN oder Nummer; höchstens "
                 "{wissenskarte.ENT_PER_DOC} je Dokument und {wissenskarte.MAX_ENT} je Profil. Verbindungen dieser "
                 "Punkte prüft dieselbe Regel wie die der Seiten.",
                 "When the switch below the knowledge map is on, the language model proposes only JSON per passage of a "
                 "document after the connections: people, companies, places, contracts, accounts and deadlines with "
                 "kind and the number of the passage. The panel keeps a name only by fixed rules "
                 "(wissenskarte.check_ent): the kind from the fixed list, the name stands in the passage (lower case, "
                 "without accents, spaces drawn together), 2 to {wissenskarte.ENT_NAME_LEN} characters without link, "
                 "markup or command, a deadline only with a date or a number with a unit in its name, an account only as IBAN or number; at "
                 "most {wissenskarte.ENT_PER_DOC} per document and {wissenskarte.MAX_ENT} per profile. Connections of "
                 "these points are checked by the same rule as those of the pages."),
                ("Jeder Punkt hat eine feste Nummer (wk_ent) und seine Stellen (wk_ment: Dokument und Stück). Andere "
                 "Teile lesen nur: wissenskarte.finde_knoten (genau über Name und andere Namen) und "
                 "wissenskarte.knoten_liste (nach Namen sortiert) und wissenskarte.knoten_von_dok (die Punkte eines "
                 "Dokuments nach Art und Name, höchstens {wissenskarte.LISTE_MOST}). Zusammenführen (wissenskarte.zusammen), Umbenennen "
                 "und Löschen geschehen nur per Klick der Besitzerin oder des Besitzers mit dem Code von „Bestätigen“, "
                 "nie durch das Modell; jede Änderung meldet wissenskarte.GEAENDERT. Geht ein Dokument, gehen seine "
                 "Stellen sofort mit, ein Punkt ohne Stelle verschwindet.",
                 "Every point has a fixed number (wk_ent) and its passages (wk_ment: document and piece). Other parts "
                 "only read: wissenskarte.finde_knoten (exactly by name and other names) and wissenskarte.knoten_liste "
                 "(sorted by name) and wissenskarte.knoten_von_dok (the points of one document by kind and name, at most "
                 "{wissenskarte.LISTE_MOST}). Merging (wissenskarte.zusammen), renaming and deleting happen only by the owner's "
                 "click with the code of „Confirm“, never by the model; every change reports to "
                 "wissenskarte.GEAENDERT. When a document goes, its passages go with it at once, a point without a "
                 "passage disappears."),
                ("Seite und Punkt, Typregeln, Fristen: Heißt eine Seite des Wissensbuchs wie ein Punkt der Art person, "
                 "firma oder ort, sind beide ein Punkt (wk_entpage); die feste Regel wissenskarte._verbinde verbindet sie "
                 "beim Einlesen der Punkte, nachts und einmal beim Anlegen, nie das Modell. Ihre Verbindungen zählen in "
                 "view, rund_um, weg und liste als die des Punktes; umbenannt werden beide zusammen "
                 "(wissensbuch.retitle, der alte Titel bleibt in wb_alttitel, so entsteht beim Einarbeiten keine "
                 "Doppelseite). Jede Verbindung folgt der Tabelle wissenskarte.TYPEN (erlaubte Arten am Anfang und am "
                 "Ende, eine Seite zählt als „seite“), eine Frist braucht im Namen ein Datum oder eine Zahl mit "
                 "Zeiteinheit (wissenskarte.frist_name, Zahlwörter über eine feste Liste). Die Nachtprüfung "
                 "(wissenskarte.nachtpruefung) entfernt, was vorher gespeichert wurde und dagegen verstößt.",
                 "Page and point, type rules, deadlines: when a page of the knowledge book has the name of a point of the "
                 "kind person, firma or ort, both are one point (wk_entpage); the fixed rule wissenskarte._verbinde links "
                 "them when points are read, at night and once when the table is made, never the model. Their "
                 "connections count as the point's in view, rund_um, weg and liste; both are renamed together "
                 "(wissensbuch.retitle, the old title stays in wb_alttitel, so working in makes no double page). Every "
                 "connection follows the table wissenskarte.TYPEN (allowed kinds at the start and the end, a page counts "
                 "as „seite“), a deadline needs a date or a number with a unit of time in its name "
                 "(wissenskarte.frist_name, number words by a fixed list). The nightly check (wissenskarte.nachtpruefung) "
                 "removes what was stored before and breaks them."),
                ("Doppelte (wissensdoppelt.py) erkennt nur eine feste Regel, wissensdoppelt.aehnlich, nie das Modell: "
                 "jeder Name in seiner Normalform je Art (wissensdoppelt.normalform: ß/ss und Umlaute, Satzzeichen, bei "
                 "Personen ohne Anrede und Titel und „Nachname, Vorname“ umgestellt, bei Firmen ohne Rechtsform und "
                 "„Firma“, bei Orten „Str.“ als „Straße“). „Gleich“ sind nur Personen mit Vor- und Nachnamen und Orte, "
                 "die sich allein darin unterscheiden, sowie Konten, Verträge und Fristen mit derselben Normalform; beim "
                 "Einlesen wird so ein Name ein anderer Name des Punktes (wissensdoppelt.gleich_id), vorhandene führt "
                 "der ruhige Lauf über wissenskarte.zusammen zusammen (wissensdoppelt.lauf). Ein Vorschlag sind kleine "
                 "Schreibfehler (Damerau-Levenshtein höchstens 2 ab 6 Buchstaben, 1 bei 4 bis 5), eine Initiale, wenn "
                 "genau eine Person passt, und eine Firma mit gleichem Kern; verglichen wird nur in Blöcken, höchstens "
                 "{wissensdoppelt.VERGLEICHE_MOST} Paare je Lauf, höchstens {wissensdoppelt.PAARE_MOST} offene "
                 "Vorschläge. Der Lauf geht in Scheiben von höchstens {wissensdoppelt.SCHEIBE_S} s, die nächste macht "
                 "weiter, wo die letzte stand (im Speicher; geänderte Punkte beginnen ihn neu). „Verschieden“ (wissensdoppelt.verschieden) merkt sich die Namen, das Paar kommt nie "
                 "wieder; ein gelöschter Punkt kommt auch in keiner „gleichen“ Schreibweise zurück "
                 "(wissensdoppelt.gesperrt). Zusammenführen bleibt der Klick mit Code. „Zusammenführen mit …“ zeigt oben die "
                 "{wissensdoppelt.AEHNLICH_MOST} ähnlichsten Punkte derselben Art (wissensdoppelt.auswahl), den Rest über "
                 "die Suche.",
                 "Doubles (wissensdoppelt.py) are found by one fixed rule only, wissensdoppelt.aehnlich, never by the "
                 "model: every name in its normal form per kind (wissensdoppelt.normalform: ß/ss and umlauts, signs, "
                 "people without form of address and title and „last name, first name“ turned round, companies without "
                 "legal form and „Firma“, places with „Str.“ as „Straße“). „The same“ are only people with first and "
                 "last name and places that differ in nothing else, and accounts, contracts and deadlines with the same "
                 "normal form; while reading such a name becomes an other name of the point (wissensdoppelt.gleich_id), "
                 "the quiet run merges points already there through wissenskarte.zusammen (wissensdoppelt.lauf). A "
                 "suggestion are small typing errors (Damerau-Levenshtein at most 2 from 6 letters, 1 for 4 to 5), an "
                 "initial when exactly one person fits, and a company with the same core; compared only in blocks, at "
                 "most {wissensdoppelt.VERGLEICHE_MOST} pairs per run, at most {wissensdoppelt.PAARE_MOST} open "
                 "suggestions. The run goes in slices of at most {wissensdoppelt.SCHEIBE_S} s, the next goes on where "
                 "the last stood (in the memory; changed points start it again). „Different“ (wissensdoppelt.verschieden) keeps the names, the pair never comes back; "
                 "a deleted point also never comes back in a spelling that is „the same“ (wissensdoppelt.gesperrt); "
                 "merging stays the click with the code. „Merge with …“ shows the {wissensdoppelt.AEHNLICH_MOST} most "
                 "similar points of the same kind on top (wissensdoppelt.auswahl), the rest by search."),
            ]),
            (("Auswertungen", "Analyses"), [
                ("Die ruhige Kette (wissen.KETTE, eine Liste für die Reihenfolge) ruft auswertung.due_once nach der "
                 "Wissenskarte und den Schlagworten von Finden. auswertung.naechster nimmt zuerst, was die Person per "
                 "Klick bestellt hat, dann Kurzfassung und Kernaussagen der neuesten Dokumente; ein langes Dokument "
                 "nur nach wissen.long_ok. auswertung.stellen schneidet das Dokument in Durchgänge von höchstens "
                 "{auswertung.TEXT_CHARS} Zeichen, höchstens {auswertung.PASSES}; jeder Durchgang läuft über "
                 "vorrang.run und bricht ab, sobald jemand spricht (die Art wartet dann wieder). Höchstens "
                 "{auswertung.DAY} Arten pro Profil und Tag (Standard), eine kaputte Antwort höchstens "
                 "{auswertung.VERSUCHE} Mal.",
                 "The quiet chain (wissen.KETTE, one list for the order) calls auswertung.due_once after the "
                 "knowledge map and the tags of Find. auswertung.naechster takes first what the person ordered by "
                 "click, then summary and key points of the newest documents; a long document only after "
                 "wissen.long_ok. auswertung.stellen cuts the document into passes of at most "
                 "{auswertung.TEXT_CHARS} characters, at most {auswertung.PASSES}; every pass runs through "
                 "vorrang.run and stops as soon as somebody speaks (the kind then waits again). At most "
                 "{auswertung.DAY} kinds per profile and day (default), a broken answer at most "
                 "{auswertung.VERSUCHE} times."),
                ("auswertung.pruefe behält einen Punkt des Modells nur, wenn seine Stelle angeboten war, "
                 "wissensbuch.check_sentence gegen diese Stelle besteht (jede Zahl steht dort, keine Links, kein "
                 "Markup, keine Befehlswörter) und bei Kurzfassung und Kernaussagen wissensbuch.match genug Wörter der "
                 "Stelle findet; eine Frage endet mit „?“, ihre Antwort ist die Stelle selbst. Doppelte und Punkte mit "
                 "„Stimmt nicht“ (aw_block) fallen weg, höchstens auswertung.MOST je Art. Ein neu gelesenes Dokument "
                 "(anderer Fingerabdruck der Stücke) wartet wieder. auswertung.inhalt baut das Inhaltsverzeichnis aus "
                 "chunks.part, auswertung.fristen nimmt die Frist des Steckbriefs und die Punkte der Wissenskarte "
                 "(wissenskarte.knoten_von_dok, nur lesend): beides ohne Modell. Modelltext geht nie ins Gedächtnis, "
                 "ins Wissensbuch oder in die Suche; das Werkzeug dokument_auswertung gibt ihn als Text von außen.",
                 "auswertung.pruefe keeps a point of the model only when its place was offered, "
                 "wissensbuch.check_sentence passes against that place (every number stands there, no links, no "
                 "markup, no command words) and, for summary and key points, wissensbuch.match finds enough words of "
                 "the place; a question ends with „?“, its answer is the place itself. Doubles and points marked "
                 "„not right“ (aw_block) go, at most auswertung.MOST per kind. A document read again (another "
                 "fingerprint of its pieces) waits again. auswertung.inhalt builds the contents from chunks.part, "
                 "auswertung.fristen takes the deadline of the profile card and the points of the knowledge map "
                 "(wissenskarte.knoten_von_dok, read only): both without the model. Model text never goes into the "
                 "memory, the knowledge book or the search; the tool dokument_auswertung hands it over as outside "
                 "text."),
                ("Eigene Arten des Admins (Vorlagen, höchstens {auswertung.VORLAGEN_MOST}) liegen in "
                 "STATE/auswertung-vorlagen.json; auswertung.check_vorlage lässt Name und Auftrag (höchstens "
                 "{auswertung.AUFTRAG_LEN} Zeichen) nur ohne Links, Markup und Befehlswörter durch, auch beim Lesen. "
                 "Der Auftrag steht als zitiertes Thema im festen Rahmen des Prompts, die Antwort geht durch dieselbe "
                 "Prüfung wie die Kernaussagen. auswertung.auto_arten nimmt chat.doc_auswertung_auto (Standard "
                 "Kurzfassung und Kernaussagen) und die Vorlagen mit „von selbst“. auswertung.frist_tag liest ein "
                 "volles Datum nur aus dem Namen einer Frist der Wissenskarte, nie aus der Umgebung, und bietet "
                 "„Erinnern“ wie beim Steckbrief. auswertung.fuer_mappe gibt einer Mappe in der Stufe „kurz“ "
                 "Kurzfassung, Kernaussagen und Vorlagen mit Seite mit, als Daten.",
                 "The admin's own kinds (templates, at most {auswertung.VORLAGEN_MOST}) lie in "
                 "STATE/auswertung-vorlagen.json; auswertung.check_vorlage lets name and task (at most "
                 "{auswertung.AUFTRAG_LEN} characters) through only without links, markup and command words, also "
                 "when reading. The task stands as a quoted topic in the fixed frame of the prompt, the answer goes "
                 "through the same check as the key points. auswertung.auto_arten takes chat.doc_auswertung_auto "
                 "(default summary and key points) and the templates with „by itself“. auswertung.frist_tag reads a "
                 "full date only from the name of a deadline of the knowledge map, never from around it, and offers "
                 "„Remind“ as for the profile card. auswertung.fuer_mappe gives a collection at the level „short“ "
                 "the summary, key points and templates with their page, as data."),
            ]),
            (("Aufnahmen abschreiben", "Transcribing recordings"), [
                ("abschrift.aufnehmen nimmt eine Ton- oder Videodatei nur, wenn ihr Inhalt nach den ersten Bytes zur "
                 "Endung passt (abschrift.fits), kopiert sie in Teilen mit ihrer Grenze unter die Dokument-ID (0600) "
                 "und liest die Länge mit ffprobe; höchstens {abschrift.WAIT_MOST} warten je Profil. In der ruhigen "
                 "Kette nach den Seitenbildern schneidet abschrift.schneiden mit ffmpeg (nur die lokale Datei, feste "
                 "Argumente) ein Stück von {abschrift.PIECE} s, ab dem zweiten mit {abschrift.OVERLAP} s davor, und "
                 "abschrift.stueck schickt es über vorrang.run an die eigene Spracherkennung, mit der Stufe „hinten“ "
                 "und dem Vorrang-Schlüssel: common.signed_low lässt nur so eine Anfrage unmarkiert, echte Sprache "
                 "bricht das Stück ab, und es kommt in der nächsten Pause noch einmal. abschrift.trim_edge nimmt die "
                 "doppelt gehörten Wörter am Rand heraus. Die Seite eines Stücks ist seine Startsekunde; "
                 "documents.stelle macht daraus „bei 12:30“, wissen.where „Aufnahme: …, bei 12:30“. Die Abschrift "
                 "ist Text von außen.",
                 "abschrift.aufnehmen takes an audio or video file only when its content fits its ending by its first "
                 "bytes (abschrift.fits), copies it in parts with its limit under the document id (0600) and reads "
                 "the length with ffprobe; at most {abschrift.WAIT_MOST} wait per profile. In the quiet chain after "
                 "the page pictures abschrift.schneiden cuts with ffmpeg (only the local file, fixed arguments) a "
                 "piece of {abschrift.PIECE} s, from the second one with {abschrift.OVERLAP} s in front, and "
                 "abschrift.stueck sends it through vorrang.run to the own speech recognition, with the stage "
                 "„hinten“ and the priority key: common.signed_low leaves only such a request unmarked, real speech "
                 "cancels the piece and it comes again in the next pause. abschrift.trim_edge takes out the words "
                 "heard twice at the edge. A piece's page is its start second; documents.stelle makes „bei 12:30“ of "
                 "it, wissen.where „Aufnahme: …, bei 12:30“. The transcript is outside text."),
            ]),
            (("Hörstück aus einer Mappe", "Audio overview of a collection"), [
                ("hoerstueck.stellen gibt dem Modell nur Stücke der Originale aus den Dokumenten der Mappe auf kurz "
                 "und ganz, höchstens {hoerstueck.STELLEN_ZEICHEN} Zeichen, im Wechsel aus jedem Dokument; nie Seiten "
                 "des Wissensbuchs und nie Text der Auswertungen (Modelltext ist nie Quelle für Modelltext). Das Modell "
                 "liefert nur ein Drehbuch als JSON; hoerstueck.pruefe behält eine Zeile nur nach festen Regeln: "
                 "Sprecher A, B oder C (mit zwei Stimmen A und B), eine Aussage nur mit angebotener Stelle und "
                 "wissensbuch.check_sentence gegen sie, eine Überleitung nur ohne Ziffer und aus der festen Wortliste "
                 "(hoerstueck.ueberleitung_ok), Überleitungen höchstens {hoerstueck.UEBER_ANTEIL} der Zeilen, Länge der "
                 "Wahl; unter {hoerstueck.ZEILEN_MIN} Zeilen entsteht keins. In der ruhigen Kette nach den "
                 "Auswertungen spricht hoerstueck.zeile je Schritt genau eine Zeile über tonteile.sprich mit Stufe "
                 "„hinten“ und Vorrang-Schlüssel (common.signed_low), durch vorrang.run: echte Sprache bricht ab, die "
                 "Zeile kommt wieder. Lädt VoiceDesign erst (es läuft nach Bedarf), wartet die Zeile 30 Sekunden und kommt "
                 "wieder; erst nach 10 Minuten ohne VoiceDesign, oder sofort, wenn es nicht starten kann, sprechen die "
                 "festen Stimmen für den Rest des Stücks, und das Drehbuch nennt den Grund (hoerstueck.ERSATZ). "
                 "hoerstueck.zusammen setzt die Teile mit Pausen zusammen, merkt sich den Beginn "
                 "jeder Zeile (das Panel und die App heben beim Abspielen die Zeile hervor), ffmpeg schreibt Opus und "
                 "hoerstueck.m4a eine AAC-Kopie für den Player des iPhones und Telegram (beide nehmen kein Ogg). "
                 "hoerstueck.melden schickt „Hörstück fertig“ über push.send mit dem Weg zur Mappe, nur mit dem Namen "
                 "der Mappe; hoerstueck.an_telegram schickt auf Klick per sendAudio nur an den eigenen verknüpften "
                 "Chat (telegram.send_file, Persönliches dort erlaubt, Notaus). Das Drehbuch entsteht in der Sprache "
                 "der Seite oder App (Deutsch oder Englisch) mit denselben Regeln und einer englischen Wortliste. "
                 "Höchstens {hoerstueck.GESPEICHERT_MAX} je Profil; ein Hörstück wird nie ein Dokument. Die Tagesgrenze gilt "
                 "nie für ein Profil ohne Tageslimit (coadmin.unbegrenzt: der Admin oder „Ohne Tageslimit“), ebenso bei "
                 "Auswertungen, Abschriften und Links. „Sofort "
                 "erstellen“ darf nur der Admin (coadmin.ist_admin prüft es auf dem Server: Login des "
                 "Panel-Passworts oder das Profil selbst mit der Rolle „Admin“, nie ein Verwalter oder Gast): "
                 "hoerstueck.sofort_lauf macht ein neues oder vorgezogenes Stück ohne ruhige Minuten, ohne die Kette "
                 "davor und ohne Tagesgrenze, mit denselben Regeln; jede Anfrage geht weiter durch vorrang.run und "
                 "mit der Stufe „hinten“, echte Sprache geht also vor. Höchstens eins zugleich "
                 "(hoerstueck._sofort_offen); solange es läuft, lässt die Kette die Hörstücke liegen; nach einem Neustart "
                 "nimmt hoerstueck.weiter ein offenes erzwungenes Stück wieder auf, ein Start, der nicht geht, gibt den "
                 "Platz sofort frei. Worauf die Arbeit gerade wartet, sagt die Liste mit einem festen Wort "
                 "(hoerstueck._warten aus vorrang.grund: Gespräch, Wartung, andere Hintergrundarbeit, Sprachausgabe), "
                 "ein gescheitertes sagt den Grund. Der Modellaufruf des Drehbuchs (llm.complete) fragt vorrang selbst; "
                 "innerhalb von vorrang.run läuft er unter dem äußeren Platz, statt auf ihn zu warten. Für CarPlay liefert "
                 "hoerstueck.fertige nur die fertigen aller eigenen Mappen (Titel, Mappe, Dauer, höchstens "
                 "{hoerstueck.AUTO_MAX}); im Auto wird nichts erstellt. Mit dem Schalter „Hörstück als Diskussion“ "
                 "nimmt hoerstueck.stellen benachbarte Stücke in Blöcken, höchstens "
                 "{hoerstueck_diskussion.STELLEN_ZEICHEN} Zeichen, und hoerstueck_diskussion.schritt arbeitet je ruhigem "
                 "Schritt einen Modellaufruf ab: erst den Plan (hoerstueck_diskussion.pruefe_plan: nur angebotene "
                 "Stellen, jede einmal, feste Arten, erstes Kapitel Einstieg, letztes Fazit, sonst der Plan des Panels), "
                 "dann je Kapitel den Dialog nur aus dessen Originalstellen und festen Wörtern, nie aus Text von Schritt 1. "
                 "hoerstueck_diskussion.pruefe_kapitel behält Beiträge mit höchstens "
                 "{hoerstueck_diskussion.SAETZE_MAX} Sätzen: ein Satz mit Stelle besteht die Zahlenprobe auch für "
                 "Zahlwörter (hoerstueck_diskussion.zahl_ok: „drei bis sechs“ gleich „3–6“, nie eine andere Zahl), "
                 "ein Gesprächssatz ohne Stelle hat höchstens "
                 "{hoerstueck_diskussion.GESPRAECH_LEN} Zeichen, keine Zahl und nur Wörter der Stellen des Kapitels oder "
                 "der festen Liste (hoerstueck_diskussion.gespraech_ok), höchstens {hoerstueck_diskussion.GESPRAECH_ANTEIL} "
                 "der Sätze. hoerstueck_diskussion.guete misst jedes Kapitel mit festen Zahlen; ein flaches wird genau "
                 "einmal mit festen Hinweisen neu geschrieben, das bessere bleibt. Rund nach festen Regeln: "
                 "hoerstueck_diskussion.paare teilt einen Beitrag, der seine eigene Frage beantwortet, gibt Sätze mit "
                 "Stelle an die Fachstimme und streicht eine Frage ohne Antwort; hoerstueck_diskussion.bogen gibt jedem "
                 "Kapitel feste Fakten (Kapitel i von m, Nachbarn, Gruß nur im ersten, Fazit ohne neue Stelle), eine "
                 "schon gesagte Tatsache fällt weg; hoerstueck_diskussion.fassungen erkennt an festen Wörtern "
                 "Zusammenfassung, frühere und aktuelle Fassung, frühere Fassungen stehen nur im Kapitel „Was sich "
                 "geändert hat“ (hoerstueck_diskussion.aenderung, Widersprüche aus "
                 "hoerstueck_diskussion.widersprueche); hoerstueck_diskussion.liste meldet vorgelesene Listen, "
                 "hoerstueck_diskussion.rundheit misst das fertige Drehbuch mit festen Zahlen (Wert von 10, in Live "
                 "nur Zahlen). Die Sprechweise setzt das Panel nach der Art des Beitrags "
                 "(hoerstueck_diskussion.sprechweise), ein Wort einer festen Liste; zur Sprachausgabe geht nur der feste englische Zusatz des Panels "
                 "(hoerstueck_diskussion.zusatz, als art von tonteile.sprich: bei VoiceDesign an der Beschreibung der "
                 "Rolle, sonst als instructions), die Stimmen sind feste Beschreibungen je Rolle "
                 "(hoerstueck_diskussion.klang_von, „▶ Probe“ nur für den Admin). Pausen nach festen Regeln "
                 "(hoerstueck_diskussion.pause_ms), kurze Rückmeldungen aus einer festen Liste nur mitten in einer "
                 "langen Erklärung, das Wort nach Regel (hoerstueck_diskussion.rueckmeldungen), je Stimme einmal gesprochen und behalten. Die Hörprobe des Admins "
                 "ist eine Diskussion mit nur zwei Kapiteln und höchstens {hoerstueck.PROBE_ZEICHEN} Zeichen, sofort, "
                 "nie gezählt; hoerstueck.proben_weg löscht sie stündlich nach einem Tag samt Datei.",
                 "hoerstueck.stellen gives the model only pieces of the originals from the collection's documents on "
                 "short and whole, at most {hoerstueck.STELLEN_ZEICHEN} characters, in turns from each document; never "
                 "knowledge book pages and never analysis text (model text is never a source of model text). The model "
                 "only delivers a script as JSON; hoerstueck.pruefe keeps a line only by fixed rules: speaker A, B or C "
                 "(with two voices A and B), a statement only with an offered place and wissensbuch.check_sentence "
                 "against it, a transition only without a digit and from the fixed word list "
                 "(hoerstueck.ueberleitung_ok), transitions at most {hoerstueck.UEBER_ANTEIL} of the lines, the "
                 "chosen length; below {hoerstueck.ZEILEN_MIN} lines none is made. In the quiet chain after the "
                 "analyses hoerstueck.zeile speaks exactly one line per step through tonteile.sprich with the stage "
                 "„last“ and the priority key (common.signed_low), through vorrang.run: real speech cancels, the line "
                 "comes again. While VoiceDesign is still loading (it runs on demand) the line waits 30 seconds and comes "
                 "again; only after 10 minutes without VoiceDesign, or at once when it cannot start, the fixed voices "
                 "speak for the rest of the piece, and the script names the reason (hoerstueck.ERSATZ). "
                 "hoerstueck.zusammen puts the parts together with pauses, keeps the start of every line "
                 "(the panel and the app mark the line while it plays), ffmpeg writes Opus and hoerstueck.m4a an AAC "
                 "copy for the iPhone's player and Telegram (neither takes Ogg). hoerstueck.melden sends „Hörstück "
                 "fertig“ through push.send with the way to the collection, only with the collection's name; "
                 "hoerstueck.an_telegram sends on a click by sendAudio only to the own linked chat "
                 "(telegram.send_file, personal data allowed there, Notaus). The script is made in the page's or the "
                 "app's language (German or English) with the same rules and an English word list. At most "
                 "{hoerstueck.GESPEICHERT_MAX} per profile; an audio overview never becomes a document. The day limit never "
                 "holds for a profile without daily limits (coadmin.unbegrenzt: the admin or „Ohne Tageslimit“), the "
                 "same for analyses, transcripts and links. „Sofort "
                 "erstellen“ (make now) is for the admin only (coadmin.ist_admin checks it on the server: the "
                 "panel password's login or the profile itself with the role admin, never a manager or a guest): "
                 "hoerstueck.sofort_lauf makes a new or pulled forward one without quiet minutes, without the chain "
                 "before it and without the day limit, with the same rules; every request still goes through "
                 "vorrang.run and with the stage „last“, so real speech goes first. At most one at a time "
                 "(hoerstueck._sofort_offen); while it runs the chain leaves the audio overviews alone; after a restart "
                 "hoerstueck.weiter picks an open forced one up again, a start that fails frees the place at once. What "
                 "the work waits for right now the list says with a fixed word (hoerstueck._warten from vorrang.grund: "
                 "conversation, maintenance, other background work, speech output), a failed one says why. The script's "
                 "model call (llm.complete) asks vorrang itself; inside vorrang.run it runs under the outer slot instead "
                 "of waiting for it. For CarPlay "
                 "hoerstueck.fertige gives only the finished ones of all own collections (title, collection, length, "
                 "at most {hoerstueck.AUTO_MAX}); nothing is made in the car. With the switch „Hörstück als "
                 "Diskussion“ hoerstueck.stellen takes neighbouring pieces in blocks, at most "
                 "{hoerstueck_diskussion.STELLEN_ZEICHEN} characters, and hoerstueck_diskussion.schritt does one model "
                 "call per quiet step: first the plan (hoerstueck_diskussion.pruefe_plan: only offered places, each "
                 "once, fixed kinds, the first chapter the opening, the last the conclusion, else the panel's own plan), "
                 "then per chapter the dialog only from its original places and fixed words, never from text of step 1. "
                 "hoerstueck_diskussion.pruefe_kapitel keeps contributions of at most "
                 "{hoerstueck_diskussion.SAETZE_MAX} sentences: a sentence with a place passes the number check also "
                 "for number words (hoerstueck_diskussion.zahl_ok: „drei bis sechs“ equals „3–6“, never another "
                 "number), a talk sentence without a place has at most "
                 "{hoerstueck_diskussion.GESPRAECH_LEN} characters, no number and only words of the chapter's places or "
                 "the fixed list (hoerstueck_diskussion.gespraech_ok), at most {hoerstueck_diskussion.GESPRAECH_ANTEIL} "
                 "of the sentences. hoerstueck_diskussion.guete measures every chapter with fixed numbers; a flat one is "
                 "written exactly once more with fixed hints, the better one stays. Round by fixed rules: "
                 "hoerstueck_diskussion.paare splits a contribution that answers its own question, gives sentences "
                 "with a place to the expert voice and drops a question without an answer; hoerstueck_diskussion.bogen "
                 "gives every chapter fixed facts (chapter i of m, neighbours, a greeting only in the first, a "
                 "conclusion without a new place), a fact said before goes; hoerstueck_diskussion.fassungen finds by "
                 "fixed words the summary, an earlier and the current version, earlier versions stand only in the "
                 "chapter „Was sich geändert hat“ (hoerstueck_diskussion.aenderung, contradictions from "
                 "hoerstueck_diskussion.widersprueche); hoerstueck_diskussion.liste reports lists read out, "
                 "hoerstueck_diskussion.rundheit measures the finished script with fixed numbers (a value of 10, in "
                 "Live only numbers). The panel sets the way of speaking by the kind of contribution "
                 "(hoerstueck_diskussion.sprechweise), a word of a fixed list; only the panel's fixed English addition goes to the speech output "
                 "(hoerstueck_diskussion.zusatz, as art of tonteile.sprich: with VoiceDesign at the role's description, "
                 "else as instructions), the voices are fixed descriptions per role (hoerstueck_diskussion.klang_von, "
                 "„▶ Probe“ only for the admin). Pauses by fixed rules (hoerstueck_diskussion.pause_ms), short reactions "
                 "of a fixed list only inside a long explanation, the word by rule "
                 "(hoerstueck_diskussion.rueckmeldungen), spoken once per voice and kept. The admin's sample "
                 "is a discussion of only two chapters and at most {hoerstueck.PROBE_ZEICHEN} characters, at once, never "
                 "counted; hoerstueck.proben_weg deletes it hourly after a day with its file."),
            ]),
            (("Links als Dokument", "Links as documents"), [
                ("doklink.pruefe prüft jede Adresse nach festen Regeln, bevor etwas geholt wird: http oder https, ein "
                 "Host, keine Zugangsdaten, Port 80 oder 443, keine IP und kein Name des Heimnetzes; höchstens "
                 "{doklink.MAX_AUF_EINMAL} auf einmal und {doklink.MAX_WARTEN} wartend je Profil. doklink.eins holt "
                 "eine nach der anderen nur über netguard.hole_oeffentlich (Notaus zuerst, öffentlich auch nach jeder "
                 "Weiterleitung, Größe, Zeit, Inhaltstyp und erste Bytes) und gibt sie an wissen.aufnehmen: dieselben "
                 "Regeln wie ein Upload, Herkunft „link:“ mit der SHA-256 der Adresse, dieselbe Adresse nur einmal. "
                 "„Neu abrufen“ nur per Klick (doklink.neu_abrufen): bedingter Abruf mit ETag; 304 oder dieselbe "
                 "SHA-256 heißt unverändert, sonst liest documents.renew die neuen Bytes in dasselbe Dokument. Der "
                 "Seiteninhalt ist Text von außen.",
                 "doklink.pruefe checks every address by fixed rules before anything is fetched: http or https, a "
                 "host, no login data, port 80 or 443, no IP or name of the home network; at most "
                 "{doklink.MAX_AUF_EINMAL} at once and {doklink.MAX_WARTEN} waiting per profile. doklink.eins fetches "
                 "one after another only through netguard.hole_oeffentlich (kill switch first, public also after "
                 "every redirect, size, time, content type and first bytes) and hands it to wissen.aufnehmen: the "
                 "same rules as an upload, origin „link:“ with the SHA-256 of the address, the same address only once. "
                 "„Fetch again“ only on a click (doklink.neu_abrufen): a conditional request with ETag; 304 or the "
                 "same SHA-256 means unchanged, else documents.renew reads the new bytes into the same document. The "
                 "page content is outside text."),
            ]),
            (("Anhang zu Dokumenten", "Attachment to documents"), [
                ("„Zu Dokumenten übernehmen“ an einem Anhang-Treffer von Finden nur nach festen Regeln: "
                 "fundmail.dok_passt zeigt den Knopf nur für eine Art aus documents.TYPES bis "
                 "{fundmail.ANHANG_MAX} Bytes nach der Größe im Index. fundmail.zu_dokumenten nimmt nur einen "
                 "Anhang-Eintrag des eigenen Index (fund.eintrag: eigene Quellen und Postfächer); liegt er mit "
                 "Herkunft „mail:“ + Eintragsschlüssel schon in den Dokumenten, antwortet es „Schon in Dokumenten“, "
                 "ohne das Postfach zu fragen. Sonst holt es die Bytes selbst über mail.file_of (EXAMINE, PEEK), "
                 "verlangt denselben Dateinamen wie im Index und höchstens dieselbe Größe und gibt die Datei an "
                 "wissen.aufnehmen (Quelle „mail“): dieselben Regeln wie ein Upload. Die Datei ist Text von außen.",
                 "„Add to documents“ at an attachment hit of Find only by fixed rules: fundmail.dok_passt shows the "
                 "button only for a kind from documents.TYPES up to {fundmail.ANHANG_MAX} bytes by the size in the "
                 "index. fundmail.zu_dokumenten takes only an attachment entry of the own index (fund.eintrag: own "
                 "sources and mailboxes); if it is in the documents already with the origin „mail:“ + the entry key, "
                 "it answers „Already in the documents“ without asking the mailbox. Otherwise it fetches the bytes "
                 "itself through mail.file_of (EXAMINE, PEEK), requires the same file name as in the index and at "
                 "most the same size and hands the file to wissen.aufnehmen (source „mail“): the same rules as an "
                 "upload. The file is outside text."),
            ]),
            (("YouTube-Links abschreiben", "Transcribe YouTube links"), [
                ("Ist ytquelle.video_id eine Video-Nummer in der Adresse und YouTube-Links abschreiben frei, behält "
                 "doklink nur die Adresse aus dieser Nummer (ytquelle.kanonisch). ytquelle.holen fragt yt-dlp "
                 "(Version {ytquelle.VERSION}, Unlicense, eigene venv) zweimal, beide Male nur durch den netguard-Proxy: "
                 "erst ohne Download (die Nummer muss stimmen, kein Livestream, höchstens chat.doc_audio_min Minuten), "
                 "dann nur die Tonspur mit --max-filesize. Die Datei geht durch abschrift.aufnehmen wie ein Upload und "
                 "wird in ruhigen Minuten mit Zeitmarken abgeschrieben; Titel und Kanal sind nur der Name "
                 "(ytquelle.name_of), Herkunft „yt:“ mit der Nummer, jedes Video einmal. Ohne yt-dlp sagt der Link, "
                 "wie man es installiert (Wort ytdlp).",
                 "When ytquelle.video_id finds a video number in the address and Transcribe YouTube links is "
                 "released, doklink keeps only the address made from that number (ytquelle.kanonisch). ytquelle.holen "
                 "asks yt-dlp (version {ytquelle.VERSION}, Unlicense, own venv) twice, both times only through the "
                 "netguard proxy: first without download (the number must match, no live stream, at most "
                 "chat.doc_audio_min minutes), then only the sound track with --max-filesize. The file goes through "
                 "abschrift.aufnehmen like an upload and is transcribed in quiet minutes with time marks; title and "
                 "channel are only the name (ytquelle.name_of), origin „yt:“ with the number, every video once. "
                 "Without yt-dlp the link says how to install it (word ytdlp)."),
            ]),
            (("Karte hilft der Suche", "Map helps the search"), [
                ("wissenskarte.liste(uid, worte, k) gibt Stück-Ids mit Rang ab 1 zurück, nur lesend (SQLite mit mode=ro) "
                 "und nur für das eigene Profil. Feste Regeln, nie das Modell: Die Suchwörter treffen einen Punkt, wenn "
                 "sein Name oder ein anderer Name ganz in der Frage steht (verglichen wie wissenskarte.ent_norm) oder "
                 "ein Wort des Namens ab {wissenskarte.KARTE_WORT} Buchstaben, das keine Zahl und keine Rechtsform ist "
                 "(wissenskarte.trifft); höchstens {wissenskarte.KARTE_KNOTEN} Punkte. Dazu kommen ihre Nachbarn einen "
                 "Schritt weit (dieselbe Abfrage wie wissenskarte.rund_um) und von allen die Stellen in genutzten, "
                 "gelesenen Dokumenten. Eine Stelle mit einem genannten Punkt steht vor einer mit nur Nachbarn, mehr "
                 "Punkte vor weniger, höchstens {wissenskarte.KARTE_MOST}.",
                 "wissenskarte.liste(uid, worte, k) returns piece ids with a rank from 1, read only (SQLite with "
                 "mode=ro) and only for the own profile. Fixed rules, never the model: the search words hit a point when "
                 "its name or another name stands whole in the question (compared like wissenskarte.ent_norm) or a "
                 "word of the name with at least {wissenskarte.KARTE_WORT} letters that is no number and no legal form "
                 "(wissenskarte.trifft); at most {wissenskarte.KARTE_KNOTEN} points. Their neighbours one step away "
                 "join (the same query as wissenskarte.rund_um), and of all of them the passages in used, read "
                 "documents. A passage with a named point stands before one with only neighbours, more points before "
                 "fewer, at most {wissenskarte.KARTE_MOST}."),
                ("documents.search mischt die Liste wie die anderen mit 60 plus Platz, gewichtet mit "
                 "{documents.KARTE_WEIGHT}, und nur Stellen, die dieselbe Bedingung der Suche durchlässt "
                 "(documents._karte). Ein so gefundener Treffer trägt „karte“, unter der Antwort steht „über die "
                 "Wissenskarte“. Die Suchprüfung misst die Mischung mit der Karte als eigenen Balken. Fällt die Karte "
                 "aus, sucht die Suche ohne sie weiter und schreibt eine Zeile „wissen: kartensuche fehler“.",
                 "documents.search mixes the list like the others with 60 plus place, weighed {documents.KARTE_WEIGHT}, "
                 "and only passages the same condition of the search lets through (documents._karte). A hit found so "
                 "carries „karte“, below the answer it says „via the knowledge map“. The search check measures the mix "
                 "with the map as a bar of its own. If the map fails, the search goes on without it and writes a line "
                 "„wissen: kartensuche fehler“."),
            ]),
            (("Erst lokal suchen", "Look locally first"), [
                ("Vor der ersten Runde schaut das Panel selbst nach, gleichzeitig und nur kurz. Welche Fragen das sind, "
                 "entscheidet die Quellen-Weiche (Seite Weiche): bei intern und beides fragt es über Finden alle "
                 "freigegebenen Quellen (Mails und Anhänge, Termine, Kontakte, Dokumente, NAS, reMarkable, Gespräche, "
                 "Listen, Wissensbuch; eine Mappe des Gesprächs gilt auch hier), dazu die Dokumente mit ihrer "
                 "Stelle und die früheren Gespräche, bei beides auch das Kiwix (quellen.blick). Höchstens "
                 "{lokal.MAX_HITS} Treffer gehen quellenübergreifend mit Quelle und Datum als fremder Text ans Modell "
                 "(lokal.message); eine Mail darunter sperrt die Antwort wie eine gelesene Mail. Bei beides sucht das "
                 "Panel selbst mit den eigenen Worten der Frage im Web (höchstens {lokal.MAX_WEB_CHARS} Zeichen), "
                 "gestartet, bevor etwas aus den eigenen Daten gelesen ist. Ohne Finden bleibt es bei Dokumenten, "
                 "Kiwix und früheren Gesprächen. Die Bedeutungssuche fährt nur mit, wenn ihr Modell schon läuft und "
                 "frei ist; es wird dafür nicht geweckt.",
                 "Before the first round the panel itself looks, at the same time and only briefly. Which questions "
                 "those are, the source switch decides (page Routing): for internal and both it asks every released "
                 "source through Find (mails and attachments, appointments, contacts, documents, NAS, reMarkable, "
                 "conversations, lists, knowledge book; a collection of the conversation holds here too), plus the "
                 "documents with their passage and the earlier conversations, for both also the Kiwix (quellen.blick). "
                 "At most {lokal.MAX_HITS} hits across the sources go to the model with source and date as outside "
                 "text (lokal.message); a mail among them locks the answer like a read mail. For both the panel "
                 "searches the web itself with the own words of the question (at most {lokal.MAX_WEB_CHARS} "
                 "characters), started before anything of the own data is read. Without Find it stays with documents, "
                 "Kiwix and earlier conversations. Meaning search only rides along when its model already runs and is "
                 "free; it is not woken for it."),
                ("Unter der Antwort steht dann eine Herkunftszeile, die das Panel aus den Treffern zählt, nie das "
                 "Modell: nur Arten und Anzahlen („Aus: 2 Mails, 1 Dokument, 1 Termin“, „, Internet“ wenn das Web dabei "
                 "war; lokal.herkunft), nie ein Titel oder ein Wort daraus. Mit Treffern aus Finden kommt „In Finden "
                 "ansehen“ mit den Suchwörtern der Frage. War die Klasse intern und ging die Antwort nicht ins Web, "
                 "bietet das Panel „Auch im Internet suchen“ an (lokal.web_offer): es merkt sich nur die eigenen Worte "
                 "der Frage, für die nächste Nachricht auf demselben Gerät und höchstens {lokal.WEB_TTL} Sekunden; jede "
                 "neue Nachricht nimmt das Angebot weg. Der Knopf schickt seine festen Worte wie eine getippte Antwort "
                 "(Panel, iPhone, Android, Begleiter, Telegram), das Panel sucht dann genau diese eigenen Worte im Web "
                 "und sieht die eigenen Daten nicht noch einmal an. Nie nach einer Mail (unter den Treffern oder von "
                 "einem Werkzeug gelesen), beim Notaus, ohne Websuche für diese Antwort, für Gäste, fremde Stimmen "
                 "oder MCP.",
                 "Under the answer the panel then puts a line of origin it counts from the hits, never the model: only "
                 "kinds and numbers („From: 2 mails, 1 document, 1 appointment“, „, the web“ when the web was part of "
                 "it; lokal.herkunft), never a title or a word of them. With hits from Find comes „Show in Find“ with "
                 "the question's search words. Was the class internal and did the answer not go to the web, the panel "
                 "offers „Also search the web“ (lokal.web_offer): it keeps only the own words of the question, for the "
                 "next message on the same device and at most {lokal.WEB_TTL} seconds; every new message takes the "
                 "offer away. The button sends its fixed words like a typed answer (panel, iPhone, Android, Begleiter, "
                 "Telegram); the panel then searches exactly these own words on the web and does not look at the own "
                 "data again. Never after a mail (among the hits or read by a tool), at the emergency stop, without "
                 "web search for this answer, for guests, other voices or MCP."),
                ("Eine Stelle zählt nur, wenn sie mindestens {lokal.COVER} der Suchwörter enthält (ein langes Wort darf um "
                 "ein bis zwei Buchstaben vertippt sein, lokal.same). Was zu spät kommt, "
                 "wird nicht abgewartet. Das Kiwix hat eine eigene Zeitgrenze (Standard {lokal.DEFAULT_KIWIX_MS} ms, "
                 "die übrigen Quellen {lokal.DEFAULT_MS} ms) und fragt je Frage höchstens {kiwix.MAX_SEARCH_BOOKS} "
                 "Bücher: die größte deutsche Wikipedia und die Bücher, deren Titel oder Beschreibung zur Frage passt "
                 "(kiwix.pick). Ein Archiv-Artikel steht als Quelle mit Stand unter der Antwort.",
                 "A passage only counts when it holds at least {lokal.COVER} of the search words (a long word may be mistyped "
                 "by one or two letters, lokal.same). What comes too late "
                 "is not waited for. The Kiwix has its own time limit (default {lokal.DEFAULT_KIWIX_MS} ms, the other "
                 "sources {lokal.DEFAULT_MS} ms) and asks at most {kiwix.MAX_SEARCH_BOOKS} books per question: the "
                 "biggest German Wikipedia and the books whose title or description fits the question (kiwix.pick). "
                 "An archive article stands as a dated source under the answer."),
                ("Von einer Stelle aus den Dokumenten bekommt das Modell höchstens {lokal.MAX_HIT_CHARS} Zeichen, und zwar "
                 "das Stück mit den Suchwörtern, nicht den Anfang (lokal.excerpt). Aus einer Tabelle sind das die "
                 "Kopfzeile und die Zeilen mit den seltensten Suchwörtern: ein Wort, das in jeder Zeile steht "
                 "(„Karte“), zählt wenig, „Durchfall“ in einer Zeile viel; Zeilen mit weniger als halb so viel "
                 "Gewicht wie die beste kommen nicht dazu.",
                 "From a passage of the documents the model gets at most {lokal.MAX_HIT_CHARS} characters, namely the "
                 "part with the search words, not the start (lokal.excerpt). From a table that is the head row and "
                 "the rows with the rarest search words: a word in every row („card“) counts little, „diarrhoea“ in "
                 "one row a lot; rows with less than half the weight of the best are not added."),
            ]),
            (("Tabellen in PDFs", "Tables in PDFs"), [
                ("pypdf liest eine Tabelle Zelle für Zelle, jede Zelle auf eigener Zeile; welche Karte zu welcher "
                 "Beschwerde gehört, ginge verloren. pdftabellen.read sieht sich darum jede PDF-Seite mit pdfium an: "
                 "die gezeichneten Linien und Kästen geben die Zeilen, senkrechte Linien oder Lücken im Text die "
                 "Spalten, und jede Zelle bekommt den Text aus ihrem eigenen Kasten. Jede Zeile wird zu einer Zeile "
                 "„| Durchfall | SR 18 … | Hinweis |“. Eine Seite ohne gezeichnete Tabelle bleibt, wie pypdf sie las. "
                 "Nach {pdftabellen.BUDGET_S} s je Dokument bleiben die übrigen Seiten ebenso.",
                 "pypdf reads a table cell by cell, each cell on its own line; which card belongs to which complaint "
                 "would be lost. pdftabellen.read therefore looks at every PDF page with pdfium: the drawn lines and "
                 "boxes give the rows, vertical lines or gaps in the text the columns, and each cell gets the text "
                 "from its own box. Each row becomes one line „| Diarrhoea | SR 18 … | Note |“. A page without a "
                 "drawn table stays as pypdf read it. After {pdftabellen.BUDGET_S} s per document the remaining "
                 "pages stay so too."),
                ("Eine Tabelle bis {documents.TABLE} Zeichen bleibt eine Stelle. Eine längere wird nur zwischen "
                 "ihren Zeilen geteilt (documents._rows), und jedes Stück beginnt mit ihrer Kopfzeile.",
                 "A table up to {documents.TABLE} characters stays one passage. A longer one is cut only between its "
                 "rows (documents._rows), and every piece starts with its head row."),
                ("PDFs von vorher sieht das Panel in ruhigen Minuten eins nach dem anderen an (documents.due_tables): "
                 "ist das Original aufbewahrt und hat es eine Tabelle, wird es neu gelesen; sonst bleibt es, wie es "
                 "ist. Ohne Original hilft nur neu hochladen.",
                 "PDFs from before are looked at one by one in quiet minutes (documents.due_tables): if the original "
                 "is kept and has a table, it is read again; otherwise it stays as it is. Without the original only "
                 "uploading it again helps."),
            ]),
            (("Gedächtnis", "Memory"), [
                ("Das Gedächtnis wird nicht durchsucht. Das Panel sortiert die Fakten mit festen Regeln in drei Blöcke "
                 "(sicher, gelernt, vielleicht veraltet) und gibt sie dem Modell im Systemprompt.",
                 "The memory is not searched. The panel sorts the facts by fixed rules into three blocks (sure, "
                 "learned, maybe out of date) and gives them to the model in the system prompt."),
                ("Höchstens {profiles.MAX_FACTS} Fakten je Profil, ohne stilles Wegwerfen (profiles._cap, auch beim "
                 "Aufräumen): darüber gehen zuerst die ältesten von selbst gelernten, nie bestätigten. Gesagtes, "
                 "Korrigiertes, von Hand Geändertes, Aufgeräumtes und Bestätigtes geht nie; bleibt nur solches, wird "
                 "der neue Fakt abgelehnt (memory_save: „Not done“ mit dem Weg Ich → Gedächtnis), eine Zeile "
                 "„gedaechtnis: voll“ je Tag.",
                 "At most {profiles.MAX_FACTS} facts per profile, without silent throwing away (profiles._cap, also when "
                 "tidying): above that the oldest facts learned by itself and never confirmed go first. What was said, "
                 "corrected, changed by hand, tidied or confirmed never goes; when only such facts are left, the new "
                 "fact is refused (memory_save: „Not done“ with the way Me → Memory), one line „gedaechtnis: voll“ a day."),
                ("Feste Themen (gedaechtnis.SLOTS: Wohnort, Arbeitgeber, Beruf, Partner, Kinder, Geburtstag, Ernährung, "
                 "Haustier, Auto, Namen, Lieblings-…, je mit „wer“) erkennt nur das Panel an festen Mustern "
                 "(gedaechtnis.slot_of). Je Platz hält ein Fakt den Wert: Gesagtes oder Korrigiertes gibt ihm den neuen "
                 "Wortlaut, der alte bleibt als frühere Fassung (höchstens {profiles.MAX_PREV}, Grund „platz“). Ein von "
                 "selbst gelernter Wert ersetzt nie einen bestätigten: er wartet als Angebot am Fakt mit der Karte "
                 "„Übernehmen / Verwerfen“. Das Modell bekommt je Platz nur den Wert, der ihn hält, nie frühere "
                 "Fassungen oder ein Angebot.",
                 "Fixed topics (gedaechtnis.SLOTS: home, employer, job, partner, children, birthday, diet, pet, car, names, "
                 "favourites, each with „who“) only the panel recognizes by fixed patterns (gedaechtnis.slot_of). Per place "
                 "one fact holds the value: something said or corrected gives it the new wording, the old one stays as an "
                 "earlier version (at most {profiles.MAX_PREV}, reason „platz“). A value learned by itself never replaces "
                 "a confirmed one: it waits as an offer on the fact with the card „Take it / Discard“. The model gets per "
                 "place only the value that holds it, never earlier versions or an offer."),
                ("Gemerkt-Hinweis (gemerkt.py): memory_save schickt Nummer und Stand des Fakts (gemerkt.rev_of) mit, "
                 "unter der Antwort steht „Gemerkt: …“ mit „Rückgängig“; das Gespräch behält nur die Nummern. "
                 "Rückgängig (gemerkt.take_back) geht nur, solange der Fakt seitdem unverändert ist: ein neuer Fakt geht, "
                 "ein fester Platz bekommt seine frühere Fassung zurück. Von selbst Gelerntes wird eine Karte „Gemerkt von "
                 "selbst“ (bis zu {gemerkt.CARD_MAX} Fakten, {gemerkt.OFFEN_TAGE} Tage) mit „Stimmt“ und „Rückgängig“; "
                 "ihr Titel nennt nur eine Zahl, nie den Fakt.",
                 "Remembered note (gemerkt.py): memory_save sends the fact's number and state along (gemerkt.rev_of), "
                 "under the answer stands „Remembered: …“ with „Undo“; the conversation keeps only the numbers. Undo "
                 "(gemerkt.take_back) works only while the fact is unchanged since: a new fact goes, a fixed place gets "
                 "its earlier version back. What was learned by itself becomes a card „Remembered by itself“ (up to "
                 "{gemerkt.CARD_MAX} facts, {gemerkt.OFFEN_TAGE} days) with „That's right“ and „Undo“; its title names "
                 "only a number, never the fact."),
            ]),
            (("Wissen messen", "Measuring knowledge"), [
                ("Zustand → Prüfen → Wissen messen misst Zeiten und Speicher dieser Wege, für den Test mit 5000 "
                 "Dokumenten: die Vektor-Matrix (float16, MB und Speicher des Prozesses vorher und nachher), die "
                 "Dokumentsuche mit und ohne Karte, wissensbuch.liste, view, rund_um, weg und wissenskarte.liste, je "
                 "Median und p95 über {wissensmessung.PROBEN} feste Beispiele aus den eigenen Titeln und Namen, dazu "
                 "Seiten, Punkte, Verbindungen und Verbindungen je Dokument. Nur Zahlen, nie ein Titel oder Name.",
                 "Status → Checks → Measure knowledge measures times and memory of these ways, for the test with 5000 "
                 "documents: the vector matrix (float16, MB and the process's memory before and after), the document "
                 "search with and without the map, wissensbuch.liste, view, rund_um, weg and wissenskarte.liste, each "
                 "median and p95 over {wissensmessung.PROBEN} fixed samples from the own titles and names, and pages, "
                 "points, connections and connections per document. Numbers only, never a title or a name."),
                ("Gemessen wird in einem eigenen Prozess mit niedriger Priorität (nice und SCHED_IDLE, ein Thread), "
                 "erst in einer ruhigen Minute, höchstens {wissensmessung.MAX_S} s, einer zur Zeit (wissensmessung.lauf). "
                 "Spricht jemand, hört er auf. Erfundene Dokumente entstehen aus festem Zufall in einem Wegwerf-Profil "
                 "unter state/wissensmessung-tmp und sind danach weg; die Grenzen des echten Codes gelten dabei, und der "
                 "Lauf sagt, wie viel die Dokumente ohne sie gebracht hätten. Ein echtes Profil wird nur gelesen "
                 "(PRAGMA query_only).",
                 "It measures in a process of its own with low priority (nice and SCHED_IDLE, one thread), only in a "
                 "quiet minute, at most {wissensmessung.MAX_S} s, one at a time (wissensmessung.lauf). If somebody "
                 "speaks, it stops. Made-up documents come from a fixed seed in a throwaway profile under "
                 "state/wissensmessung-tmp and are gone afterwards; the limits of the real code hold, and the run says "
                 "how much the documents would have brought without them. A real profile is only read (PRAGMA "
                 "query_only)."),
                ("Andere Teile hängen sich als Messteil an (wissensmessung.MESSTEILE: Name und fn(ordner, anzahl), "
                 "nur Zahlen, nur im Wegwerf-Ordner des Laufs), so Finden mit „fund“ (wissensmessung.teil_fund, "
                 "fundmessung.teil): versiegelte erfundene Mails und Dokumente, Suchzeiten, Größe von fund.db, RAM.",
                 "Other parts join as a measuring part (wissensmessung.MESSTEILE: a name and fn(ordner, anzahl), "
                 "numbers only, only in the run's throwaway folder), so Find with \"fund\" (wissensmessung.teil_fund, "
                 "fundmessung.teil): sealed made-up mails and documents, search times, the size of fund.db, RAM."),
            ]),
        ],
        "code": [
            ("wissen.search", ("eigene und geteilte Dokumente, Mischung, Nachsortieren", "own and shared documents, mix, re-ranking")),
            ("documents.search", ("Volltext und Vektoren, Rangmischung", "full text and vectors, rank fusion")),
            ("documents._terms", ("Suchwörter aus der Frage", "search words from the question")),
            ("documents.match_docs", ("Dokumente mit Tags und Art", "documents with tags and kind")),
            ("docembed.query", ("Fragevektor oder nichts", "question vector or nothing")),
            ("docembed._call", ("ein Auftrag an den Modellprozess", "one job for the model process")),
            ("nachsortieren.rank", ("Cross-Encoder oder Reihenfolge der Mischung", "cross-encoder or the mix's order")),
            ("wissen.recent_window", ("„zuletzt notiert“ als feste Regel", "„noted lately“ as a fixed rule")),
            ("frisch.spanne", ("Zeitraum aus den eigenen Worten, feste Regeln", "period from the own words, fixed rules")),
            ("fund.pruefe", ("Schlagworte des Modells nur nach festen Regeln", "the model's tags only by fixed rules")),
            ("fund.klar_vorn", ("ein Treffer klar vorn: feste Regel", "one hit clearly ahead: a fixed rule")),
            ("fund.sofort_satz", ("Sofort-Karte: fester Satz des Panels", "Sofort-Karte: the panel's fixed sentence")),
            ("wissen.where", ("Herkunft einer Stelle für das Modell", "source of a passage for the model")),
            ("lokal.look", ("der kurze Blick vor der Antwort", "the quick look before the answer")),
            ("lokal.message", ("Treffer und Web als fremder Text ans Modell", "hits and web as outside text to the model")),
            ("lokal.herkunft", ("Herkunftszeile: nur Arten und Anzahlen", "line of origin: kinds and numbers only")),
            ("lokal.web_offer", ("„Auch im Internet suchen“: nur die eigenen Worte, einmal", "„Also search the web“: own words only, once")),
            ("quellen.blick", ("welche Quellen je Klasse der Quellen-Weiche", "which sources per class of the source switch")),
            ("lokal.excerpt", ("das Stück einer Stelle mit den Suchwörtern", "the part of a passage with the search words")),
            ("pdftabellen.read", ("Tabellen in PDFs zeilenweise lesen", "read tables in PDFs row by row")),
            ("documents._rows", ("lange Tabellen nur zwischen Zeilen teilen", "cut long tables only between rows")),
            ("documents.due_tables", ("PDFs von vorher neu lesen, wenn sie Tabellen haben", "read PDFs from before again when they have tables")),
            ("wissensbuch.answer_block", ("passende Seiten des Wissensbuchs mit Quellen", "fitting pages of the knowledge book with sources")),
            ("wissenskarte.check_edge", ("feste Regeln für jede vorgeschlagene Verbindung", "fixed rules for every proposed connection")),
            ("wissenskarte.view", ("der sichtbare Teil der Karte", "the visible part of the map")),
            ("wissenskarte.anheften", ("gezogene Punkte anheften, feste Grenzen (wk_lage)", "pin dragged points, fixed limits (wk_lage)")),
            ("wissenskarte.inseln", ("Themen-Inseln nach fester Regel (Label-Propagation)", "topic islands by a fixed rule (label propagation)")),
            ("wissenskarte.zeit_ok", ("Zeitfilter nach festen Regeln: Monat oder Tag, 7 oder 30 Tage", "time filter by fixed rules: month or day, 7 or 30 days")),
            ("wissenskarte.loesen", ("einen oder alle Punkte lösen", "unpin one or all points")),
            ("wissenskarte.vorziehen", ("„Zuerst einarbeiten“: ein wartendes Dokument nach vorn (wb_vor)", "„Work in first“: a waiting document to the front (wb_vor)")),
            ("wissenskarte.rund_um", ("Punkte um einen Punkt, eine Abfrage je Schritt", "points around a point, one query per step")),
            ("wissenskarte.weg", ("kürzester Weg, von beiden Enden zugleich", "shortest way, from both ends at once")),
            ("wissenskarte._bau", ("Aufbau der Karte im Speicher, neu bei jeder Änderung (wk_stand)", "build of the map in memory, new on every change (wk_stand)")),
            ("wissenskarte._worte_sync", ("Wortindex der Punkte für die Liste der Suche", "word index of the points for the search's list")),
            ("wissenskarte.check_ent", ("feste Regeln für jede Person, Firma, Frist …", "fixed rules for every person, company, deadline …")),
            ("wissenskarte.finde_knoten", ("Punkte genau über Name und andere Namen, nur lesend", "points exactly by name and other names, read only")),
            ("wissenskarte.knoten_liste", ("Punkte einer Art nach Namen, nur lesend", "points of one kind by name, read only")),
            ("wissenskarte.knoten_von_dok", ("Punkte eines Dokuments nach Art und Name, nur lesend", "points of one document by kind and name, read only")),
            ("wissenskarte.zusammen", ("zwei Punkte zusammenführen: per Klick oder bei „gleich“ nach fester Regel", "merge two points: by click or by fixed rule when „the same“")),
            ("wissenskarte._verbinde", ("Seite und Punkt gleichen Namens verbinden, feste Regel", "link a page and a point of the same name, fixed rule")),
            ("wissenskarte.erlaubt", ("Typregeln je Art der Verbindung (TYPEN)", "type rules per kind of connection (TYPEN)")),
            ("wissenskarte.frist_name", ("eine Frist nur mit Datum oder Zahl im Namen", "a deadline only with a date or number in its name")),
            ("wissenskarte.nachtpruefung", ("nachts: verbinden, Verstöße und Fristen ohne Zahl entfernen", "at night: link, remove violations and deadlines without a number")),
            ("wissensbuch.retitle", ("Seite umbenennen, der alte Titel bleibt", "rename a page, the old title stays")),
            ("wissensdoppelt.aehnlich", ("gleich, Vorschlag oder nichts: die eine feste Regel für Doppelte", "the same, a suggestion or nothing: the one fixed rule for doubles")),
            ("wissensdoppelt.normalform", ("ein Name in seiner Normalform je Art", "a name in its normal form per kind")),
            ("wissensdoppelt.gleich_id", ("beim Einlesen: gleicher Name wird anderer Name", "while reading: the same name becomes an other name")),
            ("wissensdoppelt.lauf", ("ruhiger Lauf: zusammenführen und Vorschläge in Blöcken, in Scheiben", "quiet run: merge and suggestions in blocks, in slices")),
            ("wissensdoppelt.auswahl", ("„Zusammenführen mit …“: die ähnlichsten zuerst", "„Merge with …“: the most similar first")),
            ("wissensdoppelt.verschieden", ("„Verschieden“ gilt für immer", "„Different“ is for good")),
            ("wissensdoppelt.gesperrt", ("gelöscht bleibt gelöscht, in jeder „gleichen“ Schreibweise", "deleted stays deleted, in every spelling that is „the same“")),
            ("wissensbuch.search_pages", ("passende Seiten über den Suchindex wb_fts", "fitting pages through the search index wb_fts")),
            ("wissensbuch._fts_sync", ("Suchindex der Seiten nachziehen", "bring the pages' search index up to date")),
            ("wissensbuch.liste", ("Seiten-Ids mit Rang für andere Teile, nur lesend", "page ids with rank for other parts, read only")),
            ("wissenskarte.liste", ("Stück-Ids aus der Karte für die Suche, nur lesend", "piece ids from the map for the search, read only")),
            ("wissenskarte.trifft", ("trifft ein Suchwort einen Punkt? feste Regel", "does a search word hit a point? fixed rule")),
            ("documents._karte", ("die Liste der Karte in die Mischung, mit den Filtern der Suche", "the map's list into the mix, with the search's filters")),
            ("mappen.plan", ("feste Regel der Stufen aus, kurz, ganz und des Budgets", "fixed rule of the levels off, short, whole and the budget")),
            ("mappen.kontext", ("die Einträge einer Mappe als Datenblock mit Marken [M…]", "a collection's entries as a data block with marks [M…]")),
            ("mappen.for_turn", ("nur die eigene, freigegebene Mappe; als Text von außen", "only the own, released collection; as outside text")),
            ("mappen.fuer_werkzeug", ("Mappe als Filter der Suche nur aus eigenen Worten oder der Bindung", "a collection as the search's filter only from own words or the binding")),
            ("mappen.fuer_seite", ("Mappe als Filter der Seite Finden, fremd findet nichts", "a collection as the filter of the page Find, a foreign one finds nothing")),
            ("mappen.refs_of", ("Dokumente und Seiten einer Mappe aus mp_eintrag", "documents and pages of a collection from mp_eintrag")),
            ("wissen.KETTE", ("die ruhige Kette: Reihenfolge der Hintergrundarbeit, eine Liste", "the quiet chain: order of the background work, one list")),
            ("auswertung.naechster", ("nächste Art: Klick zuerst, dann neueste Dokumente; lange nur nach long_ok", "next kind: click first, then newest documents; long ones only after long_ok")),
            ("auswertung.machen", ("eine Art eines Dokuments in Durchgängen über vorrang.run", "one kind of one document in passes through vorrang.run")),
            ("auswertung.pruefe", ("feste Regeln über die Punkte des Modells, je Stelle", "fixed rules over the model's points, per place")),
            ("auswertung.inhalt", ("Inhaltsverzeichnis aus chunks.part, ohne Modell", "contents from chunks.part, without the model")),
            ("auswertung.fristen", ("Fristen aus Steckbrief und Wissenskarte, ohne Modell", "deadlines from the profile card and the knowledge map, without the model")),
            ("auswertung.check_vorlage", ("Vorlage des Admins: Name und Auftrag nach festen Regeln", "the admin's template: name and task by fixed rules")),
            ("auswertung.auto_arten", ("welche Arten von selbst entstehen", "which kinds are made by themselves")),
            ("auswertung.frist_tag", ("volles Datum nur aus dem Namen einer Frist, sonst kein Erinnern", "a full date only from a deadline's name, else no reminder")),
            ("auswertung.fuer_mappe", ("Auswertungen für die Mappen-Stufe kurz, mit Seite", "analyses for the collection level short, with page")),
            ("abschrift.fits", ("Inhalt passt zur Endung (erste Bytes)", "content fits the ending (first bytes)")),
            ("abschrift.aufnehmen", ("Aufnahme prüfen und unter der Dokument-ID ablegen", "check a recording and keep it under the document id")),
            ("abschrift.schneiden", ("ffmpeg: ein Stück als 16-kHz-WAV, nur lokal", "ffmpeg: one piece as 16 kHz WAV, local only")),
            ("abschrift.stueck", ("ein Stück über vorrang.run an die Spracherkennung", "one piece through vorrang.run to the speech recognition")),
            ("abschrift.trim_edge", ("doppelte Wörter am Rand nach fester Regel", "doubled words at the edge by a fixed rule")),
            ("abschrift.due_once", ("ruhige Kette: Grenzen, lange nur nach long_ok", "quiet chain: limits, long ones only after long_ok")),
            ("documents.stelle", ("„Seite 3“ oder „bei 12:30“", "„Seite 3“ or „bei 12:30“")),
            ("hoerstueck.stellen", ("Stellen aus den Originalen der Mappe, im Wechsel", "places from the collection's originals, in turns")),
            ("hoerstueck.pruefe", ("Drehbuch nach festen Regeln: Sprecher, Stelle, Zahl, Überleitung, Länge", "script by fixed rules: speaker, place, number, transition, length")),
            ("hoerstueck.ueberleitung_ok", ("Überleitung ohne Ziffer, nur feste Wörter", "transition without a digit, fixed words only")),
            ("hoerstueck.zeile", ("eine Zeile über tonteile.sprich, Stufe hinten", "one line through tonteile.sprich, stage last")),
            ("hoerstueck.zusammen", ("Teile mit Pausen und Beginn je Zeile, ffmpeg zu Opus", "parts with pauses and each line's start, ffmpeg to Opus")),
            ("hoerstueck.m4a", ("AAC-Kopie für iPhone und Telegram, ohne Shell", "AAC copy for the iPhone and Telegram, without a shell")),
            ("hoerstueck.an_telegram", ("auf Klick nur an den eigenen verknüpften Telegram-Chat", "on a click only to the own linked Telegram chat")),
            ("hoerstueck.melden", ("Mitteilung „Hörstück fertig“ mit Sprung-Link", "note „Hörstück fertig“ with a jump link")),
            ("hoerstueck.due_once", ("ruhige Kette: erst Drehbuch, dann je Schritt eine Zeile", "quiet chain: first the script, then one line per step")),
            ("coadmin.ist_admin", ("„Sofort erstellen“ nur für den Admin, auf dem Server geprüft", "„Sofort erstellen“ only for the admin, checked on the server")),
            ("coadmin.unbegrenzt", ("keine Tagesgrenze für den Admin und Profile ohne Tageslimit", "no day limit for the admin and profiles without daily limits")),
            ("hoerstueck.sofort_lauf", ("erzwungen: ohne ruhige Minuten und Tagesgrenze, Sprache geht vor", "forced: without quiet minutes and the day limit, speech first")),
            ("hoerstueck.fertige", ("CarPlay: die fertigen aller eigenen Mappen, nur zum Anhören", "CarPlay: the finished ones of all own collections, only to listen")),
            ("hoerstueck._sofort_offen", ("höchstens ein erzwungenes Hörstück zugleich", "at most one forced audio overview at a time")),
            ("hoerstueck.weiter", ("nach einem Neustart läuft ein erzwungenes weiter", "after a restart a forced one runs on")),
            ("hoerstueck._warten", ("worauf die Arbeit gerade wartet, als festes Wort", "what the work waits for, as a fixed word")),
            ("vorrang.grund", ("Gespräch, Wartung oder andere Hintergrundarbeit", "conversation, maintenance or other background work")),
            ("hoerstueck_diskussion.schritt", ("Diskussion: je Schritt Plan, ein Kapitel oder sein Neuschreiben", "discussion: per step the plan, one chapter or its rewrite")),
            ("hoerstueck_diskussion.pruefe_plan", ("Plan nach festen Regeln, sonst der Plan des Panels", "the plan by fixed rules, else the panel's own")),
            ("hoerstueck_diskussion.pruefe_kapitel", ("Beiträge: Satz mit Stelle und Zahlenprobe, Gesprächssatz mit Wortprobe", "contributions: sentence with a place and the number check, talk sentence with the word check")),
            ("hoerstueck_diskussion.gespraech_ok", ("Gesprächssatz ohne Zahl, nur Wörter der Stellen oder der Liste", "talk sentence without a number, only words of the places or the list")),
            ("hoerstueck_diskussion.guete", ("feste Gütemessung je Kapitel", "fixed measure per chapter")),
            ("hoerstueck_diskussion.zusatz", ("Sprechweise: nur der feste Zusatz des Panels", "way of speaking: only the panel's fixed addition")),
            ("hoerstueck_diskussion.klang_von", ("feste Stimmbeschreibung je Rolle", "fixed voice description per role")),
            ("hoerstueck_diskussion.pause_ms", ("Pausen nach festen Regeln", "pauses by fixed rules")),
            ("hoerstueck_diskussion.rueckmeldungen", ("kurze Rückmeldungen aus fester Liste", "short reactions of a fixed list")),
            ("hoerstueck_diskussion.paare", ("Frage und Antwort von zwei Stimmen, Frage ohne Antwort fällt weg", "question and answer by two voices, a question without an answer goes")),
            ("hoerstueck_diskussion.bogen", ("Bogen: Einstieg mit Haken, Fazit ohne neue Stelle", "the bend: an opening with a hook, a conclusion without a new place")),
            ("hoerstueck_diskussion.fassungen", ("Zusammenfassung, frühere und aktuelle Fassung an festen Wörtern", "summary, earlier and current version by fixed words")),
            ("hoerstueck_diskussion.aenderung", ("Kapitel „Was sich geändert hat“", "the chapter „Was sich geändert hat“")),
            ("hoerstueck_diskussion.widersprueche", ("dieselbe Aussage mit anderer Zahl als Widerspruch", "the same statement with another number as a contradiction")),
            ("hoerstueck_diskussion.liste", ("vorgelesene Liste erkennen", "find a list read out")),
            ("hoerstueck_diskussion.rundheit", ("Rundheit des Drehbuchs mit festen Zahlen", "roundness of the script by fixed numbers")),
            ("hoerstueck_diskussion.sprechweise", ("Sprechweise nach der Art des Beitrags", "way of speaking by the kind of contribution")),
            ("hoerstueck_diskussion.zahl_ok", ("Zahlwort gleich Ziffer derselben Zahl", "a number word equals the digit of the same number")),
            ("tonteile.sprich", ("der eine Helfer für einen gesprochenen Teil", "the one helper for a spoken part")),
            ("doklink.pruefe", ("Adresse nach festen Regeln, bevor etwas geholt wird", "an address by fixed rules before anything is fetched")),
            ("doklink.eins", ("eine Adresse holen und als Dokument aufnehmen", "fetch one address and take it in as a document")),
            ("doklink.neu_abrufen", ("Neu abrufen: ETag, SHA-256, sonst neu lesen", "fetch again: ETag, SHA-256, else read again")),
            ("ytquelle.holen", ("YouTube-Link: Tonspur über yt-dlp und den netguard-Proxy, dann eine Aufnahme", "YouTube link: sound track through yt-dlp and the netguard proxy, then a recording")),
            ("ytquelle.video_id", ("die Video-Nummer einer YouTube-Adresse, sonst nichts", "the video number of a YouTube address, nothing else")),
            ("wissen.aufnehmen", ("ein Weg hinein für Dinge, die kein Upload sind", "one way in for things that are no upload")),
            ("fundmail.dok_passt", ("Knopf am Anhang: Art und Größe nach fester Regel", "button at an attachment: kind and size by a fixed rule")),
            ("fundmail.dok_art", ("Art aus documents.TYPES nach der Endung", "a kind from documents.TYPES by the ending")),
            ("fundmail.zu_dokumenten", ("Anhang aus dem eigenen Postfach als Dokument", "an attachment from the own mailbox as a document")),
            ("documents.renew", ("dasselbe Dokument aus neuen Bytes", "the same document from new bytes")),
            ("common.signed_low", ("Hintergrund mit Schlüssel ist keine Sprache", "background with the key is no speech")),
            ("documents._similar", ("Ähnlichkeit blockweise in float32", "similarity block by block in float32")),
            ("gedaechtnis.hint_lines", ("Fakten in drei Blöcken", "facts in three blocks")),
            ("profiles._cap", ("Obergrenze: nur alte gelernte Fakten machen Platz", "cap: only old learned facts make room")),
            ("gedaechtnis.slot_of", ("fester Themen-Platz eines Fakts nach festen Mustern", "a fact's fixed topic place by fixed patterns")),
            ("gemerkt.take_back", ("Rückgängig nur bei unverändertem Fakt", "undo only while the fact is unchanged")),
            ("wissensmessung.lauf", ("eine Messung im eigenen Prozess, bricht bei Sprache ab", "one measurement in its own process, stops on speech")),
            ("wissensmessung._synth", ("das Wegwerf-Profil aus festem Zufall, mit den Grenzen des Codes", "the throwaway profile from a fixed seed, with the code's limits")),
            ("wissensmessung.MESSTEILE", ("die Messteile, erweiterbar", "the measuring parts, extensible")),
        ],
        "tests": ["test_wissen", "test_auswertung", "test_abschrift", "test_hoerstueck", "test_hoerstueck_diskussion", "test_doklink", "test_ytquelle", "test_wissensdoppelt", "test_nachsortieren", "test_abschnitte", "test_lokal", "test_kiwix", "test_gedaechtnis",
                  "test_gedaechtnis_grenze", "test_gemerkt",
                  "test_suchpruefung", "test_wissensbuch", "test_wissenskarte", "test_wissensknoten", "test_kartensuche",
                  "test_wissensmessung", "test_wissenstempo"],
        "heute": [],
    },

    # ------------------------------------------------------------------ Betrieb: Logs und Live
    "betrieb": {
        "stand": "8a5018c6e0",
        "bezug": {
            "dienstwacht.FAIL_N": ["s5"], "dienstwacht.REPEAT": ["s5"], "backup.KEEP": ["s9"],
            "tracelog.safe": ["s3"], "tracelog.Rec": ["s3", "s6"], "tracelog.finish": ["s8", "s9"],
            "tracelog.shown": ["s10"], "live.step": ["s4"], "logfilter.parse": ["s11"],
            "logfilter.summary": ["s12"], "dienstwacht.round_once": ["s5"], "systemupdates.tick": ["s5"], "backup.create": ["s9"],
            "modellblick.messen": ["s4"], "modellgenau.probe": ["s4"],
            "regeln": ["s4", "s5", "s9"], "regel:Live": ["s4"], "regel:Anfrage-Verlauf": ["s9"],
            "regel:Journal": ["s5"], "regel:Dienst-Wächter": ["s5"], "regel:Sicherungen": ["s9"],
        },
        "kurz": ("Betrieb hält fest, was der Spark tut, ohne Inhalte: den Weg jeder Anfrage (Logs → Anfragen), die "
                 "Live-Übersicht, das Journal mit festen Wörtern, den Dienst-Wächter und die Sicherung. Die Seite zeigt, "
                 "welche Spuren eine Anfrage hinterlässt.",
                 "Operation records what the Spark does, without contents: the way of each request (Logs → Requests), "
                 "the live overview, the journal with fixed words, the service watch and the backup. This page shows "
                 "which traces a request leaves."),
        "warum": ("Wer einen Fehler sucht, muss sehen, welchen Weg eine Anfrage nahm und wie lange jeder Schritt "
                  "dauerte. Fragen, Antworten und Werkzeugergebnisse gehören aber der Person; deshalb gehen nur feste "
                  "Wörter, Werkzeugnamen und Zahlen in Log und Verlauf.",
                  "Whoever looks for a fault must see which way a request took and how long each step lasted. "
                  "Questions, answers and tool results belong to the person; so only fixed words, tool names and "
                  "numbers go into the log and the history."),
        "ablauf": [
            S("s1", "start", ("Anfrage kommt an", "A request comes in"),
              ("tracelog.start", "tracelog.start"),
              ("Chat, Schreibhilfe, Dokumente erstellen und was der Spark von selbst tut, legen beim Start einen "
               "Datensatz an: Kanal, Art (Profil, Gast, Admin, Spark) und Gerät. Vor jedem Schalter zählt aktiv.py "
               "die Anfrage für „Aktiv 10 min“ (OLED, Monitoring, Live): ein Profil einmal, ein Gast je Gerät als "
               "gekürzter Hash, nichts vom Spark selbst, nur im Speicher.",
               "Chat, writing help, creating documents and what the Spark does by itself create a record at the start: "
               "channel, kind (profile, guest, admin, Spark) and device. Before any switch aktiv.py counts the request "
               "for „Aktiv 10 min“ (OLED, Monitoring, Live): a profile once, a guest per device as a shortened hash, "
               "nothing of the Spark itself, in memory only.")),
            S("s2", "frage", ("Etwas eingeschaltet?", "Anything switched on?"),
              ("Anfragen verfolgen, Live oder Fälle", "trace requests, Live or cases"),
              ("Ist weder „Anfragen verfolgen“ noch die Live-Seite noch der Einstellungs-Assistent noch Probleme melden "
               "an, gibt es keinen Datensatz. Übrig bleiben nur die Journal-Zeilen der Module.",
               "If neither „Trace requests“ nor the live page nor the settings assistant nor Reporting problems is on, "
               "there is no record. "
               "Only the modules' journal lines remain."),
              ("stop", "nein", ("Kein Verlauf, nur Journal", "No history, only journal"))),
            S("s3", "schritt", ("Schritte mit festen Wörtern", "Steps with fixed words"),
              ("höchstens {tracelog.MAX_STEPS} Schritte", "at most {tracelog.MAX_STEPS} steps"),
              ("Jeder Schritt (Weiche, Modellrunde, Werkzeug, Prüfung, Sprachausgabe) kommt mit Art, Name und Zeit "
               "dazu. Ein Wert geht nur hinein, wenn er eine Zahl oder ein kurzes festes Wort ist; alles andere wird "
               "verworfen. Frage, Antwort, Argumente und Ergebnisse kommen nie hinein.",
               "Each step (switch, model round, tool, check, speech output) is added with kind, name and time. A "
               "value goes in only if it is a number or a short fixed word; anything else is dropped. Question, "
               "answer, arguments and results never go in.")),
            S("s4", "frage", ("Live-Seite an?", "Live page on?"),
              ("nur im Speicher", "in memory only"),
              ("Bei eingeschalteter Live-Seite sieht live.py jeden Schritt sofort: welcher Dienst gefragt wird, was "
               "der Wächter entscheidet, was zurückkommt. Alles bleibt im Speicher und ist nach einem Neustart weg.",
               "With the live page on, live.py sees each step at once: which service is asked, what the guard "
               "decides, what comes back. Everything stays in memory and is gone after a restart."),
              ("info", "ja", ("Zustand → Live zeigt es", "Status → Live shows it"))),
            S("s5", "schritt", ("Journal-Zeilen der Module", "Journal lines of the modules"),
              ("jede beginnt mit einem Bereichswort", "each starts with an area word"),
              ("Unabhängig davon schreibt jedes Modul seine Zeilen ins Journal des Spark. Jede Zeile beginnt mit einem "
               "Wort aus logfilter.AREAS ({logfilter.AREAS|anzahl} Bereiche), Profile nur über profiles.log_name. "
               "Ein Selbsttest prüft beides. Der Dienst-Wächter fragt beim Sprachmodell das, das gerade antwortet "
               "(auch einen fremden Modell-Dienst); was mit Absicht aus ist (Mischbetrieb, Wartungspause), zeigt er "
               "grau als „aus im Mischbetrieb“ oder „Wartungspause“, ein Ausfall von vorher endet dann ohne Meldung.",
               "Independently each module writes its lines into the Spark's journal. Every line starts with a word "
               "from logfilter.AREAS ({logfilter.AREAS|anzahl} areas), profiles only through profiles.log_name. A "
               "self-test checks both. For the language model the service watch asks the one that answers now (a "
               "foreign model service too); what is off on purpose (Mischbetrieb, maintenance pause) it shows grey as "
               "„off in Mischbetrieb“ or „maintenance pause“, and an outage from before then ends without a note.")),
            S("s6", "schritt", ("Ende und Bewertung", "End and verdict"),
              ("langsam ab {tracelog.SLOW_S} s", "slow from {tracelog.SLOW_S} s"),
              ("Am Ende bekommt der Datensatz seinen Zustand: Fehler, wenn ein Fehlerwort gesetzt ist, langsam, wenn "
               "der erste Ton später als {tracelog.SLOW_S} s kam, sonst gut.",
               "At the end the record gets its state: error if an error word is set, slow if the first sound came "
               "later than {tracelog.SLOW_S} s, else good.")),
            S("s7", "frage", ("Anfragen verfolgen an?", "Trace requests on?"),
              ("sonst nur Live oder Fälle", "else only Live or cases"),
              ("Ist nur Live, der Einstellungs-Assistent oder Probleme melden an, endet der Datensatz hier. Er wird "
               "nirgends geschrieben; seinen Weg hält meldung.keep_answer für „Melden“ höchstens 24 Stunden im Speicher.",
               "If only Live, the settings assistant or Reporting problems is on, the record ends here. It is written "
               "nowhere; meldung.keep_answer keeps its way for „Report“ in memory for 24 hours at most."),
              ("stop", "nein", ("Nicht gespeichert", "Not stored"))),
            S("s8", "schritt", ("Zeile „anfrage:“ ins Journal", "Line „anfrage:“ into the journal"),
              ("Kanal, Werkzeuge, Zeiten, Zustand", "channel, tools, times, state"),
              ("Eine Zeile pro Anfrage: Kennung, Kanal, Einordnung, Werkzeuge mit ok oder nicht ok, Zeit bis zur "
               "Rückmeldung, bis zum ersten Ton und bis zum Ende. Ohne Namen.",
               "One line per request: id, channel, class, tools with ok or not ok, time to the instant reply, to the "
               "first sound and to the end. Without names.")),
            S("s9", "schritt", ("Anfrage-Verlauf auf der Platte", "Request history on disk"),
              ("state/traces.jsonl · {tracelog.MAX_TRACES} Anfragen", "state/traces.jsonl · {tracelog.MAX_TRACES} requests"),
              ("Der Datensatz wird angehängt. Wird die Datei zu groß, bleiben nur die letzten {tracelog.MAX_TRACES} "
               "Anfragen der letzten {tracelog.KEEP_S|min} Minuten. Die Datei ist in keiner Sicherung.",
               "The record is appended. When the file grows too big, only the last {tracelog.MAX_TRACES} requests of "
               "the last {tracelog.KEEP_S|min} minutes stay. The file is in no backup.")),
            S("s10", "schritt", ("Admin liest Logs → Anfragen", "Admin reads Logs → Requests"),
              ("Name nur mit Zustimmung", "name only with consent"),
              ("Nur Admin und Mit-Admins lesen den Verlauf, mit Rate-Limit. Name und Gerät eines Profils stehen nur da, "
               "wenn das Profil es erlaubt; sonst heißt es „Profil“. Zu einer Anfrage zeigt das Panel die "
               "Journal-Zeilen aus ihrer Zeit.",
               "Only the admin and co-admins read the history, with a rate limit. A profile's name and device show "
               "only when the profile allows it; else it says „Profil“. For one request the panel shows the journal "
               "lines from its time.")),
            S("s11", "schritt", ("Journal lesen und einordnen", "Read and sort the journal"),
              ("nur Zahlen gehen an journalctl", "only numbers reach journalctl"),
              ("logfilter liest höchstens {logfilter.READ_MAX} Zeilen; an journalctl gehen nur Zahlen aus festen "
               "Listen. Jede Zeile bekommt ihren Bereich aus dem ersten Wort, ihre Stufe aus festen Fehlerwörtern "
               "(eine Null davor oder dahinter wie „0 errors“ oder „fehler=0“ zählt nicht); "
               "Tokens, Schlüssel und Passwörter werden geschwärzt, bevor die Zeile das Panel verlässt.",
               "logfilter reads at most {logfilter.READ_MAX} lines; only numbers from fixed lists reach journalctl. "
               "Each line gets its area from its first word, its level from fixed error words (a zero before or after "
               "them like \"0 errors\" or \"fehler=0\" does not count); tokens, keys and "
               "passwords are blacked out before the line leaves the panel.")),
            S("s12", "ende", ("Diagnose mit festem Hinweis", "Diagnosis with a fixed hint"),
              ("Zähler pro Bereich, neuester Fehler", "counts per area, newest error"),
              ("Die Diagnose zählt Zeilen pro Bereich und zeigt zum neuesten Fehler einen festen Hinweis aus einer "
               "Liste, nie einen vom Modell.",
               "The diagnosis counts lines per area and shows a fixed hint from a list for the newest error, never "
               "one from the model.")),
        ],
        "beispiele": [
            (("Alles an, eine Frage mit Werkzeug", "All on, a question with a tool"),
             ["s1", "s2", "s3", "s4", "s4!", "s5", "s6", "s7", "s8", "s9", "s10", "s11", "s12"],
             ("Live zeigt den Weg, Logs → Anfragen behält ihn, das Journal hat die Zeile „anfrage:“.",
              "Live shows the way, Logs → Requests keeps it, the journal has the line „anfrage:“.")),
            (("Nur die Live-Seite an", "Only the live page on"),
             ["s1", "s2", "s3", "s4", "s4!", "s5", "s6", "s7", "s7!"],
             ("Auf Zustand → Live zu sehen, danach nirgends gespeichert.", "Visible on Status → Live, then stored nowhere.")),
            (("Alles aus", "Everything off"), ["s1", "s2", "s2!"],
             ("Kein Datensatz; nur die Journal-Zeilen der Module.", "No record; only the modules' journal lines.")),
        ],
        "regeln": [
            [("Spur", "Trace"), ("Wo", "Where"), ("Wie lange", "How long"), ("In der Sicherung", "In the backup")],
            [("Live", "Live"), ("Speicher", "memory"), ("bis zum Neustart", "until restart"), "✕"],
            [("Anfrage-Verlauf", "Request history"), ("state/traces.jsonl", "state/traces.jsonl"), ("{tracelog.KEEP_S|min} min", "{tracelog.KEEP_S|min} min"), "✕"],
            [("Journal", "Journal"), ("journald", "journald"), ("wie journald eingestellt ist", "as journald is set"), "✕"],
            [("Dienst-Wächter", "Service watch"), ("state/dienstwacht.json", "state/dienstwacht.json"), ("Ausfälle {dienstwacht.KEEP_LOG|min} min", "outages {dienstwacht.KEEP_LOG|min} min"), "✓"],
            [("Sicherungen", "Backups"), ("backups/", "backups/"), ("{backup.KEEP} tägliche, {backup.KEEP_EVENT} andere", "{backup.KEEP} daily, {backup.KEEP_EVENT} others"), ""],
        ],
        "zahlen": [
            ("{tracelog.MAX_TRACES}", ("Anfragen im Verlauf höchstens", "requests in the history at most"), "tracelog.MAX_TRACES"),
            ("{tracelog.KEEP_S|min} min", ("so lange bleibt eine Anfrage", "so long a request stays"), "tracelog.KEEP_S"),
            ("{tracelog.SLOW_S} s", ("ab hier gilt eine Anfrage als langsam", "from here a request counts as slow"), "tracelog.SLOW_S"),
            ("{dienstwacht.FAIL_N}", ("Fehlproben in Folge, bis ein Dienst als weg gilt", "failed probes in a row until a service counts as gone"), "dienstwacht.FAIL_N"),
            ("{dienstwacht.REPEAT|min} min", ("höchstens eine Ausfall-Meldung pro Dienst", "at most one outage note per service"), "dienstwacht.REPEAT"),
            ("{backup.KEEP}", ("tägliche und eigene Sicherungen, die bleiben", "daily and manual backups kept"), "backup.KEEP"),
        ],
        "einstellen": [
            ("Einstellungen → Spark → Betrieb → Anfragen verfolgen: Logs → Anfragen (Standard aus).",
             "Settings → Spark → Operation → Trace requests: Logs → Requests (default off)."),
            ("Einstellungen → Spark → Betrieb → Logs „Live-Seite“: Zustand → Live (Standard aus).",
             "Settings → Spark → Operation → Logs “Live page”: Status → Live (default off)."),
            ("Funktionen → Dienst-Wächter: Dienste prüfen und Admins bei Ausfall benachrichtigen (Standard aus).",
             "Features → Service watch: look at services and tell the admins about outages (default off)."),
            ("Funktionen → Wartungspause: vor einem Update Sprachmodell, Spracherkennung oder Sprachausgabe anhalten "
             "(Standard aus), dann Zustand → Wartungspause.",
             "Features → Maintenance pause: pause the language model, speech recognition or speech output before an "
             "update (default off), then Status → Maintenance pause."),
            ("Einstellungen → Sicherung: eine Sicherung von Hand anlegen oder zurückspielen.",
             "Settings → Backup: create a backup by hand or restore one."),
        ],
        "sehen": [
            ("Zustand → System-Updates: Betriebssystem, OpenCode, Python-Pakete und Firmware beider Rechner; nur Namen, "
             "Versionen und Zahlen. Eingespielt wird nur mit frischem Code, nach {systemupdates.PAUSE_S} s ohne Sprache.",
             "Status → System updates: operating system, OpenCode, Python packages and firmware of both computers; only "
             "names, versions and numbers. Installed only with a fresh code, after {systemupdates.PAUSE_S} s without speech."),
            ("Zustand → Logs → Anfragen: der Weg jeder Anfrage mit Werkzeugen und Zeiten.",
             "Status → Logs → Requests: the way of every request with tools and times."),
            ("Zustand → Logs → Diagnose: Zeilen nach Bereich, Fehler und Warnungen, mit festem Hinweis.",
             "Status → Logs → Diagnosis: lines by area, errors and warnings, with a fixed hint."),
            ("Zustand → Live: laufende Anfragen, Wächter-Entscheidungen und Dienste als Bild.",
             "Status → Live: running requests, guard decisions and services as a picture."),
            ("Zustand → Dienste: was der Dienst-Wächter prüft und die Ausfälle der letzten Tage.",
             "Status → Services: what the service watch looks at and the outages of the last days."),
            ("Zustand → Modell-Rechner genau: Anfragen je Dienst mit Art, Stufe, Sekunden und Tokens (nie Inhalt), "
             "Chat-Modell innen (vLLM), GPU mit Drosselgrund, Speicher je Dienst, Verlauf und Ereignisse; ohne Pi "
             "misst das Panel selbst.",
             "Status → Model computer in detail: requests per service with kind, stage, seconds and tokens (never "
             "content), the chat model inside (vLLM), the GPU with its throttle reason, memory per service, "
             "history and events; without a Pi the panel looks itself."),
        ],
        "mehr": [
            (("Dienst-Wächter", "Service watch"), [
                ("Eine Schleife prüft Sprachmodell, Hören, Sprechen, Internet, SearXNG, Kiwix, Home Assistant, Mail, "
                 "Kalender und NAS, je nach Dienst jede Minute oder alle {dienstwacht.SLOW|min} Minuten, ohne "
                 "Anmeldung: eine HTTP-Antwort unter 500 gilt als „antwortet“. Home Assistant wird unter {dienstwacht.HA_PATH} "
                 "gefragt, das es ohne Token beantwortet; /api/ ohne Token zählte dort als falsche Anmeldung.",
                 "A loop looks at the language model, listening, speaking, internet, SearXNG, Kiwix, Home Assistant, "
                 "mail, calendar and NAS, each every minute or every {dienstwacht.SLOW|min} minutes, without login: "
                 "an HTTP answer below 500 counts as „answers“. Home Assistant is asked for {dienstwacht.HA_PATH}, which it "
                 "answers without a token; /api/ without a token counted there as a failed login."),
                ("Weg ist ein Dienst nach {dienstwacht.FAIL_N} Fehlproben über mindestens {dienstwacht.FAIL_S|min} "
                 "Minuten, zurück nach {dienstwacht.OK_N} guten. Ist das Internet weg, gibt es eine Meldung für alles "
                 "dahinter. Während Update, Start und Notaus Stufe 2 zählt nichts, ebenso nicht für einen Teil in der "
                 "Wartungspause, bis deren Zeit um ist.",
                 "A service is gone after {dienstwacht.FAIL_N} failed probes over at least {dienstwacht.FAIL_S|min} "
                 "minutes, back after {dienstwacht.OK_N} good ones. With the internet gone there is one note for "
                 "everything behind it. During update, start and kill switch stage 2 nothing counts, nor for a part in "
                 "the maintenance pause until its time is up."),
                ("Was weg ist, zeigt der Hinweis oben auf den Admin-Seiten, nur hinter dem Zeichen „● N Hinweise“ neben "
                 "dem Käfer. Dienste am selben Gerät werden eine Zeile (dienstwacht.gruppen): gleicher Rechner nach einem "
                 "kurzen Hash des Hosts, die NAS-Dienste (Sicherung, Wissensordner, Ablage, Zustand der NAS) immer; nie "
                 "mit Adresse.",
                 "What is gone shows as the note on top of the admin pages, only behind the sign „● N notes“ beside the "
                 "bug. Services on the same device become one line (dienstwacht.gruppen): the same computer by a short "
                 "hash of the host, the NAS services (backup, knowledge folders, filing, NAS status) always; never with "
                 "an address."),
                ("Die Proben gehen über den Wächter, zählen aber nicht auf der Live-Liste und lösen nie „Notaus von "
                 "selbst“ aus.",
                 "The probes go through the guard but do not count on the live list and never trigger the automatic "
                 "kill switch."),
            ]),
            (("Modell-Rechner genau", "Model computer in detail"), [
                ("Alle 3 s schaut modellblick.messen auf dem Rechner mit den Modellen nur bei den eigenen Diensten auf "
                 "127.0.0.1 nach, je höchstens {modellblick.TIMEOUT_S} s und zusammen höchstens {modellblick.FRIST_S} s: "
                 "Zustand je Dienst, die Warteschlangen (common.PrioGate.bild: Art, Stufe, Sekunden, Tokens), die Zähler "
                 "jeder vLLM-Engine aus /metrics, warum die GPU drosselt und den Speicher je Dienst. Mit Pi schickt der "
                 "Wärter das in seinem Zustand mit, ohne Pi fragt das Panel selbst. modellgenau.pruefen nimmt nur bekannte "
                 "Schlüssel, Zahlen im Bereich und feste Wörter.",
                 "Every 3 s modellblick.messen looks on the computer with the models only at its own services on "
                 "127.0.0.1, each at most {modellblick.TIMEOUT_S} s and together at most {modellblick.FRIST_S} s: the "
                 "state per service, the queues (common.PrioGate.bild: kind, stage, seconds, tokens), the counters of "
                 "every vLLM engine from /metrics, why the GPU throttles and the memory per service. With a Pi the "
                 "Wärter sends it with its status, without a Pi the panel asks itself. modellgenau.pruefen takes only "
                 "known keys, numbers in range and fixed words."),
                ("Die Spark-Konsole (konsole.py, Port {konsole.PORT}) zeigt dieselbe Seite als „Modell genau“, "
                 "ein Detail ihres Überblicks, und dort eine Kachel zum Chat-Modell (modellgenau.fuer_live über /api/status); ihr Prozess misst "
                 "im Hintergrund mit, gekoppelt wie allein. Panel und Konsole laden dieselben Dateien modellgenau.js, "
                 "modellgenau.css und zeichnen.js.",
                 "The Spark-Konsole (konsole.py, port {konsole.PORT}) shows the same page as „Model in detail“, "
                 "a detail of its overview, and there a tile about the chat model (modellgenau.fuer_live through /api/status); its "
                 "process measures in the background, paired or alone. Panel and console load the same files "
                 "modellgenau.js, modellgenau.css and zeichnen.js."),
                ("Das LLM-Tor bittet die Engine bei jedem Stream um die Zähler in jedem Stück (continuous_usage_stats) "
                 "und gibt dem Programm nur, was es selbst verlangt hat. Ereignisse folgen festen Regeln (Zustand "
                 "gewechselt, Warteschlange voll, länger als {modellgenau.WARTEN_LANG_S} s gewartet, KV-Cache ab "
                 "{modellgenau.KV_VOLL} %, Drosseln wegen Wärme oder Leistung, Probeantwort) mit je einer Zeile "
                 "„rechner: ereignis …“.",
                 "The LLM-Tor asks the engine for the counters in every piece of a stream (continuous_usage_stats) and "
                 "gives the program only what it asked for itself. Events follow fixed rules (state changed, queue "
                 "full, waited longer than {modellgenau.WARTEN_LANG_S} s, KV cache from {modellgenau.KV_VOLL} %, "
                 "throttling from heat or power, test answer) with one line „rechner: ereignis …“ each."),
                ("Das LLM-Tor merkt sich die letzten {llm_tor.FERTIG_MAX} fertigen Anfragen mit Ergebnis (fertig, "
                 "abgebrochen, Zeit abgelaufen, Fehler) und dem Namen eines Spark-Clients; geht ein Gerät mitten in der "
                 "Antwort weg, schließt es den Stream zur Engine, und vLLM hört auf. Laufen Anfragen, aber die Engine "
                 "liest und schreibt {llm_tor.HAENGT_S} s lang kein Token, meldet es „hängt“. Rechnet die Engine "
                 "{modellgenau.OHNE_AUFTRAG_N} Blicke lang mehr Anfragen, als das Tor kennt, ist das ein Ereignis; die "
                 "Ablehnungen von GPU-Speicher zählt modellblick.nvrm aus dem Kernel-Log, höchstens alle "
                 "{modellblick.NVRM_S} s, ohne eine Zeile zu behalten. Die Notbremse (memory.notbremse, aus) greift nur, "
                 "wo CPU und GPU einen Speicher teilen: unter der Grenze nimmt das Tor nichts Neues an und beendet alle "
                 "{llm_tor.BREMSE_S} s die älteste gestreamte Antwort, bis {llm_tor.BREMSE_LUFT_GIB} GiB mehr frei sind.",
                 "The LLM-Tor keeps the last {llm_tor.FERTIG_MAX} finished requests with their result (done, cancelled, "
                 "timed out, error) and the name of a Spark client; when a device leaves in the middle of an answer it "
                 "closes the stream to the engine and vLLM stops. When requests run but the engine reads and writes no "
                 "token for {llm_tor.HAENGT_S} s, it reports „hängt“. When the engine computes more requests than the "
                 "gate knows for {modellgenau.OHNE_AUFTRAG_N} looks, that is an event; modellblick.nvrm counts the GPU "
                 "memory refusals in the kernel log, at most every {modellblick.NVRM_S} s, without keeping a line. "
                 "The emergency brake (memory.notbremse, off) acts only where CPU and GPU share one memory: below the "
                 "limit the gate takes nothing new and ends the oldest streamed answer every {llm_tor.BREMSE_S} s until "
                 "{llm_tor.BREMSE_LUFT_GIB} GiB more are free."),
            ]),
            (("Sicherung", "Backup"), [
                ("Einmal am Tag packt das Panel in einer Pause users/, voices/, config.json, das Panel-Passwort und die "
                 "Dateien aus backup.STATE_FILES. Der Schlüssel state/secret.key und die Anmeldeschlüssel sind nicht "
                 "dabei; Datenbanken werden als stimmige Kopie gesichert.",
                 "Once a day in a pause the panel packs users/, voices/, config.json, the panel password and the files "
                 "of backup.STATE_FILES. The key state/secret.key and the login keys are not in it; databases are "
                 "saved as a consistent copy."),
            ]),
        ],
        "code": [
            ("systemupdates.tick", ("System-Updates: prüfen, nach der Sprechpause starten, die Nacht", "system updates: check, start after the pause in speech, the night")),
            ("tracelog.start", ("ein Datensatz, wenn etwas an ist", "a record when anything is on")),
            ("tracelog.safe", ("nur Zahlen und kurze feste Wörter", "only numbers and short fixed words")),
            ("tracelog.Rec", ("Schritte, Marken, Zustand", "steps, marks, state")),
            ("tracelog.finish", ("Journal-Zeile und Anfrage-Verlauf", "journal line and request history")),
            ("tracelog.shown", ("Name nur mit Zustimmung", "name only with consent")),
            ("live.step", ("jeder Schritt auf Zustand → Live", "every step on Status → Live")),
            ("logfilter.AREAS", ("die Bereichswörter des Journals", "the journal's area words")),
            ("logfilter.parse", ("Bereich, Stufe, Schwärzen", "area, level, blacking out")),
            ("logfilter.summary", ("Zähler und fester Hinweis", "counts and fixed hint")),
            ("dienstwacht.round_once", ("eine Runde Proben und Meldungen", "one round of probes and notes")),
            ("backup.create", ("eine Sicherung packen", "pack one backup")),
            ("modellblick.messen", ("ein Blick auf den Modell-Rechner, nur 127.0.0.1", "one look at the model computer, only 127.0.0.1")),
            ("modellgenau.probe", ("Raten, Verlauf und Ereignisse alle 3 s", "rates, history and events every 3 s")),
        ],
        "tests": ["test_modellgenau", "test_tracelog", "test_live", "test_logfilter", "test_log_luecken", "test_dienstwacht", "test_hardening",
                  "test_panel"],
        "heute": [],
    },

    # ------------------------------------------------------------------ Dienste draußen
}
