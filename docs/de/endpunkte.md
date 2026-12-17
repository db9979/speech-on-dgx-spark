# Endpunkte: Modelle im Heimnetz

← [README](../../README.de.md)

Der Spark rechnet keine Modelle selbst. Jedes Modell kommt von einem OpenAI-kompatiblen Dienst im Heimnetz, etwa Ollama, LM Studio, vLLM, llama.cpp oder Speaches. Der Admin trägt die Dienste unter Einstellungen → Endpunkte ein. Bis dahin ist nichts eingestellt: Adressen aus älteren Versionen übernimmt der Spark nicht (harter Schnitt), und der Assistent sagt mit festen Sätzen, was fehlt.

## Was du brauchst

- Einen Raspberry Pi 5 (oder einen anderen 64-Bit-Linux-Rechner) mit dem Spark, installiert nach [Installation im Detail](installation.md).
- Für jede Art, die du nutzen willst, einen Dienst im Heimnetz mit OpenAI-kompatibler API. Ein Rechner kann mehrere Arten anbieten.

| Art | Schnittstelle | Hinweis |
|---|---|---|
| Sprachmodell | `/v1/chat/completions` mit Werkzeugen und Streaming | Pflicht für Antworten; ohne ihn versteht der Notbetrieb nur feste Befehle |
| Hilfsmodell | `/v1/chat/completions` | kurze Hintergrundaufgaben; ohne eigene Adresse nimmt der Spark das Sprachmodell |
| Bildverständnis | `/v1/chat/completions` mit `image_url` | Bilder in einer Frage; ohne eigene Adresse das Sprachmodell |
| Spracherkennung | `/v1/audio/transcriptions` | ohne ihn hört Parakeet auf dem Pi, wenn der Schalter an ist |
| Sprachausgabe | `/v1/audio/speech` | Stimmen sind nur die Namen, die der Dienst anbietet; ohne ihn spricht die Pi-Stimme, wenn der Schalter an ist |
| Bilder | `/v1/images/generations` und `/v1/images/edits` | jedes Bild prüft das Panel danach auf dem Pi |
| Musik (optional) | das eigene Musik-Protokoll des Sparks (`/v1/musik …`) | es gibt keinen OpenAI-Standard für Musik und der Spark liefert keinen Server mit |

## Einen Endpunkt eintragen

1. Unter Einstellungen → Endpunkte die Art wählen.
2. Adresse eintragen, etwa `http://192.168.178.20:11434/v1`: immer eine IP-Adresse im Heimnetz oder auf diesem Rechner, nie ein Name, damit kein Name später woanders hinzeigt.
3. Falls der Dienst einen will, den Schlüssel eintragen. Danach das Modell aus der Liste des Dienstes wählen, bei der Sprachausgabe die Stimme.
4. „Prüfen“: der Spark fragt den Dienst einmal und merkt sich, mit welcher Adresse und welchem Modell die Prüfung gelang. Ändert sich eins davon, steht der Endpunkt wieder auf „nicht geprüft“; benutzt wird er trotzdem.

Speichern, Prüfen und Löschen brauchen den Code (zweiter Anmeldeschritt). Die Einstellungen der Sprachausgabe und Spracherkennung (Stimme, Tempo, Text-Aufbereitung) stehen weiter unter Einstellungen → Sprachausgabe und Einstellungen → Spracherkennung.

## Ersatz und Notbetrieb

- Jede Art kann einen **Ersatz** haben, einen zweiten Endpunkt. Antwortet der Haupt-Endpunkt 30 Sekunden nicht, nimmt der Spark den Ersatz, bis der Haupt-Endpunkt wieder antwortet. Geschaut wird alle 15 Sekunden.
- Für Hören und Sprechen kann der Pi selbst einspringen: **Parakeet** hört (Schalter „Notbetrieb mit Parakeet“), die **Pi-Stimme** spricht mit Piper (Schalter „Pi-Stimme“). Beide laufen nur auf 127.0.0.1 (Ports 31009 und 31022).
- Ohne Sprachmodell versteht der Notbetrieb feste Befehle wie Licht, Uhrzeit und Erinnerungen; Chats, Erinnerungen und Anrufe laufen weiter.

