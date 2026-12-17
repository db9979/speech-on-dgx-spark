#!/usr/bin/env bash
# Speech: the command line of the assistant Spark on this computer.
# Installed as /usr/local/bin/speech-spark; run with sudo.
#
#   speech-spark status            the services, free memory, last update
#   speech-spark info              the panel's addresses and its language model API (/v1)
#   speech-spark update [--check]  update to the newest version (like the button in the panel)
#   speech-spark logs [what] [-n N]  last log lines: panel, notasr, nottts, schirm, turn, guacd, gehaeuse, systemupdate,
#                                  update, entwickeln or all (default)
#   speech-spark panel enable      install the panel again with its services (like sudo ./install.sh)
#   speech-spark notzugang [--yes]  locked out: new panel password, its second step and
#                                  "Benutzer als Admin" off (roles stay), noted and told to the admins
#   speech-spark pause [part][,…] [min]  Wartungspause while an endpoint is updated (default llm 30)
#   speech-spark pause status      is a Wartungspause running, how long still
#   speech-spark weiter            end the Wartungspause
#   speech-spark gehaeuse [status]|ein [AN AUS]|aus  the computer's case (install.sh --gehaeuse pironman5)
#   speech-spark lokal [status]    Entwickeln auf dem Pi (install.sh --entwickeln): spark-dev's local changes
#   speech-spark lokal einspielen|zurueck|verwerfen  install them (checked, quick test, like an update), one step back, or without them
#   speech-spark lokal testumgebung [--nacht]  the quick test's environment (once with the internet; at night only when changed)
#   speech-spark lokal an-github [thema] [--abbrechen]  Weg A: spark-dev's branch to GitHub as opencode/<thema> (never main)
#   speech-spark lokal zweige      the branches handed to GitHub, their GitHub tests and links
#   speech-spark entwickeln [status]|schluessel neu|weg|einrichten  spark-dev's key for the panel's language model API, OpenCode's settings
#   speech-spark entwickeln github-schluessel neu|zeigen|weg  root's deploy key for GitHub (only opencode/ branches)
#   speech-spark wissen messen [synth [anzahl] [--ohne-grenzen] | profil <name>] [--json]  times and memory of search, map and Finden
#   speech-spark systemupdate [status]|pruefen  System-Updates: this computer's apt state, or check now (apt update, simulate)
#   speech-spark systemupdate einspielen|neustart  the fixed apt run of the panel's „Jetzt einspielen“, or the restart it needs
set -euo pipefail
# runuser, nft, systemctl live in /usr/sbin on Debian and Raspberry Pi OS; a caller with PATH=/usr/bin:/bin would not
# find them
export PATH="$PATH:/usr/local/sbin:/usr/sbin:/sbin"

PREFIX=${SPEECH_SPARK_PREFIX:-/opt/speech-spark}
ETC=${SPEECH_SPARK_ETC:-/etc/speech-spark}
VAR=${SPEECH_SPARK_VAR:-/var/lib/speech-spark}
CONFIG="$ETC/config.json"

die() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
# any of the units works: a oneshot unit (speech-spark-update) is "activating" for as long as it runs, which the quiet
# is-active check alone does not count
im_gang() {
  local z
  for z in $(systemctl is-active "$@" 2>/dev/null); do
    case "$z" in active|activating|deactivating|reloading) return 0 ;; esac
  done
  return 1
}
need_root() { [ "$(id -u)" = 0 ] || die "run with sudo: sudo speech-spark $*"; }
cfg() { jq -r "$1" "$CONFIG"; }
# numbers from the config only as plain digits (the file belongs to the service user)
cfg_int() { local v; v=$(cfg "$1" 2>/dev/null || true); if [[ "$v" =~ ^[0-9]{1,6}$ ]]; then echo "$v"; else echo "$2"; fi; }
version() { head -1 "$PREFIX/app/VERSION" 2>/dev/null || echo "?"; }

# the first LAN address, "?" without one (hostname -I fails without a network or in a sandbox without netlink;
# under pipefail a failing hostname ended "speech-spark info" without a word, 2026-10-21)
lan_ip() {
  local ip
  ip=$({ hostname -I 2>/dev/null || true; } | awk '{print $1}')
  echo "${ip:-?}"
}

