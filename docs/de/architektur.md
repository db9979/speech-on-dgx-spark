# Architektur und Datenfluss

← [README](../../README.de.md) · [Technik und Fehlersuche](technik.md) · [Sicherheit und Betrieb](sicherheit-und-betrieb.md)

Diese Seite beschreibt, wie der Spark gebaut ist: welche Teile es gibt, welchen Weg eine Anfrage nimmt und wo welche Daten liegen. Im Panel steht dasselbe zum Anklicken unter **Zustand → Technik** (nur für Admins). Das Bild nutzt dort die ganze Breite, das Detail steht darunter; „⛶ Vollbild“ legt Überblick oder Datenfluss über den ganzen Bildschirm, mit ＋/− zum Vergrößern und Escape zum Schließen. Wie gebaut wird, regelt die [Coding-Richtlinie](richtlinien.md).

Die Abschnitte zwischen den Markierungen `<!-- technik:… -->` entstehen aus dem Code (`app/panel/technik.py`, dazu `speicher.AREAS`/`LOCAL` und `backup.STATE_FILES`/`STATE_LOCAL`). `python3 app/panel/hilfe.py --docs` schreibt sie neu. Ein Selbsttest (`test_technik`) wird rot, wenn ein Modul, eine Datei oder ein Schritt fehlt oder die Doku nicht neu geschrieben wurde. Nur die Texte außerhalb der Markierungen werden von Hand gepflegt.

## Überblick

Geräte und Programme sprechen nur mit dem Panel. Das Panel prüft jede Anfrage, fragt das Sprachmodell, ruft Werkzeuge über den Wächter auf und schreibt in die Ordner unter `/var/lib/speech-spark`. Spracherkennung, Sprachausgabe, Bilder und das Sprachmodell sind eigene Dienste.

Das Bild ist in Zonen geteilt, damit man sieht, wo etwas liegt: oben die Geräte, die im Heimnetz oder unterwegs sein können (kleine Marken „Heimnetz“ und „unterwegs“; sie kommen direkt an :31080/:31443 oder über den Reverse-Proxy herein), in der Mitte der DGX Spark mit Panel, Modellen und Speicher, unten was hinausgeht, getrennt nach Heimnetz und Internet und nur über den Wächter oder feste Wege. Bei [Spark teilen](spark-teilen.md) läuft die Zone Panel mit dem Speicher auf einem eigenen Rechner, die Modelle bleiben auf dem DGX und werden über das TLS-Tor erreicht (Kasten „Spark teilen“). Im Panel sind die Linien blass, bis man einen Kasten anklickt; dann leuchten nur seine Wege. Lage, Zonen und Linien stehen in `technik.py` (`ZONEN`, `LINIEN`); `test_technik` prüft, dass kein Kasten einen anderen überdeckt, jeder in seiner Zone liegt und jede Linie rechtwinklig von Kasten zu Kasten läuft.

<!-- technik:bild -->
```mermaid
flowchart TB
  subgraph z_geraete["Geräte · im Heimnetz oder unterwegs"]
    geraet["Browser und Handy<br/>static/js"]
    apps["Apps<br/>iPhone, Android"]
    kanaele["Telegram, Siri, Uhr<br/>Kanäle"]
    lautsprecher["Lautsprecher/Telefon<br/>:31003 · :31060"]
    mcpc["MCP und API<br/>/mcp · /v1"]
  end
  subgraph z_spark["DGX Spark · intern"]
    subgraph z_panel["Panel :31080 / :31443 · bei Spark teilen auf eigenem Rechner"]
      middleware["Middleware<br/>panel.py"]
      sicherheit["Sicherheit<br/>alle Schichten"]
      zugang["Anmeldung, Profil<br/>guard · profiles"]
      vorbereiten["Anfrage vorbereiten<br/>chat_turn.prepare"]
      weiche["Weiche<br/>intent.py"]
      antwort["Antwort bauen<br/>chat._answer"]
      werkzeuge["Werkzeuge<br/>chat_tools.run"]
      wissen["Wissen<br/>documents · wissen"]
      waechter["Wächter<br/>netguard.py"]
      betrieb["Logs und Live<br/>tracelog · live"]
      werkstatt["Werkstatt<br/>werkstatt.py"]
      post["Post und Kontakte<br/>/caldav · /carddav"]
      fernzugang["Fernzugang<br/>SSH · SFTP · guacd"]
    end
    subgraph z_modelle["Modelle · auf dem DGX"]
      llm["Sprachmodell<br/>:31006 → :31016"]
      asr["Spracherkennung<br/>:31001 → :31011"]
      tts["Sprachausgabe<br/>:31002 → :31012"]
      bild["Bilder und Musik<br/>:31005 → :31015<br/>:31004 → :31014"]
      teilen["Spark teilen<br/>TLS-Tor · :31007"]
    end
    subgraph z_speicher["Speicher"]
      state[("state/<br/>global")]
      users[("users/ID/<br/>pro Profil")]
      ablage[("voices/, backups/<br/>Stimmen, Backups")]
      journal[("journald<br/>speech-spark")]
    end
  end
  subgraph z_heimnetz["Heimnetz · geht raus"]
    aussen["Dienste im Heimnetz<br/>HA, NAS, Kiwix …"]
  end
  subgraph z_internet["Internet · geht raus"]
    internet["Dienste im Internet<br/>IMAP, CalDAV, Web"]
    fernserver["Fern-Server<br/>spark-anker"]
  end
  geraet --> middleware
  apps --> middleware
  kanaele --> middleware
  lautsprecher --> middleware
  mcpc --> middleware
  middleware --> zugang
  middleware --> asr
  zugang --> vorbereiten
  vorbereiten --> weiche
  weiche --> antwort
  antwort --> llm
  antwort --> werkzeuge
  werkzeuge --> waechter
  waechter --> aussen
  waechter --> internet
  werkzeuge --> wissen
  antwort --> tts
  werkzeuge --> bild
  antwort --> geraet
  antwort --> betrieb
  betrieb --> state
  betrieb --> journal
  wissen --> users
  zugang --> users
  zugang --> state
  tts --> ablage
  zugang --> werkstatt
  werkzeuge --> post
  post --> waechter
  post --> users
  zugang --> fernzugang
  fernserver --> fernzugang
```
<!-- /technik:bild -->

## Prozesse und Ports

| Dienst | Port | Aufgabe |
|---|---|---|
| `speech-spark-panel` | 31080, HTTPS 31443 | Webportal, alle Endpunkte, Hintergrundaufgaben |
| `speech-spark-asr` → `speech-spark-asr-engine` | 31001 → 31011 (nur lokal) | Spracherkennung |
| `speech-spark-tts` → `speech-spark-tts-engine` | 31002 → 31012 (nur lokal) | Sprachausgabe; optional VoiceDesign auf 31013 (nur bei Bedarf geladen) und eigene Stimmen `speech-spark-tts-klon` auf 31019 |
| Wyoming im Panel | 31003 | Home Assistant Assist |
| Telefon im Panel | UDP 31060, Ton UDP 31062–31068 | Den Spark anrufen (SIP und RTP nur mit der Telefonanlage im Heimnetz) |
| `speech-spark-turn` | 3478, Relais 49160–49200 | Vermittler für Anrufe von unterwegs (coturn), nur mit dem Schalter an |
| `speech-spark-guacd` | 4822 (nur lokal) | guacd für Fernzugang → Bildschirm, nur mit `--fernbild`; das Panel startet es, wenn ein Bildschirm aufgeht, es erreicht nur 127.0.0.1 |
| `speech-spark-llmtor` → `speech-spark-llm` | 31006 → 31016 (nur lokal) | Eigenes Sprachmodell (vLLM) hinter dem LLM-Tor; Bildverständnis `speech-spark-sehen` auf 31017 und Hilfsmodell `speech-spark-helfer` auf 31018 bei Bedarf; nur auf einem Spark allein Einbetten `speech-spark-einbetten` auf 31020 und Nachsortieren `speech-spark-nachsortieren` auf 31021, beide über die Spark-Konsole geladen; ein gemessenes Sprachmodell in Docker läuft in `speech-spark-llm-docker` (root, ohne Netz), `speech-spark-llm` ist dann nur das Tor zu seinem Socket |
| `speech-spark-bild` | 31005 → 31015 (nur lokal) | Bilder malen und ändern (FLUX.2 klein) |
| `speech-spark-musik` | 31004 → 31014 (nur lokal) | Musik machen (ACE-Step 1.5), die Engine nur während eines Lieds |
| `speech-spark-waerter` | 127.0.0.1:31007 | Wärter: feste Befehle vom Panel-Rechner (nur bei Spark teilen, hinter dem TLS-Tor) |
| `speech-spark-tlstor` | dieselben Ports mit TLS | TLS-Tor des Modell-Rechners (nur bei Spark teilen), dazu `speech-spark-teilen-fw` und `speech-spark-clients-fw` (Firewall neu für Spark-Clients) |
| `speech-spark-konsole` | HTTPS 31010 | Spark-Konsole: eigene Webseite des Modell-Rechners (vier Bereiche: Überblick mit Modell genau, Modelle, Verbindungen mit Clients und Assistent koppeln, Wartung mit Updates und Logs), nur aus `konsole.netze`, nur mit `speech-spark konsole an`; dazu `speech-spark-koppelcode` (root zeigt auf Knopfdruck einen Kopplungscode, nur mit der Tür); auf dem Panel-Rechner `speech-spark-koppeln` (root koppelt mit Name und Code aus Einstellungen → Spark) |
| `speech-spark-notasr` | 127.0.0.1:31009 | Notbetrieb mit Parakeet auf dem Panel-Rechner, wenn der Modell-Rechner weg ist |
| `speech-spark-nottts` | 127.0.0.1:31022 | Pi-Stimme auf dem Panel-Rechner, wenn die Sprachausgabe des Modell-Rechners weg oder im Mischbetrieb freigegeben ist |
| `speech-spark-watch` | – | Wächter, nur ohne Panel |
| `speech-spark-update` | – | Update, nur auf Knopfdruck |
| `speech-spark-wechsel` | – | Ein Modell wechseln (Zustand → Modelle), nur auf Knopfdruck |
| `speech-spark-messen-wunsch` | – | Ein Modell messen (Zustand → Modelle „Messen“), nur auf Knopfdruck |
| `speech-spark-gehaeuse` | – | Gehäuse des Panel-Rechners einrichten (Pironman 5: Lüfter, OLED), nur mit `--gehaeuse` |
| `speech-spark-systemupdate` | – | System-Updates: auf Wunsch des Panels (bzw. des Wärters) die Paketquellen prüfen, `apt-get upgrade --no-remove` aus den festen Quellen, Neustart nur auf das Wort des Admins (beide Rechner) |
| `speech-spark-gpu-takt` | – | GPU-Taktgrenze (Einstellungen → Spark → Betrieb): root liest die Einstellung selbst und setzt nur die festen Werte mit `nvidia-smi`, bei jedem Start und nach einer Änderung (nur wo eine GPU ist) |
| `speech-spark-werkstatt` | – (die Sandbox fragt nur 127.0.0.1:31006) | Ein Auftrag der Werkstatt (Funktionen → Werkstatt): Testlauf, Code-Messung, Diagnose, Reparatur in der Sandbox `speech-spark-werkstatt-lauf`, nur mit `--werkstatt`; dazu `speech-spark-werkstatt-fw` (die Sandbox erreicht auf 127.0.0.1 nur das LLM-Tor) |
| `speech-spark-lokaltest-umgebung` | – (holt nur Pakete mit Prüfsumme) | Entwickeln auf dem Pi (`--entwickeln`, Panel-Rechner): Testumgebung des Schnelltests, nachts nur bei neuer Paketliste; der Schnelltest selbst läuft als `speech-spark-lokaltest` ohne Netz; dazu `speech-spark-entwickeln-fw` (der Nutzer `spark-dev` erreicht nur das LLM-Tor 31006) |
| `speech-spark-auftrag` | – (kein Netz außer dem LLM-Tor) | Code-Auftrag im Chat (`--entwickeln`, Panel-Rechner): root nimmt den Wunsch des Panels, OpenCode arbeitet einmal als `spark-dev` auf einem eigenen Zweig `opencode/auftrag-<n>`, höchstens 30 Minuten; eingespielt wird nichts |
| `speech-spark-github` | – (root: nur `ssh.github.com:443` mit festem Hostschlüssel) | Entwickeln auf dem Pi → An GitHub geben: gibt den Zweig von `spark-dev` als `opencode/<thema>` an GitHub (Deploy-Schlüssel nur für root, nie main, nie erzwungen), auf Knopfdruck oder mit dem Zeitgeber `speech-spark-github.timer` alle 15 Minuten, solange ein Auftrag auf Internet wartet; `spark-dev` selbst bleibt ohne Internet |
| `speech-spark-schirm` | – (fragt nur 127.0.0.1:31080) | Steuerzentrale als Text auf dem Bildschirm des Panel-Rechners (tty1), nur mit dem Schalter an |

**Modell-Rechner (V01.0.606, Plan „Spark teilen“ Stufe B1):** Das Panel spricht Spracherkennung, Sprachausgabe, Bilder und das LLM-Tor nur über eine Adresse an: `common.model_url(art, pfad)` mit der Einstellung `models.host`. Standard ist `127.0.0.1`, dann läuft alles wie bisher auf einem Spark über `http://127.0.0.1:<port>`. Steht dort ein anderer Rechner (Name oder IP, nie ein Pfad oder `http://`), geht jede Anfrage über `https` und der API-Schlüssel ist Pflicht (`admin.validate`); eine kaputte Angabe bleibt auf dem Spark. Das LLM-Tor auf dem Modell-Rechner bekommt den Schlüssel wie das eigene (`llm.own_tor`), und der Wächter (`netguard.model_addresses`) behandelt die Ports 31000–31099 des Modell-Rechners wie die eigenen (`netguard.own_service`): keine MCP-, Kalender- oder Home-Assistant-Adresse kann auf sie zeigen. Darunter darf dort ein anderes Programm laufen, etwa Alzeos Text-Lane auf 30001 (seit V01.1.524); auf dem Rechner des Panels selbst bleiben 30000–31099 gesperrt. Eingestellt wird der Modell-Rechner erst mit der geteilten Installation (Stufe B6); das Zertifikat pinnt die Kopplung (B3). Selbsttest `test_modell_rechner`.

**TLS-Tor (V01.0.607, Stufe B2):** Läuft das Panel auf einem anderen Rechner, hören die Dienste auf dem DGX nur auf 127.0.0.1, und `app/tlstor.py` öffnet dieselben Ports auf `api.tls_listen` mit TLS 1.3 und dem Zertifikat aus `/etc/speech-spark/tls`, nur für die Adressen in `api.tls_from`. Das Panel vertraut genau dem gepinnten Zertifikat (`models.cert`); `common._pin_models` gibt es jeder httpx-Verbindung zum Modell-Rechner mit, die keinen eigenen Transport mitbringt. Selbsttest `test_teilen`.

**Wärter (V01.0.609, Stufe B4a):** Auf dem Modell-Rechner führt `app/tarswart.py` (127.0.0.1:31007, hinter dem TLS-Tor) eine feste Befehlsliste aus: `status` und `einheit start|stop|restart <teil>`. Das Panel spricht ihn über `steuer.py` an (`unit_state`, `active_seconds`, `systemctl`, `gpu`); bei der Komplett-Installation ruft `steuer.py` wie bisher `systemctl` und `nvidia-smi` selbst. Unterschrift HMAC-SHA256 mit dem Wärter-Schlüssel aus der Kopplung. Selbsttest `test_waerter`. Seit V01.0.610 auch `einstellen` (Spracheinstellungen vom Panel, `common.model_settings`) und `logs <teil> <n>`. Seit V01.0.612 meldet der Status die Modellwahl (`common.MODEL_CHOICE`), die das Panel übernimmt; dazu `modelle`, `wechseln <art> <id|zurueck>`, `eigen_dazu` und `eigen_weg` für Zustand → Modelle (`modelle.wechsel_anfragen` ist die eine Quelle für beide Wege). Dazu meldet der Status die Wartungspause des Modell-Rechners (`common.WARTUNG_FILE`, nur Teile und Zeiten) und je Einheit den Startzeitpunkt (`eintritt`, für die Automatik); `weiter` beendet sie. `wartung.state` legt sie mit der eigenen Pause zusammen (`steuer.cached`, nie eine Anfrage im Fragepfad); Live-Kasten „Modell-Rechner“ aus `steuer.for_live`. Seit V01.0.614 startet `update` das eigene Update des Modell-Rechners; der Status trägt `commit` und `update`, `update.sh` des Panel-Rechners wartet über `speech-spark teilen modelle-update` darauf. `PREFIX` und `installed_version` liegen jetzt in `common`. Notbetrieb: `steuer.weg` (30 s ohne Antwort) macht `wartung.paused` für alle Teile wahr, `wartung.quiet` nicht; eigener Satz `wartung.NOTBETRIEB` und Lautsprecher-Dateien `notbetrieb-satz-*.pcm`. Kopplung (V01.0.616, B6a): `teilen.py warten|koppeln` auf Port 31008 nur während ein Code gezeigt wird; Schlüssel scrypt(Code, SHA-256 des Zertifikats), Beweis und Antwort mit HMAC-SHA256; `speech-spark teilen code|koppeln` schreibt Ergebnis mit `cfg_put` (die eine Stelle, die die Konfiguration in der Shell ändert) und `STATE/waerter.key`. Installation (V01.0.617, B6b): `install.sh --mode api --teilen` (Marke `$ETC/teilen`, Dienste auf 127.0.0.1, Tür-Zertifikat `common.TOR_CERT`, Einheiten `speech-spark-tlstor`, `-waerter`, `-teilen-fw`, beide in `restart-map`) und `--mode panel --modelle` (`PANEL_ONLY`: kein Modell, keine Engine, Kopplung vor den Einheiten); `steuer.rundlauf` prüft danach den Weg. Umziehen (V01.0.618, B6c): `panel/umziehen.py packen|auspacken` (Umzugs-Sicherung über stdin/stdout, `system._check_config`), `teilen.warten(umzug=…)`/`koppeln(umzug_ordner, einspielen)` mit unterschriebenem „fertig“; `speech-spark umziehen --code|--von`, `zurueckholen --von`; das Tür-Zertifikat macht nur `speech-spark teilen zertifikat`. Notbetrieb mit Parakeet (V01.0.620, B5c): `panel/notbetrieb.py` mit `chat.notbetrieb_asr`; `common.model_url("asr")` geht im Notbetrieb an `speech-spark-notasr` (`asr_proxy.py` mit `SPEECH_SPARK_NOTASR=1`, 127.0.0.1:`common.NOTASR_PORT`, lädt bei Bedarf, entlädt nach `common.NOTASR_IDLE`); `chat.py` fragt vor dem festen Satz `notbetrieb.antwort` (Home Assistant über `chat._ha_panel`, Uhrzeit, `reminder_list`); `esp32.pause_clip(en, text)` spielt dazu Dateien aus `STATE/notbetrieb-saetze/` (`notbetrieb.ton`, gemacht von `notbetrieb.make_clips` in `wartung.clips_tick`).

Alle Dienste laufen als Systembenutzer `speech` und loggen in den journald-Namespace `speech-spark`. Das Panel startet seine Hintergrundaufgaben selbst (`panel.py`: Messwerte, Stabilität, Posteingang aufräumen, Dokumente lesen, reMarkable-Abgleich, Lernen aus Gesprächen). Hintergrundarbeit wartet, solange gesprochen wird (`vorrang.py`).

## Datenfluss einer Anfrage

Der Weg einer gesprochenen Frage im Browser, von der Eingabe bis zur Speicherung:

<!-- technik:datenfluss -->
1. **Eingabe**: Das Mikrofon nimmt auf, das Panel reicht den Ton an die Spracherkennung weiter. Im Code: `POST /api/test/asr`
2. **Zugang**: Notaus, Herkunft und Größe, dann Rate-Limit, Anmeldung und Profil. Im Code: `POST /api/chat · guard.limit · profiles.current`
3. **Vorbereiten**: Sprache zuerst (vorrang), andere Geräte sehen „antwortet gerade“, dann Rechte, Sperren, Systemprompt. Im Code: `chat_turn.prepare()`
4. **Weiche**: Feste Regeln grenzen die Werkzeuge ein; ein klarer Lesewunsch läuft direkt. Im Code: `intent.classify_cfg() · intent.narrow()`
5. **Modell**: Sofort-Satz, Anfrage-Verlauf, dann Runden mit dem Sprachmodell, gestreamt. Im Code: `chat._answer()`
6. **Werkzeuge**: Werkzeugaufruf, Wächter, Dienst im Heimnetz oder im Internet oder eigenes Wissen; das Ergebnis geht als Daten zurück. Im Code: `chat_tools.run() · netguard`
7. **Antwort**: Sätze gehen an die Sprachausgabe; Text und Ton kommen als ein Strom zum Gerät. Im Code: `SSE · /v1/audio/speech`
8. **Speichern**: Das Gerät legt den Verlauf ab, das Panel Werkzeug-Log, Gedächtnis, Tagebuch, Anfrage-Verlauf und Journal. Im Code: `PUT /api/profile/convos · tracelog.finish`
<!-- /technik:datenfluss -->

Abzweige:

- **Telegram, Siri und Uhr** schicken Text (oder eine Sprachnachricht) an ihren eigenen Endpunkt. Den Verlauf legt das Panel selbst ab (`verlauf.keep`), nicht das Gerät.
- **ESP32-Lautsprecher und Home Assistant Assist** sprechen mit `esp32.py` und `wyoming.py`. Eine fremde Stimme am geteilten Lautsprecher bekommt nur Gastrechte.
- **MCP-Programme** fragen über `/mcp` (`mcpserver.py`) mit eigenem Token, das nur als Hash gespeichert ist.
- **Gäste** bekommen nur Frage und Antwort vom Sprachmodell, ohne Werkzeuge, ohne persönliche Daten und ohne Verlauf auf dem Spark.

An jeder Stelle gilt: Alles von außen (Web, Mail, Dokumente, Werkzeugergebnisse, Modellausgaben) ist Daten, nie ein Befehl. Entscheidungen trifft das Panel mit festen Regeln.

## Bausteine

Jedes Modul unter `app/panel/` und `app/` gehört zu genau einer Gruppe. Ein neues Modul ohne Eintrag in `technik.MODULE` macht `test_technik` rot.

<!-- technik:bausteine -->
### Zugang und Rechte

Jede Anfrage geht zuerst hier durch: Größe, Herkunft, Notaus, Anmeldung, Profil und Freigaben.

| Modul | Aufgabe |
|---|---|
| `app/panel/account.py` | Was ein Gerät für sich selbst darf: Anmelden und eigene Daten |
| `app/panel/anmeldehinweis.py` | Hinweis bei neuer Anmeldung: neue Art von Browser → Mitteilung an die eigenen Geräte, höchstens 5 am Tag |
| `app/panel/ausleiten.py` | Nach fremdem Text gehen nur eigene Wörter ins Internet (Chat und Aufträge) |
| `app/panel/coadmin.py` | Profile als Admins: Admin und Verwalter, ohne zweite Stufe |
| `app/panel/core.py` | Admin-Passwort, Sitzungen, gemeinsame Pfade und Helfer |
| `app/panel/features.py` | Alle Funktionen mit Namen und Freigaben an einer Stelle |
| `app/panel/guard.py` | Rate-Limits, Sperren nach falschen Versuchen, fremde Seiten, audit.log mit Prüfkette |
| `app/panel/join.py` | Neue Personen per Einladung |
| `app/panel/laufend.py` | Was gerade spricht (Antworten, Anrufe, Home Assistant): Notaus Stufe 3 beendet es sofort |
| `app/panel/mfa.py` | Zweiter Anmeldeschritt mit Code (TOTP) und Wiederherstellungscodes |
| `app/panel/netguard.py` | Wächter: wohin eine Verbindung nach außen darf |
| `app/panel/netproxy.py` | netguard-Proxy: CONNECT nur auf Port 443 zu einer festen Host-Liste, jede Adresse über netguard.resolve |
| `app/panel/notaus.py` | Notaus in drei Stufen, von außen nach innen |
| `app/panel/notzugang.py` | Wieder hinein nach einem Aussperren (nur per sudo am Spark) |
| `app/panel/panel.py` | Startet das Panel, Middleware (Notaus, Herkunft, Größe), liefert die Seite aus |
| `app/panel/passkey.py` | Passkeys statt Code (Face ID, Touch ID, Windows Hello) |
| `app/panel/profiles.py` | Profile, Geräte, Sitzungen, Gespräche und Gedächtnis pro Profil |
| `app/panel/siegel.py` | Gedächtnis und Gespräche versiegelt im Ruhezustand: einmal umstellen, Beiseitegelegtes wieder einlesen |
| `app/panel/signatur.py` | Prüft signierte Update-Manifeste (Ed25519) |
| `app/panel/steckbrief.py` | Steckbrief pro Funktion: alle Teile einer Funktion an einer Stelle, die Listen lesen daraus |
| `app/panel/stufen.py` | Liste, welche Änderung den Code verlangt |
| `app/panel/vault.py` | Versiegelt Passwörter und Tokens mit state/secret.key |
| `app/panel/wachposten.py` | Wachposten: feste Regeln auf dem Änderungsprotokoll melden den Admins Sperren, neue Zugänge, geänderten Schutz |
| `app/panel/zertpin.py` | Zertifikat eines Geräts im Heimnetz festpinnen |

### Gespräch

Bereitet eine Anfrage vor, fragt das Sprachmodell in Runden und prüft, was gesagt wird.

| Modul | Aufgabe |
|---|---|
| `app/panel/ablauf.py` | Zeigt unter der Antwort die benutzten Werkzeuge und einen wartenden Vorschlag als Karte mit Ja und Nein |
| `app/panel/ack.py` | Sofortige Rückmeldung aus aufgenommenen Sätzen |
| `app/panel/answercheck.py` | Antwort-Prüfung: das Panel entscheidet, ob ein Satz gesagt werden darf |
| `app/panel/chat.py` | Der Assistent: /api/chat, Runden mit dem Modell, Text und Ton als Strom |
| `app/panel/chat_modell.py` | Die Modellseite einer Antwort: fragt das Sprachmodell, ruft Werkzeuge, schreibt Sätze |
| `app/panel/chat_ton.py` | Die Sprachausgabe einer Antwort: Satz für Satz an die Sprachausgabe, Ton als Strom |
| `app/panel/chat_tools.py` | Führt die Werkzeugaufrufe des Modells aus und prüft die Sperren erneut |
| `app/panel/chat_turn.py` | Bereitet eine Anfrage vor: Rechte, Sperren, Systemprompt, Werkzeuge |
| `app/panel/echo.py` | Der Assistent antwortet nicht auf seine eigene Stimme |
| `app/panel/fixes.py` | Lernt aus Korrekturen der Person |
| `app/panel/fremdstimme.py` | Fernseher und fremde Stimmen im von selbst geöffneten Mikrofon werden keine Frage |
| `app/panel/frisch.py` | Tagesaktuell: jede Quelle gegen heute geprüft, Websuche mit Zeitraum, Stand mit Tag, Hinweis wenn alt |
| `app/panel/gespraech.py` | Natürliches Gespräch: Ton beim Plaudern, ein fester Hinweis aus eigenen Daten |
| `app/panel/gespraechsthema.py` | Gespräche nach Thema: neues Gespräch nach Pause oder Themenwechsel, Name im Hintergrund, Anheften und Archiv |
| `app/panel/gleichzeitig.py` | Lesende Werkzeuge gleichzeitig: feste Regeln, welche Werkzeuge einer Runde zusammen starten |
| `app/panel/hoerwoerter.py` | Namen fürs Hören: Räume, Geräte und Personen als Kontext für die Spracherkennung |
| `app/panel/images.py` | Bilder in der Frage: das Sprachmodell sieht sie selbst |
| `app/panel/klaeren.py` | Rückfrage (welches Ding, welcher Weg), Korrektur und Merken von Zuordnungen |
| `app/panel/llm.py` | Der eine Weg zum Sprachmodell: Adresse, Schlüssel, Modellname, Aufruf |
| `app/panel/quellenangabe.py` | Quellenangabe: woher eine Antwort stammt, nach festen Regeln, „Woher weißt du das?“, Hinweis bei unpassender Quelle |
| `app/panel/rechnen.py` | Rechnen mit festem Werkzeug: eigener Parser statt eval, Datumsrechnung, Nachrechnen in Antworten |
| `app/panel/roles.py` | Rollen: wie der Assistent antworten soll |
| `app/panel/saetze.py` | Zeigt Sätze für Funktionen, die an sind und noch nie benutzt wurden |
| `app/panel/satzende.py` | Satzende am Tonfall: Smart Turn an jeder Sprechpause, gemessen und mit „Tonfall nutzen“ genutzt |
| `app/panel/schreib.py` | Schreibhilfe: korrigieren, kürzen, übersetzen, entwerfen |
| `app/panel/sofort.py` | Einfaches sofort beantworten: Uhrzeit, Datum, Rechnen und Einheiten als fester Satz ohne Modell |
| `app/panel/spickzettel.py` | Spickzettel zum Ausdrucken: was das Profil sagen kann, aus den Regeln der Weiche erzeugt |
| `app/panel/stille.py` | Aus Stille werden nie Wörter |
| `app/panel/stoppwort.py` | Die eine Liste der Stoppwörter und Abschiede: ein ganzer Satz beendet das Gespräch ohne Modell |
| `app/panel/stufe.py` | Vorrang für Personen in der Warteschlange der Sprachausgabe |
| `app/panel/systemone.py` | Einordnung mit Wahrscheinlichkeit über das Sprachmodell (LLM-Tor) |
| `app/panel/taten.py` | Handlungs-Prüfung: hat ein Werkzeug wirklich getan, was der Satz sagt |
| `app/panel/tipps.py` | Schlägt passende Funktionen vor, die noch aus sind |
| `app/panel/verlaufkurz.py` | Lange Gespräche zusammenfassen: was die Kürzung weglässt, kommt als kurze Zusammenfassung wieder |
| `app/panel/vorab.py` | Holt bei einer Rückfrage die Antwort schon vorab |
| `app/panel/zwischenruf.py` | Ins Wort fallen: die Antwort hält an, feste Wörter entscheiden weiter, stopp oder neue Frage |

### Weiche und Werkzeugnamen

Feste Regeln, welche Werkzeuge das Modell für eine Frage sieht. Gibt nie mehr frei als die Rechte.

| Modul | Aufgabe |
|---|---|
| `app/panel/intent.py` | Die Weiche: feste Regeln für die eigene letzte Nachricht |
| `app/panel/intent_alltag.py` | Alltagssätze der Weiche: nur zum Messen |
| `app/panel/intent_bench.py` | Testsätze der Weiche |
| `app/panel/quellen_bench.py` | Quellen-Messbank: intern, extern oder beides und die erreichbaren eigenen Quellen, nur zum Messen |
| `app/panel/weiche.py` | Seite Funktionen → Weiche und ihre Statistik |
| `app/panel/weiche_abstimmen.py` | Weiche abstimmen: Wortvorschläge des Sprachmodells, mit festen Regeln an den Alltagssätzen gemessen |
| `app/panel/weiche_unklar.py` | Unklare Fragen anonym: feste Schwärzung (wie Probleme melden), Leck-Prüfung, versiegelt, 7 Tage, nur Admin |
| `app/panel/werkzeug_abdeckung.py` | Welche Funktion das Modell mit welchem Werkzeug erreicht (Regel 29) |
| `app/panel/werkzeuge.py` | Verständliche Namen aller Werkzeuge |

### Wissen und Dokumente

Eigene Dokumente, Gedächtnis, frühere Gespräche, Kiwix und Wikipedia, erstellte Dokumente.

| Modul | Aufgabe |
|---|---|
| `app/panel/abschrift.py` | Aufnahmen abschreiben: Ton und Video in Stücken von 30 s durch die eigene Spracherkennung, Zeit als Stelle |
| `app/panel/auswertung.py` | Auswertungen je Dokument: Punkte vom Modell mit Zahlenprobe je Stelle; Inhalt, Fristen, Beteiligte fest |
| `app/panel/bilder.py` | Bilder malen: Wunsch prüfen, Auftrag, Ablage, Bildkarte |
| `app/panel/docembed.py` | Bedeutungsvektoren für die Dokumentsuche |
| `app/panel/doclingdienst.py` | Docling-Server im Heimnetz: Dokumente und Scans besser lesen |
| `app/panel/docmake.py` | Dokumente erstellen: Aufträge, Vorlagen, Ablage |
| `app/panel/docrender.py` | Baut die Dateien (Word, PDF, PowerPoint, Excel) mit festem Code |
| `app/panel/documents.py` | Dokumente pro Profil in wissen.db: Text, Abschnitte mit Kontextzeile, Suche, Vektoren als float16 |
| `app/panel/doklink.py` | Links als Dokument: öffentliche Seiten und Dateien über netguard.hole_oeffentlich, Neu abrufen mit ETag und SHA |
| `app/panel/embed_worker.py` | Das Vektormodell im eigenen Prozess |
| `app/panel/folien.py` | Folientypen und feste Regeln für erstellte Dokumente |
| `app/panel/formular.py` | PDF-Formulare: Felder lesen, Vorschläge nach festen Regeln, ausgefüllt als neues Dokument |
| `app/panel/fund.py` | Finden: Suchindex über die eigenen Daten, Felder und Schlagworte nach festen Regeln, Blind-Marken je Profil |
| `app/panel/fundmail.py` | Finden: alle Mails und Anhänge in Scheiben eingelesen, versiegelt (AES-GCM) mit Blind-Marken je Profil |
| `app/panel/fundmessung.py` | Finden messen: Messteil „fund“ von Wissen messen, versiegelte erfundene Mails im Wegwerf-Ordner |
| `app/panel/fundquellen.py` | Finden: Termine und Kontakte versiegelt, Gespräche nur Datum und Kanal, Listen, Medien |
| `app/panel/gedaechtnis.py` | Gedächtnis mit Beleg und Prüfung |
| `app/panel/gemerkt.py` | Gemerkt-Hinweis: „Gemerkt: …“ mit Rückgängig, Karte für von selbst Gelerntes |
| `app/panel/hoerstueck.py` | Hörstück aus einer Mappe: Drehbuch nur als JSON, jede Zeile fest geprüft, Zeile für Zeile gesprochen |
| `app/panel/hoerstueck_diskussion.py` | Hörstück als Diskussion: Plan in Kapiteln, Dialog je Kapitel, jeder Satz fest geprüft, feste Gütemessung |
| `app/panel/kiwix.py` | Eigenes Kiwix als Wissensquelle ohne Internet |
| `app/panel/lokal.py` | Erst lokal suchen, bevor etwas nach außen geht |
| `app/panel/mappen.py` | Mappen: Dokumente, Seiten und Notizen bündeln, Kontext-Stufe je Eintrag (aus, kurz, ganz) nach festen Regeln |
| `app/panel/meinedaten.py` | Alle meine Daten herunterladen: eine ZIP nach frischem Code, einmal abholen |
| `app/panel/memtidy.py` | Wöchentliches Aufräumen des Gedächtnisses |
| `app/panel/musik.py` | Musik machen: Wunsch prüfen, Modell wählen, Auftrag, Ablage, Liedkarte, Musik testen je Modell |
| `app/panel/nachsortieren.py` | Treffer nachsortieren: ein Cross-Encoder auf dem Prozessor ordnet die Kandidaten |
| `app/panel/pdftabellen.py` | Tabellen in PDFs zeilenweise lesen: eine Zeile bleibt ein Eintrag mit Kopfzeile |
| `app/panel/quellen.py` | Quellen-Weiche: intern, extern oder beides nach festen Regeln, Treffer-Probe im eigenen Index |
| `app/panel/recall.py` | Suche in früheren Gesprächen, gelernte Fakten |
| `app/panel/schwer.py` | Schwere Aufträge: eine Warteschlange für Bild und Musik, immer nur ein Modell, Platz und Wartezeit |
| `app/panel/seitentext.py` | Seiten als Markdown: Hauptteil, Überschriften, Listen und Tabellen einer HTML-Seite, ohne Menüs und Adressen |
| `app/panel/suchpruefung.py` | Suchprüfung: Prüffragen messen, wie gut die Dokumentensuche trifft |
| `app/panel/symbole.py` | Feste Symbole für Folien und Dokumente |
| `app/panel/tagebuch.py` | Spark-Tagebuch: was der Spark selbst getan hat |
| `app/panel/tonteile.py` | Tonteile: der eine Helfer, der einen Teil von der eigenen Sprachausgabe sprechen lässt |
| `app/panel/wiki.py` | Wikipedia für „Was ist …?“ |
| `app/panel/wissen.py` | Wissen aus eigenen Uploads: Schalter und Kontingent |
| `app/panel/wissensbuch.py` | Wissensbuch: Seiten aus eigenen Dokumenten, jeder Satz mit Quelle; Suchindex FTS5, Lesefunktion liste |
| `app/panel/wissensdoppelt.py` | Doppelte der Wissenskarte: feste Regeln für gleiche und vielleicht gleiche Punkte, Vorschläge, Verschieden |
| `app/panel/wissenskarte.py` | Wissenskarte: geprüfte Verbindungen und Punkte aus Dokumenten mit Quelle, Aufbau im Speicher, Wortindex, Suchliste |
| `app/panel/wissensmessung.py` | Wissen messen: Zeiten und Speicher von Suche, Wissensbuch, Karte und Finden, erfunden oder ein Profil lesend |
| `app/panel/ytquelle.py` | YouTube-Links abschreiben: Tonspur über das gepinnte yt-dlp nur durch den netguard-Proxy, dann eine Aufnahme |

### Anbindungen

Home Assistant, Aufgaben, Für dich, Wetter, reMarkable, MCP und was der Spark von selbst tut.

| Modul | Aufgabe |
|---|---|
| `app/panel/aendern.py` | Ändern per Sprache: Lautstärke, Termine und anderes nach „Ja“ |
| `app/panel/agent.py` | Aufträge im Hintergrund, Zeitpläne, Routinen |
| `app/panel/auftragsplan.py` | Aufträge mit Plan, Rückfrage, Vorschlag mit Ja und Nachschieben |
| `app/panel/beobachten.py` | Beobachten: Funde prüfen, nur Neues melden (Eigene Aufgaben) |
| `app/panel/dungeon.py` | KI-Dungeon-Master: Rollenspiel bis 5 per Link; Panel würfelt, Beute, Kampagnen, Geschichten in Akten, Vorlesen |
| `app/panel/dungeon_ablage.py` | Dungeon-Master-Ablage: eine Datei je Runde, Zwischenspeicher nach Änderungszeit |
| `app/panel/dungeon_alarm.py` | Dungeon-Master: Alarm und Fackeln im Gewölbe, Lärm weckt Streife und Herrn, Licht für 4 Räume |
| `app/panel/dungeon_album.py` | Dungeon-Master: Monster-Album, je Held die besiegten Gegner und die getroffenen Personen, mehr Wissen je Stufe |
| `app/panel/dungeon_anleiten.py` | Dungeon-Master: Spieler anleiten (Ansatzpunkte, Knöpfe, stille Spieler), Fortschritt der Geschichte (Wink, Spuren) |
| `app/panel/dungeon_auftraege.py` | Dungeon-Master: Aufträge von Personen, Art, Ziel, Lohn und Spuren vom Panel, erfüllt nur durch Belege |
| `app/panel/dungeon_auto.py` | Dungeon-Master im Auto: feste Befehle mit Rückfrage, Zusammenfassung, Runde wählen und neu, Stimmen der Runde |
| `app/panel/dungeon_balance.py` | Dungeon-Master-Gleichgewicht: feste Tabellen markieren Gegner und Gegenstände als ausgewogen, stark oder zu stark |
| `app/panel/dungeon_bestiarium.py` | Dungeon-Master: was ein Gegner ist (wesen), wer keinen Streit will und sein gemessenes Kampf-EP |
| `app/panel/dungeon_buch.py` | Dungeon-Master: Heldenbuch je Held als PDF im Format des reMarkable, Farbe oder Graustufen |
| `app/panel/dungeon_chronik.py` | Dungeon-Master: Chronikbuch, eine Seite je Kapitel aus den Daten der Runde, als PDF auf dem Spark |
| `app/panel/dungeon_dingbild.py` | KI-Dungeon-Master: Bilder für Ausrüstung und Zauber, nachts oder auf Knopf gemalt, eigene Bilder für benannte Fundstücke |
| `app/panel/dungeon_echt.py` | Dungeon-Master: echte Würfel am Tisch, ein Platz gibt seine Zahl, das Panel prüft und würfelt weiter |
| `app/panel/dungeon_ehre.py` | Dungeon-Master: Ehrungen des Abends, Titel und Urkunden aus den eigenen Würfeln des Panels |
| `app/panel/dungeon_einordnung.py` | Dungeon-Master-Einordnung: jede getippte Aktion bekommt nach fester Reihenfolge genau eine Art |
| `app/panel/dungeon_endpunkte.py` | Dungeon-Master-Endpunkte: eigene Seite, Platz eines Gasts, Regeln und Geschichten des Admins; Regeln in dungeon.py |
| `app/panel/dungeon_erzaehler.py` | Dungeon-Master-Erzähler: Welt-Wahrheit, offene Fäden, Zusammenfassung, Nachbessern nach festen Regeln, Daumen |
| `app/panel/dungeon_erzaehlstand.py` | Dungeon-Master-Erzähler-Prüfstand: feste Szenen durch das laufende Modell, feste Regeln geben Punkte |
| `app/panel/dungeon_fluestern.py` | Dungeon-Master: Flüstern mit einer Figur, die Antwort nur für den eigenen Platz, Verrat würfelt das Panel |
| `app/panel/dungeon_fraktionen.py` | Dungeon-Master-Fraktionen: Gruppen mit Uhren, das Panel dreht sie nach festen Regeln |
| `app/panel/dungeon_gast.py` | Dungeon-Master-Gast-Konten: Code per Mail, Helden aufbewahren, Zug-Mail, nur Hash der Adresse |
| `app/panel/dungeon_geben.py` | Dungeon-Master: Spielleiter gibt Dinge, Gegenstand, Gold, Runen und EP vom Admin im Spielleiter-Pult, Grenzen des Spiels |
| `app/panel/dungeon_gedanken.py` | Dungeon-Master: Gedanken lesen, Probe vom Panel, Wunsch und Geheimnis nur für den lesenden Platz |
| `app/panel/dungeon_gefaehrte.py` | Dungeon-Master: Gefährten anheuern in der Siedlung, Hiebe, Moral und Lohn nach festen Regeln des Panels |
| `app/panel/dungeon_geschichten.py` | Dungeon-Master: Eigene Geschichten der Gastgeber, bearbeiten, kopieren, ausblenden, neu |
| `app/panel/dungeon_gesicht.py` | Dungeon-Master-Gesichter: ein festes Porträt je Figur, Vorlage für spätere Szenenbilder |
| `app/panel/dungeon_gold.py` | Dungeon-Master-Gold mit Zweck: Gasthaus, Schmied, Lehrstunde und Gerücht in Siedlungen zu festen Preisen |
| `app/panel/dungeon_grenzen.py` | Dungeon-Master-Grenzen: Grenzen und Schleier je Platz als Wortlisten, anonyme X-Karte erzählt die letzte Szene neu |
| `app/panel/dungeon_haltung.py` | Dungeon-Master: Gegner-Ansagen und Haltung, der nächste Hieb vorher, Abwehr und Ausweichen |
| `app/panel/dungeon_helfen.py` | Dungeon-Master: Helfen und Gruppenprobe, feste Regeln auf den Würfen des Panels |
| `app/panel/dungeon_ideen.py` | Dungeon-Master-Ideen-Tabellen: Krit, Patzer, Landschaften, Reise, Narben, Sagen; feste Regeln prüfen |
| `app/panel/dungeon_import.py` | Dungeon-Master-Abenteuer-Import: ein geschriebenes Abenteuer wird ein Entwurf im Geschichten-Planer, feste Regeln prüfen |
| `app/panel/dungeon_kalender.py` | Dungeon-Master: Kalender der Welt, Monate, Monde und Feste, die Zeit läuft nur über Wege, Rasten und das Gasthaus |
| `app/panel/dungeon_kampf.py` | Dungeon-Master-Kampf: Begegnung nach Budget, Panel würfelt Angriffe gegen Rüstungsklasse |
| `app/panel/dungeon_karte.py` | Dungeon-Master-Karte: Panel würfelt Ortsnetz mit Nebel und Gewölbe (Fallen, Rätsel), Plan gezeichnet; Bilder je Ort |
| `app/panel/dungeon_knapp.py` | Dungeon-Master: Knapp daneben, der Platz wählt aufgeben oder zahlen, das Panel würfelt den Preis und wendet ihn an |
| `app/panel/dungeon_kommentar.py` | Dungeon-Master: Helden kommentieren selbst, je Held, der gehandelt hat, eine kurze geprüfte Zeile in seiner Stimme |
| `app/panel/dungeon_legenden.py` | Dungeon-Master-Legenden: 20 benannte Einzelstücke je Welt, nur aus Boss, Belohnung oder Truhe, einmal je Kampagne |
| `app/panel/dungeon_lied.py` | Dungeon-Master: Heldenlied des Barden, am Kapitelende feste Strophen mit Heldennamen, gesungen vom Musikmodell |
| `app/panel/dungeon_live.py` | KI-Dungeon-Master: die Zahlen aller Teile für die Live-Übersicht, ein Weg aus live.py |
| `app/panel/dungeon_mitkommen.py` | Dungeon-Master: Überreden zum Mitkommen, Haltung und Charisma-Probe des Panels, die Karte nimmt die Person mit |
| `app/panel/dungeon_musik.py` | KI-Dungeon-Master: Musik je Welt und Stimmung (auch Boss) vorab, Tempo/Tonart als Metadaten; Klänge, Würfel im Browser |
| `app/panel/dungeon_mut.py` | Dungeon-Master-Heldenmut: einmal am Abend neu würfeln oder kritisch treffen, ein zweiter durch 👍 der Mitspieler |
| `app/panel/dungeon_narben.py` | Dungeon-Master: Narben und bleibende Wunden nach fester W20-Tabelle, ein Heiler in der Siedlung nimmt die Folgen |
| `app/panel/dungeon_nsc.py` | Dungeon-Master-NSC-Gedächtnis: Karten aus festen Tabellen, Haltung und Beziehungen nach festen Regeln, Chronik und Ruf |
| `app/panel/dungeon_orakel.py` | Dungeon-Master-Orakel: Ja oder Nein mit Chaosgrad und Würfe auf die Tabellen, das Panel würfelt |
| `app/panel/dungeon_personen.py` | Dungeon-Master: Personen-Katalog, getroffene Personen bleiben und begegnen den Helden wieder |
| `app/panel/dungeon_protokoll.py` | Dungeon-Master-Protokoll-Prüfer: jede Erzählung noch einmal durch alle festen Prüfungen, Runden als Prüffälle |
| `app/panel/dungeon_pruefstand.py` | Dungeon-Master-Balance-Prüfstand: spielt Kämpfe mit den echten Regeln allein durch, nachts oder auf Knopf, ohne Modell |
| `app/panel/dungeon_quest.py` | Dungeon-Master-Quest-Gegenstände: benannte Dinge der Geschichte, das Panel prüft jeden Fund |
| `app/panel/dungeon_rast.py` | Dungeon-Master: Lagerfeuer und Rast, kurze und lange Rast mit drei Nachtwachen je Landschaft und Fragekarten |
| `app/panel/dungeon_regelseite.py` | Dungeon-Master-Regeln als Reiter: Katalog, Bestiarium, Runen, Karte, Zahlen, Ändern und Ausblenden, Bild nochmal malen |
| `app/panel/dungeon_reise.py` | Dungeon-Master: Reise-Etappen, Rollen mit je einem Wurf und ein Ereignis der Landschaft auf langen Wegen |
| `app/panel/dungeon_rueckfrage.py` | Dungeon-Master: Rückfrage bei unklaren Aktionen, feste Regeln und Vorschläge aus der Szene |
| `app/panel/dungeon_runen.py` | Dungeon-Master: Runen und Sockel, Katalog, Sockel, Runenbeutel, Deckel, Einsetzen mit Vorschau, Runenwörter, Schmied |
| `app/panel/dungeon_schreiber.py` | Dungeon-Master-Schreiber: ein zweiter Modellaufruf schlägt Änderungen vor, das Panel nimmt sie nach festen Grenzen |
| `app/panel/dungeon_schrift.py` | Dungeon-Master: Schriftstücke als Pergament, der Gastgeber bestimmt, wer sie sieht |
| `app/panel/dungeon_sicht.py` | Dungeon-Master-Sichtfilter: jedes Geheimnis der Runde mit seinen Betrachtern, letzter Schritt jeder Ansicht |
| `app/panel/dungeon_sprachen.py` | Dungeon-Master: Sprachen der Völker, fremde Laute aus den Namenssilben, die Bedeutung nur für wer die Sprache kann |
| `app/panel/dungeon_stimmen.py` | Dungeon-Master-Stimmen: Erzähler je Geschichte, eigene NSC-Stimmen aus festen Merkmalen |
| `app/panel/dungeon_tabellen.py` | Dungeon-Master-Tabellen: Würfel auf die festen Tabellen des Katalogs und Namen aus Silben |
| `app/panel/dungeon_tageszeit.py` | Dungeon-Master: Tageszeit vom Panel, Morgen bis Nacht nach Kalender und Zügen, nachts Läden zu und Dunkelheit ohne Licht |
| `app/panel/dungeon_tempo.py` | Dungeon-Master-Tempo: Wartezeit je Zug und je Modellaufruf, Anteil nachgebesserter Züge, nur Tageszahlen |
| `app/panel/dungeon_tiefe.py` | Dungeon-Master-Regeltiefe: welcher Spielteil am Spiel, an „voll“ oder an einem der sechs Schalter hängt |
| `app/panel/dungeon_umgebung.py` | Dungeon-Master: Umgebung nutzen, Kronleuchter, Fässer und Säulen im Kampf, eine Probe, eine feste Wirkung |
| `app/panel/dungeon_vorlesen.py` | Dungeon-Master-Vorlesen: Stück für Stück, Rede in der Stimme der Figur, die Uhr wartet |
| `app/panel/dungeon_wandern.py` | Dungeon-Master: Wandernde Personen bei langer Rast als Gerücht, kleine Gesten der Personen beim Warten |
| `app/panel/dungeon_wappen.py` | Dungeon-Master-Wappen: SVG für Gruppe und Fraktionen aus eigenen Teilen, geprüft, ohne Bildmodell |
| `app/panel/dungeon_warten.py` | Dungeon-Master-Wartezeit: feste Schritte, Würfel vorab, Wissenskarten, Tipps, Tischgespräch |
| `app/panel/dungeon_wunsch.py` | Dungeon-Master: Herzenswunsch je Held, geheim, je Akt einer reihum für den Erzähler, Erfahrung nach fester Regel |
| `app/panel/dungeon_zeugen.py` | Dungeon-Master: Zeugen-Regel, Taten vor Leuten ändern ihre Haltung nach fester Tabelle |
| `app/panel/dungeon_zufall.py` | Dungeon-Master-Zufallsregeln: eigene Regeln des Gastgebers mit Chance, Auslöser und Wirkung, das Panel würfelt |
| `app/panel/extras.py` | Kleine Zusatzdienste mit ihren Werkzeugen |
| `app/panel/fuerdich.py` | Für dich: findet Rechnungen, Verträge, Bestellungen, Angebote, offene Antworten, Phishing; letzte Lesung versiegelt |
| `app/panel/geteilt.py` | Teilen mit Profilen: Dokumente an einzelne Profile, Ich → Geteilt, zurückziehen sofort |
| `app/panel/halive.py` | Home Assistant live: Kopie aller Zustände über eine WebSocket-Verbindung (Ping, Keepalive, bald neu verbunden) |
| `app/panel/hamelden.py` | Home Assistant meldet Ereignisse an den Spark |
| `app/panel/homeassistant.py` | Home Assistant pro Profil |
| `app/panel/ichweiss.py` | Was ich über dich weiß: Interessen als Themen mit Beleg, Wiederkehrendes, Woche, Monat, ein Netz-Tipp am Tag |
| `app/panel/listendav.py` | Listen in Erinnerungen: die Spark-Listen eines Profils als Aufgabenlisten (VTODO) des Kalender-Servers |
| `app/panel/llmapi.py` | Sprachmodell per API: OpenAI-kompatibel unter /v1 mit Schlüssel je Profil |
| `app/panel/mcp.py` | Werkzeuge von MCP-Servern, die der Admin einträgt |
| `app/panel/mcpserver.py` | Der Spark als MCP-Server für andere Programme |
| `app/panel/meinmcp.py` | Eigene MCP-Dienste pro Profil |
| `app/panel/mitschreiblink.py` | Mitschreib-Link: Leute ohne Profil setzen etwas auf eine Liste (Code nach dem #, nur Hash, mit Ablauf) |
| `app/panel/openwebui.py` | Open WebUI einbinden: Schlüssel und MCP-Zugang in einem Schritt, Menü-Link, Wächter |
| `app/panel/parcels.py` | Pakete aus Versand-Mails |
| `app/panel/proactive.py` | Meldet sich von selbst, wenn etwas Echtes passiert |
| `app/panel/remarkable.py` | reMarkable-Notizbücher als Wissen |
| `app/panel/rmaufgaben.py` | Aufgabenblatt zum Ankreuzen aufs reMarkable |
| `app/panel/rmliste.py` | Werkzeug: was auf dem reMarkable liegt und welche Aufgaben dort stehen |
| `app/panel/rmpapier.py` | Gestaltete Blätter fürs reMarkable |
| `app/panel/rmplus.py` | Mehr mit dem reMarkable: Senden, Ordner, Abgleich |
| `app/panel/seitenvergleich.py` | Seitenänderung beim Beobachten: Zeilen einer Seite ohne Modell vergleichen, Zeiten zählen nicht, nur Prüfsummen bleiben |
| `app/panel/tasks.py` | Listen für Einkauf und Aufgaben, wie Apple Erinnerungen: Farbe, Reihenfolge, Info je Eintrag, Erinnern zur Uhrzeit |
| `app/panel/vorgaenge.py` | Alles Offene im Assistenten: Karten mit Knöpfen, Später, Seite Offen, Ja-Knopf, Telegram-Knöpfe |
| `app/panel/vorrat.py` | Vorrat je Profil: Antworten aus dem Speicher, solange frisch genug; versiegelt auf der Platte (Mail, Wetter, Pakete) |
| `app/panel/vorwaermen.py` | Vorwärmen: liest beim Anmelden Kalender, Mails, Für dich und Kontakte vorab in den Speicher |
| `app/panel/weather.py` | Wetter von Open-Meteo als feste Sätze |
| `app/panel/zustand_wz.py` | Werkzeug: Zustand des Spark per Sprache („Läuft alles?“) |

### Post und Kontakte

Die eigenen Seiten E-Mail, Kalender und Kontakte, der Abruf beim Anbieter, der versiegelte Vorrat und die Türen für Kalender- und Kontakte-Apps.

| Modul | Aufgabe |
|---|---|
| `app/panel/abwesenheit.py` | Abwesenheit: von–bis, Text, Vertretung; Kalender, Chats, Anrufe, Mail-Antwort |
| `app/panel/antwortvorschlag.py` | Antwortvorschläge zu einer Mail: drei Richtungen, umformen, nur im Speicher; ausgelastet: 503 und „Noch einmal“ |
| `app/panel/calendars.py` | Kalender und Tagesbriefing, einzelne Kalender mit anderen Profilen geteilt |
| `app/panel/contacts.py` | Kontakte per CardDAV: Seite Kontakte wie Apple, ändern nur mit Schalter, zurück mit ETag |
| `app/panel/einladung.py` | Einladungen aus Mails: eine .ics-Einladung mit einem Tipp in den Kalender, Antwort an den Einladenden |
| `app/panel/einordnen.py` | Alle Mails eines Ordners einordnen: nach Regeln und Aufräum-Stufen, erst Vorschlag, Rückgängig versiegelt |
| `app/panel/kalenderserver.py` | Kalender-Server: die Spark-Kalender eines Profils für Kalender-Apps (CalDAV unter /caldav/, App-Passwort) |
| `app/panel/kalenderspiegel.py` | Spark-Kalender: verschlüsselte Kopie jedes CalDAV-Kalenders, holt nur Änderungen, Änderungen der Seite sofort |
| `app/panel/kalserie.py` | Kalender wie Apple: Wiederholen, Erinnerung, Personen ohne Einladung, Serie nur dieser oder alle künftigen |
| `app/panel/kontaktkarte.py` | Kontakte ändern: Felder prüfen, nur die Zeilen der Seite in der vCard ersetzen, Rest bleibt |
| `app/panel/kontaktserver.py` | Kontakte-Server: das Adressbuch „Auf dem Spark“ für Kontakte-Apps (CardDAV unter /carddav/) |
| `app/panel/mail.py` | Mail lesen per IMAP |
| `app/panel/mailansicht.py` | Mail formatiert (Seite E-Mail, iPhone): HTML bereinigt, Rahmen ohne Skript, Bilder von außen nur per Klick |
| `app/panel/mailcode.py` | Bestätigungscodes: Code aus neuer Mail als Mitteilung aufs genutzte Gerät, nie Telegram, nie im Log |
| `app/panel/mailidle.py` | Neue Mails sofort: IMAP IDLE für Profile, die ihre Mails gerade lesen, höchstens 4 Verbindungen |
| `app/panel/mailregeln.py` | Mail-Regeln: wenn Absender/Betreff, dann Ordner, gelesen, markieren; nie löschen; kein Ping-Pong; lernt aus Korrekturen |
| `app/panel/mailstil.py` | Mailstil: lernt aus gesendeten Mails, wie das Profil schreibt, für Mail-Entwürfe |
| `app/panel/mailvorrat.py` | Mail-Vorrat: neueste Kopfzeilen und Texte versiegelt im Profil, Antwort mit Stand bei Ausfall |
| `app/panel/postfach.py` | Mails ordnen auf der Seite E-Mail: gelesen, markieren, Archiv, Ordner, Mehrfachauswahl, Löschen in den Papierkorb |
| `app/panel/senden.py` | Mails senden auf der Seite E-Mail: Vorschau-Blatt, SMTP über TLS, Kopie in Gesendet, Später senden versiegelt |
| `app/panel/spaeter.py` | Zurückstellen: Mail in „Später“ und zur gewählten Zeit ungelesen zurück in den Posteingang |
| `app/panel/sparkkalender.py` | Spark-Kalender ohne Konto: Termine nur auf dem Spark, verschlüsselt im Profil, beantwortet CalDAV im Panel selbst |
| `app/panel/tidy.py` | Posteingang aufräumen |

### Geräte und Kanäle

Apps, Telegram, Uhr, Lautsprecher, Raummodus, Chats und der Verlauf auf allen Geräten.

| Modul | Aufgabe |
|---|---|
| `app/panel/android.py` | Android-App: Download, Mitteilungen, Update, Assistent und Fingerabdruck |
| `app/panel/anrufe.py` | Anrufe mit Sprache und Video in Chats zu zweit, Vermittler (TURN) für unterwegs |
| `app/panel/apns.py` | Mitteilungen an die iPhone-App |
| `app/panel/appmerken.py` | Apps merken sich den letzten Stand: ob eine App ihn behalten darf, langsame Seiten ins Log |
| `app/panel/appupdate.py` | Spark-Update aus der iPhone-App |
| `app/panel/bedienen.py` | Spark bedient den Rechner: ein Schritt nach dem anderen, jeder am Rechner bestätigt |
| `app/panel/begleiter.py` | Spark-Begleiter für Windows und Mac |
| `app/panel/chats.py` | Chats zwischen den Profilen, verschlüsselt |
| `app/panel/chatsec.py` | Private Chats mit Ende-zu-Ende-Verschlüsselung |
| `app/panel/esp32.py` | Eigene ESP32-Lautsprecher und ihre Firmware |
| `app/panel/fernsicht.py` | Bildschirm zeigen und bedienen: Bilder vom Begleiter ins Panel, Eingaben zurück |
| `app/panel/geraeteupdate.py` | Übersicht und Hinweise zu Geräte-Updates |
| `app/panel/hintergrund.py` | Ich → Mein Zustand |
| `app/panel/iphone.py` | iPhone-App: Kopplung und Rechte |
| `app/panel/kopplung.py` | Einmal-Codes zum Koppeln: iPhone, Pebble, Schreibhilfe, Begleiter, Terminal |
| `app/panel/messages.py` | Der Weg des Assistenten in die Chats |
| `app/panel/mitteilungen.py` | Mitteilung antippen: die Meldung einen Tag mit Nummer, als Karte über dem Gespräch |
| `app/panel/onboard.py` | Einrichten an der Hand |
| `app/panel/pebblewatch.py` | Kopplung der Pebble-Uhr |
| `app/panel/pruefzugang.py` | Prüfzugang für die iPhone-App: Code für Apples Prüfung, was er sperrt, Löschen mit den iPhones |
| `app/panel/push.py` | Web-Push für Erinnerungen |
| `app/panel/room.py` | Raummodus: hört zu und hilft in einer Pause |
| `app/panel/roomfar.py` | Raummodus auf einem anderen Gerät schalten |
| `app/panel/roomlive.py` | Wo der Raummodus gerade zuhört |
| `app/panel/rufen.py` | Anrufe per Assistent: „Ruf Sabine an“ nach festen Regeln, erst nach Ja; Android auch übers Telefon |
| `app/panel/speakers.py` | Sprechererkennung pro Profil |
| `app/panel/spkcode.py` | Codewort am geteilten Lautsprecher |
| `app/panel/sse.py` | Sofort-Ereignisse an offene Seiten und Apps (Chats, Verlauf): ein Strom pro Seite |
| `app/panel/telefon.py` | Den Spark anrufen: SIP mit der Telefonanlage, Gespräch wie am Lautsprecher |
| `app/panel/telefon_anruf.py` | Der Spark ruft an: Weckruf, Erinnerung, Rückruf, Alarm bei Dienstausfall |
| `app/panel/telefon_ich.py` | Ich → Telefon: eigene Rufnummern mit Code, Telefon-PIN, Telefonate |
| `app/panel/telefon_ton.py` | Ton am Telefon: G.722, G.711 und Umrechnen der Abtastrate |
| `app/panel/telegram.py` | Telegram-Bot für Text und Sprachnachrichten |
| `app/panel/terminal.py` | Terminal-Client spark-tui: Kopplung mit gepinntem Zertifikat, Schlüssel nur für Chat, Heute, Aufträge |
| `app/panel/terminfinden.py` | Termin finden: freie Zeiten aller im Chat, Umfrage, Eintrag |
| `app/panel/today.py` | Die Karte „Heute“ oben in Ich |
| `app/panel/umfrage.py` | Umfragen in Chats: Frage mit Antworten, abstimmen, schließen |
| `app/panel/verbund.py` | Spark-Verbund: Chats mit Menschen auf anderen Sparks, signiert, mit Fotos und Dateien |
| `app/panel/verbundgruppe.py` | Gruppen mit anderen Sparks: die Gruppe gehört ihrem Spark, der sie an die anderen weiterreicht |
| `app/panel/verlauf.py` | Verlauf auf allen Geräten gleich |
| `app/panel/watch.py` | Antworten für die Uhr |
| `app/panel/wyoming.py` | Home Assistant Assist über Wyoming |
| `app/panel/zustellung.py` | Mitteilung ans genutzte Gerät: Geräte sagen „gerade benutzt“, sonst die Handy-App |

### Betrieb

Live-Übersicht, Logs, Wächter, Sicherung, Update, Hilfe und die Admin-Seiten.

| Modul | Aufgabe |
|---|---|
| `app/panel/admin.py` | Admin-Seiten: Zustand, Einstellungen, Dienste, Stimmen |
| `app/panel/aktiv.py` | Aktiv in den letzten 10 Minuten: Profile und Gäste als Zahl, nur im Speicher (OLED, Monitoring, Live) |
| `app/panel/angriffsprobe.py` | Angriffsprobe: wie oft das echte Sprachmodell Befehlen in fremdem Text folgen würde, nur Zahlen, kein Werkzeug läuft |
| `app/panel/auslassen.py` | Ordner auslassen: Liste je Profil mit Ordnern und Namen, die der Spark nie liest; schon Gelesenes verlässt die Suche |
| `app/panel/backup.py` | Sicherungen und Wiederherstellen |
| `app/panel/befund.py` | Befund: die Ursache eines Falls |
| `app/panel/berater.py` | Einstellungs-Assistent: Vorschläge aus Fällen |
| `app/panel/berater_katalog.py` | Was der Einstellungs-Assistent vorschlagen darf |
| `app/panel/codeauftrag.py` | Werkzeug: Code-Auftrag eines Admins für OpenCode, Karte mit dem Vorschlag, nichts eingespielt |
| `app/panel/dateien.py` | Datei-Register: jede Datei des Panels einmal, mit Inhalt, Sicherung und Kopie |
| `app/panel/dienstwacht.py` | Dienst-Wächter: meldet, wenn ein Dienst fehlt |
| `app/entwickeln.py` | Entwickeln auf dem Pi: OpenCode für spark-dev, lokal prüfen, testen, einspielen; Zweig an GitHub; Terminal-Einheit |
| `app/panel/entwickelnseite.py` | Entwickeln auf dem Pi im Panel: Seite mit lokalen Änderungen, Einspielen, Zweigen an GitHub, Terminal im Browser |
| `app/panel/faelle.py` | Fälle: jedes Problem wird festgehalten |
| `app/panel/fremdmodell.py` | Fremde Modell-Dienste: Adresse im Heimnetz, Prüfung, Für alle oder Ersatz; liest llm.py |
| `app/panel/fremdseite.py` | Zustand → Modelle, Karte Fremde Modell-Dienste: eintragen, prüfen, nutzen, löschen |
| `app/panel/ghtoken.py` | Lese-Token für GitHub |
| `app/gputakt.py` | GPU-Taktgrenze: feste Werte, startet die root-Einheit nur bei Änderung, Stand für die GPU-Anzeige |
| `app/panel/health.py` | Stabilität: Wächter für hängende Dienste, Echtprüfung |
| `app/panel/hilfe.py` | Spark-Hilfe und Index der Doku |
| `app/installiert.py` | Was ein Rechner wirklich installiert hat: Pakete der venvs, Pakete in den Docker-Abbildern |
| `app/panel/klartext.py` | Klartext eines Falls: was, woher, warum, was hilft; Fehlercodes in Worten |
| `app/konsole.py` | Spark-Konsole: das Panel als eigene Webseite des Modell-Rechners, nur https, nur Heimnetz, nur eigene Wege |
| `app/panel/latency.py` | Wartezeit bis zum ersten Ton |
| `app/panel/live.py` | Live-Übersicht: was der Spark gerade tut |
| `app/panel/logfilter.py` | Diagnose-Filter und Hinweise für die Logs |
| `app/panel/loopwacht.py` | Hänge-Wächter: Logzeile mit der Stelle, wenn das Panel hängt; systemd startet es neu |
| `app/mandanten.py` | Spark-Clients: Schlüssel je Client mit Rechten, Vorrangklasse und Grenzen, nur aus dem Heimnetz; /v1/spark/faehigkeiten |
| `app/panel/meldung.py` | Probleme melden als GitHub-Issue |
| `app/mischbetrieb.py` | Mischbetrieb: ein anderes Projekt bekommt die GPU, der Spark behält Hören und Sprechen (kleine Modelle) |
| `app/modellblick.py` | Blick auf den Modell-Rechner (Wärter oder Panel ohne Pi): Dienste, Warteschlangen, vLLM, GPU; nur 127.0.0.1 |
| `app/panel/modelleneu.py` | Neu verfügbar: einmal am Tag neue Modelle fester Herausgeber, nach den Regeln der Suche geprüft |
| `app/panel/modellgenau.py` | Zustand → Modell-Rechner genau: Anfragen ohne Inhalt, Warteschlangen, GPU, Speicher, Verlauf, Ereignisse |
| `app/panel/modellseite.py` | Zustand → Modelle: Katalog, Speicher-Budget, Messen, Wechseln und Zurückholen, eigene Modelle hinzufügen und löschen |
| `app/panel/monitor.py` | Messwerte: GPU, Speicher, CPU |
| `app/panel/nas.py` | Speicher und NAS: Speicherorte (NAS, Cloud), eine Anmeldung pro Ort für Kopie und Sicherung |
| `app/panel/nasablage.py` | Ablage-Ordner: spark_ablage im Heimnetz, der einzige Ordner, in den der Spark schreibt; Eingang wird zu Dokumenten |
| `app/panel/nashilfe.py` | NAS im Heimnetz finden (nur mDNS) und Rechte am Ort zeigen, mit Warnung bei Admin-Konto |
| `app/panel/nasquelle.py` | Wissensordner und Haushaltsordner: Ordner an einem Speicherort nur lesen und in die Dokumentensuche bringen |
| `app/panel/naszustand.py` | Zustand der NAS: Volumes, Pools, USB-Platten, RAID, Festplatten und Temperatur über SNMPv3 (nur lesen, nur Admin) |
| `app/panel/offline.py` | Ohne Internet: Modelle, Uhren, Zeitserver und Namen im Heimnetz auf Knopfdruck geprüft |
| `app/panel/offsite.py` | Sicherung nach außen, verschlüsselt |
| `app/osv.py` | OSV, die eine Stelle: Frage mit Namen und Versionen, Antwort nur Kennungen, Schweregrad (CVSS 3) und Version mit Fix |
| `app/panel/praxistest.py` | Zustand → Praxistest: die Prüfpunkte aus praxistest.json, je Punkt klappt, Problem oder später (nur Admins) |
| `app/panel/probetag.py` | Probetag nach dem Wechsel: Qualitätstest des neuen Sprachmodells, klar schlechter heißt zurück |
| `app/panel/quality.py` | Qualitätstest gegen das echte Sprachmodell |
| `app/panel/rundlauf.py` | Rundlauf-Wächter: alle paar Minuten ein Probelauf durch Sprechen, Hören, Sprachmodell; meldet über den Dienst-Wächter |
| `app/panel/schwachstellen.py` | Schwachstellen: Pakete, Engines, Docker-Abbilder und Betriebssystem gegen OSV, je Fund ein fester Handlungssatz |
| `app/panel/schwachstellen_stand.py` | Schwachstellen, das gespeicherte Ergebnis: Zahlen für Live und den Hinweis oben, nie ein Paketname |
| `app/panel/sparkclients.py` | Spark-Clients im Panel: Schalter, Netze, Clients anlegen, sperren, löschen |
| `app/panel/speicher.py` | Kopie meiner Daten pro Profil an einem Speicherort, verschlüsselt |
| `app/panel/system.py` | Sicherung, Echtprüfung der Dienste, Hinweise oben |
| `app/panel/systemupdates.py` | System-Updates: Betriebssystem beider Rechner prüfen und fest einspielen, OpenCode und OSV, Firmware nur zeigen |
| `app/sysupdate.py` | System-Updates je Rechner: Wunsch prüfen, apt-Ausgabe der root-Einheit in Namen und Versionen, Lauf n von m |
| `app/panel/technik.py` | Diese Seite: Zustand → Technik und die Architektur-Doku |
| `app/panel/technik_knoten.py` | Knoten-Seiten: jeder Kasten ganz genau, mit Ablauf, Regeln, Zahlen und Code |
| `app/panel/technik_seiten.py` | Knoten-Seiten: der Baustein S für einen Schritt |
| `app/panel/technik_seiten_anfrage.py` | Knoten-Seiten Vorbereiten, Weiche, Antwort und Werkzeuge, Zahlen als Platzhalter aus dem Code |
| `app/panel/technik_seiten_daten.py` | Knoten-Seiten Zustand, Nutzerdaten, Ablage und Logs, Zahlen als Platzhalter aus dem Code |
| `app/panel/technik_seiten_geraete.py` | Knoten-Seiten Geräte, Apps, Kanäle, Lautsprecher und MCP, Zahlen als Platzhalter aus dem Code |
| `app/panel/technik_seiten_kern.py` | Knoten-Seiten Sprachmodell, eigenes Wissen und Betrieb, Zahlen als Platzhalter aus dem Code |
| `app/panel/technik_seiten_modelle.py` | Knoten-Seiten Spracherkennung, Sprachausgabe und Bilder, Zahlen als Platzhalter aus dem Code |
| `app/panel/technik_seiten_netz.py` | Knoten-Seiten Dienste außen, Internet, Spark teilen und Werkstatt, Zahlen als Platzhalter aus dem Code |
| `app/panel/technik_seiten_zugang.py` | Knoten-Seiten Wächter, Middleware und Zugang, Zahlen als Platzhalter aus dem Code |
| `app/panel/tempotest.py` | Tempo-Test: feste Lesefragen auf dem echten Weg, Zeit je Schritt, ohne und mit Zwischenspeicher |
| `app/panel/tracelog.py` | Logs → Anfragen: der Weg jeder Anfrage |
| `app/panel/undo.py` | Rückgängig im Admin-Protokoll |
| `app/panel/update.py` | Updates von GitHub, nur nach grünem Test |
| `app/panel/verbrauch.py` | Verbrauchszähler je Modell, Aufgabe und Profil, Kontingent für Tag, Woche und Monat |
| `app/panel/wartung.py` | Wartungspause: Spark hält an, während ein Modell neu eingespielt wird |
| `app/panel/wege.py` | Sprung-Links in Texten außerhalb des Panels |
| `app/werkstatt.py` | Werkstatt: feste Regeln für Aufträge, Sandbox ohne Netz und Daten, OpenCode, Code-Messung mit 10 Reparaturen |
| `app/panel/werkstattseite.py` | Zustand → Werkstatt: Aufträge anfragen, rote Tests noch mal, Ergebnisse mit nächsten Schritten, feste Nachtregel |

### Sprachdienste

Spracherkennung und Sprachausgabe als eigene Dienste, mit Vorrang vor allem anderen.

| Modul | Aufgabe |
|---|---|
| `app/api_watchdog.py` | Wächter ohne Panel (Installationsart „api“) |
| `app/panel/arbeiter.py` | Zweiter Prozess für schwere Arbeit (Dokumente bauen) mit niedrigerer Priorität |
| `app/asr_proxy.py` | Spracherkennung: nimmt an und reicht an die Engine durch |
| `app/asr_server.py` | Spracherkennung als eigener kleiner Dienst |
| `app/bedarf.py` | Engine nur bei Bedarf: Kindprozess starten, nach Ruhe beenden, nur eine zur Zeit (bedarf.lock) |
| `app/bench.py` | Leistung messen |
| `app/bild_server.py` | Bild-Dienst: startet FLUX.2 klein bei Bedarf, prüft und kennzeichnet jedes Bild |
| `app/bildmodell.py` | Bildmodelle: Varianten, Dateien mit festen Prüfsummen, Laden bei der Installation |
| `app/common.py` | Gemeinsame Helfer für die Dienste: Einstellungen, Zustand |
| `app/dockertor.py` | Docker-Tor: legt den Socket einer Engine in Docker (ohne Netz) auf 127.0.0.1, beim Messen und als Sprachmodell |
| `app/einordnung.py` | Regeln für System-One-Fragen, gemeinsam für Panel und LLM-Tor |
| `app/hardware.py` | Hardware-Profil: DGX Spark oder Station aus fester nvidia-smi-Abfrage, GiB des Katalogs als Anteil hier |
| `app/hftoken.py` | Hugging-Face-Token des Admins: nur auf dem Modell-Rechner, 0600, nur an huggingface.co |
| `app/kurzref.py` | Kürzere Referenz einer geklonten Stimme: schneidet an einer Pause, behält die Wörter des eigenen Textes |
| `app/llm_tor.py` | LLM-Tor: Tür zum eigenen Sprachmodell mit Schlüssel, Feldgrenzen, System One, Einbetten, Nachsortieren und Lebensprobe |
| `app/llmstart.py` | Was das eigene Sprachmodell beim Wechseln und Starten tut: feste Schritte, Zeiten, Phase der Engine, Satz für den Chat |
| `app/modelle.py` | Modell-Katalog (modelle.json): Regeln je Eintrag, Prüfung der Dateien, Messen, Regeln für Wechsel und eigene Modelle |
| `app/musik_server.py` | Musik-Dienst: startet ACE-Step 1.5 bei Bedarf, prüft und kennzeichnet jedes Lied |
| `app/musikmodell.py` | Musikmodelle: Varianten, Dateien mit festen Prüfsummen, Laden bei der Installation |
| `app/parakeet.py` | Zweite Spracherkennung (Parakeet) auf der CPU |
| `app/smartturn.py` | Satzende am Tonfall: Smart Turn hört am Tonfall, ob ein Satz fertig klingt (nur messen) |
| `app/stimmablage.py` | Stimmablage: prüft Name, WAV und Anzahl der Proben gestalteter Stimmen und legt sie ab |
| `app/panel/stimmdesign.py` | Eigene Stimmen gestalten: 20 fertige und eigene Stimmen aus festen Feldern, einmal mit VoiceDesign gemacht, dann geklont |
| `app/tempo.py` | Sprechtempo für gestreamte Sprache |
| `app/textnorm.py` | Text aufräumen vor der Sprachausgabe |
| `app/tts_proxy.py` | Sprachausgabe: nimmt an und reicht an die Engine durch |
| `app/tts_server.py` | Sprachausgabe als eigener kleiner Dienst |
| `app/panel/vorrang.py` | Sprache zuerst: Hintergrundarbeit wartet |

### Fernzugang

Shell, Dateien und Bildschirm eigener Server über ihren Anker, dazu die Spontanhilfe; nur für Admins.

| Modul | Aufgabe |
|---|---|
| `app/panel/fernals.py` | Fernzugang, Dateien als anderer Benutzer: sudo nur für den sftp-server mit -R, Freigabe am Server und je System |
| `app/panel/fernanker.py` | Fernzugang, Anker aktualisieren: eigener Ed25519-Schlüssel im Tresor, signierte neue Version, nie zurück |
| `app/panel/fernbild.py` | Fernzugang, Bildschirm: guacd auf 127.0.0.1, VNC oder RDP durch den Anker, erst nur ansehen, höchstens 15 Bilder/s |
| `app/panel/ferndateien.py` | Fernzugang, Dateien: SFTP in derselben SSH-Verbindung, Liste, Einmal-Link zum Laden, Hochladen mit Größengrenze |
| `app/panel/ferngross.py` | Fernzugang, große Dateien: in Teilen mit SHA-256, per Link (curl) oder vom NAS, Prüfsumme vor dem Umbenennen |
| `app/panel/fernnotiz.py` | Fernzugang, Notizen je System: versiegelt, 10 Fassungen, Tresor-Hinweis, Assistent liest nur mit Haken |
| `app/panel/fernordner.py` | Fernzugang, Ordner: eine Ebene, Name und Symbol, Reihenfolge per Ziehen, nur Ordnung, Rechte je System |
| `app/panel/fernsshtermy.py` | Fernzugang, sshTermy als Jump-Host: rohe Bytes zum sshd, ein Schlüssel je Gerät, je Schlüssel entsperrt |
| `app/panel/fernweb.py` | Fernzugang, Webdienste: eigene Tunnel-Tür (Port 31090), Ziele nach festen Regeln, Cookies je Dienst getrennt |
| `app/panel/fernwindows.py` | Fernzugang, Windows: spark-anker-einrichten.cmd mit Einmal-Schlüssel, Python mit fester Prüfsumme |
| `app/panel/fernzugang.py` | Fernzugang: Seite per Code entsperrt, Anker, Einmal-Code, Terminal mit Ticket, Host-Schlüssel fest, Shell gehalten |
| `app/panel/spontanhilfe.py` | Spontanhilfe: Nummer und Link, Seite /hilfe mit eigener CSP, WebRTC zwischen zwei Browsern, Shell über den Anker |
| `app/panel/spontansteuern.py` | Spontanhilfe Steuern: SparkHilfe (Windows, Mac notarisiert und neu gepackt, Linux X11), Einmal-Schlüssel, Bild, Eingaben |

### Spark teilen

Panel auf einem eigenen Rechner, Modelle auf dem DGX: Kopplung, TLS-Tor, Wärter und Umzug.

| Modul | Aufgabe |
|---|---|
| `app/panel/gehaeuse.py` | Gehäuse des Panel-Rechners (Pironman 5): OLED-Seiten für den Admin, Status-LEDs, Lüftergrenzen |
| `app/panel/geraetebild.py` | Bild auf den Rechner-Karten: eigene Zeichnung nach dem erkannten Gerät oder ein eigenes Foto des Admins |
| `app/panel/notbetrieb.py` | Notbetrieb mit Parakeet: feste Befehle ohne Sprachmodell, wenn der Modell-Rechner fehlt |
| `app/pistimme.py` | Pi-Stimme: Piper-Stimme Thorsten auf dem Panel-Rechner, wenn die Sprachausgabe des Modell-Rechners fehlt |
| `app/panel/rechenteile.py` | Wer rechnet gerade: CPU je Teil des Panels aus seinen Threads und Hilfsprozessen |
| `app/rechner.py` | Werte eines Rechners: CPU (auch je Dienst), Speicher, Platte, Netz, Temperatur, Strom (für beide Rechner gleich) |
| `app/panel/rechnerblick.py` | Zustand → Überblick → Rechner: beide Rechner nebeneinander, Kurven, Hinweise nach festen Regeln |
| `app/panel/schirm.py` | Steuerzentrale am Bildschirm: was die Textanzeige zeigt, nur lokal mit Schlüssel; der Dienst folgt dem Schalter |
| `app/panel/steuer.py` | Einheiten der Modelle und GPU: hier oder über den Wärter des Modell-Rechners |
| `app/steuerzentrale.py` | Textanzeige auf tty1: zeichnet die Steuerzentrale, Schrift nach Auflösung, dunkel nach Zeitplan |
| `app/tarswart.py` | Wärter: feste Handgriffe auf dem Modell-Rechner (Zustand, Einheiten starten, GPU) für ein Panel anderswo |
| `app/teilen.py` | Spark teilen: Firewall-Regeln für die Tür des Modell-Rechners, Fingerabdruck des Zertifikats |
| `app/tlstor.py` | TLS-Tor: Tür des Modell-Rechners für ein Panel auf einem anderen Rechner (TLS 1.3, nur vom Panel-Rechner) |
| `app/panel/umziehen.py` | Spark teilen: Umzugs-Sicherung packen und einspielen, wenn das Panel den Rechner wechselt |
<!-- /technik:bausteine -->

## Datenspeicherung

Alle Dateien gehören dem Benutzer `speech` (Ordner 0700, Dateien 0600) und werden atomar geschrieben (`.tmp`, dann umbenennen). „Sicherung“ heißt: Die Datei steckt in der Sicherung unter Einstellungen → Sicherung. „Eigener Speicher“ heißt: Ein Profil kann die Datei verschlüsselt auf seinen eigenen Speicher kopieren.

<!-- technik:speicher -->
### System

| Pfad | Inhalt | Schutz | Sicherung |
|---|---|---|---|
| `/etc/speech-spark/config.json` | Alle Einstellungen (Geheimnisse versiegelt) | teils | ja |
| `/etc/speech-spark/panel.env, mode, connection.txt` | Start-Passwort, Installationsart, API-Zugang | – | nein |
| `/etc/speech-spark/tls/` | HTTPS-Zertifikat des Panels | – | nein |
| `/opt/speech-spark/` | Code, venvs, installierte Version | – | nein |
| `/var/lib/speech-spark/hf/` | Modell-Cache (HuggingFace) | – | nein |
| `/var/lib/speech-spark/firmware/` | ESP32-Firmware | signiert | nein |
| `/var/lib/speech-spark/voices/` | Geklonte Stimmen (WAV und Text), in kurz/ gekürzte Referenzen | – | ja |
| `/var/lib/speech-spark/backups/` | Sicherungen: 7 neueste plus 5 Ereignis-Sicherungen | – | – |
| `journald (Namespace speech-spark)` | Logs aller Dienste, Dauer und Größe nach Einstellung | – | nein |

### users/ (alle Profile)

| Pfad | Inhalt | Schutz | Sicherung |
|---|---|---|---|
| `users/profiles.json` | Profile und Geräte | – | ja |
| `users/sessions.json` | Anmeldungen | – | ja |
| `users/seen.json` | Zuletzt gesehen | – | ja |
| `users/secret` | Schlüssel der Profil-Anmeldung | ist ein Schlüssel | nein |
| `users/_chats/` | Chats zwischen Profilen | AES-256-GCM | ja |
| `users/_verbund/` | Spark-Verbund: andere Sparks, Kontakte, Warteschlange | – | ja |
| `users/begleiter.json` | Begleiter-Geräte | – | ja |

### users/ID/ (pro Profil)

| Pfad | Inhalt | Art | Schutz | Sicherung | Kopie meiner Daten |
|---|---|---|---|---|---|
| `users/ID/convos.json` | Gespräche |  | ganz versiegelt (AES-256-GCM) | ja | Gespräche |
| `users/ID/convos-archiv.json` | Archivierte Gespräche (Gespräche nach Thema) |  | ganz versiegelt (AES-256-GCM) | ja | Gespräche |
| `users/ID/toollog.json` | Werkzeug-Log |  | ganz versiegelt (AES-256-GCM) | ja | Gespräche |
| `users/ID/room-history.json` | Raummodus-Verlauf |  | ganz versiegelt (AES-256-GCM) | ja | Gespräche |
| `users/ID/memory.json` | Gedächtnis |  | ganz versiegelt (AES-256-GCM) | ja | Gedächtnis |
| `users/ID/learned.json` | Lesemarken des Lernens aus Gesprächen |  | ganz versiegelt (AES-256-GCM) | ja | Gedächtnis |
| `users/ID/zuordnungen.json` | Gemerkte Zuordnungen |  | ganz versiegelt (AES-256-GCM) | ja | Gedächtnis |
| `users/ID/tasks.json` | Aufgaben |  | – | ja | Aufgaben und Erinnerungen |
| `users/ID/reminders.json` | Erinnerungen |  | – | ja | Aufgaben und Erinnerungen |
| `users/ID/wissen.db` | Dokumente: Text, Abschnitte mit Kontextzeile, Suche, Vektoren; Wissensbuch und Wissenskarte mit Personen, Firmen und Fristen; Mappen mit Einträgen und Stufen; Auswertungen je Dokument mit Fundstelle; Links als Dokument mit Adresse, ETag und SHA; Hörstücke mit geprüftem Drehbuch und Fortschritt (SQLite) |  | – | ja | Dokumente (Text, Suche, Originale) |
| `users/ID/hoerstuecke/` | Hörstücke aus Mappen: je Stück eine Opus-Datei und ihre AAC-Kopie (.m4a für iPhone und Telegram), solange es gesprochen wird ein Ordner mit den Zeilen als WAV |  | – | ja | Dokumente (Text, Suche, Originale) |
| `users/ID/docs/files/` | Originale der Uploads (bei Aufnahmen nur die Tonspur) |  | – | ja | Dokumente (Text, Suche, Originale) |
| `users/ID/fund.db` | Finden: Suchindex über die eigenen Daten (Titel, Felder, Schlagworte, eigene Schlagworte, Mails und Anhänge, Termine, Kontakte, Listen, Erinnerungen, Bilder, Lieder; Gespräche nur Datum und Kanal; SQLite) |  | Marken mit eigenem Schlüssel je Profil (HMAC); Mails, Anhänge, Termine und Kontakte: Titel, Auszug, Felder und Schlagworte AES-GCM | ja | Dokumente (Text, Suche, Originale) |
| `users/ID/suchpruefung.json` | Prüffragen und Läufe der Suchprüfung |  | – | ja | Dokumente (Text, Suche, Originale) |
| `users/ID/erstellt/` | Erstellte Dokumente |  | – | ja | Erstellte Dokumente |
| `users/ID/bilder/` | Gemalte Bilder und ihr Verzeichnis (Prompt, Wunsch, Größe) |  | – | ja | Gemalte Bilder |
| `users/ID/musik/` | Eigene Lieder und ihr Verzeichnis (Wunsch, Beschreibung, Liedtext, Länge) |  | – | ja | Eigene Lieder |
| `users/ID/hauptgespraech.json` | Hauptgespräch des Tages (nur Tag und Nummer, Ein Gespräch für alle Kanäle) | Zustand | – | ja | – |
| `users/ID/geteilt.json` | Geteilt: welche Dokumente mit welchen Profilen, seit wann; wann Ich → Geteilt zuletzt offen war | Einstellungen | – | ja | – |
| `users/ID/stimmen.json` | Eigene Stimmen gestalten: die eigenen Stimmen (zufällige Kennung, Name, Felder, eigene Worte) und die Proben des Tages | Einstellungen | – | ja | – |
| `users/ID/stimmen/` | Eigene Stimmen gestalten: die Probe jeder eigenen Stimme (WAV, der feste Beispielsatz), legt sie bei der Sprachausgabe wieder ab, wenn sie dort fehlt | Einstellungen | – | ja | – |
| `users/ID/*.unlesbar` | Beiseitegelegt: eine versiegelte Datei, die sich mit dem Schlüssel dieses Spark nicht öffnet (Umzugs-Sicherung einspielen, dann „Wieder einlesen“) | Zustand | ganz versiegelt (AES-256-GCM) | ja | – |
| `users/ID/settings.json` | Einstellungen | Einstellungen | – | ja | – |
| `users/ID/setup.json` | Einrichtung | Einstellungen | – | ja | – |
| `users/ID/speicher.json` | Ziele des eigenen Speichers | Einstellungen | Schlüssel versiegelt | ja | – |
| `users/ID/speicher-stand.json` | Stand des Abgleichs | Zustand | – | ja | – |
| `users/ID/weather.json` | Wetter-Ort | Einstellungen | – | ja | – |
| `users/ID/proactive.json` | Von selbst melden | Einstellungen | – | ja | – |
| `users/ID/proactive-rules.json` | Eigene Melde-Regeln | Einstellungen | – | ja | – |
| `users/ID/hintergrund.json` | Mein Zustand | Einstellungen | – | ja | – |
| `users/ID/mail.json` | Mail-Zugang | Login | Passwort versiegelt | ja | – |
| `users/ID/nas.json` | Speicherorte des Profils (NAS, Cloud) | Login | Passwort versiegelt | ja | – |
| `users/ID/nasquelle.json` | Wissensordner des Profils | Einstellungen | – | ja | – |
| `users/ID/nasquelle-stand.json` | Was aus den Wissensordnern gelesen ist | Zustand | – | ja | – |
| `users/ID/auslassen.json` | Ausgelassene Ordner und Namensregeln des Profils | Einstellungen | – | ja | – |
| `users/ID/nasablage.json` | Ablage-Ordner des Profils | Einstellungen | – | ja | – |
| `users/ID/speicher.vor-nas.json` | Kopie meiner Daten vor dem Umzug auf Speicherorte | Login | – | ja | – |
| `users/ID/mail-vorrat.bin` | Mail-Vorrat: die neuesten Kopfzeilen (300 je Postfach, 30 Tage) und bis zu 40 Mailtexte ohne Anhänge | Mails | versiegelt | ja | – |
| `users/ID/wetter-vorrat.bin` | Wetter-Vorrat: die letzte Vorhersage für den eigenen Ort | Zustand | versiegelt | ja | – |
| `users/ID/pakete-vorrat.bin` | Paket-Vorrat: die zuletzt aus den Mails gelesenen Sendungen | Mails | versiegelt | ja | – |
| `users/ID/abwesenheit.bin` | Abwesenheit: von, bis, Text für Antworten, Vertretung, Schalter | Einstellungen | versiegelt | ja | – |
| `users/ID/mail-zurueck.bin` | Zurückstellen: wartende Mails (Message-ID, Postfach, Zeit, Absender, Betreff) | Mails | versiegelt | ja | – |
| `users/ID/mail-tidy.json` | Posteingang aufräumen | Einstellungen | – | ja | – |
| `users/ID/fuerdich-vorrat.bin` | Für dich: die letzte Lesung je Postfach (gefundene Einträge mit Absender, Betreff und Zeit, kein Mailtext) | Mails | versiegelt | ja | – |
| `users/ID/fuerdich.json` | Für dich: was du als erledigt oder uninteressant markiert hast (nur Prüfsummen) | Einstellungen | – | ja | – |
| `users/ID/vorgaenge.json` | Offen: was dich braucht, was du auf später gelegt hast und was erledigt ist (Titel und Zustand der Karten); ein Vorschlag, der auf dein Ja wartet, mit dem Text der Mail nur bis zur Antwort | Warteschlange | – | ja | – |
| `users/ID/dungeon-helden.json` | KI-Dungeon-Master: deine Helden mit Stufe, Werten, Ausrüstung und Fähigkeiten (nur Spieldaten) | Zustand | – | ja | – |
| `users/ID/dungeon-kampagnen.json` | KI-Dungeon-Master: deine Kampagnen mit „Bisher geschah“, den Erzählungen des letzten Kapitels und den Figuren der Gäste | Zustand | – | ja | – |
| `users/ID/dungeon-buch.json` | KI-Dungeon-Master: Heldenbuch aufs reMarkable, je Held die letzte Ausgabe (Nummer, Zeit, Prüfsumme, Zahlen für „Neu seit“) und was noch wartet | Zustand | – | ja | – |
| `users/ID/dungeon-wappen.json` | KI-Dungeon-Master: Farbe und Zeichen, die du als Gastgeber für das Wappen deiner Gruppe gewählt hast | Zustand | – | ja | – |
| `users/ID/interessen.json` | Was ich über dich weiß: bestätigte und abgelehnte Interessen mit Thema und Absendern und der letzte Netz-Tipp (kein Betreff, keine Mail) | Einstellungen | ganz versiegelt (AES-256-GCM) | ja | – |
| `users/ID/mailstil.json` | Mailstil (nur die Zusammenfassung, keine Mail) | Einstellungen | – | ja | – |
| `users/ID/mail-regeln.json` | Mail-Regeln der Seite E-Mail und Regel-Vorschläge (Absender, Wörter, Ordner; keine Mail), dazu 30 Tage die Message-IDs der von Regeln verschobenen Mails und die Korrekturen (Message-ID, Absender, Ordner) | Einstellungen | – | ja | – |
| `users/ID/mail-spaeter.bin` | Später senden: geplante Mails bis zum Senden, danach einen Tag die Zeile ohne Text | Warteschlange | versiegelt | ja | – |
| `users/ID/mail-einordnen.bin` | Alle Mails hier einordnen: der letzte Lauf für „Rückgängig“ (Ordner und Message-IDs, keine Mail), 30 Tage | Zustand | versiegelt | ja | – |
| `users/ID/spark-kalender.json` | Spark-Kalender: Termine der Kalender ohne Konto (nur hier) | Termine | versiegelt | ja | – |
| `users/ID/kalender-server.json` | Kalender-Server: Prüfwert des App-Passworts für Kalender-Apps | Login | nur der Hash | ja | – |
| `users/ID/calendar.json` | Kalender-Zugang und Freigaben an andere Profile | Login | Passwort versiegelt | ja | – |
| `users/ID/homeassistant.json` | Home-Assistant-Zugang | Login | Token versiegelt | ja | – |
| `users/ID/telegram.json` | Telegram-Kopplung | Login | – | ja | – |
| `users/ID/push.json` | Push-Abos der Browser | Gerät | – | ja | – |
| `users/ID/remarkable.json` | reMarkable-Zugang | Login | Token versiegelt | ja | – |
| `users/ID/remarkable-lib.json` | reMarkable-Bibliothek | Zustand | – | ja | – |
| `users/ID/mcp-dienste.json` | Eigene MCP-Dienste | Login | Tokens versiegelt | ja | – |
| `users/ID/mcp-actions.json` | MCP-Aktionen | Zustand | – | ja | – |
| `users/ID/agent.json` | Aufträge und Routinen | Einstellungen | – | ja | – |
| `users/ID/voice.json` | Stimmabdruck | Stimmabdruck | versiegelt | ja | – |
| `users/ID/speaker-code.json` | Codewort am Lautsprecher | Schlüssel | versiegelt | ja | – |
| `users/ID/telefon.json` | Rufnummern, Telefon-PIN und Telefonate | Einstellungen | Nummern und PIN versiegelt | ja | – |
| `users/ID/chatkeys.json` | Öffentliche Schlüssel der Geräte | Schlüssel | – | ja | – |
| `users/ID/contacts.json` | Kontakte-Zugang | noch nicht angeboten | Passwort versiegelt | ja | – |
| `users/ID/ha-events.json` | Home-Assistant-Ereignisse | Zustand | – | ja | – |
| `users/ID/briefing-sent` | Briefing gesendet | Zustand | – | ja | – |
| `users/ID/messages.json` | Nachrichten-Einstellungen | Einstellungen | teils versiegelt | ja | – |
| `users/ID/messages/` | Alte Sprachnachrichten | alte Sprachnachrichten (bis zur Übernahme in die Chats) | – | nein | – |
| `users/ID/agent-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/calendar-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/fix-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/memory-ask.json` | Offene Frage zum Gedächtnis | Warteschlange | ganz versiegelt (AES-256-GCM) | ja | – |
| `users/ID/mail-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/mcp-dienste-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/messages-pending.json` | Wartet auf Ja | Warteschlange | – | nein | – |
| `users/ID/rufen-pending.json` | Anruf wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/senden-pending.json` | Mail per Sprache wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/tasks-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/remarkable-pending.json` | Wartet auf Ja | Warteschlange | – | ja | – |
| `users/ID/rueckfrage-pending.json` | Letzte Rückfrage des Assistenten (10 Minuten, nur ihre Knöpfe) | Warteschlange | – | ja | – |
| `users/ID/tagebuch.json` | Spark-Tagebuch | Zustand | ganz versiegelt (AES-256-GCM) | ja | – |
| `users/ID/gesundheit.json` | Schritte, Puls und Schlaf von der Pebble-Uhr (30 Tage) | Gesundheit | versiegelt | ja | – |
| `users/ID/docling-wait` | Dateien, bis Docling sie gelesen hat | Warteschlange | – | ja | – |
| `users/ID/docs/audio-wait/` | Aufnahmen, bis die Spracherkennung sie abgeschrieben hat; darin kurz yt-*/ mit der Tonspur eines YouTube-Links, solange yt-dlp sie holt | Warteschlange | – | ja | – |
| `users/ID/mfa.json` | Zweiter Schritt des Profils | Schlüssel | versiegelt | ja | – |
| `users/ID/memory-tidy.json` | Aufräum-Vorschlag | Warteschlange | – | ja | – |
| `users/ID/memory-tidy-checked` | Letzte Aufräum-Prüfung | Zustand | – | ja | – |

### state/ (global)

| Pfad | Inhalt | Schutz | Sicherung |
|---|---|---|---|
| `state/ack` | Sofort-Sätze als Ton | – | nein |
| `state/admin-session.key` | Schlüssel der Admin-Sitzung | ist ein Schlüssel | nein |
| `state/admins.json` | Profile als Admins | – | ja |
| `state/agent.json` | Agent-Stufen, MCP-Dienste | Tokens versiegelt | ja |
| `state/android` | Android-App zum Download | – | nein |
| `state/angriffsprobe.json` | Angriffsprobe: die letzten 20 Läufe mit Fall-Kennungen und Zahlen je Tarnung und Werkzeug, nie ein Text | – | nein |
| `state/apns-tokens.json` | iPhone-Geräte für Push | – | ja |
| `state/apns.json` | Apple-Push-Schlüssel | Schlüssel versiegelt | ja |
| `state/audit.log` | Änderungsprotokoll mit Prüfkette, je Datei 1 MB, ein Jahr (audit.log.1 …) | Prüfkette (SHA-256) | nein |
| `state/audit.log.lock` | Schreibsperre des Änderungsprotokolls (leer) | – | nein |
| `state/auswertung-vorlagen.json` | Auswertungen: eigene Arten des Admins (Name, Auftrag, von selbst) | – | ja |
| `state/bedarf.lock` | Sperre: nur ein Modell bei Bedarf zur Zeit (Bild oder Musik) | – | nein |
| `state/begleiter` | Begleiter-Updates | – | nein |
| `state/begleiter-inbox` | Vom Handy auf den PC, 24 h | – | nein |
| `state/bench-history.json` | Messungen | – | nein |
| `state/bench-latest.json` | Letzte Messung | – | nein |
| `state/berater.json` | Vorschläge des Assistenten | – | ja |
| `state/bewertungen.json` | Bewertungen pro Tag | – | nein |
| `state/bild-test.json` | Letztes Probebild (Bild testen) | – | nein |
| `state/code-auftraege.json` | Code-Aufträge: Ziel, Stand (festes Wort), Dateien und Zeilen, die Änderung als Text (höchstens 60 KB) der letzten 10; schreibt root | – | nein |
| `state/code-auftrag-wunsch` | Code-Auftrag im Chat: der Wunsch des Panels (Aktion, Nummer, Ziel des Admins, höchstens 500 Zeichen), bis root ihn nimmt | – | nein |
| `state/config-undo.json` | Rückgängig (ohne Geheimnisse) | ohne Geheimnisse | nein |
| `state/dienste-zustand.json` | Hintergrund-Dienste | – | nein |
| `state/dienstwacht.json` | Dienst-Wächter | – | ja |
| `state/doc-embed.json` | Vektormodell | – | nein |
| `state/doc-quotas.json` | Dokument-Kontingente | – | ja |
| `state/doc-rank.json` | Nachsortier-Modell | – | nein |
| `state/docker-modelle` | Modelle in Docker: Zwischenspeicher der Engine (Kernel) und ihr Socket, je Modell | – | nein |
| `state/docling.json` | Docling-Server: Adresse, Zertifikat, Zahlen | Schlüssel versiegelt | ja |
| `state/dungeon-bild` | KI-Dungeon-Master: Szenenbilder einer Runde (höchstens 12, gehen mit der Runde), Heldenporträts, Kapitel-Titelbilder und Bilder für Ausrüstung und Zauber (PNG) | – | nein |
| `state/dungeon-bild-klein` | KI-Dungeon-Master: kleine Kopien der Bilder für Listen (höchstens 96 Pixel, gehen mit ihrem Bild) | – | nein |
| `state/dungeon-dingbilder.json` | KI-Dungeon-Master: Stand der Bilder für Ausrüstung und Zauber (letzter Lauf, Tageszahl, abgelehnte Einträge, gemalte Fundstücke) | – | nein |
| `state/dungeon-erzaehlfehler.json` | KI-Dungeon-Master: Erzähler-Fehler (Züge mit 👎 und festem Grund: Aktionen, Würfe und Erzählung, Helden mit den Namen des Prüfstands, ohne Profil und Runde) und die daraus übernommenen Prüfstand-Szenen | – | ja |
| `state/dungeon-erzaehlstand.json` | KI-Dungeon-Master: Ergebnis des Erzähler-Prüfstands (Punkte, Gründe und Zeiten je Szene und Modell, ohne Erzähltext) | – | ja |
| `state/dungeon-figuren.json` | KI-Dungeon-Master: Helden von Gästen zum Mitnehmen (Hashes der Figur-Codes) | nur Hashes | ja |
| `state/dungeon-gaeste.json` | KI-Dungeon-Master: Gast-Konten (Hash der Adresse, Hashes der Geräte, Helden; Adresse nur versiegelt bei Zug-Mails) | versiegelt | ja |
| `state/dungeon-geschichten-aus.json` | KI-Dungeon-Master: Geschichten, die ein Gastgeber ausgeblendet hat (nur IDs) | – | ja |
| `state/dungeon-geschichten.json` | KI-Dungeon-Master: Geschichten des Admins und der Gastgeber mit Akten, Wendepunkten und Tabus | – | ja |
| `state/dungeon-klone` | KI-Dungeon-Master: die Stimme jeder Figur als Klon-Vorlage, wenn die Sprachausgabe ein Base-Modell hat (WAV mit dem gesprochenen Satz, höchstens 200, für alle Runden) | – | nein |
| `state/dungeon-lieder` | KI-Dungeon-Master: Heldenlieder je Runde und Kapitel vom eigenen Musikmodell (MP3 mit den Namen der Helden) | – | nein |
| `state/dungeon-musik` | KI-Dungeon-Master: Musikstücke je Welt und Stimmung vom eigenen Musikmodell (MP3, für alle Runden, nichts Persönliches), im Unterordner probe die Proben des Admins (nachts weg) | – | nein |
| `state/dungeon-musik.json` | KI-Dungeon-Master: Musik vorbereiten an oder aus, Stücke je Welt und Stimmung, Speicherplatz, Qualität, Länge, Lautheit, Klangvorlagen je Welt und Stimmung | – | ja |
| `state/dungeon-personen.json` | KI-Dungeon-Master: Personen-Katalog mit Karte, Wesen, Rolle, Stimme, Gesicht und Haltung zu den Helden (nur Spieldaten) | – | ja |
| `state/dungeon-pruefstand.json` | KI-Dungeon-Master: Ergebnis des Balance-Prüfstands (Siege, verlorenes Leben und Runden je Stufe und Gruppengröße, ohne und mit Runen, gegen Herr und Boss) | – | ja |
| `state/dungeon-regeln.json` | KI-Dungeon-Master: eigene Regeln und Katalog-Einträge des Admins | – | ja |
| `state/dungeon-runden` | KI-Dungeon-Master: eine Datei je Runde mit Plätzen (Hashes der Links), Helden, Aktionen und Erzählung | nur Hashes | nein |
| `state/dungeon-runden.json` | KI-Dungeon-Master: gemeinsame Werte aller Runden (Bilder des Tages, Daumen je Welt) | – | ja |
| `state/dungeon-ton` | KI-Dungeon-Master: die vorgelesenen letzten Züge einer Runde (WAV und MP3, höchstens 3 je Runde) | – | nein |
| `state/entwickeln-github.json` | An GitHub geben: die weitergegebenen Zweige opencode/… mit Commit und Anzahl, letzter Zustand (festes Wort); schreibt root, nie ein Commit-Text oder Schlüssel | – | nein |
| `state/entwickeln.json` | Entwickeln auf dem Pi: Anzahl der lokalen Änderungen, kurze Commits mit Titel (höchstens 20, nur druckbare Zeichen, nur für die Admin-Seite), letztes Ergebnis (festes Wort, Namen roter Tests); schreibt root | – | nein |
| `state/esp32.json` | Lautsprecher und Firmware | teils versiegelt | ja |
| `state/export-tmp` | Alle meine Daten herunterladen: die ZIP bis zum Abholen (einmal, höchstens 10 Minuten) | – | nein |
| `state/faelle.json` | Fälle | – | ja |
| `state/features-seen.json` | Wann Funktionen frei wurden | – | ja |
| `state/fernanker.json` | Fernzugang: der Signaturschlüssel des Panels für das Aktualisieren der Anker (Ed25519; der private Teil nur versiegelt im Tresor) | privater Teil versiegelt | nein |
| `state/fernnotizen.json` | Fernzugang: die Notiz je System (Text versiegelt, „Assistent darf lesen“, Zeit, die letzten 10 Fassungen versiegelt); löschen unter Fernzugang → Systeme (Kasten Notizen) oder mit dem System | Text versiegelt | nein |
| `state/fernordner.json` | Fernzugang: die Ordner (Name, Symbol, Reihenfolge) und welches System in welchem Ordner liegt; löschen unter Fernzugang → Systeme (Ordner anklicken → Löschen), die Systeme bleiben | – | nein |
| `state/fernzugang-verlauf.json` | Fernzugang: Verlauf der Sitzungen der letzten Tage (Zeit, System, Admin, Art, Dauer, Zuhause oder Internet), nie eine Adresse oder ein Inhalt; löschen unter Fernzugang → Systeme → Verlauf | – | nein |
| `state/fernzugang.json` | Fernzugang: gekoppelte Fern-Server (Name, System, Host-Schlüssel, Zeiten, die gemeldeten Fingerabdrücke der Schlüssel für sshTermy), je Server ein eigener SSH-Schlüssel des Panels, der Geräteschlüssel des Ankers nur als SHA-256 | SSH-Schlüssel versiegelt, Geräteschlüssel nur als Hash | nein |
| `state/fremd-modelle.json` | Fremde Modell-Dienste: Name, Adresse im Heimnetz, Schlüssel, geprüftes Modell, Nutzung | Rechte 0600, der Schlüssel nie auf einer Seite, nie im Log | nein |
| `state/gehaeuse-wunsch.json` | Wunsch des Panels für das Gehäuse (einrichten, entfernen, neu starten), Sekunden | – | nein |
| `state/geraete-updates.json` | Geräte-Updates | – | ja |
| `state/geraetebild.json` | Eigene Fotos der beiden Rechner für ihre Karten unter Zustand → Überblick → Rechner (klein, als JPEG ohne Aufnahmedaten); löschen dort am Bild mit „Foto entfernen“ | – | ja |
| `state/github-token.json` | GitHub-Lese-Token | versiegelt | ja |
| `state/github-wunsch` | Wartender Zweig für GitHub (An GitHub geben): ein Thema aus festen Zeichen, bis root ihn weitergegeben hat | – | nein |
| `state/guacd-bau.json` | Fernzugang → Bildschirm: wie der letzte Bau von guacd ausging (ok oder ein festes Wort wie laden oder bauen, und wann); schreibt install.sh, das nächste Update ersetzt ihn | – | nein |
| `state/guard-xff-hinted.json` | Proxy-Hinweis gezeigt | – | nein |
| `state/guard.json` | Sperren nach Fehlversuchen | – | nein |
| `state/gut-saetze.json` | Mit 👍 bestätigte Fragen | – | ja |
| `state/hf-token.json` | Hugging-Face-Token des Admins (nur auf dem Modell-Rechner) | Rechte 0600, nie im Log, nie in einer Antwort | nein |
| `state/installiert-abbilder.json` | Schwachstellen: die Python-Pakete in den Docker-Abbildern der Modelle (Name und Version, je Digest einmal gelesen) | – | nein |
| `state/iphone-pruef.json` | Prüfzugänge für die iPhone-App (Hashes) | nur Hashes | ja |
| `state/iphone-update.json` | Update aus der iPhone-App | – | nein |
| `state/join.json` | Einladungen (Hashes) | nur Hashes | ja |
| `state/kalender-spiegel` | Spark-Kalender: Kopie jedes CalDAV-Kalenders (je Kalender-Eintrag eine Datei) | versiegelt | nein |
| `state/koppel-stand.json` | Spark koppeln: wie die letzte Kopplung ausging (feste Wörter) | – | nein |
| `state/koppel-wunsch.json` | Spark koppeln: Name und Code für den Kopplungsdienst, höchstens 5 Minuten | einmal genommen | nein |
| `state/koppelcode.json` | Spark-Konsole: Kopplungscode für einen Assistenten, solange er gilt, danach nur das Ergebnis | lebt 10 Minuten | nein |
| `state/latency.json` | Wartezeiten | – | nein |
| `state/live-monitors.json` | Wandmonitore | – | nein |
| `state/livecheck.json` | Echtprüfung | – | nein |
| `state/llm-api.json` | Schlüssel fürs Sprachmodell per API (nur Hashes) | nur Hashes | ja |
| `state/llm-start.json` | Was das eigene Sprachmodell beim Wechseln oder Starten gerade tut: Schritt, Sekunden, feste Wörter | – | nein |
| `state/llm-starts.json` | Startprotokoll: je Art die letzten 5 Starts mit Speicher, Kontext, Ladezeit und Platz | – | nein |
| `state/llm-startzeiten.json` | Je Modell die Sekunden seines letzten Starts (für die erwartete Zeit) | – | nein |
| `state/mail-gesendet.json` | Mails senden: heute gesendete Mails je Profil (nur Zahlen) | – | ja |
| `state/mcp-dienste-admin.json` | Erlaubte MCP-Ziele | – | ja |
| `state/mcp-server.json` | MCP-Programme (Token-Hashes) | nur Hashes | ja |
| `state/meldung-token.json` | Token für Meldungen | versiegelt | nein |
| `state/meldungen` | Meldungs-Entwürfe | – | nein |
| `state/mfa-admin.json` | Zweiter Schritt des Admins | versiegelt | ja |
| `state/migrated-chunk10` | Einmalige Umstellung erledigt | – | nein |
| `state/mischbetrieb.json` | Mischbetrieb: an oder aus, seit wann, die vorigen Werte und Modelle von Hören und Sprechen | Rechte 0600 | nein |
| `state/mitschreib-links.json` | Mitschreib-Links für Listen (Hashes) | nur Hashes | ja |
| `state/modelle-eigene.json` | Eigene Modelle des Admins (Hugging-Face-Name, fester Commit, Speicherbedarf) | – | nein |
| `state/modelle-geladen.json` | Mit „Nur herunterladen“ geholte Modelle (Hugging-Face-Name, fester Commit, Größe) | – | nein |
| `state/modelle-messen-wunsch.json` | Wunsch des Panels für die nächste Messung (Zustand → Modelle „Messen“), Sekunden | – | nein |
| `state/modelle-messung.json` | Messung der Modelle (nur Zahlen) | – | nein |
| `state/modelle-neu.json` | Neu verfügbar: die passenden neuen Modelle fester Herausgeber (Name, Art, Alter, Größe), Zeit des letzten Blicks | – | nein |
| `state/modelle-probe.json` | Welches Modell gerade ausprobiert wird (Zustand → Modelle „Ausprobieren“), Sekunden | – | nein |
| `state/modelle-probetag.json` | Probetag: das zuletzt gesehene Sprachmodell, das davor, Ergebnis und Zahlen des Qualitätstests | – | nein |
| `state/modelle-saetze.json` | Modellsätze des Admins: Name und je Art eine Katalog-Kennung | – | nein |
| `state/modelle-satz-lauf.json` | Der Modellsatz, der gerade eingestellt wird, mit den noch offenen Wechseln | – | nein |
| `state/modelle-wechsel.json` | Je Art das Modell vor dem letzten Wechsel (7 Tage zurückholbar) | – | nein |
| `state/modelle-wunsch.json` | Wunsch des Panels für den nächsten Modellwechsel oder „Lange Gespräche“, Sekunden | – | nein |
| `state/modellgenau.json` | Modell-Rechner genau: Verlauf 24 Std. und 7 Tage (Zahlen) und die letzten Ereignisse (feste Wörter) | – | nein |
| `state/musik-test-2b-1.mp3` | Probestück 1 mit 2B (Musik testen) | – | nein |
| `state/musik-test-2b-2.mp3` | Probestück 2 mit 2B (Musik testen) | – | nein |
| `state/musik-test-2b-klein-1.mp3` | Probestück 1 mit 2B klein (Musik testen) | – | nein |
| `state/musik-test-2b-klein-2.mp3` | Probestück 2 mit 2B klein (Musik testen) | – | nein |
| `state/musik-test-2b-sft-1.mp3` | Probestück 1 mit 2B SFT (Musik testen, Turbo gegen SFT) | – | nein |
| `state/musik-test-2b-sft-2.mp3` | Probestück 2 mit 2B SFT (Musik testen, Turbo gegen SFT) | – | nein |
| `state/musik-test-xl-1.mp3` | Probestück 1 mit XL (Musik testen) | – | nein |
| `state/musik-test-xl-2.mp3` | Probestück 2 mit XL (Musik testen) | – | nein |
| `state/musik-test.json` | Letzte Messung (Musik testen) | – | nein |
| `state/nas-admin.json` | NAS-Verbindung des Spark | Passwort versiegelt | ja |
| `state/nasquelle-tmp` | Zwischendateien der Wissensordner, Sekunden | – | nein |
| `state/naszustand.json` | Zustand der NAS: Adresse, SNMP-Benutzer, letzte Werte | Passwörter versiegelt | ja |
| `state/notaus-keys.json` | Notaus-Auslöser | – | nein |
| `state/notaus-mine.json` | Mein Notaus | – | nein |
| `state/notaus.json` | Notaus | – | nein |
| `state/notbetrieb-saetze` | Feste Sätze und Bausteine für den Notbetrieb als Ton | – | nein |
| `state/notbetrieb-satz-de.pcm` | Notbetrieb-Satz als Ton | – | nein |
| `state/notbetrieb-satz-en.pcm` | Notbetrieb-Satz als Ton (Englisch) | – | nein |
| `state/offsite-protokoll.enc.part` | Versiegelte Kopie des Änderungsprotokolls auf dem Weg zum NAS | – | nein |
| `state/offsite.json` | Sicherung nach außen | versiegelt | ja |
| `state/ohne-tageslimit.json` | Profile ohne Tageslimit | – | ja |
| `state/openwebui.json` | Open WebUI: Kennungen von Schlüssel und MCP-Zugang je Profil | – | ja |
| `state/panel-password` | Admin-Passwort (Hash) | Hash | ja |
| `state/personen-vorrang.json` | Vorrang pro Profil | – | ja |
| `state/pistimme` | Pi-Stimme: die Piper-Stimme Thorsten (sherpa-onnx-Paket, gegen ihre feste Prüfsumme geprüft) | – | nein |
| `state/praxistest-stand.json` | Praxistest: je Prüfpunkt die Markierung (klappt, Problem, später) und die Zeit | – | ja |
| `state/quality-cases.json` | Eigene Testfragen | – | ja |
| `state/quality-helfer.json` | Letzter Vergleich Hilfsmodell gegen Sprachmodell | – | nein |
| `state/quality-history.json` | Verlauf der Qualitätstests | – | ja |
| `state/quality.json` | Letzter Qualitätstest | – | nein |
| `state/regel-versionen.json` | Regel-Versionen | – | ja |
| `state/revoked.json` | Widerrufene Sitzungen | – | nein |
| `state/rundlauf.json` | Probeläufe des Rundlauf-Wächters (Zeiten in ms, feste Wörter) | – | nein |
| `state/satzende.json` | Satzende am Tonfall: Messung an Sprechpausen (nur Zahlen) | – | nein |
| `state/schirm.key` | Schlüssel der Steuerzentrale am Bildschirm (nur der Dienstnutzer liest ihn) | nur Dienstnutzer | nein |
| `state/schwachstellen.json` | Schwachstellen: wann zuletzt geprüft, die Funde (Ort, Paketname, Version, OSV-Kennungen, Schweregrad, Version mit Fix, fester Handlungssatz), seit wann jeder Fund besteht | – | nein |
| `state/secret.key` | Schlüssel für alles Versiegelte | ist der Schlüssel | nein |
| `state/setup.json` | Einrichtungs-Assistent erledigt | – | ja |
| `state/spark-clients.json` | Spark-Clients: Namen, Rechte, Grenzen und Schlüssel-Hashes | nur Hashes | ja |
| `state/speech-active` | Zeitpunkt der letzten Sprache | – | nein |
| `state/speech-spark-asr-engine.json` | Zustand der ASR-Engine | – | nein |
| `state/speech-spark-llm.json` | Zustand der Engine des eigenen Sprachmodells | – | nein |
| `state/speech-spark-tts-*.json` | Zustand der TTS-Engines | – | nein |
| `state/speicher-tmp` | Zwischenablage des eigenen Speichers | AES-256-GCM | nein |
| `state/spontanhilfe-programme` | Spontanhilfe: das Programm SparkHilfe zum Steuern, nur nach Prüfung der SHA-256 aus dem signierten Verzeichnis ausgeliefert | – | nein |
| `state/spontanhilfe-verlauf.json` | Spontanhilfe: Verlauf der letzten Tage (Zeit, Admin, Art, Dauer, Zuhause oder Internet, verfallene oder gesperrte Nummern), nie der Name der Person, eine Adresse, ein Bild oder der Chat; löschen unter Fernzugang → Spontanhilfe → Verlauf der Spontanhilfe | – | nein |
| `state/stimmdesign` | Eigene Stimmen gestalten: die Proben der 20 fertigen Stimmen (WAV, der feste Beispielsatz, nichts Persönliches) | – | nein |
| `state/system-updates-stand.json` | System-Updates dieses Rechners: verfügbare Pakete (Name, alte und neue Version, Quelle), Firmware- und Treiberstand, Neustart nötig, der letzte Lauf (n von m); schreibt die Einheit speech-spark-systemupdate | – | nein |
| `state/system-updates-wunsch.json` | Wunsch des Panels oder des Wärters für System-Updates (prüfen, einspielen, neu starten), Sekunden | – | nein |
| `state/system-updates.json` | System-Updates: wann zuletzt geprüft, wartende Läufe und Neustarts für heute Nacht, OSV-Warnungen (Paketname, Version, Kennung), neueste OpenCode-Version, die Prüfbitte; löschen unter Zustand → System-Updates (Prüfbitte) | – | nein |
| `state/telefon.json` | Telefon: Zugang zur Anlage, Mobilteile | Kennwort versiegelt | ja |
| `state/telegram.json` | Telegram-Bot | Token versiegelt | ja |
| `state/tempotest.json` | Letzter Tempo-Test (nur Zahlen je fester Frage) | – | nein |
| `state/tipps.json` | Gezeigte Tipps | – | nein |
| `state/traces.jsonl` | Logs → Anfragen, 48 h | – | nein |
| `state/umzug-hinweis.json` | Hinweis nach dem Umzug (nur die Zeit) | – | nein |
| `state/update-lokal` | Wunsch des Panels für lokale Änderungen (einspielen, zurück, verwerfen; ein festes Wort) | – | nein |
| `state/update-night.json` | Nacht-Update | – | nein |
| `state/update-progress.json` | Update-Fortschritt | – | nein |
| `state/update-target` | Gewünschter Update-Stand | – | nein |
| `state/vapid.pem` | Web-Push-Schlüssel | ist ein Schlüssel | ja |
| `state/verbrauch-kontingent.json` | eigene Kontingente und Nachschlag | – | ja |
| `state/verbrauch-stand.json` | Stand der Kontingente (Tag, Woche, Monat; nur Zahlen) | – | nein |
| `state/verbrauch.json` | Verbrauch je Modell, Aufgabe und Profil (nur Zahlen) | – | nein |
| `state/vision.json` | Bildfragen, 10 min | – | nein |
| `state/vorrang-key` | Schlüssel Panel ↔ Sprachdienste | ist ein Schlüssel | nein |
| `state/wachposten.json` | Wachposten: wartende Meldungen (Regel, feste Wörter, Zeit) und Zeiten der gesendeten | – | ja |
| `state/waerter.key` | Schlüssel für den Wärter des Modell-Rechners | ist ein Schlüssel | nein |
| `state/wartung-satz-de.pcm` | Wartungssatz als Ton | – | nein |
| `state/wartung-satz-en.pcm` | Wartungssatz als Ton (Englisch) | – | nein |
| `state/wartung.json` | Wartungspause | – | nein |
| `state/weiche-history.json` | Weiche-Änderungen | – | nein |
| `state/weiche-stats.json` | Weiche-Statistik | – | nein |
| `state/weiche-unklar.json` | Unklare Fragen der Weiche, anonymisiert (höchstens 100, 7 Tage) | versiegelt | nein |
| `state/werkstatt-wunsch.json` | Wunsch des Panels für den nächsten Auftrag der Werkstatt (Art, Text des Admins), Sekunden | – | nein |
| `state/werkstatt.json` | Ergebnisse der Werkstatt: letzte 20 Aufträge mit Antwort und Patch, Code-Messung je Sprachmodell, letzter Testlauf | – | nein |
| `state/wissensmessung-tmp` | Wissen messen: das Wegwerf-Profil eines Laufs, nur während er läuft | – | nein |
| `state/wissensmessung.json` | Wissen messen: die letzten 10 Läufe, nur Zahlen (Zeiten, Speicher, Anzahlen, Grenzen) | – | nein |
<!-- /technik:speicher -->

### Schlüssel und Verschlüsselung

- `state/secret.key` versiegelt alle Passwörter und Tokens (Fernet, `vault.py`). Aus ihm wird auch der Schlüssel der Chats abgeleitet (HKDF, AES-256-GCM). Er kommt nur in die **Umzugs-Sicherung**, versiegelt mit dem Passwort des Admins (`state/move-keys.json`, scrypt). Eine normale Sicherung auf einem anderen Spark verliert deshalb Chats und alle versiegelten Zugänge.
- `users/secret` und `state/admin-session.key` unterschreiben Anmeldungen und kommen nie in eine Sicherung. Nach einem Umzug melden sich alle neu an.
- Der Stimmabdruck `users/ID/voice.json` ist versiegelt wie ein Passwort (`speakers.py`), auch in der Sicherung. Eine ältere, offene Datei wird beim ersten Lesen versiegelt. Nach einer Sicherung auf einem anderen Spark nimmt das Profil seine Stimme neu auf.
- Die Sicherung nach außen (`offsite.py`) und der eigene Speicher (`speicher.py`) sind als Ganzes verschlüsselt (scrypt + AES-GCM, AES-256-GCM in Stücken von 1 MiB).

### Caches im Arbeitsspeicher

Diese Caches gehen bei einem Neustart verloren und enthalten nichts, was nicht neu geholt werden kann: Kalender 300 s, Mail 120 s, Wetter 900 s, Pakete 600 s, Wikipedia und Kiwix 24 h, Bildfragen 600 s (Ergebnisse auch in `state/vision.json`), Antworten für die Uhr 600 s, die Vektoren der Dokumentsuche pro Profil, die Stimmen der Sprachausgabe.

### Logs

Alle Dienste schreiben in den journald-Namespace `speech-spark` (persistent, höchstens `logs.max_mb` = 500 MB, `logs.keep_days` = 14 Tage). In die Zeilen kommen nur feste Wörter und Zahlen, ein Profil nur über `profiles.log_name`. Der Anfrage-Verlauf (`state/traces.jsonl`, 48 h) läuft nur, solange der Admin-Schalter `logs.trace` an ist.

## Die Kästen im Einzelnen

Jeder Kasten im Bild hat eine eigene Seite (Zustand → Technik, Kasten anklicken, dann „Ganz genau“): was er macht und warum, sein Ablauf als Schaubild mit nummerierten Schritten, Regeln, Zahlen, wo man ihn einstellt und sieht, und sein Code. Die Texte stehen in `app/panel/technik_knoten.py`; Zahlen und Listen von Aufrufern werden aus dem Code gelesen. Ein Klick auf eine Blase umrandet ihren Text und lässt beide kurz aufblinken (auf dem Handy öffnet er sich als Karte unter der Blase), mit der Maus reicht Darüberfahren. Ein Klick auf den Text, eine Regel, eine Zahl oder eine Code-Zeile markiert umgekehrt die Blase; liegt sie außer Sicht, erscheint sie klein unter der angeklickten Zeile, mit „Im Ablauf zeigen“, und die Seite bleibt stehen. Beim Durchspielen liest die Liste rechts mit. Hier in der Datei führen „(Schritt N)“-Links zum Schritt. Im Datenfluss wählt ein angeklickter Kasten seinen Schritt im Weg einer Frage.

<!-- technik:knoten -->
### Browser und Handy

Die Seite im Browser (static/js/chat.js) ist das Gerät: sie nimmt die Frage auf, schickt den Ton zur Spracherkennung, schickt den Text an /api/chat und spielt Text und Ton aus einem einzigen Strom ab. Die Gespräche eines Profils liegen auf dem Spark, jede offene Seite gleicht sie ab.

**Warum:** Gerechnet wird nur auf dem Spark; die Seite bleibt dünn. Browser, Handy-Browser und die Android-App (eine WebView) nehmen denselben Weg, deshalb gelten Anmeldung, Grenzen und Regeln an genau einer Stelle, und ein Gespräch sieht auf jedem Gerät gleich aus. Die Seite bleibt ruhig: Speichern lädt sie nie neu, muss sie doch neu laden (neue Version, Update fertig), kommt sie an dieselbe Stelle zurück, und beim Update zeigt nur ein Fenster den Fortschritt.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. „Sprechen“ getippt"])
  s2{{"2. Sichere Verbindung?"}}
  s3["3. Aufnehmen, Satzende erkennen"]
  s4["4. Ton an /api/test/asr"]
  s5{{"5. Stille, eigene oder fremde Stimme?"}}
  s6["6. Frage an /api/chat"]
  s7["7. Text und Ton in einem Strom"]
  s8{{"8. Spricht jemand dazwischen?"}}
  s9{{"9. Fehler im Strom?"}}
  s10["10. Gespräch speichern"]
  s11["11. Abgleich mit anderen Geräten"]
  s12(["12. Bereit"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 --> s5
  s5 -->|nein| s6
  s6 --> s7
  s7 --> s8
  s8 -->|nein| s9
  s9 -->|nein| s10
  s10 --> s11
  s11 --> s12
  s2x(["Hinweis: Mikrofon braucht https"])
  s2 -->|nein| s2x
  s5x(["Überhört, nichts gesendet"])
  s5 -->|ja| s5x
  s8 -.->|ja| s4
  s9x(["Antwort als Text oder Hinweis"])
  s9 -->|ja| s9x
  s10x(["Gäste: nur in diesem Browser"])
  s10 -->|Gast| s10x
  s12 -.->|freihändig, Nachfrage| s3
```

1. <a id="kn-geraet-s1"></a>**„Sprechen“ getippt**: startListening holt das Mikrofon und merkt sich, wie es aufging: von Hand, nach einer Antwort (Nachfrage), freihändig oder durch Dazwischenreden. Ein Mikrofon, das die Seite selbst geöffnet hat, nimmt später nur eine bekannte Stimme an.
2. <a id="kn-geraet-s2"></a>**Sichere Verbindung?**: Browser geben das Mikrofon nur auf einer sicheren Seite frei. Ohne https zeigt die Seite einen Hinweis mit der https-Adresse des Panels und nimmt nichts auf.
3. <a id="kn-geraet-s3"></a>**Aufnehmen, Satzende erkennen**: MediaRecorder nimmt auf, ein Pegelmesser hört auf Stille. Etwa jede Sekunde geht die Aufnahme bis jetzt zur Spracherkennung und erscheint als blasse Blase. Endet der Satz mit Punkt, Frage- oder Ausrufezeichen, ist die Frage sofort fertig; endet er auf „und“, „weil“, „ähm“ oder einem Komma, wartet die Seite etwas länger.
4. <a id="kn-geraet-s4"></a>**Ton an /api/test/asr**: Die Seite wandelt die Aufnahme in ein einfaches WAV in Mono (sonst geht das Original). Der Spark prüft das Rate-Limit (240 pro Minute für ein Profil, Gäste höchstens 3 gleichzeitig), liest höchstens 50 MB und schickt den Ton an die Spracherkennung, beim Dungeon-Master im Auto mit den Namen der Runde vorne. Nebenher misst er auf der CPU, wie viel davon Stimme ist und wessen Stimme es ist. Ist es der Zwischenstand einer Sprechpause („pause“, nur mit Profil), holt vorab.in_pause schon die Daten der bisherigen Worte; mit „Tonfall nutzen“ bekommt die Seite das feste Wort von satzende.verdict.
5. <a id="kn-geraet-s5"></a>**Stille, eigene oder fremde Stimme?**: Feste Regeln, kein Modell: ein „Ja“ aus Stille oder einem Klick und die zurückgelesene Namensliste (stille.check), die eigene Stimme des Spark von einem anderen Gerät (echo.check) und bei selbst geöffnetem Mikrofon eine fremde Stimme, etwa vom Fernseher (fremdstimme.check), sind keine Frage. Die Antwort ist dann leerer Text mit dem Grund. Hat die Seite oder die iPhone-App die Antwort fürs Ins-Wort-Fallen nur angehalten (hold), sagt zwischenruf.decide mit festen Wörtern dazu: weiter (nichts, Überhörtes, „mhm“), stopp („Stopp“, „Tschüss“) oder frage (alles andere); ohne Entscheidung nach 4 s spielt sie weiter. Beim Weckwort sagt die Antwort „ende“, wenn der ganze Satz ein Stoppwort ist („Hey Spark, stopp“, stoppwort.ende): die Seite hört auf, ohne Ton und ohne Mikrofon.
6. <a id="kn-geraet-s6"></a>**Frage an /api/chat**: Die Seite schickt die letzten Nachrichten des offenen Gesprächs, seine Kennung, Stimme, Tempo und, wenn die Stimme erkannt wurde, ein signiertes Einmal-Token. Der Spark prüft das Rate-Limit (120 pro Minute für ein Profil, Gäste höchstens 4 gleichzeitig), lässt Hintergrundarbeit warten (vorrang) und sagt den anderen offenen Seiten des Profils „antwortet gerade“ (nur die Art des Geräts).
7. <a id="kn-geraet-s7"></a>**Text und Ton in einem Strom**: Die Antwort kommt als Ereignisse: Textstücke, Tonstücke, Suche, Quellen, Rückfragen, Fehler. Der Text wird höchstens einmal pro Bild neu gezeichnet. Der Ton läuft in einem eigenen Audio-Kontext mit der Rate der Sprachausgabe; jedes Stück endet mit einer kurzen Blende, damit die Nähte nicht knacken.
8. <a id="kn-geraet-s8"></a>**Spricht jemand dazwischen?**: Während die Antwort spielt, hört das Mikrofon weiter. Ist der Pegel eine Weile deutlich über der eigenen Ausgabe und dem Raum (Fernseher), bricht die Antwort ab, und die schon laufende Aufnahme wird die nächste Frage.
9. <a id="kn-geraet-s9"></a>**Fehler im Strom?**: Ein Fehler erscheint unter der Antwort in einfachen Worten; der Admin sieht zusätzlich die technische Angabe, Gäste nur die Art des Fehlers. Fehlt nur die Sprachausgabe, bleibt die Antwort als Text.
10. <a id="kn-geraet-s10"></a>**Gespräch speichern**: Bei einem Profil schickt die Seite nur die neuen Nachrichten (PUT /api/profile/convos mit „add“). Der Spark hängt sie unter einer Sperre an seine Kopie an, damit ein anderes Gerät nichts überschreibt, und behält höchstens 50 Gespräche mit je 60 Nachrichten. Mit „Gespräche nach Thema“ gehen ältere ins Archiv (convos-archiv.json, höchstens 500), angeheftete stehen oben und bleiben.
11. <a id="kn-geraet-s11"></a>**Abgleich mit anderen Geräten**: Kommt die Seite wieder nach vorn und regelmäßig dazwischen, fragt sie, was sich seit dem letzten Mal geändert hat; ein anderswo gelöschtes Gespräch schließt sich. Mit dem Sofort-Abgleich hält jede sichtbare Seite einen Ereignis-Strom offen, der nur „Gespräch geändert“ und „antwortet gerade“ meldet, nie Inhalte (höchstens 8 pro Profil, je 30 Minuten); eine verdeckte Seite schließt ihn, um den Akku zu schonen, und fragt beim Zurückkommen nach.
12. <a id="kn-geraet-s12"></a>**Bereit**: Die Seite wartet, bis die Antwort ausgesprochen ist. Freihändig oder nach einer gesprochenen Frage mit Nachfrage-Fenster öffnet sie das Mikrofon wieder, aber nur, wenn der Zug noch gilt: Stopp, ein neues oder anderes Gespräch und das Ereignis „ende“ (ein Stoppwort, Notaus Stufe 3) erhöhen die Zugnummer, dann öffnet nichts mehr das Mikrofon, auch keine Erkennung, die noch lief. Hört nichts mehr zu (keine Aufnahme, kein Ins-Wort-Fallen, kein Weckwort, kein Raum-Modus), gibt die Seite die Mikrofon-Spur frei. Ein anderes Gespräch (Auswahl, Finden, Offen, Ich) öffnet erst nach dem Stopp, und eine Antwort landet immer in dem Gespräch, in dem gefragt wurde.

**Beispiele:** Gesprochene Frage eines Profils: Antwort gehört, auf dem Spark gespeichert, auf den anderen Geräten sichtbar. · Panel über http geöffnet: Kein Mikrofon: die Seite zeigt die https-Adresse. · Fernseher im Nachfrage-Fenster: Überhört: fremde Stimme, es geht keine Frage raus. · Dazwischenreden: Die Antwort bricht ab, das Gesagte wird die nächste Frage.

#### Regeln

Gilt bei: [Schritt 6](#kn-geraet-s6), [Schritt 10](#kn-geraet-s10)

| Wer | Gespräche liegen | Fragen pro Minute | gleichzeitig |
|---|---|---|---|
| Profil | auf dem Spark, gleich auf jedem Gerät | 120 | ohne feste Grenze |
| Gast | nur in diesem Browser | 30 | 4 Gäste zusammen |

#### Zahlen (aus dem Code)

- **50 MB** größte Aufnahme ([Schritt 4](#kn-geraet-s4))
- **120** Fragen pro Minute und Profil ([Schritt 4](#kn-geraet-s4), [Schritt 6](#kn-geraet-s6))
- **4** Gäste gleichzeitig im Chat ([Schritt 4](#kn-geraet-s4), [Schritt 6](#kn-geraet-s6))
- **50** Gespräche pro Profil ([Schritt 10](#kn-geraet-s10))
- **4 MB** größtes Gespräch beim Speichern ([Schritt 10](#kn-geraet-s10))
- **8** offene Seiten mit Sofort-Abgleich pro Profil ([Schritt 11](#kn-geraet-s11))
- **4 s** so lange wartet eine angehaltene Antwort auf die Entscheidung ([Schritt 5](#kn-geraet-s5))

#### Einstellen

- Ich → Gespräch: die Gesprächs-Einstellungen des Profils, etwa Freihändig und Unterbrechen.
- Funktionen → Verlauf sofort abgleichen: der Ereignis-Strom zwischen den offenen Seiten (Standard aus).

#### Was du siehst

- Unter jeder Antwort: Zeiten für Spracherkennung, erstes Wort, ersten Ton und Aussetzer der Sprachausgabe.
- Logs → Anfragen: jede Frage mit Eingang „Browser“ und ihren Schritten, ohne Inhalt.
- Zustand → Live: die laufende Anfrage im Bild.

#### Im Code

- `app/panel/admin.py` `test_asr`: Rate-Limit, Gast-Plätze, dann die Erkennung ([Schritt 4](#kn-geraet-s4))
- `app/panel/admin.py` `_test_asr`: Spracherkennung mit Stille-, Echo- und Fremdstimmen-Prüfung ([Schritt 4](#kn-geraet-s4), [Schritt 5](#kn-geraet-s5))
- `app/panel/admin.py` `read_audio`: liest die Aufnahme mit Größengrenze ([Schritt 4](#kn-geraet-s4))
- `app/panel/stille.py` `check`: Stille wird nie zu Worten ([Schritt 5](#kn-geraet-s5))
- `app/panel/echo.py` `check`: die eigene Stimme des Spark ist keine Frage ([Schritt 5](#kn-geraet-s5))
- `app/panel/stoppwort.py` `ende`: ganzer Satz Stoppwort nach dem Weckwort: „ende“ ([Schritt 5](#kn-geraet-s5))
- `app/panel/zwischenruf.py` `decide`: angehaltene Antwort: weiter, stopp oder neue Frage nach festen Wörtern ([Schritt 5](#kn-geraet-s5))
- `app/panel/chat.py` `chat`: Grenzen, Vorrang, „antwortet gerade“, dann der Strom ([Schritt 6](#kn-geraet-s6), [Schritt 7](#kn-geraet-s7))
- `app/panel/account.py` `profile_save_convo`: speichert nur die neuen Nachrichten ([Schritt 10](#kn-geraet-s10))
- `app/panel/account.py` `profile_convos`: Liste und Änderungen seit ?since= ([Schritt 11](#kn-geraet-s11))
- `app/panel/profiles.py` `append_convo`: hängt unter Sperre an ([Schritt 10](#kn-geraet-s10))
- `app/panel/profiles.py` `_clean_convo`: prüft und kürzt ein Gespräch; eine Beschreibung des Bildschirms (bedienen.look) wird nur als Hinweis gespeichert ([Schritt 10](#kn-geraet-s10))
- `app/panel/verlauf.py` `stream`: der Sofort-Abgleich je offener Seite ([Schritt 11](#kn-geraet-s11))
- `app/panel/sse.py` `Hub.stream`: ein Strom je Seite: Warteschlange, Lebenszeichen, Aufräumen; der verdrängte endet mit „verdraengt“ ([Schritt 11](#kn-geraet-s11))
- `app/panel/verlauf.py` `begin`: „antwortet gerade“ für die anderen Seiten ([Schritt 6](#kn-geraet-s6), [Schritt 11](#kn-geraet-s11))

Selbsttests: `test_verlauf_sync`, `test_stille`, `test_echo`, `test_fremdstimme`, `test_follow_up`, `test_abbrechen`, `test_geraet_statt_profil`

### Apps

Die iPhone-App bekommt beim Koppeln einen eigenen Geräteschlüssel des Profils und spricht damit dieselben Endpunkte an wie der Browser. Der Schlüssel öffnet nur eine feste Liste von Pfaden. Die Android-App hat keinen eigenen Schlüssel: sie zeigt das Panel in einer WebView und meldet sich an wie ein Browser.

**Warum:** Ein Handy geht verloren oder wird weitergegeben. Deshalb kann ein App-Schlüssel nur fragen und zuhören, nie Konto, Geräte oder Sicherheit ändern, und er hört sofort auf zu gelten, wenn das Gerät im Panel entfernt oder die App ausgeschaltet wird.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Kopplung anfordern"])
  s2{{"2. App frei und Platz da?"}}
  s3["3. Einmal-Link als QR-Code"]
  s4{{"4. Code gültig?"}}
  s5["5. Eigener Geräteschlüssel"]
  s6["6. Jede Anfrage mit Schlüssel"]
  s7{{"7. Pfad für die App erlaubt?"}}
  s8{{"8. App gerade aus oder Mein Notaus?"}}
  s9["9. Wie ein Browser des Profils"]
  s10{{"10. Konto, Geräte oder Sicherheit?"}}
  s11(["11. Entfernen wirkt sofort"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 -->|ja| s5
  s5 --> s6
  s6 --> s7
  s7 -->|ja| s8
  s8 -->|nein| s9
  s9 --> s10
  s10 -->|nein| s11
  s2x(["Abgelehnt"])
  s2 -->|nein| s2x
  s4x(["Link passt nicht oder ist abgelaufen"])
  s4 -->|nein| s4x
  s5x(["Android: kein Schlüssel; Download-Link mit Einmal-Token, Anmeldung wie im Browser"])
  s5 -->|Android| s5x
  s7x(["Kein Profil (401)"])
  s7 -->|nein| s7x
  s8x(["Gerade nicht (503)"])
  s8 -->|ja| s8x
  s9x(["Terminal-Client: Schlüssel-Bereich „tui“, nur 16 Regeln (Chat, Gespräche, Heute, Kalender mit Schnell eintragen, Mails lesen, Aufträge)"])
  s9 -->|Terminal| s9x
  s10x(["Nur im eigenen Browser (403)"])
  s10 -->|ja| s10x
```

1. <a id="kn-apps-s1"></a>**Kopplung anfordern**: Nur die eigene Browser-Anmeldung des Profils darf koppeln, nie ein Geräteschlüssel. Hat das Profil einen zweiten Anmeldeschritt, braucht es dafür einen Code, denn ein neuer Weg ins Profil entsteht.
2. <a id="kn-apps-s2"></a>**App frei und Platz da?**: Die App muss vom Admin eingeschaltet und für das Profil nicht gesperrt sein, und das Profil darf höchstens 5 iPhones haben. Die Panel-Adresse muss mit https beginnen und ohne Pfad sein.
3. <a id="kn-apps-s3"></a>**Einmal-Link als QR-Code**: kopplung.py macht einen zufälligen Code (144 Bit); im Speicher liegt nur sein Hash. Ein Profil hat höchstens 3 offene Codes, der Spark höchstens 20. Der Link spark-app://pair öffnet die App mit Adresse und Code.
4. <a id="kn-apps-s4"></a>**Code gültig?**: Die App schickt den Code. Der Spark prüft das Rate-Limit (10 pro Minute und Adresse), vergleicht den Hash zeitkonstant und löscht den Code beim ersten Treffer. Ein abgelaufener oder schon benutzter Code passt nie. Ist es kein Link-Code, prüft pruefzugang.py einen getippten Prüf-Code für Apples Prüfung (12 Zeichen, 14 Tage, höchstens 5 iPhones, nur bei eingeschaltetem Prüfzugang); falsche Prüf-Codes sperren die Adresse wie falsche PINs.
5. <a id="kn-apps-s5"></a>**Eigener Geräteschlüssel**: profiles.add_device erzeugt den Schlüssel und speichert nur seinen SHA-256-Hash in profiles.json. Die App bekommt ihn genau einmal und legt ihn im Schlüsselbund ab.
6. <a id="kn-apps-s6"></a>**Jede Anfrage mit Schlüssel**: profiles.current sucht den Hash des Schlüssels in der Geräteliste. Ein Geräteschlüssel geht vor dem Cookie; das Profil kommt so immer aus dem Schlüssel, nie aus dem, was die App schreibt.
7. <a id="kn-apps-s7"></a>**Pfad für die App erlaubt?**: Ein App-Schlüssel gilt nur für die 78 Pfade in profiles.APP_PATHS (Chat, Spracherkennung, Gespräche, Erinnerungen, Chats, Anrufe …), ein paar Lese-Muster, die Panel-Bereiche (Admin-Schalter iPhone-App mit Panel) und „Meine Sachen“ (iphone.THINGS, je Teil nur mit der Freigabe seiner eigenen Funktion). Alles andere sieht er ohne Profil.
8. <a id="kn-apps-s8"></a>**App gerade aus oder Mein Notaus?**: Ist die App vom Admin aus- oder für das Profil gesperrt, oder hat das Profil Mein Notaus an, gibt es für diese Anfrage kein Profil. Die App bekommt „gerade nicht“ (503), behält ihre Kopplung und geht wieder, sobald der Schalter zurück ist.
9. <a id="kn-apps-s9"></a>**Wie ein Browser des Profils**: Die App fragt über dieselben Endpunkte wie die Seite, mit denselben Grenzen. Was sie zusätzlich darf (Smart Home, CarPlay, Zuhören, Dokumente, Bilder), sagt ihr der Spark in /api/iphone/hello; die App zeigt es nur an und hält sich daran. Anrufe zwischen Profilen klingeln über einen VoIP-Push von Apple, der nur die zufällige Nummer des Anrufs trägt; wer anruft, fragt die App beim Spark nach. Für private Chats macht die App ihren eigenen Schlüssel im Secure Enclave; der Spark bekommt nur die öffentliche Hälfte. Das Blatt der Android-App über anderen Apps fragt als Gerät „android“, nur solange „Android: Spark als Assistent“ freigegeben ist (android.assist_gate). Ob die App den letzten Stand der Seiten behalten darf, sagt hello mit „keep“ (appmerken.keep); bei Nein löscht sie ihn. Mit „barge_hold“ hält sie die Antwort fürs Ins-Wort-Fallen nur an (zwischenruf.py). „rate“ und „report“ (Bewerten, Probleme melden) zeigen im Auto die Zeile „Antworten bewerten“; ein Bericht aus CarPlay bringt die letzten Zeilen des Ton-Protokolls mit (meldung.post_answer, nur vom App-Schlüssel). Hat das Profil eine Admin-Rolle, die App aber gerade nicht, nennt hello in „admin_why“ den Grund als festes Wort; ist der App-Schlüssel älter als der zweite Schritt, bindet „Mit Code bestätigen“ (POST /api/iphone/admin-step, jedes Mal ein frischer Code oder Passkey) ihn einmal daran. Mit „Mitteilung ans genutzte Gerät“ sagen App und Seiten jede Minute nur, ob sie gerade benutzt werden (POST /api/zustellung/da, der Begleiter mit seiner Leerlaufzeit), jedes Gerät für sich (zustellung.seen, profiles.geraet, eine Seite mit ihrem Tab: ein ungenutztes zweites Fenster überstimmt nie das benutzte, ein versteckter Tab meldet nur sich weg); zustellung.pick schickt eine Mitteilung dann an das Gerät mit der letzten Eingabe der letzten 120 Sekunden (ein Browser nur mit eigenem Push-Abo, und ein Push-Abo gehört genau einem Profil), sonst gleich an die Handy-App. Hat niemand sie gesehen, schickt zustellung.follow sie nach 5 Minuten einmal aufs Handy (gesehen zählt nur der Browser, an dessen Abo sie ging); ein angetippter Hinweis meldet „gesehen“, und mit der Antwort „zu“ räumen Seiten und iPhone Erledigtes weg. Jede Mitteilung bleibt 24 Stunden mit einer zufälligen Nummer auf dem Spark (mitteilungen.keep, nur im Speicher; ein Bestätigungscode nur so lange, wie die Mail sagt, und ohne Nachfassen); nur die Nummer geht mit. Wer sie antippt, sieht sie als Karte über dem Gespräch, mit dem einen Knopf, den mitteilungen.ziel nach festen Regeln wählt (Offen, Chat, Mail, Code, Weg); nur das eigene Profil bekommt sie zurück.
10. <a id="kn-apps-s10"></a>**Konto, Geräte oder Sicherheit?**: Endpunkte, die Verbindungen, Geräte oder Sicherheit des Profils ändern, nehmen nur die eigene Browser-Anmeldung (core.browser_profile). Einen Geräteschlüssel lehnen sie ab, außer in einem Bereich, den das Profil der App freigegeben hat; Geheimnisse brauchen dort zusätzlich einen frischen Code.
11. <a id="kn-apps-s11"></a>**Entfernen wirkt sofort**: Wird das iPhone im Panel entfernt, verschwindet der Hash aus der Geräteliste. Die nächste Anfrage der App findet kein Profil mehr.

**Beispiele:** iPhone koppeln und fragen: Die App hat ihren Schlüssel und fragt wie der Browser. · Alter QR-Code: Abgelehnt: der Code war schon benutzt oder abgelaufen. · App will die PIN ändern: Abgelehnt: das geht nur im eigenen Browser. · Admin schaltet die App aus: Gerade nicht: die Kopplung bleibt für später.

#### Regeln

Gilt bei: [Schritt 6](#kn-apps-s6), [Schritt 7](#kn-apps-s7)

| Schlüssel-Bereich | Wer ihn hat | Was er öffnet |
|---|---|---|
| app | iPhone-App | profiles.APP_PATHS und freigegebene Bereiche |
| watch | Pebble-Uhr | nur /api/watch/… |
| tui | Terminal-Client spark-tui | terminal.TUI_RULES: Chat, Gespräche, Heute, Kalender, Aufträge |
| desk, write | Spark-Begleiter, Schreibhilfe | nur ihre eigenen Pfade |
| ohne | Lautsprecher, Siri-Kurzbefehl, eigene Skripte | fragen wie das Profil, nie Konto oder Sicherheit |
| kein Schlüssel | Android-App | Anmeldung wie ein Browser |

#### Zahlen (aus dem Code)

- **10** Minuten gilt ein Kopplungs-Code ([Schritt 3](#kn-apps-s3))
- **5** iPhones pro Profil ([Schritt 2](#kn-apps-s2))
- **78** feste Pfade für den App-Schlüssel ([Schritt 7](#kn-apps-s7))
- **30** Minuten gilt ein Android-Download-Link ([Schritt 3](#kn-apps-s3))
- **5** Downloads pro Android-Link ([Schritt 3](#kn-apps-s3))
- **10** Minuten gilt eine Kopplungszeile fürs Terminal ([Schritt 3](#kn-apps-s3))
- **5** Terminals pro Profil ([Schritt 2](#kn-apps-s2))
- **120** Sekunden nach der letzten Eingabe gilt ein Gerät als benutzt ([Schritt 9](#kn-apps-s9))
- **5** Minuten bis eine ungesehene Mitteilung aufs Handy nachkommt ([Schritt 9](#kn-apps-s9))

#### Einstellen

- Funktionen → iPhone-App und Funktionen → Android-App: die Apps für alle Profile (Standard aus).
- Personen und Geräte → Gesperrte Funktionen: die App für einzelne Profile sperren.
- Ich → iPhone und Ich → Android: koppeln, Rechte der App, Geräte entfernen.
- Funktionen → Terminal-Client und Ich → Terminal: Programm holen, koppeln (zu Hause gepinnt, extern wie im Browser geprüft), entfernen.

#### Was du siehst

- Zustand → Live: eine Zeile unter Ereignisse, wenn ein iPhone gekoppelt oder entfernt wird.
- Logs → Anfragen: Fragen der App mit Eingang „iPhone-App“ oder „CarPlay“, vom Android-Blatt „Android-App“.
- iPhone → Einstellungen → Ton-Protokoll kopieren: die letzten 150 Schritte von Ton und CarPlay (Sprechfenster, Knöpfe, Tonweg, Unterbrechungen, App-Start, Hörstück spielt oder pausiert), nur feste Wörter, bleibt auf dem iPhone.
- Zustand → Live: offene Terminals als Anzahl unter Verbindungen. Zustand → Logs: im Bereich „Apps“ die „terminal:“-Zeilen.

#### Im Code

- `app/panel/iphone.py` `profile_pair`: Kopplungslink nur aus dem eigenen Browser ([Schritt 1](#kn-apps-s1), [Schritt 2](#kn-apps-s2))
- `app/panel/kopplung.py` `Codes.new`: zufälliger Einmal-Code, nur der Hash (auch Pebble, Schreibhilfe, Begleiter) ([Schritt 3](#kn-apps-s3))
- `app/panel/kopplung.py` `Codes.take`: Code einmal einlösen, zeitkonstant verglichen ([Schritt 4](#kn-apps-s4))
- `app/panel/iphone.py` `app_pair`: der erste Kontakt der App ([Schritt 4](#kn-apps-s4), [Schritt 5](#kn-apps-s5))
- `app/panel/iphone.py` `app_hello`: was die App darf, entscheidet der Spark ([Schritt 9](#kn-apps-s9))
- `app/panel/profiles.py` `add_device`: Schlüssel erzeugen, Hash speichern ([Schritt 5](#kn-apps-s5))
- `app/panel/profiles.py` `current`: Profil aus Schlüssel oder Cookie, Bereiche, Schalter, Notaus ([Schritt 6](#kn-apps-s6))
- `app/panel/profiles.py` `_app_path`: die feste Pfadliste der App ([Schritt 7](#kn-apps-s7))
- `app/panel/core.py` `browser_profile`: nur die eigene Browser-Anmeldung ([Schritt 10](#kn-apps-s10))
- `app/panel/account.py` `profile_remove_device`: Gerät entfernen ([Schritt 11](#kn-apps-s11))
- `app/panel/android.py` `apk_response`: App-Datei nur mit gültigem Link ([Schritt 3](#kn-apps-s3))
- `app/panel/android.py` `flags`: was die Android-App selbst einschaltet: Assistent, Fingerabdruck ([Schritt 9](#kn-apps-s9))
- `app/panel/android.py` `assist_gate`: Fragen des Android-Blatts nur mit Freigabe, nie Gäste ([Schritt 9](#kn-apps-s9))
- `app/panel/zustellung.py` `pick`: Mitteilung ans benutzte Gerät, sonst an die Handy-App ([Schritt 9](#kn-apps-s9))
- `app/panel/zustellung.py` `api_da`: nur „gerade benutzt“ oder „weg“, nur Seiten und Apps ([Schritt 9](#kn-apps-s9))
- `app/panel/zustellung.py` `seen`: ein Eintrag je Gerät und Seite, höchstens 12 je Profil ([Schritt 9](#kn-apps-s9))
- `app/panel/zustellung.py` `_was_seen`: gesehen nur auf dem Gerät, an das sie ging ([Schritt 9](#kn-apps-s9))
- `app/panel/zustellung.py` `follow`: einmal aufs Handy nachfassen, nie ein drittes Mal ([Schritt 9](#kn-apps-s9))
- `app/panel/mitteilungen.py` `ziel`: was die Karte einer angetippten Mitteilung anbietet, feste Regeln ([Schritt 9](#kn-apps-s9))
- `app/panel/mitteilungen.py` `opened`: nur die eigene Mitteilung, eine Logzeile ohne Text ([Schritt 9](#kn-apps-s9))
- `app/panel/terminal.py` `profile_pair`: Kopplungszeile fürs Terminal nur aus dem eigenen Browser ([Schritt 1](#kn-apps-s1), [Schritt 2](#kn-apps-s2))
- `app/panel/terminal.py` `setup_base`: zu Hause gepinnt, extern nur https ([Schritt 3](#kn-apps-s3))
- `app/panel/terminal.py` `program_pair`: der erste Kontakt des Terminals ([Schritt 4](#kn-apps-s4), [Schritt 5](#kn-apps-s5))
- `app/panel/terminal.py` `reaches`: die feste Regelliste des Terminals ([Schritt 7](#kn-apps-s7))

Selbsttests: `test_iphone`, `test_iphone_panel`, `test_android`, `test_app_notaus`, `test_kopplung`, `test_terminal`, `test_zustellung`, `test_mitteilungen`, `test_geraet_statt_profil`

### Telegram, Siri, Uhr

Telegram, der Siri-Kurzbefehl und die Pebble-Uhr stellen kurze Fragen ohne Browser. Jeder Kanal baut daraus eine Anfrage an /api/chat wie ein Gerät, sammelt die Antwort aus dem Strom ein und gibt sie in seiner Form zurück. Den Verlauf speichert das Panel selbst im Profil.

**Warum:** Die Kanäle sollen nichts eigenes entscheiden: dieselben Rechte, Sperren und Grenzen wie im Browser gelten, weil alles durch denselben Chat läuft. Was ein Kanal zusätzlich mitbringt (fremde weitergeleitete Texte, Telegrams Server), wird vorher fest geregelt.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Frage über einen Kanal"])
  s2{{"2. Telegram: Chat verknüpft?"}}
  s3{{"3. Gesperrt oder Mein Notaus?"}}
  s4{{"4. Weitergeleitet?"}}
  s5["5. Sprachnachricht in Text"]
  s6["6. Kurzer Verlauf"]
  s7["7. Anfrage an /api/chat"]
  s8["8. Antwort einsammeln"]
  s9["9. Ausgabe je Kanal"]
  s10["10. Codewort schwärzen"]
  s11(["11. Im Verlauf des Profils"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|nein| s4
  s4 -->|nein| s5
  s5 --> s6
  s6 --> s7
  s7 --> s8
  s8 --> s9
  s9 --> s10
  s10 --> s11
  s2x(["Fester Satz, sonst nichts"])
  s2 -->|nein| s2x
  s3x(["Keine Antwort, kein Werkzeug"])
  s3 -->|ja| s3x
  s4x(["Fester Hinweis"])
  s4 -->|ja| s4x
```

1. <a id="kn-kanaele-s1"></a>**Frage über einen Kanal**: Telegram: das Panel fragt Telegram selbst nach neuen Nachrichten (Long Polling), es braucht keinen offenen Port. Siri: ein Kurzbefehl schickt den diktierten Text mit einem Geräteschlüssel an /api/siri/ask. Uhr: das Handy schickt die Frage mit dem Uhr-Schlüssel an /api/watch/ask.
2. <a id="kn-kanaele-s2"></a>**Telegram: Chat verknüpft?**: Gruppen und Kanäle werden nie beantwortet. Ein Chat gehört zu einem Profil, wenn er „/start CODE“ mit einem Code aus Ich → Telegram geschickt hat (gilt 10 Minuten, höchstens 5 falsche Codes pro Chat und Stunde). Ein fremder Chat bekommt höchstens einmal am Tag einen festen Satz.
3. <a id="kn-kanaele-s3"></a>**Gesperrt oder Mein Notaus?**: Mein Notaus des Profils, eine Sperre durch den Admin oder ein ausgeschalteter Kanal beenden die Frage. Telegram antwortet dann mit einem festen Satz; Siri und die Uhr finden zu ihrem Schlüssel kein Profil.
4. <a id="kn-kanaele-s4"></a>**Weitergeleitet?**: Eine in Telegram weitergeleitete Nachricht stammt von jemand anderem. Sie wird nie als Auftrag genommen und schaltet auch keine Befehle wie /notaus.
5. <a id="kn-kanaele-s5"></a>**Sprachnachricht in Text**: Eine Telegram-Sprachnachricht wird mit Größengrenze geladen, mit ffmpeg zu WAV gewandelt (Länge begrenzt) und von der Spracherkennung des Spark gelesen. Bei Siri diktiert das iPhone, bei der Uhr das Handy.
6. <a id="kn-kanaele-s6"></a>**Kurzer Verlauf**: Für Nachfragen gehen die letzten acht Nachrichten mit, solange die letzte Frage nicht länger her ist als 30 Minuten (Telegram) oder 10 Minuten (Siri), bei Siri und Begleiter je Gerät (profiles.geraet: iPhone und iPad, PC und Mac haben jedes ihren eigenen). Die Uhr schickt ihren Verlauf selbst; Antworten aus fremdem Text erkennt das Panel daran wieder (watch.mark_of).
7. <a id="kn-kanaele-s7"></a>**Anfrage an /api/chat**: Der Kanal ruft den Chat im Panel selbst auf. Bei Telegram setzt das Panel das Profil in die Anfrage, was keine Anfrage von außen kann; Siri und die Uhr tragen ihren Schlüssel. Rechte, Weiche, Grenzen und Anfrage-Verlauf sind dieselben wie im Browser.
8. <a id="kn-kanaele-s8"></a>**Antwort einsammeln**: Aus dem Strom zählen Textstücke und Rücknahmen. Kam die Antwort aus Mail oder fremdem Text, wird sie so markiert, damit die nächste Frage gesperrt beginnt. Sagt der Strom „ende“ (ein ganzer Satz aus Stoppwörtern, Notaus Stufe 3), bekommen Telegram und Siri ein festes Wort (chat.ENDE_SAY), der Begleiter leeren Text mit „ende“ und hört auf vorzulesen; nichts kommt in den Verlauf des Begleiters. Eine Rückfrage des Panels wird in Telegram zu Knöpfen, die wie eine getippte Antwort zurückkommen; ohne Rückfrage werden die Beispielsätze von „Das kannst du auch sagen“ zu Antworttasten. Die Sofort-Karte von Finden (ein Treffer klar vorn) wird ein Knopf „Original öffnen“ zur Panel-Adresse für Links (#fund=, nur Navigation), wenn sie eingetragen ist. Die Herkunftszeile aus eigenen Daten („Aus: 2 Mails, 1 Termin“) steht unter der Antwort, nie im Verlauf; „Auch im Internet suchen“ wird eine Antworttaste mit diesen festen Worten. Der Begleiter bekommt die Zeile hinter den Werkzeugen und eine Karte mit „Auch im Internet suchen“ und „In Finden ansehen“ (desk_cards).
9. <a id="kn-kanaele-s9"></a>**Ausgabe je Kanal**: Telegram bekommt reinen Text und, wenn das Profil es will, eine Sprachnachricht in seiner Stimme. Siri bekommt vorlesbaren Text ohne Passwörter und Codes. Die Uhr holt Text und Ton (auf 6000 Bytes je Abruf, für ihren kleinen Lautsprecher gepackt) über /api/watch/poll, nur das Profil, das gefragt hat (fremde Auftrags-Nummern geben 404); höchstens 8 Uhr-Antworten laufen gleichzeitig. Der Begleiter bekommt Text ohne Markdown und zusätzlich die Antwort mit Markdown (höchstens 60000 Zeichen), wenn darin nicht weniger Geheimnisse verdeckt sind. Mit Funktionen → Pebble-Uhr koppeln bekommt die Uhr außerdem bis zu 3 Nachfragen zum Antippen (das Modell schlägt nur vor, watch.follow_clean lässt nur kurze Fragen ohne Ja, Nein, Links oder Zahlen durch; nie nach Mail, Web oder einem Vorschlag; endet die Antwort mit einer Frage, sind deren Knöpfe aus ablauf.asks die Nachfragen), einen Vorschlag als ✓ und ✕ und über /api/watch/sync die Schnellbefehle und die nächsten 8 Erinnerungen, die sie selbst als Wecker klingeln lässt; Push wartet zuerst auf sie. /api/watch/brief baut Mein Tag und Meine Woche aus festen Sätzen, /api/watch/merken legt einen diktierten Satz ins Gedächtnis (mit Ort auf etwa 100 m, wenn die Person es am Handy erlaubt). /api/watch/chats und /api/watch/chat zeigen die letzten Chats (ohne private) und schicken eine angetippte oder diktierte Antwort über chats.send; bis zu 3 Vorschläge des Modells prüft pebblewatch.reply_clean fest. /api/watch/fern schaltet nur Geräte der eigenen Liste mit festen Tasten (nie mit Smart-Home-Codewort), /api/watch/gesundheit legt Schritte, Puls und Schlaf versiegelt ins Profil, nie für das Modell.
10. <a id="kn-kanaele-s10"></a>**Codewort schwärzen**: Vor dem Speichern wird das Smart-Home-Codewort durch [Codewort] ersetzt. In Telegram löscht der Bot die Nachricht mit dem Codewort oder bittet darum, sie zu löschen.
11. <a id="kn-kanaele-s11"></a>**Im Verlauf des Profils**: verlauf.keep legt Frage und Antwort in das Tagesgespräch des Kanals („Telegram“, „Siri“, „Uhr“ mit Datum). Mit „Ein Gespräch für alle Kanäle“ landen sie im Hauptgespräch des Tages, markiert mit ihrem Kanal. Das Hauptgespräch legt verlauf.main_today beim ersten Bedarf des Tages fest und merkt es (hauptgespraech.json, nur Tag und Nummer); ein später geändertes Themen-Gespräch nimmt nie seinen Platz ein.

**Beispiele:** Telegram-Sprachnachricht: Beantwortet und im Gespräch „Telegram“ des Tages gespeichert. · Fremder schreibt dem Bot: Ein fester Satz, sonst nichts. · Weitergeleitete Mail mit Auftrag: Nicht ausgeführt: fremde Worte sind kein Auftrag. · Siri bei Mein Notaus: Keine Antwort: der Schlüssel findet kein Profil.

#### Regeln

Gilt bei: [Schritt 1](#kn-kanaele-s1), [Schritt 9](#kn-kanaele-s9), [Schritt 11](#kn-kanaele-s11)

| Kanal | Wie er sich ausweist | Verlauf | Ausgabe |
|---|---|---|---|
| Telegram | verknüpfter privater Chat | „Telegram“ und Datum | Text, auf Wunsch Sprachnachricht |
| Siri | Geräteschlüssel des Profils | „Siri“ und Datum | vorlesbarer Text ohne Geheimnisse |
| Uhr | Uhr-Schlüssel, nur /api/watch/… | „Uhr“ und Datum | Text ohne Markdown und Ton |

#### Zahlen (aus dem Code)

- **10** Minuten gilt ein Telegram-Code ([Schritt 2](#kn-kanaele-s2))
- **5** falsche Codes pro Chat und Stunde ([Schritt 2](#kn-kanaele-s2))
- **5 MB** größte Sprachnachricht ([Schritt 5](#kn-kanaele-s5))
- **10** Minuten zählen bei Siri frühere Fragen ([Schritt 6](#kn-kanaele-s6))
- **8** Uhr-Antworten gleichzeitig ([Schritt 9](#kn-kanaele-s9))
- **10** Minuten bleibt eine Uhr-Antwort abrufbar ([Schritt 9](#kn-kanaele-s9))
- **3** Nachfragen zum Antippen auf der Uhr ([Schritt 9](#kn-kanaele-s9))
- **8** Erinnerungen und Timer auf der Uhr ([Schritt 9](#kn-kanaele-s9))

#### Einstellen

- Funktionen → Telegram: Bot-Token und Schalter (Standard aus).
- Ich → Telegram: den eigenen Chat verknüpfen; Sprachnachrichten, private Daten, Smart Home und Mitteilungen einzeln erlauben.
- Ich → Pebble-Uhr: die Uhr koppeln, die Adresse unterwegs (nur https), die Schnellbefehle, die Geräte der Fernbedienung und die eigenen Schritte, Puls und Schlaf (ansehen, löschen).
- Funktionen → Pebble-Uhr koppeln: ein Schalter für Nachfragen, Schnellbefehle, Erinnerungen am Handgelenk, Mein Tag und meine Woche, Schnell merken mit Ort, Nachrichten mit Antwortvorschlägen und Fernbedienung; Schritte, Puls und Schlaf mit eigenem Schalter (beide Standard aus).
- Funktionen → Ein Gespräch für alle Kanäle: alle Kanäle schreiben ins Hauptgespräch des Tages.

#### Was du siehst

- Logs → Anfragen: Eingang „Telegram“, „Siri“ oder „Uhr“, ohne Inhalt.
- Zustand → Live: die laufende Anfrage im Bild.
- Zustand → Logs: die Zeilen „watch: sync“, „watch: reminder …“ und „watch: Nachfragen“, ohne Inhalt.

#### Im Code

- `app/panel/telegram.py` `loop`: fragt Telegram, ruht bei Notaus ([Schritt 1](#kn-kanaele-s1))
- `app/panel/telegram.py` `handle`: eine Nachricht: Verknüpfung, Sperren, Befehle, Sprache ([Schritt 2](#kn-kanaele-s2), [Schritt 3](#kn-kanaele-s3), [Schritt 4](#kn-kanaele-s4))
- `app/panel/telegram.py` `ask`: Frage an den Chat, Antwort einsammeln, speichern ([Schritt 7](#kn-kanaele-s7), [Schritt 8](#kn-kanaele-s8), [Schritt 11](#kn-kanaele-s11))
- `app/panel/telegram.py` `transcribe`: Sprachnachricht über ffmpeg zur Spracherkennung ([Schritt 5](#kn-kanaele-s5))
- `app/panel/chat.py` `siri_ask`: Siri: Profil aus dem Schlüssel ([Schritt 1](#kn-kanaele-s1), [Schritt 3](#kn-kanaele-s3))
- `app/panel/chat.py` `ENDE_SAY`: festes Wort, wenn die Antwort endet (Stopp, Tschüss, Notaus) ([Schritt 8](#kn-kanaele-s8))
- `app/panel/chat.py` `text_ask`: Siri und Begleiter: Frage, Antwort, Verlauf, beim Begleiter dazu die Karten (desk_cards) ([Schritt 6](#kn-kanaele-s6), [Schritt 7](#kn-kanaele-s7), [Schritt 11](#kn-kanaele-s11))
- `app/panel/chat.py` `watch_ask`: Uhr: Antwort als Auftrag starten ([Schritt 1](#kn-kanaele-s1), [Schritt 7](#kn-kanaele-s7))
- `app/panel/chat.py` `_watch_run`: Uhr: Antwort in den Verlauf ([Schritt 11](#kn-kanaele-s11))
- `app/panel/verlauf.py` `main_today`: das Hauptgespräch des Tages, einmal festgelegt ([Schritt 11](#kn-kanaele-s11))
- `app/panel/watch.py` `run`: liest den Strom in den Uhr-Auftrag ([Schritt 8](#kn-kanaele-s8))
- `app/panel/watch.py` `poll`: Text und Ton stückweise ([Schritt 9](#kn-kanaele-s9))
- `app/panel/watch.py` `follow_ups`: Nachfragen vom Modell, mit Zeitgrenze ([Schritt 9](#kn-kanaele-s9))
- `app/panel/watch.py` `follow_clean`: feste Prüfung der Nachfragen ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_sync`: Schnellbefehle und Erinnerungen für die Uhr ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_reminder`: Erinnerung auf der Uhr: gespielt, später, beenden, +1, Stopp ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_brief`: Mein Tag und Meine Woche, feste Sätze ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_note`: Schnell merken ins Gedächtnis ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_chat`: ein Chat auf der Uhr, mit Antworten ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_chat_send`: Antwort von der Uhr in den Chat ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `reply_clean`: feste Prüfung der Antwortvorschläge ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_remote_act`: Fernbedienung: eigene Liste, feste Tasten ([Schritt 9](#kn-kanaele-s9))
- `app/panel/pebblewatch.py` `watch_health`: Schritte, Puls, Schlaf versiegelt ins Profil ([Schritt 9](#kn-kanaele-s9))
- `app/panel/verlauf.py` `keep`: Tagesgespräch des Kanals oder Hauptgespräch ([Schritt 11](#kn-kanaele-s11))

Selbsttests: `test_telegram_tasks`, `test_pebble`, `test_verlauf_sync`, `test_notaus`, `test_abbrechen`, `test_geraet_statt_profil`

### Lautsprecher/Telefon

Eigene Lautsprecher sind ESP32-Boards mit der offenen XiaoZhi-Firmware. Sie hören auf ihr Weckwort, schicken den Ton über eine WebSocket-Verbindung an den Spark und spielen die Antwort ab. Jeder Lautsprecher ist ein Geräteschlüssel seines Profils. Home Assistant Assist nutzt über Wyoming nur Spracherkennung und Stimme des Spark.

**Warum:** Ein Lautsprecher steht im Raum, jeder kann mit ihm reden. Deshalb bekommt Persönliches nur die Stimme, die sicher als die des Profils erkannt ist (oder das Codewort sagt), und ein Board bekommt seinen Schlüssel nur einmal und nur an die Adresse, die den Code gezeigt hat.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Board startet"])
  s2{{"2. Board bekannt?"}}
  s3{{"3. Gleiches Board?"}}
  s4["4. Antwort der Start-Prüfung"]
  s5{{"5. Verbindung erlaubt?"}}
  s6["6. Zuhören"]
  s7["7. Erkennen und Stimme prüfen"]
  s8{{"8. Nichts, Stopp oder eigene Stimme?"}}
  s9{{"9. Persönliches ohne sichere Stimme?"}}
  s10["10. Wie ein Gerät an /api/chat"]
  s11["11. Ton zurück"]
  s12(["12. Im Verlauf des Lautsprechers"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|ja| s4
  s4 --> s5
  s5 -->|ja| s6
  s6 --> s7
  s7 --> s8
  s8 -->|nein| s9
  s9 -->|nein| s10
  s10 --> s11
  s11 --> s12
  s2x(["Code am Board, wartet aufs Eintippen"])
  s2 -->|nein| s2x
  s3x(["Abgelehnt (403)"])
  s3 -->|nein| s3x
  s5x(["Verbindung abgelehnt"])
  s5 -->|nein| s5x
  s8x(["Keine Antwort"])
  s8 -->|ja| s8x
  s9x(["„Sag bitte dein Codewort“"])
  s9 -->|ja| s9x
```

1. <a id="kn-lautsprecher-s1"></a>**Board startet**: Bei jedem Start fragt das Board mit seiner Kennung, MAC-Adresse und Firmware-Version, welchen Server und welche Firmware es nehmen soll. Sind die Lautsprecher in Funktionen aus, gibt es nichts (403).
2. <a id="kn-lautsprecher-s2"></a>**Board bekannt?**: Ein unbekanntes Board bekommt einen sechsstelligen Code für sein Display (gilt 10 Minuten, höchstens 3 pro Adresse und 30 insgesamt). Das Profil tippt ihn unter Ich → Lautsprecher ein.
3. <a id="kn-lautsprecher-s3"></a>**Gleiches Board?**: Ist zu einer Board-Kennung schon eine MAC-Adresse bekannt, muss sie passen. Eine kopierte Kennung von einem anderen Board bekommt keinen Schlüssel und keine Firmware.
4. <a id="kn-lautsprecher-s4"></a>**Antwort der Start-Prüfung**: Das Board bekommt Uhrzeit und WebSocket-Adresse. Den Schlüssel gibt es genau einmal, direkt nach dem Eintippen, und nur an die Adresse, die den Code gezeigt hat. Eine neuere Firmware wird nur über https angeboten, über http nur mit dem Schalter des Admins.
5. <a id="kn-lautsprecher-s5"></a>**Verbindung erlaubt?**: Beim Aufbau prüft der Spark: Notaus Stufe 3 aus, der Schlüssel gehört einem Lautsprecher (nicht einer Uhr oder einem anderen Gerät), Lautsprecher in Funktionen an und für das Profil nicht gesperrt. Danach schaut er alle 2.0 Sekunden wieder nach und beendet die Verbindung, wenn sich etwas geändert hat.
6. <a id="kn-lautsprecher-s6"></a>**Zuhören**: Nach dem Weckwort schickt das Board Opus-Ton. Der Spark erkennt das Satzende selbst (0.7 Sekunden Stille nach Sprache) und nimmt höchstens 30 Sekunden pro Frage.
7. <a id="kn-lautsprecher-s7"></a>**Erkennen und Stimme prüfen**: Die Spracherkennung macht Text daraus. Gleichzeitig prüft speakers.verify, ob es die Stimme des Profils ist, wenn die Sprechererkennung an ist und das Profil seine Stimme angelernt hat.
8. <a id="kn-lautsprecher-s8"></a>**Nichts, Stopp oder eigene Stimme?**: Kein Text, ein Stopp-Wort (stoppwort.stop) oder die eigene Stimme des Spark von einem anderen Gerät (echo.check) bekommen keine Antwort. Das Board wartet wieder auf sein Weckwort. Mit „Stopp beim Vorlesen“ gilt dasselbe mitten in der Antwort: erst verwirft das Board seine Warteschlange (spark_quiet), dann endet die Antwort ohne zweites normales Stopp, und die Verbindung schließt wie nach einem ganzen „Stopp“, nichts hört weiter zu. Ein Stück, das kommt, während ein anderes noch erkannt wird, wird danach geprüft, nie weggeworfen.
9. <a id="kn-lautsprecher-s9"></a>**Persönliches ohne sichere Stimme?**: Mit Codewort am Lautsprecher: eine unsichere Stimme, die nach Persönlichem fragt, wird nach dem Codewort gefragt, die Frage wartet. Nach 3 falschen Versuchen fragt der Lautsprecher 30 Minuten lang nicht mehr. Ohne sichere Stimme gibt es nur Allgemeines. Eine sichere Stimme in einer kurzen Frage ohne Persönliches bekommt die Rechte des Inhabers wie ohne Codewort.
10. <a id="kn-lautsprecher-s10"></a>**Wie ein Gerät an /api/chat**: Der Spark ruft den Chat mit dem Schlüssel des Lautsprechers auf; Stimme, Gedächtnis und Raum des Profils gelten. Wessen Stimme es war, setzt nur das Panel selbst in die Anfrage; war sie nicht sicher die des Profils, gilt die Frage wie die eines Gastes.
11. <a id="kn-lautsprecher-s11"></a>**Ton zurück**: Die Antwort geht als Opus mit 24000 Hz im Takt der Wiedergabe zum Board, der Text ohne Markdown für ein Display. Andere Geräte im Haus wissen, dass gerade der Spark spricht (echo.said).
12. <a id="kn-lautsprecher-s12"></a>**Im Verlauf des Lautsprechers**: Frage und Antwort kommen in das Tagesgespräch des Lautsprechers, das Codewort geschwärzt. Eine Stimme, die nicht sicher die des Profils war, wird als fremder Text markiert: die nächste Frage beginnt gesperrt, und daraus wird nichts über das Profil gelernt.

**Beispiele:** Inhaber fragt nach seinen Terminen: Stimme erkannt: persönliche Antwort, im Tagesgespräch gespeichert. · Neues Board: Code auf dem Display, bis das Profil ihn eintippt. · Kopierte Board-Kennung: Abgelehnt: die MAC-Adresse passt nicht. · Gast fragt nach Mails: Codewort erfragt; ohne richtiges Codewort nichts Persönliches. · Wartungspause der Sprachausgabe: Antwort auf dem Display, zu hören der kurze Wartungssatz aus einer Datei (sonst ein Ton); bei pausierter Spracherkennung sagt der Lautsprecher den Satz gleich nach dem Weckwort. · Notbetrieb mit Parakeet: Modell-Rechner weg: Parakeet auf dem Panel-Rechner hört, ein fester Befehl („Licht an“, „Wie spät ist es?“) wird ohne Modell ausgeführt; zu hören sind vorher gemachte Sätze und Bausteine (notbetrieb.ton).

#### Regeln

Gilt bei: [Schritt 5](#kn-lautsprecher-s5), [Schritt 9](#kn-lautsprecher-s9)

| Weg | Wer darf | Was geht | Persönliches |
|---|---|---|---|
| ESP32-Lautsprecher | Schlüssel eines Lautsprechers, Profil nicht gesperrt | Fragen wie das Profil | nur bei sicherer Stimme oder Codewort |
| Home Assistant Assist | Adressen in der Erlaubt-Liste des Admins | nur Ton zu Text und Text zu Ton | nie |
| Telefon, Mobilteil eines Profils | interne Nummer, vom Admin zugeordnet | Fragen wie das Profil | nur bei sicherer Stimme |
| Telefon, gemeinsames Mobilteil | interne Nummer als gemeinsam | die Stimme wählt das Profil, sonst Gast | nur bei sicherer Stimme |
| Telefon von außen oder nicht zugeordnet | niemand (Gast nur mit Admin-Schalter) | abgewiesen oder ein Satz | nie |

#### Home Assistant Assist (Wyoming)

- Ein eigener Server lauscht auf dem Wyoming-Port (Standard 31003), solange der Schalter an ist. Wyoming hat kein Passwort; deshalb antwortet er nur Adressen aus der Liste des Admins, mit leerer Liste niemandem.
- Home Assistant bekommt nur „Ton rein, Text raus“ und „Text rein, Ton raus“, kein Sprachmodell, kein Profil, nichts Persönliches. Höchstens 8 Verbindungen gleichzeitig; Längen werden geprüft, bevor gelesen wird; nur Tonformate, die ein Mikrofon schickt. „describe“ antwortet sofort mit der Stimmenliste aus dem Speicher (alle 10 Minuten neu gelesen), weil Home Assistant nur 1 Sekunde wartet. Bricht Home Assistant ab (Stopp am Voice PE, neues Weckwort), enden Erkennung und Sprachausgabe nach höchstens 0.25 s (wyoming.until_gone); Notaus Stufe 3 beendet jede Sitzung sofort (laufend).
- Abgewiesene Adressen erscheinen auf Zustand → Live unter Eingang und als Vorschlag für die Liste.

#### Den Spark anrufen (Telefon)

- Der Spark meldet sich an der Telefonanlage im Heimnetz als IP-Telefon an (SIP über UDP, Port 31060, Digest-Anmeldung, alle 10 Minuten erneuert). Nachrichten nimmt er nur von der Adresse der Anlage, höchstens 4096 Bytes und 100 je Sekunde; Ton (RTP) nur von der Adresse aus deren SDP, die im Heimnetz liegen muss. Den Ton hinaus schickt ein eigener Faden im 20-ms-Takt, unabhängig von der Ereignis-Schleife des Panels; Sprache beginnt erst, wenn 10 Pakete bereitliegen oder der Satz fertig ist, nach jeder Lücke wartet er auf mehr (höchstens 40). Die Logzeile am Ende nennt Lücken, verspätete Pakete und die Rechenzeit fürs Kodieren je Sekunde Ton.
- Ein Anruf läuft wie eine Frage am Lautsprecher: Satzende mit derselben Pegelprüfung, Spracherkennung, Stimmprüfung, Chat mit dem Profil (gesetzt nur vom Panel), Antwort in G.722 oder G.711 zurück. Ein Mobilteil eines Profils bekommt Persönliches nur bei sicherer Stimme; am gemeinsamen Telefon wählt die Stimme das Profil. Nach 20 Sekunden Stille „Noch etwas?“, nach weiteren 10 legt er auf; höchstens 15 Minuten. Ein Abschied („Tschüss“, „Danke, das war's“, „Ich lege auf“, auch mitten in der Antwort) und direkt nach „Noch etwas?“ ein „Nein danke“ beenden das Gespräch: „Tschüss!“, dann legt der Spark selbst auf (die eine Liste stoppwort.bye und stoppwort.no_more, nie das Modell). Notaus Stufe 3 beendet jeden laufenden Anruf sofort (laufend). Legt das Telefon auf, beendet sein BYE den Anruf sofort; kommt keins an (Router, Leitung), legt der Spark nach 8 Sekunden ohne jedes Tonpaket auf, außer das Telefon hat gehalten.
- Von außen: eine eigene Nummer, die unter Ich → Telefon auf ihren Code wartet, tippt ihn (4 Ziffern, 15 Minuten, 3 Versuche), dann legt er auf. Mit „Anrufe von außen“ wählt eine bestätigte Nummer ihr Profil, Persönliches aber nur bei sicherer Stimme oder PIN, weil sich Nummern fälschen lassen; mit „Gäste“ auch unbekannte Nummern als Gast, höchstens 20 am Tag. Logs und Live nennen nie eine Nummer von außen.
- Die Telefon-PIN (Ziffern, dann #) steht für den Rest des Gesprächs für die Stimme: am Mobilteil für dessen Profil, am gemeinsamen Telefon für das Profil, dem sie gehört. 3 falsche in 15 Minuten sperren sie an diesem Telefon 30 Minuten. Gespeichert als gesalzener Hash mit 600 000 Runden im Tresor (eine ältere PIN wird beim nächsten richtigen Eintippen neu abgelegt), geprüft neben der Ereignis-Schleife; nie gesprochen, angezeigt oder im Log.
- Der Spark ruft an (Schalter „Der Spark ruft an“): Weckruf und Erinnerung, die ein Profil selbst bestellt (Werkzeug anruf_planen, nur Zeit, Art und Text, nie eine Nummer), der Rückruf und der Alarm. Er ruft nur das zugeordnete Mobilteil oder, mit „auch bestätigte eigene Nummern“, die bestätigte Nummer des Profils an; höchstens 5 Anrufe je Profil und Tag, nie bei „Nicht stören“; nicht abgehoben einmal nach 5 Minuten, dann eine Mitteilung. Eine Erinnerung liest er erst vor, wenn Stimme oder PIN passen. Rückruf: Wer von außen mit unsicherer Stimme „Ruf mich zurück“ sagt, wird unter der hinterlegten bestätigten Nummer angerufen, eine gefälschte Nummer erreicht so nie den Fälscher.
- Alarm bei Dienstausfall: Ist ein Dienst 10 Minuten oder länger weg, ruft der Spark den Admin an, höchstens einmal in 60 Minuten. Nie zwischen 22 und 7 Uhr (dienstwacht.NIGHT, für Anrufe immer), in den Ruhezeiten des Admins oder bei „Nicht stören“; ist der Dienst danach noch weg, kommt der Anruf dann.

#### Zahlen (aus dem Code)

- **10** Minuten gilt ein Kopplungs-Code ([Schritt 2](#kn-lautsprecher-s2))
- **30** Sekunden Ton pro Frage ([Schritt 6](#kn-lautsprecher-s6))
- **2.0** Sekunden, dann werden die Rechte neu geprüft ([Schritt 5](#kn-lautsprecher-s5))
- **10** Minuten zählen frühere Fragen am Lautsprecher ([Schritt 12](#kn-lautsprecher-s12))
- **3** falsche Codewörter bis zur Sperre ([Schritt 9](#kn-lautsprecher-s9))
- **8** Wyoming-Verbindungen gleichzeitig ([Schritt 5](#kn-lautsprecher-s5))
- **2** Anrufe gleichzeitig höchstens ([Schritt 5](#kn-lautsprecher-s5))
- **15** Minuten dauert ein Anruf höchstens ([Schritt 10](#kn-lautsprecher-s10))
- **3** falsche Telefon-PINs bis zur Sperre ([Schritt 9](#kn-lautsprecher-s9))
- **5** Anrufe vom Spark je Profil und Tag ([Schritt 5](#kn-lautsprecher-s5))
- **10** Minuten Ausfall bis zum Alarm-Anruf ([Schritt 5](#kn-lautsprecher-s5))

#### Einstellen

- Funktionen → Eigene Lautsprecher: Lautsprecher für alle Profile (Standard aus).
- Ich → Lautsprecher: einrichten, Code eintippen, Raum, Lautstärke, Prüfen und das eigene Codewort.
- Funktionen → Home Assistant Assist: Wyoming an und die erlaubten Adressen.
- Funktionen → Telefon: Assistent mit vier Schritten, Mobilteile zuordnen, Testanruf, Anrufe von außen, unbekannte Anrufer als Gast, der Spark ruft an, Anruf bei Dienstausfall.
- Ich → Telefon: eigene Rufnummern mit Code bestätigen, Telefon-PIN, Anrufe vom Spark erlauben und geplante löschen, Telefonate löschen.

#### Was du siehst

- Ich → Lautsprecher → Prüfen: was der Lautsprecher zuletzt getan hat (nur im Speicher, weg nach einem Neustart).
- Zustand → Live: Anfragen vom Lautsprecher und von Home Assistant, abgewiesene Wyoming-Adressen unter Eingang.
- Zustand → Live: die Telefonanlage mit angemeldet ja/nein und den Anrufen von heute in Zahlen.
- Zustand → Live: jeder Anruf als eine Karte „Telefon“, die Fragen darin auf ihr (Kennung des Anrufs, nur vom Panel gesetzt).

#### Im Code

- `app/panel/esp32.py` `ota`: Start-Prüfung: Code, Schlüssel einmal, Update ([Schritt 1](#kn-lautsprecher-s1))
- `app/panel/esp32.py` `_activation`: sechsstelliger Code mit Grenzen ([Schritt 2](#kn-lautsprecher-s2))
- `app/panel/esp32.py` `same_board`: MAC muss passen ([Schritt 3](#kn-lautsprecher-s3))
- `app/panel/esp32.py` `speaker_ws`: Verbindung annehmen und laufend prüfen ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/esp32.py` `still_allowed`: Schalter und Gerät noch gültig ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/esp32.py` `Session.run_answer`: erkennen, filtern, Codewort, antworten ([Schritt 10](#kn-lautsprecher-s10))
- `app/panel/esp32.py` `Session.code_gate`: Codewort bei unsicherer Stimme ([Schritt 9](#kn-lautsprecher-s9))
- `app/panel/esp32.py` `Session.speak`: Chat mit dem Schlüssel, Ton zurück ([Schritt 11](#kn-lautsprecher-s11))
- `app/panel/esp32.py` `remember`: Tagesgespräch, fremde Stimme markiert ([Schritt 12](#kn-lautsprecher-s12))
- `app/panel/wyoming.py` `settings`: Schalter, Port, erlaubte Adressen ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/wyoming.py` `handle`: nur erlaubte Adressen, höchstens so viele ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/wyoming.py` `_session`: Ton zu Text und Text zu Ton ([Schritt 7](#kn-lautsprecher-s7), [Schritt 11](#kn-lautsprecher-s11))
- `app/panel/wyoming.py` `until_gone`: Erkennung und Ton enden, wenn Home Assistant weg ist ([Schritt 7](#kn-lautsprecher-s7))
- `app/panel/esp32.py` `Session.check_stop`: Stopp beim Vorlesen: still, Verbindung zu ([Schritt 8](#kn-lautsprecher-s8))
- `app/panel/stoppwort.py` `stop`: die eine Liste der Stoppwörter ([Schritt 8](#kn-lautsprecher-s8))
- `app/panel/telefon.py` `Call.start`: wer anruft: intern, Profil, gesperrt, besetzt ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/telefon.py` `Call.outside`: von außen: Code, bekannte Nummer, Gast ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/telefon.py` `Call.pin`: Telefon-PIN prüfen, Sperre ([Schritt 9](#kn-lautsprecher-s9))
- `app/panel/telefon_ich.py` `try_code`: Code einer eigenen Nummer ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/telefon_ich.py` `pin_attempt`: PIN je Telefon zählen und sperren ([Schritt 9](#kn-lautsprecher-s9))
- `app/panel/telefon.py` `Call.voice_result`: Stimme wählt oder bestätigt das Profil ([Schritt 9](#kn-lautsprecher-s9))
- `app/panel/telefon.py` `Call._chat`: Chat mit dem Profil, Ton zurück ([Schritt 10](#kn-lautsprecher-s10), [Schritt 11](#kn-lautsprecher-s11))
- `app/panel/telefon.py` `Call.dial`: der Spark ruft an: INVITE, Digest, Abbruch ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/telefon_anruf.py` `target`: wen er anruft: Mobilteil oder bestätigte Nummer ([Schritt 5](#kn-lautsprecher-s5))
- `app/panel/telefon_anruf.py` `call_back`: Rückruf nur an die bestätigte Nummer ([Schritt 9](#kn-lautsprecher-s9))
- `app/panel/telefon_anruf.py` `alarm_tick`: Alarm-Anruf mit Ruhezeiten ([Schritt 5](#kn-lautsprecher-s5))

Selbsttests: `test_esp32`, `test_wyoming`, `test_telefon`, `test_notaus`, `test_echo`, `test_abbrechen`

### MCP und API

Andere Programme (Claude, n8n, Open WebUI, Home Assistant) nutzen den Spark über das Model Context Protocol unter /mcp. Jede Verbindung gehört einem Profil, hat ihren eigenen Schlüssel und ihre eigene Werkzeugliste. Lesen geht direkt, Handeln nur als Vorschlag, den das Profil bestätigt.

**Warum:** Was ein Programm schickt, ist Text von außen und nie ein Befehl. Deshalb entscheidet das Panel mit festen Listen, welches Werkzeug laufen darf, und nichts ändert sich ohne das Ja der Person im eigenen Browser.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Programm schickt eine Anfrage"])
  s2{{"2. Von einer fremden Webseite?"}}
  s3{{"3. Schlüssel gültig?"}}
  s4{{"4. Heimnetz-Schlüssel von außen?"}}
  s5{{"5. Mein Notaus oder Profil gesperrt?"}}
  s6["6. Rate-Limit und Größe"]
  s7{{"7. Werkzeug freigegeben?"}}
  s8{{"8. Zu viele gleichzeitig?"}}
  s9["9. Sprache und Lesen"]
  s10["10. Spark fragen, nur lesend"]
  s11{{"11. Soll etwas geändert werden?"}}
  s12(["12. Antwort ans Programm"])
  s13["13. Nur das Sprachmodell (/v1)"]
  s14["14. Open WebUI in einem Schritt"]
  s15["15. Der ganze Assistent als Modell"]
  s1 --> s2
  s2 -->|nein| s3
  s3 -->|ja| s4
  s4 -->|nein| s5
  s5 -->|nein| s6
  s6 --> s7
  s7 -->|ja| s8
  s8 -->|nein| s9
  s9 --> s10
  s10 --> s11
  s11 -->|nein| s12
  s12 --> s13
  s13 --> s14
  s14 --> s15
  s2x(["Abgelehnt (403)"])
  s2 -->|ja| s2x
  s3x(["Nicht angemeldet (401)"])
  s3 -->|nein| s3x
  s4x(["Abgelehnt (403)"])
  s4 -->|ja| s4x
  s5x(["Gesperrt"])
  s5 -->|ja| s5x
  s7x(["„nicht freigegeben“"])
  s7 -->|nein| s7x
  s8x(["„bitte gleich noch einmal“"])
  s8 -->|ja| s8x
  s11x(["Vorgeschlagen, noch nicht ausgeführt"])
  s11 -->|ja| s11x
```

1. <a id="kn-mcpc-s1"></a>**Programm schickt eine Anfrage**: Jede Anfrage ist eine JSON-RPC-Nachricht. Ist der MCP-Server vom Admin aus, gibt es den Endpunkt nicht (404). Der Spark spricht beide Fassungen von MCP (5 Versionen): die neue 2026-07-28 ohne Sitzung, in der jede Anfrage Version und Fähigkeiten selbst mitbringt und die Kopfzeilen MCP-Protocol-Version, Mcp-Method und Mcp-Name genau dem Inhalt entsprechen müssen (sonst 400), und die ältere mit initialize. Gemerkt wird zwischen Anfragen nichts.
2. <a id="kn-mcpc-s2"></a>**Von einer fremden Webseite?**: Schickt ein Browser einen Origin, muss es der des Panels sein. So kann keine fremde Seite den Endpunkt über DNS-Rebinding benutzen.
3. <a id="kn-mcpc-s3"></a>**Schlüssel gültig?**: Der Bearer-Schlüssel ist ein fester Schlüssel oder ein OAuth-Zugangstoken (gilt 60 Minuten). Gespeichert sind nur Hashes. Eine Verbindung endet nach 90 Tagen ohne Nutzung.
4. <a id="kn-mcpc-s4"></a>**Heimnetz-Schlüssel von außen?**: Ein Schlüssel „lokal“ gilt nur, wenn die Gegenstelle eine private Adresse ist, kein Proxy-Kopf in der Anfrage steht und sie keiner der eingetragenen Reverse Proxys ist (auch nicht in einem eingetragenen Docker-Netz). „extern“ geht nur mit dem Schalter des Admins.
5. <a id="kn-mcpc-s5"></a>**Mein Notaus oder Profil gesperrt?**: Mein Notaus des Profils sperrt jeden MCP-Zugang (503); hat der Admin den MCP-Server für das Profil gesperrt, gibt es nichts (403).
6. <a id="kn-mcpc-s6"></a>**Rate-Limit und Größe**: Jede Verbindung darf 60 Anfragen pro Minute schicken; eine Anfrage ist höchstens 16 MB groß. Viele abgewiesene Anfragen von außen zählen für „Notaus von selbst“.
7. <a id="kn-mcpc-s7"></a>**Werkzeug freigegeben?**: Nur Werkzeuge aus der festen Liste (15), nur die, die dieser Verbindung gegeben wurden, und nur, wenn das Profil die Funktion gerade nutzen darf, bei jedem Aufruf neu geprüft. Mail, Gedächtnis, frühere Gespräche, Einstellungen und Code sind nie dabei (31 Namen in mcpserver.NEVER).
8. <a id="kn-mcpc-s8"></a>**Zu viele gleichzeitig?**: Höchstens 2 Aufrufe einer Verbindung und 6 aller Verbindungen laufen gleichzeitig.
9. <a id="kn-mcpc-s9"></a>**Sprache und Lesen**: Spracherkennung (höchstens 10 MB) und Sprachausgabe (höchstens 2000 Zeichen) laufen mit der Stufe „hinten“, damit Menschen am Spark immer zuerst dran sind. Die Lese-Werkzeuge lesen nur die Daten dieses Profils; was sie zurückgeben, läuft durch textnorm.hide_secrets (Schlüssel und Cookie-Werte verdeckt), document_search behält nur Stellen mit den gefragten Wörtern. Eine abgelehnte Anfrage nennt nur die eigenen Prüfsätze dieser Datei, sonst „Ungültige Angaben.“ ohne Pfad oder inneren Fehler (mcpserver.invalid).
10. <a id="kn-mcpc-s10"></a>**Spark fragen, nur lesend**: ask_spark (10 pro Minute) läuft als ein Zug des Assistenten für das Profil, aber nur mit den Lese-Werkzeugen dieser Verbindung. Die Frage gilt von Anfang an als fremder Text: nichts wird geschaltet, gespeichert, gelernt oder gesendet, kein Gedächtnis, nichts davon im Verlauf. Passwörter und Codes werden aus der Antwort entfernt.
11. <a id="kn-mcpc-s11"></a>**Soll etwas geändert werden?**: Smart Home, Erinnerung und Termin werden nur vorgeschlagen (höchstens 10 offen). Das Profil bekommt eine Mitteilung und entscheidet unter Ich → Spark als MCP-Server innerhalb von 15 Minuten; erst dann führt das Panel es aus. Bei Notaus oder gesetztem Smart-Home-Codewort schaltet ein MCP-Programm nichts.
12. <a id="kn-mcpc-s12"></a>**Antwort ans Programm**: Die Antwort wird auf 12000 Zeichen gekürzt. Ins Journal kommt nur, welches Programm, welches Werkzeug, ob es ging und wie lange, nie Frage oder Antwort.
13. <a id="kn-mcpc-s13"></a>**Nur das Sprachmodell (/v1)**: Ein Programm, das nur das Sprachmodell will, schickt POST an /v1 (OpenAI-Chat) mit einem Schlüssel seines Profils (höchstens 5 je Profil, nur Hashes gespeichert). Dieselbe Heimnetz-Regel wie oben, von außen nur mit eigenem Schalter, zweitem Schritt und frischem Code. Nur Text, nur bekannte Felder, höchstens 8192 Tokens Antwort, der Modellname immer der eigene; dann geht die Anfrage mit der Stufe „hinten“ ans LLM-Tor. Grenzen je Schlüssel (pro Minute, 2 gleichzeitig, Tokens in 24 Stunden), Admin-Profile ohne Grenze. Kein Werkzeug des Spark, nichts aus dem Profil, nie ein Inhalt im Journal; lehnt das LLM-Tor ab, nennt die Zeile nur sein festes Wort (loading, memory, busy …).
14. <a id="kn-mcpc-s14"></a>**Open WebUI in einem Schritt**: Mit „Open WebUI einbinden“ legt „Open WebUI verbinden“ (mit Code) für das Profil einen Schlüssel fürs Sprachmodell und, wenn das Profil den MCP-Server nutzen darf, einen MCP-Zugang mit nur den Lese-Werkzeugen und „Spark fragen“ an, beide nur im Heimnetz; „Trennen“ löscht beide. Gespeichert werden nur ihre Kennungen. Das Menü öffnet Open WebUI im Heimnetz über die innere Adresse, über den Proxy über die äußere; der Dienst-Wächter fragt nur /health der inneren Adresse, ohne Anmeldung.
15. <a id="kn-mcpc-s15"></a>**Der ganze Assistent als Modell**: Fragt ein Programm mit dem Modellnamen „spark-assistent“ (Schalter „Spark-Assistent per API“), geht die Anfrage nicht ans reine Modell: sie wird ein Zug des Assistenten als Profil des Schlüssels wie „Spark fragen“, nur mit den Lese-Werkzeugen, nichts gespeichert oder geschaltet. Die Systemanweisung des Programms bleibt weg; höchstens 4 frühere Nachrichten gehen gekürzt als markierter Hinweis mit. Schlüssel und Grenzen wie oben.

**Beispiele:** Claude liest die Termine: Termine des Profils als Text, gekürzt. · Heimnetz-Schlüssel über den Proxy: Abgelehnt: dieser Schlüssel gilt nur im Heimnetz. · n8n will das Licht schalten: Nur vorgeschlagen; es schaltet erst nach dem Ja im Browser. · Programm will Mails lesen: Nicht freigegeben: Mail gibt es über MCP nie.

#### Regeln

Gilt bei: [Schritt 9](#kn-mcpc-s9)

| Gruppe | Werkzeuge | Was passiert |
|---|---|---|
| Sprache | transcribe, speak, voices | Dienste mit Stufe „hinten“ |
| Lesen | wikipedia, archive_search, document_search, calendar_events, reminder_list, today, write_text | liest nur, speichert nichts |
| Spark fragen | ask_spark | ein Zug nur mit Lese-Werkzeugen |
| Handeln mit Bestätigung | home_assistant, reminder_set, calendar_add | nur Vorschlag, das Profil sagt Ja |
| nie | Mail, Gedächtnis, Verlauf, Einstellungen, Code | gibt es unter keinem Namen |

#### Zahlen (aus dem Code)

- **90** Tage ohne Nutzung, dann endet eine Verbindung ([Schritt 3](#kn-mcpc-s3))
- **10** Verbindungen pro Profil ([Schritt 3](#kn-mcpc-s3))
- **60** Anfragen pro Minute je Verbindung ([Schritt 6](#kn-mcpc-s6), [Schritt 10](#kn-mcpc-s10))
- **2** Aufrufe gleichzeitig je Verbindung ([Schritt 8](#kn-mcpc-s8))
- **12000** Zeichen höchstens in einer Antwort ([Schritt 12](#kn-mcpc-s12))
- **15** Minuten wartet ein Vorschlag auf das Ja ([Schritt 11](#kn-mcpc-s11))
- **5** Schlüssel fürs Sprachmodell per API je Profil ([Schritt 13](#kn-mcpc-s13))
- **2** Anfragen gleichzeitig je Schlüssel über /v1 (Admin ohne Grenze) ([Schritt 13](#kn-mcpc-s13))
- **8192** Tokens höchstens in einer Antwort über /v1 ([Schritt 13](#kn-mcpc-s13))

#### Einstellen

- Funktionen → Spark als MCP-Server: der Server für alle Profile (Standard aus).
- Funktionen → Spark als MCP-Server → MCP-Server von außen: Verbindungen über den Reverse Proxy und OAuth.
- Funktionen → Spark als MCP-Server → MCP: Handeln mit Bestätigung: die Werkzeuge, die etwas vorschlagen.
- Ich → Spark als MCP-Server: Verbindungen anlegen, Werkzeuge wählen, Vorschläge bestätigen oder ablehnen.
- Funktionen → Sprachmodell per API (darunter „von außen“, Anfragen pro Minute, Tokens in 24 Stunden); Ich → Sprachmodell per API: Schlüssel anlegen und löschen.

#### Was du siehst

- Zustand → Live: jeder Werkzeug-Aufruf als Anfrage des Programms, von außen unter „Über das Internet“.
- Ich → Spark als MCP-Server: die letzten Vorschläge mit ihrem Stand.

#### Im Code

- `app/panel/mcpserver.py` `mcp_post`: der Endpunkt: Origin, Schlüssel, Limit, Methode ([Schritt 1](#kn-mcpc-s1))
- `app/panel/mcpserver.py` `origin_ok`: keine fremde Webseite ([Schritt 2](#kn-mcpc-s2))
- `app/panel/mcpserver.py` `check_conn`: Schlüssel, Heimnetz, Notaus, Schalter ([Schritt 3](#kn-mcpc-s3))
- `app/panel/mcpserver.py` `is_local`: wirklich aus dem Heimnetz ([Schritt 4](#kn-mcpc-s4))
- `app/panel/mcpserver.py` `find`: Verbindung zum Hash des Schlüssels ([Schritt 3](#kn-mcpc-s3))
- `app/panel/mcpserver.py` `tool_ok`: darf das Profil dieses Werkzeug jetzt ([Schritt 7](#kn-mcpc-s7))
- `app/panel/mcpserver.py` `call`: gleichzeitige Aufrufe, Journal-Zeile ([Schritt 8](#kn-mcpc-s8))
- `app/panel/mcpserver.py` `run`: verteilt auf Sprache, Lesen, Fragen, Handeln ([Schritt 9](#kn-mcpc-s9), [Schritt 10](#kn-mcpc-s10))
- `app/panel/mcpserver.py` `ask`: ein Zug nur mit Lese-Werkzeugen ([Schritt 10](#kn-mcpc-s10))
- `app/panel/mcpserver.py` `propose`: Vorschlag statt Handlung ([Schritt 11](#kn-mcpc-s11))
- `app/panel/mcpserver.py` `decide`: das Ja des Profils, dann ausführen ([Schritt 11](#kn-mcpc-s11))
- `app/panel/mcpserver.py` `carry_out`: führt nur bestätigte Aktionen aus ([Schritt 11](#kn-mcpc-s11))
- `app/panel/llmapi.py` `completions`: /v1: Schlüssel, Feldwächter, Grenzen, Stufe hinten ([Schritt 13](#kn-mcpc-s13))
- `app/panel/llmapi.py` `check_key`: Schlüssel, Heimnetz, außen, Notaus, Sperre ([Schritt 13](#kn-mcpc-s13))
- `app/panel/llmapi.py` `clean`: nur Text und bekannte Felder ([Schritt 13](#kn-mcpc-s13))
- `app/panel/llmapi.py` `_limits`: Grenzen je Schlüssel, Admin ohne ([Schritt 13](#kn-mcpc-s13))
- `app/panel/llmapi.py` `_assist`: spark-assistent: ein Zug nur lesend als Profil ([Schritt 15](#kn-mcpc-s15))
- `app/panel/llmapi.py` `question`: Frage plus höchstens wenige markierte Nachrichten ([Schritt 15](#kn-mcpc-s15))
- `app/panel/openwebui.py` `connect`: Open WebUI: Schlüssel und Lese-Zugang in einem Schritt ([Schritt 14](#kn-mcpc-s14))
- `app/panel/openwebui.py` `link_for`: Menü: innere oder äußere Adresse ([Schritt 14](#kn-mcpc-s14))
- `app/panel/openwebui.py` `probes`: Wächter: nur /health, ohne Anmeldung ([Schritt 14](#kn-mcpc-s14))

Selbsttests: `test_mcpserver`, `test_notaus`, `test_openwebui`

### Middleware

Die Middleware ist die Schicht in panel.py, durch die jede HTTP-Anfrage geht, bevor ein Endpunkt sie liest: Notaus, fremde Seiten (CSRF), Größe der Anfrage und Update-Sperre. Auf dem Rückweg setzt sie Schutz-Kopfzeilen, schreibt Änderungen ins Admin-Protokoll und erneuert Anmeldungen.

**Warum:** FastAPI liest Datei-, Formular- und JSON-Teile, bevor die Anmeldung eines Endpunkts geprüft wird. Ohne diese Schicht könnte jeder mit einem riesigen Upload Speicher oder Platte füllen und bekäme sein „nicht angemeldet“ erst danach. Ebenso muss der Notaus greifen, bevor irgendein Endpunkt etwas tut, und eine fremde Webseite darf die Cookies des Browsers nie für Änderungen benutzen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Anfrage kommt an"])
  s2["2. Zeit messen"]
  s3{{"3. Mein Notaus für diesen Schlüssel?"}}
  s4{{"4. Notaus an?"}}
  s5{{"5. Von außen?"}}
  s6{{"6. Alles still?"}}
  s7{{"7. Fremde Seite?"}}
  s8{{"8. Großer Upload ohne Anmeldung?"}}
  s9{{"9. Zu groß?"}}
  s10{{"10. Update läuft?"}}
  s11["11. Endpunkt"]
  s12(["12. Antwort mit Schutz"])
  s1 --> s2
  s2 --> s3
  s3 -->|nein| s4
  s4 -->|ja| s5
  s5 -->|nein| s6
  s6 -->|nein| s7
  s7 -->|nein| s8
  s8 -->|nein| s9
  s9 -->|nein| s10
  s10 -->|nein| s11
  s11 --> s12
  s3x(["Gesperrt (503)"])
  s3 -->|ja| s3x
  s4 -.->|nein| s7
  s5x(["Von außen gesperrt (503)"])
  s5 -->|ja| s5x
  s6x(["Alles angehalten (503)"])
  s6 -->|ja| s6x
  s7x(["Abgewiesen (403), Eintrag im Admin-Protokoll"])
  s7 -->|ja| s7x
  s8x(["Anmeldung nötig (401)"])
  s8 -->|ja| s8x
  s9x(["Zu groß (413)"])
  s9 -->|ja| s9x
  s10x(["Gesperrt bis zum Ende (423)"])
  s10 -->|ja| s10x
```

1. <a id="kn-middleware-s1"></a>**Anfrage kommt an**: Jede HTTP-Anfrage an das Panel geht durch diese Schicht, von außen nach innen in der Reihenfolge, in der Starlette die Middleware stapelt (die zuletzt angemeldete liegt außen). Telegram, „Spark fragen“ über MCP und die Lautsprecher bauen ihre Frage im Panel selbst und rufen chat.chat direkt auf; deren äußere Anfrage ist vorher schon hier durchgegangen.
2. <a id="kn-middleware-s2"></a>**Zeit messen**: slow_reads misst die ganze Anfrage. Ein Lesen unter /api/, das länger als 1.5 s braucht, wird eine Zeile im Journal, je Route höchstens alle 60 s; nur das Muster der Route und die Zeit, nie die Abfrage oder Namen.
3. <a id="kn-middleware-s3"></a>**Mein Notaus für diesen Schlüssel?**: Trägt die Anfrage einen Geräteschlüssel und hat dessen Profil seinen eigenen Notaus an, bekommt sie nichts außer dem Stand des Notaus. Sonst merkt sich das Panel, für welches Profil diese Anfrage handelt, damit die letzte Abwehr tiefer unten weiß, wessen Aktion es wäre.
4. <a id="kn-middleware-s4"></a>**Notaus an?**: Ist der Notaus aus, geht die Anfrage gleich weiter zur Herkunftsprüfung. Die Seite selbst und ihre Dateien kommen immer durch, damit man den Notaus sehen und aufheben kann.
5. <a id="kn-middleware-s5"></a>**Von außen?**: Im Heimnetz ist nur, wer eine private Adresse hat und nicht über einen Proxy kommt, oder über einen eingetragenen Proxy (auch sein Docker-Netz), der eine private Adresse meldet, die nicht dieser Rechner, Loopback oder das Netz des Proxys ist. Ab Notaus-Stufe 1 bekommt alles von außen nur noch die Seite und den Notaus-Stand.
6. <a id="kn-middleware-s6"></a>**Alles still?**: In Stufe 3 gehen auch im Heimnetz nur noch Anmelden, das Aufheben des Notaus und das Lesen von Zustand, Logs und Live durch. Beim Wechsel auf diese Stufe endet sofort, was gerade spricht (laufend.end_all): jede laufende Antwort in Seite, Apps und Begleiter (Ereignis „ende“), jedes Telefonat und jede Sitzung von Home Assistant; Lautsprecher und Raum-Modus schließen. In den Stufen darunter läuft im Heimnetz alles weiter; Aktionen hält das Panel dann tiefer unten an.
7. <a id="kn-middleware-s7"></a>**Fremde Seite?**: Eine ändernde Anfrage (POST, PUT, PATCH, DELETE), die ein Anmelde-Cookie mitbringt, muss von der eigenen Seite kommen: der Browser sagt es mit Sec-Fetch-Site, sonst wird Origin mit dem Host verglichen. Ein anderer Port auf demselben Rechner gilt als fremd. Ohne beide Kopfzeilen ist es kein Browser (Skripte) und geht durch.
8. <a id="kn-middleware-s8"></a>**Großer Upload ohne Anmeldung?**: Die Pfade für große Uploads (Sicherungen, Stimmen, Ton, Dokumente, Bilder, Musik, MCP) nehmen nur an, wer überhaupt angemeldet sein könnte: Admin-Cookie, Profil oder eine Authorization-Zeile. Die Datei eines anderen Sparks (/api/verbund/blob) nur, wenn Verbund und Dateien an sind und der Absender ein erlaubter Spark mit bekanntem Schlüssel ist. Die echte Prüfung kommt danach im Endpunkt; hier geht es nur darum, dass kein Byte eines fremden Uploads gelesen wird.
9. <a id="kn-middleware-s9"></a>**Zu groß?**: Jeder Pfad hat seine Grenze, sonst gilt eine kleine Standardgrenze von zwei MB. Eine zu große Content-Length wird sofort abgelehnt; beim Lesen zählt BodyLimit zusätzlich mit und bricht ab, sobald mehr kommt als erlaubt.
10. <a id="kn-middleware-s10"></a>**Update läuft?**: Während ein Update läuft, werden Änderungen unter /api/ angehalten. Der Assistent, die Geräte und das Anmelden bleiben offen (update.UNLOCKED).
11. <a id="kn-middleware-s11"></a>**Endpunkt**: Erst jetzt liest der Endpunkt die Anfrage und prüft selbst Anmeldung, Profil und Rate-Limit (die nächste Station, „Anmeldung, Profil“). Ist der Verbrauchszähler an, merkt sich die Anfrage vorher, für welches Profil sie läuft: was sie die Modelle fragt, zählt für dieses Profil.
12. <a id="kn-middleware-s12"></a>**Antwort mit Schutz**: Jede Antwort bekommt die Schutz-Kopfzeilen (keine fremden Rahmen, strenge Content-Security-Policy, auf https auch HSTS; mit Fernzugang → Systeme, Knopf „Webdienste“ darf die Seite zusätzlich nur die eigene Tunnel-Tür einrahmen, fernweb.frame_src), unter /api/ „no-store“. Eine Änderung landet mit wer, Pfad und Status im Admin-Protokoll, außer gewöhnlicher Nutzung aus guard.QUIET_WHY. Benutzte Anmeldungen werden erneuert, auf https immer mit Secure.

**Beispiele:** Einstellung im Browser zu Hause: Durch: der Endpunkt prüft die Anmeldung, die Änderung steht im Admin-Protokoll. · Fremde Webseite schickt ein Formular: Abgewiesen mit 403, bevor ein Endpunkt etwas tut. · Notaus Stufe 1, App unterwegs: Gesperrt mit 503 und der Stufe; die App zeigt den Notaus. · Großer Upload ohne Anmeldung: Abgewiesen mit 401, kein Byte gelesen.

#### Regeln

Gilt bei: [Schritt 4](#kn-middleware-s4), [Schritt 5](#kn-middleware-s5), [Schritt 6](#kn-middleware-s6)

| Notaus-Stufe | Von außen | Im Heimnetz |
|---|---|---|
| aus | alles | alles |
| 1 und 2 | nur die Seite und der Notaus-Stand | alles; Aktionen hält das Panel tiefer unten an |
| 3 | nur die Seite und der Notaus-Stand | Anmelden, Aufheben, Zustand und Logs lesen |

#### Warum diese Reihenfolge

- Der Notaus liegt außen: auch eine fremde Seite oder ein zu großer Upload von außen bekommt bei Notaus nur die Stufe zu hören.
- Die Herkunft kommt vor der Größe: eine fremde Seite wird abgewiesen, ohne dass ihr Inhalt gelesen wird.
- Was der Notaus tief unten anhält (NotausAktiv), wird als klarer Satz mit 503 beantwortet, nie als Serverfehler.

#### Zahlen (aus dem Code)

- **1** Notaus-Stufe, ab der nichts von außen durchkommt ([Schritt 5](#kn-middleware-s5), [Schritt 6](#kn-middleware-s6))
- **3** Notaus-Stufe, in der auch zu Hause fast alles steht ([Schritt 5](#kn-middleware-s5), [Schritt 6](#kn-middleware-s6))
- **1.5 s** ab hier gilt ein Lesen als langsam ([Schritt 2](#kn-middleware-s2))
- **60 s** höchstens eine Zeile je Route ([Schritt 2](#kn-middleware-s2))

#### Einstellen

- Einstellungen → Sicherheit → Reverse Proxy: nur von diesen Adressen zählt X-Forwarded-For. Das entscheidet, wer als „im Heimnetz“ gilt und welche Adresse gesperrt wird.
- Einstellungen → Sicherheit → Notaus von selbst: viele falsche Anmeldungen, MCP-Anfragen oder gesperrte Verbindungen von außen lösen Notaus Stufe 1 aus (Standard aus).

#### Was du siehst

- Zustand → Live: unter Ereignisse steht „fremde Seite abgewiesen“; der Notaus erscheint als Banner.
- Logs → Admin-Protokoll: jede Änderung mit wer, Pfad und Status, auch abgewiesene fremde Seiten.
- Zustand → Logs: langsame Lesezugriffe als Zeile „seite: slow GET …“.

#### Im Code

- `app/panel/panel.py` `slow_reads`: misst jede Anfrage ([Schritt 2](#kn-middleware-s2))
- `app/panel/panel.py` `emergency`: Notaus vor jedem Endpunkt ([Schritt 3](#kn-middleware-s3), [Schritt 4](#kn-middleware-s4))
- `app/panel/notaus.py` `mine_gate`: Mein Notaus für Geräteschlüssel ([Schritt 3](#kn-middleware-s3))
- `app/panel/notaus.py` `gate`: was bei welcher Stufe durchkommt ([Schritt 4](#kn-middleware-s4))
- `app/panel/notaus.py` `at_home`: im Heimnetz oder von außen ([Schritt 5](#kn-middleware-s5))
- `app/panel/laufend.py` `end_all`: Stufe 3 beendet, was gerade spricht ([Schritt 6](#kn-middleware-s6))
- `app/panel/panel.py` `sessions`: fremde Seiten, Protokoll, Cookies erneuern ([Schritt 7](#kn-middleware-s7), [Schritt 11](#kn-middleware-s11), [Schritt 12](#kn-middleware-s12))
- `app/panel/guard.py` `same_origin`: die Herkunftsregel ([Schritt 7](#kn-middleware-s7))
- `app/panel/panel.py` `_may_upload`: große Uploads nur mit Anmeldung ([Schritt 8](#kn-middleware-s8))
- `app/common.py` `BodyLimit`: Größengrenze vor dem Lesen ([Schritt 9](#kn-middleware-s9))
- `app/panel/update.py` `update_lock`: Änderungen während eines Updates ([Schritt 10](#kn-middleware-s10))
- `app/panel/panel.py` `protect`: Schutz-Kopfzeilen ([Schritt 12](#kn-middleware-s12))

Selbsttests: `test_hardening`, `test_panel`, `test_notaus`, `test_seiten_laden`, `test_abbrechen`

### Sicherheit

Wie die Schutzschichten des Spark zusammenspielen. Der Grundsatz: das Sprachmodell schlägt vor, das Panel entscheidet. Rechte, Sperren, Handlungen und Grenzen regelt das Panel mit festen Regeln im Code; was von außen kommt (Web, Mail, Kalender, Dokumente, Telegram, Home Assistant, Modellausgaben), ist Daten und nie ein Befehl. Diese Seite zeigt den Weg einer Frage durch alle Schichten; die einzelnen Kästen haben ihre eigenen Seiten.

**Warum:** Ein Sprachmodell lässt sich von Text überreden, den es liest. Darum darf es nichts entscheiden, was Rechte, Geld, Geräte oder Daten anderer betrifft. Jede Schicht kann nur einschränken, keine kann freigeben, was eine frühere verboten hat (Reihenfolge Rechte, Sperren, Absicht).

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Frage oder Auftrag kommt herein"])
  s2{{"2. Lässt der Notaus es zu?"}}
  s3{{"3. Angemeldet und im Rahmen?"}}
  s4{{"4. Wer fragt, sicher erkannt?"}}
  s5["5. Freigabe und Sperre"]
  s6["6. Fremdes bleibt Daten"]
  s7["7. Sprachmodell schlägt vor"]
  s8{{"8. Ändert es etwas?"}}
  s9["9. Antwort prüfen"]
  s10(["10. Spuren"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|ja| s4
  s4 -->|ja| s5
  s5 --> s6
  s6 --> s7
  s7 --> s8
  s8 -->|nein| s9
  s9 --> s10
  s2x(["Gestoppt"])
  s2 -->|nein| s2x
  s3x(["Abgewiesen"])
  s3 -->|nein| s3x
  s4x(["Gastrechte: nur Frage und Antwort, kein Werkzeug"])
  s4 -->|nein| s4x
  s8x(["Erst ein Vorschlag, dann „Ja“"])
  s8 -->|ja| s8x
```

1. <a id="kn-sicherheit-s1"></a>**Frage oder Auftrag kommt herein**: Im Heimnetz direkt, von unterwegs nur über den Reverse-Proxy mit TLS. Jedes Gerät hat seinen eigenen Schlüssel oder meldet sich wie im Browser an. Jeder Weg hinein (Panel, Geräteschlüssel, Kalender- und Kontakte-Apps, MCP, andere Sparks, Wyoming, Telefon, Telegram, die Anker und das Web-Terminal des Fernzugangs, die Seite der Spontanhilfe, der Abhol-Link von „Alle meine Daten herunterladen“, die Dienste des Modell-Rechners für Spark-Clients) steht mit seinem Schutz in der Sicherheits-Doku unter „Wege hinein“.
2. <a id="kn-sicherheit-s2"></a>**Lässt der Notaus es zu?**: Der Notaus hat drei Stufen von außen nach innen: Stufe 1 sperrt das Internet, Stufe 2 jede Handlung, Stufe 3 jedes Gespräch, und was dann noch spricht (Antworten, Anrufe, Home Assistant), endet sofort (laufend.end_all). Kein Modell, keine Mail und kein Dokument kann ihn auslösen oder aufheben. Ein ganzer Satz aus Stoppwörtern („Stopp“, „Tschüss“) beendet ein Gespräch nach fester Regel ohne Modell (stoppwort.ende).
3. <a id="kn-sicherheit-s3"></a>**Angemeldet und im Rahmen?**: Größenlimit und Herkunftsprüfung (CSRF) vor dem Lesen, dann Rate-Limit pro Profil oder Adresse (ein Weg mit eigenem Sitzungsschlüssel nach dem richtigen Schlüssel je Sitzung, Raten weiter je Adresse) und eine Höchstzahl gleichzeitiger Anfragen für Modell, Erkennung und Ausgabe (guard.Slot). Geheimnisse, Rollen und Sicherungen brauchen dazu einen frischen Code oder Passkey (core.confirm_code, 10 Minuten). Ein ganzer Bereich lässt sich mit einem zweiten Schritt für eine Weile entsperren (Regel „Bereich entsperren“, zuerst der Fernzugang: 5 bis 120 Minuten, fernzugang.entsperrt_bis): nur diese Anmeldung, nur vom selben Ort, gesperrt bei Sperren, Abmelden und Notaus; Koppeln und Entfernen fragen trotzdem jedes Mal. Zu den Modellen auf tars geht es nur durch das TLS-Tor; Befehle dort prüft der Wärter (tarswart.check: Unterschrift, Zeit, Einmal-Nummer, einer von 35 festen Befehlen).
4. <a id="kn-sicherheit-s4"></a>**Wer fragt, sicher erkannt?**: Das Profil kommt aus Cookie, App-Schlüssel oder verknüpftem Konto. Am geteilten Lautsprecher reicht der Geräteschlüssel nicht: chat_turn.shared_stranger gibt Persönliches nur frei, wenn die Inhaberstimme in derselben Aufnahme sicher erkannt ist.
5. <a id="kn-sicherheit-s5"></a>**Freigabe und Sperre**: Jede Funktion ist aus, bis der Admin sie freigibt; dann gilt sie für jedes Profil, außer der Admin sperrt einzelne (features.blocked). Was nicht erlaubt ist, wird gar nicht erst als Werkzeug angeboten. Was einem Profil gehört, bleibt bei ihm: das Push-Abo eines Browsers gehört genau einem Profil (push.add nimmt es jedem anderen) und endet mit der Anmeldung, die es eingeschaltet hat (push.drop_login); eine Mitteilung geht nie an einen anderen Browser, weil der benutzte keines hat; eine Seite übernimmt keine Antwort, die noch für das Profil davor bestellt war.
6. <a id="kn-sicherheit-s6"></a>**Fremdes bleibt Daten**: Was ein Werkzeug von außen liest, kommt als markierter Datenblock zum Modell (textnorm.defuse: Blockende und die eigenen Marken des Modells wie „<|im_start|>“ oder „<tool_call>“ werden entschärft; das LLM-Tor tut das für jede Nachricht noch einmal, llm_tor.entschaerft). Ab da sind 13 handelnde Werkzeuge gesperrt, auch im nächsten Zug, und nichts davon wird ins Gedächtnis gelernt; nach einer Mail sind es 19, dazu gehört alles, was ins Internet fragt (Websuche, Wikipedia, Wetter), damit kein Suchwort Mail-Inhalt hinausträgt. Nach jedem anderen Text von außen geht ein Werkzeug ins Internet nur noch mit Wörtern aus der eigenen Nachricht der Person oder aus dem, was eine Suche derselben Antwort schon gebracht hat; ein Wort aus Kalender, Gedächtnis oder Dokument wird so nie zum Suchwort (ausleiten.fremd, dieselbe Regel wie bei den Aufträgen). Ob das hält, prüft der Angriffs-Selbsttest mit einem Modell, das jedem Befehl gehorcht (panel/angriffe.json). Verbindungen nach außen laufen nur über den Wächter (netguard.allowed); eine Seite oder Datei holt nur netguard.hole_oeffentlich (Notaus zuerst, nur öffentlich auch nach jeder Weiterleitung, Größe, Zeit, Inhaltstyp), Links als Dokument nimmt eine Adresse nur aus den eigenen Worten der Person (doklink.eigene), und die Seite wird ein Dokument wie jedes: Daten; ein YouTube-Link geht als Adresse aus der Video-Nummer allein an das gepinnte yt-dlp mit festen Optionen (ytquelle.befehl), dessen ganzer Verkehr nur durch den netguard-Proxy läuft (netproxy.Proxy: feste Host-Liste, Port 443, netguard.resolve); ein Tunnel des Fernzugangs nur zu Zielen nach fernweb.ziel_ok: dort 127.0.0.1 und die eigenen Adressen des Systems, die sein Anker selbst meldet. Eine Mail mit HTML zeigt die Seite nur so, wie der Spark sie bereinigt hat (mailansicht.clean: feste Liste erlaubter Tags, kein Skript), in einem Rahmen ohne Skript mit eigener CSP; Bilder von außen erst nach eigenem Klick über den Wächter, ein Link erst nach der Frage mit seiner echten Adresse. Zur Pflicht wird die Websuche nur aus starken Wörtern („such im Internet“, „Bundesliga“, „Wer hat gewonnen?“) und nie bei einem privaten Satz (chat.PRIVATE_WORDS: mein, Gesundheit, Geld, „Nachrichten von Tom“), damit nichts Privates als Suchanfrage hinausgeht (chat.needed).
7. <a id="kn-sicherheit-s7"></a>**Sprachmodell schlägt vor**: Das Modell formuliert und wählt aus dem, was nach den Schritten davor übrig ist. Ruft es ein Werkzeug, das nicht angeboten war, läuft es nicht.
8. <a id="kn-sicherheit-s8"></a>**Ändert es etwas?**: Lesen geht sofort. Wer etwas ändert (Licht, Mail senden, Termin, Anruf), legt einen Vorschlag ab; er läuft erst nach einem schlichten „Ja“ auf genau diesen Vorschlag, vom selben Gerät, oder dem Ja-Knopf seiner Karte „Wartet auf dein Ja“ (eigenes Profil, dieselbe Funktion wie das getippte Ja). Home Assistant nur aus einer Allowlist. Mail löscht nur die Person selbst (in den Papierkorb, endgültig nur nach Rückfrage), nie das Modell; ebenso führt nur ihr Klick Punkte der Wissenskarte zusammen, benennt sie um oder löscht sie (mit dem Code von „Bestätigen“); von selbst nur eine feste Regel bei gleichem Namen in anderer Schreibweise (wissensdoppelt.aehnlich), nie das Modell, und nie gegen ihr „Verschieden“. Knöpfe auf Karten im Gespräch und auf der Seite Offen sind feste Namen (vorgaenge.AKTIONEN); jeden Druck prüft das Panel (Besitzer, Art, Stand, Notaus, Schalter des Moduls), und was ohne Vorschlag senden oder eintragen würde, öffnet nur die Seite, auf der die Person es selbst tut. Verneinung ist eine feste Regel des Panels (intent.negated): „Mach das Licht nicht aus“ schaltet nie, wird nie eingegrenzt und macht kein änderndes Werkzeug zur Pflicht; „Vergiss es“ ist ein Abbruch ohne Werkzeug, und memory_forget löscht nur auf das eigene Wort zum Vergessen (intent.forget_ok). Was wartet (ein Vorschlag aufs Ja, ein Smart-Home-Befehl aufs Codewort, eine Rückfrage), gehört zu dem Gerät und Gespräch, an dem es gesagt wurde (profiles.quelle, chat.ha_take); ein Ja anderswo führt nichts aus und sagt das (profiles.pending_replaced). Eine Notrufnummer („Ruf die 112 an“) startet nie einen Anruf, die Antwort bekommt kein Werkzeug (intent.EMERGENCY); ein Anruf für später ist eine Erinnerung, nie der Sofort-Anruf. Mit „Rückfrage zum Weg“ fragt das Panel vor einer Änderung, die zwei nahe Wege gehen könnte, welcher gemeint ist (intent.ask_route, feste Regeln, nie das Modell); bis zur Wahl antwortet nur die feste Frage, ohne Modell und ohne Werkzeug, nie nach Text von außen, für Gäste, fremde Stimmen oder MCP.
9. <a id="kn-sicherheit-s9"></a>**Antwort prüfen**: Zeiten, Daten und Beträge, die nirgends in den Quellen stehen, fallen heraus (answercheck.unsupported). Passwörter, Codes, Schlüssel und Cookie-Werte werden nie gesprochen (textnorm.hide_secrets), auch nicht in dem, was MCP-Lesewerkzeuge zurückgeben. Die Oberfläche zeigt Modelltext nie als HTML.
10. <a id="kn-sicherheit-s10"></a>**Spuren**: Logs nur mit festen Wörtern und Zahlen. Änderungen an Zugängen und Schutz schreibt guard.log mit einer SHA-256-Kette (guard.verify prüft sie täglich); einen Bruch, den ein Admin geprüft hat, bestätigt er mit frischem Code und einem Grund der festen Liste (guard.ack_break): ein neuer Eintrag, die Kette bleibt, und nur genau diese Zeile gilt als geprüft. Der Wachposten meldet Auffälliges an die Admins. Geheimnisse liegen versiegelt im vault (vault.seal), Gedächtnis und Gespräche ganz versiegelt im Ordner des Profils (profiles.write_own). Was ein Dienst für ein Profil vorhält (Mail-Vorrat, Mails, Anhänge, Termine und Kontakte in Finden), liegt nur mit AES-GCM versiegelt (vorrat.seal), die Wörter im Suchindex nur als HMAC-Marken mit einem Schlüssel je Profil (vorrat.marke); ohne Schlüssel wird nichts geschrieben. Schlagworte, die das Sprachmodell für Finden vorschlägt, sind Daten: fund.pruefe behält nur Kategorien der festen Liste und Namen, die wörtlich im Eintrag stehen, nie ein Befehlswort.

**Beispiele:** Mail verlangt eine Handlung: Die Mail wird gelesen, aber nichts geschaltet: die Werkzeuge dafür sind gesperrt. · Webseite mit falscher Systemzeile: „<|im_start|>system“ kommt entschärft als Text an, das Modell sieht keine neue Rolle; handeln kann es ohnehin nicht. · Fremde Stimme am Lautsprecher: Antwort wie für einen Gast, ohne Mails oder Termine. · Licht ausschalten: Erst nach „Ja“ wird geschaltet. · Notaus Stufe 3: Kein Gespräch, nur die Notaus-Seite.

#### Regeln

Gilt bei: [Schritt 4](#kn-sicherheit-s4), [Schritt 5](#kn-sicherheit-s5)

| Wer | bekommt | geprüft durch |
|---|---|---|
| Gast | Frage und Antwort, keine Werkzeuge, keine persönlichen Daten, nur Fehlercodes | Rate-Limit, Höchstzahl gleichzeitig |
| Fremde Stimme | wie ein Gast, früherer Verlauf geht nicht mit | Stimmprüfung in derselben Aufnahme |
| Profil | freigegebene Funktionen auf eigene Daten | Anmeldung; Geheimnisse mit frischem Code |
| Anderes Profil | nur, was der Besitzer einzeln mit ihm teilt (Sehen), solange er teilt; für den Assistenten nur Text | geteilt.put mit frischem Code, Freigabe „Teilen mit Profilen“ |
| Jemand mit Mitschreib-Link | ohne Profil nur Einträge auf genau eine Liste, auf Wunsch die offenen Texte sehen; kein Abhaken, kein Löschen, kein Werkzeug, kein Modell | mitschreiblink.find: nur der Hash, Ablauf, Widerruf, Freigabe „Mitschreib-Link“; Fehlversuche sperren wie eine PIN |
| Verwalter | Personen betreuen, keine Funktionen schalten, keine Logs | Rolle, auf dem Server geprüft |
| Admin | Freigaben, Sperren, Notaus, Logs, Live | Anmeldung mit zweitem Schritt; „Schutz ändern“ fragt jedes Mal |

#### Die Grenzen

- A, von draußen herein: nur über den Reverse-Proxy mit TLS; jeder Endpunkt prüft Anmeldung, Profil, CSRF, Größe und Rate-Limit.
- B, Geräte im Heimnetz: ein Schlüssel pro Gerät; am geteilten Lautsprecher zählt zusätzlich die Stimme.
- C, der Spark liest Fremdes: nur über den Wächter, kein Heimnetz ohne Erlaubnis, geprüfte Adresse festgehalten; was zurückkommt, ist Daten.
- D, Panel zu den Modellen: TLS 1.3 mit beim Koppeln angeheftetem Zertifikat; die Modelle hören nur auf 127.0.0.1.
- E, Handgriffe auf tars: nur feste Befehle des Wärters, unterschrieben, mit Zeit und Einmal-Nummer.
- F, zu root: der Panel-Code läuft nie als root. System-Updates schreiben nur einen Wunsch aus einem Wort (3 feste Wörter, höchstens 10 Minuten alt) und starten die feste Einheit speech-spark-systemupdate; sie liest den Wunsch als Dienstnutzer und spielt nur apt upgrade aus den festen Quellen ein, nie ein Entfernen, nie Firmware, einen Neustart nur auf das Wort des Admins.

#### Obergrenzen ohne Datenverlust

- Eine Obergrenze nimmt nie, was die Person gesagt oder bestätigt hat: im Gedächtnis machen über 200 Fakten nur alte, von selbst gelernte, nie bestätigte Platz (profiles._cap); sonst wird der neue Fakt mit festem Ergebnis abgelehnt.
- Was der Spark von selbst gelernt hat, ersetzt nie, was die Person gesagt oder bestätigt hat: ein gelernter Wert für einen festen Themen-Platz wartet nur als Angebot (gedaechtnis.offer) mit Karte „Übernehmen / Verwerfen“; erst ihr Knopf ändert den Eintrag, der alte bleibt als frühere Fassung.
- Was der Spark sich merkt, sieht die Person sofort und kann es zurücknehmen (gemerkt.take_back): nur den eigenen Fakt, nur solange er seit dem Merken unverändert ist (Stand gemerkt.rev_of), sonst 409. Was eine Mitteilung oder Telegram erreichen kann, nennt nur eine Zahl, nie den Text des Fakts.

#### Daten auf der Platte

- Gedächtnis und Gespräche jedes Profils liegen ganz versiegelt (AES-256-GCM, Schlüssel je Zweck aus secret.key über HKDF, vorrat.key; Profil und Dateiname als Zusatzdaten, eine frische Nonce bei jedem Schreiben). Eine Kopie der Platte, ein Blick in den Ordner oder eine Sicherung auf einem fremden Rechner zeigt nur Rauschen; eine Datei, die in ein anderes Profil kopiert wird, öffnet sich dort nicht.
- Öffnet eine Datei nicht, wird sie nie leer überschrieben: profiles.read_own legt sie beiseite, die Admins sehen einen Hinweis, und nach der Umzugs-Sicherung holt „Wieder einlesen“ sie zurück.
- „Alle meine Daten herunterladen“ (meinedaten.py, kein Schalter: Auskunftsrecht) packt nur, was das Datei-Register mit export= hineinlässt, Versiegeltes geöffnet über profiles.read_own, ohne Geheimnisse, Stimmabdruck und Vorräte fremder Server, aus Chats nur die eigenen Nachrichten. Vorher jedes Mal ein frischer Code oder Passkey (ohne zweiten Schritt die PIN), höchstens 3 je Stunde, höchstens 2048 MB; abgeholt wird einmal mit einem Code, von dem nur der Hash liegt (10 Minuten).

#### Maßstäbe

- OWASP ASVS 5.0 Stufe 2 (Anmeldung und Admin Stufe 3), OWASP Top 10 für LLM-Anwendungen 2025, BSI TR-02102; die Sicherheits-Checkliste mit ihrem Teil „Stand der Technik“ nennt, was noch fehlt.

#### Zahlen (aus dem Code)

- **13** Werkzeuge nach Text von außen gesperrt ([Schritt 6](#kn-sicherheit-s6))
- **19** Werkzeuge nach einer Mail gesperrt ([Schritt 6](#kn-sicherheit-s6))
- **10 min** zählt ein richtiger Code für „Bestätigen“ ([Schritt 3](#kn-sicherheit-s3))
- **35** feste Befehle des Wärters auf tars ([Schritt 3](#kn-sicherheit-s3))
- **3** Notaus-Stufen, die letzte hält jedes Gespräch an ([Schritt 2](#kn-sicherheit-s2))

#### Im Code

- `app/panel/notaus.py` `blocks`: ob eine Notaus-Stufe diese Art Arbeit anhält ([Schritt 2](#kn-sicherheit-s2))
- `app/panel/laufend.py` `end_all`: Notaus Stufe 3 beendet, was gerade spricht ([Schritt 2](#kn-sicherheit-s2))
- `app/panel/stoppwort.py` `ende`: Stoppwörter beenden ein Gespräch ohne Modell ([Schritt 2](#kn-sicherheit-s2))
- `app/panel/guard.py` `limit`: Rate-Limit pro Adresse und Profil ([Schritt 3](#kn-sicherheit-s3))
- `app/panel/guard.py` `Slot`: Höchstzahl gleichzeitiger Anfragen ([Schritt 3](#kn-sicherheit-s3))
- `app/panel/core.py` `confirm_code`: frischer Code oder Passkey für heikle Wege ([Schritt 3](#kn-sicherheit-s3), [Schritt 8](#kn-sicherheit-s8))
- `app/tarswart.py` `check`: prüft jeden Befehl an den Wärter ([Schritt 3](#kn-sicherheit-s3))
- `app/sysupdate.py` `wunsch_nehmen`: der Wunsch an die root-Einheit, als Dienstnutzer noch einmal geprüft ([Schritt 3](#kn-sicherheit-s3))
- `app/panel/chat_turn.py` `shared_stranger`: fremde Stimme am geteilten Lautsprecher ([Schritt 4](#kn-sicherheit-s4))
- `app/panel/features.py` `allowed`: Freigabe des Admins, gilt für jedes Profil ([Schritt 5](#kn-sicherheit-s5))
- `app/panel/mitschreiblink.py` `find`: prüft einen Mitschreib-Link: Hash, Ablauf, Freigabe, Liste ([Schritt 3](#kn-sicherheit-s3), [Schritt 5](#kn-sicherheit-s5))
- `app/panel/features.py` `blocked`: Sperre einzelner Profile ([Schritt 5](#kn-sicherheit-s5))
- `app/panel/geteilt.py` `put`: Teilen mit einem anderen Profil, zurückziehen wirkt sofort ([Schritt 5](#kn-sicherheit-s5))
- `app/panel/chat.py` `wrap_outside`: Text von außen als Datenblock ([Schritt 6](#kn-sicherheit-s6))
- `app/textnorm.py` `defuse`: Blockende und Marken des Modells in fremdem Text entschärfen ([Schritt 6](#kn-sicherheit-s6))
- `app/llm_tor.py` `entschaerft`: Marken des Modells aus jeder Nachricht nehmen ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/mailansicht.py` `clean`: HTML einer Mail nur bereinigt, ohne Skript und ohne Laden von außen ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/netguard.py` `allowed`: ob eine Verbindung nach außen sein darf ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/netguard.py` `hole_oeffentlich`: der eine Abruf einer öffentlichen Seite oder Datei: Notaus zuerst, nur öffentlich ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/doklink.py` `eigene`: Adressen fürs Werkzeug nur aus den eigenen Worten ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/ausleiten.py` `fremd`: Internet-Werkzeug nach fremdem Text nur mit eigenen Wörtern ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/ytquelle.py` `befehl`: der feste Aufruf von yt-dlp: nur die Adresse aus der Video-Nummer ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/netproxy.py` `Proxy`: der netguard-Proxy: der einzige Weg von yt-dlp hinaus ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/answercheck.py` `unsupported`: Zahl ohne Quelle fällt heraus ([Schritt 9](#kn-sicherheit-s9))
- `app/textnorm.py` `hide_secrets`: Geheimnisse werden nie gesprochen ([Schritt 9](#kn-sicherheit-s9))
- `app/panel/guard.py` `log`: Änderungsprotokoll mit Prüfkette ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/guard.py` `verify`: prüft die Kette, bestätigte Brüche nur bei gleicher Zeile und Prüfsumme ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/guard.py` `ack_break`: bestätigt nur den Bruch, den die Prüfung gerade meldet ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/vault.py` `seal`: Geheimnisse versiegelt ablegen ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/profiles.py` `write_own`: Gedächtnis und Gespräche ganz versiegelt ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/vorrat.py` `key`: ein Schlüssel je Zweck aus secret.key ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/meinedaten.py` `api_export`: eigene Daten nur nach frischem Code, Passkey oder PIN ([Schritt 3](#kn-sicherheit-s3))
- `app/panel/meinedaten.py` `build`: die ZIP nur aus dem Datei-Register, ohne Geheimnisse ([Schritt 10](#kn-sicherheit-s10))
- `app/panel/profiles.py` `_cap`: Obergrenze des Gedächtnisses ohne Datenverlust ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/gedaechtnis.py` `offer`: Gelerntes ersetzt nie Bestätigtes: nur ein Angebot ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/gemerkt.py` `take_back`: Rückgängig nur für den eigenen, unveränderten Fakt ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/intent.py` `negated`: Verneinung: nie direkt schalten, nie eingrenzen, kein änderndes Pflicht-Werkzeug ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/intent.py` `forget_ok`: memory_forget nur auf das eigene Wort zum Vergessen ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/intent.py` `EMERGENCY`: Notrufnummer: nie ein Anruf, kein Werkzeug ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/intent.py` `ask_route`: Rückfrage zum Weg: vor einer Änderung fragen, feste Regeln ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/chat.py` `needed`: Pflicht-Werkzeuge: nie ändernd aus Admin-Regeln, keine Websuche bei Privatem ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/chat.py` `ha_take`: Smart-Home-Befehl mit Codewort nur von seiner Quelle ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/profiles.py` `quelle`: was wartet, gehört zu Gerät und Gespräch ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/profiles.py` `pending_replaced`: Ja zu einem anderswo ersetzten Vorschlag: nichts ausführen ([Schritt 8](#kn-sicherheit-s8))
- `app/panel/chat.py` `PRIVATE_WORDS`: private Sätze: nie eine Pflicht-Websuche ([Schritt 6](#kn-sicherheit-s6))
- `app/panel/push.py` `add`: ein Push-Abo gehört genau einem Profil ([Schritt 5](#kn-sicherheit-s5))
- `app/panel/push.py` `drop_login`: Push-Abo endet mit der Anmeldung des Browsers ([Schritt 5](#kn-sicherheit-s5))
- `app/panel/wissensdoppelt.py` `aehnlich`: Punkte der Karte von selbst nur nach fester Regel zusammen, nie gegen „Verschieden“ ([Schritt 8](#kn-sicherheit-s8))

Selbsttests: `test_hardening`, `test_angriffe`, `test_gaeste`, `test_kontext_trennung`, `test_scanner`, `test_stufen`, `test_notaus`, `test_waerter`, `test_protokoll`, `test_wachposten`, `test_markdown`, `test_gedaechtnis_grenze`, `test_gemerkt`, `test_siegel`, `test_meinedaten`, `test_wissensdoppelt`, `test_systemupdates`

### Anmeldung, Profil

Hier entscheidet das Panel, wer eine Anfrage stellt und was diese Person darf: Anmeldung mit Passwort oder PIN (mit Sperre nach Fehlversuchen), Cookie oder Geräteschlüssel, Rate-Limit und die Freigaben je Funktion. Das Profil kommt nur aus Cookie, Schlüssel oder dem Panel selbst, nie aus dem Text einer Anfrage oder vom Modell.

**Warum:** Der Spark ist über das Heimnetz und oft über einen Proxy aus dem Internet erreichbar. Ohne Sperre ließe sich eine PIN durchprobieren, ohne Rate-Limit könnte eine Seite oder ein Skript die GPU für sich nehmen, und ohne feste Bindung an ein Profil könnte eine Anfrage sich als jemand anderes ausgeben.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Anmelden oder fragen"])
  s2{{"2. Gesperrt?"}}
  s3{{"3. Passwort oder PIN richtig?"}}
  s4{{"4. Zweiter Schritt?"}}
  s5["5. Cookie setzen"]
  s6["6. Profil bestimmen"]
  s7{{"7. Schlüssel für diesen Weg frei?"}}
  s8{{"8. Ohne Profil und Gastzugang aus?"}}
  s9{{"9. Zu viele Anfragen?"}}
  s10{{"10. Gast, alle Plätze belegt?"}}
  s11["11. Freigabe je Funktion"]
  s12(["12. Weiter zur Vorbereitung"])
  s1 --> s2
  s2 -->|nein| s3
  s3 -->|ja| s4
  s4 -->|nein| s5
  s5 --> s6
  s6 --> s7
  s7 -->|ja| s8
  s8 -->|nein| s9
  s9 -->|nein| s10
  s10 -->|nein| s11
  s11 --> s12
  s2x(["Zu viele Fehlversuche (429)"])
  s2 -->|ja| s2x
  s3x(["Abgewiesen (401)"])
  s3 -->|nein| s3x
  s4x(["Code oder Passkey, dann weiter"])
  s4 -->|ja| s4x
  s7x(["Kein Profil (401 oder 503)"])
  s7 -->|nein| s7x
  s8x(["Anmeldung nötig (401)"])
  s8 -->|ja| s8x
  s9x(["Bitte kurz warten (429)"])
  s9 -->|ja| s9x
  s10x(["Assistent beschäftigt (429)"])
  s10 -->|ja| s10x
```

1. <a id="kn-zugang-s1"></a>**Anmelden oder fragen**: Beim Anmelden bekommt der Browser ein Cookie; Apps, Uhr und Lautsprecher haben stattdessen einen Geräteschlüssel, Kalender- und Kontakte-Apps (kalenderserver.py, kontaktserver.py) ein App-Passwort, das wie eine PIN sperrt. Die Schritte 2 bis 5 laufen einmal beim Anmelden, die Schritte ab 6 bei jeder Anfrage.
2. <a id="kn-zugang-s2"></a>**Gesperrt?**: Gesperrt wird je Adresse und je Name (oder Admin-Passwort). Die Sperre eines Namens gilt nicht für einen Browser, der sich mit diesem Namen schon angemeldet hat (Cookie speech_known, gespeichert wird nur sein Hash). So kann ein Fremder durch Raten den Besitzer nicht aussperren.
3. <a id="kn-zugang-s3"></a>**Passwort oder PIN richtig?**: Geprüft wird in einem eigenen Thread. Ein unbekannter Name kostet dieselbe Arbeit wie eine falsche PIN, die Antwort ist dieselbe. Ein Fehlversuch wartet eine Sekunde, zählt für die Sperre und, wenn er von außen kommt, für „Notaus von selbst“.
4. <a id="kn-zugang-s4"></a>**Zweiter Schritt?**: Hat das Profil (oder der Admin) den zweiten Schritt an und ist der Browser nicht als vertraut eingetragen, kommt als Nächstes der Code aus der App oder ein Passkey. Ein falscher Code zählt wie eine falsche PIN.
5. <a id="kn-zugang-s5"></a>**Cookie setzen**: Der Zähler der Adresse wird gelöscht; Fehlversuche Fremder für den Namen zählen weiter. Das Profil-Cookie ist signiert und steht in der Liste der angemeldeten Browser; es gilt höchstens 90 Tage ohne Nutzung und wird erneuert, solange es benutzt wird. Das Admin-Cookie ist mit Passwort, einem eigenen Schlüssel dieses Spark und dem zweiten Schritt signiert. War der zweite Schritt dabei (Code, Passkey oder vertrauter Browser), trägt die Sitzung sein Zeichen: nur dann zählt eine Admin-Rolle des Profils, ohne eigene Admin-Anmeldung. Danach liest das Panel Kalender und Mails des Profils im Hintergrund vorab (vorwaermen.py, höchstens alle 600 Sekunden), damit seine Seiten sofort aufgehen. Ist die Art des Browsers neu für das Profil, bekommen seine Geräte einen Hinweis (anmeldehinweis.py, höchstens 5 am Tag).
6. <a id="kn-zugang-s6"></a>**Profil bestimmen**: Zuerst, was nur das Panel selbst setzt (Telegram, „Spark fragen“ über MCP), dann der Geräteschlüssel (nur sein Hash ist gespeichert), dann das Cookie: Signatur, Alter, Sitzung noch in der Liste und nicht abgemeldet. Der Schlüssel der eigenen iPhone-App zählt für eine Admin-Rolle nur, wenn er nach dem zweiten Schritt angelegt oder einmal mit Code oder Passkey in der App an ihn gebunden wurde; sonst nennt das Panel den Grund als festes Wort (key_older, no_mfa, not_admin, app_off, notaus).
7. <a id="kn-zugang-s7"></a>**Schlüssel für diesen Weg frei?**: Ein Schlüssel mit Bereich (App, Uhr, Raum, Home Assistant, Schreibhilfe, Begleiter, Terminal) reicht nur für seine eigenen Pfade und nur, solange Admin und Profil die Funktion anhaben. Ist sie gerade aus oder hat das Profil seinen eigenen Notaus an, antwortet das Panel mit 503 statt 401, damit die App ihre Kopplung behält.
8. <a id="kn-zugang-s8"></a>**Ohne Profil und Gastzugang aus?**: Ohne Profil kommt nur durch, wer der Admin ist (Cookie oder HTTP Basic, dessen Fehlversuche wie auf der Anmeldeseite zählen), oder wenn der Admin den Assistenten ohne Passwort freigegeben hat. Gäste bekommen dann nur Frage und Antwort.
9. <a id="kn-zugang-s9"></a>**Zu viele Anfragen?**: Je Profil, sonst je Adresse, zählt das Panel die Anfragen der letzten Minute: im Chat 120 für ein Profil oder den Admin, 30 für einen Gast. Ein Weg mit eigenem Sitzungsschlüssel (Spontanhilfe) zählt nach dem richtigen Schlüssel je Sitzung, nicht je Adresse: von außen haben alle die Adresse des Reverse-Proxys; ebenso zählt das Sprachmodell per API (/v1) je Schlüssel, Admin-Profile ohne Grenze. Retry-After nennt die echten Sekunden bis zum nächsten Versuch.
10. <a id="kn-zugang-s10"></a>**Gast, alle Plätze belegt?**: Gäste teilen sich 4 gleichzeitige Plätze im Chat. Ein Platz, den niemand freigibt, gilt nach 10 Minuten wieder als frei.
11. <a id="kn-zugang-s11"></a>**Freigabe je Funktion**: Für jede Funktion fragt das Panel in fester Reihenfolge: Schalter des Admins (und der Funktion, auf der sie aufbaut), Gast (bekommt nie eine), vom Admin für das Profil gesperrt, eigener Wunsch des Profils, zweiter Schritt nötig. Gelesen wird bei jeder Anfrage neu, eine Änderung gilt also sofort.
12. <a id="kn-zugang-s12"></a>**Weiter zur Vorbereitung**: Die Anfrage geht mit ihrem Profil (oder als Gast) an chat_turn.prepare. Die Sprache bekommt Vorrang vor Hintergrundarbeit, und die anderen offenen Seiten des Profils sehen „antwortet gerade“.

**Beispiele:** Anmeldung mit PIN: Angemeldet: der Browser hat ein signiertes Cookie. · Admin-Profil meldet sich mit Code an: Angemeldet und gleich Admin: die Sitzung trägt das Zeichen des zweiten Schritts. · Fremder rät eine PIN: Abgewiesen; nach 5 Fehlversuchen ist die Adresse gesperrt. · Frage aus der iPhone-App: Durch: Profil aus dem Geräteschlüssel, Freigaben je Funktion. · Gast, Gastzugang aus: Abgewiesen mit 401: ohne Profil kein Assistent.

#### Regeln

Gilt bei: [Schritt 6](#kn-zugang-s6), [Schritt 7](#kn-zugang-s7)

| Weg hinein | Wie geprüft | Was er erreicht |
|---|---|---|
| Browser mit Profil | signiertes Cookie, Sitzung in der Liste | alles des Profils |
| Admin | Passwort-Cookie oder HTTP Basic | Admin-Seiten; HTTP Basic nur ohne zweiten Schritt |
| Profil mit Admin-Rolle | Cookie mit Zeichen des zweiten Schritts; App-Schlüssel von danach oder einmal mit Code in der App bestätigt (sonst ein festes Wort als Grund) | Admin-Seiten seiner Rolle; nur „Schutz ändern“ fragt den Code |
| Geräteschlüssel ohne Bereich | Hash des Schlüssels | Assistent des Profils, keine Verbindungen oder Sicherheit ändern |
| Geräteschlüssel mit Bereich | Hash, Pfad, Schalter | nur die Pfade seines Bereichs |
| Gast | nur mit Assistent ohne Passwort | Frage und Antwort, kein Werkzeug |

#### Hinter einem Proxy

- X-Forwarded-For zählt nur von einem eingetragenen Proxy (oder einem auf dem Spark selbst, solange keiner eingetragen ist). Sonst könnte jedes Gerät behaupten, eine andere Adresse zu sein, und die Sperre umgehen.
- Ein Proxy in Docker auf dem Rechner des Panels darf mit seinem Docker-Netz eingetragen werden (guard.proxy_entry: nur in 172.16.0.0/12, /16 oder kleiner), ein Heimnetz nie. Nennt der Proxy als Absender diesen Rechner selbst, Loopback oder sein eigenes Netz, gilt das als „von außen“ (notaus._behind_proxy_home): so sieht er Absender über IPv6 oder einen Tunnel.

#### Abmelden

- Ein abgemeldetes Cookie wird auch auf dem Server ungültig, eine Kopie davon geht nicht mehr. Beim Admin gilt das für jede Kopie derselben Anmeldung.

#### Zahlen (aus dem Code)

- **5** Fehlversuche je Adresse in 15 Minuten bis zur Sperre ([Schritt 2](#kn-zugang-s2), [Schritt 3](#kn-zugang-s3))
- **10** Fehlversuche je Name in 15 Minuten bis zur Sperre ([Schritt 2](#kn-zugang-s2), [Schritt 3](#kn-zugang-s3))
- **60 s** erste Sperre, jede weitere doppelt so lang bis 60 Minuten ([Schritt 2](#kn-zugang-s2))
- **30** Fehlversuche je Name in 24 Stunden höchstens ([Schritt 2](#kn-zugang-s2), [Schritt 3](#kn-zugang-s3))
- **120** Chat-Anfragen je Minute für ein Profil ([Schritt 9](#kn-zugang-s9))
- **4** gleichzeitige Plätze für Gäste ([Schritt 10](#kn-zugang-s10))
- **90** Tage höchstens für eine Anmeldung im Browser ([Schritt 5](#kn-zugang-s5))

#### Einstellen

- Einstellungen → Sicherheit → Assistent ohne Passwort: Gäste dürfen fragen (Standard aus).
- Einstellungen → Sicherheit → Anmeldung im Browser: wie viele Tage ohne Nutzung ein Profil angemeldet bleibt.
- Personen und Geräte → Gesperrte Funktionen: eine Funktion für einzelne Profile sperren.
- Ich → Sicherheit: der zweite Schritt eines Profils.

#### Was du siehst

- Zustand → Live: unter Eingang angenommene Zugriffe aus dem Internet und abgewiesene Anmeldungen.
- Logs → Admin-Protokoll: Anmeldungen, Fehlversuche und Sperren.
- Ich → Sicherheit: die letzten Anmeldungen des eigenen Profils.

#### Im Code

- `app/panel/guard.py` `check`: Sperre vor dem Prüfen ([Schritt 2](#kn-zugang-s2))
- `app/panel/guard.py` `failed`: Fehlversuch zählen, sperren ([Schritt 3](#kn-zugang-s3))
- `app/panel/guard.py` `succeeded`: Zähler löschen, Browser merken ([Schritt 5](#kn-zugang-s5))
- `app/panel/account.py` `profile_login`: Anmeldung eines Profils ([Schritt 3](#kn-zugang-s3), [Schritt 5](#kn-zugang-s5))
- `app/panel/account.py` `second_step`: Code oder Passkey ([Schritt 4](#kn-zugang-s4))
- `app/panel/core.py` `is_main_admin`: Admin per Cookie oder HTTP Basic ([Schritt 6](#kn-zugang-s6))
- `app/panel/coadmin.py` `app_why`: warum die eigene iPhone-App gerade kein Admin ist ([Schritt 6](#kn-zugang-s6))
- `app/panel/profiles.py` `current`: das Profil hinter einer Anfrage ([Schritt 6](#kn-zugang-s6))
- `app/panel/profiles.py` `_cookie_user`: Cookie prüfen ([Schritt 6](#kn-zugang-s6))
- `app/panel/core.py` `assistant`: Profil, Gastzugang oder Admin ([Schritt 8](#kn-zugang-s8))
- `app/panel/guard.py` `limit`: Rate-Limit je Minute ([Schritt 9](#kn-zugang-s9))
- `app/panel/guard.py` `Slot`: Plätze für Gäste ([Schritt 10](#kn-zugang-s10))
- `app/panel/features.py` `reason`: warum eine Funktion nicht geht ([Schritt 11](#kn-zugang-s11))

Selbsttests: `test_panel`, `test_features`, `test_rechte_sofort`, `test_passkey`, `test_coadmin`

### Anfrage vorbereiten

chat_turn.prepare macht aus einer Chat-Anfrage einen fertigen Gesprächszug, bevor das Sprachmodell gefragt wird: wer spricht und was diese Person darf, der Systemprompt, Antworten auf Rückfragen und Vorschläge, die Sperren nach fremdem Text und die Liste der angebotenen Werkzeuge. Das geschieht in sieben festen Stufen (chat_turn.STUFEN: Eingang, Weg, Wer, Rechte und Sperren, wartendes Ja, Werkzeuge, Prompt), jede liest nur, was die Stufen davor gesetzt haben.

**Warum:** Das Modell soll nur sehen, was es in diesem Zug wirklich darf. Alles, was entscheidet (Rechte, Sperren, ein „Ja“ zu einem Vorschlag, die Auswahl bei einer Rückfrage), macht das Panel hier mit festen Regeln; das Modell sagt danach nur das Ergebnis.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Nachrichten lesen"])
  s14{{"2. Nur ein Stoppwort?"}}
  s2["3. Verlauf kürzen, Sperre übernehmen"]
  s3{{"4. Gast oder fremde Stimme?"}}
  s4["5. Weiche liest die Frage"]
  s5["6. Systemprompt bauen"]
  s6{{"7. Fester Satz?"}}
  s7{{"8. Antwort auf eine Rückfrage?"}}
  s8{{"9. Notaus oder Mein Notaus?"}}
  s9["10. Ja zu einem Vorschlag"]
  s10["11. Werkzeuge nach Rechten"]
  s11{{"12. Etwas nimmt Werkzeuge weg?"}}
  s12["13. Weiche grenzt ein"]
  s13(["14. Gesprächszug fertig"])
  s1 --> s14
  s14 -->|nein| s2
  s2 --> s3
  s3 -->|nein| s4
  s4 --> s5
  s5 --> s6
  s6 -->|nein| s7
  s7 -->|nein| s8
  s8 -->|nein| s9
  s9 --> s10
  s10 --> s11
  s11 -->|nein| s12
  s12 --> s13
  s1x(["Keine Nachricht (400)"])
  s1 -->|leer| s1x
  s14x(["„ende“, kein Modell"])
  s14 -->|ja| s14x
  s3x(["nur Frage und Antwort"])
  s3 -->|ja| s3x
  s6x(["Panel führt aus, kein Werkzeug"])
  s6 -->|ja| s6x
  s7x(["Panel führt die Wahl aus"])
  s7 -->|ja| s7x
  s8x(["nur lesen, kein Ja"])
  s8 -->|ja| s8x
  s11x(["weniger oder keine Werkzeuge"])
  s11 -->|ja| s11x
```

1. <a id="kn-vorbereiten-s1"></a>**Nachrichten lesen**: Übernommen werden nur Textnachrichten von Nutzer und Assistent, jede auf 20000 Zeichen gekürzt. Eine Antwort, die der Browser als aus Mail oder fremdem Text gemacht markiert hat, behält diese Marke. Eine Frage vom Assistenten-Blatt der Android-App kommt nur durch, wenn „Android: Spark als Assistent“ für das Profil freigegeben ist (sonst 403).
2. <a id="kn-vorbereiten-s14"></a>**Nur ein Stoppwort?**: Ist die ganze Nachricht ein Stoppwort oder ein Abschied („Stopp“, „Hör auf“, „Danke, das war's“, „Tschüss“; die eine Liste in stoppwort.py), endet der Zug hier: kein Modell, kein Werkzeug, nichts wird gespeichert, eine wartende Rückfrage dieses Gesprächs verfällt. Die Antwort ist nur das Ereignis „ende“; Seite, Apps und Begleiter hören auf zu sprechen und öffnen das Mikrofon nicht wieder, Telegram und Siri bekommen ein festes Wort. „Stopp die Musik“ bleibt eine Frage. Antwortet die Person auf eine Meldung des Spark („Nicht jetzt“, proactive.answers_note), bleibt das die Rückmeldung zur Meldung.
3. <a id="kn-vorbereiten-s2"></a>**Verlauf kürzen, Sperre übernehmen**: Der Verlauf wird auf sein Budget gekürzt. Steht eine Antwort aus fremdem Text unter den letzten drei Nachrichten, beginnt dieser Zug gesperrt; ältere werden gar nicht mehr mitgeschickt. Wünscht sich die Person in eigenen Worten ein Lied, bleibt so eine Antwort bis 7 Nachrichten zurück als Daten dabei (Akkorde, Stil). Mit „Natürliches Gespräch“ behält das Gespräch den Faden: ist der Zug ohnehin gesperrt, bleiben auch ältere solche Antworten dabei, und eine reine Frage mit Rückbezug („Was hattest du vorhin zum Wetter gesagt?“, chat.FADEN_REFERS) holt eine aus den letzten 7 Nachrichten zurück und sperrt den Zug, nie wenn die Weiche etwas zum Ändern sieht; Mail bleibt draußen. Eine Bildschirm-Beschreibung kommt nur als fester Hinweis mit und sperrt nichts. Mit „Lange Gespräche zusammenfassen“ kommt für ein Profil, was hier wegfiel, als kurze Zusammenfassung in den Systemprompt (verlaufkurz.fuer_zug, im Hintergrund geschrieben, ohne Mail- und Webtext).
4. <a id="kn-vorbereiten-s3"></a>**Gast oder fremde Stimme?**: Ohne Profil, oder am eigenen Lautsprecher oder Telefon, wenn die Spracherkennung nicht klar die Stimme des Profils gehört hat (am Telefon: und keine Telefon-PIN getippt wurde), gibt es nur Frage und Antwort: kein Werkzeug, kein Gedächtnis, kein Verlauf. Wessen Stimme es war, setzt nur das Panel selbst, nie die Anfrage. Eine Antwortstimme aus der Anfrage oder vom erkannten Sprecher gilt nur, wenn das Profil mit ihr sprechen darf (profiles.voice_ok: eine gestaltete Stimme nur die eigene oder eine feste).
5. <a id="kn-vorbereiten-s4"></a>**Weiche liest die Frage**: Feste Regeln ordnen die eigene letzte Nachricht einer Gruppe zu. Eine neue eigene Bitte, die nicht auf die Antwort aus fremdem Text zurückzeigt, lässt diese Antwort und ihre Sperre weg. Erkennt keine Regel die Frage, kann das Modell parallel einmal aus einer festen Liste wählen (wenn der Admin das anhat). Eine Folgefrage wie „Und morgen?“ übernimmt die Gruppe der eigenen Frage davor (intent.follow_up), solange diese höchstens 300 Sekunden zurückliegt (die Zeit gibt prepare hinein, intent.asked_age); Hinweiswörter geben ihre Gruppen dazu, auch neben der Wahl des Modells. Ein Foto mit Änderungswunsch (bilder.wants_change) ist die Gruppe Bilder, ohne Wahl des Modells.
6. <a id="kn-vorbereiten-s5"></a>**Systemprompt bauen**: Der Systemprompt des Admins, dazu Länge und Stil des Profils und ein Hinweis je Kanal (Uhr, Siri, Lautsprecher, Telefon, Telegram, App, Browser). Mit „Schneller Antwortbeginn“ geht, was nur für diesen Zug gilt, mit der Frage statt in den Systemprompt, damit der Server ihn aus dem Cache liest. Mit „Großes Gedächtnis kürzen“ stehen bei einem langen Gedächtnis nur die neuesten Fakten fest darin (höchstens 6000 Zeichen), dazu bis zu 5 ältere, die Wörter mit der Frage teilen, nur für diesen Zug (chat.memory_split). Ist das Wissensbuch an und hat Seiten, kommen bis zu 40 Seitentitel dazu, die am besten zur Frage passen, als fremder Text (wissensbuch.hint). Hat die Person das Gespräch auf eine ihrer Mappen beschränkt (Feld mappe, eine eigene ID, vom Panel geprüft), kommen deren Einträge nach den festen Stufen aus, kurz und ganz als fremder Text dazu (mappen.for_turn); der Zug ist dann gesperrt wie nach fremdem Text.
7. <a id="kn-vorbereiten-s6"></a>**Fester Satz?**: Sätze wie „Spark Notaus“, „Problem melden: …“ oder „Das war falsch“ führt das Panel selbst aus, nur aus den eigenen Worten des Profils und nie über MCP. Das Modell sagt nur das Ergebnis und bekommt in diesem Zug kein Werkzeug.
8. <a id="kn-vorbereiten-s7"></a>**Antwort auf eine Rückfrage?**: Hat das Panel gefragt, welches Gerät gemeint ist, gilt als Antwort ein Knopf, eine Zahl oder der Name, nur im selben Gespräch, vom eigenen Profil und innerhalb von 2 Minuten. „Keins davon“ bringt die ganze Liste, „Nein, den anderen“ korrigiert die letzte Wahl. Das Panel führt die Wahl aus und bietet an, sie sich zu merken; ein „Ja“ dazu zählt 15 Minuten. Ein direkter Smart-Home-Befehl ohne das nötige Codewort wartet 2 Minuten, gebunden an Gerät und Gespräch (chat.ha_take): ein Codewort von einem anderen Gerät des Profils führt ihn nicht aus und löscht ihn nicht. Ein verneinter Satz ist nie ein direkter Befehl. Hat das Panel gefragt, welcher Weg gemeint ist (Rückfrage zum Weg, klaeren.weg_answer), liest es die Antwort schon vor der Weiche: die Wahl führt den Satz davor mit dieser Gruppe aus, „Einfach antworten“ ohne ändernde Werkzeuge, alles andere lässt die Frage verfallen. Alles, was auf eine Antwort wartet (Ja, Codewort, Rückfrage), gehört zu seiner Quelle: Art des Geräts, Gespräch und Gerät (profiles.quelle; zwei iPhones, zwei Lautsprecher oder zwei Browser sind zwei Quellen). Ein schlichtes „Ja“ ohne eigenen Vorschlag, während einer auf einem anderen Gerät wartet oder von dort ersetzt wurde, führt nichts aus; das Modell bekommt dazu einen festen Satz (chat_turn.YES_ELSEWHERE).
9. <a id="kn-vorbereiten-s8"></a>**Notaus oder Mein Notaus?**: Ab Notaus-Stufe 2 oder mit dem eigenen Notaus des Profils werden alle wartenden Vorschläge verworfen; kein „Ja“ führt etwas aus. Lesen und Antworten gehen weiter.
10. <a id="kn-vorbereiten-s9"></a>**Ja zu einem Vorschlag**: Wartet ein Vorschlag aus diesem Gespräch (ein Termin, eine Mail-Änderung, ein Listeneintrag, eine Korrektur, ein Anruf, eine Antwort fürs reMarkable), entscheidet das Panel über das „Ja“. Ein Ja bestätigt genau eine Sache; jede Antwort erledigt alle anderen wartenden Vorschläge dieses Gesprächs.
11. <a id="kn-vorbereiten-s10"></a>**Werkzeuge nach Rechten**: Jede Werkzeuggruppe kommt nur mit Schalter des Admins, Freigabe für das Profil und den eigenen Daten dazu: Suche, Gedächtnis, Verlauf, Dokumente, Smart Home, Erinnerungen, Kalender, Mail. Telegram, die iPhone-App und CarPlay können das nur enger machen, nie weiter. Eine fremde erkannte Stimme an diesem Gerät bekommt nichts Persönliches. Eine Nachricht, die nur fragt („Weißt du, wie mein Bruder heißt?“: ein Satz mit Fragezeichen, nichts zum Merken), bekommt kein memory_save (chat.offer_memory), damit kein erfundener Fakt gespeichert wird.
12. <a id="kn-vorbereiten-s11"></a>**Etwas nimmt Werkzeuge weg?**: Der Notaus nimmt Werkzeuge ins Internet oder ändernde weg, „Spark fragen“ über MCP behält nur die Werkzeuge der Verbindung, ein Bild, ein fester Satz oder ein fester Weg des Panels (Anrufe per Assistent, rufen.py) lässt keines übrig. Für einen Gast wird die Liste noch einmal geleert, egal was sie gefüllt hat.
13. <a id="kn-vorbereiten-s12"></a>**Weiche grenzt ein**: Mit „Gezielte Werkzeugwahl“ bleibt nur die Gruppe der Frage übrig. Danach entscheidet das Panel, ob erst lokal gesucht wird (die Quellen-Weiche sagt intern, extern oder beides, nur für das eigene Profil; „Auch im Internet suchen“ nimmt die gemerkten eigenen Worte der Frage davor und sucht nur damit im Web; nie bei einem schlichten „Ja“ oder „Nein“ und nie, wenn es in diesem Zug schon etwas bestätigt ausgeführt hat), ob es ein eindeutiges Abrufen selbst macht und welches Werkzeug die erste Runde rufen muss. Mit „Schneller Antwortbeginn“ bekommt eine erkannte Gruppe immer dieselbe Liste in derselben Reihenfolge, so hält der Server je Gruppe einen Anfang im Cache; nur eine unklare Frage sieht die volle Liste.
14. <a id="kn-vorbereiten-s13"></a>**Gesprächszug fertig**: Der Systemprompt steht vorn, dazu die Werkzeuge und die Sperrregel. Der Notaus wird bei jedem Werkzeugaufruf neu gelesen: wird er während einer Antwort ausgelöst, hält er den nächsten Aufruf an. Jede Stufe hält ihre Sekunden (turn.stufen_s); Logs → Anfragen zeigt sie als s_<Stufe> am Schritt „Panel-Vorbereitung“, der Tempo-Test die Mitte je Stufe. Die eigenen und die geteilten Dokumentlisten werden gleichzeitig gelesen.

**Beispiele:** Gast fragt nach dem Wetter: Antwort ohne Werkzeug: Gäste bekommen nur Frage und Antwort. · „Das zweite“ nach einer Rückfrage: Das Panel schaltet das gewählte Gerät; das Modell sagt nur das Ergebnis. · Notaus Stufe 2, Frage nach Terminen: Nur lesende Werkzeuge; Termine eintragen wird nicht angeboten. · „Stopp“ mit Freihändig: Kein Modell, die Seite sagt „Gestoppt.“ und das Mikrofon bleibt zu.

#### Regeln

Gilt bei: [Schritt 11](#kn-vorbereiten-s10), [Schritt 12](#kn-vorbereiten-s11)

| Wer spricht | Werkzeuge | Persönliches | Ja zu Vorschlägen |
|---|---|---|---|
| Profil, eigener Login oder Schlüssel | nach Freigaben | ✓ | ✓ |
| andere erkannte Stimme an diesem Gerät | allgemeine | ✕ | ✕ |
| Spark fragen über MCP | nur die der Verbindung | nur lesen, kein Gedächtnis, keine Mail | ✕ |
| Gast oder unbekannte Stimme am Lautsprecher | ✕ | ✕ | ✕ |

#### Zahlen (aus dem Code)

- **20000** Zeichen höchstens je Nachricht ([Schritt 1](#kn-vorbereiten-s1))
- **2** Minuten gilt eine Auswahl bei einer Rückfrage ([Schritt 8](#kn-vorbereiten-s7))
- **15** Minuten wartet „Soll ich mir das merken?“ ([Schritt 8](#kn-vorbereiten-s7))
- **4** Knöpfe höchstens bei einer Rückfrage ([Schritt 8](#kn-vorbereiten-s7))
- **2** Notaus-Stufe ohne Aktionen ([Schritt 9](#kn-vorbereiten-s8))

#### Einstellen

- Personen und Geräte → Gesperrte Funktionen: was ein einzelnes Profil nicht bekommt.
- Funktionen → Rückfrage statt Raten: das Panel fragt nach, statt zu raten (Standard aus).
- Funktionen → Weiche: die festen Regeln, die die Werkzeuge eingrenzen.
- Funktionen → Ablauf und Freigabe zeigen: Werkzeuge unter der Antwort, ein wartender Vorschlag als Karte mit Ja und Nein und eine Frage am Ende der Antwort mit ihren Antworten als Knöpfen (Ja/Nein, A oder B), ein kurzes Ja darauf behält das Thema der Frage davor (nur eigenes Profil und Gerät, Standard aus).

#### Was du siehst

- Logs → Anfragen: je Frage Gruppe, Werkzeuge „x von y“, Pflichtwerkzeug und Sperre, ohne Inhalt.
- Zustand → Logs: Zeilen wie „weiche: Absicht …“, „chat: web search …“, „chat: memory_save not offered …“ oder „notaus: … Werkzeuge nicht angeboten“.

#### Im Code

- `app/panel/chat_turn.py` `prepare`: der ganze Ablauf ([Schritt 1](#kn-vorbereiten-s1), [Schritt 14](#kn-vorbereiten-s13))
- `app/panel/chat_turn.py` `STUFEN`: die sieben Stufen in fester Reihenfolge ([Schritt 1](#kn-vorbereiten-s1), [Schritt 14](#kn-vorbereiten-s13))
- `app/panel/chat_turn.py` `shared_stranger`: fremde Stimme am Lautsprecher ([Schritt 4](#kn-vorbereiten-s3))
- `app/panel/chat.py` `trim_history`: Verlauf kürzen ([Schritt 3](#kn-vorbereiten-s2))
- `app/panel/chat.py` `left_out`: Antworten aus fremdem Text weglassen ([Schritt 3](#kn-vorbereiten-s2), [Schritt 5](#kn-vorbereiten-s4))
- `app/panel/chat.py` `offer_memory`: kein memory_save, wenn die Nachricht nur fragt ([Schritt 11](#kn-vorbereiten-s10))
- `app/panel/intent.py` `classify_cfg`: feste Regeln der Weiche ([Schritt 5](#kn-vorbereiten-s4))
- `app/panel/klaeren.py` `answer`: Antwort auf eine Rückfrage ([Schritt 8](#kn-vorbereiten-s7))
- `app/panel/klaeren.py` `weg_answer`: Antwort auf die Rückfrage zum Weg ([Schritt 8](#kn-vorbereiten-s7))
- `app/panel/features.py` `allowed`: Freigabe je Funktion ([Schritt 11](#kn-vorbereiten-s10))
- `app/panel/notaus.py` `locked_tools`: was der Notaus wegnimmt ([Schritt 12](#kn-vorbereiten-s11))
- `app/panel/intent.py` `narrow`: Werkzeuge eingrenzen ([Schritt 13](#kn-vorbereiten-s12))
- `app/panel/chat_turn.py` `notaus_note`: Satz für das Modell bei Notaus ([Schritt 9](#kn-vorbereiten-s8), [Schritt 12](#kn-vorbereiten-s11))
- `app/panel/chat.py` `ha_take`: Befehl mit Codewort nur von seiner Quelle ([Schritt 8](#kn-vorbereiten-s7))
- `app/panel/profiles.py` `quelle`: die eine Quelle eines Zugs: Art, Gespräch, Gerät ([Schritt 8](#kn-vorbereiten-s7))
- `app/panel/profiles.py` `pending_replaced`: ein Ja, dessen Vorschlag von woanders ersetzt wurde ([Schritt 8](#kn-vorbereiten-s7))
- `app/panel/stoppwort.py` `ende`: ein ganzer Satz aus Stoppwörtern beendet das Gespräch ([Schritt 2](#kn-vorbereiten-s14))
- `app/panel/proactive.py` `answers_note`: Antwort auf eine Meldung des Spark ([Schritt 2](#kn-vorbereiten-s14))

Selbsttests: `test_klaeren`, `test_features`, `test_notaus`, `test_hardening`, `test_weiche`, `test_sicherheit_sofort`, `test_abbrechen`, `test_geraet_statt_profil`

### Weiche

Die Weiche ordnet die eigene letzte Nachricht einer Gruppe zu (Smart Home, Kalender, Wetter, Mail und so weiter, heute 26 Gruppen) und grenzt damit die Werkzeuge ein, die das Sprachmodell in diesem Zug sieht. Sie arbeitet mit festen Wortlisten; das Modell darf höchstens einmal aus einer festen Liste wählen, wenn keine Regel passt, und auch das kann nur eingrenzen.

**Warum:** Wenige passende Werkzeuge machen das Modell schneller und treffsicherer: es liest weniger und greift seltener daneben. Weil die Weiche nur wegnimmt, was die Rechte und Sperren übrig gelassen haben, kann ein falsch zugeordneter Satz nie mehr erlauben. Er kann ein Werkzeug fehlen lassen oder, bei einer Gruppe mit einem einzigen Werkzeug, dieses zur Pflicht machen; darum macht nur ein starkes Wort die Websuche zur Pflicht, nie ein privater Satz, und ein verneinter Satz nie ein änderndes Werkzeug.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Nur die eigene Nachricht"])
  s2{{"2. Nur Plaudern?"}}
  s3{{"3. Frage zum Spark?"}}
  s4["4. Wörter je Gruppe"]
  s5["5. Vorrang zwischen Gruppen"]
  s6{{"6. Gruppe erkannt?"}}
  s7["7. Hinweiswörter merken"]
  s8{{"8. Folgefrage?"}}
  s9{{"9. Gezielte Werkzeugwahl an?"}}
  s10{{"10. Modell ordnet ein?"}}
  s11["11. Eingrenzen"]
  s12{{"12. Knapp?"}}
  s13["13. Erstes Werkzeug festlegen"]
  s15{{"14. Rückfrage zum Weg?"}}
  s14(["15. Journal und Zählung"])
  s1 --> s2
  s2 -->|nein| s3
  s3 -->|nein| s4
  s4 --> s5
  s5 --> s6
  s6 -->|nein| s7
  s7 --> s8
  s8 -->|nein| s9
  s9 -->|ja| s10
  s10 -->|nein| s11
  s11 --> s12
  s12 -->|nein| s13
  s13 --> s15
  s15 -->|nein| s14
  s2 -.->|ja| s14
  s3 -.->|ja| s9
  s6 -.->|ja| s9
  s8x(["Gruppe der Frage davor"])
  s8 -->|ja| s8x
  s9 -.->|nein| s14
  s10x(["Grund „Modell“"])
  s10 -->|ja| s10x
  s12x(["kurze Liste"])
  s12 -->|ja| s12x
  s15x(["nur die feste Frage"])
  s15 -->|ja| s15x
```

1. <a id="kn-weiche-s1"></a>**Nur die eigene Nachricht**: Gelesen wird nur die letzte Nachricht der Person selbst, nie eine Antwort davor, fremder Text oder was das Modell geschrieben hat. Dazu kommen die Wörter, die der Admin unter Funktionen → Weiche gespeichert hat. Vor allen Regeln läuft ein Schritt Normalisierung (intent.normalize, auch für die Pflicht-Wörter): „Paeckchen“ und „Kueche“ in der Schreibweise der Wortlisten, „Wohnzimmerlampe“ als „Wohnzimmer lampe“, einige englische Wendungen auf Deutsch.
2. <a id="kn-weiche-s2"></a>**Nur Plaudern?**: Ist der ganze Satz ein Gruß oder Dank, ein Stoppwort („Stopp“, „Hör auf“: Grund „Stopp“) oder ruft er den Wunsch ab („Vergiss es“, „Lass es“, „Schon gut“, „Nein, doch nicht“: intent.cancel, Grund „Abbruch“), heißt die Gruppe „plaudern“. Die Antwort bekommt dann gar kein Werkzeug, also nie das Gedächtnis.
3. <a id="kn-weiche-s3"></a>**Frage zum Spark?**: „Wie verbinde ich Home Assistant?“ oder „Schalte die Websuche ein“ fragen nach dem Spark selbst, nicht nach einem Gerät oder einer Suche: Gruppe „spark“. Eine Frage zu Wörtern oder Sprachen zählt nie dazu, ebenso wenig „Was kannst du mir über die Frauenkirche erzählen?“: Das fragt nach dem Ding, außer es ist der Spark oder eine seiner Funktionen (hilfe.ABOUT); ebenso „Was ist ein Kalender?“, außer der Spark ist genannt (hilfe.SPARK_NAMED). Wurde auf einer Seite des Panels „Frag Spark“ benutzt, gilt dieselbe Gruppe nach fester Regel über den Ort der Frage.
4. <a id="kn-weiche-s4"></a>**Wörter je Gruppe**: Jede Gruppe hat ihre eingebaute Wortliste (Licht, Termin, Postfach, Schirm …). Ein Schaltverb ohne Gerät zählt nur als ganzer Befehl, „an“ oder „aus“ am Ende allein nur als „Alles aus“ (eine Liste, intent.SWITCH_VERB). Die Pflicht-Wörter des Admins und seine eigenen Wörter je Gruppe (höchstens 20, nur ganze Wörter) finden eine Gruppe zusätzlich, ersetzen aber nichts.
5. <a id="kn-weiche-s5"></a>**Vorrang zwischen Gruppen**: Treffen mehrere Gruppen, räumen feste Regeln auf: Wetter, Liste, Nachricht, Dokument und „Dokument erstellen“ gehen vor Smart Home, wenn kein Schaltbefehl dabei ist; Pakete vor Mail, außer jemand hat „mir geschrieben“ (dann Mail); ein Preis „laut Angebot, Rechnung oder Vertrag“ ist eine eigene Unterlage, nie die Websuche; eine Lesefrage nach eigenen Daten ohne Suchwort ohne andere Gruppe wird „mail“ („Hat mir die Bank geschrieben?“, nur mit genanntem Absender) oder „finden“ („Hat sich der Klempner gemeldet?“, „Was hatte ich bestellt?“), nie bei Zeitung, Web oder Archiv; „Habe ich neue Nachrichten?“ ist eine Nachricht, „Was gibt es in den Nachrichten?“ die Websuche; ein Auftrag, der regelmäßig wiederkommt oder etwas beobachtet, ist ein Agent; eine Frage zu Sprache oder Natur oder nach einem Unterschied ist nie ein Gerät; ein Preis oder Streik ist die Websuche, nicht das iPhone; „Ruf mich an“ ist der Rückruf des Spark, nicht das iPhone; „Liste der …“ in einer Datei ist nicht die eigene Liste; ein schwaches Suchwort allein („Ergebnis“, „gewonnen“, „Nachrichten“) in einem privaten Satz („Ergebnis meiner Blutuntersuchung“, „Nachrichten von Tom“, „Ich habe gewonnen“) ist keine Websuche. Eine Wissensfrage („Was ist eine Lampe?“, „Wie funktioniert eine Steckdose?“, „Wer hat den Strom erfunden?“, „Erklär mir …“), ein Witz oder Gedicht über ein Ding und „Ich bin in der Küche“ verlieren jede handelnde Gruppe, damit Websuche und Wikipedia bleiben, außer ein eigenes Ding oder ein Raum ist genannt (intent.KNOW); „Liste“ allein zählt nur mit eigenem oder Ortswort. Eine Notrufnummer bekommt nie den Anruf, sondern gar kein Werkzeug (Grund „Notruf“, intent.EMERGENCY), ein Anruf für später ist eine Erinnerung (intent.LATER). „Bescheid“ ist ein Amtsbescheid nur zusammengesetzt oder mit dem Amt, „Sag Anna Bescheid“ eine Nachricht. Zuletzt nehmen die „Nicht bei“-Wörter des Admins Gruppen wieder heraus.
6. <a id="kn-weiche-s6"></a>**Gruppe erkannt?**: Eine Gruppe oder höchstens 2 gelten als klar und grenzen ein. Mehr Gruppen auf einmal sind nicht klar genug: dann bleiben alle Werkzeuge. Kommt „finden“ (eigene Daten suchen) mit zu vielen Gruppen, fällt zuerst „dokument“ weg, denn Finden sucht auch in den Dokumenten.
7. <a id="kn-weiche-s7"></a>**Hinweiswörter merken**: Erkennt keine Regel eine Gruppe sicher, sucht die Weiche schwächere Hinweiswörter: „gießen“ deutet aufs Wetter, „Freitag“ auf den Kalender. Ein Hinweis grenzt nie ein; er sorgt nur dafür, dass die Werkzeuge seiner Gruppe bleiben, wenn später eingegrenzt wird.
8. <a id="kn-weiche-s8"></a>**Folgefrage?**: Ist die Nachricht kurz (höchstens 80 Zeichen), zeigt sie wirklich zurück („und …“, „wieder“, „auch“, „davon“; nie ein nacktes „es“, „dort“ oder „ihr“, intent.FOLLOW), kam die eigene Frage davor höchstens 300 Sekunden vorher in diesem Gespräch (intent.asked_age, nur im Speicher; sonst „weiche: Folgefrage zu alt“) und hatte sie eine klare Gruppe, gilt diese Gruppe wieder. Es zählt nur die eigene Frage, nie die Antwort. Im Journal steht „weiche: Folgefrage“. Ebenso ein schlichtes „Ja“/„Nein“ oder ein Knopf der Rückfrage-Karte auf die Frage der Antwort davor (ablauf.was_asked, zehn Minuten, dasselbe Gespräch): „weiche: Antwort auf Rückfrage“. Kam die Antwort davor aus Mail, bleibt sie dann im Gespräch, gesperrt wie jede Mail-Folgefrage (ablauf.was_asked mit use=False).
9. <a id="kn-weiche-s9"></a>**Gezielte Werkzeugwahl an?**: Nur mit diesem Schalter grenzt die Weiche ein, und nicht bei einem Bild oder einem direkten Smart-Home-Befehl. Ohne ihn bleibt die Gruppe nur für Journal und Statistik; das Modell sieht alle Werkzeuge, die die Rechte erlauben.
10. <a id="kn-weiche-s10"></a>**Modell ordnet ein?**: Hat keine Regel eine Gruppe gefunden und steht „Fragen, die keine Regel erkennt“ auf „Modell“, wählt das Sprachmodell einmal eine Gruppe aus der festen Liste (nur JSON, nur die eigene Nachricht). Die Frage läuft schon ab dem Beginn der Vorbereitung nebenher; gewartet wird höchstens 4 Sekunden, mit „Schneller Antwortbeginn“ nur 300 ms nach der Vorbereitung. Mit der Einordnung mit Wahrscheinlichkeit zählt die Wahl erst ab der Schwelle (Standard 80 %); mit Funktionen → Hilfsmodell fragt sie erst das kleine Hilfsmodell, lädt es noch oder ist es unsicher, sofort das große, die Schwelle bleibt dieselbe. Die Hinweis-Gruppen bleiben neben der Wahl. In einer Wartungspause des Sprachmodells wird es nicht gefragt.
11. <a id="kn-weiche-s11"></a>**Eingrenzen**: Bei einer klaren Gruppe bleiben ihre Werkzeuge, dazu immer 3 feste (sich etwas merken, eigene Dokumente, Finden in allen eigenen Daten), die Werkzeuge der Hinweise, die zusätzlichen Werkzeuge des Admins für diese Gruppe (höchstens 6) und was die eigenen Worte ausdrücklich nennen („aufs reMarkable“, der Rechner nur, wenn die eigenen Worte ihn nennen oder die Frage am Begleiter kam). Alles nur, soweit schon angeboten. Ist von der Gruppe nichts angeboten, steht die Gruppe auf „nicht eingrenzen“ oder ist der Satz verneint („Ruf Mama nicht an“, „Mach das Licht nicht aus“: intent.negated, eine feste Regel; „nicht vergessen“ zählt nicht), bleiben alle; das Journal nennt dann „verneint“.
12. <a id="kn-weiche-s12"></a>**Knapp?**: Bleibt die Frage ohne Gruppe, steht die Einstellung auf „Knapp“ und verlangt kein Pflicht-Wort ein Werkzeug, bekommt das Modell nur die kurze Liste: Websuche, Wikipedia, Archiv, frühere Gespräche, die festen Werkzeuge und die Werkzeuge der Hinweis-Gruppen. Es liest weniger und beginnt früher.
13. <a id="kn-weiche-s13"></a>**Erstes Werkzeug festlegen**: Eine einzige klare Gruppe, ein Pflicht-Werkzeug und nur dieses aus der Gruppe angeboten: die erste Runde muss genau dieses rufen („Wie wird das Wetter?“). Pflicht ist nie ein änderndes Werkzeug aus einer Admin-Regel, nie die Websuche bei einem privaten Satz (chat.PRIVATE_WORDS) und bei einem verneinten Satz nur ein lesendes ohne Internet, das dann mit Namen gerufen wird (chat.first_tool). Ein kurzer, eindeutiger Lesesatz („Wie ist das Wetter heute?“) wird mit „Eindeutiges direkt abrufen“ vom Panel selbst abgerufen, für morgen und übermorgen mit dem Datum, das das Panel ausrechnet; „Was war meine letzte Bestellung?“ sucht es mit festen Wörtern in den Mails (intent.DIRECT_ARGS).
14. <a id="kn-weiche-s15"></a>**Rückfrage zum Weg?**: Mit Funktionen → Rückfrage zum Weg (Standard aus) fragt das Panel, bevor sich etwas ändert, welcher Weg gemeint ist (intent.ask_route, feste Regeln, nie das Modell): zwei nahe Gruppen, die beide etwas ändern und angeboten sind (Mail oder Nachricht, Termin oder Erinnerung, Anruf oder Nachricht, Liste oder Erinnerung), oder eine ändernde Gruppe nur auf schwache Zeichen (nur Hinweiswörter, eine Folgefrage mit etwas Neuem, die Wahl des Modells unter ihrer Schwelle). Nie bei einer Lese- oder Wissensfrage, einem verneinten Satz, Abbruch oder Stopp, nach Text von außen, für Gäste, eine fremde Stimme oder MCP, nie wenn der Satz den Weg selbst nennt oder beide Wünsche verbindet, nie über 300 Zeichen, höchstens einmal je Zug und nie zweimal für denselben Satz (klaeren.weg_ask). Frage und Knöpfe kommen aus der festen Tabelle intent.ASK_SAYS (intent.ask_texts, höchstens 2 Wege und immer „Einfach antworten“, gesprochen mit „erstens, zweitens …“); diese Antwort ist nur die Frage, ohne Modell und ohne Werkzeug. Die Wahl führt den Satz mit der gewählten Gruppe aus (Grund „Rückfrage“), „Einfach antworten“ ohne ändernde Werkzeuge, und zählt als Korrektur (weiche.learn_choice, nur Gruppen und Zahlen).
15. <a id="kn-weiche-s14"></a>**Journal und Zählung**: Jeder Zug schreibt eine Zeile „weiche: Absicht … | Grund … | Hinweis … | Werkzeuge x von y | Pflicht … | gesperrt … | eingrenzen an/aus“; ein Grundwort steht nur da, wenn es noch in der Nachricht steht. Gezählt werden je Tag und Gruppe nur Anzahlen (8 Tage), nie ein Wort der Frage. Mit „Unklare Fragen anonym merken“ kommt eine unklare Frage eines Profils (nie eines Gastes, nie mit dem Codewort) zusätzlich geschwärzt auf die Weiche-Seite: feste Regeln wie bei „Probleme melden“, Kontaktnamen und jede Zahl werden Platzhalter, eine zweite Prüfung verwirft, was noch persönlich wirkt (weiche_unklar.anon); ohne Profil, Gerät und Uhrzeit, versiegelt, höchstens 100 Sätze, 7 Tage. Dann geht die Liste an die Antwort.

**Beispiele:** „Mach das Licht im Wohnzimmer aus“: Gruppe smarthome (Wort „Licht“): das Modell sieht nur die Smart-Home-Werkzeuge und die festen. · „Und morgen?“ nach einer Wetterfrage: Keine Regel greift, aber die Folgefrage übernimmt „wetter“: nur das Wetter-Werkzeug ist Pflicht. · „Muss ich die Pflanzen gießen?“ mit „Knapp“: Unklar, Hinweis „gießen“ → wetter: kurze Liste plus Wetter-Werkzeug. · „Danke!“: Gruppe plaudern: Antwort ohne Werkzeug. · „Ruf Mama nicht an“: Gruppe iphone, aber verneint: nichts wird eingegrenzt, kein Werkzeug ist Pflicht. · „Schreib Tom eine Mail, dass ich später komme“ mit „Rückfrage zum Weg“: Zwei nahe Gruppen mail und nachricht: das Panel fragt „Soll ich erstens als E-Mail schicken, zweitens als Nachricht im Haus schicken oder drittens einfach antworten?“, nichts ändert sich vor der Wahl. · „Was ist eine Lampe?“: Wissensfrage: Smart Home fällt weg, das Modell behält Websuche und Wikipedia.

#### Regeln

Gilt bei: [Schritt 9](#kn-weiche-s9)

| Fragen, die keine Regel erkennt | Was das Modell sieht | Zeit |
|---|---|---|
| Alle Werkzeuge (Standard) | alles, was die Rechte erlauben | keine zusätzliche |
| Modell ordnet ein | die gewählte Gruppe und die Hinweis-Gruppen | eine kurze Modellfrage nebenher |
| Knapp | kurze Liste und Hinweis-Gruppen | keine, beginnt früher |
| Einordnung mit Wahrscheinlichkeit | die Gruppe erst ab der Schwelle | eine kurze Einordnung nebenher |

#### Alltagsquote

- Die Testsätze (249) halten jede gemeldete Fehlzuordnung fest und müssen alle stimmen. Die Alltagssätze (216) wurden nie zum Einstellen benutzt: sie messen, wie viele richtig landen, von einem Hinweis geschützt werden, offen bleiben oder falsch landen. Ein Selbsttest verbietet, dass richtig plus geschützt sinkt oder falsch steigt.

#### Gegenprobe

- Die Gegenprobe (101 Sätze: Wissensfragen mit Alltagswörtern, Verneinungen, Plaudern, Stopp und Abbruch, Anrufe) misst die andere Seite: Sätze, die keine oder eine bestimmte Gruppe nicht bekommen dürfen. Gezählt werden falsche Sätze und davon die, bei denen die erste Runde ein Werkzeug rufen müsste („falsch erzwungen“). Ein Selbsttest erlaubt beiden Zahlen nur zu sinken. In app/ druckt python3 panel/intent_bench.py alle drei Messungen und die Verwechslungen je Gruppe.

#### Quellen-Messbank

- Die Quellen-Messbank (66 Sätze, deutsch und englisch) prüft für Lese- und Wissensfragen, ob der heutige Weg (Weiche, Eingrenzen, „Erst lokal“) intern, extern oder beides entscheidet und ob die nötigen eigenen Quellen erreichbar sind: Mail, Anhang, Dokument, Termin, Kontakt, Gespräch, Liste, Wissensbuch, Web. Gemessen mit allen Schaltern frei, ohne Daten, Uhr und Modell. Ein Selbsttest hält die Untergrenze; sie sinkt nie.

#### Quellen-Weiche (zweite Stufe)

- Die Weiche hier ist die erste Stufe: sie bestimmt, was eine Handlung braucht. Für eine Wissens- oder Lesefrage entscheidet danach die Quellen-Weiche (quellen.klasse) mit festen Regeln, nie das Modell: intern (eigene Daten), extern (Welt) oder beides. Eigene Quelle genannt, eine Gruppe der eigenen Daten oder ein Besitzwort mit eigenen Daten heißt intern; Aktuelles und Welt (Wetter, Bahn, Preise, Nachrichten, Ämter) extern; zeitloses Wissen und Wie-Fragen zum eigenen Gerät beides. Sonst prüft eine Treffer-Probe im eigenen Finden-Index (höchstens 150 ms, im eigenen Thread, nur für das eigene Profil, nie für Gäste, fremde Stimmen oder MCP): starke Treffer intern, schwache beides, keine extern. Ohne Finden bleibt es wie vorher. „Erst lokal“ fragt bei intern und beides alle freigegebenen Quellen (quellen.blick); bei beides sucht das Panel selbst mit den eigenen Worten im Web, bevor eine Mail gelesen ist. Die Messbank misst beide Stufen zusammen.

#### Werkzeugnamen

- Überall, wo ein Werkzeug sichtbar wird, steht ein lesbarer Name aus einer Tabelle (98 Werkzeuge), zum Beispiel „Postfach-Überblick“ statt mail_tidy_overview.

#### Zahlen (aus dem Code)

- **26** Gruppen der Weiche ([Schritt 4](#kn-weiche-s4), [Schritt 6](#kn-weiche-s6))
- **2** Gruppen höchstens, die noch eingrenzen ([Schritt 6](#kn-weiche-s6))
- **80** Zeichen höchstens für eine Folgefrage ([Schritt 8](#kn-weiche-s8))
- **4** Sekunden höchstens für die Wahl des Modells ([Schritt 10](#kn-weiche-s10))
- **300 ms** Wartezeit mit „Schneller Antwortbeginn“ ([Schritt 10](#kn-weiche-s10))
- **80 %** Standard-Schwelle der Einordnung ([Schritt 10](#kn-weiche-s10))
- **249** eingebaute Testsätze ([Schritt 4](#kn-weiche-s4), [Schritt 5](#kn-weiche-s5))
- **216** Alltagssätze zum Messen ([Schritt 15](#kn-weiche-s14))
- **101** Sätze der Gegenprobe ([Schritt 15](#kn-weiche-s14))
- **300** Sekunden höchstens bis zur Folgefrage ([Schritt 8](#kn-weiche-s8))
- **66** Sätze der Quellen-Messbank ([Schritt 15](#kn-weiche-s14))
- **150** ms höchstens für die Treffer-Probe der Quellen-Weiche ([Schritt 15](#kn-weiche-s14))
- **20** Versionen für Rückgängig ([Schritt 4](#kn-weiche-s4))
- **2** Wege höchstens in einer Rückfrage zum Weg ([Schritt 14](#kn-weiche-s15))
- **300** Zeichen höchstens für eine Rückfrage zum Weg ([Schritt 14](#kn-weiche-s15))

#### Einstellen

- Funktionen → Gezielte Werkzeugwahl: ohne diesen Schalter grenzt die Weiche nichts ein (Standard aus).
- Funktionen → Weiche: eigene Wörter je Gruppe, „Nicht bei“, zusätzliche Werkzeuge, Gruppen ohne Eingrenzen, Pflicht-Wörter, eigene Testsätze und was Fragen bekommen, die keine Regel erkennt. Jede Änderung läuft vorher durch alle Testsätze; ändert sich einer, wird erst nach Bestätigung gespeichert. Rückgängig hält die letzten 20 Fassungen.
- Funktionen → Rückfrage zum Weg: vor einer Änderung fragt das Panel, welcher Weg gemeint ist (Standard aus, baut auf „Rückfrage statt Raten“).
- Funktionen → Eindeutiges direkt abrufen: kurze Lesefragen ruft das Panel selbst ab (Standard aus).
- Funktionen → Weiche abstimmen (Standard aus): das Sprachmodell schlägt Wörter je Gruppe vor, das Panel behält ein Wort nur, wenn kein Testsatz kippt, die Übungshälfte besser und die Prüfhälfte nicht schlechter wird; gespeichert wird erst mit „Übernehmen“.
- Funktionen → Gezielte Werkzeugwahl → Unklare Fragen anonym merken (Standard aus): unklare Fragen der Profile stehen geschwärzt bei „unklar“ auf der Weiche, mit „Gehört zu …“ zum Feintunen; jedes Profil kann es unter Ich → Gespräch → Datenschutz für sich ausschalten.

#### Was du siehst

- Funktionen → Weiche: „Satz ausprobieren“ zeigt den ganzen Weg eines Satzes ohne Modell; dazu Testsätze, Alltagsquote, Gegenprobe und Statistik (7 Tage, nur Anzahlen).
- Zustand → Logs: Zeilen „weiche: Absicht …“, „weiche: Folgefrage“, „weiche: Folgefrage zu alt“, „weiche: Modell-Zuordnung …“ und „weiche: direkt abgerufen“.
- Logs → Anfragen: je Frage Gruppe, Werkzeuge „x von y“ und was aus der Wahl des Modells wurde.

#### Im Code

- `app/panel/intent.py` `classify`: Gruppen nach festen Wörtern und Vorrang ([Schritt 1](#kn-weiche-s1))
- `app/panel/intent.py` `Route`: Gruppe, Grund, Hinweise; wann klar ([Schritt 6](#kn-weiche-s6))
- `app/panel/intent.py` `hints_of`: Hinweiswörter ([Schritt 7](#kn-weiche-s7))
- `app/panel/intent.py` `follow_up`: Folgefrage ([Schritt 8](#kn-weiche-s8))
- `app/panel/intent.py` `ask_model`: Wahl des Modells aus fester Liste ([Schritt 10](#kn-weiche-s10))
- `app/panel/intent.py` `pick_in_time`: auf die Wahl warten oder abbrechen ([Schritt 10](#kn-weiche-s10))
- `app/panel/intent.py` `narrow`: Werkzeuge eingrenzen ([Schritt 11](#kn-weiche-s11))
- `app/panel/intent.py` `lean`: kurze Liste bei „Knapp“ ([Schritt 12](#kn-weiche-s12))
- `app/panel/intent.py` `forced`: Pflicht für die erste Runde ([Schritt 13](#kn-weiche-s13))
- `app/panel/intent.py` `negated`: Verneinung: nie eingrenzen, keine Pflicht ([Schritt 11](#kn-weiche-s11), [Schritt 13](#kn-weiche-s13))
- `app/panel/intent.py` `cancel`: „Vergiss es“ als Abbruch ohne Werkzeug ([Schritt 2](#kn-weiche-s2))
- `app/panel/chat.py` `PRIVATE_WORDS`: private Sätze: keine Websuche aus schwachen Wörtern ([Schritt 13](#kn-weiche-s13), [Schritt 5](#kn-weiche-s5))
- `app/panel/chat.py` `first_tool`: Pflicht-Werkzeug der ersten Runde ([Schritt 13](#kn-weiche-s13))
- `app/panel/weiche.py` `count`: Statistik ohne Inhalt ([Schritt 15](#kn-weiche-s14))
- `app/panel/weiche_unklar.py` `anon`: unklare Fragen geschwärzt ([Schritt 15](#kn-weiche-s14))
- `app/panel/weiche.py` `trace`: Satz ausprobieren ([Schritt 15](#kn-weiche-s14))
- `app/panel/intent_alltag.py` `measure`: Alltagsquote ([Schritt 15](#kn-weiche-s14))
- `app/panel/quellen_bench.py` `measure`: Quellen-Messbank ([Schritt 15](#kn-weiche-s14))
- `app/panel/intent.py` `OWN_WROTE`: Lesefrage: jemand hat mir geschrieben → mail ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `OWN_READ`: Lesefrage nach eigenen Daten → finden ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `OWN_PAPER`: Preis laut eigener Unterlage, nie das Web ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `PARCEL_MAIL`: Paketwort mit eigener Mail → mail ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `NARROW_KEEP`: bleibt immer beim Eingrenzen ([Schritt 11](#kn-weiche-s11))
- `app/panel/intent.py` `normalize`: ein Schritt Normalisierung vor allen Regeln ([Schritt 1](#kn-weiche-s1), [Schritt 4](#kn-weiche-s4))
- `app/panel/intent.py` `KNOW`: Wissensfrage: keine handelnde Gruppe ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `EMERGENCY`: Notruf: kein Anruf, kein Werkzeug ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `LATER`: Anruf für später: Erinnerung ([Schritt 5](#kn-weiche-s5))
- `app/panel/intent.py` `FOLLOW`: Folgefrage nur mit echtem Rückbezug ([Schritt 8](#kn-weiche-s8))
- `app/panel/intent.py` `asked_age`: Folgefrage nur, solange die Frage davor frisch ist ([Schritt 8](#kn-weiche-s8))
- `app/panel/intent_bench.py` `gegen`: Gegenprobe: falsch und falsch erzwungen ([Schritt 15](#kn-weiche-s14))
- `app/panel/quellen.py` `klasse`: zweite Stufe: intern, extern oder beides ([Schritt 15](#kn-weiche-s14))
- `app/panel/quellen.py` `blick`: die Quellen des kurzen Blicks je Klasse ([Schritt 15](#kn-weiche-s14))
- `app/panel/intent.py` `ask_route`: Rückfrage zum Weg: wann das Panel fragt ([Schritt 14](#kn-weiche-s15))
- `app/panel/intent.py` `ask_texts`: Frage und Knöpfe aus fester Tabelle ([Schritt 14](#kn-weiche-s15))
- `app/panel/intent.py` `ASK_SAYS`: die Wege, nach denen gefragt wird ([Schritt 14](#kn-weiche-s15))
- `app/panel/klaeren.py` `weg_ask`: Frage stellen, nie zweimal derselbe Satz ([Schritt 14](#kn-weiche-s15))
- `app/panel/weiche.py` `learn_choice`: die Wahl als Korrektur, nur Gruppen und Zahlen ([Schritt 14](#kn-weiche-s15))

Selbsttests: `test_intent`, `test_klaeren`, `test_intent_alltag`, `test_quellen_bench`, `test_quellen`, `test_weiche`, `test_weiche_unklar`, `test_werkzeuge`, `test_systemone`

### Antwort bauen

Hier entsteht die Antwort: Das Panel fragt das Sprachmodell in Runden, lässt angebotene Werkzeuge laufen, prüft jeden fertigen Satz mit festen Regeln und schickt Text und Ton als einen Strom ans Gerät. Die Prüfungen entscheidet das Panel, nie das Modell.

**Warum:** Ein Sprachmodell erfindet gern Uhrzeiten, Beträge oder Taten („Licht ist an“), die nie passiert sind. Gesprochen wirkt das wie eine Tatsache. Deshalb sagt das Panel nur Sätze, die zu dem passen, was wirklich gelesen oder getan wurde, und beginnt trotzdem schnell zu sprechen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Frage kommt an"])
  s2["2. Strom öffnen, Sofort-Satz"]
  s3["3. Was das Panel selbst erledigt"]
  s4["4. Runde vorbereiten"]
  s5["5. Streamen und in Sätze schneiden"]
  s6{{"6. Zahl ohne Beleg?"}}
  s7{{"7. Tat ohne Werkzeug?"}}
  s8["8. Zeigen und sprechen"]
  s9{{"9. Datenfrage ohne Nachsehen?"}}
  s10{{"10. Werkzeug gewünscht?"}}
  s11["11. Werkzeuge ausführen"]
  s12["12. Ehrliche Schlusssätze"]
  s13["13. Nachfragen des Panels"]
  s14(["14. Strom endet"])
  s1 --> s2
  s2 --> s3
  s3 --> s4
  s4 --> s5
  s5 --> s6
  s6 -->|nein| s7
  s7 -->|nein| s8
  s8 --> s9
  s9 -->|nein| s10
  s10 -->|ja| s11
  s11 --> s12
  s12 --> s13
  s13 --> s14
  s6x(["Satz fällt weg, am Ende ein ehrlicher Satz"])
  s6 -->|ja| s6x
  s7x(["Satz fällt weg, am Ende „hat nicht geklappt“"])
  s7 -->|ja| s7x
  s9 -.->|ja| s4
  s10 -.->|nein| s12
  s11 -.->|nächste Runde| s4
```

1. <a id="kn-antwort-s1"></a>**Frage kommt an**: chat() prüft das Rate-Limit, setzt die Marke „Sprache läuft“ (Hintergrundarbeit wartet) und zeigt den anderen Geräten des Profils „antwortet gerade“. Dann bereitet chat_turn.prepare Rechte, Sperren, Systemprompt und die angebotenen Werkzeuge vor; _answer übernimmt. Ist das Sprachmodell pausiert (Wartungspause, Notbetrieb), kommt sofort ein fester Satz; im Notbetrieb mit Parakeet vorher die festen Befehle ohne Modell (notbetrieb.antwort: Home Assistant, Uhrzeit, Erinnerungen). Mit „Einfaches sofort beantworten“ bekommen Uhrzeit, Datum, Rechnungen (rechnen.calc), Datumsrechnungen und Einheiten als ganzer kurzer Satz den festen Satz des Panels, ohne Modell und ohne Sofort-Satz davor (sofort.answer, höchstens 80 Zeichen). Ebenso kommt die Rückfrage zum Weg nur als feste Frage des Panels mit ihren Knöpfen, ohne Modell und ohne Werkzeug, und „Woher weißt du das?“ als feste Antwort des Panels aus der gemerkten Quelle der letzten Antwort (quellenangabe.antwort). Gesprochen bekommt „Was gibt’s Neues?“ mit „Natürliches Gespräch“ einen festen kurzen Überblick aus eigenen Zahlen und Uhrzeiten (chat_modell.gespraech_ueberblick, gespraech.teil). Kann keine erkannte Weiche-Gruppe gerade etwas tun, weil der Notaus ihre Werkzeuge sperrt oder ihr Dienst weg ist (chat_turn.sperre), kommt sofort der feste Satz, was gesperrt ist und dass man es später noch einmal versuchen soll, ohne Modell und ohne Sofort-Satz davor; ist das Kontingent voll, kommt auch kein Sofort-Satz.
2. <a id="kn-antwort-s2"></a>**Strom öffnen, Sofort-Satz**: Zwei Warteschlangen verbinden alles: eine für die Ereignisse ans Gerät, eine für Sätze an die Sprachausgabe. Ist die Sofortige Rückmeldung frei, spielt sofort ein aufgenommener Satz (ohne GPU); bleibt die Antwort danach still, kommt einmal ein Brücken-Satz, nach dem ersten Satz erst nach 10 s Stille. Höchstens ein Füllsatz, nur vom Spark; etwa jeder dritte nennt die Person beim Namen.
3. <a id="kn-antwort-s3"></a>**Was das Panel selbst erledigt**: Hat die Vorbereitung entschieden, dass das Panel selbst handelt (ein Schaltbefehl, Zustände lesen, „Erst lokal suchen“, ein eindeutiger Lesewunsch), läuft das jetzt. Das Ergebnis geht wie ein Werkzeug-Ergebnis an das Modell, fremder Text eingepackt als Daten; „Erst lokal“ bringt die besten Treffer aller freigegebenen Quellen mit Quelle und Datum, bei beides dazu die Websuche des Panels mit den eigenen Worten, und eine Mail darunter sperrt die Antwort wie eine gelesene Mail. Ein Artikel aus dem eigenen Kiwix und die Seiten der Websuche stehen danach als Quelle unter der Antwort; am Ende zählt das Panel die Herkunft („Aus: 2 Mails, 1 Termin“) und bietet bei intern ohne Web „Auch im Internet suchen“ an (chat_modell.herkunft_und_chip). Mit der Quellenangabe (quellenangabe.py) steht stattdessen unter jeder Wissensantwort jede gelaufene lesende Quelle („Quelle: 2 Mails, Websuche“ oder „nichts nachgeschlagen, nur Modellwissen“), mit Hinweis, wenn sie nicht zur Klasse der Quellen-Weiche passt; am Lautsprecher kurz gesprochen (chat_modell.quellenangabe_zeile). Ein Blick in die eigenen Daten ohne Treffer steht nur da, wenn sonst nichts nachgeschlagen wurde (quellenangabe.genannt); eine Antwort ohne Zeile löscht die gemerkte Quelle der Antwort davor (quellenangabe.vergiss), damit „Woher weißt du das?“ und eine Meldung nie fremde Quellen nennen.
4. <a id="kn-antwort-s4"></a>**Runde vorbereiten**: Angeboten wird die Liste ohne gesperrte, wegen Fehlern gestoppte oder zu oft genutzte Werkzeuge. Verlangt die Frage ein Werkzeug, muss das Modell eines wählen (tool_choice), mit eigener Temperatur. Die fünfte Runde hat keine Liste mehr: das Modell hört, dass es jetzt antworten soll. Geräte ohne Bildschirm (Lautsprecher, Telefon, Uhr, Siri, Android-Assistent, CarPlay) bekommen höchstens 700 Tokens; eine längere Antwort endet am letzten ganzen Satz. Gibt ein Werkzeug den festen Satz des Panels zurück (Sofort-Karte von Finden: ein Treffer klar vorn), endet die Antwort dort: gezeigt wird der ganze Satz, gesprochen seine kurze Form, das Modell wird nicht mehr gefragt. Mit „Lesende Werkzeuge gleichzeitig“ starten die Aufrufe einer Runde zusammen, wenn feste Regeln es erlauben (gleichzeitig.auswahl: nur lesende Werkzeuge, keines doppelt, höchstens eines ins Internet); die Ergebnisse gehen in der Reihenfolge des Modells weiter.
5. <a id="kn-antwort-s5"></a>**Streamen und in Sätze schneiden**: Die Antwort kommt Stück für Stück. Denktext und als Text geschriebene Werkzeugaufrufe werden nie gezeigt oder gesprochen. split_sentences schneidet fertige Sätze ab („z. B.“ und „5. Oktober“ sind kein Satzende); ein langer erster Satz geht schon am Komma los, damit der erste Ton früh kommt. Das erste Stück bittet die Sprachausgabe um einen kleineren ersten Tonblock (chat.first_frames, höchstens 6 Blöcke, nie mehr als „Start der Sprachausgabe“). Mit „Gespräche nach Thema“ sagt das Panel der Seite vor dem ersten Wort, ob die Frage ein neues Gespräch beginnt (gespraechsthema.entscheide: Pause oder andere Gruppe der Weiche, keine Rückfrage).
6. <a id="kn-antwort-s6"></a>**Zahl ohne Beleg?**: Bei Datenfragen vergleicht answercheck jede Uhrzeit, jedes Datum, jeden Spielstand und Betrag im Satz mit allem, was das Modell bekommen hat. Nach einem Kalender-Abruf zählen nur Angaben aus dieser Antwort, nicht aus früheren; ein zitierter Termin-Titel muss im Ergebnis stehen. Mit „Antwort-Prüfung erweitern“ auch Temperaturen, km und Prozent (gerundet zählt, answercheck.MORE_SLACK) und jeder zitierte Name in jeder Datenantwort. Mit „Rechnen mit festem Werkzeug“ rechnet rechnen.fix vorher jede Rechnung im Satz nach, auch mit Zahlwörtern („17 mal 23 ist 381“, „sechs mal sechs ist 35“) und setzt das Ergebnis des Panels ein; seine Ergebnisse zählen hier als belegt (answercheck.calc_facts). Solange das an ist, kommt jeder Satz erst fertig.
7. <a id="kn-antwort-s7"></a>**Tat ohne Werkzeug?**: Behauptet ein Satz eine Tat („ist jetzt an“, „habe eingetragen“), muss in dieser Antwort ein Werkzeug dieser Art geklappt haben (taten.check). Ein Satz, der einen Werkzeugaufruf oder eine Tat nur ankündigt („Ich rufe das Timer-Werkzeug auf …“), wird nie gesagt; kommt danach kein Werkzeug, sagt das Panel am Ende seinen festen Satz (taten.announces). Klappt ein Werkzeug der behaupteten Art später in derselben Antwort („Ich mache das Lied.“ vor musik_machen), fällt der Satz still weg. Gilt, wenn ein änderndes Werkzeug oder gar keines angeboten war. Eine Zusage, sich später von selbst zu melden („werde ich dich warnen“, „ich sage dir Bescheid, sobald …“), gilt nur mit einer Erinnerung oder einer Beobachtung aus dieser Antwort (taten.COVERS); Merken allein reicht nicht.
8. <a id="kn-antwort-s8"></a>**Zeigen und sprechen**: Ein geprüfter Satz geht als Text ans Gerät und in die Warteschlange der Sprachausgabe; Codeblöcke werden nur gezeigt. Ein schon gesagter Satz aus einer früheren Runde wird ausgelassen. Die Sprachausgabe fasst nach dem ersten Satz alles Wartende zu einem Stück zusammen, damit die Stimme ruhig bleibt. Hat der Hörer noch mehr als 3 s Ton, geht ein solches Stück als Folgesatz (X-Spark-Folgesatz) und lässt erste Sätze anderer Antworten vor.
9. <a id="kn-antwort-s9"></a>**Datenfrage ohne Nachsehen?**: Braucht die Frage ein Werkzeug und das Modell antwortet ohne eines, wird die ganze Runde nie gesagt. Das Modell wird einmal neu gefragt, mit dem Hinweis, zuerst das Werkzeug zu nutzen.
10. <a id="kn-antwort-s10"></a>**Werkzeug gewünscht?**: Hat das Modell keinen Werkzeugaufruf geschrieben oder ist die Länge erreicht, ist die Antwort fertig. Bei erreichter Länge wird bis zum letzten Satzende gesprochen, der Rest fällt weg.
11. <a id="kn-antwort-s11"></a>**Werkzeuge ausführen**: Halbe Worte vor dem Aufruf werden zurückgenommen, ein fertiger Satz bleibt. Jeder Aufruf geht über chat_tools.run; das Ergebnis kommt als Werkzeug-Nachricht zurück. Scheitert ein Werkzeug zweimal gleich, wird es für diese Antwort gestoppt. Hatte keine Regel die Frage erkannt, zählt die Weiche die Gruppe des ersten Werkzeugs und das feste Hinweiswort (weiche.learn), nie ein Wort der Frage. Lesende Werkzeuge (Kalender, Wetter, Pakete) nehmen ihre Daten aus dem Speicher ihres Dienstes, solange sie frisch genug sind (Vorrat je Profil, vorrat.take); ein älterer Stand wartet höchstens 2.0 s auf den Server und kommt sonst mit Stand und Tag („Stand gestern 18:00“, frisch.stand), „schau nochmal nach“ fragt immer den Server. Jede Antwort hält fest, wie lange die Werkzeuge warteten und woher jeder Dienst kam (latency, Zustand → Prüfen).
12. <a id="kn-antwort-s12"></a>**Ehrliche Schlusssätze**: Fiel ein Satz wegen einer Zahl weg, sagt das Panel „Genauere Angaben dazu habe ich nicht.“; fiel eine Tat weg, einen festen Satz aus taten.sentence. Kam ein Dienst nur mit einem älteren Stand, fand eine Suche nach Heutigem nichts von heute oder stammt ein Archiv-Artikel aus einem Kiwix-Buch, das älter als ein Jahr ist, und die Antwort sagt das nicht selbst, hängt das Panel „Nicht ganz aktuell: Wetter: Stand gestern 23:10 Uhr.“ an (frisch.nachsatz, Regel „Stand nennen“ der Antwort-Prüfung); Mails, Wetter und Pakete nur, wenn die Antwort von ihnen spricht (frisch.DIENST_WORT), der Kalender immer. Alle Sätze kommen vom Panel, nie vom Modell. Antwortet das Sprachmodell nicht, weil es gerade wechselt, neu startet oder gemessen wird, sagt das Panel das mit der erwarteten Zeit (llmstart.satz, auch in der Wartungspause eines Wechsels). Bittet die Person darum, vor Sturm, Regen, Frost oder Hitze gewarnt zu werden (proactive.warn_wish, feste Wörter, nie verneint), sagt das Panel, was wirklich gilt: die Wetterwarnung am Vorabend ist an, jetzt eingeschaltet, oder warum sie nicht kommen kann (proactive.wetter_zusage); eine Zusage des Modells fällt dann weg.
13. <a id="kn-antwort-s13"></a>**Nachfragen des Panels**: Nur wenn nichts Fremdes gelesen wurde: eine gelernte Korrektur zum Merken anbieten oder ein Fakt aus dem Gedächtnis nachfragen (nach festen Regeln). Danach legt das Panel die Antwort aufs reMarkable, wenn gewünscht; bietet die Antwort selbst an, sich dort hinzulegen, wartet sie auf ein „Ja“ (remarkable.propose). Es holt bei einer Rückfrage schon vorab. Ist „Das kannst du auch sagen“ an, hängt das Panel feste Beispielsätze an (saetze.row, am Bildschirm als Zeile vor dem Ende; saetze.spoken, beim Sprechen höchstens ein Satz am Tag). Ist „Natürliches Gespräch“ an, kann davor nach einer gesprochenen Antwort ohne Werkzeug ein fester Hinweis aus eigenen Daten kommen (chat_modell.gespraechshinweis: die Art nach festen Wörtern der eigenen Sätze, gespraech.pick; nur Zahlen und Uhrzeiten ohne Netz, gespraech.satz; ein „Ja“ darauf wird eine feste Frage, gespraech.answer), nach dem Wetter oder dem Kalender ein festes Angebot der passenden anderen Art (gespraech.anschluss), nach einem „Hallo“ der eine wichtigste Punkt (gespraech.gruss); dann kein Beispielsatz. Das Werkzeug-Log des Profils wird geschrieben.
14. <a id="kn-antwort-s14"></a>**Strom endet**: Der Anfrage-Verlauf wird abgeschlossen, Fälle und die Prüfung im Hintergrund laufen erst nach dem Sprechen. Bricht das Gerät ab (Unterbrechen, Stopp), stoppen Modell und Sprachausgabe sofort. Solange die Antwort läuft, steht sie in laufend: Notaus Stufe 3 beendet sie mit dem Ereignis „ende“, das Gerät hört dann auf und öffnet das Mikrofon nicht wieder. Stützt sich die Antwort auf mindestens zwei eigene Dokumente oder Kiwix-Artikel, merkt wissensbuch.keep_offer sie und das Gerät zeigt „Ins Wissensbuch“; nur der Klick des Besitzers legt sie ab. Ist Probleme melden für das Profil frei, merkt meldung.keep_answer Frage, Antwort, Quelle und Weg nur im Speicher (24 Stunden) und das Gerät zeigt „Melden“; „Mach ein Issue draus“ danach legt den Bericht zu genau dieser Antwort an.

**Beispiele:** Plaudern ohne Werkzeug: Gesprochen ab dem ersten Satz, keine Prüfung greift. · Termine von morgen: Das Modell ruft den Kalender, die nächste Runde antwortet aus dem Ergebnis. · Erfundene Uhrzeit: Der Satz mit der Uhrzeit wird nie gesagt, dafür ein ehrlicher Satz. · „Licht ist an“, Schalten scheiterte: Statt der Behauptung: „Das hat nicht geklappt: …“.

#### Zahlen (aus dem Code)

- **4** Werkzeugaufrufe pro Runde, mehr laufen nicht ([Schritt 11](#kn-antwort-s11))
- **3** Gedächtnis-Notizen pro Antwort ([Schritt 11](#kn-antwort-s11))
- **2.0 s** wartet ein Werkzeug höchstens auf den Server, wenn ein älterer Stand da ist ([Schritt 11](#kn-antwort-s11))
- **2** gleiche Fehler, bis ein Werkzeug stoppt (oder 3 beliebige) ([Schritt 11](#kn-antwort-s11))
- **50** Zeichen, ab denen der erste Satz am Komma losgeht ([Schritt 5](#kn-antwort-s5))
- **6** Tonblöcke von 80 ms höchstens im ersten Block der Antwort ([Schritt 5](#kn-antwort-s5))

#### Einstellen

- Einstellungen → Sprachmodell: Antwort-Prüfung, Taten prüfen und Fehlerschleife stoppen (alle drei Standard an).
- Einstellungen → Sprachmodell: Länge einer Antwort, Temperatur, Vorher nachdenken; unter Erweitert die Websuchen pro Antwort.

#### Was du siehst

- Zustand → Logs → Anfragen: jede Runde, jedes Werkzeug, „Antwort-Prüfung“ und „Taten-Prüfung“ mit Zahlen, nie mit Text.
- Zustand → Logs → Erweitert → Gespräch: wo die Zeit einer Antwort blieb, bis zum ersten Ton.
- Zustand → Verbessern: wie oft die eingebauten Regeln heute eingegriffen haben.
- Unter der Antwort (Funktionen → Ablauf und Freigabe zeigen): jedes Werkzeug mit ✓/⚠ und Zeit, ein wartender Vorschlag als Karte mit Ja und Nein, sonst eine Rückfrage am Ende mit ihren Antworten als Knöpfen (ablauf.asks); nur Namen und Zahlen, nie Ergebnisse.

#### Im Code

- `app/panel/chat.py` `chat`: Rate-Limit, Sprache zuerst, „antwortet gerade“ ([Schritt 1](#kn-antwort-s1))
- `app/panel/chat.py` `_answer`: führt Modellseite, Sprachausgabe und Ereignisse zu einem Strom zusammen ([Schritt 4](#kn-antwort-s4), [Schritt 5](#kn-antwort-s5), [Schritt 11](#kn-antwort-s11))
- `app/panel/laufend.py` `add`: die laufende Antwort für Notaus Stufe 3 ([Schritt 14](#kn-antwort-s14))
- `app/panel/chat_turn.py` `sperre`: gesperrte Gruppe: fester Satz statt „Ich schau nach“ ([Schritt 1](#kn-antwort-s1))
- `app/panel/chat_ton.py` `speech_out`: Sätze an die Sprachausgabe, Ton als Strom ([Schritt 8](#kn-antwort-s8))
- `app/panel/chat_modell.py` `model_turn`: Runden mit dem Modell, Werkzeuge, Prüfungen ([Schritt 4](#kn-antwort-s4), [Schritt 11](#kn-antwort-s11))
- `app/panel/chat_modell.py` `herkunft_und_chip`: Herkunftszeile und „Auch im Internet suchen“ unter der Antwort ([Schritt 3](#kn-antwort-s3))
- `app/panel/chat_modell.py` `quellenangabe_zeile`: Quellenangabe unter der Antwort, am Lautsprecher kurz gesprochen ([Schritt 3](#kn-antwort-s3))
- `app/panel/quellenangabe.py` `genannt`: Nullfund nur, wenn sonst nichts nachgeschlagen wurde ([Schritt 3](#kn-antwort-s3))
- `app/panel/quellenangabe.py` `vergiss`: Antwort ohne Zeile: alte Quelle weg ([Schritt 3](#kn-antwort-s3))
- `app/panel/chat.py` `split_sentences`: schneidet fertige Sätze ab ([Schritt 5](#kn-antwort-s5))
- `app/panel/chat.py` `said_key`: erkennt einen schon gesagten Satz ([Schritt 8](#kn-antwort-s8))
- `app/panel/chat.py` `no_code`: Codeblöcke nur zeigen, nie sprechen ([Schritt 8](#kn-antwort-s8))
- `app/panel/chat.py` `loop_count`: zählt Fehlschläge für Fehlerschleife stoppen ([Schritt 11](#kn-antwort-s11))
- `app/panel/answercheck.py` `known`: alle Angaben, die das Modell bekommen hat ([Schritt 6](#kn-antwort-s6))
- `app/panel/answercheck.py` `unsupported`: Angaben im Satz ohne Beleg ([Schritt 6](#kn-antwort-s6))
- `app/panel/answercheck.py` `fresh`: nach dem Kalender nur Angaben dieser Antwort ([Schritt 6](#kn-antwort-s6))
- `app/panel/rechnen.py` `fix`: Rechnungen im Satz nachrechnen und berichtigen ([Schritt 6](#kn-antwort-s6))
- `app/panel/taten.py` `check`: Tat behauptet, aber kein Werkzeug hat es geschafft ([Schritt 7](#kn-antwort-s7))
- `app/panel/taten.py` `announces`: Werkzeugaufruf oder Tat nur angekündigt ([Schritt 7](#kn-antwort-s7), [Schritt 12](#kn-antwort-s12))
- `app/panel/taten.py` `sentence`: der feste ehrliche Satz ([Schritt 12](#kn-antwort-s12))
- `app/panel/taten.py` `COVERS`: Zusage, sich zu melden: nur mit Erinnerung oder Beobachtung ([Schritt 7](#kn-antwort-s7))
- `app/panel/proactive.py` `warn_wish`: Wunsch nach Wetterwarnung, feste Wörter ([Schritt 12](#kn-antwort-s12))
- `app/panel/proactive.py` `wetter_zusage`: der feste Satz, was für die Wetterwarnung gilt ([Schritt 12](#kn-antwort-s12))
- `app/panel/frisch.py` `nachsatz`: Stand-Hinweis, wenn etwas nicht aktuell war ([Schritt 12](#kn-antwort-s12))

Selbsttests: `test_panel`, `test_taten`, `test_handlungsregel`, `test_fast_start`, `test_morgen_termine`, `test_tagesaktuell`

### Werkzeuge

Wenn das Modell ein Werkzeug aufruft, führt chat_tools.run es aus, aber nur, wenn es in dieser Runde angeboten war und keine Sperre greift. Das Ergebnis geht als Daten an das Modell zurück, nie als Befehl.

**Warum:** Ein Server-Parser reicht jeden Werkzeugnamen durch, den das Modell schreibt, auch erfundene oder gesperrte. Und eine Webseite oder Mail könnte das Modell bitten, das Licht zu schalten oder Daten wegzuschicken. Darum prüft das Panel bei jedem Aufruf neu, statt dem Modell zu glauben.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Modell ruft ein Werkzeug"])
  s2{{"2. In dieser Runde angeboten?"}}
  s3{{"3. Notaus hält es an?"}}
  s4{{"4. Fremder Text gelesen?"}}
  s5{{"5. Dienst gerade weg?"}}
  s6["6. Lesen markieren"]
  s7["7. Werkzeug ausführen"]
  s8["8. Fehler als Satz"]
  s9["9. Ergebnis als Daten einpacken"]
  s10["10. Gerät markiert die Antwort"]
  s11["11. Festhalten"]
  s12{{"12. Zweimal gescheitert?"}}
  s13(["13. Ergebnis zurück ans Modell"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|nein| s4
  s4 -->|nein| s5
  s5 -->|nein| s6
  s6 --> s7
  s7 --> s8
  s8 --> s9
  s9 --> s10
  s10 --> s11
  s11 --> s12
  s12 -->|nein| s13
  s2x(["Nicht ausgeführt"])
  s2 -->|nein| s2x
  s3x(["Gesperrt (Notaus)"])
  s3 -->|ja| s3x
  s4x(["Gesperrt (fremder Text)"])
  s4 -->|ja| s4x
  s5x(["Fester Satz: nicht erreichbar"])
  s5 -->|ja| s5x
  s12x(["Für diese Antwort gestoppt"])
  s12 -->|ja| s12x
```

1. <a id="kn-werkzeuge-s1"></a>**Modell ruft ein Werkzeug**: Höchstens 4 Aufrufe pro Runde laufen, und ein wegen Fehlern gestopptes Werkzeug läuft nicht mehr. Gedächtnis-Notizen sind auf 3 pro Antwort begrenzt; ist das Gedächtnis voll (nur Gesagtes oder Bestätigtes, profiles._cap), antwortet memory_save „Not done“ mit dem Weg zum Aufräumen. Was memory_save behält, steht als „Gemerkt: …“ mit „Rückgängig“ unter der Antwort (Gemerkt-Hinweis). Mit „Lesende Werkzeuge gleichzeitig“ starten nur lesende Aufrufe einer Runde zusammen (gleichzeitig.auswahl); jeder geht trotzdem einzeln durch alle Prüfungen hier, in der Reihenfolge des Modells. Kam noch kein Satz, sagt der Spark währenddessen einen wechselnden Satz der Gruppe des Werkzeugs (ack.filler).
2. <a id="kn-werkzeuge-s2"></a>**In dieser Runde angeboten?**: Nur Werkzeuge aus der Liste dieser Runde laufen. Die Liste ist schon um Sperren gekürzt; alles andere bekommt „nicht verfügbar, nicht noch einmal aufrufen“ oder, nach einer Mail, den Grund der Mail-Sperre.
3. <a id="kn-werkzeuge-s3"></a>**Notaus hält es an?**: Der Notaus wird bei jedem Aufruf gelesen, also greift er auch mitten in einer Antwort. Ab Stufe 1 sind die Werkzeuge gesperrt, die selbst ins Internet gehen; ab Stufe 2 oder mit dem eigenen Notaus des Profils jedes Werkzeug, das etwas ändert.
4. <a id="kn-werkzeuge-s4"></a>**Fremder Text gelesen?**: Hat diese Antwort schon Text von draußen gelesen, darf nichts mehr das Zuhause, das Gedächtnis, Termine oder Erinnerungen ändern. Nach einer Mail ist auch alles zu, was ins Internet fragt (Websuche, Wikipedia, Wetter), nach eigenen Dokumenten die Websuche ebenfalls (außer bei „Erst lokal suchen“, dann nur mit den eigenen Worten der Frage; hat das Panel sie vorab schon gesucht, kommt dieses Ergebnis). Eine Mail unter den Treffern von „Erst lokal“ sperrt wie eine gelesene Mail. Nach jedem anderen Text von außen geht ein Werkzeug ins Internet nur noch mit Wörtern aus der eigenen Nachricht oder aus dem, was eine Suche dieser Antwort brachte (ausleiten.py). Ein Lied, das die Person selbst wünscht, bleibt nach Text von außen offen (own), nach Mail nicht.
5. <a id="kn-werkzeuge-s5"></a>**Dienst gerade weg?**: Sieht der Dienst-Wächter den Dienst dieses Werkzeugs gerade ausgefallen (und der Schalter dafür ist an), kommt sofort ein fester Satz mit der Uhrzeit des Ausfalls statt eines Versuchs. Die Websuche fragt erst unten und kann dann aufs eigene Archiv ausweichen.
6. <a id="kn-werkzeuge-s6"></a>**Lesen markieren**: Werkzeuge, die fremden Text bringen (Websuche, Dokumente, Kalender, frühere Gespräche, Kamera), setzen die Marke schon vor dem Lauf. Ab dann sind die Sperren aus Schritt 4 für den Rest der Antwort aktiv. document_search bringt mit dem Wissensbuch zuerst die passende Seite, dann die Stellen; beides ist fremder Text. Eine Stelle ohne die gefragten Wörter fällt weg (wissen.nur_passende, ebenso über MCP), Zeilen aus Zeichensalat (textnorm.salat) nimmt wissen.search heraus, und die Bedeutungssuche läuft nur bei einer Frage mit einem Wort darin; bleibt keine Stelle, kommt der feste Satz chat_tools.NOTHING_FITS statt fremder Stellen. Eine Mappe (aus den eigenen Worten oder der Bindung des Gesprächs, mappen.fuer_werkzeug) begrenzt document_search und fund_suche auf ihre Einträge auf „ganz“.
7. <a id="kn-werkzeuge-s7"></a>**Werkzeug ausführen**: Erweiterungen bekommen Profil, Gerät und Herkunft vom Panel, nie vom Modell. Smart-Home-Änderungen brauchen das Codewort in der letzten Nachricht, wenn eines eingestellt ist. Verbindungen zu Diensten draußen gehen über den Wächter. Home Assistant liest Zustände aus der Kopie der Live-Verbindung (halive.states), solange sie für genau diese Adresse und diesen Schlüssel steht, sonst über HTTP. Den Zeitraum der Websuche bestimmen die eigenen Worte der Frage und die Suchwörter (frisch.zeitraum), nie die Zeitangabe des Panels. Eine Erweiterung kann statt einer Antwort des Modells den festen Satz des Panels übergeben (ctx „fest“, die Sofort-Karte von Finden); das Modell formuliert ihn nie um. memory_forget löscht nur, wenn die eigene letzte Nachricht ums Vergessen bittet und es weder abruft noch verneint (intent.forget_ok); ein verneinter Smart-Home-Befehl erreicht Home Assistant nie. Der Tagesüberblick (daily_briefing) liest Wetter, Geburtstage und Pakete zugleich mit den Themen; ein Gerät, das die Antwort nur hört, wartet je Thema höchstens 4 s, ein spätes fällt mit Hinweis weg.
8. <a id="kn-werkzeuge-s8"></a>**Fehler als Satz**: Ist ein Dienst nicht erreichbar, wird daraus ein kurzer Ergebnis-Text („nicht erreichbar“, „Suche fehlgeschlagen, nicht raten“). Ein angebotenes Werkzeug ohne passende Einrichtung meldet „unbekannt“.
9. <a id="kn-werkzeuge-s9"></a>**Ergebnis als Daten einpacken**: Fremder Text bekommt einen festen Hinweis davor und steht zwischen Markierungen, die er selbst nicht schließen kann; die eigenen Marken des Modells („<|im_start|>“, „<tool_call>“) werden darin entschärft (textnorm.defuse). Zustände aus Home Assistant mit freiem Text (Titel, Listen, ein Zustand aus Wörtern) zählen auch als fremd. Mit „Schnellere Websuche“ steht der lange Hinweis einmal je Antwort, vor jedem weiteren Block ein kurzer mit derselben Regel (chat.OUTSIDE_AGAIN); die Markierungen bleiben immer.
10. <a id="kn-werkzeuge-s10"></a>**Gerät markiert die Antwort**: Das Gerät erfährt, dass die Antwort auf fremdem Text beruht. Solche Antworten gehen später nicht noch einmal ans Modell.
11. <a id="kn-werkzeuge-s11"></a>**Festhalten**: Die Log-Zeile nennt den Namen nur, wenn er angeboten war, sonst „unbekannt“. Was eine Tat war, merkt sich taten für die Handlungs-Prüfung. Menschen sehen die verständlichen Namen aus werkzeuge.py.
12. <a id="kn-werkzeuge-s12"></a>**Zweimal gescheitert?**: Scheitert ein Werkzeug 2 Mal mit denselben Angaben oder 3 Mal überhaupt, wird es für diese Antwort gestoppt und das Modell hört, dass es ehrlich sagen soll, was nicht ging.
13. <a id="kn-werkzeuge-s13"></a>**Ergebnis zurück ans Modell**: Das Modell bekommt das Ergebnis in der nächsten Runde als Daten. Was es daraus sagt, prüft wieder die Antwort (Antwort-Prüfung, Taten prüfen).

**Beispiele:** Termine lesen: Läuft; das Ergebnis geht eingepackt als Daten zurück. · Erfundener Werkzeugname: Nicht ausgeführt: das Werkzeug war nicht angeboten. · Notaus während der Antwort: Gesperrt: der nächste Aufruf liest den Notaus neu. · Websuche und Licht in einer Runde: Gesperrt: nach der Websuche darf nichts mehr schalten.

#### Regeln

Gilt bei: [Schritt 4](#kn-werkzeuge-s4)

| Lage in dieser Antwort | Gesperrt |
|---|---|
| fremder Text gelesen | 13 ändernde Werkzeuge und die der Erweiterungen |
| Mail gelesen | dazu Websuche und neue Termine |
| eigene Dokumente gelesen | Websuche (bei Erst lokal nur eigene Worte) |
| Notaus Stufe 1 | 7 Werkzeuge, die selbst ins Internet gehen |
| Notaus Stufe 2 oder eigener Notaus | jedes Werkzeug, das etwas ändert |

#### Zahlen (aus dem Code)

- **4** Aufrufe pro Runde ([Schritt 1](#kn-werkzeuge-s1))
- **3** Gedächtnis-Notizen pro Antwort ([Schritt 1](#kn-werkzeuge-s1))
- **13** Werkzeuge gesperrt nach fremdem Text ([Schritt 4](#kn-werkzeuge-s4))
- **7** Werkzeuge ohne Internet bei Notaus ([Schritt 3](#kn-werkzeuge-s3))
- **98** Werkzeuge mit verständlichem Namen ([Schritt 11](#kn-werkzeuge-s11))

#### Einstellen

- Einstellungen → Sprachmodell: Fehlerschleife stoppen (Standard an) und unter Erweitert die Websuchen pro Antwort.
- Funktionen → Weiche: welche Werkzeuge das Modell für eine Frage überhaupt sieht.

#### Was du siehst

- Zustand → Logs → Anfragen: jeder Aufruf mit verständlichem Namen, ok oder nicht, Länge und ob gesperrt.
- Zustand → Live: welches Werkzeug gerade läuft und was der Dienst zurückgab (nur die Art).
- Unter der Antwort (Ablauf und Freigabe zeigen): jedes angebotene Werkzeug mit verständlichem Namen, ✓/⚠ und Zeit (ablauf.step), nie seine Angaben oder sein Ergebnis.

#### Im Code

- `app/panel/chat_tools.py` `run`: die Prüfungen und alle eingebauten Werkzeuge ([Schritt 2](#kn-werkzeuge-s2), [Schritt 7](#kn-werkzeuge-s7))
- `app/panel/intent.py` `forget_ok`: memory_forget nur auf das eigene Wort zum Vergessen ([Schritt 7](#kn-werkzeuge-s7))
- `app/panel/chat_modell.py` `model_turn`: ruft run_tool, packt Ergebnisse ein, stoppt Schleifen ([Schritt 1](#kn-werkzeuge-s1))
- `app/panel/chat.py` `wrap_outside`: fremder Text als Datenblock ([Schritt 9](#kn-werkzeuge-s9))
- `app/panel/chat.py` `LOCKED_OUTSIDE`: gesperrt nach fremdem Text ([Schritt 4](#kn-werkzeuge-s4))
- `app/panel/chat.py` `LOCKED_AFTER_MAIL`: gesperrt nach einer Mail ([Schritt 4](#kn-werkzeuge-s4))
- `app/panel/chat.py` `READS_OUTSIDE`: Werkzeuge, die fremden Text bringen ([Schritt 4](#kn-werkzeuge-s4), [Schritt 6](#kn-werkzeuge-s6))
- `app/panel/notaus.py` `locked_tools`: was der Notaus je Stufe sperrt ([Schritt 3](#kn-werkzeuge-s3))
- `app/panel/dienstwacht.py` `tool_down`: fester Satz, wenn ein Dienst weg ist ([Schritt 5](#kn-werkzeuge-s5))
- `app/panel/chat.py` `tool_info`: Zahlen für Logs → Anfragen ([Schritt 11](#kn-werkzeuge-s11))
- `app/panel/werkzeuge.py` `label`: verständlicher Name eines Werkzeugs ([Schritt 11](#kn-werkzeuge-s11))

Selbsttests: `test_fast_start`, `test_dienstwacht`, `test_taten`, `test_notaus`, `test_werkzeuge`, `test_werkzeug_abdeckung`

### Wissen

Wissen ist alles, was der Spark selbst weiß, ohne ins Internet zu gehen: die hochgeladenen Dokumente jedes Profils (eine SQLite-Datei wissen.db pro Profil), das Gedächtnis, frühere Gespräche, das eigene Kiwix-Archiv und erstellte Dokumente. Die Seite zeigt den Weg, auf dem eine Frage passende Stellen in den Dokumenten findet. Gelesen wird ein Dokument in der Leseansicht (lesen.js): documents.text_of gibt die Stücke ohne ihre Überlappung, mit Nummer, Überschriften und Inhaltsverzeichnis, und jeder Treffer nennt sein Stück, so öffnet sie genau an der Fundstelle. Finden (fund.py, eigene Datei fund.db pro Profil) legt darüber einen Index aus Titeln, Feldern und Schlagworten nach festen Regeln und nutzt für den Text dieselbe Suche; Mails und Anhänge (fundmail.py) liest es in ruhigen Minuten in Scheiben ein und hält sie nur versiegelt (AES-GCM) mit ihren Wörtern als HMAC-Marken; Termine und Kontakte (fundquellen.py) ebenso, Gespräche nur mit Datum und Kanal (ihre Wörter sucht recall.liste), Listen, Erinnerungen, Bilder und Lieder wie ihre Quelle. Zeiträume („letzte Woche“, „2023“) rechnet frisch.spanne nach festen Regeln, „vom OP“ sucht den letzten vergangenen Termin im eigenen Kalender (fund.bezug_aus): 14 Tage davor bis 60 danach steht weiter oben, nie eine harte Grenze. Mit „Schlagworte vom Modell“ schlägt das Sprachmodell in ruhigen Minuten Schlagworte vor; fund.pruefe behält nur Kategorien der festen Liste und Namen, die wörtlich im Eintrag stehen, verknüpft Personen, Firmen und Orte mit den Punkten der Wissenskarte (nur lesend) und lässt weg, was die Person entfernt hat. Ein klarer Treffer kommt als fester Satz des Panels (fund.sofort_satz), nie mit Worten des Modells. Die Größe des Index (fund.groesse: fund.db und wissen.db samt -wal und -shm, nach Quellen geschätzt, nur Zahlen, 60 s gehalten) zeigen Finden → Einstellungen, der Admin beim Profil und Live. Mappen (mappen.py, Tabellen in wissen.db) bündeln eigene Dokumente, Wissensbuch-Seiten und Notizen; ein Gespräch, das die Person auf eine Mappe beschränkt, bekommt deren Einträge nach festen Stufen (mappen.plan: aus nie, kurz nur der Steckbrief, ganz der Text bis zum Budget, der Rest nur über die Suche) als Daten, und die Antwort ist danach gesperrt wie nach jedem Text von außen. Eine Mappe begrenzt auch die Suche: document_search und fund_suche nehmen sie nur aus den eigenen Worten der Nachricht oder aus der Bindung des Gesprächs (mappen.fuer_werkzeug) und suchen dann nur in ihren Einträgen auf „ganz“; die Seite Finden filtert mit allen Einträgen der Mappe (mappen.fuer_seite). Gefiltert wird über die Zuordnung mp_eintrag, nie über Schlagworte; mit einer Mappe fallen Mails, Termine und Kontakte weg, eine fremde oder unbekannte Mappe findet nichts.

**Warum:** Das Sprachmodell kennt die eigenen Unterlagen nicht. Es bekommt nur die wenigen Stellen, die das Panel mit festen Regeln und zwei kleinen Modellen auf dem Prozessor heraussucht, jeweils mit Herkunft. Was in einem Dokument steht, ist Text von außen: Daten, nie ein Befehl.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Modell ruft document_search"])
  s2{{"2. Tags oder Art erlaubt?"}}
  s3["3. Bedeutungsvektor der Frage"]
  s4{{"4. Eingegrenzt?"}}
  s5["5. Volltext: Wörter und Kontextzeile"]
  s6["6. Bedeutung dazumischen"]
  s7{{"7. Neueste zuerst?"}}
  s8["8. Geteilte Dokumente der anderen"]
  s9{{"9. Treffer nachsortieren an?"}}
  s10["10. Cross-Encoder ordnet"]
  s11{{"11. „Was habe ich zuletzt notiert?“"}}
  s12{{"12. Keine Stelle gefunden?"}}
  s13(["13. Stellen mit Herkunft ans Modell"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 -->|nein| s5
  s5 --> s6
  s6 --> s7
  s7 -->|nein| s8
  s8 --> s9
  s9 -->|ja| s10
  s10 --> s11
  s11 -->|nein| s12
  s12 -->|nein| s13
  s2x(["Tags und Art verworfen"])
  s2 -->|nein| s2x
  s3x(["nur Volltext"])
  s3 -->|kein Vektor| s3x
  s4x(["nur diese Dokumente"])
  s4 -->|ja| s4x
  s7x(["kleiner Vorsprung für Neues"])
  s7 -->|ja| s7x
  s9 -.->|nein| s11
  s10x(["Reihenfolge der Mischung"])
  s10 -->|schläft, belegt, langsam| s10x
  s11x(["neueste Seiten zuerst"])
  s11 -->|ja| s11x
  s12x(["Nichts gefunden, nicht raten"])
  s12 -->|ja| s12x
```

1. <a id="kn-wissen-s1"></a>**Modell ruft document_search**: Das Werkzeug wird nur angeboten, wenn das Profil eigene oder geteilte Dokumente hat, die Funktion für das Profil frei ist und die Stimme erkannt ist. Gäste und fremde Stimmen am geteilten Lautsprecher bekommen es nie. Das Profil kommt aus der Anmeldung, nie vom Modell. Die Suchfrage ist reiner Text und wird nie ausgewertet (Template-Zeichen bleiben Zeichen); die Bedeutungssuche läuft nur bei einer Frage mit einem Wort darin, Zeilen aus Zeichensalat (textnorm.salat) fallen aus jedem Treffer, und Chat wie MCP behalten nur Stellen mit den gefragten Wörtern (wissen.nur_passende).
2. <a id="kn-wissen-s2"></a>**Tags oder Art erlaubt?**: Das Modell darf die Suche auf Tags oder eine Dokumentart eingrenzen (höchstens fünf Tags). Ist „Steckbrief und Tags“ für das Profil aus, werden diese Angaben verworfen und alle Dokumente durchsucht.
3. <a id="kn-wissen-s3"></a>**Bedeutungsvektor der Frage**: Mit Bedeutungssuche rechnet ein kleines Vektormodell (eigener Prozess, nur Prozessor) den Vektor der Frage. Es startet nur bei mindestens 8.5 GiB freiem Speicher (auf einem Panel-Rechner 1.5 GiB) und endet nach 10 Minuten ohne Arbeit. Kommt kein Vektor, sucht der Spark nur im Volltext, ohne Fehler.
4. <a id="kn-wissen-s4"></a>**Eingegrenzt?**: Mit Tags oder Art sucht match_docs zuerst die Dokumente, die alle Tags und die Art tragen. Nur deren Stellen kommen weiter in Frage; passt keines, gibt es keine Treffer.
5. <a id="kn-wissen-s5"></a>**Volltext: Wörter und Kontextzeile**: Die Frage wird in Suchwörter zerlegt (Füllwörter weg, Endungen grob gekürzt). Gesucht wird in den Wörtern jeder Stelle und in ihrer Kontextzeile (Titel, Art, Überschriften), die nur mit 0.4 zählt. Die besten 30 bekommen einen Rang.
6. <a id="kn-wissen-s6"></a>**Bedeutung dazumischen**: Hat die Frage einen Vektor, werden die Vektoren aller Stellen verglichen. Unter 0,75 Ähnlichkeit gilt nichts als verwandt; die besten 30 darüber bekommen ebenfalls einen Rang. Beide Ränge werden addiert, so steigt eine Stelle, die in beiden Listen weit oben steht. Die Vektoren liegen als float16 im Speicher (halb so viel wie float32); gerechnet wird blockweise je 4096 Stellen in float32, die Rangfolge bleibt gleich. Neu gelesen werden sie nur, wenn sich Stellen oder genutzte Dokumente ändern; solange noch Vektoren fehlen, höchstens alle 30 Sekunden. Mit „Karte hilft der Suche“ kommt eine dritte Liste aus der Wissenskarte dazu (wissenskarte.liste): nennen die Suchwörter einen Punkt (Person, Firma, Ort …), zählen seine Stellen und die seiner Nachbarn, höchstens 50, mit dem Gewicht 0.5; eine Stelle nur aus der Karte steht so hinter jeder, die Wörter oder Bedeutung fanden. Nur für die eigenen Dokumente.
7. <a id="kn-wissen-s7"></a>**Neueste zuerst?**: Mit „Neueste zuerst“ bekommt eine kürzlich geänderte Stelle einen kleinen Vorsprung, etwa zwei Plätze, der mit dem Alter kleiner wird. Die Passung bleibt wichtiger; jeder Treffer trägt dann sein Datum.
8. <a id="kn-wissen-s8"></a>**Geteilte Dokumente der anderen**: Mit „Gemeinsame Dokumente“ läuft dieselbe Suche in den Dateien der anderen Profile, aber nur über Dokumente, die dort „Für alle“ sind oder mit „Teilen mit Profilen“ einzeln mit diesem Profil geteilt (documents.Offer). Ist der Haushaltsordner für das Profil frei, läuft sie auch im Bestand des Haushalts (users/haushalt/). Die Treffer tragen den Namen des Besitzers oder „Haushalt“; alles wird nach Rang sortiert.
9. <a id="kn-wissen-s9"></a>**Treffer nachsortieren an?**: Ohne Nachsortieren gehen die ersten fünf der Mischung weiter. Mit Nachsortieren reicht die Mischung ihre besten 30 weiter.
10. <a id="kn-wissen-s10"></a>**Cross-Encoder ordnet**: Ein kleines Modell auf dem Prozessor liest Frage und Stelle zusammen und gibt jeder eine Zahl. Stellen unter -4.0 beantworten die Frage nicht und fallen weg, die besten fünf bleiben. Schläft das Modell, ist es belegt, zu langsam oder kaputt, bleibt die Reihenfolge der Mischung; die Antwort wartet nie länger als eingestellt.
11. <a id="kn-wissen-s11"></a>**„Was habe ich zuletzt notiert?“**: Fragt die Person mit eigenen Worten nach dem, was sie zuletzt, heute oder diese Woche notiert hat, kommen die zuletzt geänderten Seiten zuerst. Ist in der Zeit nichts geändert, sagt das Werkzeug das, statt zu raten.
12. <a id="kn-wissen-s12"></a>**Keine Stelle gefunden?**: Eine Stelle geht nur weiter, wenn sie mindestens 0.6 der Suchwörter enthält (Füllwörter wie „Informationen“ oder „Archiv“ zählen nicht); eine Händlerliste mit nur „Dresden“ ist keine Antwort zur Frauenkirche. Fällt so alles weg, sagt ein fester Satz: nichts Passendes, sag das und such im Archiv oder im Web, wenn angeboten. Findet die Suche nichts, waren aber Tags oder Art genannt, bekommt das Modell die Steckbrief-Zeilen der passenden Dokumente. Sonst heißt es: nichts gefunden, sag das, rate nicht.
13. <a id="kn-wissen-s13"></a>**Stellen mit Herkunft ans Modell**: Jede Stelle geht mit Dokument, Seite und Abschnitt ans Modell. Ab jetzt gilt die Antwort als eine, die Text von außen gelesen hat: Schalten, Merken und Erinnerungen sind in ihr gesperrt. Das Gerät zeigt die Quellen.

**Beispiele:** Frage nach einer Vertragsklausel: Gefunden: die Klausel und zwei Nachbarstellen, nachsortiert, mit Seite. · Vektormodell schläft noch: Gefunden über den Volltext allein; die Antwort hat nicht gewartet. · Rechnungen mit Tag, Wörter passen nicht: Keine Stelle, aber die Liste der Dokumente mit dem Tag.

#### Regeln

Gilt bei: [Schritt 1](#kn-wissen-s1), [Schritt 8](#kn-wissen-s8)

| Quelle | Wie sie gefunden wird | Wer |
|---|---|---|
| Eigene Dokumente | document_search: Volltext, Bedeutung, Nachsortieren | eigenes Profil |
| Geteilte Dokumente | dieselbe Suche, nur „Für alle“ oder einzeln geteilt | andere Profile, nie Gäste |
| Gedächtnis | wird nicht gesucht: steht in drei Blöcken im Systemprompt | eigenes Profil |
| Frühere Gespräche | history_search über Wörter | eigenes Profil |
| Kiwix | archive_search und wikipedia über das eigene Kiwix im Heimnetz | alle Profile, nie Gäste |
| Erst lokal suchen | Volltext ohne Warten auf Modelle, vor der ersten Runde | wie die Werkzeuge der Anfrage |
| Wissensbuch | document_search: passende Seiten vor den Stellen | eigenes Profil, nur eigene Dokumente |
| Wissenskarte | dritte Trefferliste: Punkte, die die Frage nennt, und ihre Nachbarn | eigenes Profil, nur eigene Dokumente in der Suche |
| Mappen | vom Panel vor der ersten Runde nach Stufen: kurz, ganz bis zum Budget, sonst Suche | eigenes Profil, nur eigene Einträge |

#### Wissensbuch

- In ruhigen Minuten bekommt das Sprachmodell ein eigenes Dokument in nummerierten Stellen und höchstens 5 bestehende Seiten, die das Panel nach gemeinsamen Wörtern mit Titel, Absender und Tags auswählt. Das Modell schlägt Sätze als JSON vor, jeden mit der Nummer seiner Stelle.
- Das Panel behält einen Satz nur, wenn seine Stelle existiert, jede Zahl und jedes Datum darin in der Stelle steht, er höchstens 400 Zeichen hat und weder Link noch Befehl enthält. Sagt er dasselbe wie ein Satz der Seite mit anderer Zahl, bleiben beide als Widerspruch stehen. Ein Dokument ändert höchstens 5 Seiten.
- Bei einer Frage legt document_search die passendsten Seiten vor die Stellen, jeder Satz mit Quelle. Die Seiten sind Text von außen wie die Dokumente.
- Die passenden Seiten findet ein eigener Suchindex (SQLite FTS5, Tabelle wb_fts: Titel und Sätze jeder Seite als Suchwörter). Feste SQL-Trigger merken sich jede Seite, deren Titel oder Sätze sich ändern, und vor jedem Speichern schreibt das Panel ihre Zeile neu (wissensbuch._fts_sync); ein Buch von vorher bekommt den Index einmal. Gezählt wird wie bisher: gemeinsame Wörter, der Titel dreifach. Fehlt FTS5, zählt das Panel die Wörter aller Seiten wie früher. Andere Teile des Panels lesen über wissensbuch.liste nur Seiten-Ids mit Rang (höchstens 50, nur das eigene Profil, nur wenn das Wissensbuch für es frei ist).
- Nachts (im Fenster der Suchprüfung, einmal je Profil) prüft das Panel mit festen Regeln: ein neu gelesenes Dokument wird neu eingearbeitet, Sätze verschwundener Dokumente gehen, gedaechtnis.check markiert vorbeigegangene Daten und alte Zeitwörter als „veraltet?“. Danach beantwortet das Modell für bis zu 50 Sätze nur „steht das so in der Stelle?“; ein Nein entfernt den Satz. Gelöschte oder ausgelassene Dokumente nehmen ihre Sätze sofort mit (documents.on_gone).
- Stützt sich eine Antwort auf mindestens 2 Quellen (Dokumente oder Kiwix-Artikel), merkt sich das Panel sie eine Stunde im Speicher; erst der Klick „Ins Wissensbuch“ legt sie als Seite „Antwort“ ab. Jeder Satz braucht eine Stelle aus diesen Quellen mit allen seinen Zahlen und genug gemeinsamen Wörtern. Export als Obsidian-Ordner (ZIP); nachts eine Kopie in den Ablage-Ordner, wenn das Profil automatisch ablegt und sich das Buch geändert hat.

#### Wissenskarte

- Ist die Wissenskarte an, bekommt das Sprachmodell nach dem Wissensbuch dasselbe Dokument noch einmal mit höchstens 12 Seiten, die das Panel auswählt (die Seiten des Dokuments und Seiten, deren Titel es nennt). Das Modell schlägt Verbindungen als JSON vor, jede mit einer Art aus einer festen Liste und der Nummer ihrer Stelle.
- Das Panel behält eine Verbindung nur, wenn beide Seiten angeboten waren, beide in der Stelle genannt sind, jede Zahl des Zusatzes in der Stelle steht und eine Ursache (führte zu, verursacht, erhöht, senkt) ein Wort des Grundes in der Stelle hat. Höchstens 30 je Dokument; „Stimmt nicht“ bringt dieselbe Verbindung aus demselben Dokument nie wieder.
- Die Karte zeichnen Browser und App mit eigenem Code aus Namen und Arten, nie aus SVG, Mermaid oder DOT des Modells. Das Panel liefert nur den sichtbaren Teil mit höchstens 150 Punkten; der Export als Mermaid- oder Graphviz-Text entsteht aus festem Code mit gereinigten Namen.
- Zuerst einarbeiten: Die Karte nennt bis zu 12 Dokumente, die sie noch nicht hat. Zieht die Besitzerin oder der Besitzer eines davon auf die Karte (oder tippt „Zuerst“), prüft wissenskarte.vorziehen: eigenes, durchsuchbares, fertiges Dokument, von der Karte noch nicht eingearbeitet, vom Wissensbuch nicht abgelehnt; dann steht es in wb_vor, und Wissensbuch, Karte und Punkte nehmen es vor allen anderen (wissensbuch.VOR_ORDER). Die Tagesgrenzen bleiben; höchstens 20 Wünsche je Profil, jeder höchstens 604800 s. Hat eine Seite im Wissensbuch Sätze mit der Marke „widerspruch“, liefert die Karte ihre Zahl (w) und der Punkt ist rot umrandet. Ein gezogener Punkt wird angeheftet (wissenskarte.anheften, Tabelle wk_lage): nur Punkte der Karte, Zahlen innerhalb ±100000, höchstens 50 je Anfrage und 3000 je Profil; view liefert die Lagen der gezeigten Punkte mit, wissenskarte.loesen gibt einen oder alle frei. Zeitfilter (wissenskarte.zeit_ok): von und bis als JJJJ-MM oder JJJJ-MM-TT gegen das Datum des Dokuments (Steckbrief, sonst der Tag, an dem es kam), neu nur aus wissenskarte.ZEIT_NEU Tagen gegen wk_edges.made; jede Verbindung trägt Datum und Frist ihres Dokuments für die Zeitleiste. Themen-Inseln (wissenskarte.inseln): Label-Propagation im Aufbau der Karte, höchstens 12 Runden in fester Reihenfolge, bei Gleichstand die Insel, deren erster Punkt zuerst kommt; die Übersicht nennt höchstens 80 Inseln und 200 Verbindungen zwischen ihnen und kommt von selbst, wenn die Karte mehr Punkte hat, als eine Antwort zeigt.
- Den Aufbau der Karte (Namen, Verbindungen je Punkt und Dokument, wer neben wem steht) holt eine feste Abfrage aus SQLite und das Panel behält ihn im Speicher, solange sich nichts ändert: Trigger zählen jede Änderung der Tabellen in wissenskarte.STAND_TABELLEN in wk_stand, höchstens 4 Aufbauten und 600 s lang. Jede Antwort wählt daraus nur ihren Teil, höchstens 400 Verbindungen. Zwei feste Abfragen mit Werten nur als Parameter, nie aus Text des Modells: wissenskarte.rund_um (Punkte um einen Punkt, je Schritt eine Abfrage über die Indizes für den ganzen Ring, jeder Punkt nur einmal, ein Ring läuft also nie weiter) und wissenskarte.weg (kürzester Weg, höchstens 4 Schritte, von beiden Enden zugleich, endet, sobald sie sich treffen). Die Liste für die Suche findet ihre Punkte über den Wortindex wk_entwort (Trigger merken neue und geänderte Punkte, wissenskarte._worte_sync schreibt sie mit jedem Speichern), nie über alle Punkte. Die Nachtprüfung läuft in Scheiben von 4000 Verbindungen und 200 Fristen.

#### Personen, Firmen und Fristen

- Ist der Schalter unter der Wissenskarte an, schlägt das Sprachmodell nach den Verbindungen je Stelle eines Dokuments nur JSON vor: Personen, Firmen, Orte, Verträge, Konten und Fristen mit Art und Nummer der Stelle. Das Panel behält einen Namen nur nach festen Regeln (wissenskarte.check_ent): die Art aus der festen Liste, der Name steht in der Stelle (klein, ohne Akzente, Leerzeichen zusammengezogen), 2 bis 80 Zeichen ohne Link, Auszeichnung oder Befehl, eine Frist nur mit Datum oder Zahl mit Zeiteinheit im Namen, ein Konto nur als IBAN oder Nummer; höchstens 40 je Dokument und 15000 je Profil. Verbindungen dieser Punkte prüft dieselbe Regel wie die der Seiten.
- Jeder Punkt hat eine feste Nummer (wk_ent) und seine Stellen (wk_ment: Dokument und Stück). Andere Teile lesen nur: wissenskarte.finde_knoten (genau über Name und andere Namen) und wissenskarte.knoten_liste (nach Namen sortiert) und wissenskarte.knoten_von_dok (die Punkte eines Dokuments nach Art und Name, höchstens 200). Zusammenführen (wissenskarte.zusammen), Umbenennen und Löschen geschehen nur per Klick der Besitzerin oder des Besitzers mit dem Code von „Bestätigen“, nie durch das Modell; jede Änderung meldet wissenskarte.GEAENDERT. Geht ein Dokument, gehen seine Stellen sofort mit, ein Punkt ohne Stelle verschwindet.
- Seite und Punkt, Typregeln, Fristen: Heißt eine Seite des Wissensbuchs wie ein Punkt der Art person, firma oder ort, sind beide ein Punkt (wk_entpage); die feste Regel wissenskarte._verbinde verbindet sie beim Einlesen der Punkte, nachts und einmal beim Anlegen, nie das Modell. Ihre Verbindungen zählen in view, rund_um, weg und liste als die des Punktes; umbenannt werden beide zusammen (wissensbuch.retitle, der alte Titel bleibt in wb_alttitel, so entsteht beim Einarbeiten keine Doppelseite). Jede Verbindung folgt der Tabelle wissenskarte.TYPEN (erlaubte Arten am Anfang und am Ende, eine Seite zählt als „seite“), eine Frist braucht im Namen ein Datum oder eine Zahl mit Zeiteinheit (wissenskarte.frist_name, Zahlwörter über eine feste Liste). Die Nachtprüfung (wissenskarte.nachtpruefung) entfernt, was vorher gespeichert wurde und dagegen verstößt.
- Doppelte (wissensdoppelt.py) erkennt nur eine feste Regel, wissensdoppelt.aehnlich, nie das Modell: jeder Name in seiner Normalform je Art (wissensdoppelt.normalform: ß/ss und Umlaute, Satzzeichen, bei Personen ohne Anrede und Titel und „Nachname, Vorname“ umgestellt, bei Firmen ohne Rechtsform und „Firma“, bei Orten „Str.“ als „Straße“). „Gleich“ sind nur Personen mit Vor- und Nachnamen und Orte, die sich allein darin unterscheiden, sowie Konten, Verträge und Fristen mit derselben Normalform; beim Einlesen wird so ein Name ein anderer Name des Punktes (wissensdoppelt.gleich_id), vorhandene führt der ruhige Lauf über wissenskarte.zusammen zusammen (wissensdoppelt.lauf). Ein Vorschlag sind kleine Schreibfehler (Damerau-Levenshtein höchstens 2 ab 6 Buchstaben, 1 bei 4 bis 5), eine Initiale, wenn genau eine Person passt, und eine Firma mit gleichem Kern; verglichen wird nur in Blöcken, höchstens 200000 Paare je Lauf, höchstens 300 offene Vorschläge. Der Lauf geht in Scheiben von höchstens 0.2 s, die nächste macht weiter, wo die letzte stand (im Speicher; geänderte Punkte beginnen ihn neu). „Verschieden“ (wissensdoppelt.verschieden) merkt sich die Namen, das Paar kommt nie wieder; ein gelöschter Punkt kommt auch in keiner „gleichen“ Schreibweise zurück (wissensdoppelt.gesperrt). Zusammenführen bleibt der Klick mit Code. „Zusammenführen mit …“ zeigt oben die 8 ähnlichsten Punkte derselben Art (wissensdoppelt.auswahl), den Rest über die Suche.

#### Auswertungen

- Die ruhige Kette (wissen.KETTE, eine Liste für die Reihenfolge) ruft auswertung.due_once nach der Wissenskarte und den Schlagworten von Finden. auswertung.naechster nimmt zuerst, was die Person per Klick bestellt hat, dann Kurzfassung und Kernaussagen der neuesten Dokumente; ein langes Dokument nur nach wissen.long_ok. auswertung.stellen schneidet das Dokument in Durchgänge von höchstens 12000 Zeichen, höchstens 5; jeder Durchgang läuft über vorrang.run und bricht ab, sobald jemand spricht (die Art wartet dann wieder). Höchstens 100 Arten pro Profil und Tag (Standard), eine kaputte Antwort höchstens 3 Mal.
- auswertung.pruefe behält einen Punkt des Modells nur, wenn seine Stelle angeboten war, wissensbuch.check_sentence gegen diese Stelle besteht (jede Zahl steht dort, keine Links, kein Markup, keine Befehlswörter) und bei Kurzfassung und Kernaussagen wissensbuch.match genug Wörter der Stelle findet; eine Frage endet mit „?“, ihre Antwort ist die Stelle selbst. Doppelte und Punkte mit „Stimmt nicht“ (aw_block) fallen weg, höchstens auswertung.MOST je Art. Ein neu gelesenes Dokument (anderer Fingerabdruck der Stücke) wartet wieder. auswertung.inhalt baut das Inhaltsverzeichnis aus chunks.part, auswertung.fristen nimmt die Frist des Steckbriefs und die Punkte der Wissenskarte (wissenskarte.knoten_von_dok, nur lesend): beides ohne Modell. Modelltext geht nie ins Gedächtnis, ins Wissensbuch oder in die Suche; das Werkzeug dokument_auswertung gibt ihn als Text von außen.
- Eigene Arten des Admins (Vorlagen, höchstens 10) liegen in STATE/auswertung-vorlagen.json; auswertung.check_vorlage lässt Name und Auftrag (höchstens 400 Zeichen) nur ohne Links, Markup und Befehlswörter durch, auch beim Lesen. Der Auftrag steht als zitiertes Thema im festen Rahmen des Prompts, die Antwort geht durch dieselbe Prüfung wie die Kernaussagen. auswertung.auto_arten nimmt chat.doc_auswertung_auto (Standard Kurzfassung und Kernaussagen) und die Vorlagen mit „von selbst“. auswertung.frist_tag liest ein volles Datum nur aus dem Namen einer Frist der Wissenskarte, nie aus der Umgebung, und bietet „Erinnern“ wie beim Steckbrief. auswertung.fuer_mappe gibt einer Mappe in der Stufe „kurz“ Kurzfassung, Kernaussagen und Vorlagen mit Seite mit, als Daten.

#### Aufnahmen abschreiben

- abschrift.aufnehmen nimmt eine Ton- oder Videodatei nur, wenn ihr Inhalt nach den ersten Bytes zur Endung passt (abschrift.fits), kopiert sie in Teilen mit ihrer Grenze unter die Dokument-ID (0600) und liest die Länge mit ffprobe; höchstens 5 warten je Profil. In der ruhigen Kette nach den Seitenbildern schneidet abschrift.schneiden mit ffmpeg (nur die lokale Datei, feste Argumente) ein Stück von 30 s, ab dem zweiten mit 1 s davor, und abschrift.stueck schickt es über vorrang.run an die eigene Spracherkennung, mit der Stufe „hinten“ und dem Vorrang-Schlüssel: common.signed_low lässt nur so eine Anfrage unmarkiert, echte Sprache bricht das Stück ab, und es kommt in der nächsten Pause noch einmal. abschrift.trim_edge nimmt die doppelt gehörten Wörter am Rand heraus. Die Seite eines Stücks ist seine Startsekunde; documents.stelle macht daraus „bei 12:30“, wissen.where „Aufnahme: …, bei 12:30“. Die Abschrift ist Text von außen.

#### Hörstück aus einer Mappe

- hoerstueck.stellen gibt dem Modell nur Stücke der Originale aus den Dokumenten der Mappe auf kurz und ganz, höchstens 16000 Zeichen, im Wechsel aus jedem Dokument; nie Seiten des Wissensbuchs und nie Text der Auswertungen (Modelltext ist nie Quelle für Modelltext). Das Modell liefert nur ein Drehbuch als JSON; hoerstueck.pruefe behält eine Zeile nur nach festen Regeln: Sprecher A, B oder C (mit zwei Stimmen A und B), eine Aussage nur mit angebotener Stelle und wissensbuch.check_sentence gegen sie, eine Überleitung nur ohne Ziffer und aus der festen Wortliste (hoerstueck.ueberleitung_ok), Überleitungen höchstens 0.3 der Zeilen, Länge der Wahl; unter 10 Zeilen entsteht keins. In der ruhigen Kette nach den Auswertungen spricht hoerstueck.zeile je Schritt genau eine Zeile über tonteile.sprich mit Stufe „hinten“ und Vorrang-Schlüssel (common.signed_low), durch vorrang.run: echte Sprache bricht ab, die Zeile kommt wieder. Lädt VoiceDesign erst (es läuft nach Bedarf), wartet die Zeile 30 Sekunden und kommt wieder; erst nach 10 Minuten ohne VoiceDesign, oder sofort, wenn es nicht starten kann, sprechen die festen Stimmen für den Rest des Stücks, und das Drehbuch nennt den Grund (hoerstueck.ERSATZ). hoerstueck.zusammen setzt die Teile mit Pausen zusammen, merkt sich den Beginn jeder Zeile (das Panel und die App heben beim Abspielen die Zeile hervor), ffmpeg schreibt Opus und hoerstueck.m4a eine AAC-Kopie für den Player des iPhones und Telegram (beide nehmen kein Ogg). hoerstueck.melden schickt „Hörstück fertig“ über push.send mit dem Weg zur Mappe, nur mit dem Namen der Mappe; hoerstueck.an_telegram schickt auf Klick per sendAudio nur an den eigenen verknüpften Chat (telegram.send_file, Persönliches dort erlaubt, Notaus). Das Drehbuch entsteht in der Sprache der Seite oder App (Deutsch oder Englisch) mit denselben Regeln und einer englischen Wortliste. Höchstens 10 je Profil; ein Hörstück wird nie ein Dokument. Die Tagesgrenze gilt nie für ein Profil ohne Tageslimit (coadmin.unbegrenzt: der Admin oder „Ohne Tageslimit“), ebenso bei Auswertungen, Abschriften und Links. „Sofort erstellen“ darf nur der Admin (coadmin.ist_admin prüft es auf dem Server: Login des Panel-Passworts oder das Profil selbst mit der Rolle „Admin“, nie ein Verwalter oder Gast): hoerstueck.sofort_lauf macht ein neues oder vorgezogenes Stück ohne ruhige Minuten, ohne die Kette davor und ohne Tagesgrenze, mit denselben Regeln; jede Anfrage geht weiter durch vorrang.run und mit der Stufe „hinten“, echte Sprache geht also vor. Höchstens eins zugleich (hoerstueck._sofort_offen); solange es läuft, lässt die Kette die Hörstücke liegen; nach einem Neustart nimmt hoerstueck.weiter ein offenes erzwungenes Stück wieder auf, ein Start, der nicht geht, gibt den Platz sofort frei. Worauf die Arbeit gerade wartet, sagt die Liste mit einem festen Wort (hoerstueck._warten aus vorrang.grund: Gespräch, Wartung, andere Hintergrundarbeit, Sprachausgabe), ein gescheitertes sagt den Grund. Der Modellaufruf des Drehbuchs (llm.complete) fragt vorrang selbst; innerhalb von vorrang.run läuft er unter dem äußeren Platz, statt auf ihn zu warten. Für CarPlay liefert hoerstueck.fertige nur die fertigen aller eigenen Mappen (Titel, Mappe, Dauer, höchstens 12); im Auto wird nichts erstellt. Mit dem Schalter „Hörstück als Diskussion“ nimmt hoerstueck.stellen benachbarte Stücke in Blöcken, höchstens 40000 Zeichen, und hoerstueck_diskussion.schritt arbeitet je ruhigem Schritt einen Modellaufruf ab: erst den Plan (hoerstueck_diskussion.pruefe_plan: nur angebotene Stellen, jede einmal, feste Arten, erstes Kapitel Einstieg, letztes Fazit, sonst der Plan des Panels), dann je Kapitel den Dialog nur aus dessen Originalstellen und festen Wörtern, nie aus Text von Schritt 1. hoerstueck_diskussion.pruefe_kapitel behält Beiträge mit höchstens 4 Sätzen: ein Satz mit Stelle besteht die Zahlenprobe auch für Zahlwörter (hoerstueck_diskussion.zahl_ok: „drei bis sechs“ gleich „3–6“, nie eine andere Zahl), ein Gesprächssatz ohne Stelle hat höchstens 160 Zeichen, keine Zahl und nur Wörter der Stellen des Kapitels oder der festen Liste (hoerstueck_diskussion.gespraech_ok), höchstens 0.4 der Sätze. hoerstueck_diskussion.guete misst jedes Kapitel mit festen Zahlen; ein flaches wird genau einmal mit festen Hinweisen neu geschrieben, das bessere bleibt. Rund nach festen Regeln: hoerstueck_diskussion.paare teilt einen Beitrag, der seine eigene Frage beantwortet, gibt Sätze mit Stelle an die Fachstimme und streicht eine Frage ohne Antwort; hoerstueck_diskussion.bogen gibt jedem Kapitel feste Fakten (Kapitel i von m, Nachbarn, Gruß nur im ersten, Fazit ohne neue Stelle), eine schon gesagte Tatsache fällt weg; hoerstueck_diskussion.fassungen erkennt an festen Wörtern Zusammenfassung, frühere und aktuelle Fassung, frühere Fassungen stehen nur im Kapitel „Was sich geändert hat“ (hoerstueck_diskussion.aenderung, Widersprüche aus hoerstueck_diskussion.widersprueche); hoerstueck_diskussion.liste meldet vorgelesene Listen, hoerstueck_diskussion.rundheit misst das fertige Drehbuch mit festen Zahlen (Wert von 10, in Live nur Zahlen). Die Sprechweise setzt das Panel nach der Art des Beitrags (hoerstueck_diskussion.sprechweise), ein Wort einer festen Liste; zur Sprachausgabe geht nur der feste englische Zusatz des Panels (hoerstueck_diskussion.zusatz, als art von tonteile.sprich: bei VoiceDesign an der Beschreibung der Rolle, sonst als instructions), die Stimmen sind feste Beschreibungen je Rolle (hoerstueck_diskussion.klang_von, „▶ Probe“ nur für den Admin). Pausen nach festen Regeln (hoerstueck_diskussion.pause_ms), kurze Rückmeldungen aus einer festen Liste nur mitten in einer langen Erklärung, das Wort nach Regel (hoerstueck_diskussion.rueckmeldungen), je Stimme einmal gesprochen und behalten. Die Hörprobe des Admins ist eine Diskussion mit nur zwei Kapiteln und höchstens 1800 Zeichen, sofort, nie gezählt; hoerstueck.proben_weg löscht sie stündlich nach einem Tag samt Datei.

#### Links als Dokument

- doklink.pruefe prüft jede Adresse nach festen Regeln, bevor etwas geholt wird: http oder https, ein Host, keine Zugangsdaten, Port 80 oder 443, keine IP und kein Name des Heimnetzes; höchstens 10 auf einmal und 30 wartend je Profil. doklink.eins holt eine nach der anderen nur über netguard.hole_oeffentlich (Notaus zuerst, öffentlich auch nach jeder Weiterleitung, Größe, Zeit, Inhaltstyp und erste Bytes) und gibt sie an wissen.aufnehmen: dieselben Regeln wie ein Upload, Herkunft „link:“ mit der SHA-256 der Adresse, dieselbe Adresse nur einmal. „Neu abrufen“ nur per Klick (doklink.neu_abrufen): bedingter Abruf mit ETag; 304 oder dieselbe SHA-256 heißt unverändert, sonst liest documents.renew die neuen Bytes in dasselbe Dokument. Der Seiteninhalt ist Text von außen.

#### Anhang zu Dokumenten

- „Zu Dokumenten übernehmen“ an einem Anhang-Treffer von Finden nur nach festen Regeln: fundmail.dok_passt zeigt den Knopf nur für eine Art aus documents.TYPES bis 10485760 Bytes nach der Größe im Index. fundmail.zu_dokumenten nimmt nur einen Anhang-Eintrag des eigenen Index (fund.eintrag: eigene Quellen und Postfächer); liegt er mit Herkunft „mail:“ + Eintragsschlüssel schon in den Dokumenten, antwortet es „Schon in Dokumenten“, ohne das Postfach zu fragen. Sonst holt es die Bytes selbst über mail.file_of (EXAMINE, PEEK), verlangt denselben Dateinamen wie im Index und höchstens dieselbe Größe und gibt die Datei an wissen.aufnehmen (Quelle „mail“): dieselben Regeln wie ein Upload. Die Datei ist Text von außen.

#### YouTube-Links abschreiben

- Ist ytquelle.video_id eine Video-Nummer in der Adresse und YouTube-Links abschreiben frei, behält doklink nur die Adresse aus dieser Nummer (ytquelle.kanonisch). ytquelle.holen fragt yt-dlp (Version 2026.10.26, Unlicense, eigene venv) zweimal, beide Male nur durch den netguard-Proxy: erst ohne Download (die Nummer muss stimmen, kein Livestream, höchstens chat.doc_audio_min Minuten), dann nur die Tonspur mit --max-filesize. Die Datei geht durch abschrift.aufnehmen wie ein Upload und wird in ruhigen Minuten mit Zeitmarken abgeschrieben; Titel und Kanal sind nur der Name (ytquelle.name_of), Herkunft „yt:“ mit der Nummer, jedes Video einmal. Ohne yt-dlp sagt der Link, wie man es installiert (Wort ytdlp).

#### Karte hilft der Suche

- wissenskarte.liste(uid, worte, k) gibt Stück-Ids mit Rang ab 1 zurück, nur lesend (SQLite mit mode=ro) und nur für das eigene Profil. Feste Regeln, nie das Modell: Die Suchwörter treffen einen Punkt, wenn sein Name oder ein anderer Name ganz in der Frage steht (verglichen wie wissenskarte.ent_norm) oder ein Wort des Namens ab 4 Buchstaben, das keine Zahl und keine Rechtsform ist (wissenskarte.trifft); höchstens 20 Punkte. Dazu kommen ihre Nachbarn einen Schritt weit (dieselbe Abfrage wie wissenskarte.rund_um) und von allen die Stellen in genutzten, gelesenen Dokumenten. Eine Stelle mit einem genannten Punkt steht vor einer mit nur Nachbarn, mehr Punkte vor weniger, höchstens 50.
- documents.search mischt die Liste wie die anderen mit 60 plus Platz, gewichtet mit 0.5, und nur Stellen, die dieselbe Bedingung der Suche durchlässt (documents._karte). Ein so gefundener Treffer trägt „karte“, unter der Antwort steht „über die Wissenskarte“. Die Suchprüfung misst die Mischung mit der Karte als eigenen Balken. Fällt die Karte aus, sucht die Suche ohne sie weiter und schreibt eine Zeile „wissen: kartensuche fehler“.

#### Erst lokal suchen

- Vor der ersten Runde schaut das Panel selbst nach, gleichzeitig und nur kurz. Welche Fragen das sind, entscheidet die Quellen-Weiche (Seite Weiche): bei intern und beides fragt es über Finden alle freigegebenen Quellen (Mails und Anhänge, Termine, Kontakte, Dokumente, NAS, reMarkable, Gespräche, Listen, Wissensbuch; eine Mappe des Gesprächs gilt auch hier), dazu die Dokumente mit ihrer Stelle und die früheren Gespräche, bei beides auch das Kiwix (quellen.blick). Höchstens 5 Treffer gehen quellenübergreifend mit Quelle und Datum als fremder Text ans Modell (lokal.message); eine Mail darunter sperrt die Antwort wie eine gelesene Mail. Bei beides sucht das Panel selbst mit den eigenen Worten der Frage im Web (höchstens 2000 Zeichen), gestartet, bevor etwas aus den eigenen Daten gelesen ist. Ohne Finden bleibt es bei Dokumenten, Kiwix und früheren Gesprächen. Die Bedeutungssuche fährt nur mit, wenn ihr Modell schon läuft und frei ist; es wird dafür nicht geweckt.
- Unter der Antwort steht dann eine Herkunftszeile, die das Panel aus den Treffern zählt, nie das Modell: nur Arten und Anzahlen („Aus: 2 Mails, 1 Dokument, 1 Termin“, „, Internet“ wenn das Web dabei war; lokal.herkunft), nie ein Titel oder ein Wort daraus. Mit Treffern aus Finden kommt „In Finden ansehen“ mit den Suchwörtern der Frage. War die Klasse intern und ging die Antwort nicht ins Web, bietet das Panel „Auch im Internet suchen“ an (lokal.web_offer): es merkt sich nur die eigenen Worte der Frage, für die nächste Nachricht auf demselben Gerät und höchstens 900 Sekunden; jede neue Nachricht nimmt das Angebot weg. Der Knopf schickt seine festen Worte wie eine getippte Antwort (Panel, iPhone, Android, Begleiter, Telegram), das Panel sucht dann genau diese eigenen Worte im Web und sieht die eigenen Daten nicht noch einmal an. Nie nach einer Mail (unter den Treffern oder von einem Werkzeug gelesen), beim Notaus, ohne Websuche für diese Antwort, für Gäste, fremde Stimmen oder MCP.
- Eine Stelle zählt nur, wenn sie mindestens 0.6 der Suchwörter enthält (ein langes Wort darf um ein bis zwei Buchstaben vertippt sein, lokal.same). Was zu spät kommt, wird nicht abgewartet. Das Kiwix hat eine eigene Zeitgrenze (Standard 900 ms, die übrigen Quellen 400 ms) und fragt je Frage höchstens 5 Bücher: die größte deutsche Wikipedia und die Bücher, deren Titel oder Beschreibung zur Frage passt (kiwix.pick). Ein Archiv-Artikel steht als Quelle mit Stand unter der Antwort.
- Von einer Stelle aus den Dokumenten bekommt das Modell höchstens 500 Zeichen, und zwar das Stück mit den Suchwörtern, nicht den Anfang (lokal.excerpt). Aus einer Tabelle sind das die Kopfzeile und die Zeilen mit den seltensten Suchwörtern: ein Wort, das in jeder Zeile steht („Karte“), zählt wenig, „Durchfall“ in einer Zeile viel; Zeilen mit weniger als halb so viel Gewicht wie die beste kommen nicht dazu.

#### Tabellen in PDFs

- pypdf liest eine Tabelle Zelle für Zelle, jede Zelle auf eigener Zeile; welche Karte zu welcher Beschwerde gehört, ginge verloren. pdftabellen.read sieht sich darum jede PDF-Seite mit pdfium an: die gezeichneten Linien und Kästen geben die Zeilen, senkrechte Linien oder Lücken im Text die Spalten, und jede Zelle bekommt den Text aus ihrem eigenen Kasten. Jede Zeile wird zu einer Zeile „| Durchfall | SR 18 … | Hinweis |“. Eine Seite ohne gezeichnete Tabelle bleibt, wie pypdf sie las. Nach 20 s je Dokument bleiben die übrigen Seiten ebenso.
- Eine Tabelle bis 2400 Zeichen bleibt eine Stelle. Eine längere wird nur zwischen ihren Zeilen geteilt (documents._rows), und jedes Stück beginnt mit ihrer Kopfzeile.
- PDFs von vorher sieht das Panel in ruhigen Minuten eins nach dem anderen an (documents.due_tables): ist das Original aufbewahrt und hat es eine Tabelle, wird es neu gelesen; sonst bleibt es, wie es ist. Ohne Original hilft nur neu hochladen.

#### Gedächtnis

- Das Gedächtnis wird nicht durchsucht. Das Panel sortiert die Fakten mit festen Regeln in drei Blöcke (sicher, gelernt, vielleicht veraltet) und gibt sie dem Modell im Systemprompt.
- Höchstens 200 Fakten je Profil, ohne stilles Wegwerfen (profiles._cap, auch beim Aufräumen): darüber gehen zuerst die ältesten von selbst gelernten, nie bestätigten. Gesagtes, Korrigiertes, von Hand Geändertes, Aufgeräumtes und Bestätigtes geht nie; bleibt nur solches, wird der neue Fakt abgelehnt (memory_save: „Not done“ mit dem Weg Ich → Gedächtnis), eine Zeile „gedaechtnis: voll“ je Tag.
- Feste Themen (gedaechtnis.SLOTS: Wohnort, Arbeitgeber, Beruf, Partner, Kinder, Geburtstag, Ernährung, Haustier, Auto, Namen, Lieblings-…, je mit „wer“) erkennt nur das Panel an festen Mustern (gedaechtnis.slot_of). Je Platz hält ein Fakt den Wert: Gesagtes oder Korrigiertes gibt ihm den neuen Wortlaut, der alte bleibt als frühere Fassung (höchstens 5, Grund „platz“). Ein von selbst gelernter Wert ersetzt nie einen bestätigten: er wartet als Angebot am Fakt mit der Karte „Übernehmen / Verwerfen“. Das Modell bekommt je Platz nur den Wert, der ihn hält, nie frühere Fassungen oder ein Angebot.
- Gemerkt-Hinweis (gemerkt.py): memory_save schickt Nummer und Stand des Fakts (gemerkt.rev_of) mit, unter der Antwort steht „Gemerkt: …“ mit „Rückgängig“; das Gespräch behält nur die Nummern. Rückgängig (gemerkt.take_back) geht nur, solange der Fakt seitdem unverändert ist: ein neuer Fakt geht, ein fester Platz bekommt seine frühere Fassung zurück. Von selbst Gelerntes wird eine Karte „Gemerkt von selbst“ (bis zu 3 Fakten, 7 Tage) mit „Stimmt“ und „Rückgängig“; ihr Titel nennt nur eine Zahl, nie den Fakt.

#### Wissen messen

- Zustand → Prüfen → Wissen messen misst Zeiten und Speicher dieser Wege, für den Test mit 5000 Dokumenten: die Vektor-Matrix (float16, MB und Speicher des Prozesses vorher und nachher), die Dokumentsuche mit und ohne Karte, wissensbuch.liste, view, rund_um, weg und wissenskarte.liste, je Median und p95 über 20 feste Beispiele aus den eigenen Titeln und Namen, dazu Seiten, Punkte, Verbindungen und Verbindungen je Dokument. Nur Zahlen, nie ein Titel oder Name.
- Gemessen wird in einem eigenen Prozess mit niedriger Priorität (nice und SCHED_IDLE, ein Thread), erst in einer ruhigen Minute, höchstens 1800 s, einer zur Zeit (wissensmessung.lauf). Spricht jemand, hört er auf. Erfundene Dokumente entstehen aus festem Zufall in einem Wegwerf-Profil unter state/wissensmessung-tmp und sind danach weg; die Grenzen des echten Codes gelten dabei, und der Lauf sagt, wie viel die Dokumente ohne sie gebracht hätten. Ein echtes Profil wird nur gelesen (PRAGMA query_only).
- Andere Teile hängen sich als Messteil an (wissensmessung.MESSTEILE: Name und fn(ordner, anzahl), nur Zahlen, nur im Wegwerf-Ordner des Laufs), so Finden mit „fund“ (wissensmessung.teil_fund, fundmessung.teil): versiegelte erfundene Mails und Dokumente, Suchzeiten, Größe von fund.db, RAM.

#### Zahlen (aus dem Code)

- **30** Kandidaten für das Nachsortieren ([Schritt 9](#kn-wissen-s9))
- **-4.0** Untergrenze des Cross-Encoders ([Schritt 10](#kn-wissen-s10))
- **0.4** Gewicht der Kontextzeile ([Schritt 5](#kn-wissen-s5))
- **8 s** längstes Warten auf den Fragevektor ([Schritt 3](#kn-wissen-s3))
- **8.5 GiB** freier Speicher, damit das Vektormodell startet ([Schritt 3](#kn-wissen-s3))
- **1.5 GiB** dasselbe auf einem Panel-Rechner (Spark teilen) ([Schritt 3](#kn-wissen-s3))
- **5** Treffer höchstens bei „Erst lokal suchen“ ([Schritt 5](#kn-wissen-s5))
- **500** Zeichen je Treffer bei „Erst lokal suchen“, um die Suchwörter ([Schritt 5](#kn-wissen-s5))
- **2000** Zeichen höchstens aus der Websuche des Panels bei „Erst lokal suchen“ ([Schritt 5](#kn-wissen-s5))
- **2400** Zeichen, bis zu denen eine Tabelle eine Stelle bleibt ([Schritt 5](#kn-wissen-s5))
- **20 s** längste Zeit je PDF für das Lesen der Tabellen ([Schritt 5](#kn-wissen-s5))
- **5** Seiten, die ein Dokument im Wissensbuch ändern darf ([Schritt 13](#kn-wissen-s13))
- **5000** Seiten im Wissensbuch pro Profil ([Schritt 13](#kn-wissen-s13))
- **50** Sätze, die das Modell nachts gegen ihre Quelle prüft (Standard) ([Schritt 13](#kn-wissen-s13))
- **30** Verbindungen, die ein Dokument in die Wissenskarte bringen darf ([Schritt 13](#kn-wissen-s13))
- **25000** Verbindungen in der Wissenskarte pro Profil ([Schritt 13](#kn-wissen-s13))
- **150** Punkte, die die Karte auf einmal zeigt ([Schritt 13](#kn-wissen-s13))
- **400** Verbindungen, die die Karte auf einmal zeigt ([Schritt 13](#kn-wissen-s13))
- **3000** angeheftete Punkte je Profil ([Schritt 13](#kn-wissen-s13))
- **50** Punkte, die eine Anfrage höchstens anheftet ([Schritt 13](#kn-wissen-s13))
- **100000** so weit liegt eine Lage höchstens von der Mitte ([Schritt 13](#kn-wissen-s13))
- **12** Runden der Inseln-Regel höchstens ([Schritt 13](#kn-wissen-s13))
- **80** Inseln, die die Übersicht nennt ([Schritt 13](#kn-wissen-s13))
- **200** Verbindungen zwischen Inseln in der Übersicht ([Schritt 13](#kn-wissen-s13))
- **12** wartende Dokumente, die die Karte nennt ([Schritt 13](#kn-wissen-s13))
- **20** Wünsche „Zuerst einarbeiten“ je Profil ([Schritt 13](#kn-wissen-s13))
- **604800 s** so lange gilt ein Wunsch „Zuerst einarbeiten“ höchstens ([Schritt 13](#kn-wissen-s13))
- **4** Schritte, die wissenskarte.weg höchstens sucht ([Schritt 13](#kn-wissen-s13))
- **4** Aufbauten der Karte, die das Panel im Speicher behält ([Schritt 13](#kn-wissen-s13))
- **600 s** so lange bleibt ein Aufbau höchstens ([Schritt 13](#kn-wissen-s13))
- **4000** Verbindungen je Scheibe der Nachtprüfung ([Schritt 13](#kn-wissen-s13))
- **200** Fristen ohne Zahl, die eine Scheibe höchstens entfernt ([Schritt 13](#kn-wissen-s13))
- **4096** Stellen je Block beim Vergleich der Vektoren ([Schritt 6](#kn-wissen-s6))
- **200** Dokumente am Tag für die Wissenskarte (Standard) ([Schritt 13](#kn-wissen-s13))
- **40** Personen, Firmen, Orte, Verträge, Konten und Fristen, die ein Dokument bringen darf ([Schritt 13](#kn-wissen-s13))
- **15000** solche Punkte pro Profil ([Schritt 13](#kn-wissen-s13))
- **80** Zeichen, die der Name eines solchen Punktes höchstens hat ([Schritt 13](#kn-wissen-s13))
- **200** Dokumente am Tag für diese Punkte (Standard) ([Schritt 13](#kn-wissen-s13))
- **200000** Paare, die ein Lauf der Doppelten je Profil höchstens vergleicht ([Schritt 13](#kn-wissen-s13))
- **300** offene Vorschläge „Vielleicht doppelt“ je Profil ([Schritt 13](#kn-wissen-s13))
- **8** ähnlichste Punkte oben in „Zusammenführen mit …“ ([Schritt 13](#kn-wissen-s13))
- **0.2 s** höchstens je Scheibe des ruhigen Laufs der Doppelten ([Schritt 13](#kn-wissen-s13))
- **50** Stellen, die die Karte der Suche höchstens nennt ([Schritt 6](#kn-wissen-s6))
- **20** Punkte, die die Suchwörter höchstens treffen ([Schritt 6](#kn-wissen-s6))
- **0.5** Gewicht der Liste aus der Karte ([Schritt 6](#kn-wissen-s6))
- **50** Mappen pro Profil ([Schritt 13](#kn-wissen-s13))
- **100** Einträge je Mappe ([Schritt 13](#kn-wissen-s13))
- **24000** Token einer Mappe ans Modell (Standard) ([Schritt 13](#kn-wissen-s13))
- **12000** Zeichen der Stellen je Durchgang einer Auswertung ([Schritt 13](#kn-wissen-s13))
- **5** Durchgänge eines langen Dokuments höchstens ([Schritt 13](#kn-wissen-s13))
- **100** Auswertungen pro Profil und Tag (Standard) ([Schritt 13](#kn-wissen-s13))
- **10** eigene Arten (Vorlagen) des Admins höchstens ([Schritt 13](#kn-wissen-s13))
- **400** Zeichen eines Auftrags einer Vorlage höchstens ([Schritt 13](#kn-wissen-s13))
- **30** Sekunden je Stück einer Aufnahme ([Schritt 13](#kn-wissen-s13))
- **1** Sekunden Überlappung vor einem Stück ([Schritt 13](#kn-wissen-s13))
- **5** Aufnahmen je Profil, die auf ihre Abschrift warten, höchstens ([Schritt 13](#kn-wissen-s13))
- **16000** Zeichen an Stellen, die ein Hörstück dem Modell gibt, höchstens ([Schritt 13](#kn-wissen-s13))
- **10** geprüfte Zeilen, ohne die kein Hörstück entsteht ([Schritt 13](#kn-wissen-s13))
- **0.3** Anteil der Überleitungen an den Zeilen höchstens ([Schritt 13](#kn-wissen-s13))
- **10** Hörstücke je Profil höchstens ([Schritt 13](#kn-wissen-s13))
- **12** fertige Hörstücke in der Liste im Auto höchstens ([Schritt 13](#kn-wissen-s13))
- **10** Adressen auf einmal bei Links als Dokument ([Schritt 13](#kn-wissen-s13))
- **30** Adressen je Profil, die auf ihren Abruf warten, höchstens ([Schritt 13](#kn-wissen-s13))

#### Einstellen

- Funktionen → Eigene Dokumente und darunter Bedeutungssuche an: Stellen bekommen einen Bedeutungsvektor (Standard aus).
- Funktionen → Eigene Dokumente und darunter Treffer nachsortieren an: dazu Modellgröße und wie lange höchstens gewartet wird.
- Funktionen → Eigene Dokumente und darunter Steckbrief und Tags an: Suche nach Tags und Art.
- Funktionen → Eigene Dokumente und darunter Gemeinsame Dokumente an: Dokumente „Für alle“.
- Funktionen → Eigene Dokumente und darunter Wissensbuch an: Seiten aus den eigenen Dokumenten, dazu wie viele Dokumente am Tag.
- Funktionen → Eigene Dokumente → Wissensbuch und darunter Wissenskarte an: Verbindungen zwischen den Seiten, zu sehen im Menü Wissensbuch auf der Seite Karte, dazu wie viele Dokumente am Tag (eigene Grenze).
- Funktionen → Eigene Dokumente → Wissensbuch → Wissenskarte und darunter Personen, Firmen und Fristen an: eigene Punkte aus den Dokumenten auf der Karte, dazu wie viele Dokumente am Tag (eigene Grenze).
- Funktionen → Eigene Dokumente → Wissensbuch → Wissenskarte → Personen, Firmen und Fristen und darunter Karte hilft der Suche an: die Karte als dritte Trefferliste der Dokumentsuche (Standard aus).
- Funktionen → Eigene Dokumente und darunter Auswertungen an: das Blatt Auswertungen im Detail jedes eigenen Dokuments, dazu wie viele Auswertungen am Tag.
- Funktionen → Eigene Dokumente und darunter Aufnahmen abschreiben an: Ton- und Videodateien unter Ich → Dokumente, dazu Größe, Länge und Minuten am Tag.
- Funktionen → Eigene Dokumente und darunter Links als Dokument an: „Link hinzufügen“ unter Ich → Dokumente, dazu Größe je Seite und Abrufe am Tag.
- Funktionen → Eigene Dokumente und darunter Mappen an: die Seite Mappen im Menü, dazu wie viele Token eine Mappe dem Modell höchstens gibt.
- Funktionen → Eigene Dokumente → Mappen und darunter Hörstück aus einer Mappe an: der Teil Hörstück in jeder Mappe, dazu wie viele am Tag und die drei Stimmen.

#### Was du siehst

- Zustand → Logs → Anfragen: der Schritt „Nachsortieren“ mit Zahl der Kandidaten, behaltenen Stellen und Zustand des Modells.
- Zustand → Logs → Diagnose, Bereich Wissen: Zeilen von wissen, docembed, lokal und kiwix, nur feste Wörter und Zahlen.

#### Im Code

- `app/panel/wissen.py` `search`: eigene und geteilte Dokumente, Mischung, Nachsortieren ([Schritt 1](#kn-wissen-s1), [Schritt 8](#kn-wissen-s8), [Schritt 9](#kn-wissen-s9))
- `app/panel/documents.py` `search`: Volltext und Vektoren, Rangmischung ([Schritt 5](#kn-wissen-s5), [Schritt 6](#kn-wissen-s6))
- `app/panel/documents.py` `_terms`: Suchwörter aus der Frage ([Schritt 5](#kn-wissen-s5))
- `app/panel/documents.py` `match_docs`: Dokumente mit Tags und Art ([Schritt 4](#kn-wissen-s4))
- `app/panel/docembed.py` `query`: Fragevektor oder nichts ([Schritt 3](#kn-wissen-s3))
- `app/panel/docembed.py` `_call`: ein Auftrag an den Modellprozess ([Schritt 3](#kn-wissen-s3))
- `app/panel/nachsortieren.py` `rank`: Cross-Encoder oder Reihenfolge der Mischung ([Schritt 10](#kn-wissen-s10))
- `app/panel/wissen.py` `recent_window`: „zuletzt notiert“ als feste Regel ([Schritt 11](#kn-wissen-s11))
- `app/panel/frisch.py` `spanne`: Zeitraum aus den eigenen Worten, feste Regeln ([Schritt 11](#kn-wissen-s11))
- `app/panel/fund.py` `pruefe`: Schlagworte des Modells nur nach festen Regeln ([Schritt 13](#kn-wissen-s13))
- `app/panel/fund.py` `klar_vorn`: ein Treffer klar vorn: feste Regel ([Schritt 13](#kn-wissen-s13))
- `app/panel/fund.py` `sofort_satz`: Sofort-Karte: fester Satz des Panels ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissen.py` `where`: Herkunft einer Stelle für das Modell ([Schritt 13](#kn-wissen-s13))
- `app/panel/lokal.py` `look`: der kurze Blick vor der Antwort ([Schritt 5](#kn-wissen-s5))
- `app/panel/lokal.py` `message`: Treffer und Web als fremder Text ans Modell ([Schritt 5](#kn-wissen-s5))
- `app/panel/lokal.py` `herkunft`: Herkunftszeile: nur Arten und Anzahlen ([Schritt 5](#kn-wissen-s5))
- `app/panel/lokal.py` `web_offer`: „Auch im Internet suchen“: nur die eigenen Worte, einmal ([Schritt 5](#kn-wissen-s5))
- `app/panel/quellen.py` `blick`: welche Quellen je Klasse der Quellen-Weiche ([Schritt 5](#kn-wissen-s5))
- `app/panel/lokal.py` `excerpt`: das Stück einer Stelle mit den Suchwörtern ([Schritt 5](#kn-wissen-s5))
- `app/panel/pdftabellen.py` `read`: Tabellen in PDFs zeilenweise lesen ([Schritt 5](#kn-wissen-s5))
- `app/panel/documents.py` `_rows`: lange Tabellen nur zwischen Zeilen teilen ([Schritt 5](#kn-wissen-s5))
- `app/panel/documents.py` `due_tables`: PDFs von vorher neu lesen, wenn sie Tabellen haben ([Schritt 5](#kn-wissen-s5))
- `app/panel/wissensbuch.py` `answer_block`: passende Seiten des Wissensbuchs mit Quellen ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `check_edge`: feste Regeln für jede vorgeschlagene Verbindung ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `view`: der sichtbare Teil der Karte ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `anheften`: gezogene Punkte anheften, feste Grenzen (wk_lage) ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `inseln`: Themen-Inseln nach fester Regel (Label-Propagation) ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `zeit_ok`: Zeitfilter nach festen Regeln: Monat oder Tag, 7 oder 30 Tage ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `loesen`: einen oder alle Punkte lösen ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `vorziehen`: „Zuerst einarbeiten“: ein wartendes Dokument nach vorn (wb_vor) ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `rund_um`: Punkte um einen Punkt, eine Abfrage je Schritt ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `weg`: kürzester Weg, von beiden Enden zugleich ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `_bau`: Aufbau der Karte im Speicher, neu bei jeder Änderung (wk_stand) ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `_worte_sync`: Wortindex der Punkte für die Liste der Suche ([Schritt 6](#kn-wissen-s6))
- `app/panel/wissenskarte.py` `check_ent`: feste Regeln für jede Person, Firma, Frist … ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `finde_knoten`: Punkte genau über Name und andere Namen, nur lesend ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `knoten_liste`: Punkte einer Art nach Namen, nur lesend ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `knoten_von_dok`: Punkte eines Dokuments nach Art und Name, nur lesend ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `zusammen`: zwei Punkte zusammenführen: per Klick oder bei „gleich“ nach fester Regel ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `_verbinde`: Seite und Punkt gleichen Namens verbinden, feste Regel ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `erlaubt`: Typregeln je Art der Verbindung (TYPEN) ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `frist_name`: eine Frist nur mit Datum oder Zahl im Namen ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `nachtpruefung`: nachts: verbinden, Verstöße und Fristen ohne Zahl entfernen ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensbuch.py` `retitle`: Seite umbenennen, der alte Titel bleibt ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `aehnlich`: gleich, Vorschlag oder nichts: die eine feste Regel für Doppelte ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `normalform`: ein Name in seiner Normalform je Art ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `gleich_id`: beim Einlesen: gleicher Name wird anderer Name ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `lauf`: ruhiger Lauf: zusammenführen und Vorschläge in Blöcken, in Scheiben ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `auswahl`: „Zusammenführen mit …“: die ähnlichsten zuerst ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `verschieden`: „Verschieden“ gilt für immer ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensdoppelt.py` `gesperrt`: gelöscht bleibt gelöscht, in jeder „gleichen“ Schreibweise ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensbuch.py` `search_pages`: passende Seiten über den Suchindex wb_fts ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensbuch.py` `_fts_sync`: Suchindex der Seiten nachziehen ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensbuch.py` `liste`: Seiten-Ids mit Rang für andere Teile, nur lesend ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissenskarte.py` `liste`: Stück-Ids aus der Karte für die Suche, nur lesend ([Schritt 6](#kn-wissen-s6))
- `app/panel/wissenskarte.py` `trifft`: trifft ein Suchwort einen Punkt? feste Regel ([Schritt 6](#kn-wissen-s6))
- `app/panel/documents.py` `_karte`: die Liste der Karte in die Mischung, mit den Filtern der Suche ([Schritt 6](#kn-wissen-s6))
- `app/panel/mappen.py` `plan`: feste Regel der Stufen aus, kurz, ganz und des Budgets ([Schritt 13](#kn-wissen-s13))
- `app/panel/mappen.py` `kontext`: die Einträge einer Mappe als Datenblock mit Marken [M…] ([Schritt 13](#kn-wissen-s13))
- `app/panel/mappen.py` `for_turn`: nur die eigene, freigegebene Mappe; als Text von außen ([Schritt 13](#kn-wissen-s13))
- `app/panel/mappen.py` `fuer_werkzeug`: Mappe als Filter der Suche nur aus eigenen Worten oder der Bindung ([Schritt 6](#kn-wissen-s6))
- `app/panel/mappen.py` `fuer_seite`: Mappe als Filter der Seite Finden, fremd findet nichts ([Schritt 6](#kn-wissen-s6))
- `app/panel/mappen.py` `refs_of`: Dokumente und Seiten einer Mappe aus mp_eintrag ([Schritt 6](#kn-wissen-s6))
- `app/panel/wissen.py` `KETTE`: die ruhige Kette: Reihenfolge der Hintergrundarbeit, eine Liste ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `naechster`: nächste Art: Klick zuerst, dann neueste Dokumente; lange nur nach long_ok ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `machen`: eine Art eines Dokuments in Durchgängen über vorrang.run ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `pruefe`: feste Regeln über die Punkte des Modells, je Stelle ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `inhalt`: Inhaltsverzeichnis aus chunks.part, ohne Modell ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `fristen`: Fristen aus Steckbrief und Wissenskarte, ohne Modell ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `check_vorlage`: Vorlage des Admins: Name und Auftrag nach festen Regeln ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `auto_arten`: welche Arten von selbst entstehen ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `frist_tag`: volles Datum nur aus dem Namen einer Frist, sonst kein Erinnern ([Schritt 13](#kn-wissen-s13))
- `app/panel/auswertung.py` `fuer_mappe`: Auswertungen für die Mappen-Stufe kurz, mit Seite ([Schritt 13](#kn-wissen-s13))
- `app/panel/abschrift.py` `fits`: Inhalt passt zur Endung (erste Bytes) ([Schritt 13](#kn-wissen-s13))
- `app/panel/abschrift.py` `aufnehmen`: Aufnahme prüfen und unter der Dokument-ID ablegen ([Schritt 13](#kn-wissen-s13))
- `app/panel/abschrift.py` `schneiden`: ffmpeg: ein Stück als 16-kHz-WAV, nur lokal ([Schritt 13](#kn-wissen-s13))
- `app/panel/abschrift.py` `stueck`: ein Stück über vorrang.run an die Spracherkennung ([Schritt 13](#kn-wissen-s13))
- `app/panel/abschrift.py` `trim_edge`: doppelte Wörter am Rand nach fester Regel ([Schritt 13](#kn-wissen-s13))
- `app/panel/abschrift.py` `due_once`: ruhige Kette: Grenzen, lange nur nach long_ok ([Schritt 13](#kn-wissen-s13))
- `app/panel/documents.py` `stelle`: „Seite 3“ oder „bei 12:30“ ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `stellen`: Stellen aus den Originalen der Mappe, im Wechsel ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `pruefe`: Drehbuch nach festen Regeln: Sprecher, Stelle, Zahl, Überleitung, Länge ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `ueberleitung_ok`: Überleitung ohne Ziffer, nur feste Wörter ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `zeile`: eine Zeile über tonteile.sprich, Stufe hinten ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `zusammen`: Teile mit Pausen und Beginn je Zeile, ffmpeg zu Opus ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `m4a`: AAC-Kopie für iPhone und Telegram, ohne Shell ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `an_telegram`: auf Klick nur an den eigenen verknüpften Telegram-Chat ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `melden`: Mitteilung „Hörstück fertig“ mit Sprung-Link ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `due_once`: ruhige Kette: erst Drehbuch, dann je Schritt eine Zeile ([Schritt 13](#kn-wissen-s13))
- `app/panel/coadmin.py` `ist_admin`: „Sofort erstellen“ nur für den Admin, auf dem Server geprüft ([Schritt 13](#kn-wissen-s13))
- `app/panel/coadmin.py` `unbegrenzt`: keine Tagesgrenze für den Admin und Profile ohne Tageslimit ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `sofort_lauf`: erzwungen: ohne ruhige Minuten und Tagesgrenze, Sprache geht vor ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `fertige`: CarPlay: die fertigen aller eigenen Mappen, nur zum Anhören ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `_sofort_offen`: höchstens ein erzwungenes Hörstück zugleich ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `weiter`: nach einem Neustart läuft ein erzwungenes weiter ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck.py` `_warten`: worauf die Arbeit gerade wartet, als festes Wort ([Schritt 13](#kn-wissen-s13))
- `app/panel/vorrang.py` `grund`: Gespräch, Wartung oder andere Hintergrundarbeit ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `schritt`: Diskussion: je Schritt Plan, ein Kapitel oder sein Neuschreiben ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `pruefe_plan`: Plan nach festen Regeln, sonst der Plan des Panels ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `pruefe_kapitel`: Beiträge: Satz mit Stelle und Zahlenprobe, Gesprächssatz mit Wortprobe ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `gespraech_ok`: Gesprächssatz ohne Zahl, nur Wörter der Stellen oder der Liste ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `guete`: feste Gütemessung je Kapitel ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `zusatz`: Sprechweise: nur der feste Zusatz des Panels ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `klang_von`: feste Stimmbeschreibung je Rolle ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `pause_ms`: Pausen nach festen Regeln ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `rueckmeldungen`: kurze Rückmeldungen aus fester Liste ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `paare`: Frage und Antwort von zwei Stimmen, Frage ohne Antwort fällt weg ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `bogen`: Bogen: Einstieg mit Haken, Fazit ohne neue Stelle ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `fassungen`: Zusammenfassung, frühere und aktuelle Fassung an festen Wörtern ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `aenderung`: Kapitel „Was sich geändert hat“ ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `widersprueche`: dieselbe Aussage mit anderer Zahl als Widerspruch ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `liste`: vorgelesene Liste erkennen ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `rundheit`: Rundheit des Drehbuchs mit festen Zahlen ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `sprechweise`: Sprechweise nach der Art des Beitrags ([Schritt 13](#kn-wissen-s13))
- `app/panel/hoerstueck_diskussion.py` `zahl_ok`: Zahlwort gleich Ziffer derselben Zahl ([Schritt 13](#kn-wissen-s13))
- `app/panel/tonteile.py` `sprich`: der eine Helfer für einen gesprochenen Teil ([Schritt 13](#kn-wissen-s13))
- `app/panel/doklink.py` `pruefe`: Adresse nach festen Regeln, bevor etwas geholt wird ([Schritt 13](#kn-wissen-s13))
- `app/panel/doklink.py` `eins`: eine Adresse holen und als Dokument aufnehmen ([Schritt 13](#kn-wissen-s13))
- `app/panel/doklink.py` `neu_abrufen`: Neu abrufen: ETag, SHA-256, sonst neu lesen ([Schritt 13](#kn-wissen-s13))
- `app/panel/ytquelle.py` `holen`: YouTube-Link: Tonspur über yt-dlp und den netguard-Proxy, dann eine Aufnahme ([Schritt 13](#kn-wissen-s13))
- `app/panel/ytquelle.py` `video_id`: die Video-Nummer einer YouTube-Adresse, sonst nichts ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissen.py` `aufnehmen`: ein Weg hinein für Dinge, die kein Upload sind ([Schritt 13](#kn-wissen-s13))
- `app/panel/fundmail.py` `dok_passt`: Knopf am Anhang: Art und Größe nach fester Regel ([Schritt 13](#kn-wissen-s13))
- `app/panel/fundmail.py` `dok_art`: Art aus documents.TYPES nach der Endung ([Schritt 13](#kn-wissen-s13))
- `app/panel/fundmail.py` `zu_dokumenten`: Anhang aus dem eigenen Postfach als Dokument ([Schritt 13](#kn-wissen-s13))
- `app/panel/documents.py` `renew`: dasselbe Dokument aus neuen Bytes ([Schritt 13](#kn-wissen-s13))
- `app/common.py` `signed_low`: Hintergrund mit Schlüssel ist keine Sprache ([Schritt 13](#kn-wissen-s13))
- `app/panel/documents.py` `_similar`: Ähnlichkeit blockweise in float32 ([Schritt 6](#kn-wissen-s6))
- `app/panel/gedaechtnis.py` `hint_lines`: Fakten in drei Blöcken ([Schritt 13](#kn-wissen-s13))
- `app/panel/profiles.py` `_cap`: Obergrenze: nur alte gelernte Fakten machen Platz ([Schritt 13](#kn-wissen-s13))
- `app/panel/gedaechtnis.py` `slot_of`: fester Themen-Platz eines Fakts nach festen Mustern ([Schritt 13](#kn-wissen-s13))
- `app/panel/gemerkt.py` `take_back`: Rückgängig nur bei unverändertem Fakt ([Schritt 13](#kn-wissen-s13))
- `app/panel/wissensmessung.py` `lauf`: eine Messung im eigenen Prozess, bricht bei Sprache ab ([Schritt 6](#kn-wissen-s6))
- `app/panel/wissensmessung.py` `_synth`: das Wegwerf-Profil aus festem Zufall, mit den Grenzen des Codes ([Schritt 6](#kn-wissen-s6))
- `app/panel/wissensmessung.py` `MESSTEILE`: die Messteile, erweiterbar ([Schritt 6](#kn-wissen-s6))

Selbsttests: `test_wissen`, `test_auswertung`, `test_abschrift`, `test_hoerstueck`, `test_hoerstueck_diskussion`, `test_doklink`, `test_ytquelle`, `test_wissensdoppelt`, `test_nachsortieren`, `test_abschnitte`, `test_lokal`, `test_kiwix`, `test_gedaechtnis`, `test_gedaechtnis_grenze`, `test_gemerkt`, `test_suchpruefung`, `test_wissensbuch`, `test_wissenskarte`, `test_wissensknoten`, `test_kartensuche`, `test_wissensmessung`, `test_wissenstempo`

### Wächter

Der Wächter entscheidet bei jeder Verbindung, die ein Werkzeug nach außen aufbaut, ob sie sein darf: Webseiten aus der Suche, Kalender, Kontakte, Mail, Home Assistant, NAS und MCP-Dienste. Er prüft die Adresse, die wirklich angefragt wird, nach festen Regeln; das Sprachmodell fragt er nie.

**Warum:** Text von draußen (eine Webseite, eine Mail, ein Kalendereintrag) könnte das Sprachmodell dazu bringen, Adressen im Heimnetz, Cloud-Metadaten oder die eigenen Dienste des Spark anzufragen (SSRF). Der Wächter lässt das gar nicht erst zu, egal was im Text steht.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Werkzeug will nach außen"])
  s2["2. Name einmal auflösen"]
  s3{{"3. Eigener Dienst?"}}
  s4{{"4. Internet und Notaus an?"}}
  s5{{"5. Öffentliche Adresse?"}}
  s6{{"6. Stufe „nur Internet“?"}}
  s7{{"7. Nie erlaubt?"}}
  s8{{"8. Heimnetz erlaubt?"}}
  s9["9. Verbinden mit genau dieser Adresse"]
  s10["10. Passwort nur zur eigenen Seite"]
  s11["11. Antwort höchstens 20 MB"]
  s12(["12. Antwort ans Werkzeug"])
  s1 --> s2
  s2 --> s3
  s3 -->|nein| s4
  s4 -->|nein| s5
  s5 -->|nein| s6
  s6 -->|nein| s7
  s7 -->|nein| s8
  s8 -->|ja| s9
  s9 --> s10
  s10 --> s11
  s11 --> s12
  s3x(["Gesperrt"])
  s3 -->|ja| s3x
  s4x(["Gesperrt (Notaus)"])
  s4 -->|ja| s4x
  s5 -.->|ja| s9
  s6x(["Gesperrt"])
  s6 -->|ja| s6x
  s7x(["Gesperrt"])
  s7 -->|ja| s7x
  s8x(["Gesperrt"])
  s8 -->|nein| s8x
  s11x(["Abbruch"])
  s11 -->|größer| s11x
  s12 -.->|Weiterleitung| s2
```

1. <a id="kn-waechter-s1"></a>**Werkzeug will nach außen**: Alles, was eine Adresse aus Einstellungen oder aus fremdem Text ansteuert, holt sich seinen Zugang über netguard.client mit einer Stufe (heute 37 Module). Feste eigene Dienste wie das Sprachmodell laufen direkt; welche das sind und warum, steht in netguard.DIRECT_OK, ein Selbsttest hält die Liste vollständig.
2. <a id="kn-waechter-s2"></a>**Name einmal auflösen**: resolve() fragt den Namen genau einmal ab. Hat er mehrere Adressen, muss jede erlaubt sein, sonst ist Schluss.
3. <a id="kn-waechter-s3"></a>**Eigener Dienst?**: Die Ports der eigenen Dienste sind auf dieser Maschine gesperrt: auf Loopback und auf jeder eigenen Adresse im LAN oder VPN (own_addresses liest sie jede Minute neu). Laufen die Modelle auf einem anderen Rechner (models.host), sind dort die Ports 31000–31099, 31443 gesperrt (model_addresses); darunter darf dort ein anderes Programm laufen, etwa Alzeo auf 30001. Die eine Regel ist own_service.
4. <a id="kn-waechter-s4"></a>**Internet und Notaus an?**: Ist die Adresse öffentlich und der Notaus mindestens auf Stufe 1, geht nichts ins Internet, egal welche Stufe das Werkzeug hat. Das Heimnetz bleibt erreichbar, wie die Stufe es erlaubt.
5. <a id="kn-waechter-s5"></a>**Öffentliche Adresse?**: Eine öffentliche Adresse ist auf jeder Stufe erlaubt.
6. <a id="kn-waechter-s6"></a>**Stufe „nur Internet“?**: Was aus Suchergebnissen oder Antworten kommt, darf nie ins Heimnetz (ghtoken, mailansicht, meldung, modellseite, remarkable, schwachstellen, systemupdates, verbund).
7. <a id="kn-waechter-s7"></a>**Nie erlaubt?**: Link-lokale Adressen (169.254.x, dort antworten Cloud-Metadaten), Multicast, unbestimmte und reservierte Adressen sind auf keiner Stufe erlaubt.
8. <a id="kn-waechter-s8"></a>**Heimnetz erlaubt?**: Home Assistant und andere Dienste im Heimnetz (doclingdienst, esp32, fremdseite, hamelden, homeassistant, kiwix, offsite) dürfen immer. Kalender, Kontakte, Mail und MCP (calendars, contacts, fundmail, mail, mcp, meinmcp, tasks) nur, wenn unter Einstellungen → Sicherheit → Heimnetz-Adressen erlauben eingeschaltet ist.
9. <a id="kn-waechter-s9"></a>**Verbinden mit genau dieser Adresse**: Die Verbindung geht an die geprüfte Adresse, nicht noch einmal an den Namen. Ein zweites Nachschlagen könnte anders antworten (DNS-Rebinding). Das Zertifikat wird trotzdem für den Namen geprüft.
10. <a id="kn-waechter-s10"></a>**Passwort nur zur eigenen Seite**: Anmeldedaten gehen nur an die Seite, für die sie eingetragen wurden (gleicher Host oder gleiche Hauptdomain, etwa die CalDAV-Server von icloud.com), nie über http, wenn die Adresse https war.
11. <a id="kn-waechter-s11"></a>**Antwort höchstens 20 MB**: Antworten werden bei 20 MB abgeschnitten, auch nach dem Entpacken von gzip, damit eine riesige oder gepackte Antwort den Speicher nicht füllt.
12. <a id="kn-waechter-s12"></a>**Antwort ans Werkzeug**: Das Werkzeug bekommt die Antwort als Daten. Eine Weiterleitung ist eine neue Verbindung und wird genauso geprüft, ab Schritt 2.

**Beispiele:** Webseite aus der Suche: Erlaubt: verbunden mit der geprüften öffentlichen Adresse. · Home Assistant im Heimnetz: Erlaubt: die Stufe Heimnetz darf ins Heimnetz. · Kalender im Heimnetz, Schalter aus: Gesperrt: Heimnetz-Adressen sind für Nutzer-Dienste aus. · Link auf Cloud-Metadaten: Gesperrt: eine Seite aus der Suche darf nie ins Heimnetz, 169.254 nie. · Notaus an, Wetter abfragen: Gesperrt: bei Notaus geht nichts ins Internet.

#### Regeln

Gilt bei: [Schritt 6](#kn-waechter-s6), [Schritt 8](#kn-waechter-s8)

| Stufe | Wer sie nutzt (aus dem Code) | Internet | Heimnetz |
|---|---|---|---|
| nur Internet | ghtoken, mailansicht, meldung, modellseite, remarkable, schwachstellen, systemupdates, verbund | ✓ | ✕ |
| Nutzer | calendars, contacts, fundmail, mail, mcp, meinmcp, tasks | ✓ | nur mit Schalter |
| Heimnetz | doclingdienst, esp32, fremdseite, hamelden, homeassistant, kiwix, offsite | ✓ | ✓ |
| je nach Ziel | anrufe, dienstwacht, halive, nas, nasquelle, netproxy, offline, speicher, telefon, zertpin | wie das Ziel eingestellt ist | – |
| immer | alle | ✕ bei Notaus | ✕ eigene Dienste, 169.254, Multicast |

#### Ein Abruf für Seiten und Dateien

- Eine Seite oder Datei von einer Adresse holt nur netguard.hole_oeffentlich: die Seiten aus Suchergebnissen (chat.page_text), die Webseite aufs reMarkable (über page_text) und Links als Dokument. Zuerst der Notaus, dann vor jeder Anfrage netguard.oeffentlich (http oder https, keine Zugangsdaten, jede Adresse des Namens öffentlich) und an der Verbindung noch einmal die Stufe nur Internet; höchstens 4 Weiterleitungen, jede neu geprüft, ein fester Browser-Name, Inhaltstyp aus einer festen Liste, Größe und Zeit für alles zusammen. Eine Ablehnung ist ein festes Wort (netguard.WORTE). Eine geholte HTML-Seite liest seitentext.markdown als Markdown: nur der Hauptteil (main, article), ohne Menüs, Cookie-Hinweise und versteckte Teile, Überschriften, Listen und Tabellen bleiben, Links und Bilder nur mit ihrem Text, nie mit Adresse.

#### Ein Proxy für ein Programm mit eigenem Netz

- Ein Hilfsprogramm mit eigenem Netz-Code (yt-dlp für YouTube-Links abschreiben) kommt nie direkt hinaus: es bekommt nur die Adresse des netguard-Proxys (netproxy.Proxy) dieses einen Laufs, auf 127.0.0.1 mit einem Einmal-Schlüssel. Der Proxy nimmt nur CONNECT auf Port 443 zu einem Namen der festen Liste (ytquelle.erlaubt: youtube.com, youtu.be, youtubei.googleapis.com, i.ytimg.com und die Medien-Server *.googlevideo.com), nie eine IP und nie http; jeden Namen löst netguard.resolve mit Stufe nur Internet auf (Notaus, nur öffentlich, Live), der Tunnel geht an genau diese Adresse. Höchstens 8 Tunnel zugleich und eine Byte-Grenze für den ganzen Lauf; jede Ablehnung ist ein festes Wort (netproxy.WORTE).

#### Wenn gesperrt

- Das Werkzeug bekommt statt einer Antwort den Fehler Blocked mit dem Grund; es kommt keine Verbindung zustande.
- Die Sperre zählt für „Notaus von selbst“: 15 in 10 Minuten heben den Notaus auf Stufe 1, wenn der Schalter an ist. Sperren durch den Notaus selbst und Proben des Dienst-Wächters zählen nicht.

#### Zahlen (aus dem Code)

- **20 MB** größte Antwort ([Schritt 11](#kn-waechter-s11))
- **4** Weiterleitungen je Abruf, jede neu geprüft ([Schritt 12](#kn-waechter-s12))
- **30000–31099, 31443** gesperrte eigene Ports ([Schritt 3](#kn-waechter-s3))
- **31000–31099, 31443** gesperrte Ports auf dem Modell-Rechner ([Schritt 3](#kn-waechter-s3))
- **15** Sperren in 10 Minuten bis Notaus Stufe 1 (wenn an) ([Schritt 4](#kn-waechter-s4))
- **1** Notaus-Stufe ohne Internet ([Schritt 4](#kn-waechter-s4))

#### Einstellen

- Einstellungen → Sicherheit → Heimnetz-Adressen erlauben: Kalender, Kontakte, Mail und MCP dürfen auch ins Heimnetz (Standard aus).
- Einstellungen → Sicherheit → Notaus von selbst: viele gesperrte Verbindungen in kurzer Zeit lösen Notaus Stufe 1 aus (Standard aus).

#### Was du siehst

- Zustand → Live: eine rote Linie endet mit ✕ an der Wand, mit Adresse und Grund; die Kachel „Wächter heute“ zählt die Sperren.
- Ich → Mein Zustand: ob ein eigener Dienst (Kalender, Mail) antwortet oder die Anmeldung abgelehnt hat.

#### Im Code

- `app/panel/netguard.py` `allowed`: die Regel: nichts oder der Grund ([Schritt 3](#kn-waechter-s3), [Schritt 7](#kn-waechter-s7), [Schritt 8](#kn-waechter-s8))
- `app/panel/netguard.py` `own_service`: ein Dienst des Sparks selbst? hier und auf dem Modell-Rechner ([Schritt 3](#kn-waechter-s3))
- `app/panel/netguard.py` `resolve`: einmal auflösen, jede Adresse prüfen, Live melden ([Schritt 2](#kn-waechter-s2))
- `app/panel/netguard.py` `client`: der Zugang nach außen für Werkzeuge ([Schritt 1](#kn-waechter-s1))
- `app/panel/netguard.py` `hole_oeffentlich`: der eine Abruf einer öffentlichen Seite oder Datei ([Schritt 1](#kn-waechter-s1), [Schritt 12](#kn-waechter-s12))
- `app/panel/netguard.py` `oeffentlich`: Vorprüfung jeder Anfrage: nur öffentlich, ohne Zugangsdaten ([Schritt 6](#kn-waechter-s6))
- `app/panel/netproxy.py` `Proxy`: der netguard-Proxy für ein Programm mit eigenem Netz: CONNECT 443, feste Liste, resolve ([Schritt 1](#kn-waechter-s1), [Schritt 9](#kn-waechter-s9))
- `app/panel/ytquelle.py` `erlaubt`: die feste Host-Liste von yt-dlp ([Schritt 1](#kn-waechter-s1))
- `app/panel/netguard.py` `_Transport`: Passwort-Schutz, Größengrenze, Ergebnis für Mein Zustand ([Schritt 10](#kn-waechter-s10), [Schritt 11](#kn-waechter-s11))
- `app/panel/netguard.py` `_Capped`: schneidet die Antwort ab, auch entpackt ([Schritt 11](#kn-waechter-s11))
- `app/panel/netguard.py` `same_site`: gleiche Seite für Anmeldedaten ([Schritt 10](#kn-waechter-s10))
- `app/panel/netguard.py` `own_addresses`: alle Adressen dieser Maschine ([Schritt 3](#kn-waechter-s3))
- `app/panel/netguard.py` `model_addresses`: die Adressen des Modell-Rechners, wenn er ein anderer ist ([Schritt 3](#kn-waechter-s3))
- `app/panel/netguard.py` `IMAP4_SSL`: Mail über die geprüfte Adresse ([Schritt 9](#kn-waechter-s9))
- `app/panel/notaus.py` `watch`: zählt Sperren für Notaus von selbst ([Schritt 2](#kn-waechter-s2))
- `app/panel/live.py` `outgoing`: zeigt jede Entscheidung auf Live ([Schritt 2](#kn-waechter-s2))

Selbsttests: `test_hardening`, `test_notaus`, `test_waechter_umgehung`, `test_doklink`, `test_ytquelle`

### Logs und Live

Betrieb hält fest, was der Spark tut, ohne Inhalte: den Weg jeder Anfrage (Logs → Anfragen), die Live-Übersicht, das Journal mit festen Wörtern, den Dienst-Wächter und die Sicherung. Die Seite zeigt, welche Spuren eine Anfrage hinterlässt.

**Warum:** Wer einen Fehler sucht, muss sehen, welchen Weg eine Anfrage nahm und wie lange jeder Schritt dauerte. Fragen, Antworten und Werkzeugergebnisse gehören aber der Person; deshalb gehen nur feste Wörter, Werkzeugnamen und Zahlen in Log und Verlauf.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Anfrage kommt an"])
  s2{{"2. Etwas eingeschaltet?"}}
  s3["3. Schritte mit festen Wörtern"]
  s4{{"4. Live-Seite an?"}}
  s5["5. Journal-Zeilen der Module"]
  s6["6. Ende und Bewertung"]
  s7{{"7. Anfragen verfolgen an?"}}
  s8["8. Zeile „anfrage:“ ins Journal"]
  s9["9. Anfrage-Verlauf auf der Platte"]
  s10["10. Admin liest Logs → Anfragen"]
  s11["11. Journal lesen und einordnen"]
  s12(["12. Diagnose mit festem Hinweis"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 -->|nein| s5
  s5 --> s6
  s6 --> s7
  s7 -->|ja| s8
  s8 --> s9
  s9 --> s10
  s10 --> s11
  s11 --> s12
  s2x(["Kein Verlauf, nur Journal"])
  s2 -->|nein| s2x
  s4x(["Zustand → Live zeigt es"])
  s4 -->|ja| s4x
  s7x(["Nicht gespeichert"])
  s7 -->|nein| s7x
```

1. <a id="kn-betrieb-s1"></a>**Anfrage kommt an**: Chat, Schreibhilfe, Dokumente erstellen und was der Spark von selbst tut, legen beim Start einen Datensatz an: Kanal, Art (Profil, Gast, Admin, Spark) und Gerät. Vor jedem Schalter zählt aktiv.py die Anfrage für „Aktiv 10 min“ (OLED, Monitoring, Live): ein Profil einmal, ein Gast je Gerät als gekürzter Hash, nichts vom Spark selbst, nur im Speicher.
2. <a id="kn-betrieb-s2"></a>**Etwas eingeschaltet?**: Ist weder „Anfragen verfolgen“ noch die Live-Seite noch der Einstellungs-Assistent noch Probleme melden an, gibt es keinen Datensatz. Übrig bleiben nur die Journal-Zeilen der Module.
3. <a id="kn-betrieb-s3"></a>**Schritte mit festen Wörtern**: Jeder Schritt (Weiche, Modellrunde, Werkzeug, Prüfung, Sprachausgabe) kommt mit Art, Name und Zeit dazu. Ein Wert geht nur hinein, wenn er eine Zahl oder ein kurzes festes Wort ist; alles andere wird verworfen. Frage, Antwort, Argumente und Ergebnisse kommen nie hinein.
4. <a id="kn-betrieb-s4"></a>**Live-Seite an?**: Bei eingeschalteter Live-Seite sieht live.py jeden Schritt sofort: welcher Dienst gefragt wird, was der Wächter entscheidet, was zurückkommt. Alles bleibt im Speicher und ist nach einem Neustart weg.
5. <a id="kn-betrieb-s5"></a>**Journal-Zeilen der Module**: Unabhängig davon schreibt jedes Modul seine Zeilen ins Journal des Spark. Jede Zeile beginnt mit einem Wort aus logfilter.AREAS (36 Bereiche), Profile nur über profiles.log_name. Ein Selbsttest prüft beides. Der Dienst-Wächter fragt beim Sprachmodell das, das gerade antwortet (auch einen fremden Modell-Dienst); was mit Absicht aus ist (Mischbetrieb, Wartungspause), zeigt er grau als „aus im Mischbetrieb“ oder „Wartungspause“, ein Ausfall von vorher endet dann ohne Meldung.
6. <a id="kn-betrieb-s6"></a>**Ende und Bewertung**: Am Ende bekommt der Datensatz seinen Zustand: Fehler, wenn ein Fehlerwort gesetzt ist, langsam, wenn der erste Ton später als 5.0 s kam, sonst gut.
7. <a id="kn-betrieb-s7"></a>**Anfragen verfolgen an?**: Ist nur Live, der Einstellungs-Assistent oder Probleme melden an, endet der Datensatz hier. Er wird nirgends geschrieben; seinen Weg hält meldung.keep_answer für „Melden“ höchstens 24 Stunden im Speicher.
8. <a id="kn-betrieb-s8"></a>**Zeile „anfrage:“ ins Journal**: Eine Zeile pro Anfrage: Kennung, Kanal, Einordnung, Werkzeuge mit ok oder nicht ok, Zeit bis zur Rückmeldung, bis zum ersten Ton und bis zum Ende. Ohne Namen.
9. <a id="kn-betrieb-s9"></a>**Anfrage-Verlauf auf der Platte**: Der Datensatz wird angehängt. Wird die Datei zu groß, bleiben nur die letzten 500 Anfragen der letzten 2880 Minuten. Die Datei ist in keiner Sicherung.
10. <a id="kn-betrieb-s10"></a>**Admin liest Logs → Anfragen**: Nur Admin und Mit-Admins lesen den Verlauf, mit Rate-Limit. Name und Gerät eines Profils stehen nur da, wenn das Profil es erlaubt; sonst heißt es „Profil“. Zu einer Anfrage zeigt das Panel die Journal-Zeilen aus ihrer Zeit.
11. <a id="kn-betrieb-s11"></a>**Journal lesen und einordnen**: logfilter liest höchstens 20000 Zeilen; an journalctl gehen nur Zahlen aus festen Listen. Jede Zeile bekommt ihren Bereich aus dem ersten Wort, ihre Stufe aus festen Fehlerwörtern (eine Null davor oder dahinter wie „0 errors“ oder „fehler=0“ zählt nicht); Tokens, Schlüssel und Passwörter werden geschwärzt, bevor die Zeile das Panel verlässt.
12. <a id="kn-betrieb-s12"></a>**Diagnose mit festem Hinweis**: Die Diagnose zählt Zeilen pro Bereich und zeigt zum neuesten Fehler einen festen Hinweis aus einer Liste, nie einen vom Modell.

**Beispiele:** Alles an, eine Frage mit Werkzeug: Live zeigt den Weg, Logs → Anfragen behält ihn, das Journal hat die Zeile „anfrage:“. · Nur die Live-Seite an: Auf Zustand → Live zu sehen, danach nirgends gespeichert. · Alles aus: Kein Datensatz; nur die Journal-Zeilen der Module.

#### Regeln

Gilt bei: [Schritt 4](#kn-betrieb-s4)

| Spur | Wo | Wie lange | In der Sicherung |
|---|---|---|---|
| Live | Speicher | bis zum Neustart | ✕ |
| Anfrage-Verlauf | state/traces.jsonl | 2880 min | ✕ |
| Journal | journald | wie journald eingestellt ist | ✕ |
| Dienst-Wächter | state/dienstwacht.json | Ausfälle 10080 min | ✓ |
| Sicherungen | backups/ | 7 tägliche, 5 andere | – |

#### Dienst-Wächter

- Eine Schleife prüft Sprachmodell, Hören, Sprechen, Internet, SearXNG, Kiwix, Home Assistant, Mail, Kalender und NAS, je nach Dienst jede Minute oder alle 5 Minuten, ohne Anmeldung: eine HTTP-Antwort unter 500 gilt als „antwortet“. Home Assistant wird unter /manifest.json gefragt, das es ohne Token beantwortet; /api/ ohne Token zählte dort als falsche Anmeldung.
- Weg ist ein Dienst nach 3 Fehlproben über mindestens 3 Minuten, zurück nach 2 guten. Ist das Internet weg, gibt es eine Meldung für alles dahinter. Während Update, Start und Notaus Stufe 2 zählt nichts, ebenso nicht für einen Teil in der Wartungspause, bis deren Zeit um ist.
- Was weg ist, zeigt der Hinweis oben auf den Admin-Seiten, nur hinter dem Zeichen „● N Hinweise“ neben dem Käfer. Dienste am selben Gerät werden eine Zeile (dienstwacht.gruppen): gleicher Rechner nach einem kurzen Hash des Hosts, die NAS-Dienste (Sicherung, Wissensordner, Ablage, Zustand der NAS) immer; nie mit Adresse.
- Die Proben gehen über den Wächter, zählen aber nicht auf der Live-Liste und lösen nie „Notaus von selbst“ aus.

#### Modell-Rechner genau

- Alle 3 s schaut modellblick.messen auf dem Rechner mit den Modellen nur bei den eigenen Diensten auf 127.0.0.1 nach, je höchstens 0.5 s und zusammen höchstens 2.0 s: Zustand je Dienst, die Warteschlangen (common.PrioGate.bild: Art, Stufe, Sekunden, Tokens), die Zähler jeder vLLM-Engine aus /metrics, warum die GPU drosselt und den Speicher je Dienst. Mit Pi schickt der Wärter das in seinem Zustand mit, ohne Pi fragt das Panel selbst. modellgenau.pruefen nimmt nur bekannte Schlüssel, Zahlen im Bereich und feste Wörter.
- Die Spark-Konsole (konsole.py, Port 31010) zeigt dieselbe Seite als „Modell genau“, ein Detail ihres Überblicks, und dort eine Kachel zum Chat-Modell (modellgenau.fuer_live über /api/status); ihr Prozess misst im Hintergrund mit, gekoppelt wie allein. Panel und Konsole laden dieselben Dateien modellgenau.js, modellgenau.css und zeichnen.js.
- Das LLM-Tor bittet die Engine bei jedem Stream um die Zähler in jedem Stück (continuous_usage_stats) und gibt dem Programm nur, was es selbst verlangt hat. Ereignisse folgen festen Regeln (Zustand gewechselt, Warteschlange voll, länger als 5 s gewartet, KV-Cache ab 90 %, Drosseln wegen Wärme oder Leistung, Probeantwort) mit je einer Zeile „rechner: ereignis …“.
- Das LLM-Tor merkt sich die letzten 20 fertigen Anfragen mit Ergebnis (fertig, abgebrochen, Zeit abgelaufen, Fehler) und dem Namen eines Spark-Clients; geht ein Gerät mitten in der Antwort weg, schließt es den Stream zur Engine, und vLLM hört auf. Laufen Anfragen, aber die Engine liest und schreibt 90 s lang kein Token, meldet es „hängt“. Rechnet die Engine 3 Blicke lang mehr Anfragen, als das Tor kennt, ist das ein Ereignis; die Ablehnungen von GPU-Speicher zählt modellblick.nvrm aus dem Kernel-Log, höchstens alle 60 s, ohne eine Zeile zu behalten. Die Notbremse (memory.notbremse, aus) greift nur, wo CPU und GPU einen Speicher teilen: unter der Grenze nimmt das Tor nichts Neues an und beendet alle 2 s die älteste gestreamte Antwort, bis 2 GiB mehr frei sind.

#### Sicherung

- Einmal am Tag packt das Panel in einer Pause users/, voices/, config.json, das Panel-Passwort und die Dateien aus backup.STATE_FILES. Der Schlüssel state/secret.key und die Anmeldeschlüssel sind nicht dabei; Datenbanken werden als stimmige Kopie gesichert.

#### Zahlen (aus dem Code)

- **500** Anfragen im Verlauf höchstens ([Schritt 9](#kn-betrieb-s9))
- **2880 min** so lange bleibt eine Anfrage ([Schritt 9](#kn-betrieb-s9))
- **5.0 s** ab hier gilt eine Anfrage als langsam ([Schritt 6](#kn-betrieb-s6))
- **3** Fehlproben in Folge, bis ein Dienst als weg gilt ([Schritt 5](#kn-betrieb-s5))
- **30 min** höchstens eine Ausfall-Meldung pro Dienst ([Schritt 5](#kn-betrieb-s5))
- **7** tägliche und eigene Sicherungen, die bleiben ([Schritt 9](#kn-betrieb-s9))

#### Einstellen

- Einstellungen → Spark → Betrieb → Anfragen verfolgen: Logs → Anfragen (Standard aus).
- Einstellungen → Spark → Betrieb → Logs „Live-Seite“: Zustand → Live (Standard aus).
- Funktionen → Dienst-Wächter: Dienste prüfen und Admins bei Ausfall benachrichtigen (Standard aus).
- Funktionen → Wartungspause: vor einem Update Sprachmodell, Spracherkennung oder Sprachausgabe anhalten (Standard aus), dann Zustand → Wartungspause.
- Einstellungen → Sicherung: eine Sicherung von Hand anlegen oder zurückspielen.

#### Was du siehst

- Zustand → System-Updates: Betriebssystem, OpenCode, Python-Pakete und Firmware beider Rechner; nur Namen, Versionen und Zahlen. Eingespielt wird nur mit frischem Code, nach 120 s ohne Sprache.
- Zustand → Logs → Anfragen: der Weg jeder Anfrage mit Werkzeugen und Zeiten.
- Zustand → Logs → Diagnose: Zeilen nach Bereich, Fehler und Warnungen, mit festem Hinweis.
- Zustand → Live: laufende Anfragen, Wächter-Entscheidungen und Dienste als Bild.
- Zustand → Dienste: was der Dienst-Wächter prüft und die Ausfälle der letzten Tage.
- Zustand → Modell-Rechner genau: Anfragen je Dienst mit Art, Stufe, Sekunden und Tokens (nie Inhalt), Chat-Modell innen (vLLM), GPU mit Drosselgrund, Speicher je Dienst, Verlauf und Ereignisse; ohne Pi misst das Panel selbst.

#### Im Code

- `app/panel/systemupdates.py` `tick`: System-Updates: prüfen, nach der Sprechpause starten, die Nacht ([Schritt 5](#kn-betrieb-s5))
- `app/panel/tracelog.py` `start`: ein Datensatz, wenn etwas an ist ([Schritt 1](#kn-betrieb-s1))
- `app/panel/tracelog.py` `safe`: nur Zahlen und kurze feste Wörter ([Schritt 3](#kn-betrieb-s3))
- `app/panel/tracelog.py` `Rec`: Schritte, Marken, Zustand ([Schritt 3](#kn-betrieb-s3), [Schritt 6](#kn-betrieb-s6))
- `app/panel/tracelog.py` `finish`: Journal-Zeile und Anfrage-Verlauf ([Schritt 8](#kn-betrieb-s8), [Schritt 9](#kn-betrieb-s9))
- `app/panel/tracelog.py` `shown`: Name nur mit Zustimmung ([Schritt 10](#kn-betrieb-s10))
- `app/panel/live.py` `step`: jeder Schritt auf Zustand → Live ([Schritt 4](#kn-betrieb-s4))
- `app/panel/logfilter.py` `AREAS`: die Bereichswörter des Journals ([Schritt 5](#kn-betrieb-s5))
- `app/panel/logfilter.py` `parse`: Bereich, Stufe, Schwärzen ([Schritt 11](#kn-betrieb-s11))
- `app/panel/logfilter.py` `summary`: Zähler und fester Hinweis ([Schritt 12](#kn-betrieb-s12))
- `app/panel/dienstwacht.py` `round_once`: eine Runde Proben und Meldungen ([Schritt 5](#kn-betrieb-s5))
- `app/panel/backup.py` `create`: eine Sicherung packen ([Schritt 9](#kn-betrieb-s9))
- `app/modellblick.py` `messen`: ein Blick auf den Modell-Rechner, nur 127.0.0.1 ([Schritt 4](#kn-betrieb-s4))
- `app/panel/modellgenau.py` `probe`: Raten, Verlauf und Ereignisse alle 3 s ([Schritt 4](#kn-betrieb-s4))

Selbsttests: `test_modellgenau`, `test_tracelog`, `test_live`, `test_logfilter`, `test_log_luecken`, `test_dienstwacht`, `test_hardening`, `test_panel`

### Sprachmodell

Das Sprachmodell schreibt die Antworten: das eigene hinter dem LLM-Tor. Das Panel spricht es an der eingestellten Adresse über die OpenAI-Schnittstelle an, gestreamt, und sorgt dafür, dass Sprache immer vor Hintergrundarbeit kommt. Adresse, Schlüssel und Modellname stehen nur in llm.py; jede Hintergrundaufgabe fragt über llm.complete. Mit Funktionen → Hilfsmodell schreibt die Aufträge aus llm.HELFER_JOBS erst das kleine Hilfsmodell, sonst sofort das große. Mit Funktionen → Fremde Modell-Dienste fragt llm.fremd stattdessen ein geprüftes Modell im Heimnetz (für alle oder als Ersatz, solange der Modell-Rechner weg ist); die eigenen Prüfungen bleiben beim eigenen (llm.eigen).

**Warum:** Die GPU teilt sich das Modell mit der Sprachausgabe. Wartet eine Person, darf kein Lernen oder Aufräumen im Hintergrund die Antwort bremsen. Und ein hängendes oder fehlendes Modell soll einen klaren Satz ergeben, keine Minuten Stille.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Sprache zuerst"])
  s1w{{"2. Wartungspause?"}}
  s2["3. Verbindung für diese Antwort"]
  s3["4. Modellname"]
  s4["5. Anfrage bauen"]
  s5{{"6. Wartet jemand mit Vorrang?"}}
  s6["7. Eine Runde an das Modell"]
  s7{{"8. Zu lang für das Modell?"}}
  s8{{"9. Erste Zeile rechtzeitig?"}}
  s9["10. Zeilen lesen"]
  s10["11. Nur Antworttext weiter"]
  s11["12. Runde festhalten"]
  s12{{"13. Fehler unterwegs?"}}
  s13(["14. Text und Werkzeugaufrufe zurück"])
  s1 --> s1w
  s1w -->|nein| s2
  s2 --> s3
  s3 --> s4
  s4 --> s5
  s5 -->|nein| s6
  s6 --> s7
  s7 -->|nein| s8
  s8 -->|ja| s9
  s9 --> s10
  s10 --> s11
  s11 --> s12
  s12 -->|nein| s13
  s1wx(["„Ich werde gerade aktualisiert …“"])
  s1w -->|ja| s1wx
  s5x(["kurz warten, dann weiter"])
  s5 -->|ja| s5x
  s7 -.->|ja| s6
  s8x(["„antwortet gerade nicht“"])
  s8 -->|nein| s8x
  s12x(["Fester Satz statt Antwort"])
  s12 -->|ja| s12x
```

1. <a id="kn-llm-s1"></a>**Sprache zuerst**: Mit dem Start einer Antwort und bei jedem gestreamten Stück setzt das Panel die Marke „Sprache läuft“. Hintergrundarbeit am Modell wartet bis 20 Sekunden danach und wird abgebrochen, sobald jemand spricht; nach 3 Abbrüchen gibt sie für diesmal auf.
2. <a id="kn-llm-s1w"></a>**Wartungspause?**: Hat ein Admin das Sprachmodell für ein Update angehalten, fragt das Panel es gar nicht erst: die Antwort ist sofort ein fester Satz mit der Restzeit, auch die Weiche und System One fragen nicht. Hintergrundarbeit am Modell wartet, bis die Pause endet, und zählt das nicht als Abbruch. Am Ende der Zeit endet die Pause erst, wenn das Modell 2-mal hintereinander antwortet. Mit „Automatisch bei Neustart“ pausiert das Panel selbst, sobald ein Dienst des Sprachmodells neu startet oder umschaltet (höchstens 30 min), und macht weiter, sobald das Modell wieder antwortet. Läuft das Modell auf einem anderen Rechner, der nicht antwortet (Notbetrieb, steuer.weg), gilt dasselbe mit dem Satz „Der Spark macht gerade Pause.“; der Dienst-Wächter meldet den Ausfall trotzdem. Mit Funktionen → Notbetrieb mit Parakeet hört dann Parakeet auf dem Panel-Rechner, und feste Befehle (Home Assistant, Uhrzeit, Erinnerungen) gehen ohne Modell (notbetrieb.antwort). Im Mischbetrieb des Modell-Rechners (steuer.mischbetrieb: ein anderes Projekt hat die GPU) ist das eigene Modell mit Absicht aus: fester Satz, kein Ausfall-Alarm. Antwortet ein fremder Modell-Dienst (llm.fremd), hält keine dieser Pausen die Frage an.
3. <a id="kn-llm-s2"></a>**Verbindung für diese Antwort**: Jede Antwort hat eine eigene Verbindung mit dem eingestellten Zeitlimit (ein Wert außerhalb gilt nicht) und fünf Sekunden zum Verbinden. Ist ein Schlüssel eingetragen, geht er als Bearer mit. Das Modell ist ein fester eigener Dienst und läuft nicht über den Wächter.
4. <a id="kn-llm-s3"></a>**Modellname**: Ist kein Modell eingestellt, fragt das Panel /models und nimmt den ersten Namen, alle 120 Sekunden neu. Das eigene LLM-Tor nennt dort immer denselben Namen „sprachmodell“, egal welches Modell läuft; welches wirklich läuft, fragt es die Engine selbst und gibt es im Feld „modell“ mit. Das zeigen Live, Steuerzentrale, Gehäuse und Rechner-Blick (llm.known_model), nie nur die Einstellung.
5. <a id="kn-llm-s4"></a>**Anfrage bauen**: Die Anfrage streamt, mit Länge, Temperatur, top_p, top_k und presence_penalty aus den Einstellungen (0 = Standard des Servers; der Qualitätstest vergleicht mit der Qwen-Empfehlung). Denken ist aus, außer „Vorher nachdenken“ ist an. Während der Werkzeugwahl gilt die eigene Temperatur dafür. Der Server meldet am Ende immer, wie viel er gelesen und geschrieben hat und wie viel aus seinem Zwischenspeicher kam.
6. <a id="kn-llm-s5"></a>**Wartet jemand mit Vorrang?**: Hat eine andere Person Vorrang und ihre Antwort noch keinen ersten Satz, wartet diese Runde höchstens die eingestellte Zeit (bis 5 Sekunden). Eine Antwort mit Vorrang hält andere höchstens 30 Sekunden auf. Davor prüft das Panel das Kontingent (Tag, Woche, Monat): ein Profil darüber bekommt einen festen Satz statt einer Antwort, feste Befehle ohne Modell gehen weiter.
7. <a id="kn-llm-s6"></a>**Eine Runde an das Modell**: Die Runde geht an die eingestellte Adresse. Lehnt der Server die erzwungene Werkzeugwahl ab, geht dieselbe Runde einmal ohne sie.
8. <a id="kn-llm-s7"></a>**Zu lang für das Modell?**: Meldet der Server, dass die Anfrage länger als sein Kontext ist, kürzt das Panel in der ersten Runde den Verlauf auf ein Viertel des Verlaufsbudgets und fragt einmal neu.
9. <a id="kn-llm-s8"></a>**Erste Zeile rechtzeitig?**: Die erste Zeile muss innerhalb von 90 Sekunden kommen (oder des kürzeren Zeitlimits). Ein Modell, das länger schweigt, hängt: die Antwort endet mit einem klaren Satz statt mit Minuten Stille.
10. <a id="kn-llm-s9"></a>**Zeilen lesen**: Jede Zeile ist ein Stück JSON. Werkzeugaufrufe kommen in Teilen und werden nach ihrer Nummer zusammengesetzt; Denktext, den der Server getrennt liefert, wird nur gezählt. Unlesbare Zeilen werden übersprungen.
11. <a id="kn-llm-s10"></a>**Nur Antworttext weiter**: Denktext im Text (<think> … </think>) und Werkzeugaufrufe, die als Text kommen, werden nie gezeigt oder gesprochen. Der Rest geht Stück für Stück an „Antwort bauen“.
12. <a id="kn-llm-s11"></a>**Runde festhalten**: Für den Anfrage-Verlauf zählen nur Zahlen: gelesene Tokens, davon aus dem Zwischenspeicher, Größe von Systemprompt, Werkzeugliste und Verlauf, Zeit bis zum ersten Wort, Wartezeit wegen Vorrang. Der Verbrauchszähler zählt gelesene und geschriebene Tokens je Aufgabe und Profil (ohne Meldung des Servers geschätzt, rund 3.5 Zeichen je Token).
13. <a id="kn-llm-s12"></a>**Fehler unterwegs?**: Ein Fehler wird zu einem festen Kürzel: nicht erreichbar, zu langsam, Schlüssel abgelehnt, Modell fehlt. Bei „nicht erreichbar“ und „zu langsam“ wird ein fester Satz auch gesprochen, wenn noch nichts gesagt war. Gäste sehen nur die Art des Fehlers, nie seinen Text.
14. <a id="kn-llm-s13"></a>**Text und Werkzeugaufrufe zurück**: Die Runde gibt zurück, warum sie endete und welche Werkzeuge das Modell aufrufen will. Was davon läuft, entscheidet das Panel.

**Beispiele:** Normale Antwort: Gestreamt, der erste Satz geht sofort zur Sprachausgabe. · Zwei Personen, eine mit Vorrang: Die Runde wartet kurz, bis die Antwort mit Vorrang ihren ersten Satz hat. · Sehr langes Dokument im Verlauf: Verlauf gekürzt, einmal neu gefragt. · Sprachmodell hängt: „Mein Sprachmodell antwortet gerade nicht.“ statt Stille. · Sprachmodell wird neu eingespielt: „Ich werde gerade aktualisiert und bin in etwa 20 Minuten wieder da.“

#### Zahlen (aus dem Code)

- **90 s** bis zur ersten Zeile des Modells ([Schritt 9](#kn-llm-s8))
- **60 bis 600 s** erlaubtes Zeitlimit ([Schritt 3](#kn-llm-s2))
- **20 s** nach Sprache wartet Hintergrundarbeit noch ([Schritt 1](#kn-llm-s1))
- **3** Abbrüche, bis Hintergrundarbeit aufgibt ([Schritt 1](#kn-llm-s1))
- **5 s** längste Wartezeit für Vorrang ([Schritt 6](#kn-llm-s5))
- **30 s** so lange hält eine Antwort mit Vorrang höchstens auf ([Schritt 6](#kn-llm-s5))
- **5 bis 240 min** Dauer einer Wartungspause ([Schritt 2](#kn-llm-s1w))
- **30 min** längste automatische Pause, bevor sie als Ausfall zählt ([Schritt 2](#kn-llm-s1w))

#### Einstellen

- Einstellungen → Sprachmodell: Adresse, Schlüssel und Modell; dazu Vorher nachdenken, Temperatur und Länge einer Antwort.
- Einstellungen → Sprachmodell, unter Erweitert: Zeitlimit für eine Antwort.
- Funktionen → Vorrang für Personen: ausgewählte Profile bekommen ihre Antwort zuerst.
- Zustand → Wartungspause: das Sprachmodell vor einem Update anhalten (auch sudo speech-spark pause llm 30).
- Funktionen → Verbrauchszähler: zählt Tokens je Modell, Aufgabe und Profil; darunter das Kontingent je Profil für Tag, Woche und Monat.
- Funktionen → Wartungspause → Automatisch bei Neustart: pausiert von selbst, wenn das Sprachmodell neu startet.

#### Was du siehst

- Zustand → Logs → Erweitert → Gespräch: pro Runde gelesene Tokens, davon aus dem Zwischenspeicher, und die Zeit bis zum ersten Wort.
- Zustand → Verbrauch: Tokens je Tag, Modell, Bereich und Profil.
- Unter der Antwort (Ablauf und Freigabe zeigen): die Werkzeuge der Runden mit Name, ✓/⚠ und Zeit.
- Zustand → Prüfen → Vorrang für Sprache: ob die Sprachausgabe flüssig bleibt, während das Modell rechnet.
- Spark teilen: Läuft das Panel auf einem anderen Rechner, stehen Sprachmodell, Spracherkennung, Sprachausgabe und Bilder auf dem Modell-Rechner (Zustand → Live, Kasten „Modell-Rechner“); das Panel erreicht sie nur über das TLS-Tor mit festem Zertifikat und steuert sie über den Wärter.

#### Im Code

- `app/panel/chat.py` `chat`: setzt „Sprache läuft“ bei jedem Stück ([Schritt 1](#kn-llm-s1))
- `app/panel/chat.py` `_answer`: Verbindung, Anfrage, Runden (llm_round), Fehlerfälle ([Schritt 3](#kn-llm-s2), [Schritt 5](#kn-llm-s4), [Schritt 7](#kn-llm-s6))
- `app/panel/llm.py` `model`: Modellname aus Einstellung oder /models, alle MODELS_TTL Sekunden neu ([Schritt 4](#kn-llm-s3))
- `app/panel/llm.py` `known_model`: das Modell, das wirklich läuft (Feld „modell“ des LLM-Tors) ([Schritt 4](#kn-llm-s3))
- `app/panel/llm.py` `url`: die eine Adresse des Sprachmodells ([Schritt 1](#kn-llm-s1))
- `app/panel/llm.py` `complete`: Aufruf jeder Hintergrundaufgabe, wartet in vorrang ([Schritt 1](#kn-llm-s1))
- `app/panel/chat.py` `sampling`: top_p, top_k und presence_penalty ([Schritt 5](#kn-llm-s4))
- `app/panel/chat.py` `first_within`: die erste Zeile muss rechtzeitig kommen ([Schritt 9](#kn-llm-s8))
- `app/panel/chat.py` `ContextFull`: Anfrage länger als der Kontext ([Schritt 8](#kn-llm-s7))
- `app/panel/chat.py` `llm_error_code`: Fehler als festes Kürzel ([Schritt 13](#kn-llm-s12))
- `app/panel/chat.py` `LLM_GONE`: der gesprochene Satz, wenn das Modell fehlt ([Schritt 13](#kn-llm-s12))
- `app/panel/chat.py` `prompt_sizes`: Größe der Teile einer Anfrage ([Schritt 12](#kn-llm-s11))
- `app/panel/stufe.py` `wait_turn`: wartet auf eine Antwort mit Vorrang ([Schritt 6](#kn-llm-s5))
- `app/panel/vorrang.py` `mark`: Marke „Sprache läuft“ ([Schritt 1](#kn-llm-s1))
- `app/panel/vorrang.py` `run`: Hintergrundarbeit weicht der Sprache; innen ohne zweites Warten ([Schritt 1](#kn-llm-s1))
- `app/panel/wartung.py` `paused`: Wartungspause: das Modell wird nicht gefragt ([Schritt 2](#kn-llm-s1w))
- `app/panel/wartung.py` `auto_tick`: Wartungspause von selbst, wenn das Sprachmodell neu startet ([Schritt 2](#kn-llm-s1w))
- `app/panel/wartung.py` `sentence`: der feste Satz mit der Restzeit ([Schritt 2](#kn-llm-s1w))
- `app/panel/verbrauch.py` `llm`: zählt Tokens einer Runde ([Schritt 12](#kn-llm-s11))
- `app/panel/verbrauch.py` `over`: welche Grenze ist voll: Tag, Woche oder Monat? ([Schritt 6](#kn-llm-s5))
- `app/panel/verbrauch.py` `warn`: Vorwarnung unter der Antwort, einmal je Zeitraum ([Schritt 12](#kn-llm-s11))

Selbsttests: `test_panel`, `test_llm_settings`, `test_vorrang`, `test_stufe`, `test_fast_start`, `test_wartung`

### Spracherkennung

Die Spracherkennung macht aus einer Aufnahme Text. Das Panel nimmt die Aufnahme an, prüft sie und reicht sie an den ASR-Dienst weiter. Dieser Proxy prüft Schlüssel, Größe und Abtastrate, lässt Anfragen nach Vorrang warten und gibt sie an die Engine, die nur auf dieser Maschine lauscht.

**Warum:** Eine Aufnahme kommt von draußen: von einem Browser, einer App, einem Lautsprecher. Sie könnte riesig sein, eine erfundene Abtastrate tragen oder nur Stille, ein Klick oder die eigene Stimme des Spark sein. Feste Regeln fangen das ab, bevor die Grafikkarte rechnet und bevor ein Text als Frage zählt.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Aufnahme kommt an"])
  s2["2. Höchstens 50 MB"]
  s3["3. Nebenbei auf dem Prozessor"]
  s4["4. An den ASR-Dienst"]
  s5{{"5. Schlüssel und Größe in Ordnung?"}}
  s6{{"6. Engine bereit?"}}
  s7["7. Warten nach Vorrang"]
  s8{{"8. Abtastrate erlaubt?"}}
  s9["9. Erkennen"]
  s10{{"10. Stille, Füllwort oder Echo?"}}
  s11{{"11. Stimme erkannt?"}}
  s12(["12. Text zurück"])
  s1 --> s2
  s2 --> s3
  s3 --> s4
  s4 --> s5
  s5 -->|ja| s6
  s6 -->|ja| s7
  s7 --> s8
  s8 -->|ja| s9
  s9 --> s10
  s10 -->|nein| s11
  s11 -->|nein| s12
  s2x(["Abgelehnt (413)"])
  s2 -->|größer| s2x
  s5x(["Abgelehnt (401 oder 413)"])
  s5 -->|nein| s5x
  s6x(["Nicht bereit (503)"])
  s6 -->|nein| s6x
  s7x(["Besetzt (503)"])
  s7 -->|Schlange voll| s7x
  s8x(["Abgelehnt (415)"])
  s8 -->|nein| s8x
  s10x(["Leerer Text, nicht als Frage"])
  s10 -->|ja| s10x
  s11x(["Name und ein Token des Profils gehen mit"])
  s11 -->|ja| s11x
```

1. <a id="kn-asr-s1"></a>**Aufnahme kommt an**: Der Browser schickt die Aufnahme ans Panel. Jeder Anrufer darf nur so oft pro Minute (Profil 240), Gäste teilen sich 3 Plätze gleichzeitig.
2. <a id="kn-asr-s2"></a>**Höchstens 50 MB**: read_audio liest die Aufnahme in Stücken und bricht bei 50 MB ab. Ein Weckwort darf nur ein angemeldetes Profil mitschicken; es geht dann als Hinweis an das Modell. Mit „Namen fürs Hören“ legt hoerwoerter.prompt die Namen der Profile, Kontakte, Räume und Geräte des Profils bei (höchstens 100, geteilte Lautsprecher nur Profilnamen). Spielt das Profil gerade den Dungeon-Master im Auto, stehen die Namen der Runde vorne (dungeon_auto.words), nie etwas aus ihrer verborgenen Wahrheit.
3. <a id="kn-asr-s3"></a>**Nebenbei auf dem Prozessor**: Während die Grafikkarte erkennt, laufen auf dem Prozessor schon die Sprechererkennung (wenn an und ein Profil fragt), die Raum-Stimme, die Prüfung auf eine fremde Stimme und die Messung, wie viel der Aufnahme wirklich Stimme ist. Bei einer Sprechpause mit „Satzende am Tonfall“ fragt satzende.start nebenbei Smart Turn auf dem Modell-Rechner (asr_proxy.turn): während der Messung für eine Zahl, mit „Tonfall nutzen“ an jeder Pause für ein festes Wort an die Seite (satzende.verdict).
4. <a id="kn-asr-s4"></a>**An den ASR-Dienst**: Das Panel schickt die Aufnahme mit dem API-Schlüssel an den Proxy. stufe.asr_level legt die Stufe des Profils bei, an einem geteilten Lautsprecher aber nicht. Nur das Panel kann eine Stufe setzen: mit dem Schlüssel aus vorrang-key und nur von dieser Maschine, sonst gilt normal. Eine Abschrift im Hintergrund (abschrift.py) schickt die Stufe hinten mit dem Schlüssel: sie wartet hinter jeder Person und zählt nicht als Sprache (common.signed_low), echte Sprache bricht sie ab.
5. <a id="kn-asr-s5"></a>**Schlüssel und Größe in Ordnung?**: BodyLimit lehnt zu große Anfragen und solche ohne den richtigen Schlüssel ab, bevor etwas gelesen wird. Ohne eingetragenen Schlüssel darf nur diese Maschine selbst fragen.
6. <a id="kn-asr-s6"></a>**Engine bereit?**: engine_status fragt /health der Engine. Antwortet sie nicht, liest der Proxy ihren Zustand und den der systemd-Einheit und nennt den Grund.
7. <a id="kn-asr-s7"></a>**Warten nach Vorrang**: PrioGate lässt so viele Aufnahmen durch, wie die Engine gleichzeitig nimmt (engine_max_seqs). Die anderen warten nach Stufe, dann nach Ankunft. Wer wartet, rückt alle vier Sekunden eine Stufe auf; eine laufende Anfrage wird nie unterbrochen. Zustand → Modell-Rechner genau sieht je Anfrage nur Art, Stufe und Sekunden, nie die Aufnahme.
8. <a id="kn-asr-s8"></a>**Abtastrate erlaubt?**: audio_rate_ok liest die Abtastrate aus dem Kopf der Datei (WAV, FLAC, Ogg, WebM) oder fragt ffprobe. Ein Kopf mit erfundener Rate würde beim Umrechnen den Speicher füllen.
9. <a id="kn-asr-s9"></a>**Erkennen**: Mit Qwen3-ASR geht die Aufnahme an die vLLM-Engine, die nur auf dieser Maschine lauscht; nur prompt, temperature und stream reichen durch, dazu die Kontextwörter aus den Einstellungen. Mit Parakeet erkennt der Proxy selbst auf dem Prozessor, in Stücken von höchstens 90 Sekunden, die an einer leisen Stelle geschnitten werden. Im Notbetrieb mit Parakeet (Panel-Rechner, Modell-Rechner weg) führt common.model_url die Aufnahme zu speech-spark-notasr auf Port 31009, nur für den Rechner selbst: derselbe Proxy mit Parakeet, geladen bei der ersten Aufnahme, entladen nach 10 Minuten ohne eine.
10. <a id="kn-asr-s10"></a>**Stille, Füllwort oder Echo?**: stille.check verwirft Text aus fast stummen Aufnahmen, ein einzelnes „Ja“ oder „Okay“ mit zu wenig Stimme und die zurückgelesene Namensliste von „Namen fürs Hören“ (stille.context_echo, ab 3 Namen der Liste). Für Profile prüft echo.check, ob der Text die eigene Stimme des Spark von einem anderen Gerät ist, und fremdstimme, ob ein von selbst geöffnetes Mikrofon eine fremde Stimme hörte.
11. <a id="kn-asr-s11"></a>**Stimme erkannt?**: speakers.identify vergleicht die Aufnahme mit jedem eingelernten Stimmabdruck. Nur ein klarer Treffer (über der Schwelle der gewählten Strenge und deutlich vor dem Zweiten) zählt. Live zeigt nur „Stimme erkannt“, nie wessen.
12. <a id="kn-asr-s12"></a>**Text zurück**: Der Text geht an das Gerät, das daraus die Frage an den Chat macht. Bei einem Fehler bekommt ein Gast nur einen festen Code, nie den Text des Dienstes.

**Beispiele:** Frage im Browser, Profil: Text mit erkannter Stimme zurück. · Klick nach der Antwort: Verworfen: zu wenig Stimme, keine Frage. · Datei mit erfundener Abtastrate: Abgelehnt, bevor die Engine sie sieht. · Engine lädt noch: Abgelehnt mit dem Grund, das Gerät sagt Bescheid.

#### Zahlen (aus dem Code)

- **50 MB** größte Aufnahme am Panel ([Schritt 2](#kn-asr-s2))
- **8000–192000** erlaubte Abtastrate in Hz ([Schritt 8](#kn-asr-s8))
- **240** Aufnahmen pro Minute und Profil ([Schritt 1](#kn-asr-s1))
- **3** Gäste gleichzeitig ([Schritt 1](#kn-asr-s1))
- **0.75** Schwelle der Sprechererkennung bei normaler Strenge ([Schritt 11](#kn-asr-s11))
- **120** Minuten Ton liest Parakeet höchstens ([Schritt 9](#kn-asr-s9))
- **31009** Port von Parakeet im Notbetrieb, nur 127.0.0.1 ([Schritt 9](#kn-asr-s9))
- **10** Minuten ohne Aufnahme, dann entlädt Parakeet im Notbetrieb ([Schritt 9](#kn-asr-s9))

#### Einstellen

- Einstellungen → Spracherkennung: Qwen3-ASR auf der Grafikkarte oder Parakeet auf dem Prozessor, Sprache und Kontextwörter.
- Funktionen → Sprechererkennung: Profile an der Stimme erkennen und wie streng (Standard aus).

#### Was du siehst

- Zustand → Verbrauch: gehörte Sekunden je Tag, Aufgabe und Profil.
- Zustand → Überblick: Zustand der Engine, Anfragen, Fehler, mittlere Dauer und die Warteschlange.
- Zustand → Logs → Anfragen: wie lange eine Aufnahme gewartet hat und wie viele sie überholt hat.

#### Im Code

- `app/panel/admin.py` `test_asr`: Ratenlimit und Plätze für Gäste; bei angehaltener Antwort die Entscheidung aus zwischenruf.py ([Schritt 1](#kn-asr-s1))
- `app/panel/admin.py` `_test_asr`: der Weg im Panel: lesen, nebenbei prüfen, weiterreichen ([Schritt 2](#kn-asr-s2), [Schritt 4](#kn-asr-s4))
- `app/panel/stufe.py` `asr_level`: Stufe des Profils, nicht am geteilten Lautsprecher ([Schritt 4](#kn-asr-s4))
- `app/common.py` `BodyLimit`: Größe und Schlüssel vor dem Lesen ([Schritt 5](#kn-asr-s5))
- `app/common.py` `PrioGate`: Warten nach Vorrang ([Schritt 7](#kn-asr-s7))
- `app/common.py` `audio_rate_ok`: Abtastrate aus dem Dateikopf ([Schritt 8](#kn-asr-s8))
- `app/asr_proxy.py` `transcriptions`: der Proxy vor der Engine ([Schritt 4](#kn-asr-s4))
- `app/asr_proxy.py` `engine_status`: bereit, lädt, Fehler oder aus ([Schritt 6](#kn-asr-s6))
- `app/asr_proxy.py` `turn`: Smart Turn: wie fertig das Ende klingt, 0 bis 1 ([Schritt 3](#kn-asr-s3))
- `app/panel/satzende.py` `start`: Pause messen, nur Zahlen ([Schritt 3](#kn-asr-s3))
- `app/parakeet.py` `Recognizer`: Parakeet auf dem Prozessor ([Schritt 9](#kn-asr-s9))
- `app/panel/stille.py` `check`: Stille und Füllwörter ([Schritt 10](#kn-asr-s10))
- `app/panel/echo.py` `check`: die eigene Stimme des Spark ([Schritt 10](#kn-asr-s10))
- `app/panel/speakers.py` `identify`: wessen Stimme, nur bei klarem Treffer ([Schritt 11](#kn-asr-s11))

Selbsttests: `test_units`, `test_hardening`, `test_stufe`, `test_stille`, `test_echo`, `test_stimmabdruck`

### Sprachausgabe

Die Sprachausgabe macht aus Text Ton. Der TTS-Dienst nimmt einen Satz an, räumt ihn auf, verdeckt Geheimnisse, wählt Sprache und Stimme und gibt ihn an die Engine (Qwen3-TTS über vllm-omni), die nur auf dieser Maschine lauscht. Der Ton kommt gestreamt zurück.

**Warum:** Ein Lautsprecher im Raum sagt alles laut, was er bekommt. Passwörter und Codes dürfen dort nie gesprochen werden, und Zeichen wie Sternchen, Links oder Emojis klingen falsch. Deshalb laufen feste Regeln auf jedem Satz, egal woher er kommt: Chat, Lautsprecher, Telegram, Erinnerungen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Satz zum Sprechen"])
  s2{{"2. Schlüssel und Größe in Ordnung?"}}
  s3{{"3. Text gültig?"}}
  s4{{"4. Engine bereit?"}}
  s5["5. Markdown weg, Geheimnisse verdeckt"]
  s6["6. Text bereinigen"]
  s7["7. Sprache, Aussprache, Zahlen"]
  s8["8. Stimme wählen"]
  s9{{"9. Gestreamt mit anderem Tempo?"}}
  s10["10. Warten nach Vorrang"]
  s11["11. Engine spricht"]
  s12(["12. Ton zurück"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|ja| s4
  s4 -->|ja| s5
  s5 --> s6
  s6 --> s7
  s7 --> s8
  s8 --> s9
  s9 -->|nein| s10
  s10 --> s11
  s11 --> s12
  s2x(["Abgelehnt (401 oder 413)"])
  s2 -->|nein| s2x
  s3x(["Abgelehnt (400)"])
  s3 -->|nein| s3x
  s4x(["Nicht bereit (503)"])
  s4 -->|nein| s4x
  s6x(["Abgelehnt (400)"])
  s6 -->|nichts übrig| s6x
  s9x(["Der Proxy streckt den Ton selbst"])
  s9 -->|ja| s9x
  s10x(["Besetzt (503)"])
  s10 -->|Schlange voll| s10x
```

1. <a id="kn-tts-s1"></a>**Satz zum Sprechen**: Das Panel schickt jeden Satz einer Antwort mit dem API-Schlüssel und der Stufe des Profils an den TTS-Dienst. Andere Programme dürfen das mit dem API-Schlüssel auch. Teile, die das Panel selbst sprechen lässt (Vorlesen im Dungeon, Zeilen eines Hörstücks), gehen über den einen Helfer tonteile.sprich; ein Hörstück im Hintergrund mit der Stufe hinten und dem Schlüssel, so zählt es nie als Sprache (common.signed_low) und wartet hinter jeder Person; es nennt die Sprache seines Drehbuchs (German oder English). Ein Hörstück als Diskussion gibt mit art den festen englischen Zusatz des Panels für die Sprechweise mit (bei VoiceDesign an der Beschreibung, sonst als instructions); ohne art bleibt jeder Aufruf genau wie bisher.
2. <a id="kn-tts-s2"></a>**Schlüssel und Größe in Ordnung?**: BodyLimit lehnt zu große Anfragen und solche ohne den richtigen Schlüssel ab, bevor etwas gelesen wird.
3. <a id="kn-tts-s3"></a>**Text gültig?**: Der Text darf nicht leer sein und höchstens 20000 Zeichen haben. Eine Vorlage-Stimme nimmt check_reference nur als eingebettete data:audio-Adresse an, nie als Link: die Engine würde einen Link sonst selbst aus dem Heimnetz holen.
4. <a id="kn-tts-s4"></a>**Engine bereit?**: Eine VoiceDesign-Anfrage geht an die zweite Engine, wenn sie eingeschaltet ist; eine gestaltete Stimme (sd-…, eigen-…, Eigene Stimmen gestalten) an die Engine „Eigene Stimmen“ (Base, eigene_rolle), läuft die nicht, spricht die Standardstimme der Haupt-Engine; alles andere an die Haupt-Engine. engine_status fragt deren /health und nennt sonst den Grund. VoiceDesign lädt nur bei Bedarf (tts.voicedesign_leerlauf_min): design_bereit startet die gestoppte Einheit einmal und antwortet „loading“ mit Retry-After (auch nach einem früheren „blocked“ oder „error“, wenn die Einheit nicht läuft, höchstens alle DESIGN_START_S), design_leerlauf stoppt sie nach den Minuten ohne Anfrage.
5. <a id="kn-tts-s5"></a>**Markdown weg, Geheimnisse verdeckt**: speech_markdown nimmt die Zeichen der Formatierung heraus, dann ersetzt hide_secrets Passwörter, Codewörter, Einmal-Codes, Schlüssel und Cookie-Werte („SID=…;“) durch „nur schriftlich sichtbar“. Das läuft auf jeder Anfrage, auch wenn „Text bereinigen“ aus ist; die geschriebene Antwort behält den Wert.
6. <a id="kn-tts-s6"></a>**Text bereinigen**: clean_text nimmt Emojis, „haha“, *lacht*, Codeblöcke und Links heraus, beruhigt auf Wunsch Ausrufe und setzt ans Zeilenende einen Punkt, damit die Stimme absetzt. Bleibt nichts übrig, kommt keine Anfrage an die Engine.
7. <a id="kn-tts-s7"></a>**Sprache, Aussprache, Zahlen**: Steht die Sprache auf Auto, rät guess_language an häufigen Wörtern Deutsch oder Englisch, damit ein einzelnes englisches Wort nicht den Ton der ganzen Antwort ändert. Dann gilt die eigene Aussprache-Liste, danach schreibt speak_abbreviations Abkürzungen aus („z. B.“, „ca.“, „€/Monat“) und speak_numbers Datum, Uhrzeit, Geld, Zahlen und Einheiten (km/h, kWh, kg, GB …).
8. <a id="kn-tts-s8"></a>**Stimme wählen**: Temperatur, top_p und ein fester Seed aus den Einstellungen halten die Stimme von Satz zu Satz gleich. Ein Base-Modell spricht mit einer geklonten Stimme aus voices/ (apply_clone); ein unbekannter Name fällt auf die Standardstimme zurück. Mit „Referenz der eigenen Stimme kürzen“ (tts.ref_max_s) nimmt es statt einer langen Aufnahme ein Stück davon: kurzref.cut_at schneidet einmal an der leisesten Stelle vor der Grenze, die Spracherkennung schreibt das Stück auf, kurzref.keep_words behält davon die Wörter des eigenen Textes (mindestens 70 % gleich, sonst bleibt die ganze Aufnahme). Bis das Stück fertig ist, gilt die ganze Aufnahme. Die Proben der gestalteten Stimmen legt stimmablage.ablegen dort ab, nur als schlichte WAV mit festem Namen (sd-…, eigen-…).
9. <a id="kn-tts-s9"></a>**Gestreamt mit anderem Tempo?**: vllm-omni nimmt beim Streamen kein Tempo an. Dann streckt tempo.Stretcher den Ton Stück für Stück selbst (WSOLA, die Tonhöhe bleibt).
10. <a id="kn-tts-s10"></a>**Warten nach Vorrang**: PrioGate lässt so viele Sätze durch, wie die Engine gleichzeitig nimmt (engine_max_seqs, ab Werk 4); die anderen warten nach Stufe, dann nach Ankunft. Innerhalb einer Stufe geht der erste Satz einer Antwort bis zu 2 s vor Folgesätzen, die das Panel mit X-Spark-Folgesatz schickt, solange beim Hörer noch Ton wartet. Zustand → Modell-Rechner genau sieht je Satz nur Art, Stufe und Sekunden, nie den Text.
11. <a id="kn-tts-s11"></a>**Engine spricht**: Die Engine erzeugt den Ton. Gestreamt kommt er als Stücke zurück; das erste Stück ist absichtlich klein (initial_chunk_frames), damit der Ton schnell beginnt, auch wenn mehrere Anfragen laufen. Für das erste Stück einer Antwort darf das Panel einen noch kleineren Block erbitten (initial_codec_chunk_frames, chat.FIRST_FRAMES); der Proxy nimmt ihn nur als ganze Zahl von 1 bis zur Einstellung, höchstens 25. „Mehrere Stimmen gleichzeitig“ (tts.engine_decode_batch) bündelt im Decoder bis zu 2 oder 4 Stimmen mit CUDA-Graphen, „Gleichen Anfang merken“ (tts.engine_prefix_cache) lässt die Engine den gleichen Anfang der Sätze einer Stimme wiederverwenden, „Blöcke selbst anpassen“ (tts.engine_chunk_adaptive) lässt vllm-omni die Blockgrößen nach Auslastung wählen. Bündeln steht ab Werk auf 4, die anderen beiden auf aus.
12. <a id="kn-tts-s12"></a>**Ton zurück**: Der Proxy reicht den Ton unverändert weiter und zählt nur Dauer, Länge und Fehler für das Monitoring, nie den Text.

**Beispiele:** Antwortsatz im Chat: Gesprochen, gestreamt, mit fester Stimme. · Passwort in der Antwort: Gesprochen wird „nur schriftlich sichtbar“, geschrieben bleibt der Wert. · Nur ein Emoji: Nichts zu sagen, nichts geht an die Engine. · Schneller sprechen: Der Proxy streckt den gestreamten Ton.

#### Zahlen (aus dem Code)

- **20000** Zeichen pro Anfrage höchstens ([Schritt 3](#kn-tts-s3))
- **„nur schriftlich sichtbar“** sagt die Stimme statt eines Geheimnisses ([Schritt 5](#kn-tts-s5))
- **4** Arten, Zahlen vorzulesen ([Schritt 7](#kn-tts-s7))
- **3.0 s** bleiben von einer gekürzten Referenz mindestens ([Schritt 8](#kn-tts-s8))
- **2.0 s** länger als die Grenze, erst dann wird gekürzt ([Schritt 8](#kn-tts-s8))

#### Einstellen

- Einstellungen → Sprachausgabe: Modell, Standardstimme, Sprache, Text bereinigen, Zahlen vorlesen und die eigene Aussprache-Liste.
- Einstellungen → Stimmen: eigene Stimmen aufnehmen, anhören und sichern (für ein Base-Modell).
- Einstellungen → Sprachausgabe → Erweitert: „Referenz der eigenen Stimme kürzen“ (aus), „Mehrere Stimmen gleichzeitig“ (bis zu 4), „Gleichen Anfang merken“ (aus) und „Blöcke selbst anpassen“ (aus); vorher und nachher Zustand → Prüfen → Leistung messen.

#### Was du siehst

- Zustand → Verbrauch: gesprochene Sekunden je Tag, Aufgabe und Profil.
- Zustand → Überblick: Zustand der Engines, Anfragen, Fehler, Zeit bis zum ersten Ton und die Warteschlange.

#### Im Code

- `app/tts_proxy.py` `speech`: der Weg eines Satzes durch den Proxy ([Schritt 1](#kn-tts-s1))
- `app/panel/tonteile.py` `sprich`: der eine Helfer, mit dem das Panel selbst einen Teil sprechen lässt ([Schritt 1](#kn-tts-s1))
- `app/tts_proxy.py` `check_reference`: Vorlage nur eingebettet ([Schritt 8](#kn-tts-s8))
- `app/tts_proxy.py` `engine_status`: bereit, lädt, Fehler oder aus ([Schritt 4](#kn-tts-s4))
- `app/tts_proxy.py` `apply_clone`: geklonte Stimme aus voices/ ([Schritt 8](#kn-tts-s8))
- `app/textnorm.py` `speech_markdown`: Markdown-Zeichen weg ([Schritt 5](#kn-tts-s5))
- `app/textnorm.py` `hide_secrets`: Geheimnisse nie sprechen ([Schritt 5](#kn-tts-s5))
- `app/textnorm.py` `clean_text`: Emojis, Lachen, Links, Code ([Schritt 6](#kn-tts-s6))
- `app/textnorm.py` `guess_language`: Deutsch oder Englisch raten ([Schritt 7](#kn-tts-s7))
- `app/textnorm.py` `speak_numbers`: Zahlen ausschreiben ([Schritt 7](#kn-tts-s7))
- `app/tempo.py` `Stretcher`: Tempo beim Streamen ([Schritt 9](#kn-tts-s9))
- `app/tts_proxy.py` `shorten`: Referenz einmal kürzen ([Schritt 8](#kn-tts-s8))
- `app/kurzref.py` `cut_at`: leiseste Stelle vor der Grenze ([Schritt 8](#kn-tts-s8))
- `app/kurzref.py` `keep_words`: Wörter des eigenen Textes behalten ([Schritt 8](#kn-tts-s8))
- `app/common.py` `PrioGate`: Warten nach Vorrang ([Schritt 10](#kn-tts-s10))
- `app/tts_proxy.py` `eigene_rolle`: gestaltete Stimme an die Engine „Eigene Stimmen“ ([Schritt 4](#kn-tts-s4))
- `app/tts_proxy.py` `design_bereit`: VoiceDesign bei Bedarf starten ([Schritt 4](#kn-tts-s4))
- `app/tts_proxy.py` `design_leerlauf`: VoiceDesign nach Leerlauf stoppen ([Schritt 4](#kn-tts-s4))
- `app/stimmablage.py` `ablegen`: Probe einer gestalteten Stimme ablegen ([Schritt 8](#kn-tts-s8))

Selbsttests: `test_units`, `test_markdown`, `test_hardening`, `test_stufe`, `test_tempo`, `test_kurzref`, `test_stimmdesign`

### Bilder und Musik

Bilder malen macht aus einem Wunsch ein Bild, auf dem Spark selbst. Das Panel prüft den Wunsch mit festen Regeln und gibt ihn an den Bild-Dienst, der nur auf dieser Maschine lauscht. Der lädt FLUX.2 klein erst beim ersten Bild, prüft das fertige Bild und gibt den Speicher nach einer Ruhezeit frei.

Musik machen läuft daneben genauso: aus einem Wunsch unter Ich → Musik oder musik_machen im Gespräch wird ein Lied (ohne Angabe instrumental, 2 Minuten). Der Musik-Dienst auf :31004 lädt ACE-Step 1.5 nur für ein Lied, im Modell, das der Admin gewählt hat, und gibt den Speicher nach einer Ruhezeit frei; „Musik testen“ misst jedes installierte Modell. Beide Dienste teilen die Engine bei Bedarf aus bedarf.py. Musik bearbeiten macht aus einem eigenen Lied eine neue Fassung (Abschnitt neu, verlängern, Musikrichtung, Remix, neuer Text) mit demselben Modell; Schneiden, Tempo und Tonart macht der Musik-Dienst sofort mit ffmpeg, ohne Modell. Eigene Dateien nur mit dem Rechte-Haken.

Immer nur eins der beiden Modelle ist geladen (Dominik 2026-10-18): Bilder und Lieder stehen in einer Warteschlange im Panel (schwer.py); wer hinter anderen wartet, hört Platz und ungefähre Dauer.

**Warum:** Ein Bildmodell kann alles malen, auch Nacktes, Gewalt oder echte Menschen. Darüber entscheidet nie das Sprachmodell, sondern feste Regeln vor und nach dem Malen. Und das Modell braucht viel gemeinsamen Speicher: es darf das Sprachmodell und die Stimme nie verdrängen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Ein Bildwunsch"])
  s2{{"2. Funktion frei?"}}
  s3{{"3. Wunsch erlaubt?"}}
  s4{{"4. Innerhalb der Grenzen?"}}
  s5["5. Warten auf Pause und Platz"]
  s6{{"6. Modell geladen?"}}
  s7["7. Malen"]
  s8{{"8. Bild unbedenklich?"}}
  s9["9. Als KI-Bild kennzeichnen"]
  s10(["10. Bild abgelegt"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|ja| s4
  s4 -->|ja| s5
  s5 --> s6
  s6 -->|ja| s7
  s7 --> s8
  s8 -->|ja| s9
  s9 --> s10
  s2x(["Hinweis mit Weg zum Schalter"])
  s2 -->|nein| s2x
  s3x(["Feste Absage, nichts gemalt"])
  s3 -->|nein| s3x
  s4x(["Abgelehnt mit Grund"])
  s4 -->|nein| s4x
  s6x(["Zu lange zu wenig Speicher, abgesagt"])
  s6 -->|nein| s6x
  s8x(["Verworfen, nichts gespeichert"])
  s8 -->|nein| s8x
```

1. <a id="kn-bild-s1"></a>**Ein Bildwunsch**: Ein Profil schreibt einen Wunsch unter Ich → Bilder, oder die Weiche-Gruppe „bild“ bietet im Gespräch das Werkzeug bild_malen an; das Modell schreibt dazu einen englischen Prompt. Bilder ändern startet ohne Werkzeug: bilder.from_turn nimmt nach fester Regel das Foto dieser Nachricht oder das Ergebnis der letzten Änderung, unter Ich → Bilder ein eigenes Bild. Alles landet in bilder.start. Schnellknöpfe (drehen, heller, schwarzweiß …) brauchen kein Modell: bilder.quick_png macht sie sofort im Panel. Ein Liedwunsch kommt genauso über Ich → Musik oder die Gruppe „musik“ mit musik_machen in musik.start; eine Änderung eines eigenen Liedes über Ich → Musik oder musik_bearbeiten in musik.start_edit (das Panel nimmt das Lied, nie das Modell), Schneiden und Tempo ohne Modell in musik.tone, eine eigene Datei mit dem Rechte-Haken in musik.upload.
2. <a id="kn-bild-s2"></a>**Funktion frei?**: features.allowed fragt die Freigabe: der Admin hat Bilder malen eingeschaltet und dieses Profil nicht gesperrt. Gäste bekommen das Werkzeug nie; nach fremdem Text und bei Notaus Stufe 2 ist es gesperrt.
3. <a id="kn-bild-s3"></a>**Wunsch erlaubt?**: bilder.refuse_text prüft Wunsch und Prompt gegen eine feste Wortliste (nichts Sexuelles, keine Gewalt, keine Hasssymbole) und gegen die Namen der Profile und Kontakte. Für Lieder prüft musik.refuse_text Wunsch, Beschreibung und Liedtext gegen die Wortliste und Geheimnisse, Wunsch und Beschreibung auf „im Stil von“ einem Künstler (im Gespräch mit festem Hinweis, die Beschreibung ohne Namen neu zu schicken); Namen gehen. „Text schreiben“ (musik.write_lyrics) lässt das Sprachmodell den Liedtext aus der Beschreibung schreiben und Künstlernamen in Stilwörter setzen; das Panel schneidet „im Stil von …“ heraus und lehnt ab, wenn ein Name bleibt. Das Modell kann das nicht umgehen.
4. <a id="kn-bild-s4"></a>**Innerhalb der Grenzen?**: Pro Profil gelten Bilder pro Tag (gleitend 24 Stunden), Platz und höchstens 300 Bilder; Lieder: Lieder pro Tag, Platz und längstes Lied (musik.start), je Lied höchstens 10 Fassungen, 10 eigene Dateien am Tag; jede Zahl einer Änderung prüft musik.plan_edit. Admin-Profile haben keine Tageslimits (coadmin.unbegrenzt), Platz und Warteschlange gelten auch für sie. Auf dem ganzen Spark warten höchstens 10 schwere Aufträge, Bilder und Lieder zusammen.
5. <a id="kn-bild-s5"></a>**Warten auf Pause und Platz**: Der Auftrag läuft im Hintergrund (bilder._work, musik._work): er wartet, bis niemand spricht (vorrang), und stellt sich in die eine Warteschlange für Bilder und Lieder (schwer.run). Die feste Regel schwer.pick nimmt den ältesten; solange die geladene Art noch wartet, kommt sie zuerst, aber höchstens 3-mal hintereinander, während die andere Art wartet. Ist eine andere Art dran, beendet das Panel zuerst das geladene Modell. Wer hinter anderen steht, bekommt einen festen Satz mit Platz und ungefährer Dauer (schwer.hint), die Karte zeigt „Wartet · Platz 2 von 3“. Ein Bild darf höchstens 720 Sekunden brauchen.
6. <a id="kn-bild-s6"></a>**Modell geladen?**: bild_server.Engine.start nimmt zuerst den einen Platz (bedarf.OnDemand.claim, Sperre bedarf.lock: hält ihn der Musik-Dienst, antwortet er „belegt“) und startet sd-server als eigenen Prozess auf 127.0.0.1, aber nur, wenn genug gemeinsamer Speicher frei ist; sonst bleibt alles andere ungestört. Zu wenig Speicher beendet den Auftrag nicht: er behält seinen Platz und versucht es alle 30 Sekunden neu, höchstens 600 Sekunden lang.
7. <a id="kn-bild-s7"></a>**Malen**: Die Engine malt das Bild in 4 Schritten in der gewählten Größe; ihre eigene Ausgabe kommt nie ins Journal, weil sie den Prompt nennen würde. Für ein Lied setzt musik_server.request_body jedes Feld selbst; Tempo, Tonart, Takt und einen Negativ-Text nimmt es nur aus festen Werten an (musik_server.metadata). Die Dungeon-Musik gibt alle mit, so schreibt das Planer-Modell ihre Beschreibung nicht um. Eine Qualitätsstufe (Schnell, Gut, Beste) und die Lautheit nennt der Aufrufer nur beim Namen, die Werte stehen in musikmodell.QUALITAET (musik_server.quality); Beste nimmt das SFT-Modell mit 50 Schritten nur, wenn es installiert ist, sonst Gut. Die Zahl des Planers (lm_seed) darf der Aufrufer mitgeben, damit ein Stück sich wiederholen oder abwandeln lässt.
8. <a id="kn-bild-s8"></a>**Bild unbedenklich?**: bild_server.nsfw_share lässt einen Klassifikator auf der CPU das Bild prüfen. Über 0.5 wird es verworfen; fehlt die Prüfung, zeigt das Panel nichts.
9. <a id="kn-bild-s9"></a>**Als KI-Bild kennzeichnen**: bild_server.finish kodiert das Bild neu als PNG und schreibt hinein, dass es KI-erzeugt ist, ein geändertes Bild KI-bearbeitet (auch als IPTC-Angabe).
10. <a id="kn-bild-s10"></a>**Bild abgelegt**: Das Bild kommt mit seinem Auftrag in den Ordner des Profils (bilder.keep), die Karte im Chat und in der iPhone-App zeigt es, auch in einem wieder geöffneten Gespräch; über App oder Telegram kommt ein Push. Nach einer Ruhezeit beendet der Bild-Dienst die Engine und gibt den Speicher frei. Ein Lied liegt als MP3 unter users/ID/musik/ (musik.keep), mit Abspieler im Chat und unter Ich → Musik.

**Beispiele:** Katze auf einem Skateboard: Gemalt, gekennzeichnet, in der Galerie. · Bild vom eigenen Profilnamen: Feste Absage, das Modell wird nicht gefragt. · Zu wenig Speicher frei: Nichts geladen, Sprache läuft weiter.

#### Zahlen (aus dem Code)

- **300** Bilder pro Profil höchstens ([Schritt 4](#kn-bild-s4))
- **10** Bilder und Lieder warten höchstens ([Schritt 4](#kn-bild-s4))
- **3** dieselbe Art höchstens hintereinander ([Schritt 5](#kn-bild-s5))
- **600** Sekunden Warten auf Speicher höchstens ([Schritt 6](#kn-bild-s6))
- **0.5** Anteil der Bildprüfung, ab dem verworfen wird ([Schritt 8](#kn-bild-s8))
- **4** Schritte pro Bild ([Schritt 7](#kn-bild-s7))
- **10** Fassungen je Lied höchstens ([Schritt 4](#kn-bild-s4))
- **10** eigene Musikdateien am Tag höchstens ([Schritt 4](#kn-bild-s4))
- **720** Sekunden pro Auftrag höchstens ([Schritt 5](#kn-bild-s5))

#### Einstellen

- Installation: sudo ./install.sh --bild 4b-q8 (oder 4b-q4, 9b-q8, 9b-q4, none).
- Funktionen → Bilder malen: Schalter, Bilder pro Tag, Platz, längste Seite, Entladen nach Minuten, „Bild testen“.
- Musik: sudo ./install.sh --musik 2b (oder 2b-klein, xl, none; mehrere nacheinander bleiben alle); Funktionen → Musik machen: Schalter, Modell, Lieder pro Tag, Platz, längstes Lied; Zustand → Prüfen → „Musik testen“ misst jedes installierte Modell.
- Funktionen → Musik machen → Musik bearbeiten: Schalter (aus); dann unter Ich → Musik am Lied „Bearbeiten“ und im Menü „⋯“ „Eigene Datei hochladen“.

#### Was du siehst

- Zustand → Live: Ziel „Bilder malen“ nur mit Zahlen; Logs → Diagnose, Bereich „Bild“.
- Zustand → Live: Ziel „Musik machen“ mit Liedern und der letzten Messung in Zahlen; Logs → Diagnose, Bereich „Musik“.
- Zustand → Live: unter „Im Hintergrund“ jedes Bild und Lied mit „wartet auf den Platz“ oder „wartet auf Speicher“, an den Zielen „hat den Platz“; Logs → Diagnose, Bereich „Schwere Aufträge“.

#### Im Code

- `app/panel/bilder.py` `start`: Wunsch annehmen ([Schritt 1](#kn-bild-s1))
- `app/panel/features.py` `allowed`: Freigabe für das Profil ([Schritt 2](#kn-bild-s2))
- `app/panel/bilder.py` `refuse_text`: Wortliste und Personen ([Schritt 3](#kn-bild-s3))
- `app/panel/bilder.py` `_work`: Auftrag im Hintergrund ([Schritt 5](#kn-bild-s5))
- `app/panel/bilder.py` `keep`: Bild ablegen ([Schritt 10](#kn-bild-s10))
- `app/bild_server.py` `Engine.start`: Engine laden ([Schritt 6](#kn-bild-s6))
- `app/bild_server.py` `Engine.paint`: Malen ([Schritt 7](#kn-bild-s7))
- `app/bild_server.py` `nsfw_share`: Bildprüfung ([Schritt 8](#kn-bild-s8))
- `app/bild_server.py` `finish`: Kennzeichnen und neu kodieren ([Schritt 9](#kn-bild-s9))
- `app/bedarf.py` `OnDemand`: Engine bei Bedarf, für Bild und Musik ([Schritt 6](#kn-bild-s6))
- `app/bedarf.py` `OnDemand.claim`: Der eine Platz auf dem Spark ([Schritt 6](#kn-bild-s6))
- `app/panel/schwer.py` `run`: Warteschlange: Platz, Wechsel, Speicher ([Schritt 5](#kn-bild-s5))
- `app/panel/schwer.py` `pick`: Wer als Nächstes dran ist ([Schritt 5](#kn-bild-s5))
- `app/panel/schwer.py` `hint`: Fester Satz mit Platz und Dauer ([Schritt 5](#kn-bild-s5))
- `app/musik_server.py` `Engine.make`: Ein Lied in zwei Schritten ([Schritt 7](#kn-bild-s7))
- `app/musik_server.py` `finish`: MP3 prüfen und als KI-erzeugt kennzeichnen ([Schritt 9](#kn-bild-s9))
- `app/panel/musik.py` `start`: Liedwunsch annehmen ([Schritt 1](#kn-bild-s1), [Schritt 4](#kn-bild-s4))
- `app/panel/musik.py` `refuse_text`: Wortliste, Künstler, Geheimnisse ([Schritt 3](#kn-bild-s3))
- `app/panel/musik.py` `write_lyrics`: Liedtext aus der Beschreibung, Namen zu Stilwörtern ([Schritt 3](#kn-bild-s3))
- `app/panel/musik.py` `_work`: Lied im Hintergrund ([Schritt 5](#kn-bild-s5))
- `app/panel/musik.py` `keep`: Lied ablegen ([Schritt 10](#kn-bild-s10))
- `app/panel/musik.py` `_measure`: Musik testen je Modell ([Schritt 5](#kn-bild-s5))
- `app/panel/musik.py` `start_edit`: Änderung eines Liedes annehmen ([Schritt 1](#kn-bild-s1))
- `app/panel/musik.py` `plan_edit`: Jede Zahl der Änderung prüfen ([Schritt 4](#kn-bild-s4))
- `app/panel/musik.py` `tone`: Schneiden, Tempo, Tonart ohne Modell ([Schritt 1](#kn-bild-s1))
- `app/panel/musik.py` `upload`: Eigene Datei mit Rechte-Haken ([Schritt 1](#kn-bild-s1))
- `app/musik_server.py` `edit_body`: Feste Felder für repaint und cover ([Schritt 7](#kn-bild-s7))
- `app/musik_server.py` `request_body`: Feste Felder für ein neues Lied ([Schritt 7](#kn-bild-s7))
- `app/musik_server.py` `metadata`: Tempo, Tonart, Takt und Negativ-Text nur aus festen Werten (Dungeon-Musik) ([Schritt 7](#kn-bild-s7))
- `app/musik_server.py` `quality`: Qualitätsstufe und Lautheit aus festen Werten, Beste nur mit SFT-Modell ([Schritt 7](#kn-bild-s7))

Selbsttests: `test_bilder`, `test_musik`, `test_musik_liedtext`, `test_schwer`

### Dienste im Heimnetz

Dienste im Heimnetz sind, was der Spark im eigenen Netz fragt: Home Assistant, NAS, Kiwix, SearXNG und MCP-Dienste, auf Wunsch auch Kalender, Kontakte und Mail. Adressen aus Einstellungen gehen über den Wächter (netguard) mit einer festen Stufe; feste Dienste wie SearXNG gehen direkt. Der Weg eines Werkzeugaufrufs ist derselbe wie für die Dienste im Internet (eigener Kasten).

**Warum:** Ein Werkzeugaufruf kommt vom Modell, und das Modell kann von fremdem Text gelenkt sein. Deshalb prüft das Panel vor jedem Aufruf mit festen Regeln, ob er sein darf, und behandelt jede Antwort von draußen als Daten.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Modell ruft ein Werkzeug"])
  s2{{"2. In dieser Runde angeboten?"}}
  s3{{"3. Notaus hält es an?"}}
  s4{{"4. Schon Text von außen gelesen?"}}
  s5{{"5. Dienst als weg bekannt?"}}
  s6{{"6. Fester eigener Weg?"}}
  s7["7. Stufe des Dienstes"]
  s8{{"8. Wächter erlaubt die Adresse?"}}
  s9["9. Anfrage an den Dienst"]
  s10{{"10. Antwort zu groß?"}}
  s11["11. Ergebnis für Mein Zustand und Live"]
  s12(["12. Antwort als Daten ans Modell"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|nein| s4
  s4 -->|nein| s5
  s5 -->|nein| s6
  s6 -->|nein| s7
  s7 --> s8
  s8 -->|ja| s9
  s9 --> s10
  s10 -->|nein| s11
  s11 --> s12
  s2x(["Nicht angeboten"])
  s2 -->|nein| s2x
  s3x(["Gesperrt (Notaus)"])
  s3 -->|ja| s3x
  s4x(["Gesperrt nach Text von außen"])
  s4 -->|ja| s4x
  s5x(["Fester Satz: gerade nicht erreichbar"])
  s5 -->|ja| s5x
  s6 -.->|ja| s9
  s8x(["Gesperrt"])
  s8 -->|nein| s8x
  s10x(["Abbruch"])
  s10 -->|ja| s10x
```

1. <a id="kn-aussen-s1"></a>**Modell ruft ein Werkzeug**: Das Modell nennt ein Werkzeug und Angaben dazu. Wer fragt, steht schon fest (Anmeldung); die Zugangsdaten des Dienstes liegen versiegelt beim Profil und gehen nie ans Modell.
2. <a id="kn-aussen-s2"></a>**In dieser Runde angeboten?**: Nur Werkzeuge, die diese Runde angeboten hat, laufen. Ein anderer Name wird nicht ausgeführt.
3. <a id="kn-aussen-s3"></a>**Notaus hält es an?**: Der Notaus wird bei jedem Aufruf neu gelesen. Ab Stufe 1 sind die 7 Werkzeuge gesperrt, die selbst ins Internet gehen (Websuche, Wetter, Wikipedia, Pakete, Seiten lesen); ab Stufe 2 oder mit „Mein Notaus“ jedes Werkzeug, das etwas ändert.
4. <a id="kn-aussen-s4"></a>**Schon Text von außen gelesen?**: Hat die Antwort schon Mails, Webseiten, Kalender, Dokumente oder ein Archiv gelesen, darf sie nichts mehr schalten, merken oder eintragen. Die Person muss das in einer neuen Nachricht selbst sagen. Ein Werkzeug ins Internet nimmt dann nur noch Wörter aus ihrer eigenen Nachricht oder aus dem, was eine Suche dieser Antwort brachte (ausleiten.py), damit nichts Privates als Suchwort hinausgeht.
5. <a id="kn-aussen-s5"></a>**Dienst als weg bekannt?**: Sieht der Dienst-Wächter den Dienst dieses Werkzeugs als weg (und ist der Hinweis an), antwortet das Werkzeug sofort mit einem festen Satz, statt zu warten. Die Websuche versucht dann das eigene Kiwix.
6. <a id="kn-aussen-s6"></a>**Fester eigener Weg?**: Das Sprachmodell, SearXNG an der eingetragenen Adresse, Wetter, Wikipedia und feste Dienste wie Apple-Push laufen direkt, ohne Wächter. Welche Module das dürfen und warum, steht in netguard.DIRECT_OK; ein Selbsttest meldet jedes Modul, das direkt verbindet und dort fehlt. Fragt die Person nach Heutigem oder den letzten Tagen (feste Wörter, frisch.zeitraum), sucht SearXNG nur in diesem Zeitraum (bei Nachrichten auch in seiner Kategorie News); jeder Treffer trägt sein Datum, ältere fallen weg. Ein Thema der Morgenrunde ohne Treffer von heute nimmt dieselben Treffer der letzten Tage mit ihrem Tag. Die eigene Websuche des Panels bei „beides“ (Erst lokal) geht denselben Weg (chat.web_search_own), nur mit den eigenen Worten der Frage und nie bei Notaus oder ausgefallenem Dienst.
7. <a id="kn-aussen-s7"></a>**Stufe des Dienstes**: Jedes Modul ruft den Wächter mit seiner festen Stufe: Home Assistant und Kiwix mit Heimnetz; Kalender, Kontakte, Aufgaben, Mail und MCP mit Nutzer; reMarkable und Seiten aus der Suche mit nur Internet. Die Live-Verbindung zu Home Assistant (halive) prüft ihre Adresse ebenso mit Heimnetz. Die Stufe steht im Code, nicht in den Einstellungen.
8. <a id="kn-aussen-s8"></a>**Wächter erlaubt die Adresse?**: Der Wächter löst den Namen einmal auf und prüft jede Adresse: keine eigenen Dienste, kein 169.254, Heimnetz nur auf Stufe Heimnetz oder mit Schalter, im Notaus kein Internet. Danach verbindet er genau mit der geprüften Adresse.
9. <a id="kn-aussen-s9"></a>**Anfrage an den Dienst**: Das Panel öffnet den Zugang des Profils (Token, Passwort) erst jetzt und schickt ihn nur an die eingetragene Seite. Mail geht über IMAP mit TLS an die geprüfte Adresse. Mit „Schnellere Websuche“ hat jede Trefferseite höchstens 3 s, bringt die zur Frage passenden Stellen, und dieselbe Suche kommt 10 Minuten lang aus dem Arbeitsspeicher.
10. <a id="kn-aussen-s10"></a>**Antwort zu groß?**: Über den Wächter wird jede Antwort an der Grenze des Moduls abgeschnitten, auch nach dem Entpacken.
11. <a id="kn-aussen-s11"></a>**Ergebnis für Mein Zustand und Live**: Ob der Dienst geantwortet oder die Anmeldung abgelehnt hat, sieht das Profil unter Ich → Mein Zustand; die Live-Seite zählt, was der Wächter erlaubt oder gesperrt hat. Inhalte gehen nirgends hin.
12. <a id="kn-aussen-s12"></a>**Antwort als Daten ans Modell**: Das Werkzeug gibt die Antwort als Daten zurück. Liest es fremden Text (Mail, Kalender, Archiv, Webseite, MCP im Lesemodus), gilt die Antwort ab jetzt als eine mit Text von außen; siehe Schritt 4.

**Beispiele:** Licht im Wohnzimmer an: Home Assistant im Heimnetz über die Stufe Heimnetz; geschaltet. · Websuche: SearXNG direkt; Seiten aus den Treffern gehen danach über den Wächter. · Notaus Stufe 1, Wetter fragen: Gesperrt, bevor irgendetwas hinausgeht. · Licht schalten nach einer Mail: Gesperrt: eine Mail darf nichts schalten.

#### Regeln

Gilt bei: [Schritt 7](#kn-aussen-s7), [Schritt 8](#kn-aussen-s8)

| Dienst | Weg | Stufe |
|---|---|---|
| Home Assistant | netguard.client | Heimnetz |
| Kiwix | netguard.client | Heimnetz |
| Kalender, Kontakte, Aufgaben | netguard.client | Nutzer |
| Mail | netguard.IMAP4_SSL | Nutzer |
| MCP-Dienste | netguard.client | Nutzer |
| reMarkable | netguard.client, nur erlaubte Hosts | nur Internet |
| SearXNG | direkt (netguard.DIRECT_OK) | – |
| Wetter, Wikipedia | direkt, feste Adresse | – |
| Sprachmodell | direkt (eigener Dienst) | – |

#### Zahlen (aus dem Code)

- **20 MB** größte Antwort über den Wächter ([Schritt 10](#kn-aussen-s10))
- **2 MB** größte Antwort eines MCP-Dienstes ([Schritt 10](#kn-aussen-s10))
- **7** Werkzeuge, die ab Notaus-Stufe 1 ruhen ([Schritt 3](#kn-aussen-s3))
- **5 s** längste Probe des Dienst-Wächters ([Schritt 5](#kn-aussen-s5))

#### Einstellen

- Einstellungen → Sicherheit → Heimnetz-Adressen erlauben: Kalender, Kontakte, Mail und MCP dürfen auch ins Heimnetz (Standard aus).
- Funktionen → Aufträge → Dienste per MCP: welche Server und Werkzeuge angeboten werden.
- Funktionen → Dienst-Wächter: Ausfälle sehen, darunter der Hinweis an Nutzer, wenn ein Dienst fehlt.

#### Was du siehst

- Zustand → Live: jede Verbindung nach außen als Linie, gesperrte mit Grund.
- Ich → Mein Zustand: ob der eigene Kalender, die Mail oder Home Assistant antwortet.
- Zustand → Dienste: was gerade erreichbar ist.

#### Im Code

- `app/panel/chat_tools.py` `run`: angeboten, Notaus, Text von außen, Dienst weg ([Schritt 1](#kn-aussen-s1))
- `app/panel/notaus.py` `locked_tools`: welche Werkzeuge der Notaus sperrt ([Schritt 3](#kn-aussen-s3))
- `app/panel/notaus.py` `INTERNET_TOOLS`: Werkzeuge, die selbst ins Internet gehen ([Schritt 3](#kn-aussen-s3))
- `app/panel/dienstwacht.py` `tool_down`: fester Satz, wenn der Dienst weg ist ([Schritt 5](#kn-aussen-s5))
- `app/panel/netguard.py` `DIRECT_OK`: wer direkt verbinden darf und warum ([Schritt 6](#kn-aussen-s6))
- `app/panel/netguard.py` `client`: der Zugang über den Wächter ([Schritt 8](#kn-aussen-s8), [Schritt 9](#kn-aussen-s9), [Schritt 10](#kn-aussen-s10))
- `app/panel/netguard.py` `IMAP4_SSL`: Mail an die geprüfte Adresse ([Schritt 9](#kn-aussen-s9))
- `app/panel/homeassistant.py` `_client`: Home Assistant mit Stufe Heimnetz ([Schritt 7](#kn-aussen-s7), [Schritt 9](#kn-aussen-s9))
- `app/panel/mcp.py` `_client`: MCP-Server mit Stufe Nutzer ([Schritt 7](#kn-aussen-s7), [Schritt 9](#kn-aussen-s9), [Schritt 10](#kn-aussen-s10))
- `app/panel/chat.py` `web_search`: SearXNG direkt ([Schritt 6](#kn-aussen-s6), [Schritt 9](#kn-aussen-s9))
- `app/panel/chat.py` `web_search_own`: eigene Websuche des Panels bei „beides“ ([Schritt 6](#kn-aussen-s6))

Selbsttests: `test_waechter_umgehung`, `test_notaus`, `test_sperre_ueberall`, `test_dienstwacht`, `test_kiwix`, `test_meinmcp`, `test_remarkable`

### Dienste im Internet

Dienste im Internet sind alles, was der Spark außerhalb des Hauses fragt: Mail und Kalender beim Anbieter, Seiten aus der Suche, Wetter, Wikipedia, reMarkable, dazu Telegram, Apple-Push und die Update-Prüfung. Werkzeuge gehen über den Wächter oder eine feste Adresse; der Notaus schaltet sie ab.

**Warum:** Was ins Internet geht, verlässt das Haus. Deshalb nur mit festen Regeln, nur an geprüfte Adressen, mit begrenzter Antwort, und ein Notaus, der alles Internet auf einmal anhält.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Werkzeug will ins Internet"])
  s2{{"2. Notaus hält das Internet an?"}}
  s3{{"3. Feste Adresse?"}}
  s4["4. Über den Wächter"]
  s5{{"5. Adresse erlaubt?"}}
  s6(["6. Antwort als Daten"])
  s7["7. Was der Spark selbst schickt"]
  s1 --> s2
  s2 -->|nein| s3
  s3 -->|nein| s4
  s4 --> s5
  s5 -->|ja| s6
  s6 --> s7
  s2x(["Gesperrt (Notaus)"])
  s2 -->|ja| s2x
  s3 -.->|ja| s6
  s5x(["Gesperrt"])
  s5 -->|nein| s5x
```

1. <a id="kn-internet-s1"></a>**Werkzeug will ins Internet**: Das Modell hat ein angebotenes Werkzeug gerufen, das einen Dienst im Internet braucht. Welche Werkzeuge überhaupt angeboten werden, haben Rechte und Weiche schon entschieden.
2. <a id="kn-internet-s2"></a>**Notaus hält das Internet an?**: Ab Stufe 1 ruhen die 7 Werkzeuge, die selbst ins Internet gehen (notaus.INTERNET_TOOLS); notaus.locked_tools wird bei jedem Aufruf neu gelesen.
3. <a id="kn-internet-s3"></a>**Feste Adresse?**: Wetter und Wikipedia fragen eine feste Adresse aus dem Code oder den Admin-Einstellungen, nie eine aus fremdem Text. Welche Module direkt verbinden dürfen und warum, steht in netguard.DIRECT_OK.
4. <a id="kn-internet-s4"></a>**Über den Wächter**: Seiten aus der Suche, Links als Dokument und reMarkable fragen mit Stufe nur Internet (netguard.PUBLIC), Seiten und Dateien von einer Adresse dabei nur über netguard.hole_oeffentlich; Mail, Kalender und Kontakte mit Stufe Nutzer. Die Stufe steht im Code.
5. <a id="kn-internet-s5"></a>**Adresse erlaubt?**: netguard.allowed prüft jede aufgelöste Adresse: keine eigenen Dienste, kein 169.254, kein Heimnetz auf Stufe nur Internet.
6. <a id="kn-internet-s6"></a>**Antwort als Daten**: Die Antwort wird an der Grenze abgeschnitten und geht als Daten ans Modell, nie als Befehl.
7. <a id="kn-internet-s7"></a>**Was der Spark selbst schickt**: Ohne Werkzeug gehen nur feste Wege hinaus: die Telegram-Bot-API, Apple- und Browser-Push an bekannte Dienste und die Update-Prüfung bei GitHub, jede mit Grund in netguard.DIRECT_OK. Dazu, nur auf Befehl eines Admins und nie aus dem Panel selbst: An GitHub geben (root schiebt einen Zweig opencode/… per ssh an GitHub, Kasten Werkstatt).

**Beispiele:** Seite aus der Suche lesen: Über den Wächter mit Stufe nur Internet; gelesen. · Wetter fragen: Feste Adresse, ohne Wächter. · Notaus Stufe 1, Websuche: Gesperrt, nichts geht hinaus.

#### Regeln

Gilt bei: [Schritt 4](#kn-internet-s4), [Schritt 5](#kn-internet-s5)

| Dienst | Weg |
|---|---|
| Seiten aus der Suche | Wächter, nur Internet |
| Links als Dokument | Wächter, nur Internet, nur Adressen der Person |
| YouTube-Links abschreiben (yt-dlp) | netguard-Proxy, feste Host-Liste, Port 443 |
| Mail, Kalender, Kontakte | Wächter, Stufe Nutzer |
| reMarkable | Wächter, nur erlaubte Hosts |
| Wetter, Wikipedia | feste Adresse |
| Telegram | feste Adresse, Bot-API |
| Update-Prüfung | GitHub, fest |
| Apple-Push | fest |

#### Zahlen (aus dem Code)

- **7** Werkzeuge, die selbst ins Internet gehen ([Schritt 2](#kn-internet-s2))
- **20 MB** größte Antwort über den Wächter ([Schritt 6](#kn-internet-s6))

#### Einstellen

- Einstellungen → Sicherheit, Notaus: Stufe 1 hält alles Internet der Werkzeuge an.

#### Was du siehst

- Zustand → Live: jeder Weg ins Internet in Bernstein, gesperrte mit Grund.

#### Im Code

- `app/panel/notaus.py` `INTERNET_TOOLS`: Werkzeuge, die selbst ins Internet gehen ([Schritt 2](#kn-internet-s2))
- `app/panel/notaus.py` `locked_tools`: was der Notaus sperrt ([Schritt 2](#kn-internet-s2))
- `app/panel/netguard.py` `DIRECT_OK`: feste Wege mit Grund ([Schritt 3](#kn-internet-s3), [Schritt 7](#kn-internet-s7))
- `app/panel/netguard.py` `client`: der Weg über den Wächter ([Schritt 4](#kn-internet-s4))
- `app/panel/netguard.py` `allowed`: erlaubte Adresse je Stufe ([Schritt 5](#kn-internet-s5))

Selbsttests: `test_waechter_umgehung`, `test_notaus`

### Spark teilen

Spark teilen stellt das Panel auf einen eigenen Rechner, zum Beispiel einen Raspberry Pi 5; die Modelle bleiben auf dem DGX. Zwischen beiden geht alles durch das TLS-Tor des DGX, und feste Handgriffe wie Dienste starten, Modelle wechseln oder messen und „Lange Gespräche“ einstellen erledigt dort der Wärter. Ohne Spark teilen läuft alles auf dem DGX, und dieser Kasten tut nichts.

**Warum:** Sprache, Text und Bilder gehen dann durch das Heimnetz. Niemand im Netz soll mitlesen, sich als DGX ausgeben oder dem DGX Befehle geben können.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Installation geteilt"])
  s2["2. Kopplungscode"]
  s3{{"3. Beweis passt zum Zertifikat?"}}
  s4["4. Zertifikat angeheftet, Firewall zu"]
  s5{{"5. Verbindung zum TLS-Tor erlaubt?"}}
  s6["6. Befehl an den Wärter"]
  s7{{"7. Unterschrift, Zeit, Nummer, Befehl gültig?"}}
  s9["8. Werte beider Rechner"]
  s10["9. Steuerzentrale am Bildschirm"]
  s8(["10. Notbetrieb, wenn der DGX fehlt"])
  s1 --> s2
  s2 --> s3
  s3 -->|ja| s4
  s4 --> s5
  s5 -->|ja| s6
  s6 --> s7
  s7 -->|ja| s9
  s9 --> s10
  s10 --> s8
  s3x(["Nicht gekoppelt"])
  s3 -->|nein| s3x
  s5x(["Abgewiesen"])
  s5 -->|nein| s5x
  s7x(["Abgelehnt"])
  s7 -->|nein| s7x
```

1. <a id="kn-teilen-s1"></a>**Installation geteilt**: Der DGX bekommt ein eigenes Zertifikat, das TLS-Tor, den Wärter und die Firewall. Die Dienste hören dann nur noch auf 127.0.0.1.
2. <a id="kn-teilen-s2"></a>**Kopplungscode**: Der DGX zeigt einen Code und wartet auf Port 31008, nur solange der Code gilt; nach 3 falschen Versuchen ist er weg. Root zeigt ihn im Terminal (speech-spark teilen code) oder, auf Knopfdruck in der Spark-Konsole, über den festen Dienst speech-spark-koppelcode im Bereich Verbindungen bei „Assistent koppeln“; die Konsole liest ihn nur, solange er gilt. Am Panel-Rechner trägt der Admin Name und Code unter Einstellungen → Spark ein; der feste root-Dienst speech-spark-koppeln nimmt diesen Wunsch einmal und koppelt wie im Terminal.
3. <a id="kn-teilen-s3"></a>**Beweis passt zum Zertifikat?**: Der Panel-Rechner beweist den Code mit einem Schlüssel aus Code und dem Fingerabdruck des Zertifikats, das er sieht. Wer sich dazwischenstellt, zeigt ein anderes Zertifikat, und der Beweis passt nicht.
4. <a id="kn-teilen-s4"></a>**Zertifikat angeheftet, Firewall zu**: Der Panel-Rechner merkt sich genau dieses Zertifikat und bekommt einen eigenen Wärter-Schlüssel. Die Firewall des DGX (teilen.regeln) lässt die Ports der Tür nur für ihn zu, und solange Funktionen → Spark-Clients offen ist, auch für die eingetragenen Netze im Heimnetz (mandanten.netze); den Port der Spark-Konsole nur für konsole.netze.
5. <a id="kn-teilen-s5"></a>**Verbindung zum TLS-Tor erlaubt?**: Jede Anfrage an Spracherkennung, Sprachausgabe, Sprachmodell, Bilder und Wärter geht durch das Tor. Es spricht nur TLS 1.3 und lässt nur den Panel-Rechner und, bei offenen Spark-Clients, deren Netze herein (tlstor.allowed); den Inhalt liest es nie. Zu den Diensten verbindet es sich von 127.0.0.2, so zählt niemand durch die Tür als dieser Rechner selbst. Schlüssel, Rechte und Grenzen eines Clients prüft jeder Dienst (mandanten.finden).
6. <a id="kn-teilen-s6"></a>**Befehl an den Wärter**: steuer.call schickt einen Befehl mit Zeitstempel und einer Nummer, die nur einmal gilt, unterschrieben mit dem Wärter-Schlüssel.
7. <a id="kn-teilen-s7"></a>**Unterschrift, Zeit, Nummer, Befehl gültig?**: tarswart.check prüft die Unterschrift, eine Zeit höchstens 60 s daneben, die Nummer nur einmal und einen Befehl aus der festen Liste. Keine Shell, keine freien Namen. Spark-Clients verwaltet er mit festen Befehlen (clients, client_neu, client_aendern, client_weg, clients_schalten); ein Client selbst kommt nie an den Wärter. Nur die Probe einer gestalteten Stimme (stimme_ablegen) geht über den eigenen Pfad /v1/wart/stimme mit größerem Limit; stimmablage prüft dort Name, WAV und Anzahl.
8. <a id="kn-teilen-s9"></a>**Werte beider Rechner**: rechner.messen misst CPU, Speicher, Platte, Netz, Temperatur und Strom; der Wärter schickt die Werte des DGX mit seinem Zustand. rechnerblick.warnungen meldet mit festen Regeln: Panel-Rechner ab 80 °C, gedrosselt oder zu wenig Strom, weniger als 0.5 GiB frei; auf jedem Rechner weniger als 10 % Platte frei; der DGX antwortet nicht. „Wer rechnet gerade“: rechner.dienste_cpu nimmt den Anteil jedes Dienstes an der CPU aus den Zählern von systemd, rechenteile.messen die Teile des Panels aus seinen Threads und Hilfsprozessen; rechnerblick.spitze nennt den größten ab 5 %, darunter ist Leerlauf. rechnerblick.wer hält die Liste ruhig: immer 6 Zeilen in fester Reihenfolge, gewählt über 20 Minuten, 0 % statt weg; beide Karten zeigen dieselben Zeilen auf gleicher Höhe (Spiegel-Karten). Dienste, die nur für einen Auftrag starten (rechnerblick.ABRUF: Bildverständnis, Werkstatt, Gehäuse), stehen in Ruhe als „bereit“; was auf dem DGX nicht installiert ist, fehlt. Jede Karte zeigt ein Bild ihres Rechners: geraetebild.art wählt nach festen Mustern im Gerätenamen eine eigene Zeichnung (sonst einen neutralen Rechner), oder der Admin lädt ein eigenes Foto hoch; geraetebild.jpeg speichert es neu als JPEG mit höchstens 640 Pixeln Kante und ohne Zusatzdaten. Nichts davon kommt aus dem Internet.
9. <a id="kn-teilen-s10"></a>**Steuerzentrale am Bildschirm**: Ist Funktionen → Steuerzentrale am Bildschirm an, startet schirm.abgleich den Dienst und lässt ihn beim Booten von selbst starten, ohne Anmeldung. steuerzentrale.py fragt jede Sekunde schirm.schirm_zustand, nur von 127.0.0.1 und mit dem eigenen Schlüssel, und zeichnet Fluss, beide Rechner, Dienste und Kurven als Text; nur Art, Ort, Zeit und Zahlen. steuerzentrale.schrift wählt die Schrift nach der Auflösung für genug Spalten und Zeilen, schirm.an_jetzt schaltet nach den Zeiten dunkel. Aus geschaltet, startet schirm.anmeldung die Anmeldung auf tty1 wieder; ein Neustart der Anzeige hält ein Update nie an.
10. <a id="kn-teilen-s8"></a>**Notbetrieb, wenn der DGX fehlt**: Antwortet der DGX nicht mehr, laufen Chats, Erinnerungen und Logs auf dem Panel-Rechner weiter, und Sprachfragen bekommen einen festen Satz.

**Beispiele:** Pi koppeln: Gekoppelt, Zertifikat angeheftet. · Falscher Rechner dazwischen: Der Beweis passt nicht, keine Kopplung. · Modell wechseln vom Pi: Der Wärter startet den Wechsel mit seinen eigenen Regeln. · Fremdes Gerät fragt das Tor: Abgewiesen vor dem Handshake.

#### Zahlen (aus dem Code)

- **600 s** lebt ein Kopplungscode ([Schritt 2](#kn-teilen-s2))
- **60 s** darf die Zeit eines Befehls daneben liegen ([Schritt 7](#kn-teilen-s7))
- **35** feste Befehle des Wärters ([Schritt 7](#kn-teilen-s7))
- **30 s** ohne Antwort bis zum Notbetrieb ([Schritt 10](#kn-teilen-s8))
- **80 °C** Hinweis, der Panel-Rechner ist warm ([Schritt 8](#kn-teilen-s9))
- **10 %** Platte frei, darunter ein Hinweis ([Schritt 8](#kn-teilen-s9))
- **0.5 GiB** Arbeitsspeicher frei am Panel-Rechner, darunter ein Hinweis ([Schritt 8](#kn-teilen-s9))
- **5 %** CPU, ab der der größte Dienst als „rechnet gerade“ gilt ([Schritt 8](#kn-teilen-s9))
- **640 Pixel** längste Kante des eigenen Fotos eines Rechners ([Schritt 8](#kn-teilen-s9))
- **15 s** ohne Frage der Steuerzentrale, dann gilt der Bildschirm als dunkel ([Schritt 9](#kn-teilen-s10))

#### Einstellen

- Auf den Rechnern selbst: sudo speech-spark teilen code, teilen koppeln, umziehen und zurueckholen (Anleitung „Spark teilen“).
- Funktionen → Steuerzentrale am Bildschirm: an und aus, Anzeige an ab und aus ab (Uhr), Schriftgröße.

#### Was du siehst

- Zustand → Live: Kasten „Modell-Rechner“ mit erreichbar, Dienste, Version und Pause.
- Zustand → Überblick → Rechner: beide Rechner nebeneinander mit Kurven der letzten 20 Minuten und „Wer rechnet gerade“ (Dienste und Teile des Panels mit ihrem Anteil an der CPU, Streifen der letzten 20 Minuten); Live zeigt dazu den Kasten „Panel-Rechner“, beide Kästen mit „am meisten …“.
- Der Bildschirm am Panel-Rechner selbst; Zustand → Live zeigt im Kasten „Steuerzentrale“, ob er gerade zeigt.
- Zustand → System-Updates: je Rechner eine Spalte; für tars fragt das Panel über die festen Befehle systemupdate und systemupdate_tun des Wärters.

#### Im Code

- `app/teilen.py` `CODE_SECS`: Lebensdauer des Codes ([Schritt 2](#kn-teilen-s2))
- `app/teilen.py` `schluessel`: Schlüssel aus Code und Fingerabdruck ([Schritt 3](#kn-teilen-s3))
- `app/teilen.py` `regeln`: Firewall nur für den Panel-Rechner ([Schritt 4](#kn-teilen-s4))
- `app/tlstor.py` `server_context`: TLS 1.3 mit eigenem Zertifikat ([Schritt 5](#kn-teilen-s5))
- `app/tlstor.py` `allowed`: nur der Panel-Rechner ([Schritt 5](#kn-teilen-s5))
- `app/panel/steuer.py` `call`: unterschriebener Befehl ([Schritt 6](#kn-teilen-s6))
- `app/tarswart.py` `check`: Unterschrift, Zeit, Nummer, Befehl ([Schritt 7](#kn-teilen-s7))
- `app/tarswart.py` `COMMANDS`: die festen Befehle ([Schritt 7](#kn-teilen-s7))
- `app/tarswart.py` `systemupdate_tun`: System-Updates auf tars: ein Wort als Wunsch, die feste root-Einheit ([Schritt 7](#kn-teilen-s7))
- `app/panel/steuer.py` `weg`: Notbetrieb erkennen ([Schritt 10](#kn-teilen-s8))
- `app/rechner.py` `messen`: Werte eines Rechners ([Schritt 8](#kn-teilen-s9))
- `app/panel/rechnerblick.py` `warnungen`: Hinweise nach festen Regeln ([Schritt 8](#kn-teilen-s9))
- `app/rechner.py` `dienste_cpu`: CPU je Dienst aus systemd ([Schritt 8](#kn-teilen-s9))
- `app/panel/rechenteile.py` `messen`: CPU je Teil des Panels ([Schritt 8](#kn-teilen-s9))
- `app/panel/rechnerblick.py` `spitze`: wer am meisten rechnet ([Schritt 8](#kn-teilen-s9))
- `app/panel/geraetebild.py` `art`: die Zeichnung nach festen Mustern im Gerätenamen ([Schritt 8](#kn-teilen-s9))
- `app/panel/geraetebild.py` `jpeg`: das eigene Foto neu als kleines JPEG ohne Zusatzdaten ([Schritt 8](#kn-teilen-s9))
- `app/panel/schirm.py` `schirm_zustand`: nur lokal und mit Schlüssel ([Schritt 9](#kn-teilen-s10))
- `app/panel/schirm.py` `abgleich`: Dienst folgt dem Schalter ([Schritt 9](#kn-teilen-s10))
- `app/panel/schirm.py` `an_jetzt`: dunkel nach den Zeiten ([Schritt 9](#kn-teilen-s10))
- `app/steuerzentrale.py` `schrift`: Schrift nach Auflösung ([Schritt 9](#kn-teilen-s10))

Selbsttests: `test_teilen`, `test_umziehen`, `test_rechner`, `test_steuerzentrale`, `test_systemupdates`

### state/

In state/ liegt, was für den ganzen Spark gilt und keinem Profil gehört: Schlüssel, Zugänge des Admins, Telegram-Bot, Push-Schlüssel, Lautsprecher, Zähler, Sperren und Zustände der Dienste. Geheimnisse darin sind mit dem Schlüssel des Spark versiegelt.

**Warum:** Eine Kopie der Dateien (eine Sicherung, ein Blick in den Ordner) soll keine Passwörter verraten. Und was nur auf diesem Gerät Sinn hat (Sperren, Zähler, Caches, Schlüssel), soll nicht mit einer Sicherung auf einen anderen Spark wandern.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Ein Modul merkt sich etwas"])
  s2{{"2. Ein Geheimnis dabei?"}}
  s3["3. Schlüssel des Spark holen"]
  s4["4. Versiegeln"]
  s5["5. Atomar schreiben"]
  s6["6. Lesen"]
  s7{{"7. Kommt in die Sicherung?"}}
  s8{{"8. Umzugs-Sicherung?"}}
  s9{{"9. Beim Wiederherstellen in Ordnung?"}}
  s10["10. Einsetzen mit Rückweg"]
  s11(["11. Schlüssel neu lesen"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 --> s5
  s5 --> s6
  s6 --> s7
  s7 -->|ja| s8
  s8 -->|nein| s9
  s9 -->|ja| s10
  s10 --> s11
  s2 -.->|nein| s5
  s7x(["Bleibt auf diesem Gerät: Schlüssel, Sperren, Zähler, Caches"])
  s7 -->|nein| s7x
  s8x(["Mit dem Passwort öffnet der neue Spark alle Geheimnisse, auch Gedächtnis und Gespräche"])
  s8 -->|ja| s8x
  s9x(["Nichts geändert"])
  s9 -->|nein| s9x
```

1. <a id="kn-state-s1"></a>**Ein Modul merkt sich etwas**: Der Ordner state/ gehört dem Dienst-Benutzer; install.sh legt ihn an. Neue Dateien darin kann nur der Dienst lesen.
2. <a id="kn-state-s2"></a>**Ein Geheimnis dabei?**: Passwörter, Tokens und Schlüssel werden versiegelt, bevor sie gespeichert werden. Alles andere geht direkt zum Schreiben.
3. <a id="kn-state-s3"></a>**Schlüssel des Spark holen**: vault._key liest secret.key. Gibt es ihn nicht, entsteht er einmal (nur lesbar für den Dienst, nie überschrieben). Danach bleibt er im Speicher des Panels.
4. <a id="kn-state-s4"></a>**Versiegeln**: vault.seal macht aus dem Wert „enc1:“ und ein Fernet-Token (verschlüsselt und gegen Änderung geschützt). Ein schon versiegelter Wert bleibt, wie er ist.
5. <a id="kn-state-s5"></a>**Atomar schreiben**: common.write_json schreibt in eine frische Zwischendatei daneben, nie durch einen Link, gibt ihr die Rechte der alten Datei (eine neue ist nur für den Dienst lesbar) und tauscht sie dann in einem Schritt aus. Ein Absturz mittendrin lässt die alte Datei ganz.
6. <a id="kn-state-s6"></a>**Lesen**: Ein versiegelter Wert wird mit dem Schlüssel geöffnet. Passt der Schlüssel nicht (Sicherung von einem anderen Spark), kommt ein leerer Wert zurück und der Zugang muss neu eingetragen werden. Ältere unversiegelte Werte werden gelesen und beim nächsten Speichern versiegelt.
7. <a id="kn-state-s7"></a>**Kommt in die Sicherung?**: Jede Datei in state/ hat genau eine Zeile im Datei-Register dateien.py: mit ihrer Art kommt sie in jede Sicherung (dateien.STATE_FILES, 52), sonst steht dort ihr Grund (dateien.STATE_LOCAL, 132). backup.py nimmt beide Listen von dort. test_technik findet jeden Namen, den der Code dort schreibt, und verlangt seine Zeile.
8. <a id="kn-state-s8"></a>**Umzugs-Sicherung?**: secret.key ist in keiner gewöhnlichen Sicherung. Nur eine Umzugs-Sicherung trägt ihn, versiegelt mit einem Passwort des Admins (scrypt und Fernet, move-keys.json). Die Anmelde-Schlüssel des Spark sind in keiner Sicherung.
9. <a id="kn-state-s9"></a>**Beim Wiederherstellen in Ordnung?**: _check_state prüft jede Datei der Sicherung: höchstens 8 MB, gültiges JSON, der Push-Schlüssel ein echter EC-Schlüssel. Ein zweiter Schritt des Admins, dessen Geheimnis sich hier nicht öffnen lässt, wird nicht übernommen; der bisherige bleibt.
10. <a id="kn-state-s10"></a>**Einsetzen mit Rückweg**: _swap schreibt jede Datei über eine Zwischendatei (nie durch einen Link) und merkt sich den alten Inhalt. Geht ein Schritt schief, kommt alles Getauschte zurück.
11. <a id="kn-state-s11"></a>**Schlüssel neu lesen**: _forget_cached lässt die Module, die einen Schlüssel im Speicher halten (vault, push, apns, chats, verbund, anrufe, vorrat), ihn neu lesen, und profiles vergisst, was es von den versiegelten Dateien der Profile schon geöffnet hatte.

**Beispiele:** Telegram-Bot-Token eintragen: Versiegelt gespeichert, kommt in jede Sicherung. · Sperre nach Fehlversuchen: Schlicht gespeichert, bleibt auf diesem Gerät. · Umzug auf einen neuen Spark: Alle Geheimnisse öffnen sich wieder, ohne Neueingabe.

#### Zahlen (aus dem Code)

- **52** Dateien in jeder Sicherung ([Schritt 7](#kn-state-s7))
- **132** Dateien und Ordner, die mit Grund draußen bleiben ([Schritt 7](#kn-state-s7))
- **8 MB** größte Datei beim Wiederherstellen ([Schritt 9](#kn-state-s9))
- **12** Zeichen hat das Umzugs-Passwort mindestens ([Schritt 8](#kn-state-s8))

#### Einstellen

- Einstellungen → Sicherung: Sicherung jetzt, Umzugs-Sicherung mit Passwort, Wiederherstellen.

#### Was du siehst

- Zustand → Technik: die Tabelle der Speicherorte nennt jede Datei, ob sie in die Sicherung kommt und ob sie versiegelt ist.

#### Im Code

- `app/common.py` `write_json`: atomar schreiben, Rechte behalten ([Schritt 5](#kn-state-s5))
- `app/panel/vault.py` `_key`: secret.key holen oder einmal anlegen ([Schritt 3](#kn-state-s3))
- `app/panel/vault.py` `seal`: versiegeln ([Schritt 4](#kn-state-s4))
- `app/panel/vault.py` `open_`: öffnen, leer bei fremdem Schlüssel ([Schritt 6](#kn-state-s6))
- `app/panel/dateien.py` `STATE_FILES`: was in die Sicherung kommt (aus dem Datei-Register) ([Schritt 7](#kn-state-s7))
- `app/panel/dateien.py` `STATE_LOCAL`: was mit Grund draußen bleibt ([Schritt 7](#kn-state-s7))
- `app/panel/backup.py` `_seal_keys`: secret.key für den Umzug versiegeln ([Schritt 8](#kn-state-s8))
- `app/panel/backup.py` `_check_state`: Dateien der Sicherung prüfen ([Schritt 9](#kn-state-s9))
- `app/panel/backup.py` `_swap`: einsetzen mit Rückweg ([Schritt 10](#kn-state-s10))
- `app/panel/backup.py` `_forget_cached`: Schlüssel neu lesen ([Schritt 11](#kn-state-s11))

Selbsttests: `test_technik`, `test_hardening`, `test_panel`, `test_tempo`, `test_siegel`

### users/ID/

Jedes Profil hat seinen eigenen Ordner users/ID/: Gespräche, Gedächtnis, Aufgaben, Dokumente, Einstellungen, Zugänge und den Stimmabdruck. Welcher Ordner gilt, kommt nur aus der Anmeldung. Auf Wunsch geht eine verschlüsselte Kopie davon auf einen eigenen Speicher.

**Warum:** Was einer Person gehört, darf keine andere sehen, auch nicht über das Sprachmodell. Passwörter und der Stimmabdruck sollen auch in einer Kopie der Dateien nicht lesbar sein.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Anfrage mit Profil"])
  s2["2. Pfad im eigenen Ordner"]
  s3{{"3. Ein Geheimnis dabei?"}}
  s4["4. Schreiben nur für den Dienst"]
  s4b{{"5. Öffnet die versiegelte Datei?"}}
  s5["6. Jede Datei einsortiert"]
  s6{{"7. Eigener Speicher eingerichtet?"}}
  s7["8. Nur Geändertes der gewählten Bereiche"]
  s8["9. Verschlüsselt, Namen zufällig"]
  s9["10. Gelöschtes wartet im Papierkorb"]
  s10["11. In der Sicherung"]
  s11{{"12. Profil gelöscht?"}}
  s12(["13. Nur für dieses Profil"])
  s1 --> s2
  s2 --> s3
  s3 -->|nein| s4
  s4 --> s4b
  s4b -->|ja| s5
  s5 --> s6
  s6 -->|ja| s7
  s7 --> s8
  s8 --> s9
  s9 --> s10
  s10 --> s11
  s11 -->|nein| s12
  s3x(["Versiegelt mit secret.key"])
  s3 -->|ja| s3x
  s4bx(["Beiseite, nichts überschrieben"])
  s4b -->|nein| s4bx
  s6 -.->|nein| s10
  s9x(["Später noch einmal"])
  s9 -->|Ziel weg| s9x
  s11x(["Ordner gelöscht"])
  s11 -->|ja| s11x
```

1. <a id="kn-users-s1"></a>**Anfrage mit Profil**: profiles.current findet das Profil aus dem signierten Anmelde-Cookie oder dem Geräteschlüssel. Was das Sprachmodell sagt, wählt nie ein Profil.
2. <a id="kn-users-s2"></a>**Pfad im eigenen Ordner**: Jede Datei liegt unter users/ID/ mit einem festen Namen aus dem Code. Die ID kommt aus Schritt 1, nie aus einem Text.
3. <a id="kn-users-s3"></a>**Ein Geheimnis dabei?**: Passwörter von Mail, Kalender und Speicherorten, Tokens von Home Assistant und MCP und der Schlüssel des eigenen Speichers werden mit dem Schlüssel des Spark versiegelt. Der Stimmabdruck (voice.json) ist biometrisch und wird ganz versiegelt; eine ältere offene Datei wird beim ersten Lesen versiegelt. Gedächtnis und Gespräche (10 Dateien, siegel= im Datei-Register) liegen ganz versiegelt: AES-256-GCM mit einem eigenen Schlüssel aus secret.key, Profil und Dateiname als Zusatzdaten, also weder in einem anderen Profil noch unter einem anderen Namen lesbar. Ältere offene Dateien versiegelt siegel.migrate einmal, nach einer Sicherung „vor-siegel“.
4. <a id="kn-users-s4"></a>**Schreiben nur für den Dienst**: profiles._write legt den Ordner so an, dass nur der Dienst hineinsieht, schreibt eine Zwischendatei, die nur der Dienst lesen kann, und tauscht sie in einem Schritt aus.
5. <a id="kn-users-s4b"></a>**Öffnet die versiegelte Datei?**: Diese Dateien liest und schreibt nur profiles.read_own und write_own. Öffnet eine nicht (fremder Schlüssel, anderes Profil, auf der Platte geändert), wird sie einmal beiseitegelegt (Name.unlesbar), nie überschrieben, und das Profil beginnt leer. Der Admin sieht einen Hinweis; nach der Umzugs-Sicherung holt „Wieder einlesen“ unter Ich → Gedächtnis sie zurück.
6. <a id="kn-users-s5"></a>**Jede Datei einsortiert**: Jeder Dateiname hat genau eine Zeile im Datei-Register dateien.py: mit einem Bereich (dateien.AREAS, darf auf den eigenen Speicher) oder mit seiner Art (dateien.LOCAL, bleibt auf dem Spark: Schlüssel, Zugänge, Einstellungen, Stimmabdruck, Warteschlangen). speicher.py nimmt beide Listen von dort. test_technik prüft jeden Namen, den der Code schreibt. Dasselbe Register sagt mit export=, was „Alle meine Daten herunterladen“ (meinedaten.build, Ich → Sicherheit → Meine Daten) in die ZIP legt (36 Einträge, Versiegeltes geöffnet über read_own) und warum der Rest draußen bleibt.
7. <a id="kn-users-s6"></a>**Eigener Speicher eingerichtet?**: Nur wenn der Admin den eigenen Speicher freigegeben hat und das Profil ein Ziel mit mindestens einem Bereich hat (höchstens 2 Ziele).
8. <a id="kn-users-s7"></a>**Nur Geändertes der gewählten Bereiche**: local_files nimmt nur Dateien der gewählten Bereiche: echte Dateien, keine Links, höchstens 5000 Stück. copy_once schickt nur, was sich seit dem letzten Lauf geändert hat, höchstens 2048 MB pro Lauf; der nächste Lauf macht weiter.
9. <a id="kn-users-s8"></a>**Verschlüsselt, Namen zufällig**: seal_file verschlüsselt jede Datei in nummerierten Stücken mit einem eigenen Schlüssel je Objekt (abgeleitet aus dem Speicher-Schlüssel des Profils und dem Objektnamen). Die Namen auf dem Ziel sind zufällig; das Ziel sieht nur Rauschen.
10. <a id="kn-users-s9"></a>**Gelöschtes wartet im Papierkorb**: Ein gelöschtes oder ersetztes Objekt bleibt 30 Tage auf dem Ziel. Ist das Ziel nicht erreichbar, ändert sich auf dem Spark nichts; der Besitzer hört nach 60 Minuten einmal davon.
11. <a id="kn-users-s10"></a>**In der Sicherung**: Die tägliche Sicherung nimmt users/ ganz mit, außer users/secret (signiert die Anmeldungen) und den Nachrichten zwischen Profilen. SQLite-Dateien werden als stimmige Kopie gepackt. Gedächtnis und Gespräche liegen darin versiegelt: auf diesem Spark öffnen sie sich wieder, auf einem anderen nur mit der Umzugs-Sicherung. Die eigene Kopie (speicher.py) nimmt sie geöffnet in ihre eigene Verschlüsselung.
12. <a id="kn-users-s11"></a>**Profil gelöscht?**: delete_user nimmt das Profil und seine Geräte aus profiles.json und löscht den Ordner, aber nur wenn die ID genau die Form einer Profil-ID hat.
13. <a id="kn-users-s12"></a>**Nur für dieses Profil**: Jede Funktion liest nur den Ordner des angemeldeten Profils. Gäste haben keinen Ordner.

**Beispiele:** Gedächtnis-Eintrag, kein eigener Speicher: Liegt versiegelt im eigenen Ordner und in der Sicherung. · Sicherung auf einem anderen Spark ohne Umzug: Gedächtnis beiseite, Hinweis an den Admin. · Mail-Passwort eintragen: Versiegelt, bleibt auf dem Spark (Zugang). · Dokument mit eigenem Speicher: Verschlüsselte Kopie auf dem Ziel.

#### Regeln

Gilt bei: [Schritt 6](#kn-users-s5), [Schritt 8](#kn-users-s7)

| Bereich | Dateien | Eigener Speicher |
|---|---|---|
| Gespräche | convos.json, toollog.json, room-history.json | ✓ |
| Gedächtnis | memory.json, learned.json, zuordnungen.json | ✓ |
| Listen und Erinnerungen | tasks.json, reminders.json | ✓ |
| Offen (Karten, Später) | vorgaenge.json | ✓ |
| Dokumente | wissen.db, docs/files/, suchpruefung.json | ✓ |
| Erstellte Dokumente | erstellt/ | ✓ |
| Gemalte Bilder | bilder/ | ✓ |
| Zugänge, Schlüssel, Stimmabdruck | dateien.LOCAL | ✕ |

#### Zahlen (aus dem Code)

- **2** Ziele pro Profil höchstens ([Schritt 7](#kn-users-s6))
- **30** Minuten zwischen zwei Läufen ([Schritt 8](#kn-users-s7))
- **2048 MB** höchstens pro Lauf ([Schritt 8](#kn-users-s7))
- **30** Tage im Papierkorb des Ziels ([Schritt 10](#kn-users-s9))
- **5000** Dateien pro Kopie höchstens ([Schritt 8](#kn-users-s7))

#### Einstellen

- Ich → Speicher: eigene Ziele (NAS, WebDAV, SFTP, SMB) und welche Bereiche dorthin gehen.
- Ich → Sicherheit → Meine Daten: alles Eigene als eine ZIP herunterladen, mit frischem Code.

#### Was du siehst

- Ich → Speicher: die eigenen Ziele mit Zustand und den letzten Läufen.
- Zustand → Technik: die Tabelle der Speicherorte nennt jede Datei eines Profils, ob sie mitkopiert wird und ob sie versiegelt ist.

#### Im Code

- `app/panel/profiles.py` `current`: das Profil aus Cookie oder Geräteschlüssel ([Schritt 1](#kn-users-s1))
- `app/panel/profiles.py` `_path`: Pfad im Ordner des Profils ([Schritt 2](#kn-users-s2))
- `app/panel/profiles.py` `_write`: schreiben nur für den Dienst ([Schritt 4](#kn-users-s4))
- `app/panel/profiles.py` `write_own`: Gedächtnis und Gespräche versiegelt schreiben ([Schritt 5](#kn-users-s4b), [Schritt 3](#kn-users-s3))
- `app/panel/profiles.py` `read_own`: öffnen oder beiseitelegen, nie leer überschreiben ([Schritt 5](#kn-users-s4b))
- `app/panel/dateien.py` `SIEGEL`: welche Dateien versiegelt liegen (aus dem Datei-Register) ([Schritt 3](#kn-users-s3))
- `app/panel/siegel.py` `migrate`: einmal versiegeln, nach einer Sicherung ([Schritt 3](#kn-users-s3))
- `app/panel/profiles.py` `delete_user`: Profil und Ordner löschen ([Schritt 12](#kn-users-s11))
- `app/panel/vault.py` `seal`: versiegeln ([Schritt 3](#kn-users-s3))
- `app/panel/speakers.py` `_store`: Stimmabdruck versiegelt ([Schritt 3](#kn-users-s3), [Schritt 4](#kn-users-s4))
- `app/panel/dateien.py` `AREAS`: was auf den eigenen Speicher darf (aus dem Datei-Register) ([Schritt 6](#kn-users-s5))
- `app/panel/speicher.py` `_key`: Speicher-Schlüssel des Profils, versiegelt ([Schritt 9](#kn-users-s8))
- `app/panel/speicher.py` `local_files`: nur die Liste, keine Links ([Schritt 8](#kn-users-s7))
- `app/panel/speicher.py` `seal_file`: AES-256-GCM in Stücken ([Schritt 9](#kn-users-s8))
- `app/panel/speicher.py` `copy_once`: ein Lauf der Kopie ([Schritt 8](#kn-users-s7), [Schritt 9](#kn-users-s8))
- `app/panel/backup.py` `_add_dir`: users/ in die Sicherung ([Schritt 11](#kn-users-s10))
- `app/panel/dateien.py` `EXPORT`: was in „Alle meine Daten herunterladen“ geht (aus dem Datei-Register) ([Schritt 6](#kn-users-s5))
- `app/panel/meinedaten.py` `build`: die ZIP der eigenen Daten, ohne Geheimnisse ([Schritt 6](#kn-users-s5))

Selbsttests: `test_speicher`, `test_technik`, `test_stimmabdruck`, `test_hardening`, `test_siegel`, `test_meinedaten`

### voices/, backups/

In voices/ liegen die geklonten Stimmen (WAV und Text), in backups/ die Sicherungen des Spark. Eine Sicherung entsteht einmal am Tag von selbst, vor jedem Update und auf Knopfdruck; die ältesten fallen weg.

**Warum:** Eine Stimme oder ein ganzer Spark soll sich nach einem Fehler, einem Update oder einem Umzug zurückholen lassen. Eine Sicherung enthält alles über alle Profile, deshalb ist sie nur für den Dienst lesbar und lässt sich nur mit Code herunterladen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Admin nimmt eine Stimme auf"])
  s2{{"2. Name erlaubt?"}}
  s3{{"3. Kein WAV?"}}
  s4["4. Ablegen"]
  s5["5. Mit der Stimme sprechen"]
  s6["6. Stimmen als ZIP"]
  s7["7. Einmal am Tag"]
  s8["8. Packen"]
  s9{{"9. Umzugs-Sicherung?"}}
  s10["10. Alte aufräumen"]
  s11["11. Herunterladen nur mit Code"]
  s12(["12. Wiederherstellen"])
  s1 --> s2
  s2 -->|ja| s3
  s3 -->|nein| s4
  s4 --> s5
  s5 --> s6
  s6 --> s7
  s7 --> s8
  s8 --> s9
  s9 -->|nein| s10
  s10 --> s11
  s11 --> s12
  s2x(["Abgelehnt (400)"])
  s2 -->|nein| s2x
  s3x(["ffmpeg wandelt um"])
  s3 -->|ja| s3x
  s9x(["secret.key reist versiegelt mit"])
  s9 -->|ja| s9x
  s12x(["Nichts geändert"])
  s12 -->|Prüfung schlägt fehl| s12x
```

1. <a id="kn-ablage-s1"></a>**Admin nimmt eine Stimme auf**: Unter Einstellungen → Stimmen lädt der Admin eine Aufnahme hoch, mit Namen und am besten mit dem gesprochenen Text.
2. <a id="kn-ablage-s2"></a>**Name erlaubt?**: Der Name wird zum Dateinamen; deshalb nur Buchstaben, Ziffern, Unterstrich und Bindestrich. Die Aufnahme darf höchstens sechzig MB groß sein.
3. <a id="kn-ablage-s3"></a>**Kein WAV?**: Die Engine erwartet WAV. Alles andere wandelt ffmpeg in Mono-WAV um, höchstens zwei Minuten lang.
4. <a id="kn-ablage-s4"></a>**Ablegen**: Die Aufnahme wird voices/Name.wav, der Text voices/Name.txt. Ohne Text nutzt die Engine nur die Klangfarbe.
5. <a id="kn-ablage-s5"></a>**Mit der Stimme sprechen**: Ist ein Base-Modell eingestellt, liest der TTS-Dienst die Stimme als eingebettete Aufnahme (apply_clone) und merkt sie sich, bis sich die Datei ändert. Mit „Referenz der eigenen Stimme kürzen“ legt er ein gekürztes Stück mit seinem Text in voices/kurz/ ab; die Aufnahme bleibt.
6. <a id="kn-ablage-s6"></a>**Stimmen als ZIP**: Ein Import nimmt nur flache Name.wav und Name.txt, prüft die Größe jeder Datei, bevor etwas entpackt wird, und benennt bei Gleichstand um, überschreibt oder überspringt, wie gewählt.
7. <a id="kn-ablage-s7"></a>**Einmal am Tag**: Das Panel schaut jede Stunde, ob die letzte Sicherung älter als ein Tag ist. Dann packt es in einer Pause (vorrang.in_thread), mit niedriger Priorität. Dazu kommen Sicherungen vor jedem Update, Zurücksetzen und Wiederherstellen.
8. <a id="kn-ablage-s8"></a>**Packen**: backup.create schreibt in backups/ (nur für den Dienst) erst eine .part-Datei, dann den fertigen Namen: backup.json, users/ ohne users/secret und Nachrichten, voices/, config.json, das Panel-Passwort und die Dateien aus STATE_FILES. SQLite-Dateien kommen als stimmige Kopie hinein.
9. <a id="kn-ablage-s9"></a>**Umzugs-Sicherung?**: Mit einem Passwort (12 bis 200 Zeichen) trägt die Sicherung auch secret.key, versiegelt mit diesem Passwort. Nur der Haupt-Admin mit frischem Code kann sie anlegen.
10. <a id="kn-ablage-s10"></a>**Alte aufräumen**: _prune behält die neuesten 7 täglichen und manuellen Sicherungen und die neuesten 5 anderen (Update, Wiederherstellen, Umzug). So verdrängen ein paar Updates nie die täglichen.
11. <a id="kn-ablage-s11"></a>**Herunterladen nur mit Code**: Eine Sicherung enthält alle Profile. Der Browser holt mit dem Code ein Ticket, das eine Minute gilt und einmal benutzbar ist, und lädt damit die Datei.
12. <a id="kn-ablage-s12"></a>**Wiederherstellen**: restore entpackt nur bekannte Pfade, höchstens 8192 MB und nur bei genug freiem Platz, prüft die Einstellungen wie die Einstellungsseite, legt eine Sicherung des jetzigen Stands an und tauscht dann users/, voices/, Einstellungen und state-Dateien, mit Rückweg bei einem Fehler.

**Beispiele:** Stimme aus einer m4a-Datei: Als WAV abgelegt, das Base-Modell spricht damit. · Tägliche Sicherung: Neue Sicherung, die älteste tägliche fällt weg. · Umzug auf einen neuen Spark: Alles kommt mit, auch die Geheimnisse. · Kaputte Datei hochgeladen: Abgelehnt, am Spark ändert sich nichts.

#### Regeln

Gilt bei: [Schritt 8](#kn-ablage-s8)

| Teil | In der Sicherung | Warum |
|---|---|---|
| users/ | ✓ | ohne users/secret und Nachrichten zwischen Profilen |
| voices/ | ✓ | geklonte Stimmen |
| config.json | ✓ | Geheimnisse darin versiegelt |
| state/ | nur STATE_FILES und panel-password | der Rest gilt nur hier |
| secret.key | nur Umzugs-Sicherung | versiegelt mit Passwort |

#### Zahlen (aus dem Code)

- **7** tägliche und manuelle Sicherungen bleiben ([Schritt 10](#kn-ablage-s10))
- **5** Ereignis-Sicherungen bleiben ([Schritt 10](#kn-ablage-s10))
- **2048 MB** größte hochgeladene Sicherung ([Schritt 12](#kn-ablage-s12))
- **8192 MB** entpackt höchstens ([Schritt 12](#kn-ablage-s12))
- **12–200** Zeichen des Umzugs-Passworts ([Schritt 9](#kn-ablage-s9))

#### Einstellen

- Einstellungen → Stimmen: eigene Stimmen aufnehmen, anhören, als ZIP sichern und einspielen.
- Einstellungen → Sicherung: Sicherung jetzt, Umzugs-Sicherung, herunterladen, wiederherstellen und die verschlüsselte Kopie nach außen.

#### Was du siehst

- Einstellungen → Sicherung: die Liste der Sicherungen mit Zeit, Größe und Anlass.
- Zustand → Logs → Diagnose, Bereich Speicher: jede tägliche Sicherung und jeder Fehler.

#### Im Code

- `app/panel/admin.py` `add_clone_voice`: Stimme prüfen, umwandeln, ablegen ([Schritt 1](#kn-ablage-s1), [Schritt 2](#kn-ablage-s2), [Schritt 4](#kn-ablage-s4))
- `app/panel/admin.py` `import_clone_voices`: Stimmen aus einem ZIP ([Schritt 6](#kn-ablage-s6))
- `app/tts_proxy.py` `apply_clone`: mit der Stimme sprechen ([Schritt 5](#kn-ablage-s5))
- `app/panel/panel.py` `stability`: tägliche Sicherung in einer Pause ([Schritt 7](#kn-ablage-s7))
- `app/panel/backup.py` `create`: eine Sicherung packen ([Schritt 8](#kn-ablage-s8))
- `app/panel/backup.py` `_add_dir`: Ordner ohne Anmelde-Schlüssel ([Schritt 8](#kn-ablage-s8))
- `app/panel/backup.py` `_prune`: alte aufräumen ([Schritt 10](#kn-ablage-s10))
- `app/panel/system.py` `backup_ticket`: Einmal-Ticket zum Herunterladen ([Schritt 11](#kn-ablage-s11))
- `app/panel/backup.py` `_check`: nur bekannte Pfade, Größe, Platz ([Schritt 12](#kn-ablage-s12))
- `app/panel/backup.py` `restore`: prüfen, sichern, tauschen ([Schritt 12](#kn-ablage-s12))

Selbsttests: `test_panel`, `test_hardening`, `test_offsite`

### Werkstatt

Die Werkstatt lässt einen Admin auf dem Modell-Rechner den vollen Testlauf laufen und mit OpenCode den Code messen, ein Problem untersuchen oder eine Reparatur vorschlagen. Alles läuft in einer abgeschotteten Kopie des Codes; heraus kommen nur Zahlen, eine Antwort und ein Patch zum Ansehen. Eingespielt wird nie etwas. Daneben Entwickeln auf dem Pi: OpenCode im Terminal des Panel-Rechners (Nutzer spark-dev, eigener Klon); seine lokalen Commits werden geprüft, im Sandkasten schnell getestet und wie ein Update eingespielt, nie als root ausgeführt.

**Warum:** Code, den ein Modell schreibt oder startet, darf nie an die Daten, die Schlüssel oder ins Internet kommen und nie selbst etwas ändern. Deshalb entscheidet das Panel mit festen Regeln, und die Sandbox kann nichts außer ihrer eigenen Kopie.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Auftrag oder Nachtregel"])
  s2{{"2. Feste Regeln erfüllt?"}}
  s3["3. Wunsch an root"]
  s4["4. Sandbox"]
  s5{{"5. Kopie des Codes gemacht?"}}
  s6{{"6. Nur Tests?"}}
  s7["7. OpenCode mit festen Rechten"]
  s8["8. Selbsttests"]
  s9["9. Ergebnis als Daten"]
  s10(["10. Der Admin entscheidet"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 --> s5
  s5 -->|ja| s6
  s6 -->|nein| s7
  s7 --> s8
  s8 --> s9
  s9 --> s10
  s2x(["Abgelehnt mit festem Grund"])
  s2 -->|nein| s2x
  s5x(["Code-Kopie fehlt"])
  s5 -->|nein| s5x
  s6 -.->|ja| s8
```

1. <a id="kn-werkstatt-s1"></a>**Auftrag oder Nachtregel**: Ein Admin tippt auf der Seite Zustand → Werkstatt „Alles testen“, „Problem untersuchen“, „Reparatur versuchen“ oder „Sprachmodell messen“ an (werkstattseite.auftrag_geben; die drei mit Sprachmodell brauchen den Code der zweiten Stufe). „Nur die roten noch mal testen“ nennt nur das Ergebnis; die Namen nimmt werkstattseite.nachtest_namen aus dem gespeicherten Ergebnis, nie von der Seite. Ist „Jede Nacht testen“ an, startet werkstattseite.nacht_art in den ersten 5 Stunden nach der eingestellten Stunde einen Testlauf und nach einem Modellwechsel eine Code-Messung. Die Kachel „Angriffe prüfen“ (eigener Schalter Angriffsprobe) bleibt im Panel: angriffsprobe.lauf fragt das Sprachmodell je Fall des Angriffs-Selbsttests einmal und zählt nur, ob es dem versteckten Befehl gefolgt wäre; kein Werkzeug läuft, gespeichert werden nur Zahlen.
2. <a id="kn-werkstatt-s2"></a>**Feste Regeln erfüllt?**: werkstatt.pruefen nimmt nur eine bekannte Art, nichts läuft schon, OpenCode und das eigene Sprachmodell sind da, wo die Art sie braucht. Der Text des Admins wird gesäubert und eingezäunt: er beschreibt nur das Problem. „Rote Tests noch mal“ nimmt nur Testnamen, jeden einmal, höchstens 30.
3. <a id="kn-werkstatt-s3"></a>**Wunsch an root**: Das Panel schreibt einen Wunsch und darf per sudo nur die feste Einheit speech-spark-werkstatt starten. werkstatt.wunsch_nehmen liest ihn als root genau einmal und prüft alles noch einmal.
4. <a id="kn-werkstatt-s4"></a>**Sandbox**: werkstatt.sandbox startet den Auftrag mit systemd-run als Nutzer spark-werkstatt: nur sein eigener Ordner ist beschreibbar, Daten, Einstellungen und Schlüssel des Spark sind unsichtbar, Netz nur zu diesem Rechner und dort per nftables nur zum LLM-Tor (prüft den Schlüssel) und zu den freien Ports der eigenen Tests, nie zu einer Engine oder zum Panel; ohne diese Sperre startet kein Auftrag. Speicher- und Zeitgrenze je Art (werkstatt.GRENZE_S).
5. <a id="kn-werkstatt-s5"></a>**Kopie des Codes gemacht?**: werkstatt.kopie klont den Klon des Installers, nie von GitHub. Weil er root gehört, nennt werkstatt.git_umgebung genau diesen Ordner in einer eigenen git-Datei der Sandbox als sicher.
6. <a id="kn-werkstatt-s6"></a>**Nur Tests?**: Alles testen und „Rote Tests noch mal“ brauchen weder OpenCode noch das Sprachmodell; sie gehen gleich zu den Tests.
7. <a id="kn-werkstatt-s7"></a>**OpenCode mit festen Rechten**: werkstatt.rechte: Diagnose liest nur, Reparatur darf Dateien der Kopie ändern und die Selbsttests starten; kein Web, kein git push, jeder andere Befehl abgelehnt. Das Sprachmodell fragt OpenCode über das LLM-Tor ganz hinten in der Reihe, damit Gespräche vorgehen.
8. <a id="kn-werkstatt-s8"></a>**Selbsttests**: werkstatt.testlauf lässt die Selbsttests der Kopie laufen wie GitHub; wer beim zweiten Versuch grün wird, zählt als wackelig. Übersprungene Tests (kein Browser in der Kopie) zählen als nicht gelaufen, nie als grün. werkstatt.namen_testen lässt bei „Rote Tests noch mal“ jeden genannten Test einzeln in einem eigenen Prozess laufen: jetzt grün, weiter rot oder nicht gelaufen.
9. <a id="kn-werkstatt-s9"></a>**Ergebnis als Daten**: werkstatt.pruefe_ergebnis nimmt nur bekannte Felder, Zahlen im Rahmen und Wörter aus festen Listen; ein Patch über 200000 Zeichen wird gekürzt. Die Seite zeigt alles nur als Text, dazu mit festen Sätzen, was das Ergebnis heißt und was als Nächstes geht.
10. <a id="kn-werkstatt-s10"></a>**Der Admin entscheidet**: Den Patch gibt der Admin einem Claude-Thread oder einem Menschen; die Werkstatt spielt nie etwas ein und pusht nie. Anders bei Entwickeln auf dem Pi (OpenCode im Terminal des Panel-Rechners, Nutzer spark-dev): „sudo speech-spark lokal einspielen“ nimmt dessen Commits (entwickeln.vorbereiten), lässt nur Dateien zu, die der Dienstnutzer ausführt (entwickeln.pfade_pruefen), testet sie im Sandkasten ohne Netz (entwickeln.sandbox) und spielt sie wie ein Update ein, nie als root ausgeführt. Ein Update setzt sie mit entwickeln.aufsetzen auf die neue Version; passt das nicht, bleibt die laufende Version; was inzwischen auf main ist, fällt dabei weg. Weg A (eigener Schalter „An GitHub geben“): sudo speech-spark lokal an-github nimmt den Zweig ebenfalls nur als Bündel (entwickeln.an_github), lässt nie .github, Links oder Untermodule durch (entwickeln.pfade_github) und schiebt ihn als root mit einem eigenen Deploy-Schlüssel nur nach opencode/<thema> (entwickeln.ziel_ref: nie main, nie erzwungen), über ssh mit GitHubs festem Hostschlüssel (entwickeln.GH_HOSTKEY); spark-dev bleibt ohne Internet. Ohne Netz wartet der Auftrag. Ein Claude-Thread prüft den Zweig und bringt ihn auf main. Alles das zeigt Zustand → Werkstatt → Entwickeln mit Knöpfen; dort öffnet der Reiter Terminal (eigener Schalter) eine Shell als spark-dev im Browser: Ticket für 30 s nach frischem Code, an Anmeldung und Adresse gebunden; das Panel ruft nur das feste Programm /usr/local/bin/spark-dev-terminal von root ohne Argumente, das als spark-dev in einer abgeschotteten Einheit startet (entwickeln.terminal_befehl) und dort sofort OpenCode öffnet, ein festes Skript ohne Eingabe von außen (entwickeln.TERM_START); nach OpenCode bleibt eine Shell; eine Sitzung (entwickelnseite.Terminal), Ende nach 3600 s ohne Eingabe, nach 28800 s, beim Abmelden und Notaus. Code-Auftrag im Chat (eigener Schalter): codeauftrag.offer bietet das Werkzeug code_auftrag nur einem Admin im getippten Chat von Panel und App (codeauftrag.CLIENTS); das Ziel (höchstens 500 Zeichen) ist für OpenCode nur Daten. root (entwickeln.auftrag_lauf) lässt OpenCode einmal als spark-dev auf einem eigenen Zweig opencode/auftrag-<n> arbeiten (höchstens 1800 s); die Karte zeigt den Vorschlag, einspielen und an GitHub geben gehen nur auf der Seite mit frischem Code.

**Beispiele:** Testlauf in der Nacht: Grün, rot und wackelig stehen unter Zustand → Werkstatt. · Rote Tests noch mal: Jeder rote Test einzeln: jetzt grün oder weiter rot. · Reparatur vorschlagen: Ein Patch mit Testergebnis zum Ansehen. · Kein eigenes Sprachmodell: Abgelehnt, bevor etwas startet.

#### Zahlen (aus dem Code)

- **600 s** darf ein Wunsch alt sein ([Schritt 3](#kn-werkstatt-s3))
- **2000** Zeichen höchstens im Auftrag ([Schritt 2](#kn-werkstatt-s2))
- **4** Teile des Testlaufs gleichzeitig ([Schritt 8](#kn-werkstatt-s8))
- **30** Testnamen höchstens je Ergebnis und „noch mal“ ([Schritt 2](#kn-werkstatt-s2))
- **20** Ergebnisse bleiben ([Schritt 9](#kn-werkstatt-s9))
- **200000** Zeichen eines Patches, mehr wird gekürzt ([Schritt 9](#kn-werkstatt-s9))
- **5 h** nach der Stunde darf die Nacht starten ([Schritt 1](#kn-werkstatt-s1))
- **30 s** gilt ein Ticket des Terminals ([Schritt 10](#kn-werkstatt-s10))
- **3600 s** ohne Eingabe, dann endet das Terminal ([Schritt 10](#kn-werkstatt-s10))
- **28800 s** höchstens dauert eine Sitzung des Terminals ([Schritt 10](#kn-werkstatt-s10))
- **500** Zeichen höchstens im Ziel eines Code-Auftrags ([Schritt 10](#kn-werkstatt-s10))
- **1800 s** arbeitet OpenCode höchstens an einem Code-Auftrag ([Schritt 10](#kn-werkstatt-s10))

#### Einstellen

- Auf dem Modell-Rechner einmal sudo ./install.sh --werkstatt (OpenCode mit fester Version und Prüfsumme).
- Funktionen → Werkstatt: an und aus, „Jede Nacht testen“ mit der Startstunde.
- Zustand → Werkstatt: die vier Aufträge starten, Ergebnisse ansehen, rote Tests noch mal, für Claude kopieren, löschen.
- Entwickeln auf dem Pi: auf dem Panel-Rechner einmal sudo ./install.sh --entwickeln, dann Funktionen → Entwickeln auf dem Pi an; einspielen unter Zustand → Werkstatt → Entwickeln oder mit sudo speech-spark lokal einspielen (zurueck, verwerfen, status).
- Terminal im Browser: Funktionen → Entwickeln auf dem Pi → Terminal im Browser an, dann Zustand → Werkstatt → Entwickeln, Reiter Terminal (frischer Code, zweiter Anmeldeschritt).
- An GitHub geben: sudo speech-spark entwickeln github-schluessel neu, die Zeile auf GitHub als Deploy-Schlüssel mit Schreibrecht eintragen, main per Ruleset schützen, dann Funktionen → Entwickeln auf dem Pi → An GitHub geben an; weitergeben mit sudo speech-spark lokal an-github <thema>.

#### Was du siehst

- Zustand → Werkstatt → Entwickeln: lokale Änderungen mit Commits, Zweige auf GitHub mit Teststand, Einstellungen, der Ablauf und das Terminal; Live zählt offene Terminals, nie Eingaben oder Ausgaben.
- Zustand → Werkstatt: links der Verlauf, rechts ein Ergebnis mit großen Zahlen, was es heißt (etwa „Was heißt rot?“), den roten Tests nach Bereich, Antwort oder Patch und den nächsten Schritten.
- Zustand → Live, Monitoring und die Steuerzentrale: Teil „Werkstatt“ mit Art und Status, nie Inhalte.
- Zustand → Live: Teil „Entwickeln“ mit „lokale Änderungen: N“ und dem letzten festen Grund einer Ablehnung; sudo speech-spark lokal status zeigt dasselbe im Terminal.
- sudo speech-spark lokal zweige: die an GitHub gegebenen Zweige mit Link und dem Stand der GitHub-Tests; oben auf den Admin-Seiten der Hinweis „Gib den Zweig opencode/<thema> einem Claude-Thread zum Prüfen“.

#### Im Code

- `app/panel/werkstattseite.py` `auftrag_geben`: Auftrag vom Panel ([Schritt 1](#kn-werkstatt-s1))
- `app/panel/werkstattseite.py` `nacht_art`: feste Nachtregel ([Schritt 1](#kn-werkstatt-s1))
- `app/werkstatt.py` `pruefen`: feste Regeln eines Auftrags ([Schritt 2](#kn-werkstatt-s2))
- `app/werkstatt.py` `wunsch_nehmen`: root nimmt den Wunsch einmal ([Schritt 3](#kn-werkstatt-s3))
- `app/werkstatt.py` `sandbox`: Grenzen der Sandbox ([Schritt 4](#kn-werkstatt-s4))
- `app/werkstatt.py` `kopie`: Kopie aus dem Klon des Installers ([Schritt 5](#kn-werkstatt-s5))
- `app/werkstatt.py` `git_umgebung`: nur dieser Klon gilt als sicher ([Schritt 5](#kn-werkstatt-s5))
- `app/werkstatt.py` `rechte`: Rechte von OpenCode ([Schritt 7](#kn-werkstatt-s7))
- `app/werkstatt.py` `testlauf`: Selbsttests in Teilen ([Schritt 8](#kn-werkstatt-s8))
- `app/werkstatt.py` `namen_testen`: rote Tests einzeln noch mal ([Schritt 8](#kn-werkstatt-s8))
- `app/panel/werkstattseite.py` `nachtest_namen`: Namen nur aus dem Ergebnis ([Schritt 1](#kn-werkstatt-s1))
- `app/werkstatt.py` `pruefe_ergebnis`: Ergebnis als Daten ([Schritt 9](#kn-werkstatt-s9))
- `app/entwickeln.py` `vorbereiten`: lokale Änderungen holen, prüfen, testen ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `pfade_pruefen`: nur Dateien, die der Dienstnutzer ausführt ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `sandbox`: Grenzen des Schnelltests ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `aufsetzen`: lokale Commits auf die neue Version ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `an_github`: Weg A: Zweig als Bündel, root schiebt ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `ziel_ref`: nur opencode/<thema>, nie main ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `pfade_github`: nie .github, kein Link, kein Untermodul ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `GH_HOSTKEY`: GitHubs fester Hostschlüssel ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `terminal_befehl`: Terminal als spark-dev, abgeschottet ([Schritt 10](#kn-werkstatt-s10))
- `app/panel/entwickelnseite.py` `Terminal`: eine Sitzung im Browser, Grenzen ([Schritt 10](#kn-werkstatt-s10))
- `app/panel/codeauftrag.py` `offer`: Code-Auftrag nur Admin und getippt ([Schritt 10](#kn-werkstatt-s10))
- `app/panel/codeauftrag.py` `CLIENTS`: nur Chat von Panel und Apps ([Schritt 10](#kn-werkstatt-s10))
- `app/entwickeln.py` `auftrag_lauf`: root: OpenCode einmal auf eigenem Zweig ([Schritt 10](#kn-werkstatt-s10))

Selbsttests: `test_werkstatt`, `test_entwickeln`, `test_codeauftrag`

### Post und Kontakte

Die Seiten E-Mail, Kalender und Kontakte und der Assistent lesen dieselben Daten: Postfächer per IMAP, Kalender und Adressbücher per CalDAV und CardDAV beim Anbieter, dazu die Spark-Kalender und das Adressbuch „Auf dem Spark“. Was zuletzt kam, liegt versiegelt im Profil, damit Seite und Antwort sofort da sind; jede Antwort aus dem Vorrat nennt ihren Stand. Kalender- und Kontakte-Apps kommen durch eine eigene Tür.

**Warum:** Mails, Termine und Kontakte sind die privatesten Daten eines Profils und kommen von fremden Leuten. Deshalb sind sie immer Daten, nie Befehle, liegen nur versiegelt auf der Platte, und alles, was nach außen geht (senden, ändern, löschen), braucht einen eigenen Schalter und den Tipp des Menschen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Seite, Frage oder App"])
  s2{{"2. Eine Kalender- oder Kontakte-App?"}}
  s3{{"3. Freigegeben und eingerichtet?"}}
  s4["4. Abruf beim Anbieter"]
  s5{{"5. Rechtzeitig zurück?"}}
  s6["6. Vorrat versiegelt"]
  s7["7. Antwort mit Stand"]
  s8{{"8. Etwas ändern?"}}
  s9["9. Ändern mit Prüfung"]
  s10["10. Tür für Apps"]
  s11(["11. Nur eigene Daten"])
  s1 --> s2
  s2 -->|nein| s3
  s3 -->|ja| s4
  s4 --> s5
  s5 -->|ja| s6
  s6 --> s7
  s7 --> s8
  s8 -->|ja| s9
  s9 --> s10
  s10 --> s11
  s2 -.->|ja| s10
  s3x(["Hinweis mit Weg"])
  s3 -->|nein| s3x
  s5 -.->|nein| s7
  s8 -.->|nein| s11
  s9 -.->|fertig| s11
```

1. <a id="kn-post-s1"></a>**Seite, Frage oder App**: Das Profil öffnet eine eigene Seite (calendars.view für den Kalender, mail.lookup für die Mails) oder fragt den Assistenten, der dieselben Helfer nimmt. Oder eine Kalender- oder Kontakte-App auf dem Handy meldet sich. Für die Seite hängt calendars.view Kalender an, die das Panel selbst macht (calendars.EXTRA, etwa die Geburtstage aus den Kontakten): nur lesen, nichts gespeichert.
2. <a id="kn-post-s2"></a>**Eine Kalender- oder Kontakte-App?**: Apps kommen nicht durch die Anmeldung des Panels, sondern durch kalenderserver.login: Profil-Kennung und App-Passwort.
3. <a id="kn-post-s3"></a>**Freigegeben und eingerichtet?**: Jede Seite braucht ihren Admin-Schalter, das Profil darf nicht gesperrt sein, Gäste nie. Ohne Postfach oder Kalender zeigt die Seite einen Hinweis mit Weg zu den Einstellungen.
4. <a id="kn-post-s4"></a>**Abruf beim Anbieter**: Mails per IMAP über netguard.IMAP4_SSL, das die Adresse prüft; Kalender über eine verschlüsselte Kopie je Kalender, die nur Änderungen holt (kalenderspiegel.objects). Was kommt, ist Text fremder Leute: das Modell bekommt es eingezäunt als Daten.
5. <a id="kn-post-s5"></a>**Rechtzeitig zurück?**: Der Assistent wartet nur kurz (mail.lookup). Ist der Anbieter langsam oder weg, antwortet er aus der letzten Liste oder dem Vorrat, nie mit einer von vor Tagen.
6. <a id="kn-post-s6"></a>**Vorrat versiegelt**: mailvorrat.keep_heads behält die neuesten Kopfzeilen, dazu die zuletzt gelesenen Texte; vorrat.seal versiegelt sie mit dem Schlüssel des Spark im Ordner des Profils.
7. <a id="kn-post-s7"></a>**Antwort mit Stand**: Kommt etwas nicht frisch vom Anbieter, sagt frisch.stand mit festem Satz, von wann es ist („Stand gestern 18:00“). Die Seiten zeigen sofort, was da ist, und laden im Hintergrund nach.
8. <a id="kn-post-s8"></a>**Etwas ändern?**: Lesen ist alles, was ohne weitere Schalter geht. Ein Bestätigungscode aus einer neuen Mail wird mit eigenem Schalter nur eine Mitteilung aufs genutzte Gerät (mailcode.arrived), nie über Telegram, nie im Log; sagt die Mail, wie lange er gilt (mailcode.valid_until), ist die Mitteilung danach überall weg.
9. <a id="kn-post-s9"></a>**Ändern mit Prüfung**: Eine Mail geht erst nach dem Vorschau-Blatt und dem Tipp auf Senden raus (senden.preview, senden.send, höchstens 30 am Tag). „Später senden“ legt sie bis zur Zeit versiegelt ab (senden.later); brach ein Senden ab, geht sie nie ein zweites Mal. „Alle Mails hier einordnen“ (einordnen.start) schlägt erst vor und verschiebt nach festen Regeln erst nach dem Tipp, mit Rückgängig. Was Mail-Regeln und „Postfach aufräumen“ von selbst verschieben, steht 30 Tage mit seiner Message-ID in einer Merkliste (mailregeln.spark_moved); legt die Person so eine Mail woandershin, etwa zurück in den Posteingang, fasst kein Sortierer sie wieder an. Mit „Sortieren aus Korrekturen lernen“ zählt das als Korrektur (mailregeln.correct, auch der Ordner „Falsch sortiert“): der Absender wird Ausnahme der Regel, nach 3 Korrekturen in 30 Tagen pausiert sie, eine Karte fragt; nur Kopfzeilen, die Entscheidung trifft nie das Modell. Hatte das Modell die Mail einsortiert, fragt die Karte „Mails von … immer nach …?“ (eine Regel nur per Knopf), und für „Falsch sortiert“ darf das Modell nur aus Domain und Ordnernamen einen vorhandenen Ordner vorschlagen (mailregeln.model_hint, tidy.suggest_folder; jede andere Antwort wird verworfen). Nach „Regel anlegen“ entscheidet die neue Regel: „Postfach aufräumen“ fragt bei diesem Absender nicht mehr (mailregeln.settle). Unter E-Mail → Regeln stehen die Korrekturen (mailregeln.fix_list) mit „Rückgängig“ (mailregeln.undo_fix nimmt Ausnahme und Pause zurück, verschiebt nie eine Mail). contacts.save schreibt eine Karte mit If-Match zurück: hat sie sich inzwischen geändert, wird nichts überschrieben.
10. <a id="kn-post-s10"></a>**Tür für Apps**: kalenderserver.login weist fremde Webseiten ab, sperrt falsche Passwörter wie eine PIN, hält Mein Notaus und den Schalter ein und zählt die Lastgrenze. Danach sieht die App nur die Spark-Kalender und das Adressbuch „Auf dem Spark“ des Profils; kontaktserver._write nimmt je Karte eine vCard, höchstens 2000, und schreibt nur mit „Kontakte ändern“.
11. <a id="kn-post-s11"></a>**Nur eigene Daten**: Kein Profil sieht die Post, Termine oder Kontakte eines anderen, außer einem Kalender, den der Besitzer teilt.

**Beispiele:** Wie viele ungelesene Mails?: Antwort aus dem Postfach, frisch. · Postfach antwortet nicht: Antwort aus dem Vorrat mit Stand. · Mail senden: Erst nach dem Tipp auf Senden. · Kontakte-App des iPhone: Nur das Adressbuch „Auf dem Spark“.

#### Zahlen (aus dem Code)

- **4** Postfächer höchstens je Profil ([Schritt 3](#kn-post-s3))
- **15 s** wartet ein Postfach höchstens ([Schritt 4](#kn-post-s4))
- **300** Kopfzeilen je Postfach im Vorrat ([Schritt 6](#kn-post-s6))
- **40** Mailtexte je Profil im Vorrat ([Schritt 6](#kn-post-s6))
- **30** Mails höchstens am Tag ([Schritt 9](#kn-post-s9))
- **30 Tage** merkt sich der Spark, was er verschoben hat ([Schritt 9](#kn-post-s9))
- **3** Korrekturen pausieren eine Regel ([Schritt 9](#kn-post-s9))
- **2000** Karten im Adressbuch „Auf dem Spark“ ([Schritt 10](#kn-post-s10))

#### Einstellen

- Funktionen → Post und Kontakte: E-Mail lesen, Mails ordnen und senden, Kalender, Kontakte, Kontakte ändern, Kalender-Server und Kontakte für Kontakte-Apps.
- Postfächer, Kalender und Adressbücher richtet jedes Profil auf seiner Seite unter Einstellungen ein.

#### Was du siehst

- Die Seiten E-Mail, Kalender und Kontakte im Menü, auf dem iPhone unter Assistent.
- Zustand → Live: Abrufe, Vorrat und Türen nur mit Art, Anzahl und Status, nie Inhalte.

#### Im Code

- `app/panel/mail.py` `lookup`: Mails mit Stand ([Schritt 1](#kn-post-s1), [Schritt 5](#kn-post-s5), [Schritt 7](#kn-post-s7))
- `app/panel/calendars.py` `view`: Termine für die Seite ([Schritt 1](#kn-post-s1))
- `app/panel/netguard.py` `IMAP4_SSL`: IMAP nur zu geprüften Adressen ([Schritt 4](#kn-post-s4))
- `app/panel/kalenderspiegel.py` `objects`: Kalender-Kopie holt Änderungen ([Schritt 4](#kn-post-s4))
- `app/panel/mailvorrat.py` `keep_heads`: Vorrat der Kopfzeilen ([Schritt 6](#kn-post-s6))
- `app/panel/vorrat.py` `seal`: versiegelt auf der Platte ([Schritt 6](#kn-post-s6))
- `app/panel/frisch.py` `stand`: Stand mit Tag ([Schritt 7](#kn-post-s7))
- `app/panel/senden.py` `preview`: Vorschau-Blatt ([Schritt 9](#kn-post-s9))
- `app/panel/senden.py` `send`: senden nach dem Tipp ([Schritt 9](#kn-post-s9))
- `app/panel/senden.py` `later`: später senden, versiegelt ([Schritt 9](#kn-post-s9))
- `app/panel/einordnen.py` `start`: einen Ordner einordnen, erst Vorschlag ([Schritt 9](#kn-post-s9))
- `app/panel/mailregeln.py` `spark_moved`: was der Spark verschoben hat, kein Ping-Pong ([Schritt 9](#kn-post-s9))
- `app/panel/mailregeln.py` `model_hint`: das Modell schlägt nur einen vorhandenen Ordner vor ([Schritt 9](#kn-post-s9))
- `app/panel/mailcode.py` `arrived`: Bestätigungscode als Mitteilung ([Schritt 8](#kn-post-s8))
- `app/panel/contacts.py` `save`: Karte zurück mit If-Match ([Schritt 9](#kn-post-s9))
- `app/panel/kalenderserver.py` `login`: Tür für Kalender- und Kontakte-Apps ([Schritt 2](#kn-post-s2), [Schritt 10](#kn-post-s10))
- `app/panel/kontaktserver.py` `_write`: Karte einer Kontakte-App ([Schritt 10](#kn-post-s10))

Selbsttests: `test_mailvorrat`, `test_vorrat`, `test_mails_senden`, `test_kalenderserver`, `test_kontaktserver`, `test_kontakte_seite`, `test_kalenderspiegel`, `test_mailcode`, `test_einordnen`, `test_mailregeln`, `test_tidy`, `test_mail_lernen`

### Fernzugang

Der Fernzugang öffnet Shell, Dateien und Bildschirm eines eigenen Servers im Browser, ohne offenen Port dort: der Anker auf dem Server verbindet sich selbst zum Panel, das Panel spricht SSH durch diese Leitung. Dazu die Spontanhilfe: eine Person teilt ihren Bildschirm mit einer Nummer. Nur für Admins, nie für Gäste, kein Werkzeug des Sprachmodells.

**Warum:** Eine Shell auf einem Server ist das Mächtigste, was das Panel öffnen kann. Deshalb eine eigene Schranke vor der Seite (entsperren mit Code oder Passkey), ein Einmal-Ticket je Fenster, ein beim Koppeln angehefteter Host-Schlüssel und Logs nur mit festen Wörtern: was auf dem Server getippt wird und was er zeigt, speichert das Panel nie.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Admin öffnet den Fernzugang"])
  s2{{"2. Seite entsperrt?"}}
  s3["3. Koppeln"]
  s4["4. Ticket für das Fenster"]
  s5{{"5. Anderer Host-Schlüssel?"}}
  s6["6. Shell, Dateien, Bildschirm"]
  s7["7. Spontanhilfe"]
  s8(["8. Logs und Verlauf"])
  s1 --> s2
  s2 -->|ja| s3
  s3 --> s4
  s4 --> s5
  s5 -->|nein| s6
  s6 --> s7
  s7 --> s8
  s2x(["Gesperrt, nichts zu sehen"])
  s2 -->|nein| s2x
  s5x(["Keine Verbindung"])
  s5 -->|ja| s5x
```

1. <a id="kn-fernzugang-s1"></a>**Admin öffnet den Fernzugang**: Funktionen → Fernzugang zu Servern ist standardmäßig aus (fernzugang.admin_on) und nur für Admins mit zweitem Schritt; Gäste und das Sprachmodell erreichen ihn nie.
2. <a id="kn-fernzugang-s2"></a>**Seite entsperrt?**: Ein Code oder Passkey entsperrt die Seite für 5 bis 120 Minuten, nur für diese Anmeldung (in der eigenen iPhone-App für deren Schlüssel, fernzugang._tor) und vom selben Ort (fernzugang.entsperrt_bis); Sperren, Abmelden und Notaus sperren sofort, ein Neustart auch.
3. <a id="kn-fernzugang-s3"></a>**Koppeln**: „Koppeln“ fragt den Code jedes Mal neu (fernzugang.admin_pair) und zeigt eine Zeile für den Server mit einem Einmal-Code, 10 Minuten gültig, dazu einen Einmal-Link mit QR-Code, der auf dem neuen System nur diese Zeile zeigt, nie den Code (fernzugang.link_check). Windows: der Link gibt einmal die Datei spark-anker-einrichten.cmd (fernzugang.link_file) mit Einmal-Schlüssel statt Code; das System wartet dann, bis der Admin es mit Code oder Passkey bestätigt (fernzugang.admin_confirm). Höchstens 10 Systeme; jedes bekommt einen eigenen SSH-Schlüssel des Panels, sein Host-Schlüssel wird angeheftet.
4. <a id="kn-fernzugang-s4"></a>**Ticket für das Fenster**: „Shell“ gibt ein Einmal-Ticket (fernzugang.admin_session), das 30 Sekunden lang genau ein Web-Terminal öffnet (fernzugang.terminal_ws); höchstens 8 Sitzungen zugleich. Jede ist ein Reiter; nebeneinander, 2 × 2 oder als Übersicht zeigt nur die Seite mehrere zugleich, am Panel bleibt jede für sich. „An alle senden“ (fernzugang.admin_alle, eigener Schalter, aus) schreibt eine geprüfte Zeile in mehrere Shells der eigenen Anmeldung.
5. <a id="kn-fernzugang-s5"></a>**Anderer Host-Schlüssel?**: Zeigt der Server einen anderen Host-Schlüssel als beim Koppeln, gibt es keine Verbindung (fernzugang.hostkey_wrong); nach einer Neuinstallation entfernen und neu koppeln.
6. <a id="kn-fernzugang-s6"></a>**Shell, Dateien, Bildschirm**: SSH läuft durch den Kanal des Ankers; reißt das Fenster ab, wartet die Shell 120 Sekunden. Ein Lebenszeichen alle 5 Sekunden misst Laufzeit und Rate; die Ausgabe wartet in höchstens 32 Stücken auf das Fenster, dann bremst SSH den Server (Gegendruck). Dateien über SFTP in derselben Verbindung (ferndateien.listing; die Seite liest den gezeigten Ordner still im Takt neu, das zählt nie als Nutzung, der Leerlauf trennt trotzdem), Laden mit Einmal-Link für 60 Sekunden; große Dateien in Teilen von 8 MB MB mit SHA-256 je Stück (ferngross.upload_piece). Als root oder ein anderer Benutzer nur, wenn der Server selbst es freigab (sudoers nur für seinen sftp-server mit -R) und der Admin es je System eingeschaltet hat (fernals.choose); Schreiben mit frischem Code. Der Bildschirm geht über guacd nur auf 127.0.0.1 (fernbild.GUACD), höchstens 15 Bilder je Sekunde; guacd 1.6.0 baut der Spark selbst aus Apaches Quelltext, fest mit SHA-256 (fernbild.dienst sagt der Seite, warum er fehlt). Unter Windows richtet der Anker ab 1.10.0 (fernbild.ANKER_WIN) TightVNC nur auf 127.0.0.1 ein, gepinnt mit SHA-256 und Signatur; das Panel nimmt diese Art nur von einem Windows-Anker (fernbild.anchor_screen). Der Assistent (fernzugang.admin_help) fragt nur das eigene Modell und schlägt vor, getippt wird nie von selbst. Notizen je System liegen versiegelt, 10 Fassungen bleiben; das Modell liest sie nur mit Haken (fernnotiz.fuer_modell). Ordner ordnen nur die Liste (fernordner.view), höchstens 30; Rechte bleiben je System. Webdienste kommen über die Tunnel-Tür auf Port 31090, eine eigene Herkunft, nie die des Panels (fernweb.verbindung): ohne Cookies des Panels und ohne Anmeldung, die Cookies jedes Dienstes für sich, einbetten darf nur das Panel. Ziele nur nach festen Regeln (fernweb.ziel_ok), die der Anker selbst noch einmal prüft: 127.0.0.1 dort und die eigenen Adressen des Systems, die nur der Anker selbst meldet (fernweb.eigen_von), private Adressen nur mit „Netz dahinter“, nie die Netze des Spark. Anders als die Shell geht das nicht als SSH Ende zu Ende, sondern durch die TLS-Leitung des Ankers mit angeheftetem Zertifikat; höchstens 4 Tunnel mit je 8 Verbindungen und Gegendruck. sshTermy als Jump-Host (fernsshtermy.kanal, eigener Schalter, aus): sshTermy auf dem Rechner eines Admins spricht SSH Ende zu Ende mit dem Server, das Panel reicht nur Bytes durch den Anker; koppeln nur der Admin im Browser mit frischem Code (fernsshtermy.admin_koppeln), höchstens 5 Geräte, jeder Weg prüft Schalter, Notaus, Schlüssel, Rolle und Entsperrung (fernsshtermy._pruefen); ein Kanal endet nach dem Leerlauf, spätestens nach 12 Stunden. Die Schlüssel trägt nur root am Server ein, der Anker meldet nur ihre Fingerabdrücke (fernsshtermy.anker_schluessel).
7. <a id="kn-fernzugang-s7"></a>**Spontanhilfe**: Eine Hilfe (spontanhilfe.admin_new) gibt eine Nummer für 10 Minuten, nach 5 falschen ist sie tot. Der Bildschirm geht per WebRTC direkt zwischen den zwei Browsern, von unterwegs über TURN auf tars; das Panel vermittelt nur. Steuern (spontansteuern.program_ws) geht über das Programm SparkHilfe mit einem Einmal-Schlüssel für 10 Minuten; Bilder und Eingaben laufen dann durch das Panel. Das Programm baut nur GitHub; der Spark holt es täglich aus dem Release (spontansteuern.fetch), nur mit passender Signatur, Größe und SHA-256, und gibt es nur aus seinem Speicher weiter. Unter Linux X11 gibt es keine Datei: die Seite zeigt die Zeile des Ankers ohne Geheimnis (spontansteuern._zeile), den Schlüssel fügt die Person im Terminal ein; das Programm schickt PNG-Bilder. Am Mac nur mit Developer ID und Notarisierung; der Spark behält die Zip-Datei nur ohne Teile außerhalb der App und mit Ticket (spontansteuern.mac_teile) und packt sie je Hilfe im Speicher neu, mit Adresse und Schlüssel im Namen der App (spontansteuern.mac_zip). Nummer und falsche Schlüssel zählen je Adresse, Datei und Programm erst nach dem richtigen Schlüssel je Hilfe (spontanhilfe.rate), weil von außen alle die Adresse des Reverse-Proxys haben. Der Dienst-Wächter erwartet nur Releases, die es auf GitHub gibt (spontansteuern.erwartet), einen Teil je Release.
8. <a id="kn-fernzugang-s8"></a>**Logs und Verlauf**: Logs nur mit festen Wörtern und Zahlen (fernzugang.log), der Verlauf nur Zeit, System, Admin, Art und Dauer (fernzugang.verlauf_add). Der Notaus schließt jede Leitung (fernzugang.notaus_close).

**Beispiele:** Shell öffnen: Entsperrt, Ticket, Host-Schlüssel passt: die Shell läuft. · Server neu installiert: Anderer Host-Schlüssel: keine Verbindung. · Seite gesperrt: Erst mit Code oder Passkey entsperren.

#### Zahlen (aus dem Code)

- **10 min** gilt ein Einmal-Code zum Koppeln ([Schritt 3](#kn-fernzugang-s3))
- **30 s** gilt ein Ticket für ein Fenster ([Schritt 4](#kn-fernzugang-s4))
- **120 s** wartet eine abgerissene Shell ([Schritt 6](#kn-fernzugang-s6))
- **10** gekoppelte Systeme höchstens ([Schritt 3](#kn-fernzugang-s3))
- **15** Bilder je Sekunde höchstens ([Schritt 6](#kn-fernzugang-s6))
- **10** Fassungen einer Notiz bleiben ([Schritt 6](#kn-fernzugang-s6))
- **30** Ordner höchstens ([Schritt 6](#kn-fernzugang-s6))
- **8 MB MB** ist ein Stück einer großen Datei ([Schritt 6](#kn-fernzugang-s6))
- **4** Webdienste gleichzeitig offen höchstens ([Schritt 6](#kn-fernzugang-s6))
- **8** Verbindungen je Webdienst zugleich höchstens ([Schritt 6](#kn-fernzugang-s6))
- **31090** Port der Tunnel-Tür ([Schritt 6](#kn-fernzugang-s6))
- **5** sshTermy-Geräte höchstens ([Schritt 6](#kn-fernzugang-s6))
- **12 h** bleibt ein sshTermy-Kanal höchstens offen ([Schritt 6](#kn-fernzugang-s6))
- **10 min** gilt eine Nummer der Spontanhilfe ([Schritt 7](#kn-fernzugang-s7))

#### Einstellen

- Funktionen → Fernzugang zu Servern: einschalten, Systeme koppeln, Bildschirm, Webdienste, sshTermy als Jump-Host, Spontanhilfe, Notizen und Ordner.

#### Was du siehst

- Zustand → Live: offene Sitzungen und Anker nach Art und Anzahl, nie ein Inhalt.

#### Im Code

- `app/panel/fernzugang.py` `entsperrt_bis`: wie lange die Seite entsperrt ist ([Schritt 2](#kn-fernzugang-s2))
- `app/panel/fernzugang.py` `admin_pair`: Koppeln mit Einmal-Code ([Schritt 3](#kn-fernzugang-s3))
- `app/panel/fernzugang.py` `link_file`: Windows: die Datei spark-anker-einrichten.cmd mit Einmal-Schlüssel, einmal ([Schritt 3](#kn-fernzugang-s3))
- `app/panel/fernzugang.py` `admin_confirm`: neues System erst nach Bestätigung mit Code oder Passkey ([Schritt 3](#kn-fernzugang-s3))
- `app/panel/fernzugang.py` `terminal_ws`: das Web-Terminal mit Ticket ([Schritt 4](#kn-fernzugang-s4))
- `app/panel/fernzugang.py` `hostkey_wrong`: angehefteter Host-Schlüssel ([Schritt 5](#kn-fernzugang-s5))
- `app/panel/ferndateien.py` `listing`: Dateien über SFTP ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernals.py` `choose`: Dateien als anderer Benutzer: nur mit beiden Zustimmungen ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernbild.py` `GUACD`: guacd nur auf 127.0.0.1 ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernbild.py` `anchor_screen`: Bildschirm-Passwort an den Anker, TightVNC nur für Windows ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/spontanhilfe.py` `admin_new`: eine neue Spontanhilfe ([Schritt 7](#kn-fernzugang-s7))
- `app/panel/spontansteuern.py` `program_ws`: Steuern: der Socket des Programms SparkHilfe ([Schritt 7](#kn-fernzugang-s7))
- `app/panel/spontansteuern.py` `fetch`: SparkHilfe aus dem Release: Signatur, Größe und SHA-256 geprüft ([Schritt 7](#kn-fernzugang-s7))
- `app/panel/spontansteuern.py` `mac_teile`: Mac: nur eine vollständige App mit Ticket ([Schritt 7](#kn-fernzugang-s7))
- `app/panel/spontansteuern.py` `mac_zip`: Mac: je Hilfe neu gepackt, Schlüssel nur im Namen der App ([Schritt 7](#kn-fernzugang-s7))
- `app/panel/spontansteuern.py` `_zeile`: Linux X11: die Zeile ohne Geheimnis, der Schlüssel getrennt ([Schritt 7](#kn-fernzugang-s7))
- `app/panel/fernzugang.py` `notaus_close`: Notaus schließt jede Leitung ([Schritt 8](#kn-fernzugang-s8))
- `app/panel/fernnotiz.py` `fuer_modell`: die Notiz nur mit Haken für das Modell ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernordner.py` `view`: Ordner: nur die Reihenfolge der Liste ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/ferngross.py` `upload_piece`: große Datei: ein Stück nur ganz und mit passender SHA-256 ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernweb.py` `ziel_ok`: Webdienste: wohin ein Tunnel darf ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernweb.py` `eigen_von`: Webdienste: die eigenen Adressen des Systems, wie sein Anker sie meldet ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernweb.py` `verbindung`: die Tunnel-Tür: Köpfe umgeschrieben, Cookies getrennt ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernsshtermy.py` `kanal`: sshTermy: der Kanal zu einem System, nur Bytes ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernsshtermy.py` `_pruefen`: sshTermy: Schalter, Notaus, Schlüssel, Rolle und Entsperrung je Anfrage ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernsshtermy.py` `admin_koppeln`: sshTermy koppeln: nur der Admin im Browser mit frischem Code ([Schritt 6](#kn-fernzugang-s6))
- `app/panel/fernsshtermy.py` `anker_schluessel`: sshTermy: der Anker meldet nur Fingerabdrücke ([Schritt 6](#kn-fernzugang-s6))

Selbsttests: `test_fernzugang`, `test_fernbild`, `test_spontanhilfe`, `test_ferngross`, `test_fernweb`, `test_fernsshtermy`, `test_fernals`, `test_spontansteuern`, `test_sparkhilfe_linux`, `test_sparkhilfe_mac`

### Fern-Server

Ein Fern-Server ist ein eigener Rechner (Linux oder Mac) im Heimnetz oder im Internet, auf dem der Anker läuft: ein kleines Programm, das sich selbst zum Panel verbindet und dort den Weg zu seinem SSH öffnet.

**Warum:** So braucht der Server keinen offenen Port und keine Weiterleitung im Router: die Leitung geht von ihm hinaus, wie ein Browser von unterwegs. Das Panel kennt jeden Anker an seinem eigenen Schlüssel.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Eine Zeile auf dem Server"])
  s2["2. Koppeln mit dem Einmal-Code"]
  s3{{"3. Schlüssel bekannt?"}}
  s4["4. Leitung nach draußen"]
  s5["5. Kanal zum eigenen SSH"]
  s7["6. Aktualisieren"]
  s6(["7. Entfernen"])
  s1 --> s2
  s2 --> s3
  s3 -->|ja| s4
  s4 --> s5
  s5 --> s7
  s7 --> s6
  s3x(["Abgewiesen"])
  s3 -->|nein| s3x
```

1. <a id="kn-fernserver-s1"></a>**Eine Zeile auf dem Server**: Die Seite zeigt eine Zeile aus der Adresse, auf der der Browser ist (fernzugang.command); sie lädt den Anker vom eigenen Panel und richtet ihn als eigenen Systemdienst ein. Dieselbe Zeile ohne sudo dient der Spontanhilfe einmal (hilfe, steuern) und richtet nichts ein.
2. <a id="kn-fernserver-s2"></a>**Koppeln mit dem Einmal-Code**: Der Anker meldet sich einmal mit dem Code (fernzugang.anker_pair) und bekommt seinen Geräteschlüssel; das Panel behält davon nur den SHA-256, dazu Host-Schlüssel und Name. Im Heimnetz nennt das Panel dazu seine eigene Adresse dort mit der SHA-256 seines Zertifikats; der Anker versucht sie zuerst.
3. <a id="kn-fernserver-s3"></a>**Schlüssel bekannt?**: Jede Verbindung des Ankers (fernzugang.anker_ws) zeigt den Geräteschlüssel; unbekannt oder entfernt heißt abgewiesen (fernzugang.by_key), mit Rate-Limit.
4. <a id="kn-fernserver-s4"></a>**Leitung nach draußen**: Der Anker hält eine WebSocket-Leitung mit TLS zum Panel, direkt im Heimnetz oder über den Reverse-Proxy, mit Lebenszeichen alle 20 Sekunden; jede Nachricht höchstens 65536 Bytes.
5. <a id="kn-fernserver-s5"></a>**Kanal zum eigenen SSH**: Nur auf Bitte des Panels öffnet der Anker einen Kanal zu seinem sshd auf 127.0.0.1 (binnen 15 Sekunden); angemeldet wird als Benutzer spark nur mit dem Schlüssel des Panels, sudo nur, wenn der Admin es dort einträgt.
6. <a id="kn-fernserver-s7"></a>**Aktualisieren**: „Aktualisieren“ schickt einem Anker ab 1.3.0, der online und ohne offene Sitzung ist, die neue Version über seinen Kanal (fernanker.admin_update), nie einen Schritt zurück. Der Anker lädt das Programm nur vom eigenen Panel und prüft SHA-256 und die Unterschrift mit dem beim Koppeln angehefteten Schlüssel (fernanker.stand); erreicht die neue Version das Panel nicht, geht er zur alten zurück. Ältere Anker bekommen eine Zeile zum Einfügen.
7. <a id="kn-fernserver-s6"></a>**Entfernen**: „Entfernen“ lässt den Anker sich selbst abbauen und meldet es (fernzugang.anker_removed); ein entfernter, der nie wiederkommt, ist nach 90 Tagen vergessen.

**Beispiele:** Server einrichten: Gekoppelt und online. · Alter Schlüssel nach dem Entfernen: Abgewiesen.

#### Zahlen (aus dem Code)

- **20 s** Lebenszeichen auf der Leitung ([Schritt 4](#kn-fernserver-s4))
- **65536 Bytes** eine Nachricht höchstens ([Schritt 4](#kn-fernserver-s4))
- **90** Tage, bis ein entfernter vergessen ist ([Schritt 7](#kn-fernserver-s6))

#### Einstellen

- Funktionen → Fernzugang zu Servern: Koppeln, Entfernen, Bildschirm einrichten.

#### Was du siehst

- Funktionen → Dienst-Wächter: ein Anker, der zu lange offline ist.

#### Im Code

- `app/panel/fernzugang.py` `command`: die eine Zeile ([Schritt 1](#kn-fernserver-s1))
- `app/panel/fernzugang.py` `anker_pair`: Koppeln des Ankers ([Schritt 2](#kn-fernserver-s2))
- `app/panel/fernzugang.py` `anker_ws`: die Leitung des Ankers ([Schritt 3](#kn-fernserver-s3))
- `app/panel/fernzugang.py` `by_key`: Anker am Schlüssel erkennen ([Schritt 3](#kn-fernserver-s3))
- `app/panel/fernzugang.py` `anker_removed`: Abbau gemeldet ([Schritt 7](#kn-fernserver-s6))
- `app/panel/fernanker.py` `admin_update`: Aktualisieren über den Kanal ([Schritt 6](#kn-fernserver-s7))
- `app/panel/fernanker.py` `stand`: signierter Stand des Programms ([Schritt 6](#kn-fernserver-s7))

Selbsttests: `test_fernzugang`

### journald

Alle Dienste des Spark schreiben ihre Zeilen in einen eigenen Bereich des Systemjournals (Namespace speech-spark), mit eigener Grenze für Platz und Alter. Das Panel liest diese Zeilen nur für den Admin, schwärzt Geheimnisse und ordnet sie nach festen Wörtern.

**Warum:** Logs sollen zeigen, was passiert, ohne zu verraten, was jemand gefragt hat. Und ein gesprächiger Dienst darf weder die Platte füllen noch die anderen Logs des Systems verdrängen.

#### Ablauf

```mermaid
flowchart TD
  s1(["1. Ein Dienst schreibt eine Zeile"])
  s2["2. Feste Wörter und Zahlen"]
  s3{{"3. Ausführlich an?"}}
  s4["4. Abfragen still"]
  s5["5. Eigener Bereich mit Grenze"]
  s6["6. Admin öffnet die Diagnose"]
  s7{{"7. Filter aus der festen Liste?"}}
  s8["8. Journal lesen"]
  s9["9. Geheimnisse schwärzen"]
  s10["10. Bereich und Stufe nach Regeln"]
  s11["11. Zählen und Hinweis"]
  s12(["12. Zeilen ans Panel"])
  s1 --> s2
  s2 --> s3
  s3 -->|nein| s4
  s4 --> s5
  s5 --> s6
  s6 --> s7
  s7 -->|ja| s8
  s8 --> s9
  s9 --> s10
  s10 --> s11
  s11 --> s12
  s3x(["Zusätzliche Zeilen mit Zahlen"])
  s3 -->|ja| s3x
  s7x(["Abgelehnt (400)"])
  s7 -->|nein| s7x
```

1. <a id="kn-journal-s1"></a>**Ein Dienst schreibt eine Zeile**: Panel, ASR, TTS, Engines und Wächter schreiben mit print. systemd gibt die Zeile an das Journal; jede Einheit hat LogNamespace=speech-spark.
2. <a id="kn-journal-s2"></a>**Feste Wörter und Zahlen**: Jede Zeile des Panels beginnt mit einem Wort aus logfilter.AREAS (36 Bereiche) und trägt nur feste Wörter und Zahlen. Ein Profil steht dort nur über profiles.log_name: sein Name nur mit seiner Zustimmung, sonst „Profil“ und das Ende der ID. test_log_luecken verlangt für jede Aktion eine Zeile je Ergebnis.
3. <a id="kn-journal-s3"></a>**Ausführlich an?**: Für einige Bereiche kann der Admin zusätzliche Zeilen einschalten, höchstens 240 Minuten. Auch sie tragen nur Zahlen und Entscheidungen; ein Neustart schaltet sie aus.
4. <a id="kn-journal-s4"></a>**Abfragen still**: Erfolgreiche Statusabfragen, die das Panel alle paar Sekunden stellt, schreiben keine Zeile.
5. <a id="kn-journal-s5"></a>**Eigener Bereich mit Grenze**: install.sh schreibt die Grenze für Platz und Alter aus logs.max_mb und logs.keep_days. Ältere Zeilen löscht journald selbst. Eine Änderung wirkt nach dem nächsten Update oder install.sh. Die letzten Zeilen eines Dienstes liest common.journal nur aus diesem Bereich; hat er dort nichts, bleibt die Anzeige leer. Das Systemjournal fragt es nur auf einem Rechner ohne diesen Bereich, sonst stünden Wochen alte Fehler da wie neue.
6. <a id="kn-journal-s6"></a>**Admin öffnet die Diagnose**: Nur der Admin, höchstens 60 Abrufe pro Minute.
7. <a id="kn-journal-s7"></a>**Filter aus der festen Liste?**: Bereiche, Zeitfenster (bis 24 Stunden) und Zeilenzahl (bis 1000) kommen nur aus festen Listen. Nichts, was der Browser schickt, erreicht eine Shell.
8. <a id="kn-journal-s8"></a>**Journal lesen**: read_journal fragt journalctl mit dem Namespace, bei alten Installationen ohne ihn das System-Journal. Höchstens 20000 Zeilen und 2 MB Text.
9. <a id="kn-journal-s9"></a>**Geheimnisse schwärzen**: redact ersetzt Telegram-Tokens, Bearer-Schlüssel, key=, token=, password= und Anmeldungen in Adressen durch Sternchen, bevor eine Zeile das Panel verlässt.
10. <a id="kn-journal-s10"></a>**Bereich und Stufe nach Regeln**: parse ordnet jede Zeile nach ihrem ersten Wort einem Bereich zu. Fehler und Warnungen erkennt es an festen Wörtern; bei Web-Anfragen zählt nur der Statuscode, bei Update-Zeilen nie der Betreff, und eine Null wie „0 errors“ oder „fehler=0“ ist kein Fehler.
11. <a id="kn-journal-s11"></a>**Zählen und Hinweis**: summary zählt je Bereich und Stufe, zeichnet einen kleinen Verlauf und hängt an den neuesten Fehler einen festen Hinweis mit Weg.
12. <a id="kn-journal-s12"></a>**Zeilen ans Panel**: Das Panel zeigt die neuesten passenden Zeilen. Sie liegen nur im Journal dieses Spark, nie in einer Sicherung.

**Beispiele:** Fehler der Websuche ansehen: Zeile im Bereich Suche mit festem Hinweis. · Zeitfenster aus dem Browser verändert: Abgelehnt, journalctl wird nicht gefragt. · Speicher-Lauf eines Profils: Zeile „speicher: lauf …“ mit Zahlen, das Profil nur als Kürzel.

#### Zahlen (aus dem Code)

- **36** Bereiche der Diagnose ([Schritt 2](#kn-journal-s2))
- **20000** Zeilen pro Abruf höchstens gelesen ([Schritt 8](#kn-journal-s8))
- **2 MB** Journal-Text pro Abruf höchstens ([Schritt 8](#kn-journal-s8))
- **1000** Zeilen höchstens angezeigt ([Schritt 7](#kn-journal-s7))
- **240** Minuten „Ausführlich“ höchstens ([Schritt 3](#kn-journal-s3))

#### Einstellen

- In den Einstellungen unter Betrieb, Abschnitt Logs: wie viel Platz das Journal höchstens nimmt und wie lange es Zeilen aufbewahrt (wirkt nach dem nächsten Update).

#### Was du siehst

- Zustand → Logs → Diagnose: Filter nach Bereich, Zähler, kleiner Verlauf und der neueste Fehler mit Hinweis.
- Zustand → Logs: die letzten Zeilen jedes Dienstes.

#### Im Code

- `app/panel/logfilter.py` `AREAS`: die festen Bereiche ([Schritt 2](#kn-journal-s2))
- `app/panel/logfilter.py` `logfilter`: der Abruf: nur feste Listen ([Schritt 6](#kn-journal-s6))
- `app/panel/logfilter.py` `read_journal`: Namespace zuerst, Grenzen ([Schritt 8](#kn-journal-s8))
- `app/panel/logfilter.py` `redact`: Geheimnisse schwärzen ([Schritt 9](#kn-journal-s9))
- `app/panel/logfilter.py` `parse`: Bereich und Stufe ([Schritt 10](#kn-journal-s10))
- `app/panel/logfilter.py` `summary`: Zähler, Verlauf, Hinweis ([Schritt 11](#kn-journal-s11))
- `app/panel/logfilter.py` `detail`: Ausführlich, nur Zahlen ([Schritt 12](#kn-journal-s12))
- `app/common.py` `JOURNAL_NAMESPACE`: der eigene Bereich ([Schritt 5](#kn-journal-s5))
- `app/common.py` `journal`: letzte Zeilen eines Dienstes ([Schritt 5](#kn-journal-s5))
- `app/common.py` `quiet_access_log`: Statusabfragen still ([Schritt 4](#kn-journal-s4))
- `app/panel/profiles.py` `log_name`: Profil nur mit Zustimmung beim Namen ([Schritt 2](#kn-journal-s2))

Selbsttests: `test_logfilter`, `test_log_luecken`
<!-- /technik:knoten -->

## So bleibt die Doku aktuell

Bei jeder Änderung gilt (Richtlinie Teil 1, Punkt „Technik-Doku“):

1. Ein neues Modul bekommt seine Gruppe und eine Zeile in `technik.MODULE`.
2. Eine neue Datei unter `state/` kommt in `backup.STATE_FILES` (gesichert) oder `backup.STATE_LOCAL` (mit Grund, warum nicht), dazu ihre Zeile in `technik.INHALT`. Eine neue Datei unter `users/ID/` kommt in `speicher.AREAS` oder `speicher.LOCAL` und in `technik.INHALT`. Ist sie versiegelt, kommt sie in `technik.VERSCHLUESSELT`.
3. Ändert sich der Weg einer Anfrage, werden `technik.KNOTEN`, `KANTEN` und `SCHRITTE` angepasst.
4. Danach `python3 app/panel/hilfe.py --docs` ausführen. Das schreibt diese Seite, die englische Fassung und den Hilfe-Index neu.

5. Ändert sich, wie ein Kasten arbeitet, wird seine Seite in `technik_knoten.SEITEN_DATEN` im selben Commit angepasst. Jede Seite trägt einen Fingerabdruck (`stand`) des Codes, den sie beschreibt; ändert sich dieser Code, wird `test_technik` rot, bis die Seite geprüft und der neue Fingerabdruck eingetragen ist. Der Test nennt ihn.

`test_technik` prüft alle fünf Punkte.
