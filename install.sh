#!/usr/bin/env bash
# Speech: installs the voice assistant Spark (web panel, Notbetrieb mit Parakeet, Pi-Stimme) as systemd
# services on a Raspberry Pi 5 or another 64-bit Linux computer. Every model (language, speech recognition, speech
# output, pictures, music) comes from OpenAI-compatible endpoints the admin enters in the panel (Einstellungen → Endpunkte).
#
#   sudo ./install.sh                  # install, or update
#   sudo ./install.sh --gehaeuse pironman5  # the computer's case: display, status LEDs, fans (then restart)
#   sudo ./install.sh --entwickeln     # OpenCode for the user spark-dev (Entwickeln auf dem Pi)
#   sudo ./install.sh --youtube        # the pinned yt-dlp in venv-ytdlp (YouTube-Links abschreiben)
#   sudo ./install.sh --fernbild       # guacd for Fernzugang → Bildschirm (built here once)
#   sudo ./install.sh --password XYZ   # panel password (otherwise generated)
#   sudo ./install.sh --yes            # ask nothing
#   sudo ./install.sh --uninstall      # remove services; add --purge for everything
#
# Later updates: the "Update" button in the panel, or  sudo speech-spark update
# On the shell: sudo speech-spark  (status, info, update, logs, …)
set -euo pipefail
# pip asks only PyPI: Raspberry Pi OS adds piwheels in /etc/pip.conf, a second index that could hand out another build or
# a package of the same name; no pip.conf and no index from outside counts
export PIP_CONFIG_FILE=/dev/null
unset PIP_INDEX_URL PIP_EXTRA_INDEX_URL

PREFIX=/opt/speech-spark
ETC=/etc/speech-spark
VAR=/var/lib/speech-spark
SVC_USER=speech
DEFAULT_REMOTE=https://github.com/db9979/speech-on-dgx-spark
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PASSWORD=""; FROM_UPDATE=0; YES=0
GEHAEUSE_PICK=""; FERNBILD_PICK=0; ENTWICKELN_PICK=0; YOUTUBE_PICK=0
while [ $# -gt 0 ]; do
  case "$1" in
    --password) PASSWORD="$2"; shift ;;
    --gehaeuse) GEHAEUSE_PICK="${2:-}"; shift ;;
    --fernbild) FERNBILD_PICK=1 ;;        # Fernzugang → Bildschirm: guacd on 127.0.0.1 (app/panel/fernbild.py)
    --entwickeln) ENTWICKELN_PICK=1 ;;    # Entwickeln auf dem Pi: OpenCode for spark-dev, local changes (app/entwickeln.py)
    --youtube) YOUTUBE_PICK=1 ;;          # YouTube-Links abschreiben: yt-dlp pinned in venv-ytdlp (app/panel/ytquelle.py)
    --yes|-y) YES=1 ;;
    --update) FROM_UPDATE=1 ;;  # set by update.sh
    # calls of earlier versions (update.sh, speech-spark panel enable): there is only the assistant now
    --mode) case "${2:-}" in panel|full) ;; *) echo "--mode: only the assistant is installed now (no --mode needed)" >&2; exit 2 ;; esac; shift ;;
    --no-smoke) ;;
    --uninstall) shift; exec "$SRC/uninstall.sh" "$@" ;;
    -h|--help) sed -n '2,16p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done
case "$GEHAEUSE_PICK" in ""|pironman5) ;; *) echo "--gehaeuse: pironman5" >&2; exit 2 ;; esac

say()  { printf '\n\033[1;34m==>\033[0m %s\n' "$*"; progress "$*"; }
# During an update the panel shows a progress bar; each step also goes into this file.
progress() {
  [ -n "${SPEECH_SPARK_PROGRESS:-}" ] || return 0
  # the file lies in the service user's state folder: read as that user (never through a planted link)
  local n j c; c=$(as_svc cat -- "$SPEECH_SPARK_PROGRESS" 2>/dev/null) || return 0
  n=$(printf '%s\n' "$c" | jq -r '.step // 0' 2>/dev/null || echo 0)
  [[ "$n" =~ ^[0-9]{1,4}$ ]] || n=0
  j=$(printf '%s\n' "$c" | jq -c --arg t "$1" --argjson n "$((n + 1))" --argjson now "$(date +%s)" \
    '.step=$n | .text=$t | .updated=$now' 2>/dev/null) || return 0
  printf '%s\n' "$j" | as_svc tee -- "$SPEECH_SPARK_PROGRESS" >/dev/null 2>&1 || true
}
warn() { printf '\033[1;33mWARN:\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31mERROR:\033[0m %s\n' "$*" >&2; exit 1; }
# $ETC and $VAR/state belong to the service user, so root never writes or chowns there through a
# link it may have planted: such links (and anything that is not a plain file) are removed first.
no_links() { local f; for f in "$@"; do if [ -L "$f" ] || { [ -e "$f" ] && [ ! -f "$f" ]; }; then rm -rf -- "$f"; fi; done; }
# Between such a check and a write the service user could still put a link there. So root writes a
# file there only by renaming one it made in /etc (root's own folder, same file system; a rename
# replaces the name and never follows a link), and files in $VAR/state as the service user itself.
as_svc() { runuser -u "$SVC_USER" -- "$@"; }
put_file() {  # $1 = file in $ETC, $2 = mode, $3 = owner:group; the content comes from stdin
  local tmp; tmp=$(mktemp "$(dirname "$ETC")/.speech-spark.XXXXXX")
  cat >"$tmp"; chmod "$2" "$tmp"; chown "$3" "$tmp"; mv -fT -- "$tmp" "$1"
}
# $ETC belongs to the service user too: root reads config.json only as that user, so a link planted there
# never makes root read one of its own files (and write it back as config.json)
cfg_json() { as_svc cat -- "$ETC/config.json"; }
cfgq() { cfg_json | jq "$@"; }
jqi()  { local j; j=$(cfg_json | jq "$@") && [ -n "$j" ] && printf '%s\n' "$j" | put_file "$ETC/config.json" 640 "$SVC_USER:$SVC_USER"; }

[ "$(id -u)" = 0 ] || die "run with sudo"
# a 64-bit system and Python 3.11 or newer: the panel's environment is built from the lock file, which the self-test
# covers for 3.11 to 3.13
case "$(uname -m)" in aarch64|x86_64) ;; *) die "Spark needs a 64-bit system (e.g. Raspberry Pi OS Lite 64-bit)" ;; esac
python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2>/dev/null || die "Spark needs Python 3.11 or newer"

# ---------------------------------------------------------------- packages
say "System packages"
export DEBIAN_FRONTEND=noninteractive
# apt may be busy (unattended-upgrades, another apt): wait for its locks up to 10 minutes instead of
# failing at once ("Sperre /var/lib/apt/lists/lock konnte nicht erlangt werden", update V01.0.150)
apt_wait() {
  local i
  for i in $(seq 1 20); do
    apt-get -o DPkg::Lock::Timeout=30 "$@" && return 0
    echo "   apt is busy or failed, trying again in 30 s ($i/20)"
    sleep 30
  done
  return 1
}
PKGS="python3 python3-venv python3-dev build-essential git openssl ffmpeg libopus0 sox libsox-fmt-all libsndfile1 curl jq iproute2"
# An update leaves apt alone when every package is there already (security updates come from the
# system's own unattended-upgrades): apt update costs CPU and time while somebody may be talking.
if [ "$FROM_UPDATE" = 1 ] && dpkg -s $PKGS >/dev/null 2>&1; then
  echo "   all packages are installed, apt skipped"
elif ! { apt_wait update -q && apt_wait install -y -q $PKGS; }; then
  # an update only needs packages that the first install already put there
  if [ "$FROM_UPDATE" = 1 ] && dpkg -s $PKGS >/dev/null 2>&1; then
    warn "apt is still busy; all needed packages are already installed, going on without apt"
  else
    die "apt did not finish (another apt is still running?). Try again in a few minutes."
  fi
fi
# Anrufe von unterwegs (app/panel/anrufe.py): coturn as the Vermittler, run only by its own unit below and only
# while the admin switch is on. The distribution's coturn.service is masked before installing, so it never starts
# with its defaults; missing coturn only means calls stay at home (never stops an update).
# mask --now: also stops one that already runs (coturn installed by hand before the mask: it holds port 3478)
systemctl mask --now coturn.service >/dev/null 2>&1 || true
if ! command -v turnserver >/dev/null 2>&1; then
  # an update skips "apt update" above, so the package lists may be too old to know coturn: fresh lists first
  { apt-get -o DPkg::Lock::Timeout=120 update -q && \
    apt-get -o DPkg::Lock::Timeout=120 install -y -q --no-install-recommends coturn; } \
    || warn "coturn not installed: calls only work at home for now (sudo apt install coturn, then sudo speech-spark update)"
fi
PY=$(command -v python3)

# ---------------------------------------------------------------- user and dirs
say "Service user and directories"
id "$SVC_USER" >/dev/null 2>&1 || useradd --system --home-dir "$VAR" --shell /usr/sbin/nologin "$SVC_USER"
for g in video render systemd-journal; do getent group "$g" >/dev/null && usermod -aG "$g" "$SVC_USER"; done
install -d -o root -g root -m 755 "$PREFIX"
install -d -o "$SVC_USER" -g "$SVC_USER" -m 750 "$ETC" "$VAR" "$VAR/hf" "$VAR/voices" "$VAR/state"
install -d -o "$SVC_USER" -g "$SVC_USER" -m 700 "$VAR/users"   # profiles and their memory
install -d -o "$SVC_USER" -g "$SVC_USER" -m 700 "$VAR/backups" # daily backups made by the panel
chmod 755 "$VAR"