cmd_info() {
  local ip port https
  ip=$(lan_ip); port=$(cfg_int .panel.port 31080); https=$(cfg_int '.panel.https_port // 0' 0)
  echo "Spark $(version): the voice assistant on this computer"
  echo "Panel:              http://$ip:$port"
  [ "$https" != 0 ] && echo "Voice chat:         https://$ip:$https   (accept the self-signed certificate once)"
  echo "Models:             panel: Einstellungen → Endpunkte (OpenAI-compatible addresses)"
  echo
  echo "Language model API (OpenAI-compatible, Funktionen → Sprachmodell per API):"
  echo "  OpenAI base URL:  http://$ip:$port/v1"
  echo "  Key:              each profile makes its own under Ich → Sprachmodell per API"
}

cmd_status() {
  local u st free prog port code
  echo "Spark $(version): the voice assistant on this computer"
  free=$(awk '/^MemAvailable:/ {printf "%.1f", $2 / 1048576}' /proc/meminfo)
  echo "Free memory: $free GiB"
  echo
  for u in panel notasr nottts schirm turn guacd; do
    st=$(systemctl is-active "speech-spark-$u.service" 2>/dev/null || true)
    [ "$(systemctl is-enabled "speech-spark-$u.service" 2>/dev/null || true)" = enabled ] || [ "$st" = active ] || continue
    printf '  %-26s %s\n' "speech-spark-$u" "$st"
  done
  echo
  port=$(cfg_int .panel.port 31080)
  code=$(curl -s -o /dev/null --max-time 3 -w '%{http_code}' "http://127.0.0.1:$port/" 2>/dev/null || true)
  case "$code" in
    2??|3??) printf '  Panel port %s: answers\n' "$port" ;;
    *) printf '  Panel port %s: no answer\n' "$port" ;;
  esac
  prog="$VAR/state/update-progress.json"
  if [ -s "$prog" ]; then
    echo
    jq -r '"Last update: " + (.version // "?") + ", " + (.text // "?") + " (" + ((.updated // 0) | todate) + ")"' "$prog" 2>/dev/null || true
  fi
}

cmd_logs() {
  local what=all n=50 units=()
  while [ $# -gt 0 ]; do
    case "$1" in -n) n=${2:-50}; shift ;; *) what=$1 ;; esac
    shift
  done
  [[ "$n" =~ ^[0-9]{1,5}$ ]] || die "-n needs a number"
  case "$what" in
    all) units=(-u 'speech-spark-*') ;;
    panel|notasr|nottts|schirm|turn|guacd|gehaeuse|systemupdate|update) units=(-u "speech-spark-$what") ;;
    entwickeln) units=(-u speech-spark-update -u speech-spark-lokaltest -u speech-spark-lokaltest-umgebung -u speech-spark-github -u speech-spark-auftrag) ;;
    *) die "logs: panel, notasr, nottts, schirm, turn, guacd, gehaeuse, systemupdate, update, entwickeln or all" ;;
  esac
  journalctl --namespace=speech-spark "${units[@]}" --no-pager -n "$n"
}

cmd_update() {
  need_root update "$@"
  if [ "${1:-}" = --check ]; then exec "$PREFIX/src/update.sh" --check; fi
  # through the update unit, like the panel's button: the watchdog then knows an update runs
  echo "Updating (output follows; the update keeps running if you close this) ..."
  journalctl --namespace=speech-spark -u speech-spark-update -f -n 0 --no-pager -o cat &
  local follow=$!
  local rc=0
  systemctl start speech-spark-update.service || rc=$?
  sleep 1; kill "$follow" 2>/dev/null || true
  if [ "$rc" = 0 ]; then echo "Update finished."; else echo "Update failed; see above (or: sudo speech-spark logs update)."; fi
  return "$rc"
}

cmd_panel() {
  need_root panel "$@"
  case "${1:-}" in
    enable) exec "$PREFIX/src/install.sh" --yes ;;
    *) die "speech-spark panel enable" ;;
  esac
}

