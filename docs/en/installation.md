# Installation in detail

← [README](../../README.md)

The Spark runs on a Raspberry Pi 5 (or another 64-bit Linux computer with Python 3.11 or newer). It brings no models of its own: the language model, speech recognition, speech output, pictures and music come from OpenAI-compatible endpoints in the home network ([Endpoints](endpoints.md)).

## Install: step by step

1. Get the repo onto the Pi: `git clone https://github.com/db9979/speech-on-dgx-spark.git && cd speech-on-dgx-spark`.
2. `sudo ./install.sh` installs the panel, Parakeet and the Pi voice as services and shows the address and the panel password at the end.
3. Open `http://<ip-of-the-pi>:31080` in the browser and sign in as admin.
4. Under Settings → Endpoints enter for each kind the address of an OpenAI-compatible service in the home network, choose the model, "Check". Until then nothing is set; the assistant then says that the language model is missing.
5. Optional: `sudo ./install.sh --gehaeuse pironman5` for the Pironman 5 case (then restart), `--fernbild` for Remote access → Screen, `--youtube` for YouTube links, `--entwickeln` for Develop on the Pi.

## Updating

In the panel under **System** you see the installed version and, when GitHub has a newer one, the list of changes. **Update installieren** (install update) fetches and installs it. Settings, models and voices are kept, and the log streams live. **Update abbrechen** cancels a running update. Packages that are already installed are not upgraded; only what the new version needs is added. The self-test runs before the new version goes live. If it or an earlier step (download, packages) fails, the update stops and the services keep running the old version unchanged. If something fails after the switch, `update.sh` installs the previous version again and says so in the log. While the update runs, a progress window locks the panel (other tabs and phones too: the server refuses changes, the assistant keeps answering); question, progress and restart stand in this one window: behind it the page keeps still (no band "The Spark is not answering", no version bar), the bar only moves forward, and the window waits calmly across the panel restart. At the end the page loads once and comes back to the same place (Settings → Update). Each state shows only its own buttons: the question Install and Cancel, a running update none; after 45 minutes without finishing it offers Reload and Cancel update, a failed one Close and Copy log. The log stays folded below. The lock begins with the click on Install (since V01.0.878, `update.begin`): the server holds it itself while it backs up first, and every page, the iPhone app, Live and the case's display show the same steps: "Sicherung vor dem Update" (backup), "Update startet", "Lädt und prüft die neue Version" (fetch and check), "Neue Version geladen", then the install steps up to restarting the services and "Fertig". Every end, early ones included (GitHub not reachable, no tested version, wrong signature, the unit does not start), writes done with its reason; that ends the lock and the window names the reason. A second start during the lock is refused. The Spark companion on PC and Mac shows the same line "Spark-Update läuft: 40 % · step" in its state and during the restart "Spark startet für das Update neu …" instead of "not reachable" (since V01.0.883, `begleiter.spark_update` in `/api/desk/poll`, needs the new companion build).

**What's new (changelog)**: every change up to the installed version, one line per version, newest first, with a search. Open it with "Was ist neu" (What's new) at the bottom next to the version number or under *Settings → Update und Sicherung (update and backup) → Was ist neu (Changelog) → View*. The admin and every profile in its own browser login can see it (not guests, not device keys). Versions newer than at the last opening in this browser carry "new". The list comes from `CHANGELOG.md` of the installed version (the update puts a copy into `app/`).

On the console:

```bash
sudo speech-spark update                       # update (or: sudo /opt/speech-spark/src/update.sh)
sudo /opt/speech-spark/src/update.sh --check   # only show what is new
```

The installer keeps its own git checkout in `/opt/speech-spark/src`, so it no longer matters where you cloned the repo originally.

**Once, for installs from before the update button:** run `git pull` and `sudo ./install.sh` in the cloned repo. After that the button works.

| Option | Effect |
|---|---|
| `--gehaeuse pironman5` | set up the computer's case: display, status LEDs, fans (then restart) |
| `--fernbild` | guacd for Remote access → Screen (built here once) |
| `--youtube` | the pinned yt-dlp in `venv-ytdlp` (transcribe YouTube links) |
| `--entwickeln` | Develop on the Pi with OpenCode (user `spark-dev`, own clone, see below) |
| `--password XYZ` | set the panel password (otherwise one is generated) |
| `--yes` | ask nothing |
| `--uninstall` | like `./uninstall.sh` (see below) |

Running the script again updates the code and adds what is missing to the Python environments; packages already installed stay as they are. The existing configuration is kept and new settings are added.