# ---------------------------------------------------------------- own git clone for updates
# The panel's update button works on $PREFIX/src, independent of where you cloned this repo.
# It is owned by root: the panel can trigger an update but cannot change what gets installed.
if [ "$SRC" != "$PREFIX/src" ]; then
  say "Git clone for updates in $PREFIX/src"
  remote=$DEFAULT_REMOTE; commit=""
  if git -C "$SRC" rev-parse HEAD >/dev/null 2>&1; then
    remote=$(git -C "$SRC" remote get-url origin 2>/dev/null || echo "$DEFAULT_REMOTE")
    commit=$(git -C "$SRC" rev-parse HEAD)
  fi
  if [ ! -d "$PREFIX/src/.git" ]; then
    git clone --quiet --branch main "$remote" "$PREFIX/src" || die "could not clone $remote"
  fi
  git -C "$PREFIX/src" remote set-url origin "$remote"
  git -C "$PREFIX/src" fetch --quiet origin main
  if [ -n "$commit" ] && git -C "$PREFIX/src" cat-file -e "$commit^{commit}" 2>/dev/null; then
    git -C "$PREFIX/src" reset --hard --quiet "$commit"
  else
    [ -n "$commit" ] && warn "your checkout is at a commit that is not on GitHub; updates will follow origin/main"
    git -C "$PREFIX/src" reset --hard --quiet origin/main
  fi
fi
INSTALL_FROM="$SRC"   # the files installed now are the ones next to this script

# ---------------------------------------------------------------- config
no_links "$ETC/config.json"
if [ ! -f "$ETC/config.json" ]; then
  say "Writing $ETC/config.json"
  put_file "$ETC/config.json" 640 "$SVC_USER:$SVC_USER" <"$INSTALL_FROM/app/config.default.json"
else
  say "Keeping $ETC/config.json (adding settings introduced by this version)"
  merged=$(cfg_json | jq -s '.[0] * .[1]' "$INSTALL_FROM/app/config.default.json" -) \
    && printf '%s\n' "$merged" | put_file "$ETC/config.json" 640 "$SVC_USER:$SVC_USER"
fi
[ "$(cfgq -r .chat.max_tokens)" = 600 ] && jqi '.chat.max_tokens=4096'   # old default cut long answers off
# The first voice-chat prompt gave pompous, overexcited answers; replace it if untouched.
OLD_PROMPT='Du bist ein freundlicher Sprachassistent. Deine Antworten werden vorgelesen: antworte kurz und natürlich in ganzen Sätzen, ohne Listen, Tabellen, Markdown, Code oder Emojis. Antworte in der Sprache, in der du angesprochen wirst.'
if [ "$(cfgq -r .chat.system_prompt)" = "$OLD_PROMPT" ]; then
  jqi --slurpfile d "$INSTALL_FROM/app/config.default.json" '.chat.system_prompt=$d[0].chat.system_prompt'
fi
# plan raspberry-split B7: the case of this computer (Funktionen → Gehäuse)
[ -n "$GEHAEUSE_PICK" ] && jqi --arg a "$GEHAEUSE_PICK" '.chat.gehaeuse = true | .chat.gehaeuse_art = $a'
no_links "$ETC/config.json"
chown -h "$SVC_USER:$SVC_USER" "$ETC/config.json"; as_svc chmod 640 "$ETC/config.json"
# root's marks of the install with a model computer (the install mode, the door) and the old connection details with
# the speech APIs' key: gone with the model computer (2026-12-17)
no_links "$ETC/mode" "$ETC/teilen" "$ETC/connection.txt"
rm -f -- "$ETC/mode" "$ETC/teilen" "$ETC/connection.txt"

cfg() { cfgq -r "$1"; }
# Numbers from the config only ever as plain digits: the file belongs to the service user, and bash
# would run a command hidden in a value used in $(( )). Anything else falls back to the default.
cfg_int() { local v; v=$(cfg "$1"); if [[ "$v" =~ ^[0-9]{1,6}$ ]]; then echo "$v"; else echo "$2"; fi; }

# Browsers only allow the microphone on https (or localhost), so the panel also listens on an
# https port with a self-signed certificate for the voice chat.
TLS="$ETC/tls"
if [ "$(cfg '.panel.https_port // 0')" != 0 ] && [ ! -s "$TLS/cert.pem" ]; then
  say "Creating a self-signed certificate for the panel's https port (needed for the microphone)"
  [ -L "$TLS" ] && rm -f -- "$TLS"
  as_svc mkdir -p "$TLS"
  san="DNS:localhost,DNS:$(hostname),DNS:$(hostname).local,IP:127.0.0.1"
  for ip in $(hostname -I 2>/dev/null); do case "$ip" in *:*) ;; *) san="$san,IP:$ip" ;; esac; done
  # made by the service user in its own folder (root never writes through a link there)
  as_svc openssl req -x509 -newkey rsa:2048 -nodes -days 3650 -subj "/CN=$(hostname) speech-spark" \
    -addext "subjectAltName=$san" -keyout "$TLS/key.pem" -out "$TLS/cert.pem" >/dev/null 2>&1 \
    || warn "could not create the certificate; the voice chat then only works on http://localhost"
fi
[ -L "$TLS" ] && rm -f -- "$TLS"
if [ -d "$TLS" ]; then
  chown -R "$SVC_USER:$SVC_USER" "$TLS"   # -R never follows links; an old root-made folder becomes the service user's
  # the door's certificate of the model computer (tor-*.pem) went with it; removed by the service user in its own folder
  as_svc rm -f -- "$TLS/tor-cert.pem" "$TLS/tor-key.pem"
  as_svc chmod 700 "$TLS"; as_svc chmod 600 "$TLS"/key.pem 2>/dev/null || true
fi
HTTPS_PORT=$(cfg_int '.panel.https_port // 0' 0)
PANEL_PORT=$(cfg_int .panel.port 31080)
NOTASR_PORT=31009   # common.NOTASR_PORT (127.0.0.1)
NOTTTS_PORT=31022   # common.NOTTTS_PORT (127.0.0.1)

# ---------------------------------------------------------------- ports
say "Checking ports"
ports="$PANEL_PORT $NOTASR_PORT $NOTTTS_PORT"
[ "$HTTPS_PORT" != 0 ] && ports="$ports $HTTPS_PORT"
for p in $ports; do
  owner=$(ss -ltnpH "sport = :$p" 2>/dev/null | head -1)
  [ -n "$owner" ] || continue
  pid=$(grep -oE 'pid=[0-9]+' <<<"$owner" | head -1 | cut -d= -f2)
  user=""
  if [ -n "$pid" ]; then user=$(ps -o user= -p "$pid" | tr -d ' '); fi
  # our own services from a previous install are fine
  if [ "$user" != "$SVC_USER" ]; then
    die "port $p is already in use: $owner. Change it in $ETC/config.json and re-run."
  fi
done

# ---------------------------------------------------------------- python envs
say "Python env for the panel"
# sherpa-onnx + huggingface_hub: the Parakeet recognizer (CPU) of the Notbetrieb; onnxruntime: Smart Turn in the panel
# The environment is built from app/requirements-panel.lock: exactly those versions, each file checked against its
# hash (pip --require-hashes), the same file the GitHub test installs (V01.0.286). The lock already holds every
# dependency, so pip installs it with --no-deps: rmscene's packaging<24 pin (it only uses packaging.version.Version)
# is overridden there, packaging stays current (requirements-panel.override).
PANEL_LOCK="$INSTALL_FROM/app/requirements-panel.lock"
[ -f "$PANEL_LOCK" ] || die "app/requirements-panel.lock is missing"
panel_old=0
if [ -x "$PREFIX/venv-panel/bin/python" ] && [ ! -f "$PREFIX/venv-panel/.locked" ]; then
  # Einmal-Umstellung (Ausdünnen 8, V01.1.359): an environment made before the lock file (before V01.0.286)
  # is built anew from it once. The old one waits beside it; when pip fails it comes back unchanged and the next
  # update tries again (a warning, the update goes on).
  echo "   venv-panel: made before the lock file, built anew from it once"
  rm -rf -- "$PREFIX/venv-panel.alt"
  mv -- "$PREFIX/venv-panel" "$PREFIX/venv-panel.alt"
  if "$PY" -m venv "$PREFIX/venv-panel" \
     && "$PREFIX/venv-panel/bin/pip" install -q --no-deps --require-hashes -r "$PANEL_LOCK"; then
    rm -rf -- "$PREFIX/venv-panel.alt"
  else
    rm -rf -- "$PREFIX/venv-panel"; mv -- "$PREFIX/venv-panel.alt" "$PREFIX/venv-panel"
    warn "venv-panel could not be built from app/requirements-panel.lock; the old environment stays, next update tries again"
    panel_old=1
  fi