## Wie die Verbindung geschützt ist

- **Nur Heimnetz**: Erlaubt sind nur Adressen im Heimnetz oder auf diesem Rechner. Der Wächter (netguard, Stufe HOME) prüft die Adresse bei jeder Nutzung neu, nicht nur beim Speichern, und lehnt die eigenen Ports des Panels ab.
- **Zertifikat**: Bei https mit einem eigenen Zertifikat liest der Spark das Zertifikat, du vergleichst den SHA-256-Fingerabdruck und bestätigst ihn. Danach gilt nur genau dieses Zertifikat (gepinnt). Ohne Bestätigung prüft https auf die übliche Weise.
- **Schlüssel**: Schlüssel liegen nur in `STATE/endpunkte.json` (Rechte 0600), nie in der Konfiguration, auf einer Seite, im Log oder in der Sicherung. Eine Seite sieht nur, ob einer gesetzt ist.
- **Antworten sind Daten**: Was ein Endpunkt zurückgibt, ist nie ein Befehl. Werkzeuge wählt das Panel mit festen Regeln, Bilder prüft es nach, Logs tragen nur die Art, feste Wörter und Zahlen.
- **Nicht in der Cloud**: Endpunkte im Internet (etwa OpenAI selbst) nimmt der Spark nicht an. Das wäre ein eigener späterer Schritt mit eigenen Regeln.

## Gehäuse des Rechners (Pironman 5)

Steckt der Raspberry Pi im Pironman-5-Gehäuse, zeigt das kleine Display den Zustand, die vier LEDs leuchten in der Statusfarbe und die Lüfter laufen nach der Temperatur. Einschalten unter Funktionen → Gehäuse (nur Admin): „Pironman 5“ wählen, „Einrichten“ (Admin-Code), dann „Neu starten“. Oder bei der Installation `sudo ./install.sh --gehaeuse pironman5` und danach den Pi neu starten.

- **Einrichten** schreibt einen markierten Block in `/boot/firmware/config.txt` (I2C, SPI, Lüfter an GPIO 6 mit Ein- und Ausschaltgrenze), lädt `i2c-dev` und gibt dem Dienstbenutzer die Gruppen `i2c`, `spi`, `gpio`. Eine Kopie der alten Datei bleibt als `config.txt.speech-spark-alt`. **Entfernen** nimmt nur diesen Block wieder heraus.
- **Display** (SSD1306, 128×64) wechselt alle paar Sekunden zwischen den Seiten Spark, Dienste und Wartung, Pi, Endpunkt weg oder in Pause, Netz, Modelle (welcher Endpunkt je Art antwortet), Sicherheit, Geräte, Haus, Strom, Version, Aktiv 10 min (wie viele Menschen in den letzten 10 Minuten gefragt haben, ohne Namen) und CPU und RAM des Pi als zwei große Zahlen. Unter Funktionen → Gehäuse stehen alle Seiten als kleine Bilder mit den Werten von jetzt: Antippen schaltet eine Seite an oder aus, Ziehen oder ◀ ▶ ändert die Reihenfolge. Ist ein Endpunkt weg, kommt seine Seite zuerst. Läuft ein Update, zeigt das Display nur „Update“ mit Prozentzahl und Balken. Nachtbetrieb: aus, dunkel oder ganz aus zwischen zwei Stunden; gegen Einbrennen wandert der Inhalt alle 3 Minuten.
- **LEDs**: grün = alles läuft, gelb = Pause, Hinweis oder ein Dienst fehlt, rot = der Endpunkt für das Sprachmodell antwortet nicht.
- **Lüfter** steuert der Kernel selbst (Overlay `gpio-fan`); die Grenzen gelten nach dem nächsten Einrichten und Neustart.