## Developing on the Pi with OpenCode

A guide for beginners: you change the Spark yourself on the panel computer (such as the Raspberry Pi), with OpenCode in the terminal and the Spark's own language model, without a cloud and without GitHub. OpenCode works as its own user `spark-dev` in its own clone; the running Spark, its data and keys stay out of reach. Nothing is installed until an admin wants it, after a quick test and like an update.

1. **Install once** (on the panel computer, needs the internet): `sudo ./install.sh --entwickeln`. This adds the user `spark-dev` (no password, no sudo) with the clone `/home/spark-dev/speech-on-dgx-spark` and the branch `lokal`, downloads OpenCode (version and SHA-512 fixed in `app/entwickeln.py`) into `/opt/speech-spark/opencode`, writes OpenCode's settings (only the panel's OpenAI-compatible door, its own key, the rules from `CLAUDE.md` and the guidelines), blocks every network except the panel's port on this computer by firewall and builds the quick test's test environment.
2. **Switch on**: as admin *Features → Develop on the Pi* on. Only then does the key of `spark-dev` work at the panel's OpenAI-compatible door (Language model by API), which passes on to the language model endpoint.
3. **Open the terminal**: easiest in the browser. As admin *Features → Develop on the Pi → Terminal in the browser* on, then *Status → Develop*, tab *Terminal*, "Open the terminal" and enter your code (a fresh one every time; the second sign-in step is needed). The shell runs as `spark-dev` in the clone. If you prefer SSH: add your public SSH key for `spark-dev` and sign in from your computer (see below).
4. **Work without the internet**: in the browser terminal OpenCode runs at once (since V01.1.328); quit (ctrl+c), the shell stays, `opencode` (or `spark-opencode`) starts it again. Say in your own words what should change. `sudo` does not work there: updates and installing as your admin user over SSH or under *Remote access*. OpenCode asks only the language model in the home network and you before every command. Testing works in the clone as on GitHub, only without browser tests. Every finished change is a commit on `lokal`.
5. **Install**: in the tab *Overview* the commit shows under "Local changes" with its title and number of files; "Install locally" (fresh code) or `sudo speech-spark lokal einspielen`. The Spark checks the commits, tests them in a sandbox and installs them like an update; the version then shows "+lokal". "Back to the old version" and "Drop …" sit next to it.
6. **Code order in the chat** (its own sub-switch *Features → Develop on the Pi → Code order in the chat*, off): instead of typing in the terminal yourself, write in the panel's or the app's chat for example "Code-Auftrag: the greeting should sound friendlier". OpenCode then works once as `spark-dev` on its own branch `opencode/auftrag-<number>`, and the card "Code-Auftrag (OpenCode)" shows what came out: goal, files, the first lines of the change. The model only proposes. You decide on installing: "Install locally" and "Hand to GitHub" open *Status → Develop* (the whole change there and a fresh code), "Drop" deletes the branch, "Continue in the terminal" leads to the tab *Terminal*. Admins only and typed only, never over speakers, the car, Telegram, the Begleiter or for guests.

[![Status → Develop: local changes, branches on GitHub and settings on the left, the commits with the buttons on the right](../bilder/en-entwickeln.png)](../bilder/en-entwickeln.png)

[![Tab Terminal: OpenCode as spark-dev in the browser, above it one bar with session, notes, code and Done?](../bilder/en-entwickeln-terminal.png)](../bilder/en-entwickeln-terminal.png)

[![Code order in the chat: the card with goal, state, changed files and branch, below Install locally, Hand to GitHub, Drop](../bilder/en-code-auftrag-karte.png)](../bilder/en-code-auftrag-karte.png)

[![The code order on the page: on the left under code orders, on the right the whole change as text with the buttons](../bilder/en-entwickeln-auftrag.png)](../bilder/en-entwickeln-auftrag.png)

```bash
# 1. once, on the panel computer
sudo ./install.sh --entwickeln
# 3. instead of the terminal in the browser: your SSH key for spark-dev
sudo install -d -m 700 -o spark-dev -g spark-dev /home/spark-dev/.ssh
sudo install -m 600 -o spark-dev -g spark-dev ~/.ssh/id_ed25519.pub /home/spark-dev/.ssh/authorized_keys
# 4. from your computer
ssh spark-dev@<panel-computer>
opencode                            # OpenCode in the clone, branch lokal (= spark-opencode)
cd app && python3 selftest.py discover -s tests -p 'test_live.py'
git commit -am "My change"
# 5. as admin on the panel computer (or the buttons under Status → Develop)
sudo speech-spark lokal einspielen  # check, quick test, install like an update
sudo speech-spark lokal status      # local changes, last result
sudo speech-spark lokal zurueck     # one step back (same version)
sudo speech-spark lokal verwerfen   # version without local changes (they stay in the clone)
```

