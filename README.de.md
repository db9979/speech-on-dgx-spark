# Speech

[English](README.md) | **Deutsch** · Idee: Dominik Bornhäußer

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-support-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/zquu1xu570)

Spark ist ein Sprach-Assistent mit Webportal, Profilen und Monitoring für einen Raspberry Pi 5. Die Modelle bringt er nicht selbst mit: Sprachmodell, Hilfsmodell, Bildverständnis, Spracherkennung, Sprachausgabe und Bilder kommen von OpenAI-kompatiblen Endpunkten im Heimnetz (etwa Ollama, LM Studio, vLLM, Speaches), optional dazu ein Musik-Dienst. Läuft nativ mit systemd.

| Assistent | Zustand | Technik |
|---|---|---|
| [![Assistent](docs/bilder/de-chat.png)](docs/bilder/de-chat.png) | [![Zustand](docs/bilder/de-zustand.png)](docs/bilder/de-zustand.png) | [![Technik](docs/bilder/de-technik.png)](docs/bilder/de-technik.png) |

## Installation

```bash
git clone https://github.com/db9979/speech-on-dgx-spark
cd speech-on-dgx-spark
sudo ./install.sh
```

Am Ende stehen Adresse und Passwort auf dem Bildschirm. Das Portal liegt auf `https://SPARK:31443` (https ist nötig, damit der Browser das Mikrofon freigibt). Danach unter Einstellungen → Endpunkte je Art die Adresse eines Dienstes im Heimnetz eintragen; bis dahin ist nichts eingestellt. Anleitung: [Endpunkte](docs/de/endpunkte.md).