# Locked out (V01.0.439): only here, as root on this computer; the panel itself cannot do this.
# The work runs as the panel's service user, so every file keeps its owner (app/panel/notzugang.py).
cmd_notzugang() {
  need_root notzugang "$@"
  if [ "${1:-}" != --yes ]; then
    [ -t 0 ] || die "notzugang asks first; run it in a terminal (or add --yes)"
    echo "Das setzt ein neues Panel-Passwort, schaltet den zweiten Schritt des Notzugangs aus (die Datei bleibt"
    echo "als .bak) und „Benutzer als Admin“ aus (die Rollen bleiben). Alle Admin-Anmeldungen enden."
    local a; read -r -p "Weiter? [j/N] " a
    case "$a" in j|J|ja|Ja|y|Y|yes) ;; *) echo "Abgebrochen, nichts geändert."; exit 1 ;; esac
  fi
  as_panel_user notzugang.py
}

panel_user() {
  local svc
  svc=$(systemctl show -p User --value speech-spark-panel.service 2>/dev/null || true)
  [ -n "$svc" ] || svc=$(stat -c %U "$VAR/state")
  [ -n "$svc" ] && [ "$svc" != root ] || die "cannot tell the panel's service user"
  echo "$svc"
}

# A panel module run as the panel's service user, so every file keeps its owner: as_panel_user <file.py> [args]
# (a path relative to app/panel, ../entwickeln.py for a module of app/)
as_panel_user() {
  local svc
  svc=$(panel_user)
  cd "$PREFIX/app/panel"
  runuser -u "$svc" -- env -i PATH=/usr/bin:/bin LANG=C.UTF-8 PYTHONUNBUFFERED=1 \
    SPEECH_SPARK_CONFIG="$CONFIG" SPEECH_SPARK_STATE="$VAR/state" SPEECH_SPARK_USERS="$VAR/users" \
    SPEECH_SPARK_VOICES="$VAR/voices" SPEECH_SPARK_PREFIX="$PREFIX" HF_HOME="$VAR/hf" \
    "$PREFIX/venv-panel/bin/python" "$PREFIX/app/panel/$1" "${@:2}"
}

# Wartungspause (app/panel/wartung.py): while an endpoint (language model, speech recognition, speech output) is
# updated the Spark pauses on purpose instead of failing.
cmd_pause() {
  need_root pause "$@"
  as_panel_user wartung.py "$@"
}

# Gehäuse (plan Raspberry-Pi split B7, gehaeuse.py): the case of a panel computer. Root writes everything itself from
# two whole numbers (the fan thresholds), never a line from the panel: the block between the markers in config.txt,
# the module i2c-dev and the groups of the service user. A change needs a restart: GEHAEUSE_NEUSTART in /run says so
# (gone after it), and only then the panel's "Neu starten" restarts the Pi.
GEHAEUSE_TXT=${SPEECH_SPARK_CONFIG_TXT:-/boot/firmware/config.txt}
GEHAEUSE_NEUSTART=${SPEECH_SPARK_GEHAEUSE_NEUSTART:-/run/speech-spark-gehaeuse-neustart}
GEHAEUSE_MODULE=${SPEECH_SPARK_MODULES_D:-/etc/modules-load.d}/speech-spark-gehaeuse.conf
GEHAEUSE_BEGIN="# speech-spark gehaeuse begin"
GEHAEUSE_END="# speech-spark gehaeuse end"

gehaeuse_ohne() {  # config.txt without our block (stdin -> stdout), trailing empty lines dropped
  awk -v b="$GEHAEUSE_BEGIN" -v e="$GEHAEUSE_END" '$0 == b { skip = 1; next } $0 == e { skip = 0; next } !skip' \
    | sed -e :a -e '/^\n*$/{$d;N;ba' -e '}'
}

gehaeuse_schreiben() {  # $1 = the new content of config.txt; written next to it and renamed (a copy of the old stays)
  local new="$GEHAEUSE_TXT.speech-spark.part"
  if [ "$1" = "$(cat "$GEHAEUSE_TXT")" ]; then return 1; fi
  cp -p -- "$GEHAEUSE_TXT" "$GEHAEUSE_TXT.speech-spark-alt"
  printf '%s\n' "$1" >"$new" && mv -f -- "$new" "$GEHAEUSE_TXT"
  : >"$GEHAEUSE_NEUSTART"
}