Only what lies under `app/panel/`, `app/tests/` and `docs/` is installed, plus both READMEs and `CHANGELOG.md`, as plain files: what root runs (`install.sh`, `update.sh`, `app/*.py` outside `app/panel`, the package lists) only comes through GitHub. A normal update never loses local work: it puts the local commits on the new version and tests them; if something does not fit or the quick test is red, the running version stays, and the panel shows the reason on top. Make the key of `spark-dev` new or revoke it: `sudo speech-spark entwickeln schluessel neu|weg`; after a change of the language model endpoint `sudo speech-spark entwickeln einrichten`. If the test environment is missing, once with the internet `sudo speech-spark lokal testumgebung` (afterwards it renews itself every night, only when the package list changes). Logs: `sudo speech-spark logs entwickeln`. `spark-dev` makes its clone itself from a bundle root writes of the installed version; `spark-dev` never reads the clone in `/opt/speech-spark/src` (newer git stops there with "dubious ownership"). If the clone failed ("could not make the clone of spark-dev"), simply run `sudo ./install.sh --entwickeln` again: a half-made clone is filled, `spark-dev`'s work stays.

### Way A: hand to GitHub

What way B may not take (such as `install.sh` or `app/*.py`), or what should go into the official version, an admin hands to GitHub as a branch of its own, `opencode/<thema>`. The full tests run there, and a Claude thread reviews it and brings it onto main. `spark-dev` never gets the internet for this: root takes the branch as a bundle and pushes it with a deploy key of its own, never to main and never with `--force`.

1. **Make the key**: `sudo speech-spark entwickeln github-schluessel neu` shows a line starting with `ssh-ed25519`. Only root reads the secret part (`/etc/speech-spark-github-key`).
2. **Add it on GitHub**: in the repository the tab "Settings", on the left "Deploy keys", "Add deploy key". Title for example "Spark Pi opencode", paste the line, tick **"Allow write access"**, "Add key". Take no personal token: it acts as your admin account and would get past the rule for main.
3. **Protect main** (once, on GitHub): tab "Settings", on the left "Rules", "Rulesets", "New ruleset", "New branch ruleset". Name "protect main", Enforcement status "Active", at "Target branches" "Add target" and "Include default branch". Tick: "Restrict deletions", "Restrict updates", "Block force pushes". At "Bypass list" "Add bypass" and "Repository admin" (your account, so you and the Claude threads keep pushing to main). "Create". Never put the deploy key on the bypass list.
4. **Switch on**: as admin *Features → Develop on the Pi → Hand to GitHub* on. After the update to this version run `sudo ./install.sh --entwickeln` once, so the service `speech-spark-github` and its timer are there.
5. **Hand over**: *Status → Develop*, "Local changes", "Hand to GitHub" with a topic, or `sudo speech-spark lokal an-github my-topic`. Without the internet the order waits and starts by itself every 15 minutes (`--abbrechen` drops it).
6. **Pass it on**: the page shows the branch on the left under "Branches on GitHub" with the state of the tests, on the right with the link and the sentence to copy; `sudo speech-spark lokal zweige` shows the branch, its link and the state of GitHub's tests. Then to a Claude thread: "Gib den Zweig opencode/my-topic einem Claude-Thread zum Prüfen". Once it is on main, the next update drops installed local commits that are part of it by itself; in the clone afterwards `git rebase spark/main`.

```bash
sudo speech-spark entwickeln github-schluessel neu   # 1. add the line as a deploy key with write access
sudo speech-spark lokal an-github my-topic            # 5. to GitHub as opencode/my-topic
sudo speech-spark lokal zweige                        # 6. branches, links, GitHub tests (gruen, laeuft, rot)
sudo speech-spark entwickeln github-schluessel weg    # revoke the key (delete it on GitHub too)
```

## Uninstalling

```bash
sudo ./uninstall.sh            # remove services, code, venvs and the sudoers rule; config and endpoints stay
sudo ./uninstall.sh --purge    # also delete config, endpoints and the user speech
sudo ./uninstall.sh --yes      # no confirmation prompt
```

`uninstall.sh` never touches the endpoints in the home network.