Das Panel schreibt nie selbst in Systemdateien: es legt einen Wunsch ab und startet die feste Einheit `speech-spark-gehaeuse`, die den Wunsch noch einmal prüft und den Block selbst schreibt. Prüfen mit `sudo speech-spark gehaeuse status`; der Live-Kasten „Gehäuse“ zeigt Display, LEDs und Seite, die Logs stehen im Bereich „gehaeuse“.

## Der Rechner im Überblick

Zustand → Überblick zeigt oben eine Kachel für diesen Rechner (belegter Arbeitsspeicher, CPU, Temperatur, Platte) und je Art, welcher Endpunkt antwortet: Haupt-Endpunkt, Ersatz, Pi oder keiner. Unter „Rechner“ stehen Kurven der letzten 20 Minuten: CPU, Arbeitsspeicher, Temperatur und Lüfter, Speicherkarte oder SSD, Netz, Strom (Unterspannung und Drosselung des Raspberry Pi) und seine Dienste, dazu „Panel hing“ ([Sicherheit und Betrieb](sicherheit-und-betrieb.md)). Unter „Braucht dich“ meldet sich das Panel mit festen Regeln: ab 80 °C, gedrosselt oder mit zu wenig Strom, weniger als 0,5 GiB Arbeitsspeicher oder 10 % Platte frei, ein Endpunkt antwortet nicht. Gezeigt werden nur Zahlen und feste Wörter, nie Adressen oder Schlüssel. Logs im Bereich „system“.

## Steuerzentrale am Bildschirm

Ein Bildschirm am HDMI-Ausgang des Pi zeigt die Steuerzentrale: alles auf einer Anzeige, als reiner Text ohne Desktop und Browser. Einschalten unter Funktionen → Steuerzentrale am Bildschirm; danach startet sie bei jedem Booten von selbst auf dem ersten Bildschirm, ohne Anmeldung. Ausschalten beendet sie, und die normale Anmeldung kommt zurück.

- **Oben**: Gesamtzustand, laufende Anfragen, Hinweise, Wartung und Version, darunter die Zahlen des Tages.
- **Mitte**: die Stufen Hören, Weiche, Sprachmodell, Werkzeuge und Sprechen, daneben der Pi mit CPU, Arbeitsspeicher, Temperatur und 20-Minuten-Kurve und die Endpunkte, die gerade antworten. Jede laufende Anfrage hat eine eigene Farbe; eine fertige Antwort bleibt mit „fertig in … s“ stehen wie in der Live-Übersicht.
- **Links** die Geräte mit Anfrage und die verbundenen Geräte; **rechts** die Dienste und Ziele der Live-Übersicht, „Braucht dich“, die letzten Ereignisse, Sicherheit und Wartung.
- **Unten** die letzten 20 Minuten als Kurven und die Antworten je Stunde.

Die Schrift richtet sich nach dem Bildschirm (Full HD etwa 160 × 45 Zeichen, 4K mit doppelt so großer Schrift). Zwischen „Anzeige aus ab“ und „Anzeige an ab“ (Standard 23 bis 7 Uhr) schaltet sie den Bildschirm dunkel. Gezeigt werden nur Art, Ort, Zeit und Zahlen, nie Fragen, Antworten oder Namen: Es sieht jeder im Raum. Die Anzeige fragt nur das Panel auf demselben Rechner (127.0.0.1) mit einem eigenen Schlüssel. Logs im Bereich „system“ (`schirm: …`).

## Prüfen und Fehler suchen

| Was | Wo |
|---|---|
| Antwortet jeder Endpunkt, welches Modell, geprüft oder nicht | Einstellungen → Endpunkte, „Prüfen“ |
| Welcher Endpunkt gerade antwortet (Haupt, Ersatz, Pi) | Zustand → Live und Zustand → Überblick |
| Einmal ganz durch: hören, antworten, sprechen | Zustand → Prüfen |
| Logs der Endpunkte (nur Art, feste Wörter, Zahlen) | Zustand → Logs, Zeilen mit `endpunkt:` |

Technik dazu: [Sicherheit und Betrieb](sicherheit-und-betrieb.md) und [Architektur](architektur.md).
