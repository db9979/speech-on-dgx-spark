"""Zustand → Technik, Knoten-Seiten: the pages of speech recognition, speech output and pictures
(asr, tts, bild). Rules and placeholders as in technik_seiten.py; the engine and the order are in technik_knoten.py."""
from technik_seiten import S

SEITEN = {
    "asr": {
        "stand": "1d3d736c04",
        "bezug": {
            "parakeet.MAX_AUDIO_S": ["s7"], "common.NOTASR_PORT": ["s6"], "common.NOTASR_IDLE": ["s7"], "admin.test_asr": ["s1"],
            "admin._test_asr": ["s2", "s4"], "sprachweg.asr_form": ["s4"], "sprachweg.asr_url": ["s5"],
            "sprachweg.asr_kopf": ["s5"], "endpunkte.url": ["s5"], "endpunkte.kopf": ["s5"], "notbetrieb.hoert": ["s6"],
            "common.PrioGate": ["s7"], "common.audio_rate_ok": ["s7"], "asr_proxy.transcriptions": ["s7"],
            "parakeet.split": ["s7"], "satzende.start": ["s3"], "smartturn.predict": ["s3"],
        },
        "kurz": ("Die Spracherkennung macht aus einer Aufnahme Text. Das Panel nimmt die Aufnahme an, prüft sie und "
                 "schickt sie an den Endpunkt für Spracherkennung (Einstellungen → Endpunkte, OpenAI "
                 "/v1/audio/transcriptions). Fehlt der Endpunkt und ist der Notbetrieb an, hört Parakeet auf diesem "
                 "Rechner.",
                 "Speech recognition turns a recording into text. The panel takes the recording, checks it and sends it "
                 "to the speech recognition endpoint (Settings → Endpoints, OpenAI /v1/audio/transcriptions). If the "
                 "endpoint is missing and the emergency mode is on, Parakeet hears on this computer."),
        "warum": ("Eine Aufnahme kommt von draußen: von einem Browser, einer App, einem Lautsprecher. Sie könnte riesig "
                  "sein, nur Stille, ein Klick oder die eigene Stimme des Spark sein. Feste Regeln fangen das ab, bevor "
                  "ein Text als Frage zählt; die Aufnahme geht nur an eine Adresse im Heimnetz.",
                  "A recording comes from outside: a browser, an app, a speaker. It could be huge, only silence, a click "
                  "or the Spark's own voice. Fixed rules catch that before a text counts as a question; the recording "
                  "goes only to an address in the home network."),
        "ablauf": [
            S("s1", "start", ("Aufnahme kommt an", "A recording arrives"),
              ("POST /api/test/asr", "POST /api/test/asr"),
              ("Der Browser schickt die Aufnahme ans Panel. Jeder Anrufer darf nur so oft pro Minute (Profil "
               "{guard.RATE.asr.1}), Gäste teilen sich {guard.BUSY.asr} Plätze gleichzeitig.",
               "The browser sends the recording to the panel. Each caller may only so often per minute (profile "
               "{guard.RATE.asr.1}), guests share {guard.BUSY.asr} places at once.")),
            S("s2", "schritt", ("Höchstens {admin.MAX_AUDIO|mb}", "At most {admin.MAX_AUDIO|mb}"),
              ("Weckwort nur für Profile", "wake word for profiles only"),
              ("read_audio liest die Aufnahme in Stücken und bricht bei {admin.MAX_AUDIO|mb} ab. Ein Weckwort darf "
               "nur ein angemeldetes Profil mitschicken. Mit „Namen fürs Hören“ legt hoerwoerter.prompt die Namen der "
               "Profile, Kontakte, Räume und Geräte bei (höchstens {hoerwoerter.MAX_WORDS}, geteilte Lautsprecher nur "
               "Profilnamen); spielt das Profil den Dungeon-Master im Auto, stehen die Namen der Runde vorne.",
               "read_audio reads the recording in pieces and stops at {admin.MAX_AUDIO|mb}. Only a signed-in profile "
               "may send a wake word. With „Names for listening“ hoerwoerter.prompt adds the names of the profiles, "
               "contacts, rooms and devices (at most {hoerwoerter.MAX_WORDS}, shared speakers only profile names); "
               "while the profile plays the Dungeon Master in the car, the round's names come first."),
              ("stop", ("größer", "larger"), ("Abgelehnt (413)", "Refused (413)"))),
            S("s3", "schritt", ("Nebenbei auf dem Prozessor", "Alongside on the CPU"),
              ("Stimme, Stille, Satzende", "voice, silence, turn end"),
              ("Während der Endpunkt erkennt, laufen auf diesem Rechner schon die Sprechererkennung (wenn an und ein "
               "Profil fragt), die Prüfung auf eine fremde Stimme und die Messung, wie viel der Aufnahme wirklich "
               "Stimme ist. Bei einer Sprechpause mit „Satzende am Tonfall“ hört satzende.start nebenbei Smart Turn "
               "im Panel (smartturn.predict, ein kleines Modell auf dem Prozessor).",
               "While the endpoint recognizes, this computer already runs speaker identification (when on and a "
               "profile asks), the check for an unknown voice and the measure of how much of the recording is really "
               "voice. At a speaking pause with „Turn end by tone“ satzende.start also asks Smart Turn inside the "
               "panel (smartturn.predict, a small model on the CPU).")),
            S("s4", "schritt", ("Anfrage bauen", "Build the request"),
              ("nur OpenAI-Felder", "OpenAI fields only"),
              ("sprachweg.asr_form setzt Modell, Sprache als ISO-Kürzel, Format und die Kontextwörter als prompt; "
               "nichts anderes geht mit.",
               "sprachweg.asr_form sets model, language as an ISO code, format and the context words as prompt; "
               "nothing else goes along.")),
            S("s5", "frage", ("Endpunkt da und erlaubt?", "Endpoint there and allowed?"),
              ("Einstellungen → Endpunkte, Wächter Heimnetz", "Settings → Endpoints, guard home"),
              ("sprachweg.asr_url holt die Adresse über endpunkte.url: nur eine eingetragene Adresse im Heimnetz, die "
               "netguard bei jeder Nutzung erlaubt; ist der Hauptendpunkt weg, der Ersatz. endpunkte.kopf legt den "
               "Schlüssel bei; die Stufe des Profils (stufe.asr_level) geht nur an den eigenen Notbetrieb, nie ins Netz.",
               "sprachweg.asr_url takes the address through endpunkte.url: only a set address in the home network that "
               "netguard allows at every use; when the main endpoint is gone, the stand-in. endpunkte.kopf adds the "
               "key; the profile's stage (stufe.asr_level) goes only to the own emergency mode, never into the "
               "network."),
              ("stop", "nein", ("Nicht erreichbar (503)", "Not reachable (503)"))),
            S("s6", "frage", ("Notbetrieb?", "Emergency mode?"),
              ("Endpunkt weg und Schalter an", "endpoint gone and switch on"),
              ("notbetrieb.hoert ist wahr, wenn „Notbetrieb mit Parakeet“ an ist und der Endpunkt fehlt oder seit "
               "einer Weile nicht antwortet. Dann geht die Aufnahme an 127.0.0.1:{common.NOTASR_PORT} auf diesem "
               "Rechner.",
               "notbetrieb.hoert is true when „Emergency mode with Parakeet“ is on and the endpoint is missing or has "
               "not answered for a while. Then the recording goes to 127.0.0.1:{common.NOTASR_PORT} on this computer."),
              ("info", "ja", ("Parakeet hört auf diesem Rechner", "Parakeet hears on this computer"))),
            S("s7", "schritt", ("Erkennen", "Recognize"),
              ("am Endpunkt oder mit Parakeet", "at the endpoint or with Parakeet"),
              ("Der Endpunkt gibt den Text zurück. Im Notbetrieb nimmt asr_proxy.transcriptions nur Anfragen dieses "
               "Rechners an, prüft die Abtastrate (common.audio_rate_ok), lässt nach Stufe warten (common.PrioGate) und "
               "erkennt mit Parakeet in Stücken (parakeet.split), höchstens {parakeet.MAX_AUDIO_S|min} Minuten Ton; "
               "nach {common.NOTASR_IDLE|min} Minuten ohne Aufnahme gibt Parakeet den Speicher zurück.",
               "The endpoint returns the text. In emergency mode asr_proxy.transcriptions takes only requests of this "
               "computer, checks the sample rate (common.audio_rate_ok), lets them wait by stage (common.PrioGate) and "
               "recognizes with Parakeet in pieces (parakeet.split), at most {parakeet.MAX_AUDIO_S|min} minutes of "
               "audio; after {common.NOTASR_IDLE|min} minutes without a recording Parakeet gives its memory back.")),
            S("s8", "frage", ("Stille, Füllwort oder Echo?", "Silence, filler or echo?"),
              ("feste Regeln, kein Modell", "fixed rules, no model"),
              ("stille.check verwirft Text aus fast stummen Aufnahmen, ein einzelnes „Ja“ mit zu wenig Stimme und die "
               "zurückgelesene Namensliste (ab {stille.ECHO_ITEMS} Namen). Für Profile prüft echo.check, ob der Text "
               "die eigene Stimme des Spark von einem anderen Gerät ist.",
               "stille.check drops text from almost silent recordings, a lone „Yes“ with too little voice and the "
               "name list read back (from {stille.ECHO_ITEMS} names). For profiles echo.check looks whether the text "
               "is the Spark's own voice from another device."),
              ("stop", "ja", ("Leerer Text, nicht als Frage", "Empty text, no question"))),
            S("s9", "frage", ("Stimme erkannt?", "Voice recognized?"),
              ("Ähnlichkeit ab {speakers.STRICTNESS.normal}", "similarity from {speakers.STRICTNESS.normal}"),
              ("speakers.identify vergleicht die Aufnahme mit jedem eingelernten Stimmabdruck; nur ein klarer Treffer "
               "zählt. Live zeigt nur „Stimme erkannt“, nie wessen.",
               "speakers.identify compares the recording with every taught voiceprint; only a clear match counts. "
               "Live shows only „voice recognized“, never whose."),
              ("info", "ja", ("Name und ein Token des Profils gehen mit", "The profile's name and a token go along"))),
            S("s10", "ende", ("Text zurück", "Text back"),
              ("Gäste sehen bei Fehlern nur einen Code", "guests see only a code on errors"),
              ("Der Text geht an das Gerät, das daraus die Frage an den Chat macht. Bei einem Fehler bekommt ein Gast "
               "nur einen festen Code, nie den Text des Endpunkts.",
               "The text goes to the device, which turns it into the question to the chat. On an error a guest gets "
               "only a fixed code, never the endpoint's text.")),
        ],
        "beispiele": [
            (("Frage im Browser, Profil", "Question in the browser, profile"),
             ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s9!", "s10"],
             ("Text mit erkannter Stimme zurück.", "Text back with the recognized voice.")),
            (("Klick nach der Antwort", "Click after the answer"),
             ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s8!"],
             ("Verworfen: zu wenig Stimme, keine Frage.", "Dropped: too little voice, no question.")),
            (("Endpunkt weg, Notbetrieb an", "Endpoint gone, emergency mode on"),
             ["s1", "s2", "s3", "s4", "s5", "s6", "s6!", "s7", "s8", "s9", "s10"],
             ("Parakeet hört, der Text kommt trotzdem.", "Parakeet hears, the text still comes.")),
        ],
        "zahlen": [
            ("{admin.MAX_AUDIO|mb}", ("größte Aufnahme am Panel", "largest recording at the panel"), "admin.MAX_AUDIO"),
            ("{guard.RATE.asr.1}", ("Aufnahmen pro Minute und Profil", "recordings per minute and profile"), "guard.RATE"),
            ("{guard.BUSY.asr}", ("Gäste gleichzeitig", "guests at once"), "guard.BUSY"),
            ("{speakers.STRICTNESS.normal}", ("Schwelle der Sprechererkennung bei normaler Strenge",
                                              "speaker identification threshold at normal strictness"), "speakers.STRICTNESS"),
            ("{parakeet.MAX_AUDIO_S|min}", ("Minuten Ton liest Parakeet höchstens", "minutes of audio Parakeet reads at most"),
             "parakeet.MAX_AUDIO_S"),
            ("{common.NOTASR_PORT}", ("Port von Parakeet im Notbetrieb, nur 127.0.0.1", "port of Parakeet in emergency mode, only 127.0.0.1"),
             "common.NOTASR_PORT"),
            ("{common.NOTASR_IDLE|min}", ("Minuten ohne Aufnahme, dann entlädt Parakeet",
                                          "minutes without a recording, then Parakeet unloads"), "common.NOTASR_IDLE"),
        ],
        "einstellen": [
            ("Einstellungen → Endpunkte: Spracherkennung (Adresse im Heimnetz, Schlüssel, Modell, Ersatz).",
             "Settings → Endpoints: speech recognition (address in the home network, key, model, stand-in)."),
            ("Einstellungen → Spracherkennung: Sprache und Kontextwörter; Funktionen → Notbetrieb mit Parakeet.",
             "Settings → Speech recognition: language and context words; Features → Emergency mode with Parakeet."),
            ("Funktionen → Sprechererkennung: Profile an der Stimme erkennen und wie streng (Standard aus).",
             "Features → Speaker recognition: recognize profiles by their voice and how strictly (default off)."),
        ],
        "sehen": [
            ("Zustand → Verbrauch: gehörte Sekunden je Tag, Aufgabe und Profil.",
             "Status → Usage: seconds heard per day, task and profile."),
            ("Einstellungen → Endpunkte: ob der Endpunkt antwortet und wie schnell.",
             "Settings → Endpoints: whether the endpoint answers and how fast."),
        ],
        "code": [
            ("admin.test_asr", ("Ratenlimit und Plätze für Gäste", "rate limit and places for guests")),
            ("admin._test_asr", ("der Weg im Panel: lesen, nebenbei prüfen, weiterreichen", "the way in the panel: read, check alongside, pass on")),
            ("sprachweg.asr_form", ("nur OpenAI-Felder", "OpenAI fields only")),
            ("sprachweg.asr_url", ("Adresse der Spracherkennung", "address of speech recognition")),
            ("sprachweg.asr_kopf", ("Schlüssel, Stufe nur lokal", "key, stage only locally")),
            ("endpunkte.url", ("eingetragen, Heimnetz, Wächter, Ersatz", "set, home network, guard, stand-in")),
            ("endpunkte.kopf", ("Schlüssel und Stufe nur für den eigenen Notbetrieb", "key and stage only for the own emergency mode")),
            ("notbetrieb.hoert", ("Hört Parakeet jetzt?", "Does Parakeet hear now?")),
            ("asr_proxy.transcriptions", ("Parakeet im Notbetrieb", "Parakeet in emergency mode")),
            ("common.audio_rate_ok", ("Abtastrate aus dem Dateikopf", "sample rate from the file header")),
            ("common.PrioGate", ("Warten nach Vorrang", "waiting by priority")),
            ("parakeet.split", ("Stücke an leisen Stellen", "pieces at quiet spots")),
            ("satzende.start", ("Pause messen, nur Zahlen", "measure a pause, numbers only")),
            ("smartturn.predict", ("Smart Turn im Panel", "Smart Turn in the panel")),
            ("stille.check", ("Stille und Füllwörter", "silence and fillers")),
            ("echo.check", ("die eigene Stimme des Spark", "the Spark's own voice")),
            ("speakers.identify", ("wessen Stimme, nur bei klarem Treffer", "whose voice, only on a clear match")),
        ],
        "tests": ["test_units", "test_stufe", "test_stille", "test_echo", "test_stimmabdruck", "test_notbetrieb"],
        "heute": [("vb_asr_calls", ("Aufnahmen", "recordings")), ("vb_asr_amount", ("Sekunden gehört", "seconds heard"))],
    },

    # ------------------------------------------------------------------ Sprachausgabe
    "tts": {
        "stand": "1a4ad864d9",
        "bezug": {
            "textnorm.NUMBER_MODES": ["s4"], "textnorm.speech_markdown": ["s3"], "textnorm.hide_secrets": ["s3"],
            "textnorm.clean_text": ["s3"], "textnorm.guess_language": ["s4"], "textnorm.speak_numbers": ["s4"],
            "sprachweg.text": ["s3", "s4"], "sprachweg.tts_body": ["s5"], "sprachweg.tts_url": ["s6"],
            "sprachweg.events": ["s8"], "endpunkte.stimme_fuer": ["s5"], "endpunkte.url": ["s6"], "endpunkte.kopf": ["s6"],
            "notbetrieb.spricht": ["s7"], "common.NOTTTS_PORT": ["s7"], "common.NOTTTS_IDLE": ["s7"],
            "tonteile.sprich": ["s1"], "sprachweg.PCM_RATE": ["s8"],
        },
        "kurz": ("Die Sprachausgabe macht aus Text Ton. Das Panel bereitet jeden Satz selbst vor (Markdown weg, "
                 "Geheimnisse verdeckt, Aussprache, Zahlen als Wörter), wählt eine Stimme, die der Endpunkt anbietet, "
                 "und schickt ihn an den Endpunkt für Sprachausgabe (Einstellungen → Endpunkte, OpenAI "
                 "/v1/audio/speech). Der Ton kommt gestreamt zurück. Fehlt der Endpunkt, spricht die Pi-Stimme.",
                 "Speech output turns text into sound. The panel prepares every sentence itself (Markdown off, secrets "
                 "hidden, pronunciation, numbers as words), picks a voice the endpoint offers and sends it to the speech "
                 "output endpoint (Settings → Endpoints, OpenAI /v1/audio/speech). The sound comes back streamed. If "
                 "the endpoint is missing, the Pi voice speaks."),
        "warum": ("Ein Lautsprecher im Raum sagt alles laut, was er bekommt. Passwörter und Codes dürfen dort nie "
                  "gesprochen werden, und Zeichen wie Sternchen, Links oder Emojis klingen falsch. Ein Endpunkt im "
                  "Heimnetz prüft nichts davon, deshalb laufen feste Regeln im Panel auf jedem Satz, egal woher er kommt.",
                  "A speaker in the room says out loud whatever it gets. Passwords and codes must never be spoken there, "
                  "and signs like asterisks, links or emojis sound wrong. An endpoint in the home network checks none "
                  "of it, so fixed rules run in the panel on every sentence, wherever it comes from."),
        "ablauf": [
            S("s1", "start", ("Satz zum Sprechen", "A sentence to speak"),
              ("Chat, Lautsprecher, Telegram, Hörstück", "chat, speaker, Telegram, audio overview"),
              ("Jeder Satz einer Antwort, eine Erinnerung oder ein Teil, den das Panel selbst sprechen lässt "
               "(tonteile.sprich: Vorlesen im Dungeon, Zeilen eines Hörstücks), geht denselben einen Weg.",
               "Every sentence of an answer, a reminder or a part the panel has spoken itself (tonteile.sprich: "
               "reading aloud in the Dungeon, lines of an audio overview) goes the same one way.")),
            S("s2", "frage", ("Etwas zu sagen?", "Anything to say?"),
              ("nicht nur Zeichen oder ein Link", "not only signs or a link"),
              ("Ein Stück aus „---“, einem Emoji oder einem Link geht gar nicht erst hinaus.",
               "A piece of „---“, an emoji or a link does not go out at all."),
              ("stop", "nein", ("Übersprungen", "Skipped"))),
            S("s3", "schritt", ("Markdown weg, Geheimnisse verdeckt", "Markdown off, secrets hidden"),
              ("immer, im Panel", "always, in the panel"),
              ("sprachweg.text nimmt Markdown-Zeichen heraus (textnorm.speech_markdown), verdeckt Passwörter und Codes "
               "(textnorm.hide_secrets) und räumt den Text auf (textnorm.clean_text).",
               "sprachweg.text takes Markdown signs out (textnorm.speech_markdown), hides passwords and codes "
               "(textnorm.hide_secrets) and tidies the text (textnorm.clean_text).")),
            S("s4", "schritt", ("Aussprache und Zahlen", "Pronunciation and numbers"),
              ("Liste des Admins, Zahlen als Wörter", "the admin's list, numbers as words"),
              ("Die Aussprache-Liste gilt zuerst, dann werden Abkürzungen und Zahlen in der erkannten Sprache "
               "(textnorm.guess_language) ausgeschrieben (textnorm.speak_numbers, Arten {textnorm.NUMBER_MODES|anzahl}).",
               "The pronunciation list applies first, then abbreviations and numbers are written out in the "
               "recognized language (textnorm.guess_language, textnorm.speak_numbers, {textnorm.NUMBER_MODES|anzahl} "
               "modes).")),
            S("s5", "schritt", ("Anfrage bauen", "Build the request"),
              ("nur OpenAI-Felder, Stimme des Endpunkts", "OpenAI fields only, a voice of the endpoint"),
              ("sprachweg.tts_body setzt Modell, Text, Format, Tempo und Stimme. Die Stimme ist immer ein Name, den "
               "der Endpunkt anbietet (endpunkte.stimme_fuer); jeder andere Wunsch spricht mit der Standardstimme.",
               "sprachweg.tts_body sets model, text, format, speed and voice. The voice is always a name the endpoint "
               "offers (endpunkte.stimme_fuer); any other wish speaks with the default voice.")),
            S("s6", "frage", ("Endpunkt da und erlaubt?", "Endpoint there and allowed?"),
              ("Einstellungen → Endpunkte, Wächter Heimnetz", "Settings → Endpoints, guard home"),
              ("sprachweg.tts_url holt die Adresse über endpunkte.url: eingetragen, im Heimnetz, von netguard bei jeder "
               "Nutzung erlaubt; ist der Hauptendpunkt weg, der Ersatz. endpunkte.kopf legt den Schlüssel bei, die "
               "Stufe nur für den eigenen Notbetrieb.",
               "sprachweg.tts_url takes the address through endpunkte.url: set, in the home network, allowed by "
               "netguard at every use; when the main endpoint is gone, the stand-in. endpunkte.kopf adds the key, the "
               "stage only for the own emergency mode."),
              ("stop", "nein", ("Antwort nur als Text", "Answer as text only"))),
            S("s7", "frage", ("Pi-Stimme?", "Pi voice?"),
              ("Endpunkt weg und Schalter an", "endpoint gone and switch on"),
              ("notbetrieb.spricht ist wahr, wenn die Pi-Stimme an ist und der Endpunkt fehlt oder nicht antwortet. "
               "Dann spricht Piper auf diesem Rechner (127.0.0.1:{common.NOTTTS_PORT}) und gibt den Speicher nach "
               "{common.NOTTTS_IDLE|min} Minuten ohne Satz zurück.",
               "notbetrieb.spricht is true when the Pi voice is on and the endpoint is missing or does not answer. "
               "Then Piper speaks on this computer (127.0.0.1:{common.NOTTTS_PORT}) and gives its memory back after "
               "{common.NOTTTS_IDLE|min} minutes without a sentence."),
              ("info", "ja", ("Die Pi-Stimme spricht", "The Pi voice speaks"))),
            S("s8", "ende", ("Ton zurück", "Sound back"),
              ("gestreamt, {sprachweg.PCM_RATE} Hz", "streamed, {sprachweg.PCM_RATE} Hz"),
              ("sprachweg.events liest die Antwort als Server-Sent Events oder als rohe PCM-Bytes, beides gleich; der "
               "Ton geht als ein Strom mit dem Text zum Gerät.",
               "sprachweg.events reads the answer as Server-Sent Events or as raw PCM bytes, both the same; the sound "
               "reaches the device as one stream with the text.")),
        ],
        "beispiele": [
            (("Satz einer Antwort", "Sentence of an answer"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8"],
             ("Gesprochen vom Endpunkt.", "Spoken by the endpoint.")),
            (("Nur ein Link", "Only a link"), ["s1", "s2", "s2!"], ("Nichts gesprochen.", "Nothing spoken.")),
            (("Endpunkt weg, Pi-Stimme an", "Endpoint gone, Pi voice on"), ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s7!", "s8"],
             ("Die Pi-Stimme spricht.", "The Pi voice speaks.")),
        ],
        "zahlen": [
            ("{textnorm.NUMBER_MODES|anzahl}", ("Arten, Zahlen zu sprechen", "ways to speak numbers"), "textnorm.NUMBER_MODES"),
            ("{sprachweg.PCM_RATE}", ("Hz des gestreamten Tons", "Hz of the streamed sound"), "sprachweg.PCM_RATE"),
            ("{common.NOTTTS_PORT}", ("Port der Pi-Stimme, nur 127.0.0.1", "port of the Pi voice, only 127.0.0.1"), "common.NOTTTS_PORT"),
            ("{common.NOTTTS_IDLE|min}", ("Minuten ohne Satz, dann entlädt die Pi-Stimme", "minutes without a sentence, then the Pi voice unloads"),
             "common.NOTTTS_IDLE"),
        ],
        "einstellen": [
            ("Einstellungen → Endpunkte: Sprachausgabe (Adresse, Schlüssel, Modell, Standardstimme, Ersatz).",
             "Settings → Endpoints: speech output (address, key, model, default voice, stand-in)."),
            ("Einstellungen → Sprachausgabe: Aussprache, Zahlen, Text aufräumen; Funktionen → Pi-Stimme.",
             "Settings → Speech output: pronunciation, numbers, tidy text; Features → Pi voice."),
            ("Ich → Gespräch: Stimme (ein Name des Endpunkts) und Tempo.",
             "Me → Conversation: voice (a name of the endpoint) and speed."),
        ],
        "sehen": [
            ("Zustand → Verbrauch: gesprochene Zeichen je Tag, Aufgabe und Profil.",
             "Status → Usage: characters spoken per day, task and profile."),
            ("Einstellungen → Endpunkte: ob der Endpunkt antwortet, wie schnell und welche Stimmen er hat.",
             "Settings → Endpoints: whether the endpoint answers, how fast and which voices it has."),
        ],
        "code": [
            ("tonteile.sprich", ("Teile, die das Panel selbst sprechen lässt", "parts the panel has spoken itself")),
            ("sprachweg.text", ("Text vorbereiten", "prepare the text")),
            ("textnorm.speech_markdown", ("Markdown-Zeichen heraus", "Markdown signs out")),
            ("textnorm.hide_secrets", ("Geheimnisse verdecken", "hide secrets")),
            ("textnorm.clean_text", ("Text aufräumen", "tidy the text")),
            ("textnorm.guess_language", ("Sprache erkennen", "recognize the language")),
            ("textnorm.speak_numbers", ("Zahlen als Wörter", "numbers as words")),
            ("sprachweg.tts_body", ("nur OpenAI-Felder", "OpenAI fields only")),
            ("endpunkte.stimme_fuer", ("nur Stimmen des Endpunkts", "only voices of the endpoint")),
            ("sprachweg.tts_url", ("Adresse der Sprachausgabe", "address of speech output")),
            ("endpunkte.url", ("eingetragen, Heimnetz, Wächter, Ersatz", "set, home network, guard, stand-in")),
            ("endpunkte.kopf", ("Schlüssel, Stufe nur lokal", "key, stage only locally")),
            ("notbetrieb.spricht", ("Spricht die Pi-Stimme jetzt?", "Does the Pi voice speak now?")),
            ("sprachweg.events", ("SSE oder rohe Bytes lesen", "read SSE or raw bytes")),
        ],
        "tests": ["test_units", "test_pistimme", "test_notbetrieb", "test_stufe"],
        "heute": [],
    },

    # ------------------------------------------------------------------ Bilder und Musik
    "bild": {
        "stand": "02a25c517d",
        "bezug": {
            "bilder.MAX_PICS": ["s4"], "schwer.WAITING": ["s4"], "bilder.JOB_SECONDS": ["s5"], "bilder.NSFW_MAX": ["s8"],
            "schwer.run": ["s5"], "schwer.pick": ["s5"], "schwer.hint": ["s5"], "schwer.BUNDLE": ["s5"],
            "bilder.keep": ["s10"], "bilder.paint": ["s7"], "bilder.call": ["s6", "s7"], "bilder.installed": ["s6"],
            "bildpruefung.anteil": ["s8"], "bildpruefung.fertig": ["s8", "s9"], 
            "musik._measure": ["s5"], "musik.start": ["s4"], "musik.keep": ["s10"], "musik._work": ["s5"], "musik.refuse_text": ["s3"],
            "musik.plan_edit": ["s4"], "musik.start_edit": ["s1"], "musik.tone": ["s1"], "musik.upload": ["s1"],
            "musik.write_lyrics": ["s3"], "musik.MAX_VERSIONS": ["s4"], "musik.UPLOADS_DAY": ["s4"], "musik.call": ["s7"],
        },
        "kurz": ("Bilder malen macht aus einem Wunsch ein Bild. Das Panel prüft den Wunsch mit festen Regeln und gibt "
                 "ihn an den Bild-Endpunkt (Einstellungen → Endpunkte, OpenAI /v1/images). Jedes Bild, das zurückkommt, "
                 "prüft und kennzeichnet dieser Rechner selbst (bildpruefung.py), bevor es abgelegt wird.\n\n"
                 "Musik machen läuft daneben genauso: aus einem Wunsch unter Ich → Musik oder musik_machen im Gespräch "
                 "wird ein Lied. Es geht an den Musik-Endpunkt mit dem bisherigen eigenen Protokoll (/v1/musik); den "
                 "Dienst dafür liefert der Spark nicht mehr mit. Musik bearbeiten macht aus einem eigenen Lied eine neue "
                 "Fassung; Schneiden, Tempo und Tonart macht der Endpunkt mit festen Werten. Eigene Dateien nur mit dem "
                 "Rechte-Haken.\n\nBilder und Lieder stehen in einer Warteschlange im Panel (schwer.py): immer nur ein "
                 "schwerer Auftrag zur Zeit; wer hinter anderen wartet, hört Platz und ungefähre Dauer.",
                 "Painting pictures turns a wish into a picture. The panel checks the wish with fixed rules and hands "
                 "it to the picture endpoint (Settings → Endpoints, OpenAI /v1/images). Every picture that comes back "
                 "this computer checks and marks itself (bildpruefung.py) before it is kept.\n\n"
                 "Making music works the same way next to it: a wish under Me → Music or musik_machen in the "
                 "conversation becomes a song. It goes to the music endpoint with the previous own protocol "
                 "(/v1/musik); the Spark no longer ships the service for it. Editing music turns an own song into a new "
                 "version; cutting, tempo and key the endpoint does with fixed values. Own files only with the rights "
                 "tick.\n\nPictures and songs stand in one queue in the panel (schwer.py): only one heavy job at a "
                 "time; who waits behind others hears the place and about how long it takes."),
        "warum": ("Ein Bildmodell kann alles malen, auch Nacktes, Gewalt oder echte Menschen, und ein Endpunkt im "
                  "Heimnetz prüft nichts davon. Darüber entscheidet nie das Sprachmodell, sondern feste Regeln vor dem "
                  "Malen und die eigene Bildprüfung danach.",
                  "A picture model can paint anything, also nudity, violence or real people, and an endpoint in the "
                  "home network checks none of it. The language model never decides that; fixed rules before painting "
                  "and the own image check afterwards do."),
        "ablauf": [
            S("s1", "start", ("Ein Bildwunsch", "A picture wish"),
              ("Ich → Bilder oder bild_malen im Gespräch", "Me → Pictures or bild_malen in the conversation"),
              ("Ein Profil schreibt einen Wunsch unter Ich → Bilder, oder die Weiche-Gruppe „bild“ bietet im Gespräch "
               "das Werkzeug bild_malen an; das Modell schreibt dazu einen englischen Prompt. Bilder ändern startet "
               "ohne Werkzeug: bilder.from_turn nimmt nach fester Regel das Foto dieser Nachricht oder das Ergebnis "
               "der letzten Änderung, unter Ich → Bilder ein eigenes Bild. Alles landet in bilder.start. Schnellknöpfe "
               "(drehen, heller, schwarzweiß …) brauchen kein Modell: bilder.quick_png macht sie sofort im Panel. "
               "Ein Liedwunsch kommt genauso über Ich → Musik oder die Gruppe „musik“ mit musik_machen in musik.start; "
               "eine Änderung eines eigenen Liedes über Ich → Musik oder musik_bearbeiten in musik.start_edit (das Panel "
               "nimmt das Lied, nie das Modell), Schneiden und Tempo ohne Modell in musik.tone, eine eigene Datei mit "
               "dem Rechte-Haken in musik.upload.",
               "A profile writes a wish under Me → Pictures, or the router group \"bild\" offers the tool bild_malen in "
               "the conversation; the model writes an English prompt for it. Changing pictures starts without a "
               "tool: bilder.from_turn takes by a fixed rule the photo of this message or the result of the last "
               "change, under Me → Pictures an own picture. Everything ends in bilder.start. Quick buttons (rotate, brighter, "
               "black and white …) need no model: bilder.quick_png does them at once on the panel. "
               "A song wish comes the same way through Me → Music or the group \"musik\" with musik_machen into musik.start; "
               "a change of an own song through Me → Music or musik_bearbeiten into musik.start_edit (the panel picks "
               "the song, never the model), cutting and tempo without a model into musik.tone, an own file with the "
               "rights tick into musik.upload.")),
            S("s2", "frage", ("Funktion frei?", "Feature released?"),
              ("Admin-Schalter, keine Sperre, kein Gast", "admin switch, no block, no guest"),
              ("features.allowed fragt die Freigabe: der Admin hat Bilder malen eingeschaltet und dieses Profil nicht "
               "gesperrt. Gäste bekommen das Werkzeug nie; nach fremdem Text und bei Notaus Stufe 2 ist es gesperrt.",
               "features.allowed asks the release: the admin switched painting pictures on and did not block this profile. "
               "Guests never get the tool; after outside text and at kill switch stage 2 it is locked."),
              ("stop", "nein", ("Hinweis mit Weg zum Schalter", "Hint with the way to the switch"))),
            S("s3", "frage", ("Wunsch erlaubt?", "Wish allowed?"),
              ("Wortliste und bekannte Personen", "word list and known people"),
              ("bilder.refuse_text prüft Wunsch und Prompt gegen eine feste Wortliste (nichts Sexuelles, keine Gewalt, "
               "keine Hasssymbole) und gegen die Namen der Profile und Kontakte. Für Lieder prüft musik.refuse_text Wunsch, Beschreibung und "
               "Liedtext gegen die Wortliste und Geheimnisse, Wunsch und Beschreibung auf „im Stil von“ einem Künstler (im Gespräch mit festem Hinweis, die Beschreibung ohne Namen neu zu schicken); Namen gehen. „Text schreiben“ "
               "(musik.write_lyrics) lässt das Sprachmodell den Liedtext aus der Beschreibung schreiben und Künstlernamen in "
               "Stilwörter setzen; das Panel schneidet „im Stil von …“ heraus und lehnt ab, wenn ein Name bleibt. Das Modell kann das nicht umgehen.",
               "bilder.refuse_text checks wish and prompt against a fixed word list (nothing sexual, no violence, no "
               "hate symbols) and against the names of profiles and contacts. For songs musik.refuse_text checks wish, description and "
               "lyrics against the word list and secrets, wish and description for \"in the style of\" an artist (in the conversation with a fixed hint to send the description again without names); names are fine. \"Write lyrics\" "
               "(musik.write_lyrics) has the language model write the lyrics from the description and turn artist names "
               "into style words; the panel cuts \"in the style of …\" out and refuses if a name stays. The model cannot get around it."),
              ("stop", "nein", ("Feste Absage, nichts gemalt", "Fixed refusal, nothing painted"))),
            S("s4", "frage", ("Innerhalb der Grenzen?", "Within the limits?"),
              ("pro Tag, Platz, Warteschlange", "per day, space, queue"),
              ("Pro Profil gelten Bilder pro Tag (gleitend 24 Stunden), Platz und höchstens {bilder.MAX_PICS} Bilder; "
               "Lieder: Lieder pro Tag, Platz und längstes Lied (musik.start), je Lied höchstens {musik.MAX_VERSIONS} "
               "Fassungen, {musik.UPLOADS_DAY} eigene Dateien am Tag; jede Zahl einer Änderung prüft musik.plan_edit. Admin-Profile haben keine "
               "Tageslimits (coadmin.unbegrenzt), Platz und Warteschlange gelten auch für sie. Auf dem ganzen Spark warten höchstens "
               "{schwer.WAITING} schwere Aufträge, Bilder und Lieder zusammen.",
               "Per profile there are pictures per day (rolling 24 hours), space and at most {bilder.MAX_PICS} "
               "pictures; songs: songs per day, space and the longest song (musik.start), at most {musik.MAX_VERSIONS} "
               "versions per song, {musik.UPLOADS_DAY} own files a day; musik.plan_edit checks every number of a change. Admin profiles have no "
               "daily limits (coadmin.unbegrenzt); space and the queue hold for them too. On the whole Spark at most "
               "{schwer.WAITING} heavy jobs wait, pictures and songs together."),
              ("stop", "nein", ("Abgelehnt mit Grund", "Refused with the reason"))),
            S("s5", "schritt", ("Warten auf Pause und Platz", "Wait for a pause and the place"),
              ("Sprache zuerst, ein Auftrag zur Zeit", "speech first, one job at a time"),
              ("Der Auftrag läuft im Hintergrund (bilder._work, musik._work): er wartet, bis niemand spricht (vorrang), "
               "und stellt sich in die eine Warteschlange für Bilder und Lieder (schwer.run). Die feste Regel "
               "schwer.pick nimmt den ältesten, dieselbe Art höchstens {schwer.BUNDLE}-mal hintereinander, während die "
               "andere wartet. Wer hinter anderen steht, bekommt einen festen Satz mit Platz und ungefährer Dauer "
               "(schwer.hint). Ein Bild darf höchstens {bilder.JOB_SECONDS} Sekunden brauchen.",
               "The job runs in the background (bilder._work, musik._work): it waits until nobody speaks (vorrang) and "
               "joins the one queue for pictures and songs (schwer.run). The fixed rule schwer.pick takes the oldest, "
               "the same kind at most {schwer.BUNDLE} times in a row while the other waits. Who stands behind others "
               "gets a fixed sentence with the place and about how long (schwer.hint). A picture may take at most "
               "{bilder.JOB_SECONDS} seconds.")),
            S("s6", "frage", ("Endpunkt da?", "Endpoint there?"),
              ("eingerichtet und vom Wächter erlaubt", "set up and allowed by the guard"),
              ("bilder.installed fragt, ob unter Einstellungen → Endpunkte ein Bild-Endpunkt steht; bilder.call holt "
               "seine Adresse bei jeder Nutzung über endpunkte.url, das netguard mit der Stufe Heimnetz fragt. Fehlt "
               "der Endpunkt oder antwortet er nicht, sagt der Spark das mit einem festen Satz.",
               "bilder.installed asks whether a picture endpoint is set under Settings → Endpoints; bilder.call takes "
               "its address at every use through endpunkte.url, which asks netguard with the level home. If the "
               "endpoint is missing or does not answer, the Spark says so with a fixed sentence."),
              ("stop", "nein", ("Fester Satz, nichts gemalt", "Fixed sentence, nothing painted"))),
            S("s7", "schritt", ("Malen", "Paint"),
              ("/v1/images/generations oder /edits", "/v1/images/generations or /edits"),
              ("bilder.paint schickt Prompt, Größe und Modell an /v1/images/generations, eine Änderung mit dem Bild an "
               "/v1/images/edits, und nimmt die Antwort als b64_json. Ein Lied geht mit festen Feldern über "
               "musik.call an den Musik-Endpunkt.",
               "bilder.paint sends prompt, size and model to /v1/images/generations, a change with the picture to "
               "/v1/images/edits, and takes the answer as b64_json. A song goes with fixed fields through musik.call "
               "to the music endpoint.")),
            S("s8", "frage", ("Bild unbedenklich?", "Picture harmless?"),
              ("eigene Bildprüfung auf diesem Rechner", "own image check on this computer"),
              ("bildpruefung.anteil lässt einen kleinen Klassifikator auf dem Prozessor das Bild prüfen; die Datei ist "
               "mit ihrer SHA-256 angeheftet. Über {bilder.NSFW_MAX} wird es verworfen; fehlt die Prüfung, gibt es "
               "kein Bild.",
               "bildpruefung.anteil lets a small classifier on the CPU check the picture; the file is pinned by its "
               "SHA-256. Above {bilder.NSFW_MAX} it is discarded; without the check there is no picture."),
              ("stop", "nein", ("Verworfen, nichts gespeichert", "Discarded, nothing stored"))),
            S("s9", "schritt", ("Als KI-Bild kennzeichnen", "Mark as AI picture"),
              ("neu kodiert, mit Kennzeichen", "re-encoded, with marking"),
              ("bildpruefung.fertig kodiert das Bild neu als PNG und schreibt hinein, dass es KI-erzeugt ist, ein "
               "geändertes Bild KI-bearbeitet (auch als IPTC-Angabe).",
               "bildpruefung.fertig re-encodes the picture as PNG and writes into it that it is AI-made, a changed "
               "picture AI-edited (also as an IPTC entry).")),
            S("s10", "ende", ("Bild abgelegt", "Picture stored"),
              ("users/ID/bilder/, Karte, Push", "users/ID/bilder/, card, push"),
              ("Das Bild kommt mit seinem Auftrag in den Ordner des Profils (bilder.keep), die Karte im Chat und in "
               "der iPhone-App zeigt es; über App oder Telegram kommt ein Push. Ein Lied liegt als MP3 unter "
               "users/ID/musik/ (musik.keep), mit Abspieler im Chat und unter Ich → Musik.",
               "The picture goes into the profile's folder with its job (bilder.keep), the card in the chat and in "
               "the iPhone app shows it; a push goes out through the app or Telegram. A song is kept as MP3 under "
               "users/ID/musik/ (musik.keep), with a player in the chat and under Me → Music.")),
        ],
        "beispiele": [
            (("Katze auf einem Skateboard", "Cat on a skateboard"),
             ["s1", "s2", "s3", "s4", "s5", "s6", "s7", "s8", "s9", "s10"],
             ("Gemalt, gekennzeichnet, in der Galerie.", "Painted, marked, in the gallery.")),
            (("Bild vom eigenen Profilnamen", "Picture of the own profile name"), ["s1", "s2", "s3", "s3!"],
             ("Feste Absage, das Modell wird nicht gefragt.", "Fixed refusal, the model is not asked.")),
            (("Kein Bild-Endpunkt", "No picture endpoint"), ["s1", "s2", "s3", "s4", "s5", "s6", "s6!"],
             ("Fester Satz, nichts gemalt.", "Fixed sentence, nothing painted.")),
        ],
        "zahlen": [
            ("{bilder.MAX_PICS}", ("Bilder pro Profil höchstens", "pictures per profile at most"), "bilder.MAX_PICS"),
            ("{schwer.WAITING}", ("Bilder und Lieder warten höchstens", "pictures and songs wait at most"), "schwer.WAITING"),
            ("{schwer.BUNDLE}", ("dieselbe Art höchstens hintereinander", "the same kind at most in a row"), "schwer.BUNDLE"),
            ("{bilder.NSFW_MAX}", ("Anteil der Bildprüfung, ab dem verworfen wird", "image check share above which it is discarded"),
             "bilder.NSFW_MAX"),
            ("{musik.MAX_VERSIONS}", ("Fassungen je Lied höchstens", "versions per song at most"), "musik.MAX_VERSIONS"),
            ("{musik.UPLOADS_DAY}", ("eigene Musikdateien am Tag höchstens", "own music files a day at most"), "musik.UPLOADS_DAY"),
            ("{bilder.JOB_SECONDS}", ("Sekunden pro Auftrag höchstens", "seconds per job at most"), "bilder.JOB_SECONDS"),
        ],
        "einstellen": [
            ("Einstellungen → Endpunkte: Bild-Endpunkt und Musik-Endpunkt (Adresse im Heimnetz, Schlüssel, Modell).",
             "Settings → Endpoints: picture endpoint and music endpoint (address in the home network, key, model)."),
            ("Funktionen → Bilder malen: Schalter, Bilder pro Tag, Platz, längste Seite, „Bild testen“.",
             "Features → Painting pictures: switch, pictures per day, space, longest side, \"Bild testen\"."),
            ("Funktionen → Musik machen: Schalter, Lieder pro Tag, Platz, längstes Lied; darunter Musik bearbeiten.",
             "Features → Making music: switch, songs per day, space, longest song; below it Editing music."),
        ],
        "sehen": [
            ("Zustand → Live: Ziele „Bilder malen“ und „Musik machen“ nur mit Zahlen; Logs → Diagnose, Bereiche „Bild“ "
             "und „Musik“.",
             "State → Live: targets \"Painting pictures\" and \"Making music\" with numbers only; Logs → Diagnosis, "
             "areas \"Bild\" and \"Musik\"."),
            ("Zustand → Live: unter „Im Hintergrund“ jedes Bild und Lied mit „wartet auf den Platz“; Logs → Diagnose, "
             "Bereich „Schwere Aufträge“.",
             "State → Live: under \"In the background\" every picture and song with \"waiting for the place\"; Logs → "
             "Diagnosis, area \"Heavy jobs\"."),
        ],
        "code": [
            ("bilder.start", ("Wunsch annehmen", "accept a wish")),
            ("features.allowed", ("Freigabe für das Profil", "release for the profile")),
            ("bilder.refuse_text", ("Wortliste und Personen", "word list and people")),
            ("bilder._work", ("Auftrag im Hintergrund", "job in the background")),
            ("bilder.installed", ("Bild-Endpunkt eingerichtet?", "picture endpoint set up?")),
            ("bilder.call", ("Eine Anfrage an den Bild-Endpunkt", "one request to the picture endpoint")),
            ("bilder.paint", ("Malen oder ändern über /v1/images", "paint or change through /v1/images")),
            ("bildpruefung.anteil", ("Bildprüfung auf dem Prozessor", "image check on the CPU")),
            ("bildpruefung.fertig", ("Prüfen, kennzeichnen und neu kodieren", "check, mark and re-encode")),
            ("bilder.keep", ("Bild ablegen", "store the picture")),
            ("schwer.run", ("Warteschlange: Platz und Wechsel", "queue: place and switch")),
            ("schwer.pick", ("Wer als Nächstes dran ist", "who is next")),
            ("schwer.hint", ("Fester Satz mit Platz und Dauer", "fixed sentence with place and time")),
            ("musik.start", ("Liedwunsch annehmen", "accept a song wish")),
            ("musik.refuse_text", ("Wortliste, Künstler, Geheimnisse", "word list, artists, secrets")),
            ("musik.write_lyrics", ("Liedtext aus der Beschreibung, Namen zu Stilwörtern", "lyrics from the description, names to style words")),
            ("musik._work", ("Lied im Hintergrund", "song in the background")),
            ("musik.call", ("Eine Anfrage an den Musik-Endpunkt", "one request to the music endpoint")),
            ("musik.keep", ("Lied ablegen", "store the song")),
            ("musik._measure", ("Musik testen", "test music")),
            ("musik.start_edit", ("Änderung eines Liedes annehmen", "accept a change of a song")),
            ("musik.plan_edit", ("Jede Zahl der Änderung prüfen", "check every number of the change")),
            ("musik.tone", ("Schneiden, Tempo, Tonart", "cut, tempo, key")),
            ("musik.upload", ("Eigene Datei mit Rechte-Haken", "own file with the rights tick")),
        ],
        "tests": ["test_bilder", "test_musik", "test_musik_liedtext", "test_schwer"],
        "heute": [],
    },
}