fi
if [ "$panel_old" = 0 ]; then
  # .locked holds the SHA-256 of the lock file it was built from: an update with the same lock skips pip
  lock_sum=$(sha256sum "$PANEL_LOCK" | cut -c1-64)
  if [ "$FROM_UPDATE" = 1 ] && [ -x "$PREFIX/venv-panel/bin/python" ] && [ ! -L "$PREFIX/venv-panel/.locked" ] \
     && [ "$(cat "$PREFIX/venv-panel/.locked" 2>/dev/null)" = "$lock_sum" ]; then
    echo "   venv-panel: lock file unchanged, pip skipped"
  else
    [ -x "$PREFIX/venv-panel/bin/python" ] || "$PY" -m venv "$PREFIX/venv-panel"
    "$PREFIX/venv-panel/bin/pip" install -q --no-deps --require-hashes -r "$PANEL_LOCK"
  fi
  rm -f -- "$PREFIX/venv-panel/.locked"; printf '%s\n' "$lock_sum" >"$PREFIX/venv-panel/.locked"
  rm -f -- "$PREFIX/venv-panel/.pkgs" "$PREFIX/venv-panel/.docmake" "$PREFIX/venv-panel/.speicher"   # marks of the old way
fi

# ---------------------------------------------------------------- OpenCode (Entwickeln auf dem Pi, plan opencode-pi)
# OpenCode (MIT): one binary from the npm registry, version and SHA-512 pinned in the app (OPENCODE_VERSION,
# OPENCODE_SHA512), checked before it is unpacked, never updated by itself.
# opencode_holen <folder>: the one download of OpenCode
opencode_holen() {
  local dir=$1 otmp got pin="$INSTALL_FROM/app/entwickeln.py"
  OC_VERSION=$(sed -n 's/^OPENCODE_VERSION = "\([0-9.]*\)".*$/\1/p' "$pin")
  case "$(uname -m)" in aarch64|arm64) OC_ARCH=arm64 ;; x86_64) OC_ARCH=x64 ;; *) die "no OpenCode for $(uname -m)" ;; esac
  OC_SHA=$(sed -n "s/^    \"$OC_ARCH\": \"\([A-Za-z0-9+\/=]*\)\",\$/\1/p" "$pin")
  [ -n "$OC_VERSION" ] && [ -n "$OC_SHA" ] || die "the app names no OpenCode version or hash"
  if [ -L "$dir" ] || [ "$(cat "$dir/.version" 2>/dev/null)" != "$OC_VERSION $OC_ARCH" ] || [ ! -x "$dir/bin/opencode" ]; then
    say "OpenCode $OC_VERSION ($OC_ARCH, checked with SHA-512) into $dir"
    otmp=$(mktemp -d)
    curl -fsSL --proto '=https' --max-filesize 300000000 -o "$otmp/oc.tgz" \
      "https://registry.npmjs.org/opencode-linux-$OC_ARCH/-/opencode-linux-$OC_ARCH-$OC_VERSION.tgz" \
      || { rm -rf -- "$otmp"; die "could not fetch OpenCode $OC_VERSION"; }
    got=$(python3 -c 'import base64, hashlib, sys; print(base64.b64encode(hashlib.sha512(open(sys.argv[1], "rb").read()).digest()).decode())' "$otmp/oc.tgz")
    [ "$got" = "$OC_SHA" ] || { rm -rf -- "$otmp"; die "OpenCode download does not match its SHA-512 (${pin#"$INSTALL_FROM/"})"; }
    tar -xzf "$otmp/oc.tgz" -C "$otmp" --no-same-owner package/bin/opencode || { rm -rf -- "$otmp"; die "OpenCode package has no binary"; }
    rm -rf -- "$dir.new"
    install -d -m 755 "$dir.new/bin" && install -m 755 "$otmp/package/bin/opencode" "$dir.new/bin/opencode"
    printf '%s\n' "$OC_VERSION $OC_ARCH" >"$dir.new/.version"
    rm -rf -- "$otmp" "$dir" && mv -- "$dir.new" "$dir"
  fi
}
# OpenCode for a person on this computer (user spark-dev, app/entwickeln.py), in its own folder. Once set up, an update
# keeps it. The rest (user, clone, rules, firewall, limits) comes after the switch to the new version, below.
WITH_ENTWICKELN=$ENTWICKELN_PICK; id -u spark-dev >/dev/null 2>&1 && [ -x "$PREFIX/opencode/bin/opencode" ] && WITH_ENTWICKELN=1
[ "$WITH_ENTWICKELN" = 1 ] && opencode_holen "$PREFIX/opencode"

# ---------------------------------------------------------------- YouTube-Links abschreiben (optional, plan open-notebook 3b)
# yt-dlp (Unlicense) alone in its own environment: exactly the version and SHA-256 of app/requirements-ytdlp.lock, the
# wheel only, without its optional dependencies, once per version of that file (.ytdlp holds its SHA-256). The panel
# runs it only with fixed options and only through its netguard proxy (app/panel/ytquelle.py, netproxy.py). Without
# the option nothing is fetched; once there, an update keeps it current.
WITH_YOUTUBE=$YOUTUBE_PICK; [ -x "$PREFIX/venv-ytdlp/bin/python" ] && WITH_YOUTUBE=1
YT_LOCK="$INSTALL_FROM/app/requirements-ytdlp.lock"
if [ "$WITH_YOUTUBE" = 1 ] && [ -f "$YT_LOCK" ]; then
  yt_sum=$(sha256sum "$YT_LOCK" | cut -c1-64)
  if [ ! -L "$PREFIX/venv-ytdlp" ] && [ ! -L "$PREFIX/venv-ytdlp/.ytdlp" ] && [ -x "$PREFIX/venv-ytdlp/bin/python" ] \
     && [ "$(cat "$PREFIX/venv-ytdlp/.ytdlp" 2>/dev/null)" = "$yt_sum" ]; then
    echo "   venv-ytdlp: yt-dlp unchanged, pip skipped"
  else
    say "yt-dlp for YouTube-Links abschreiben (pinned with SHA-256) into $PREFIX/venv-ytdlp"
    [ -L "$PREFIX/venv-ytdlp" ] && die "$PREFIX/venv-ytdlp is a link"
    [ -x "$PREFIX/venv-ytdlp/bin/python" ] || "$PY" -m venv "$PREFIX/venv-ytdlp"
    "$PREFIX/venv-ytdlp/bin/pip" install -q --no-deps --require-hashes --only-binary :all: -r "$YT_LOCK" \
      || die "yt-dlp could not be installed (app/requirements-ytdlp.lock)"
    rm -f -- "$PREFIX/venv-ytdlp/.ytdlp"; printf '%s\n' "$yt_sum" >"$PREFIX/venv-ytdlp/.ytdlp"
  fi
fi

# ---------------------------------------------------------------- Satzende am Tonfall (Smart Turn, app/smartturn.py)
# The 8 MB int8 ONNX model of Smart Turn v3.2 (BSD-2-Clause) from the pinned pipecat-ai wheel on PyPI: the wheel and the
# model are checked against their SHA-256 in app/smartturn.py, only the model is kept (root's, read-only). The panel runs
# it itself (onnxruntime from venv-panel) and checks it again before every load. Small, so always there; the admin
# switch decides its use.
ST_PATH=$(sed -n 's/^WHEEL_PATH = "\([0-9a-f]\{2\}\/[0-9a-f]\{2\}\/[0-9a-f]\{60\}\)".*$/\1/p' "$INSTALL_FROM/app/smartturn.py")
ST_VER=$(sed -n 's/^WHEEL_VERSION = "\([0-9.]*\)".*$/\1/p' "$INSTALL_FROM/app/smartturn.py")
ST_WHEEL=$(sed -n 's/^WHEEL_SHA256 = "\([0-9a-f]\{64\}\)"$/\1/p' "$INSTALL_FROM/app/smartturn.py")
ST_SHA=$(sed -n 's/^MODEL_SHA256 = "\([0-9a-f]\{64\}\)"$/\1/p' "$INSTALL_FROM/app/smartturn.py")
ST_MEMBER=$(sed -n 's/^MEMBER = "\([A-Za-z0-9_.\/-]*\)"$/\1/p' "$INSTALL_FROM/app/smartturn.py")
ST_DEST="$PREFIX/smartturn/$(basename "$ST_MEMBER")"
if [ -n "$ST_PATH" ] && [ -n "$ST_VER" ] && [ -n "$ST_WHEEL" ] && [ -n "$ST_SHA" ] && [ -n "$ST_MEMBER" ]; then
  if [ -L "$PREFIX/smartturn" ] || [ "$(sha256sum "$ST_DEST" 2>/dev/null | cut -c1-64)" != "$ST_SHA" ]; then
    say "Satzende am Tonfall: Smart Turn v3.2 (pipecat-ai $ST_VER, checked with SHA-256)"
    stmp=$(mktemp -d)
    if curl -fsSL --proto '=https' --max-filesize 30000000 -o "$stmp/w.whl" \
         "https://files.pythonhosted.org/packages/$ST_PATH/pipecat_ai-$ST_VER-py3-none-any.whl" \
       && [ "$(sha256sum "$stmp/w.whl" | cut -c1-64)" = "$ST_WHEEL" ] \
       && python3 -I -c 'import sys, zipfile; open(sys.argv[3], "wb").write(zipfile.ZipFile(sys.argv[1]).read(sys.argv[2]))' \
            "$stmp/w.whl" "$ST_MEMBER" "$stmp/m.onnx" \
       && [ "$(sha256sum "$stmp/m.onnx" | cut -c1-64)" = "$ST_SHA" ]; then
      rm -rf -- "$PREFIX/smartturn" && install -d -m 755 "$PREFIX/smartturn" && install -m 644 "$stmp/m.onnx" "$ST_DEST"
    else
      warn "Smart Turn download failed or does not match its SHA-256; Satzende am Tonfall measures nothing"
    fi
    rm -rf -- "$stmp"
  fi
