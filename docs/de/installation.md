# Installation im Detail

← [README](../../README.de.md)

Der Spark läuft auf einem Raspberry Pi 5 (oder einem anderen 64-Bit-Linux-Rechner mit Python ab 3.11). Die Modelle bringt er nicht mit: Sprachmodell, Spracherkennung, Sprachausgabe, Bilder und Musik kommen von OpenAI-kompatiblen Endpunkten im Heimnetz ([Endpunkte](endpunkte.md)).

## Installieren: Schritt für Schritt

1. Das Repo auf den Pi holen: `git clone https://github.com/db9979/speech-on-dgx-spark.git && cd speech-on-dgx-spark`.
2. `sudo ./install.sh` installiert das Panel, Parakeet und die Pi-Stimme als Dienste und zeigt am Ende die Adresse und das Panel-Passwort.
3. Im Browser `http://<ip-des-pi>:31080` öffnen und als Admin anmelden.
4. Unter Einstellungen → Endpunkte je Art die Adresse eines OpenAI-kompatiblen Dienstes im Heimnetz eintragen, Modell wählen, „Prüfen“. Bis dahin ist nichts eingestellt, der Assistent sagt dann, dass das Sprachmodell fehlt.
5. Optional: `sudo ./install.sh --gehaeuse pironman5` für das Pironman-5-Gehäuse (danach neu starten), `--fernbild` für Fernzugang → Bildschirm, `--youtube` für YouTube-Links, `--entwickeln` für Entwickeln auf dem Pi.

## Aktualisieren

Im Panel unter **System**: Dort steht die installierte Version, und es wird angezeigt, wenn auf GitHub eine neuere liegt (mit der Liste der Änderungen). **Update installieren** holt den neuen Stand und installiert ihn. Einstellungen und Endpunkte bleiben, das Protokoll läuft live mit. Schon installierte Pakete werden dabei nicht aktualisiert; nachgeladen wird nur, was die neue Version braucht. Bevor die neue Version live geht, läuft der Selbsttest. Schlägt er oder ein Schritt davor fehl (Download, Pakete), bricht das Update ab, und die Dienste laufen unverändert mit der alten Version weiter. Geht nach dem Umschalten etwas schief, spielt `update.sh` die vorige Version wieder ein und sagt das im Protokoll. Während das Update läuft, sperrt ein Fortschrittsfenster das Panel (auch andere Tabs und Handys: der Server nimmt keine Änderungen an, der Assistent antwortet weiter); Frage, Fortschritt und Neustart stehen in diesem einen Fenster: dahinter steht die Seite still (kein Band „Spark antwortet nicht“, keine Versionsleiste), der Balken läuft nur vorwärts, und über den Neustart des Panels wartet das Fenster ruhig. Am Ende lädt die Seite einmal und kommt an dieselbe Stelle zurück (Einstellungen → Update). Jeder Zustand zeigt nur seine Knöpfe: die Frage „Installieren“ und „Abbrechen“, ein laufendes Update keine; ist es nach 45 Minuten nicht fertig, gibt es „Neu laden“ und „Update abbrechen“, schlägt es fehl, „Schließen“ und „Protokoll kopieren“. Das Protokoll steht eingeklappt darunter. Die Sperre beginnt mit dem Klick auf „Installieren“ (seit V01.0.878, `update.begin`): Der Server hält sie selbst, während er vorher sichert, und alle Seiten, die iPhone-App, Live und das Gehäuse-Display zeigen dieselben Schritte: „Sicherung vor dem Update“, „Update startet“, „Lädt und prüft die neue Version“, „Neue Version geladen“, dann die Schritte der Installation bis „Dienste neu starten“ und „Fertig“. Jedes Ende, auch ein frühes (GitHub nicht erreichbar, keine geprüfte Version, falsche Signatur, Dienst startet nicht), schreibt „fertig“ mit dem Grund; damit endet die Sperre, und das Fenster nennt den Grund. Ein zweiter Start während der Sperre wird abgelehnt. Der Spark-Begleiter am PC und Mac zeigt im Zustand dieselbe Zeile „Spark-Update läuft: 40 % · Schritt“ und während des Neustarts „Spark startet für das Update neu …“ statt „nicht erreichbar“ (seit V01.0.883, `begleiter.spark_update` in `/api/desk/poll`, braucht den neuen Begleiter-Build).

