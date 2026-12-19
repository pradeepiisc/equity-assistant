#!/usr/bin/env bash
# Install / remove the evening agent (tracker/agent/evening.py), every day:
#   com.equity-assistant.evening-agent   21:00, 21:10 … 23:30   python -m tracker.agent.evening run
# Each run does only what is still due (videos from your channels, investors in the news, the market tool, the
# observation cards, both briefs) and stops for the night once everything is done. On days without a session only
# the videos, investors and market run. A run missed while the Mac sleeps runs on wake.
#
#   bash scripts/evening_agent_schedule.sh install|uninstall|status|logs
#
# It replaces the 21:00 / 09:00 "paste a YouTube link" pop-ups (scripts/video_notes_schedule.sh): the channels are
# picked up on their own, and any other link goes in the Brief page's box. `install` removes the pop-ups;
# `bash scripts/video_notes_schedule.sh install` brings them back. Log: data/tracker/logs/agent.log
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOMAIN="gui/$(id -u)"
PY="${TRACKER_PYTHON:-$HOME/miniconda3/envs/equity-assistant/bin/python}"
LABEL="com.equity-assistant.evening-agent"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"

case "${1:-status}" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data/tracker/logs"
    slots=""
    for h in 21 22 23; do
      for m in 0 10 20 30 40 50; do
        if [ "$h" -eq 23 ] && [ "$m" -gt 30 ]; then continue; fi
        slots="$slots<dict><key>Hour</key><integer>$h</integer><key>Minute</key><integer>$m</integer></dict>"
      done
    done
    cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>-c</string><string>cd "$ROOT" &amp;&amp; PYTHONWARNINGS=ignore "$PY" -m tracker.agent.evening run &gt;&gt; data/tracker/logs/agent.log 2&gt;&amp;1</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>AbandonProcessGroup</key><true/>
  <key>StartCalendarInterval</key>
  <array>$slots</array>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$ROOT/data/tracker/logs/agent.err</string>
</dict>
</plist>
EOF
    plutil -lint "$PLIST" >/dev/null
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    launchctl bootstrap "$DOMAIN" "$PLIST"
    echo "Installed $LABEL: every day 21:00–23:30, every 10 minutes until done"
    bash "$ROOT/scripts/video_notes_schedule.sh" uninstall 2>/dev/null | sed 's/^/  (pop-up) /' || true
    ;;
  uninstall)
    launchctl bootout "$DOMAIN/$LABEL" 2>/dev/null || true
    rm -f "$PLIST"
    echo "Removed $LABEL"
    ;;
  status)
    if launchctl print "$DOMAIN/$LABEL" >/dev/null 2>&1; then
      launchctl print "$DOMAIN/$LABEL" | grep -E "state =|last exit code|runs =" || true
    else echo "$LABEL: not installed"; fi
    "$PY" -m tracker.agent.evening status 2>/dev/null | head -20 || true
    ;;
  logs) tail -n 40 "$ROOT/data/tracker/logs/agent.log" 2>/dev/null || echo "(none yet)" ;;
  *) echo "usage: $0 install|uninstall|status|logs" >&2; exit 2 ;;
esac