else
  warn "app/smartturn.py names no Smart Turn wheel or hash"
fi

# ---------------------------------------------------------------- Notbetrieb mit Parakeet and Pi-Stimme
# The models are there before the switch is ever on (offline later); both only fetch what is missing and check it.
say "Downloading the Parakeet recognizer for the emergency mode (~640 MB, only what is missing)"
{ cat "$INSTALL_FROM/app/parakeet.py"; echo 'download()'; } \
  | sudo -u "$SVC_USER" HF_HOME="$VAR/hf" "$PREFIX/venv-panel/bin/python" - \
  || warn "Parakeet download failed; run sudo speech-spark update again for the emergency mode"
say "Fetching the Pi voice for the emergency mode (~64 MB, checked against its pinned SHA-256)"
sudo -u "$SVC_USER" SPEECH_SPARK_STATE="$VAR/state" "$PREFIX/venv-panel/bin/python" "$INSTALL_FROM/app/pistimme.py" laden \
  || warn "Pi voice download failed; run sudo speech-spark update again for the Pi voice"

# ---------------------------------------------------------------- self-test (before anything goes live)
# The new code against a fake LLM, TTS and Home Assistant in a throw-away folder. In an update a
# failure stops here, while the running version is untouched.
if [ "${SPEECH_SPARK_NO_SELFTEST:-0}" = 1 ]; then
  say "Self-test skipped (putting the previous version back)"
else
# The whole self-test ran past the 900 s limit on a Raspberry Pi; GitHub's "Tests" run the whole one for every version
# on main. Here a short smoke test loads every module with the packages of this computer and starts the panel once,
# with the lowest CPU and disk priority, so an answer that is being spoken right now keeps its speed.
SELFTEST_LOG="$PREFIX/selftest.log"
if [ -f "$INSTALL_FROM/app/tests/test_rauchtest.py" ]; then
  if [ "$FROM_UPDATE" = 1 ] && [ "${SPEECH_SPARK_TESTED:-0}" = 1 ]; then
    say "Self-test of the panel: smoke test (this version passed GitHub's tests)"
  else
    say "Self-test of the panel: smoke test (GitHub's tests run the whole self-test)"
  fi
  SELFTEST_ARGS=(-m unittest tests.test_rauchtest)
else
  say "Self-test of the panel (fake LLM and TTS, nothing real is touched)"
  SELFTEST_ARGS=(-m unittest discover -s tests -t .)
fi
# selftest.py: a failed test gets one second try; red twice stays red, green the second time is a WARNUNG line
# (same rule as GitHub's "Tests", Dominik 2026-10-11)
if [ -f "$INSTALL_FROM/app/selftest.py" ]; then
  SELFTEST_ARGS=(selftest.py "${SELFTEST_ARGS[@]:2}")
fi
work=$(mktemp -d); cp -r "$INSTALL_FROM/app" "$work/app"
if (cd "$work/app" && nice -n 19 ionice -c 2 -n 7 timeout 900 "$PREFIX/venv-panel/bin/python" -W ignore "${SELFTEST_ARGS[@]}" >"$SELFTEST_LOG" 2>&1); then
  echo "   $(grep -E '^Ran ' "$SELFTEST_LOG" | head -1) - all passed"
  grep -E '^WARNUNG erst im zweiten Versuch' "$SELFTEST_LOG" | sed 's/^/   /' || true
else
  tail -n 25 "$SELFTEST_LOG"
  rm -rf "$work"
  [ "$FROM_UPDATE" = 1 ] && die "self-test failed (details: $SELFTEST_LOG); the running version stays"
  warn "self-test failed (details: $SELFTEST_LOG); the services are installed anyway"
fi
rm -rf "$work"
fi

# ================================================================ switch to the new version
# Everything above can fail without touching the running services. From here on the
# new code goes live; update.sh sees the mark and puts the previous version back if a later
# step fails.
[ "$FROM_UPDATE" = 1 ] && touch "$PREFIX/.switched"
say "Installing application files"
rm -rf "$PREFIX/app.new"
cp -r "$INSTALL_FROM/app" "$PREFIX/app.new"
# "Was ist neu" in the panel shows the changelog of exactly this version
if [ -f "$INSTALL_FROM/CHANGELOG.md" ] && [ ! -L "$INSTALL_FROM/CHANGELOG.md" ]; then
  cp -- "$INSTALL_FROM/CHANGELOG.md" "$PREFIX/app.new/CHANGELOG.md"
fi
chmod -R a+rX "$PREFIX/app.new"
rm -rf "$PREFIX/app.old"
[ -d "$PREFIX/app" ] && mv "$PREFIX/app" "$PREFIX/app.old"
mv "$PREFIX/app.new" "$PREFIX/app"
rm -rf "$PREFIX/app.old"

# version shown in the panel
if git -C "$PREFIX/src" rev-parse HEAD >/dev/null 2>&1; then
  g() { git -C "$PREFIX/src" log -1 --format="$1"; }
  jq -n --arg c "$(g %H)" --arg s "$(g %h)" --arg d "$(g %cI)" --arg m "$(g %s)" \
    --arg r "$(git -C "$PREFIX/src" remote get-url origin)" \
    --arg v "$(head -1 "$PREFIX/app/VERSION" 2>/dev/null)" \
    '{commit: $c, short: $s, date: $d, subject: $m, remote: $r, branch: "main", version: $v}' >"$PREFIX/VERSION.json"
  # Entwickeln auf dem Pi (update.sh --lokal, an update with local changes): the main commit stays "commit", so the
  # update check and the way back compare main; the local head and count come next to it, and the version shows
  # "+lokal" (local commits are never upstream code)
  lb=${SPEECH_SPARK_LOKAL_BASIS:-}; ln=${SPEECH_SPARK_LOKAL_ANZAHL:-0}
  if [[ "$lb" =~ ^[0-9a-f]{40}$ ]] && [[ "$ln" =~ ^[0-9]{1,3}$ ]] && [ "$ln" -gt 0 ] && git -C "$PREFIX/src" cat-file -e "$lb^{commit}" 2>/dev/null; then
    b() { git -C "$PREFIX/src" log -1 --format="$1" "$lb"; }
    jq --arg c "$lb" --arg s "$(b %h)+lokal" --arg d "$(b %cI)" --arg m "$(b %s) + $ln lokale Änderung(en)" \
      --arg k "$(g %H)" --argjson n "$ln" \
      '.commit=$c | .short=$s | .date=$d | .subject=$m | .version=(.version + "+lokal") | .lokal=$n | .lokal_kopf=$k' \
      "$PREFIX/VERSION.json" >"$PREFIX/VERSION.json.new" && mv -f "$PREFIX/VERSION.json.new" "$PREFIX/VERSION.json"
  fi
else
  echo '{"commit": null, "subject": "installed without git"}' >"$PREFIX/VERSION.json"
fi
chmod 644 "$PREFIX/VERSION.json"

# status, connection details, update, logs: sudo speech-spark
cat >/usr/local/bin/speech-spark <<EOF
#!/bin/sh
exec /bin/bash $PREFIX/app/speech-spark.sh "\$@"
EOF
chmod 755 /usr/local/bin/speech-spark

# ---------------------------------------------------------------- password, sudoers
# a password given here replaces one changed in the panel (whose hash would win otherwise)
[ -n "$PASSWORD" ] && rm -f -- "$VAR/state/panel-password"
if [ ! -f "$ETC/panel.env" ] || [ -n "$PASSWORD" ]; then
  [ -n "$PASSWORD" ] || PASSWORD=$(head -c 18 /dev/urandom | base64 | tr -dc 'A-Za-z0-9' | head -c 16)
  printf 'PANEL_PASSWORD=%s\n' "$PASSWORD" | put_file "$ETC/panel.env" 600 "$SVC_USER:$SVC_USER"
fi
no_links "$ETC/panel.env"
chown -h "$SVC_USER:$SVC_USER" "$ETC/panel.env"; as_svc chmod 600 "$ETC/panel.env"
PASSWORD=$(sed -n 's/^PANEL_PASSWORD=//p' "$ETC/panel.env")
# changed in the panel since: only its hash is stored, the file above is outdated
[ -s "$VAR/state/panel-password" ] && PASSWORD="(changed in the panel; reset with sudo ./install.sh --password NEW)"