**Was ist neu (Changelog)**: Alle Änderungen bis zur installierten Version, eine Zeile pro Version, neueste oben, mit Suche. Zu öffnen über „Was ist neu“ unten neben der Versionsnummer oder unter *Einstellungen → Update und Sicherung → Was ist neu (Changelog) → Ansehen*. Sehen kann es der Admin und jedes Profil in seiner eigenen Anmeldung im Browser (nicht Gäste, nicht Geräteschlüssel). Versionen, die neuer sind als beim letzten Öffnen in diesem Browser, tragen „neu“. Die Liste kommt aus `CHANGELOG.md` der installierten Version (das Update legt eine Kopie nach `app/`).

Auf der Konsole geht dasselbe mit:

```bash
sudo speech-spark update                       # aktualisieren (oder: sudo /opt/speech-spark/src/update.sh)
sudo /opt/speech-spark/src/update.sh --check   # nur anzeigen, was neu ist
```

Der Installer legt dafür eine eigene Git-Kopie unter `/opt/speech-spark/src` an. Wo du das Repo ursprünglich geklont hast, spielt danach keine Rolle mehr.

**Einmalig für Installationen vor dem Update-Button:** im geklonten Repo `git pull` und `sudo ./install.sh`. Danach geht es per Button.

| Option | Wirkung |
|---|---|
| `--gehaeuse pironman5` | Gehäuse des Rechners einrichten: Display, Status-LEDs, Lüfter (danach neu starten) |
| `--fernbild` | guacd für Fernzugang → Bildschirm (einmal hier gebaut) |
| `--youtube` | das gepinnte yt-dlp in `venv-ytdlp` (YouTube-Links abschreiben) |
| `--entwickeln` | Entwickeln auf dem Pi mit OpenCode (Nutzer `spark-dev`, eigener Klon, siehe unten) |
| `--password XYZ` | Panel-Passwort setzen (sonst wird eins erzeugt) |
| `--yes` | nichts fragen |
| `--uninstall` | wie `./uninstall.sh` (siehe unten) |

Ein erneuter Aufruf aktualisiert den Code und ergänzt in den Python-Umgebungen, was fehlt; schon installierte Pakete bleiben, wie sie sind. Die bestehende Konfiguration bleibt erhalten, neue Einstellungen werden ergänzt.

## Entwickeln auf dem Pi mit OpenCode

Eine Anleitung für Einsteiger: Du änderst den Spark auf dem Panel-Rechner (etwa dem Raspberry Pi) selbst, mit OpenCode im Terminal und dem eigenen Sprachmodell des Sparks, ohne Cloud und ohne GitHub. OpenCode arbeitet als eigener Nutzer `spark-dev` in einem eigenen Klon; der laufende Spark, seine Daten und Schlüssel bleiben unerreichbar. Eingespielt wird erst, wenn ein Admin es will, nach einem Schnelltest und wie ein Update.

1. **Einmal installieren** (auf dem Panel-Rechner, braucht Internet): `sudo ./install.sh --entwickeln`. Das legt den Nutzer `spark-dev` (ohne Passwort, ohne sudo) mit dem Klon `/home/spark-dev/speech-on-dgx-spark` und dem Zweig `lokal` an, lädt OpenCode (Version und SHA-512 fest in `app/entwickeln.py`) nach `/opt/speech-spark/opencode`, schreibt die Einstellungen von OpenCode (nur die OpenAI-kompatible Tür des Panels, eigener Schlüssel, die Regeln aus `CLAUDE.md` und der Richtlinie), sperrt per Firewall jedes Netz außer dem Port des Panels auf diesem Rechner und baut die Testumgebung des Schnelltests.
2. **Einschalten**: als Admin *Funktionen → Entwickeln auf dem Pi* an. Erst dann gilt der Schlüssel von `spark-dev` an der OpenAI-kompatiblen Tür des Panels (Sprachmodell per API), die an den Sprachmodell-Endpunkt weiterreicht.
3. **Terminal öffnen**: am einfachsten im Browser. Als Admin *Funktionen → Entwickeln auf dem Pi → Terminal im Browser* an, dann *Zustand → Entwickeln*, Reiter *Terminal*, „Terminal öffnen“ und deinen Code eingeben (jedes Mal ein frischer; zweiter Anmeldeschritt nötig). Die Shell läuft als `spark-dev` im Klon. Wer lieber SSH nimmt: deinen öffentlichen SSH-Schlüssel für `spark-dev` eintragen und von deinem Rechner aus anmelden (siehe unten).
4. **Ohne Internet arbeiten**: Im Browser-Terminal läuft OpenCode sofort (seit V01.1.328); beendet (ctrl+c) bleibt die Shell, `opencode` (oder `spark-opencode`) startet es neu. In eigenen Worten sagen, was sich ändern soll. `sudo` geht dort nicht: Update und Installation als dein Admin-Nutzer per SSH oder unter *Fernzugang*. OpenCode fragt nur das Sprachmodell im Heimnetz und vor jedem Befehl dich. Testen geht im Klon wie auf GitHub, nur ohne Browser-Tests. Jede fertige Änderung ist ein Commit auf `lokal`.
5. **Einspielen**: im Reiter *Übersicht* steht der Commit bei „Lokale Änderungen“ mit Titel und Zahl der Dateien; „Lokal einspielen“ (frischer Code) oder `sudo speech-spark lokal einspielen`. Der Spark prüft die Commits, testet sie im Sandkasten und spielt sie wie ein Update ein; die Version zeigt dann „+lokal“. „Zurück zur alten Version“ und „Verwerfen …“ stehen daneben.
6. **Code-Auftrag im Chat** (eigener Unterschalter *Funktionen → Entwickeln auf dem Pi → Code-Auftrag im Chat*, aus): Statt selbst im Terminal zu tippen, schreibst du im Chat des Panels oder der App etwa „Code-Auftrag: die Begrüßung soll freundlicher klingen“. OpenCode arbeitet dann einmal als `spark-dev` auf einem eigenen Zweig `opencode/auftrag-<Nummer>`, und die Karte „Code-Auftrag (OpenCode)“ zeigt, was herauskam: Ziel, Dateien, die ersten Zeilen der Änderung. Das Modell schlägt nur vor. Einspielen entscheidest du: „Lokal einspielen“ und „An GitHub geben“ öffnen *Zustand → Entwickeln* (dort die ganze Änderung und ein frischer Code), „Verwerfen“ löscht den Zweig, „Im Terminal weitermachen“ führt zum Reiter *Terminal*. Nur für Admins und nur getippt, nie über Lautsprecher, Auto, Telegram, Begleiter oder für Gäste.

