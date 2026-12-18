#!/usr/bin/env bash
# Install / remove the "paste a YouTube link" pop-ups (weekdays Mon–Fri):
#   com.equity-assistant.video-notes-evening   21:00  python -m tracker video-notes ask --slot evening
#   com.equity-assistant.video-notes-morning   09:00  python -m tracker video-notes ask --slot morning
#                                              (asks only if yesterday evening's pop-up was not answered)
#
#   bash scripts/video_notes_schedule.sh install|uninstall|status|logs
#
# Drafts go to notes/_inbox/ and reach the tracker only after: python -m tracker video-notes approve ID
# A slot missed while the Mac sleeps runs on wake. Log: data/tracker/logs/video_notes.log
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DOMAIN="gui/$(id -u)"
PY="${TRACKER_PYTHON:-/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/python}"
JOBS="com.equity-assistant.video-notes-evening:evening:21:00
com.equity-assistant.video-notes-morning:morning:09:00"

case "${1:-status}" in
  install)
    mkdir -p "$HOME/Library/LaunchAgents" "$ROOT/data/tracker/logs"
    while IFS=: read -r label slot hh mm; do
      plist="$HOME/Library/LaunchAgents/$label.plist"
      slots=""
      for wd in 1 2 3 4 5; do slots="$slots<dict><key>Weekday</key><integer>$wd</integer><key>Hour</key><integer>$((10#$hh))</integer><key>Minute</key><integer>$((10#$mm))</integer></dict>"; done
      cat > "$plist" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key>
  <array><string>/bin/bash</string><string>-c</string><string>cd "$ROOT" &amp;&amp; "$PY" -m tracker video-notes ask --slot $slot &gt;&gt; data/tracker/logs/video_notes.log 2&gt;&amp;1</string></array>
  <key>WorkingDirectory</key><string>$ROOT</string>
  <key>StartCalendarInterval</key>
  <array>$slots</array>
  <key>ProcessType</key><string>Interactive</string>
  <key>StandardOutPath</key><string>/dev/null</string>
  <key>StandardErrorPath</key><string>$ROOT/data/tracker/logs/video_notes.err</string>
</dict>
</plist>
EOF
      plutil -lint "$plist" >/dev/null
      launchctl bootout "$DOMAIN/$label" 2>/dev/null || true
      launchctl bootstrap "$DOMAIN" "$plist"
      echo "Installed $label: Mon–Fri $hh:$mm"
    done <<<"$JOBS"
    ;;
  uninstall)
    while IFS=: read -r label _; do
      launchctl bootout "$DOMAIN/$label" 2>/dev/null || true
      rm -f "$HOME/Library/LaunchAgents/$label.plist"
      echo "Removed $label"
    done <<<"$JOBS"
    ;;
  status)
    while IFS=: read -r label _; do
      echo "$label:"
      if launchctl print "$DOMAIN/$label" >/dev/null 2>&1; then
        launchctl print "$DOMAIN/$label" | grep -E "state =|last exit code|runs =" || true
      else echo "  not installed"; fi
    done <<<"$JOBS"
    ;;
  logs) tail -n 40 "$ROOT/data/tracker/logs/video_notes.log" 2>/dev/null || echo "(none yet)" ;;
  *) echo "usage: $0 install|uninstall|status|logs" >&2; exit 2 ;;
esac