| Aufgabe | Befehl |
|---|---|
| Aktualisieren | Knopf im Portal unter *Einstellungen → Update* oder `sudo speech-spark update` |
| Adressen anzeigen | `sudo speech-spark info` |
| Endpunkte einrichten | im Portal unter *Einstellungen → Endpunkte* (Adresse, Schlüssel, Modell, Ersatz, Zertifikat) |
| Entwickeln auf dem Pi (OpenCode mit dem Sprachmodell-Endpunkt, lokal einspielen) | `sudo ./install.sh --entwickeln`, dann *Funktionen → Entwickeln auf dem Pi*; bedient unter *Zustand → Entwickeln* (Übersicht, Terminal im Browser, Code-Aufträge aus dem Chat); Anleitung mit Bildern in [Installation](docs/de/installation.md#entwickeln-auf-dem-pi-mit-opencode) |
| Bildschirm im Fernzugang (guacd) | `sudo ./install.sh --fernbild`, dann *Funktionen → Fernzugang zu Servern → Bildschirm* |
| Gehäuse (Pironman 5) | `sudo ./install.sh --gehaeuse pironman5`, danach neu starten |
| Deinstallieren | `sudo ./uninstall.sh` (Konfiguration und Endpunkte bleiben; `--purge` löscht alles) |

Alle Optionen stehen in [Installation im Detail](docs/de/installation.md).

## Letzte Änderungen

<!-- New version: add one line at the top here and in CHANGELOG.md, drop the oldest line here (keep 10). Details go to docs/de and docs/en, not into this README. -->

- **V01.1.540** Modelle nur noch über OpenAI-kompatible Endpunkte im Heimnetz (Einstellungen → Endpunkte), harter Schnitt ohne Übernahme alter Adressen; Musik-Endpunkt optional, Parakeet und Pi-Stimme springen ein; der eigene Modell-Rechner mit Konsole, Wärter, Werkstatt, Clients, fremden Modell-Diensten, eigenen Stimmen, GPU-Grenze und Angriffsprobe ist entfernt
- **V01.1.539** Begleiter Windows: das Fenster bleibt nach einem Klick offen, ein Fehler nach einem Klick beendet das Programm nicht mehr (Fehlerprotokoll und Hinweis), Bau-Fehler seit V01.1.372 behoben, damit wieder Updates kommen
- **V01.1.538** Reverse Proxy in Docker auf dem Pi: unter Einstellungen → Sicherheit → Reverse Proxy geht auch das Docker-Netz des Proxys; der Pi selbst als Absender gilt als von außen
- **V01.1.537** Echtzeit-Antworten, Pakete B und C: Wetter und Termine mit Zeitangabe in einer Runde, Daten neben der ersten Modellrunde und schon an der Sprechpause, „Tonfall nutzen“ beendet das Zuhören nach Smart Turn früher, Vorbereitung je Stufe gemessen
- **V01.1.536** Echtzeit-Antworten schneller, Paket A: Tempo-Test unter Zustand → Prüfen, Vorbereitung im Panel in den Wartezeiten, Schneller Antwortbeginn in der Grundausstattung, kleinerer erster Tonblock fürs erste Stück einer Antwort
- **V01.1.535** Fix Live-Übersicht: ruhende Dienste stehen grau statt „antwortet nicht“, alte Ausfälle bleiben nicht hängen, Ausfälle von gestern mit Datum
- **V01.1.534** ROT-FIX: ein Selbsttest startet jeden Test mit einer frischen Minute, statt am Rate-Limit zu wackeln
- **V01.1.533** Fix Anzeigen: die Kachel Sprachmodell zeigt den Dienst, der antwortet; Entwurfsmodelle werden nicht mehr als neues Sprachmodell angeboten
- **V01.1.532** Hören und Sprechen können ganz an den Pi gehen: Parakeet hört, die Pi-Stimme spricht
- **V01.1.531** Einordnung (System One) über einen anderen Dienst, solange das eigene Modell aus ist, und der Qualitätstest prüft diesen Dienst

Alle Versionen: [CHANGELOG.md](CHANGELOG.md)

## So funktioniert es

```mermaid
flowchart LR
  subgraph Clients["Geräte und Apps"]
    B["Browser und Handy,<br/>iPhone- und Android-App,<br/>Begleiter für Windows/Mac"]
    T["Terminal-Client spark-tui<br/>z. B. auf der uConsole"]
    X["ESP32-Lautsprecher,<br/>HA Assist über Wyoming :31003,<br/>Telefon (SIP), Telegram,<br/>Siri, Pebble"]
    M["MCP- und API-Programme<br/>Claude, n8n, Open WebUI"]
  end
  subgraph Panel["Raspberry Pi 5: der Spark"]
    G["Webportal :31080 / :31443<br/>Anmeldung, 2FA, Passkeys,<br/>Profile, Freigaben"]
    R["Weiche: Werkzeugwahl<br/>nach festen Regeln"]
    K["Eigenes Wissen: Dokumente,<br/>reMarkable, Gedächtnis"]
    S["Wächter netguard<br/>nur erlaubte Ziele"]
    LOG["Anfrage-Verlauf, Live,<br/>Sicherung, Update nach Test"]
    NB["Notbetrieb: Parakeet<br/>und Pi-Stimme"]
  end
  subgraph Endpunkte["Endpunkte im Heimnetz (OpenAI-kompatibel)"]
    LLM["Sprachmodell, Hilfsmodell,<br/>Bildverständnis"]
    ASR["Spracherkennung"]
    TTS["Sprachausgabe"]
    IMG["Bilder"]
    MUS["Musik (optional)"]
  end
  subgraph Out["Dienste und Quellen"]
    E["Home Assistant, Kalender,<br/>Mail, Wetter, Pakete"]
    Q["SearXNG, Kiwix, Wikipedia,<br/>reMarkable-Cloud, MCP-Server"]
  end
  B --> G
  T --> G
  X --> G
  M -->|"MCP-Server /mcp"| G
  G --> R
  R --> K
  R --> S
  S --> E
  S --> Q
  S ==>|"nur Heimnetz,<br/>Schlüssel und Zertifikat je Endpunkt"| Endpunkte
```

1. Du sprichst ins Handy, in den Browser, in eine der Apps, den Terminal-Client, einen Lautsprecher oder ins Telefon. Das Portal meldet dich an, schickt den Ton an den Endpunkt für **Spracherkennung** und bekommt Text zurück.
2. Die **Weiche** wählt nach festen Regeln, welche Werkzeuge die Frage braucht. Das Portal gibt den Text mit Gedächtnis, Gesprächsverlauf, eigenem Wissen und genau diesen Werkzeugen an den Endpunkt für das **Sprachmodell**.
3. Braucht die Antwort Kalender, Mail, Wetter, Home Assistant, Websuche, Kiwix oder Wikipedia, holt das Portal die Daten selbst; schalten und eintragen geht nur nach Bestätigung. Bilder malt und ändert der Bild-Endpunkt, und jedes Bild prüft das Panel danach; Musik macht ein optionaler Musik-Endpunkt.
4. Die Antwort geht Satz für Satz an den Endpunkt für **Sprachausgabe** und wird gestreamt abgespielt, während das Modell noch schreibt. Der Vorrang sorgt dafür, dass gesprochene Antworten und wichtige Personen zuerst drankommen.
5. Ist ein Endpunkt weg, übernimmt sein Ersatz; für Hören und Sprechen springen Parakeet und die Pi-Stimme auf dem Pi ein. Chats, Erinnerungen und Anrufe laufen weiter, und der Notbetrieb versteht ein paar feste Befehle ohne Sprachmodell.
6. MCP-Programme nutzen den Spark als MCP-Server mit eigenem Zugang, und eigene Programme das Sprachmodell unter `/v1` mit einem Schlüssel ihres Profils (Sprachmodell per API).

Jede neue Funktion ist ab Werk aus. Gibt der Admin sie frei, gilt sie sofort für jedes Profil; nur der Admin kann einzelne Profile sperren. Gäste bekommen nur Frage und Antwort, nie ein Werkzeug. Updates laufen erst nach grünem Selbsttest und lassen sich zurücknehmen.

## Weiterlesen

- [Installation im Detail](docs/de/installation.md): Installieren auf dem Pi, Befehl `speech-spark`, alle Optionen, Update, Deinstallieren
- [Endpunkte](docs/de/endpunkte.md): Modell-Dienste im Heimnetz eintragen, Ersatz, Zertifikat, Notbetrieb, Gehäuse und Steuerzentrale
- [Assistent und Oberfläche](docs/de/assistent.md): Sprach-Chat, Handy, Funktionen, Menü
- [APIs und Einbinden](docs/de/apis-und-einbinden.md): Sprachmodell per API, Spark als MCP-Server, Siri, Pebble, Terminal-Client
- [iPhone-App](docs/de/iphone-app.md) und [Android-App](docs/de/android-app.md): Chat, Anrufe, Panel-Bereiche auf dem Handy
- [Sicherheit und Betrieb](docs/de/sicherheit-und-betrieb.md): Anmeldung, Sperren, Sicherungen, Wächter, Selbsttest, Logs
- [Architektur](docs/de/architektur.md): Bausteine, Weg einer Anfrage, alle Speicherorte (auch im Panel unter Zustand → Technik)
- [Technik und Fehlersuche](docs/de/technik.md): Dienste und Ports, Leistung messen, Fehlersuche
- [Coding-Richtlinie](docs/de/richtlinien.md) und [Sicherheits-Checkliste](docs/de/sicherheits-checkliste.md): Regeln für jede Änderung, Pflichtliste für neue Funktionen

Im Portal steht zu jeder Funktion eine eigene Anleitung neben ihrem Schalter unter *Funktionen*; die Suche (Strg K) findet jede.

## Unterstützen

Das Projekt ist kostenlos. Wenn es dir gefällt, kannst du es über [buymeacoffee.com/zquu1xu570](https://buymeacoffee.com/zquu1xu570) unterstützen.

## Lizenz

FSL-1.1-MIT (Functional Source License), siehe [LICENSE](LICENSE). Du darfst den Spark nutzen, lesen, ändern und weitergeben, für dich, deine Familie und Freunde, in Lehre und Forschung; nicht erlaubt ist nur, ihn als kommerzielles Konkurrenzangebot zu vertreiben. Jede Version wird zwei Jahre nach ihrer Veröffentlichung von selbst MIT. Versionen bis V01.0.542 stehen weiter unter MIT. Eingebundene fremde Teile (z. B. XiaoZhi-Firmware, Lucide-Symbole) behalten ihre eigene Lizenz. Die Pakete, die die Installation lädt, und die Modelle der Endpunkte stehen unter ihren eigenen Lizenzen. Dieses Projekt steht in keiner Verbindung zu NVIDIA oder dem Qwen-Team.