gehaeuse_ein() {  # $1 = fan on at (°C), $2 = fan off below (°C)
  local an=$1 aus=$2 svc g new
  [[ "$an" =~ ^[0-9]{2}$ && "$aus" =~ ^[0-9]{2}$ ]] && [ "$an" -ge 40 ] && [ "$an" -le 80 ] && [ "$aus" -ge 30 ] \
    && [ "$aus" -lt "$an" ] || { echo "gehaeuse: abgelehnt grenzen"; return 1; }
  [ -f "$GEHAEUSE_TXT" ] || { echo "gehaeuse: abgelehnt kein raspberry pi"; return 1; }
  new="$(gehaeuse_ohne <"$GEHAEUSE_TXT")
$GEHAEUSE_BEGIN
[all]
dtparam=i2c_arm=on
dtparam=spi=on
dtoverlay=gpio-fan,gpiopin=6,temp=$((an * 1000)),hyst=$(((an - aus) * 1000))
$GEHAEUSE_END"
  if gehaeuse_schreiben "$new"; then echo "gehaeuse: config.txt geschrieben"; else echo "gehaeuse: config.txt unveraendert"; fi
  mkdir -p -- "$(dirname "$GEHAEUSE_MODULE")"
  printf 'i2c-dev\n' >"$GEHAEUSE_MODULE"
  modprobe i2c-dev 2>/dev/null || true
  svc=$(panel_user)
  for g in i2c spi gpio; do
    getent group "$g" >/dev/null && usermod -aG "$g" "$svc" && echo "gehaeuse: gruppe $g"
  done
  echo "gehaeuse: eingerichtet"
}

gehaeuse_aus() {
  [ -f "$GEHAEUSE_TXT" ] || { echo "gehaeuse: abgelehnt kein raspberry pi"; return 1; }
  if gehaeuse_schreiben "$(gehaeuse_ohne <"$GEHAEUSE_TXT")"; then echo "gehaeuse: config.txt geschrieben"
  else echo "gehaeuse: config.txt unveraendert"; fi
  rm -f -- "$GEHAEUSE_MODULE"
  echo "gehaeuse: entfernt"
}

gehaeuse_neustart() {
  [ -e "$GEHAEUSE_NEUSTART" ] || { echo "gehaeuse: neustart abgelehnt nicht noetig"; return 1; }
  echo "gehaeuse: neustart"
  systemctl reboot
}

cmd_gehaeuse() {
  local out w an aus
  case "${1:-status}" in
    wunsch-intern)   # only inside speech-spark-gehaeuse: the panel's wish, checked again by gehaeuse.py
      [ "${INVOCATION_ID:-}" ] || die "only inside its own unit"
      out=$(as_panel_user gehaeuse.py wunsch-nehmen) || true
      read -r w an aus <<<"$(tail -n1 <<<"$out")"
      case "$w" in
        ein) gehaeuse_ein "$an" "$aus" ;;
        aus) gehaeuse_aus ;;
        neustart) gehaeuse_neustart ;;
        *) echo "gehaeuse: abgelehnt wunsch"; return 1 ;;
      esac ;;
    ein) need_root gehaeuse ein; gehaeuse_ein "${2:-$(cfg '.chat.gehaeuse_luefter_an // 55')}" "${3:-$(cfg '.chat.gehaeuse_luefter_aus // 48')}" ;;
    aus) need_root gehaeuse aus; gehaeuse_aus ;;
    status)
      if grep -qxF "$GEHAEUSE_BEGIN" "$GEHAEUSE_TXT" 2>/dev/null; then echo "Gehäuse: eingerichtet"; else echo "Gehäuse: nicht eingerichtet"; fi
      [ -e "$GEHAEUSE_NEUSTART" ] && echo "Neustart nötig"
      [ -e /dev/i2c-1 ] && echo "I2C: an" || echo "I2C: aus"
      [ -e /dev/spidev0.0 ] && echo "SPI: an" || echo "SPI: aus" ;;
    *) die "speech-spark gehaeuse [status]|ein [AN AUS]|aus" ;;
  esac
}