# The panel may start/stop/restart exactly these units and start the update, nothing else.
{
  printf '%s ALL=(root) NOPASSWD: ' "$SVC_USER"
  first=1
  for u in turn guacd; do
    for a in start stop restart; do
      [ $first = 1 ] || printf ', '
      printf '/usr/bin/systemctl %s speech-spark-%s' "$a" "$u"; first=0
    done
  done
  printf ', /usr/bin/systemctl start --no-block speech-spark-update, /usr/bin/systemctl stop speech-spark-update'
  printf ', /usr/bin/systemctl start --no-block speech-spark-gehaeuse'   # B7: the case, from the panel's checked wish
  printf ', /usr/bin/systemctl start --no-block speech-spark-systemupdate'   # System-Updates: the checked wish
  printf ', /usr/bin/systemctl enable --now speech-spark-schirm, /usr/bin/systemctl disable --now speech-spark-schirm, /usr/bin/systemctl start getty@tty1.service'   # B9
  printf ', /usr/bin/systemctl start --no-block speech-spark-github'   # Entwickeln auf dem Pi → An GitHub geben: the same
  printf ', /usr/bin/systemctl start --no-block speech-spark-auftrag'   # Entwickeln auf dem Pi → Code-Auftrag im Chat: the same
  # Entwickeln auf dem Pi → Terminal im Browser: root's fixed program without arguments ("" = none allowed); it checks
  # the switches itself and starts bash as spark-dev in a unit of its own (app/entwickeln.py terminal_befehl)
  if [ "$WITH_ENTWICKELN" = 1 ]; then printf ', /usr/local/bin/spark-dev-terminal ""'; fi
  printf '\n'
} >/etc/sudoers.d/speech-spark
chmod 440 /etc/sudoers.d/speech-spark
visudo -cf /etc/sudoers.d/speech-spark >/dev/null || die "sudoers file invalid"

# ---------------------------------------------------------------- systemd
say "systemd units"
# The model computer is gone (2026-12-17): its units (engines, speech services, doors, Wärter, console, switches and
# measurements), their programs and environments are removed once; settings and data in $VAR stay as they are.
OLD_UNITS="asr asr-engine tts tts-engine tts-design tts-klon bild musik llm llm-docker llmtor sehen helfer einbetten
  nachsortieren konsole watch wechsel messen-wunsch werkstatt werkstatt-fw koppeln koppelcode gpu-takt tlstor waerter
  teilen-fw clients-fw"
old_gone=0
for u in $OLD_UNITS; do
  if [ -e "/etc/systemd/system/speech-spark-$u.service" ] || [ -L "/etc/systemd/system/speech-spark-$u.service" ]; then
    systemctl disable --now "speech-spark-$u.service" >/dev/null 2>&1 || true
    rm -f -- "/etc/systemd/system/speech-spark-$u.service"
    old_gone=$((old_gone + 1))
  fi
done
[ "$old_gone" -gt 0 ] && echo "   $old_gone unit(s) of the model computer removed"
for t in speech_spark_teilen speech_spark_werkstatt; do nft delete table inet "$t" >/dev/null 2>&1 || true; done
rm -f -- "$(dirname "$ETC")/speech-spark-teilen.nft" "$(dirname "$ETC")/speech-spark-werkstatt.nft" /usr/local/bin/speech-spark-bench
for d in venv-engine venv-asr venv-tts venv-llm venv-kolibri sdcpp acestep werkstatt; do
  [ -L "$PREFIX/$d" ] && rm -f -- "$PREFIX/$d"
  [ -d "$PREFIX/$d" ] && rm -rf -- "$PREFIX/$d"
done
rm -f -- "$PREFIX/.models" "$PREFIX"/.restart-{asr,tts,bild,musik,llmtor,tlstor,waerter}
# the Werkstatt's sandbox user and its folder (only its copies; its results lay in $VAR/state)
if id -u spark-werkstatt >/dev/null 2>&1; then userdel spark-werkstatt 2>/dev/null || true; fi
[ -L /var/lib/spark-werkstatt ] && rm -f -- /var/lib/spark-werkstatt
[ -d /var/lib/spark-werkstatt ] && rm -rf -- /var/lib/spark-werkstatt
# the Wärter's key of the pairing with the model computer: removed by the service user in its own folder
as_svc rm -f -- "$VAR/state/waerter.key"

common_env="Environment=SPEECH_SPARK_CONFIG=$ETC/config.json
Environment=SPEECH_SPARK_VOICES=$VAR/voices
Environment=SPEECH_SPARK_STATE=$VAR/state
Environment=SPEECH_SPARK_USERS=$VAR/users
Environment=PYTHONUNBUFFERED=1"

# Grenzen pro Dienst (Dominik 2026-10-18 "3a"): the panel never takes the last core, so sshd, the case, the screen and
# the phone keep answering while it works hard (on a Raspberry Pi 5: 3 of 4 cores)
PANEL_CPU=$(( $(nproc) > 1 ? ($(nproc) - 1) * 100 : 100 ))%
cat >/etc/systemd/system/speech-spark-panel.service <<EOF
[Unit]
Description=Speech: web panel
After=network-online.target

[Service]
LogNamespace=speech-spark
User=$SVC_USER
Group=$SVC_USER
WorkingDirectory=$PREFIX/app/panel
$common_env
Environment=SPEECH_SPARK_PREFIX=$PREFIX
# the small models of the panel (embeddings of the document search, re-ranking) are downloaded here once
Environment=HF_HOME=$VAR/hf
EnvironmentFile=$ETC/panel.env
ExecStart=$PREFIX/venv-panel/bin/python $PREFIX/app/panel/panel.py
Restart=always
RestartSec=5
# Hänge-Wächter (panel/loopwacht.py, Dominik 2026-10-18 "1a"): the panel tells systemd every second that its loop
# still beats; a loop standing still for WatchdogSec (loopwacht.RESTART_S) gets the panel stopped and started again
WatchdogSec=90
NotifyAccess=main
WatchdogSignal=SIGKILL
# a runaway request restarts the panel instead of taking the computer's memory; above MemoryHigh it is slowed down
# and gives memory back first
MemoryHigh=3G
MemoryMax=4G
OOMScoreAdjust=900
# the voice assistant always first (Dominik 2026-10-18): the panel answers chats, speakers, Wyoming and the phone, so
# it gets the CPU and disk share of the speech services; only the last core stays for the system
CPUQuota=$PANEL_CPU
CPUWeight=1000
IOWeight=1000
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF

# The Vermittler for calls from outside (coturn): never enabled here, the panel starts and stops it with the switch
# "Anrufe von unterwegs" and writes its settings (state/turn.conf, 0600: the relay only reaches public addresses).
cat >/etc/systemd/system/speech-spark-turn.service <<EOF
[Unit]
Description=Speech: relay for calls (TURN)
After=network-online.target
ConditionPathExists=$VAR/state/turn.conf
ConditionPathExists=/usr/bin/turnserver

[Service]
LogNamespace=speech-spark
User=$SVC_USER
Group=$SVC_USER
ExecStart=/usr/bin/turnserver -c $VAR/state/turn.conf
Restart=on-failure
RestartSec=10
MemoryMax=512M
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ReadWritePaths=$VAR/state
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
# AF_NETLINK: coturn reads the own addresses (getifaddrs) and stops at once without it
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX AF_NETLINK
CapabilityBoundingSet=
LockPersonality=yes
EOF

# Fernzugang → Bildschirm (app/panel/fernbild.py, --fernbild): guacd built here from Apache's source by
# app/guacd-bauen.sh (Debian 12/13 and Raspberry Pi OS have no guacd package): the release and its SHA-256 pinned in
# fernbild.py, only VNC and RDP, built as nobody, installed to $PREFIX/guacd, rebuilt only when the pin changes. Wanted
# with --fernbild, when the admin switched on Fernzugang and its Bildschirm (an update then builds it by itself), and
# kept once it is there. A distribution's guacd.service is masked, so only our own unit below runs guacd, on
# 127.0.0.1:4822 and able to reach nothing but 127.0.0.1. A failed build never stops an update: its word goes to
# $VAR/state/guacd-bau.json and the panel says why there is no screen (fernbild.dienst).
WITH_FERNBILD=$FERNBILD_PICK; [ -x "$PREFIX/guacd/sbin/guacd" ] || [ -x /usr/sbin/guacd ] && WITH_FERNBILD=1
[ -f "$ETC/config.json" ] && [ "$(cfgq -r '(.chat.fernzugang == true) and (.chat.fernbild == true)' 2>/dev/null)" = true ] && WITH_FERNBILD=1
if [ "$WITH_FERNBILD" = 1 ]; then
  systemctl mask --now guacd.service >/dev/null 2>&1 || true
  say "Fernzugang → Bildschirm: guacd (built here once per release; a few minutes the first time)"
  GLOG=$(mktemp)   # the build's lines go to the update log as they come, the last one names the result
  bash "$INSTALL_FROM/app/guacd-bauen.sh" "$PREFIX/guacd" 2>&1 | tee "$GLOG" || true
  GUACD_WORT=$(sed -n 's/^guacd-bauen: ERGEBNIS \([a-z]*\)$/\1/p' "$GLOG" | tail -n 1); rm -f -- "$GLOG"
  case "$GUACD_WORT" in
    ok|vorhanden) GUACD_STAND='{"ok":true}' ;;
    *) warn "guacd not built (${GUACD_WORT:-bauen}): no screen in Fernzugang for now; the panel says why, the next update tries again"
       GUACD_STAND=$(jq -cn --arg g "${GUACD_WORT:-bauen}" --argjson t "$(date +%s)" '{ok:false,grund:$g,zeit:$t}') ;;
  esac
  no_links "$VAR/state/guacd-bau.json"
  printf '%s\n' "$GUACD_STAND" | as_svc tee -- "$VAR/state/guacd-bau.json" >/dev/null || true
