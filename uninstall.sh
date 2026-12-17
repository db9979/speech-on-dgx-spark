#!/usr/bin/env bash
# Speech: uninstall.
#
#   sudo ./uninstall.sh           # remove services, code, venvs, sudoers rule
#                                 # keeps config, data, downloaded models and voices
#   sudo ./uninstall.sh --purge   # also delete config, data, models, voices and the 'speech' user
#   sudo ./uninstall.sh --yes     # no confirmation prompt
set -euo pipefail

PURGE=0; YES=0
for a in "$@"; do
  case "$a" in
    --purge) PURGE=1 ;;
    --yes|-y) YES=1 ;;
    -h|--help) sed -n '2,7p' "$0"; exit 0 ;;
    *) echo "unknown option: $a" >&2; exit 2 ;;
  esac
done
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }

if [ "$YES" = 0 ]; then
  if [ "$PURGE" = 1 ]; then
    echo "This removes the services AND /etc/speech-spark, /var/lib/speech-spark (data, models, voices) and the user 'speech'."
  else
    echo "This removes the services, /opt/speech-spark and the sudoers rule. Config, data, models and voices are kept."
  fi
  read -r -p "Continue? [y/N] " ans
  case "$ans" in y|Y|j|J|yes|ja) ;; *) echo "Aborted."; exit 1 ;; esac
fi

# the assistant's units, and those of the model computer an install of an earlier version may still have
for s in panel notasr nottts schirm turn guacd update gehaeuse systemupdate github auftrag entwickeln-fw lokaltest-umgebung \
         asr asr-engine tts tts-engine tts-design tts-klon bild musik llm llm-docker llmtor sehen helfer einbetten nachsortieren \
         konsole watch wechsel messen-wunsch werkstatt werkstatt-fw koppeln koppelcode gpu-takt tlstor waerter teilen-fw clients-fw; do
  systemctl disable --now "speech-spark-$s.service" 2>/dev/null || true
  rm -f "/etc/systemd/system/speech-spark-$s.service"
done
for t in github lokaltest-umgebung; do
  systemctl disable --now "speech-spark-$t.timer" 2>/dev/null || true
  rm -f "/etc/systemd/system/speech-spark-$t.timer"
done
systemctl unmask guacd.service 2>/dev/null || true   # --fernbild masked the distribution's own
systemctl daemon-reload
# B9: the Steuerzentrale had tty1; the login prompt comes back there
systemctl start getty@tty1.service 2>/dev/null || true
# the firewalls (their rules lie in root's /etc): spark-dev's, and those of earlier versions with a model computer
for t in speech_spark_entwickeln speech_spark_teilen speech_spark_werkstatt; do nft delete table inet "$t" 2>/dev/null || true; done
rm -f /etc/speech-spark-entwickeln.nft /etc/speech-spark-teilen.nft /etc/speech-spark-werkstatt.nft
systemctl reset-failed 'speech-spark-*' 2>/dev/null || true
rm -f /etc/sudoers.d/speech-spark /usr/local/bin/speech-spark-bench /usr/local/bin/speech-spark /etc/systemd/journald@speech-spark.conf
# Entwickeln auf dem Pi: its programs; `opencode` only when it is ours (install.sh never wrote over a foreign one)
rm -f /usr/local/bin/spark-dev-terminal /usr/local/bin/spark-opencode
if grep -qxF "# Speech on DGX Spark: opencode = spark-opencode" /usr/local/bin/opencode 2>/dev/null; then rm -f /usr/local/bin/opencode; fi
if [ -e /etc/systemd/system.conf.d/speech-spark-watchdog.conf ]; then   # the Pi's hardware watchdog (install.sh "5a")
  rm -f /etc/systemd/system.conf.d/speech-spark-watchdog.conf
  systemctl daemon-reexec || true
fi
systemctl stop systemd-journald@speech-spark.service systemd-journald@speech-spark.socket 2>/dev/null || true
# plan raspberry-split B7: the case's block in the Raspberry Pi's config.txt goes (active after a restart)
[ -x /opt/speech-spark/app/speech-spark.sh ] && bash /opt/speech-spark/app/speech-spark.sh gehaeuse aus >/dev/null 2>&1 || true
rm -rf /opt/speech-spark   # code, Python envs and the update clone
# the sandbox of an earlier version (its copies and its user)
rm -rf /var/lib/spark-werkstatt
userdel spark-werkstatt 2>/dev/null || true

if [ "$PURGE" = 1 ]; then
  rm -rf /etc/speech-spark /var/lib/speech-spark /var/log/journal/*.speech-spark
  userdel speech 2>/dev/null || true
  echo "Removed everything, including downloaded models and voices."
else
  du -sh /var/lib/speech-spark 2>/dev/null | awk '{print "Kept /etc/speech-spark and /var/lib/speech-spark ("$1"). Remove them with: sudo ./uninstall.sh --purge"}'
fi
