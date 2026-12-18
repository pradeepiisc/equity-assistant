#!/usr/bin/env bash
# Install / remove the macOS LaunchAgent for the evening swing plan (swing/live.py).
#
#   bash scripts/swing_schedule.sh install     # weekdays 18:40, then every 30 min until 21:40
#   bash scripts/swing_schedule.sh uninstall
#   bash scripts/swing_schedule.sh status
#   bash scripts/swing_schedule.sh logs
#   bash scripts/swing_schedule.sh run         # one run now, same as a slot
#
# Each slot fetches the day's NSE bhavcopy once it is out, replays the ₹ book and, when there is something new,
# writes the next session's orders to portfolio/swing/plan.md with a notification. Later slots that evening find
# nothing new and exit at once. A slot missed while the Mac sleeps runs once on wake (before 9:15 is still useful).
#
# Catch-up: the agent also runs at login (RunAtLoad) and every CATCHUP_MIN minutes (StartInterval — launchd fires
# missed intervals when the Mac wakes). That is safe any time of day: `swing.live evening` compares the latest
# data day + book against its last-run stamp and exits at once when the plan is already current, so a run only
# does work when a session's prices were missed (laptop closed / no internet) and are now fetchable.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LABEL="com.equity-assistant.swing"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"
PY="${SWING_PYTHON:-$ROOT/.venv/bin/python}"     # the interpreter the back-test was verified with (pandas 2.3)
LOG="data/swing/logs/evening.log"
CATCHUP_MIN="${SWING_CATCHUP_MIN:-20}"           # catch-up cadence outside the evening slots

case "${1:-status}" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data/swing/logs"
    SLOTS=""
    for wd in 1 2 3 4 5; do
      for hm in 18:40 19:10 19:40 20:10 20:40 21:10 21:40; do
        SLOTS="$SLOTS<dict><key>Weekday</key><integer>$wd</integer><key>Hour</key><integer>${hm%%:*}</integer><key>Minute</key><integer>$((10#${hm##*:}))</integer></dict>"
      done
    done
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>-c</string><string>cd "$ROOT" &amp;&amp; echo "── \$(date '+%Y-%m-%d %H:%M:%S') ──" &gt;&gt; $LOG &amp;&amp; PYTHONWARNINGS=ignore "$PY" -m swing.live evening &gt;&gt; $LOG 2&gt;&amp;1</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <array>$SLOTS</array>
  <key>StartInterval</key><integer>$((CATCHUP_MIN * 60))</integer>
  <key>RunAtLoad</key><true/>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$ROOT/data/swing/logs/evening.err</string>
</dict>
</plist>
EOF
    plutil -lint "$PLIST" >/dev/null
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl bootstrap "$DOMAIN" "$PLIST"
    echo "Installed $LABEL — weekdays 18:40–21:40 every 30 min, plus a catch-up at login and every $CATCHUP_MIN min. Log: $LOG"
    ;;
  uninstall)
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "Removed $LABEL"
    ;;
  status)
    if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
      launchctl print "$DOMAIN/$LABEL" | grep -E "state =|last exit code|runs =" || true
    else
      echo "Not installed"
    fi
    ;;
  logs)
    tail -n 60 "$ROOT/$LOG"
    ;;
  run)
    cd "$ROOT" && PYTHONWARNINGS=ignore "$PY" -m swing.live evening
    ;;
  *)
    echo "usage: $0 install|uninstall|status|logs|run" >&2
    exit 2
    ;;
esac