fi
# guacd for Fernzugang → Bildschirm (fernbild.py): never enabled here, the panel starts it when a screen opens. Only
# 127.0.0.1:4822, and IPAddressDeny keeps it from reaching anything but 127.0.0.1 (the panel's one local port of
# each session); a user of its own (DynamicUser), nothing writable, no recording, no drive.
if [ "$WITH_FERNBILD" = 1 ] && [ -x "$PREFIX/guacd/sbin/guacd" ]; then
cat >/etc/systemd/system/speech-spark-guacd.service <<EOF
[Unit]
Description=Speech: guacd for the remote screen (127.0.0.1 only)
After=network-online.target
ConditionPathExists=$PREFIX/guacd/sbin/guacd

[Service]
LogNamespace=speech-spark
DynamicUser=yes
Environment=LD_LIBRARY_PATH=$PREFIX/guacd/lib
ExecStart=$PREFIX/guacd/sbin/guacd -f -b 127.0.0.1 -l 4822 -L info
Restart=on-failure
RestartSec=5
MemoryMax=1G
CPUQuota=200%
NoNewPrivileges=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectKernelLogs=yes
ProtectControlGroups=yes
ProtectClock=yes
ProtectHostname=yes
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
IPAddressDeny=any
IPAddressAllow=localhost
RestrictNamespaces=yes
RestrictRealtime=yes
RestrictSUIDSGID=yes
LockPersonality=yes
SystemCallArchitectures=native
CapabilityBoundingSet=
UMask=0077
EOF
fi

# Runs update.sh from the root-owned clone; started by the panel's update button.
cat >/etc/systemd/system/speech-spark-update.service <<EOF
[Unit]
Description=Speech: update from GitHub
After=network-online.target
Wants=network-online.target

[Service]
LogNamespace=speech-spark
Type=oneshot
ExecStart=$PREFIX/src/update.sh
TimeoutStartSec=2h
EOF

# Plan raspberry-split B7: sets up or removes the case of this computer (Funktionen → Gehäuse). It takes only the
# wish gehaeuse.py checked and writes the config.txt block itself from two numbers; nothing else can be passed in.
cat >/etc/systemd/system/speech-spark-gehaeuse.service <<UNIT
[Unit]
Description=Speech: set up the case of this computer

[Service]
LogNamespace=speech-spark
Type=oneshot
MemoryMax=256M
PrivateTmp=yes
Environment=SPEECH_SPARK_PREFIX=$PREFIX SPEECH_SPARK_ETC=$ETC SPEECH_SPARK_VAR=$VAR
ExecStart=/bin/bash $PREFIX/app/speech-spark.sh gehaeuse wunsch-intern
TimeoutStartSec=5min
UNIT
# System-Updates (app/sysupdate.py, Dominik 2026-11-04): the operating system of this computer. It takes only the wish
# sysupdate.py checks (pruefen, einspielen, neustart) and runs fixed apt commands from the system's own sources (no new
# source, never a removal, firmware and drivers held back); a restart only on that wish.
cat >/etc/systemd/system/speech-spark-systemupdate.service <<UNIT
[Unit]
Description=Speech: System-Updates (check, the fixed apt run, the restart the admin asked for)
After=network-online.target

[Service]
LogNamespace=speech-spark
Type=oneshot
MemoryMax=1G
PrivateTmp=yes
Environment=SPEECH_SPARK_PREFIX=$PREFIX SPEECH_SPARK_ETC=$ETC SPEECH_SPARK_VAR=$VAR
ExecStart=/bin/bash $PREFIX/app/speech-spark.sh systemupdate wunsch-intern
TimeoutStartSec=2h
UNIT
# Plan raspberry-split B9: the Steuerzentrale as text on the screen (steuerzentrale.py on tty1, no desktop, no sign-in).
# panel/schirm.py enables and starts it when the admin switches Funktionen → Steuerzentrale on (then it comes up at every
# boot) and disables it again, then it starts the login prompt on tty1 itself. No ExecStopPost for that: it ran on every
# restart too, and the login prompt's start (Conflicts=) cancelled the restart job, so an update with the screen on
# stopped with "Job for speech-spark-schirm.service canceled" (Pi 2026-10-16).
cat >/etc/systemd/system/speech-spark-schirm.service <<EOF
[Unit]
Description=Speech: Steuerzentrale on the screen (tty1)
After=speech-spark-panel.service getty@tty1.service systemd-user-sessions.service
Conflicts=getty@tty1.service

[Service]
LogNamespace=speech-spark
User=$SVC_USER
Group=$SVC_USER
WorkingDirectory=$PREFIX/app
$common_env
Environment=TERM=linux LANG=C.UTF-8
TTYPath=/dev/tty1
StandardInput=tty
StandardOutput=tty
StandardError=journal
TTYReset=yes
TTYVHangup=yes
TTYVTDisallocate=yes
ExecStart=$PREFIX/venv-panel/bin/python $PREFIX/app/steuerzentrale.py
Restart=always
RestartSec=5
MemoryMax=128M
NoNewPrivileges=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF
if [ -n "$GEHAEUSE_PICK" ]; then
  say "Case $GEHAEUSE_PICK: display, LEDs and fans (active after a restart)"
  bash "$PREFIX/app/speech-spark.sh" gehaeuse ein || warn "case: setup failed, see speech-spark gehaeuse status"
fi

# Notbetrieb mit Parakeet (plan raspberry-split B5c): the ASR front end with Parakeet on 127.0.0.1:31009
# (common.NOTASR_PORT); it loads the model at the first recording, only while the speech recognition endpoint is gone
# and chat.notbetrieb_asr is on (panel/notbetrieb.py), and gives the memory back after 10 minutes without one
cat >/etc/systemd/system/speech-spark-notasr.service <<EOF
[Unit]
Description=Speech: Parakeet for the emergency mode (the speech recognition endpoint is gone)
After=network-online.target

[Service]
LogNamespace=speech-spark
User=$SVC_USER
Group=$SVC_USER
WorkingDirectory=$PREFIX/app
$common_env
Environment=HF_HOME=$VAR/hf HF_HUB_OFFLINE=1 SPEECH_SPARK_NOTASR=1
ExecStart=$PREFIX/venv-panel/bin/python $PREFIX/app/asr_proxy.py
Restart=on-failure
RestartSec=10
MemoryMax=2G
# Parakeet on the CPU is speech recognition: like the panel first (Dominik 2026-10-18 "der Sprachassistent muss immer
# Vorrang haben"), only the last core stays for the system (sshd, the case, the screen)
OOMScoreAdjust=500
Nice=-5
CPUWeight=1000
IOWeight=1000
CPUQuota=$PANEL_CPU
NoNewPrivileges=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF
# Pi-Stimme: the Piper voice Thorsten on 127.0.0.1:31022 (common.NOTTTS_PORT,
# app/pistimme.py); it speaks only while the speech output endpoint is gone and chat.notbetrieb_tts is on
# (panel/notbetrieb.py spricht), loads at the first sentence, unloads after 10 minutes
cat >/etc/systemd/system/speech-spark-nottts.service <<EOF
[Unit]
Description=Speech: Piper voice for the emergency mode (the speech output endpoint is gone)
After=network-online.target

[Service]
LogNamespace=speech-spark
User=$SVC_USER
Group=$SVC_USER
WorkingDirectory=$PREFIX/app
$common_env
ExecStart=$PREFIX/venv-panel/bin/python $PREFIX/app/pistimme.py
Restart=on-failure
RestartSec=10
MemoryMax=1G
# speech output: like the panel first (Dominik 2026-10-18), the last core stays for the system
OOMScoreAdjust=500
Nice=-5
CPUWeight=1000
IOWeight=1000
CPUQuota=$PANEL_CPU
NoNewPrivileges=yes
PrivateTmp=yes

[Install]
WantedBy=multi-user.target
EOF
# Hardware-Watchdog (Dominik 2026-10-18 "5a"), only on a Raspberry Pi: systemd tells the Pi's watchdog every few
# seconds that it still runs; if the whole computer freezes, the watchdog restarts it after RuntimeWatchdogSec (15 s,
# the most the Pi's watchdog can wait). On other computers nothing changes.
WD_CONF=/etc/systemd/system.conf.d/speech-spark-watchdog.conf
if [ -c /dev/watchdog ] && tr -d '\0' </proc/device-tree/model 2>/dev/null | grep -q '^Raspberry Pi'; then
  mkdir -p /etc/systemd/system.conf.d
  WD_NEW="# written by speech-on-dgx-spark install.sh: restart the Raspberry Pi when the whole computer freezes
[Manager]
RuntimeWatchdogSec=15
RebootWatchdogSec=2min"
  if [ "$(cat "$WD_CONF" 2>/dev/null)" != "$WD_NEW" ]; then
    printf '%s\n' "$WD_NEW" >"$WD_CONF"
    if systemctl daemon-reexec; then say "Hardware watchdog on: the Pi restarts by itself when it freezes (15 s)"
    else warn "hardware watchdog: systemd did not take it, active after the next restart"; fi
  fi
elif [ -e "$WD_CONF" ]; then
  rm -f "$WD_CONF"
  systemctl daemon-reexec || true
fi