# Entwickeln auf dem Pi (app/entwickeln.py, plan opencode-pi, install.sh --entwickeln): spark-dev's branch "lokal"
# installed like an update (Weg B, no GitHub). The work runs in update.sh through the update unit, like the panel's
# button: root checks, rebases and quick-tests the commits in a sandbox and never runs any of them itself.
ENTW_PY() { /usr/bin/python3 -I "$PREFIX/app/entwickeln.py" "$@"; }
als_dev() { runuser -u spark-dev -- env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME=/home/spark-dev /usr/bin/python3 -I "$PREFIX/app/entwickeln.py" "$@"; }
cmd_lokal() {
  local art
  case "${1:-status}" in
    status) need_root lokal status; ENTW_PY status ;;
    einspielen|zurueck|verwerfen)
      need_root lokal "$1"
      id spark-dev >/dev/null 2>&1 || die "Entwickeln auf dem Pi is not installed: sudo ./install.sh --entwickeln"
      im_gang speech-spark-update && die "an update is running already: sudo speech-spark logs update"
      art=$1
      # the same wish the panel writes (one fixed word, the service user's file): update.sh checks it again
      printf '%s' "$art" | runuser -u "$(panel_user)" -- tee "$VAR/state/update-lokal" >/dev/null || die "could not write the wish"
      echo "entwickeln: $art gestartet"
      cmd_update ;;
    testumgebung) need_root lokal testumgebung; shift; ENTW_PY testumgebung "$@" ;;
    an-github)   # Weg A: root takes the branch as a bundle and pushes it as opencode/<thema>; offline it waits (timer)
      need_root lokal an-github
      id spark-dev >/dev/null 2>&1 || die "Entwickeln auf dem Pi is not installed: sudo ./install.sh --entwickeln"
      shift; ENTW_PY an-github "$@" ;;
    zweige) need_root lokal zweige; ENTW_PY zweige ;;
    auftrag) need_root lokal auftrag; ENTW_PY auftrag ;;   # the unit speech-spark-auftrag: the panel's Code-Auftrag wish
    *) die "speech-spark lokal [status]|einspielen|zurueck|verwerfen|testumgebung [--nacht]|an-github [thema|--abbrechen]|zweige" ;;
  esac
}

# where OpenCode finds the language model: the panel's own OpenAI-compatible API (llmapi.py, /v1 on the panel's port) on
# this computer, plain http on the loopback; the context the panel names (entwickeln.py tor-daten), else 65536
entwickeln_ziel() {
  local t
  t=$(as_panel_user ../entwickeln.py tor-daten 2>/dev/null | tail -n 1) || t=""
  printf '%s\n' "${t:-{\}}" | jq -c --arg u "http://127.0.0.1:$(cfg_int .panel.port 31080)/v1" \
    '{url: $u, pem: "", kontext: ((.kontext? // 65536) | if type == "number" and . >= 1024 and . <= 10000000 then floor else 65536 end)}' \
    2>/dev/null || jq -nc --arg u "http://127.0.0.1:$(cfg_int .panel.port 31080)/v1" '{url: $u, pem: "", kontext: 65536}'
}
cmd_entwickeln() {
  local h
  need_root entwickeln "$@"
  id spark-dev >/dev/null 2>&1 || die "Entwickeln auf dem Pi is not installed: sudo ./install.sh --entwickeln"
  case "${1:-status}" in
    status) ENTW_PY status ;;
    schluessel)
      case "${2:-}" in
        neu)   # a new key in spark-dev's file (0600); only its SHA-256 goes into the config; the old one stops working
          h=$(als_dev schluessel-machen | tail -n 1)
          [[ "$h" =~ ^[0-9a-f]{64}$ ]] || die "no new key made"
          as_panel_user ../entwickeln.py schluessel-setzen "$h"
          echo "New key for the panel's language model API in /home/spark-dev/.config/spark/tor-key (the old one no longer works)." ;;
        weg)
          as_panel_user ../entwickeln.py schluessel-setzen weg
          rm -f /home/spark-dev/.config/spark/tor-key
          echo "The key of spark-dev no longer works at the panel's language model API." ;;
        *) die "speech-spark entwickeln schluessel neu|weg" ;;
      esac ;;
    einrichten)   # OpenCode's settings and rules for spark-dev (again after the panel's port changed)
      entwickeln_ziel | als_dev einrichten ;;
    github-schluessel)
      # Weg A: a deploy key of its own (ed25519), root's only (spark-dev and the panel never read it); GitHub's ruleset
      # on main holds for a deploy key, while a token of an admin's account would pass it
      local gk=/etc/speech-spark-github-key
      case "${2:-}" in
        neu)
          [ -L "$gk" ] || [ -L "$gk.pub" ] && die "$gk is a link"
          rm -f -- "$gk" "$gk.pub"
          ( umask 077; ssh-keygen -q -t ed25519 -N "" -C "spark-dev@$(hostname -s) (Speech, opencode/ only)" -f "$gk" ) \
            || die "no key made (ssh-keygen missing?)"
          chown root:root "$gk" "$gk.pub"; chmod 600 "$gk"; chmod 644 "$gk.pub"
          echo "entwickeln: github-schluessel neu"
          echo "Add this as a deploy key with write access (GitHub → the repository → Settings → Deploy keys → Add deploy key):"
          cat "$gk.pub" ;;
        zeigen) [ -f "$gk.pub" ] && [ ! -L "$gk.pub" ] || die "no key yet: sudo speech-spark entwickeln github-schluessel neu"; cat "$gk.pub" ;;
        weg) rm -f -- "$gk" "$gk.pub"; echo "entwickeln: github-schluessel weg (also delete it on GitHub under Deploy keys)" ;;
        *) die "speech-spark entwickeln github-schluessel neu|zeigen|weg" ;;
      esac ;;
    *) die "speech-spark entwickeln [status]|schluessel neu|weg|einrichten|github-schluessel neu|zeigen|weg" ;;
  esac
}