[![Zustand → Entwickeln: links lokale Änderungen, Zweige auf GitHub und Einstellungen, rechts die Commits mit den Knöpfen](../bilder/de-entwickeln.png)](../bilder/de-entwickeln.png)

[![Reiter Terminal: OpenCode als spark-dev im Browser, darüber eine Leiste mit Sitzung, Hinweisen, Code und Fertig?](../bilder/de-entwickeln-terminal.png)](../bilder/de-entwickeln-terminal.png)

[![Code-Auftrag im Chat: die Karte mit Ziel, Stand, geänderten Dateien und Zweig, darunter Lokal einspielen, An GitHub geben, Verwerfen](../bilder/de-code-auftrag-karte.png)](../bilder/de-code-auftrag-karte.png)

[![Der Code-Auftrag auf der Seite: links unter Code-Aufträge, rechts die ganze Änderung als Text mit den Knöpfen](../bilder/de-entwickeln-auftrag.png)](../bilder/de-entwickeln-auftrag.png)

```bash
# 1. einmal, auf dem Panel-Rechner
sudo ./install.sh --entwickeln
# 3. statt des Terminals im Browser: dein SSH-Schlüssel für spark-dev
sudo install -d -m 700 -o spark-dev -g spark-dev /home/spark-dev/.ssh
sudo install -m 600 -o spark-dev -g spark-dev ~/.ssh/id_ed25519.pub /home/spark-dev/.ssh/authorized_keys
# 4. von deinem Rechner aus
ssh spark-dev@<panel-rechner>
opencode                            # OpenCode im Klon, Zweig lokal (= spark-opencode)
cd app && python3 selftest.py discover -s tests -p 'test_live.py'
git commit -am "Meine Änderung"
# 5. als Admin auf dem Panel-Rechner (oder Knöpfe unter Zustand → Entwickeln)
sudo speech-spark lokal einspielen  # prüfen, Schnelltest, einspielen wie ein Update
sudo speech-spark lokal status      # lokale Änderungen, letztes Ergebnis
sudo speech-spark lokal zurueck     # einen Schritt zurück (gleiche Version)
sudo speech-spark lokal verwerfen   # Version ohne lokale Änderungen (bleiben im Klon)
```