# ---------------------------------------------------------------- Entwickeln auf dem Pi: user, clone, settings, limits
# A person's account for the terminal (SSH): no password (an SSH key only), no sudo, not in the service user's group,
# its own home; its own clone of the installed version (from root's bundle: spark-dev never runs git in $PREFIX/src)
# with the branch "lokal"; OpenCode's settings and rules (app/entwickeln.py einrichten: the repository's own CLAUDE.md and
# guidelines, one source); its own key for the panel's language model API (/v1 on the panel's port); network only to
# that port on this computer (nftables); memory, CPU and disk below the panel's (its user slice); the quick test's
# environment, refreshed every night.
if [ "$WITH_ENTWICKELN" = 1 ]; then
  say "Entwickeln auf dem Pi: user spark-dev, its clone, OpenCode's settings"
  if ! id -u spark-dev >/dev/null 2>&1; then
    useradd --create-home --user-group --shell /bin/bash spark-dev || die "could not add the user spark-dev"
    passwd -l spark-dev >/dev/null 2>&1 || true
  fi
  DEV_HOME=$(getent passwd spark-dev | cut -d: -f6)
  [ "$DEV_HOME" = /home/spark-dev ] && [ ! -L "$DEV_HOME" ] || die "the home of spark-dev is not /home/spark-dev"
  for grp in sudo adm wheel root "$SVC_USER"; do
    id -nG spark-dev | tr ' ' '\n' | grep -qxF "$grp" && die "spark-dev must not be in the group $grp"
  done
  chmod 700 "$DEV_HOME"
  dev() { runuser -u spark-dev -- env -i PATH=/usr/bin:/bin LANG=C.UTF-8 HOME="$DEV_HOME" "$@"; }
  # never a safe.directory: spark-dev runs no git in $PREFIX/src (root's; newer git stops there with "dubious ownership")
  dev git config --global --fixed-value --unset-all safe.directory "$PREFIX/src" >/dev/null 2>&1 || true
  dev git config --global user.name >/dev/null || dev git config --global user.name "spark-dev"
  dev git config --global user.email >/dev/null || dev git config --global user.email "spark-dev@localhost"
  # its clone (~/speech-on-dgx-spark, branch lokal): root writes a bundle of the installed version, spark-dev fetches
  # from that file (app/entwickeln.py klon_anlegen). Again on every run: a half-made clone is filled, its work stays.
  SPEECH_SPARK_PREFIX=$PREFIX SPEECH_SPARK_STATE=$VAR/state /usr/bin/python3 -I "$PREFIX/app/entwickeln.py" klon || die "could not make the clone of spark-dev (run sudo ./install.sh --entwickeln again)"
  # its key for the panel's language model API (only the SHA-256 goes into the config) once, OpenCode's settings on
  # every run; the model computer's pinned certificate of earlier versions goes (removed by spark-dev itself)
  [ -s "$DEV_HOME/.config/spark/tor-key" ] || bash "$PREFIX/app/speech-spark.sh" entwickeln schluessel neu >/dev/null \
    || warn "no key for the language model API yet: sudo speech-spark entwickeln schluessel neu"
  dev rm -f -- "$DEV_HOME/.config/spark/tor.pem" 2>/dev/null || true
  bash "$PREFIX/app/speech-spark.sh" entwickeln einrichten >/dev/null || warn "OpenCode's settings not written: sudo speech-spark entwickeln einrichten"
  cat >/usr/local/bin/spark-opencode <<EOF
#!/bin/sh
# Entwickeln auf dem Pi: OpenCode in ~/speech-on-dgx-spark with the Spark's settings (app/entwickeln.py opencode)
[ "\$(id -un)" = spark-dev ] || { echo "only as spark-dev: ssh spark-dev@<this computer>" >&2; exit 1; }
exec /usr/bin/python3 -I $PREFIX/app/entwickeln.py opencode "\$@"
EOF
  chmod 755 /usr/local/bin/spark-opencode
  # `opencode` for spark-dev (Dominik 2026-11-04: typed it, „command not found“): the same program, no copy of its
  # checks; never over an opencode the computer had before (only a file with this marker is ours)
  OC_MARK="# Speech on DGX Spark: opencode = spark-opencode"
  if [ ! -e /usr/local/bin/opencode ] || grep -qxF "$OC_MARK" /usr/local/bin/opencode 2>/dev/null; then
    printf '#!/bin/sh\n%s\nexec /usr/local/bin/spark-opencode "$@"\n' "$OC_MARK" >/usr/local/bin/opencode
    chown root:root /usr/local/bin/opencode
    chmod 755 /usr/local/bin/opencode
  else
    warn "/usr/local/bin/opencode is not ours: left as it is (spark-dev starts OpenCode with spark-opencode)"
  fi
  # the browser terminal of Entwickeln (panel: entwickelnseite.py): root's, no arguments; the panel may start only this
  # (its sudoers line above)
  cat >/usr/local/bin/spark-dev-terminal <<EOF
#!/bin/sh
# Entwickeln auf dem Pi: bash as spark-dev for the panel's browser terminal (app/entwickeln.py terminal_befehl)
[ "\$#" = 0 ] || exit 2
exec /usr/bin/python3 -I $PREFIX/app/entwickeln.py terminal
EOF
  chown root:root /usr/local/bin/spark-dev-terminal
  chmod 755 /usr/local/bin/spark-dev-terminal
  # network: the panel's port on the loopback (its language model API /v1, with spark-dev's own key), DNS, and the free
  # ports of its own tests on the loopback; never another service of this computer or anything outside it
  DEV_API=$PANEL_PORT
  {
    echo "table inet speech_spark_entwickeln"
    echo "delete table inet speech_spark_entwickeln"
    echo "table inet speech_spark_entwickeln {"
    echo "  chain out {"
    echo "    type filter hook output priority 0; policy accept;"
    echo "    meta skuid \"spark-dev\" oifname \"lo\" tcp dport { $DEV_API, 53, 32768-65535 } accept"
    echo "    meta skuid \"spark-dev\" udp dport 53 accept"
    echo "    meta skuid \"spark-dev\" tcp dport 53 accept"
    echo "    meta skuid \"spark-dev\" reject"
    echo "  }"
    echo "}"
  } >"$(dirname "$ETC")/speech-spark-entwickeln.nft"
  chmod 644 "$(dirname "$ETC")/speech-spark-entwickeln.nft"
  cat >/etc/systemd/system/speech-spark-entwickeln-fw.service <<EOF