# System-Updates (app/sysupdate.py, Dominik 2026-11-04 „1a 2a 3a 4a“): the operating system of this computer, only in a
# fixed way. Root runs fixed commands and never parses a line: the raw output goes to sysupdate.py as the panel's user,
# which keeps names and versions in a fixed character set. The run: only the system's own sources (other origins and
# firmware or drivers held back for the run, sysupdate.py halten), upgrade with new dependencies but never a removal
# (--no-remove: apt stops instead), non-interactive, old configuration files kept, at the lowest priority. Never a
# restart by itself: only the wish neustart (the admin's „Jetzt neu starten“ or „Heute Nacht“) and only when needed.
SYSUP_NEUSTART=${SPEECH_SPARK_SYSUP_NEUSTART:-/run/speech-spark-systemupdate-neustart}
SYSUP_LOG=/tmp/speech-spark-systemupdate.log   # PrivateTmp of the unit: gone with it
sysup_roh() {   # the facts in sections for sysupdate.py stand; $1 = "frisch" asks the sources first (apt-get update)
  echo "@@sysup apt-update"
  if [ "${1:-}" != frisch ]; then echo ok
  elif LC_ALL=C timeout 900 apt-get -q -o DPkg::Lock::Timeout=300 update >/dev/null 2>&1; then echo ok; else echo fehler; fi
  echo "@@sysup apt"
  LC_ALL=C apt-get -s -o Debug::NoLocking=1 --no-remove --with-new-pkgs upgrade 2>/dev/null | head -c 2000000 || true
  echo "@@sysup policy"
  LC_ALL=C apt-cache policy 2>/dev/null | head -c 500000 || true
  echo "@@sysup neustart"
  if [ -e /var/run/reboot-required ] || [ -e "$SYSUP_NEUSTART" ]; then echo ja; else echo nein; fi
  echo "@@sysup eeprom"
  if command -v rpi-eeprom-update >/dev/null 2>&1; then LC_ALL=C timeout 60 rpi-eeprom-update 2>&1 | head -c 20000 || true; fi
}

sysup_pruefen() { sysup_roh frisch | as_panel_user ../sysupdate.py stand; }