Eingespielt wird nur, was unter `app/panel/`, `app/tests/` und `docs/` liegt, dazu die beiden README und `CHANGELOG.md`, als normale Dateien: was root ausführt (`install.sh`, `update.sh`, `app/*.py` außerhalb von `app/panel`, die Paketlisten), kommt nur über GitHub. Ein normales Update verliert lokale Arbeit nie: Es setzt die lokalen Commits auf die neue Version und testet sie; passt etwas nicht oder ist der Schnelltest rot, läuft die bisherige Version weiter, und das Panel zeigt oben den Grund. Den Schlüssel von `spark-dev` neu machen oder zurückziehen: `sudo speech-spark entwickeln schluessel neu|weg`; nach einem Wechsel des Sprachmodell-Endpunkts `sudo speech-spark entwickeln einrichten`. Fehlt die Testumgebung, einmal mit Internet `sudo speech-spark lokal testumgebung` (danach erneuert sie sich jede Nacht, nur wenn sich die Paketliste ändert). Logs: `sudo speech-spark logs entwickeln`. Den Klon von `spark-dev` macht `spark-dev` selbst aus einem Bündel, das root von der installierten Version schreibt; `spark-dev` liest den Klon unter `/opt/speech-spark/src` nie (neueres git bricht dort mit „dubious ownership“ ab). Ist der Klon fehlgeschlagen („could not make the clone of spark-dev“), einfach `sudo ./install.sh --entwickeln` noch einmal: ein halb angelegter Klon wird aufgefüllt, Arbeit von `spark-dev` bleibt.

### Weg A: an GitHub geben

Was nicht über Weg B darf (etwa `install.sh` oder `app/*.py`) oder was in die offizielle Version soll, gibt ein Admin als eigenen Zweig `opencode/<thema>` an GitHub. Dort laufen die vollen Tests, und ein Claude-Thread prüft ihn und bringt ihn auf main. `spark-dev` bekommt dabei nie Internet: root nimmt den Zweig als Bündel und schiebt ihn mit einem eigenen Deploy-Schlüssel, nie an main und nie mit `--force`.

1. **Schlüssel machen**: `sudo speech-spark entwickeln github-schluessel neu` zeigt eine Zeile, die mit `ssh-ed25519` beginnt. Den geheimen Teil (`/etc/speech-spark-github-key`) liest nur root.
2. **Auf GitHub eintragen**: im Repository den Reiter „Settings“, links „Deploy keys“, „Add deploy key“. Titel etwa „Spark Pi opencode“, die Zeile einfügen, **„Allow write access“** anhaken, „Add key“. Nimm keinen persönlichen Token: der handelt als dein Admin-Konto und käme an der Regel für main vorbei.
3. **main schützen** (einmal, auf GitHub): Reiter „Settings“, links „Rules“, „Rulesets“, „New ruleset“, „New branch ruleset“. Name „main schützen“, Enforcement status „Active“, bei „Target branches“ „Add target“ und „Include default branch“. Anhaken: „Restrict deletions“, „Restrict updates“, „Block force pushes“. Bei „Bypass list“ „Add bypass“ und „Repository admin“ (dein Konto, damit du und die Claude-Threads weiter auf main pushen). „Create“. Den Deploy-Schlüssel nie auf die Bypass-Liste setzen.
4. **Einschalten**: als Admin *Funktionen → Entwickeln auf dem Pi → An GitHub geben* an. Nach dem Update auf diese Version einmal `sudo ./install.sh --entwickeln`, damit der Dienst `speech-spark-github` und sein Zeitgeber da sind.
5. **Weitergeben**: *Zustand → Entwickeln*, „Lokale Änderungen“, „An GitHub geben“ mit einem Thema, oder `sudo speech-spark lokal an-github mein-thema`. Ohne Internet wartet der Auftrag und geht alle 15 Minuten von selbst los (`--abbrechen` verwirft ihn).
6. **Übergeben**: die Seite zeigt den Zweig links unter „Zweige auf GitHub“ mit dem Stand der Tests, rechts mit Link und dem Satz zum Kopieren; `sudo speech-spark lokal zweige` zeigt den Zweig, seinen Link und den Stand der GitHub-Tests. Dann einem Claude-Thread: „Gib den Zweig opencode/mein-thema einem Claude-Thread zum Prüfen“. Ist er auf main, fallen beim nächsten Update eingespielte lokale Commits, die schon drin sind, von selbst weg; im Klon danach `git rebase spark/main`.

```bash
sudo speech-spark entwickeln github-schluessel neu   # 1. Zeile als Deploy-Schlüssel mit Schreibrecht eintragen
sudo speech-spark lokal an-github mein-thema          # 5. als opencode/mein-thema an GitHub
sudo speech-spark lokal zweige                        # 6. Zweige, Links, GitHub-Tests (gruen, laeuft, rot)
sudo speech-spark entwickeln github-schluessel weg    # Schlüssel zurückziehen (auch auf GitHub löschen)
```

## Deinstallieren

```bash
sudo ./uninstall.sh            # Dienste, Code, venvs und sudoers-Regel entfernen; Konfig und Endpunkte bleiben
sudo ./uninstall.sh --purge    # zusätzlich Konfig, Endpunkte und den Benutzer speech löschen
sudo ./uninstall.sh --yes      # ohne Rückfrage
```

Die Endpunkte im Heimnetz berührt `uninstall.sh` nie.