[Unit]
Description=Speech: firewall of spark-dev (only the panel's language model API)

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/usr/sbin/nft -f $(dirname "$ETC")/speech-spark-entwickeln.nft

[Install]
WantedBy=multi-user.target
EOF
  command -v nft >/dev/null || apt_wait install -y -q nftables || warn "nftables missing: the network of spark-dev is not limited"
  # spark-dev's sessions get less than the panel: speech always goes first (guideline part 12)
  DEV_UID=$(id -u spark-dev)
  install -d -m 755 "/etc/systemd/system/user-$DEV_UID.slice.d"
  cat >"/etc/systemd/system/user-$DEV_UID.slice.d/50-speech-spark.conf" <<EOF
[Slice]
MemoryHigh=30%
MemoryMax=40%
CPUQuota=200%
CPUWeight=20
IOWeight=20
TasksMax=1024
EOF
  # the quick test's run folders (root's, one folder per run for spark-dev) and its environment, refreshed at night
  install -d -m 755 -o root -g root /var/lib/speech-spark-lokaltest
  cat >/etc/systemd/system/speech-spark-lokaltest-umgebung.service <<EOF
[Unit]
Description=Speech: the quick test's environment for local changes (only when the lock file changed)
After=network-online.target

[Service]
LogNamespace=speech-spark
Type=oneshot
Nice=19
IOSchedulingClass=idle
MemoryMax=1G
PrivateTmp=yes
Environment=SPEECH_SPARK_PREFIX=$PREFIX SPEECH_SPARK_ETC=$ETC SPEECH_SPARK_VAR=$VAR
ExecStart=/bin/bash $PREFIX/app/speech-spark.sh lokal testumgebung --nacht
TimeoutStartSec=2h
EOF
  cat >/etc/systemd/system/speech-spark-lokaltest-umgebung.timer <<EOF
[Unit]
Description=Speech: refresh the quick test's environment every night

[Timer]
OnCalendar=*-*-* 02:40
RandomizedDelaySec=20min
Persistent=true

[Install]
WantedBy=timers.target
EOF
  # Weg A (An GitHub geben): root's oneshot pushes spark-dev's branch as opencode/<thema> with root's deploy key
  # (app/entwickeln.py an_github); the panel starts it after writing its wish, the timer tries a waiting wish again
  # every 15 minutes (offline). spark-dev's firewall above stays closed: it never talks to GitHub itself.
  cat >/etc/systemd/system/speech-spark-github.service <<EOF
[Unit]
Description=Speech: hand spark-dev's branch to GitHub (opencode/ only, never main)
After=network-online.target

[Service]
LogNamespace=speech-spark
Type=oneshot
Nice=10
MemoryMax=512M
PrivateTmp=yes
ProtectSystem=full
NoNewPrivileges=yes
Environment=SPEECH_SPARK_PREFIX=$PREFIX SPEECH_SPARK_ETC=$ETC SPEECH_SPARK_VAR=$VAR
ExecStart=/bin/bash $PREFIX/app/speech-spark.sh lokal an-github --wunsch
TimeoutStartSec=20min
EOF
  # Code-Auftrag im Chat (package 3b): root's oneshot takes the panel's checked wish and runs OpenCode once as
  # spark-dev in its own unit on a branch opencode/auftrag-<n> of spark-dev's clone (app/entwickeln.py auftrag_lauf)
  cat >/etc/systemd/system/speech-spark-auftrag.service <<EOF
[Unit]
Description=Speech: a Code-Auftrag from the chat, OpenCode as spark-dev on its own branch

[Service]
LogNamespace=speech-spark
Type=oneshot
Nice=10
MemoryMax=512M
PrivateTmp=yes
ProtectSystem=full
NoNewPrivileges=yes
Environment=SPEECH_SPARK_PREFIX=$PREFIX SPEECH_SPARK_ETC=$ETC SPEECH_SPARK_VAR=$VAR
ExecStart=/bin/bash $PREFIX/app/speech-spark.sh lokal auftrag
TimeoutStartSec=40min
EOF
  cat >/etc/systemd/system/speech-spark-github.timer <<EOF
[Unit]
Description=Speech: a branch waiting for the internet goes to GitHub as soon as it answers

[Timer]
OnCalendar=*:0/15
RandomizedDelaySec=60
Persistent=false

[Install]
WantedBy=timers.target
EOF
  command -v ssh >/dev/null || apt_wait install -y -q openssh-client || warn "ssh missing: An GitHub geben does not work"
  systemctl daemon-reload
  systemctl enable --now speech-spark-github.timer >/dev/null 2>&1 || true
  systemctl enable speech-spark-entwickeln-fw.service >/dev/null 2>&1 || true
  systemctl restart speech-spark-entwickeln-fw.service 2>/dev/null || warn "the firewall of spark-dev did not load"
  systemctl enable --now speech-spark-lokaltest-umgebung.timer >/dev/null 2>&1 || true
  bash "$PREFIX/app/speech-spark.sh" lokal testumgebung --nacht >/dev/null 2>&1 \
    || warn "the quick test's environment is not ready yet (sudo speech-spark lokal testumgebung)"
fi

# ---------------------------------------------------------------- clock (Zeitserver im Heimnetz, Ohne Internet)
# Without the internet the clock drifts (a Raspberry Pi without a battery even starts at its last saved time), and
# codes and reminders need the right time. watch.zeitserver (Einstellungen → Spark → Betrieb) names a time server in
# the home network, e.g. the FRITZ!Box: first in the list, the usual servers behind it. Only a private IPv4 address is
# written (the same check as offline.zeitserver in the panel); empty takes the file away again.
ZS=$(cfg '.watch.zeitserver // ""')
if [ -n "$ZS" ] && ! { [[ "$ZS" =~ ^[0-9]{1,3}(\.[0-9]{1,3}){3}$ ]] && python3 -I -c 'import ipaddress, sys
a = ipaddress.IPv4Address(sys.argv[1])
sys.exit(0 if a.is_private and not (a.is_loopback or a.is_link_local or a.is_unspecified or a.is_multicast) else 1)' "$ZS" 2>/dev/null; }; then
  warn "watch.zeitserver is no private IPv4 address, left out"; ZS=""
fi
ZS_TS=/etc/systemd/timesyncd.conf.d/speech-spark.conf
ZS_CH=/etc/chrony/sources.d/speech-spark.sources
if systemctl is-active --quiet chrony 2>/dev/null && [ -d /etc/chrony/sources.d ]; then
  if [ -n "$ZS" ]; then
    printf '# written by speech-on-dgx-spark install.sh (config: watch.zeitserver)\nserver %s iburst prefer\n' "$ZS" >"$ZS_CH.new"
    if ! cmp -s "$ZS_CH.new" "$ZS_CH"; then mv -f "$ZS_CH.new" "$ZS_CH"; chronyc reload sources >/dev/null 2>&1 || true
    else rm -f "$ZS_CH.new"; fi
  elif [ -e "$ZS_CH" ]; then rm -f "$ZS_CH"; chronyc reload sources >/dev/null 2>&1 || true; fi
elif systemctl list-unit-files systemd-timesyncd.service >/dev/null 2>&1; then
  if [ -n "$ZS" ]; then
    # NTP= replaces the list (FallbackNTP is then never asked), so the usual servers go behind the home one
    ZS_REST=$(timedatectl show-timesync -p FallbackNTPServers --value 2>/dev/null | tr -cd 'A-Za-z0-9.: -' | head -c 400 || true)
    mkdir -p "$(dirname "$ZS_TS")"
    printf '# written by speech-on-dgx-spark install.sh (config: watch.zeitserver)\n[Time]\nNTP=%s %s\n' "$ZS" "$ZS_REST" >"$ZS_TS.new"
    if ! cmp -s "$ZS_TS.new" "$ZS_TS"; then mv -f "$ZS_TS.new" "$ZS_TS"; systemctl restart systemd-timesyncd 2>/dev/null || true
    else rm -f "$ZS_TS.new"; fi
  elif [ -e "$ZS_TS" ]; then rm -f "$ZS_TS"; systemctl restart systemd-timesyncd 2>/dev/null || true; fi
fi

# ---------------------------------------------------------------- logs
# The units log into their own journal namespace with a size and age cap, so a chatty service can never fill the disk
# (and does not push other logs out of the system journal).
LOG_MB=$(cfg_int '.logs.max_mb // 500' 500); LOG_DAYS=$(cfg_int '.logs.keep_days // 14' 14)
cat >/etc/systemd/journald@speech-spark.conf <<EOF
# written by speech-on-dgx-spark install.sh (config: logs.max_mb, logs.keep_days)
[Journal]
Storage=persistent
SystemMaxUse=${LOG_MB}M
SystemMaxFileSize=$(( LOG_MB / 10 > 1 ? LOG_MB / 10 : 1 ))M
MaxRetentionSec=${LOG_DAYS}day
EOF
systemctl restart systemd-journald@speech-spark.service 2>/dev/null || true
systemctl daemon-reload

# ---------------------------------------------------------------- start
say "Starting services"
systemctl enable speech-spark-panel.service >/dev/null 2>&1
systemctl restart speech-spark-panel.service
systemctl daemon-reload

# Notbetrieb and Pi-Stimme: an update restarts one only when something it runs from changed (its files from
# app/restart-map, its unit, the settings, its Python packages). A service the map does not know, or a missing file,
# always restarts. tests/test_rauchtest.py checks the map against the imports.
svc_print() {  # $1 = service: everything it runs from, as one stream (only hashed, never shown)
  local files f
  files=$(sed -n "s/^$1: *//p" "$PREFIX/app/restart-map" 2>/dev/null | head -1)
  [ -n "$files" ] || { echo "unknown $(date +%s%N)"; return; }
  echo "restart-r1"
  { cat "/etc/systemd/system/speech-spark-$1.service"; cfg_json; } 2>/dev/null
  for f in $files; do
    case "$f" in *..*|/*|*[!A-Za-z0-9_./-]*) echo "bad $(date +%s%N)"; continue ;; esac
    printf '== %s\n' "$f"; cat -- "$PREFIX/app/$f" 2>/dev/null || echo "missing $(date +%s%N)"
  done
  cat -- "$PREFIX/venv-panel/.locked" 2>/dev/null || true
}
restart_front() {  # $1 = service (notasr, nottts or schirm)
  local fp mark="$PREFIX/.restart-$1"
  fp=$(svc_print "$1" | sha256sum | cut -c1-64)
  systemctl enable "speech-spark-$1.service" >/dev/null 2>&1
  if [ "$FROM_UPDATE" = 0 ] || [ ! -f "$mark" ] || [ -L "$mark" ] || [ "$(cat "$mark")" != "$fp" ] \
     || ! systemctl is-active -q "speech-spark-$1.service"; then
    systemctl restart "speech-spark-$1.service"
    echo "   $1 restarted"
  else
    echo "   $1 unchanged, keeps running"
  fi
  rm -f -- "$mark"; printf '%s\n' "$fp" >"$mark"
}
restart_front notasr
restart_front nottts
# B9: the Steuerzentrale runs only while the admin switch is on (panel/schirm.py); an update restarts it then. Only a
# screen: when it does not come back, the update goes on (the Dienst-Wächter reports it), it never stops the update.
if systemctl is-active -q speech-spark-schirm.service 2>/dev/null; then
  restart_front schirm || warn "Steuerzentrale did not restart (sudo speech-spark logs schirm); the update goes on"
fi

IP=$(hostname -I 2>/dev/null | awk '{print $1}')
# An update runs from the panel and its output lands in the journal, which the panel shows: no password there (it is
# in $ETC/panel.env).
if [ "$FROM_UPDATE" = 1 ]; then
  PASSWORD="(unchanged; sudo cat $ETC/panel.env)"
fi
cat <<EOF

------------------------------------------------------------------
 Panel:     http://$IP:$PANEL_PORT   (opens with the assistant; settings need the password: $PASSWORD)
 Voice chat: https://$IP:$HTTPS_PORT  (panel page "Assistent"; accept the self-signed certificate once)
 Models:    panel: Einstellungen -> Endpunkte (OpenAI-compatible addresses for language, hearing, speaking, …)
 Config:    $ETC/config.json     Logs: sudo speech-spark logs
 Update:    panel: Übersicht -> System und Update, or: sudo speech-spark update
------------------------------------------------------------------
EOF