sysup_einspielen() {
  local halten=() gehalten=() p rc
  sysup_pruefen || { echo "systemupdate: einspielen abgelehnt pruefung"; return 1; }
  mapfile -t halten < <(as_panel_user ../sysupdate.py halten)
  for p in "${halten[@]}"; do
    [[ "$p" =~ ^[a-z0-9][a-z0-9+.-]{0,63}$ ]] || { echo "systemupdate: einspielen abgelehnt name"; return 1; }
  done
  # held only for this run, and only those that were not held before are let go again
  for p in "${halten[@]}"; do
    if [ -z "$(apt-mark showhold "$p" 2>/dev/null)" ] && apt-mark hold "$p" >/dev/null 2>&1; then gehalten+=("$p"); fi
  done
  echo "systemupdate: einspielen start ${#halten[@]} gehalten"
  set +e
  LC_ALL=C DEBIAN_FRONTEND=noninteractive NEEDRESTART_SUSPEND=1 NEEDRESTART_MODE=l nice -n 19 ionice -c 3 \
    apt-get -y -q -o DPkg::Lock::Timeout=300 -o Dpkg::Options::=--force-confdef -o Dpkg::Options::=--force-confold \
    -o Dpkg::Use-Pty=0 --no-remove --with-new-pkgs upgrade 2>&1 | tee "$SYSUP_LOG" | as_panel_user ../sysupdate.py fortschritt
  rc=${PIPESTATUS[0]}
  set -e
  if [ "${#gehalten[@]}" -gt 0 ]; then apt-mark unhold "${gehalten[@]}" >/dev/null 2>&1 || echo "systemupdate: freigeben fehler"; fi
  # a new kernel, firmware or C library takes effect only after a restart: the marker says so (gone with the restart)
  if grep -Eq '^Setting up (linux-image|linux-modules|raspi-firmware|libc6|systemd|dbus)[ :]' "$SYSUP_LOG" 2>/dev/null; then : >"$SYSUP_NEUSTART"; fi
  rm -f -- "$SYSUP_LOG"
  as_panel_user ../sysupdate.py ende "$rc"
  sysup_roh | as_panel_user ../sysupdate.py stand >/dev/null || true
  [ "$rc" = 0 ]
}

sysup_neustart() {
  if [ -e /var/run/reboot-required ] || [ -e "$SYSUP_NEUSTART" ]; then
    echo "systemupdate: neustart"
    systemctl reboot
  else
    echo "systemupdate: neustart abgelehnt nicht noetig"; return 1
  fi
}

cmd_systemupdate() {
  local w
  case "${1:-status}" in
    wunsch-intern)   # only inside speech-spark-systemupdate: the wish, checked again by sysupdate.py
      [ "${INVOCATION_ID:-}" ] || die "only inside its own unit"
      w=$(as_panel_user ../sysupdate.py wunsch-nehmen | tail -n 1) || true
      case "$w" in
        pruefen) sysup_pruefen >/dev/null ;;
        einspielen) sysup_einspielen ;;
        neustart) sysup_neustart ;;
        *) echo "systemupdate: abgelehnt wunsch"; return 1 ;;
      esac ;;
    pruefen) need_root systemupdate pruefen; sysup_pruefen ;;
    einspielen) need_root systemupdate einspielen; sysup_einspielen ;;
    neustart) need_root systemupdate neustart; sysup_neustart ;;
    status) LC_ALL=C apt-get -s -o Debug::NoLocking=1 --no-remove --with-new-pkgs upgrade 2>/dev/null | grep -c '^Inst ' || true
      { [ -e /var/run/reboot-required ] || [ -e "$SYSUP_NEUSTART" ]; } && echo "Neustart nötig" || true ;;
    *) die "speech-spark systemupdate [status]|pruefen|einspielen|neustart" ;;
  esac
}

# Wissen messen (app/panel/wissensmessung.py, Wissenskarte Stufe 4): one run as the panel user, numbers only; the
# measuring process lowers its own priority and stops while somebody speaks (with the part fund: Finden's search index)
cmd_wissen() {
  case "${1:-}" in
    messen) need_root wissen messen; shift; as_panel_user wissensmessung.py cli "$@" ;;
    *) die "speech-spark wissen messen [synth [anzahl] [--ohne-grenzen] | profil <name>] [--json]" ;;
  esac
}

[ -r "$CONFIG" ] || die "cannot read $CONFIG; run with sudo (or install first)"
case "${1:-}" in
  status) shift; cmd_status ;;
  info) shift; cmd_info ;;
  update) shift; cmd_update "$@" ;;
  logs) shift; cmd_logs "$@" ;;
  panel) shift; cmd_panel "$@" ;;
  notzugang) shift; cmd_notzugang "$@" ;;
  pause) shift; cmd_pause "$@" ;;
  weiter) shift; cmd_pause weiter ;;
  gehaeuse) shift; cmd_gehaeuse "$@" ;;
  wissen) shift; cmd_wissen "$@" ;;
  systemupdate) shift; cmd_systemupdate "$@" ;;
  lokal) shift; cmd_lokal "$@" ;;
  entwickeln) shift; cmd_entwickeln "$@" ;;
  ""|-h|--help|help) sed -n '2,26p' "$0" | sed 's/^# \{0,1\}//' ;;
  *) die "unknown command: $1 (see: speech-spark help)" ;;
esac
