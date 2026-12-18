#!/usr/bin/env bash
# Install / remove the macOS LaunchAgent for the intraday paper test's reader (tracker/intraday_reader.py).
#
#   bash scripts/intraday_schedule.sh install     # weekdays 09:10; runs until 15:36 (5-minute readings, 1-minute with a trade open)
#   bash scripts/intraday_schedule.sh uninstall
#   bash scripts/intraday_schedule.sh status
#   bash scripts/intraday_schedule.sh logs
#
# A start missed while the Mac sleeps runs on wake; a crash is restarted by launchd (KeepAlive on failure).
# The reader exits at once on a weekend, an NSE holiday, or after the close (it then writes any unfinished day).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LABEL="com.equity-assistant.intraday"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
DOMAIN="gui/$(id -u)"
PY="${TRACKER_PYTHON:-/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/python}"
LOG="data/tracker/logs/intraday_reader.log"

case "${1:-status}" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data/tracker/logs"
    SLOTS=""
    for wd in 1 2 3 4 5; do
      SLOTS="$SLOTS<dict><key>Weekday</key><integer>$wd</integer><key>Hour</key><integer>9</integer><key>Minute</key><integer>10</integer></dict>"
    done
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>-c</string><string>cd "$ROOT" &amp;&amp; PYTHONUNBUFFERED=1 PYTHONWARNINGS=ignore "$PY" -m tracker.intraday_reader &gt;&gt; $LOG 2&gt;&amp;1</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <array>$SLOTS</array>
  <key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>
  <key>ThrottleInterval</key><integer>60</integer>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$ROOT/data/tracker/logs/intraday_reader.err</string>
</dict>
</plist>
EOF
    plutil -lint "$PLIST" >/dev/null
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl bootstrap "$DOMAIN" "$PLIST"
    echo "Installed $LABEL — weekdays from 09:10 to 15:36. Log: $LOG"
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
  *)
    echo "usage: $0 install|uninstall|status|logs" >&2
    exit 2
    ;;
esac
