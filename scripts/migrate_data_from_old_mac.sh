#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────────────────────────
# Run on the NEW Mac: pull the things that are not in git from the OLD Mac over SSH (rsync).
#
#   bash scripts/migrate_data_from_old_mac.sh <user>@<old-mac-host-or-ip> [--dry-run] [--no-pdfs] [--with-env] [--old-dir PATH]
#
# Before you start (MANUAL, on the OLD Mac)
#   * System Settings > General > Sharing > Remote Login = ON (so SSH works). Turn it OFF again afterwards.
#   * Both Macs on the same network (or use the old Mac's Tailscale/VPN address).
#   * Pause the old Mac's tick so the copy is quiet:  bash scripts/tracker_schedule.sh uninstall
#     (put it back afterwards: bash scripts/tracker_schedule.sh install). Stop `tracker serve` too.
#   * No Wi-Fi at hand? Use an external drive instead: tracker/SETUP.md §7.4 has the same steps with a drive.
#
# What is copied (everything here is git-ignored or too big for git)
#   data/tracker/tracker.db     via `sqlite3 .backup` on the old Mac (a consistent copy; never copy a live WAL database)
#   data/tracker/*              raw, text, filings, llm cache, evals, priority, reviews, intraday, tradebook (Zerodha tradebooks:
#                               a portfolio-history rebuild needs them), logs excluded; backups/ and lab/ left behind
#   data/companies/**.pdf       filing / transcript PDFs (8.5 GB; --no-pdfs skips; they are re-downloadable from NSE/BSE)
#   data/swing/                 swing book (live/), caches
#   data/ff-notes/raw + cookies.txt   FF raw transcripts and the YouTube cookies file (SENSITIVE: stays git-ignored)
#   portfolio/*/charts          DMA chart PNGs (git-ignored)
#   .env  (only with --with-env) your keys. Prefer your password manager; this goes over SSH only, mode 600.
# Not copied: .venv, miniconda (recreated by setup_new_mac.sh), LaunchAgents (reinstalled), Kite access tokens (expire daily).
# Existing newer files on this Mac are never overwritten (rsync --update), so the script can be re-run to resume.
# ──────────────────────────────────────────────────────────────────────────────────────────────────
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REMOTE="${1:-}"; [ -n "$REMOTE" ] && [ "${REMOTE#-}" = "$REMOTE" ] || { sed -n 3,5p "$0"; exit 2; }
shift
DRY=""; PDFS=1; WITH_ENV=0; OLD_DIR="Documents/learning/equity-assistant"    # relative to the old Mac's $HOME
while [ $# -gt 0 ]; do case "$1" in
  --dry-run) DRY="--dry-run";; --no-pdfs) PDFS=0;; --with-env) WITH_ENV=1;;
  --old-dir) OLD_DIR="$2"; shift;; *) echo "unknown option $1"; exit 2;; esac; shift; done

SSH="ssh -o ConnectTimeout=10"
# macOS ships openrsync (rsync 2.6.9 compatible): keep to the basic options.
R() { rsync -a --update $DRY -e "$SSH" "$@"; }
cd "$ROOT"; mkdir -p data/tracker data/companies data/swing data/ff-notes
echo "==> Testing SSH to $REMOTE (accept the host key; enter the OLD Mac's password if asked)"
$SSH "$REMOTE" "test -d \"\$HOME/$OLD_DIR/data/tracker\" && echo remote repo found" || { echo "Cannot reach $REMOTE or $OLD_DIR is wrong (use --old-dir)"; exit 1; }
REMOTE_ROOT="$($SSH "$REMOTE" 'echo $HOME')/$OLD_DIR"

echo "==> Consistent copy of the database (sqlite3 .backup on the old Mac)"
if [ -z "$DRY" ]; then
  $SSH "$REMOTE" "cd '$REMOTE_ROOT' && rm -f /tmp/tracker_migrate.db && sqlite3 data/tracker/tracker.db \".backup '/tmp/tracker_migrate.db'\" && sqlite3 /tmp/tracker_migrate.db 'PRAGMA integrity_check;'"
  rsync -a -e "$SSH" "$REMOTE:/tmp/tracker_migrate.db" data/tracker/tracker.db
  $SSH "$REMOTE" "rm -f /tmp/tracker_migrate.db"
  sqlite3 data/tracker/tracker.db 'PRAGMA integrity_check;'     # expect: ok
else echo "    (dry run: skipping the database)"; fi

echo "==> data/tracker (without the database, backups, lab, logs)"
R --exclude 'tracker.db*' --exclude 'backups/' --exclude 'lab/' --exclude 'logs/' --exclude '*.lock' "$REMOTE:$REMOTE_ROOT/data/tracker/" data/tracker/
echo "==> data/swing"
R --exclude 'logs/' "$REMOTE:$REMOTE_ROOT/data/swing/" data/swing/
echo "==> FF notes raw transcripts and cookies"
R "$REMOTE:$REMOTE_ROOT/data/ff-notes/raw/" data/ff-notes/raw/ || true
R "$REMOTE:$REMOTE_ROOT/data/ff-notes/cookies.txt" data/ff-notes/cookies.txt 2>/dev/null || echo "    (no cookies.txt on the old Mac)"
[ -f data/ff-notes/cookies.txt ] && chmod 600 data/ff-notes/cookies.txt
echo "==> DMA charts"
for acct in $($SSH "$REMOTE" "ls '$REMOTE_ROOT/portfolio'"); do
  mkdir -p "portfolio/$acct/charts"
  R "$REMOTE:$REMOTE_ROOT/portfolio/$acct/charts/" "portfolio/$acct/charts/" 2>/dev/null || true
done
if [ "$PDFS" = 1 ]; then
  echo "==> Filing PDFs under data/companies (8.5 GB; the text/json/md are already in git)"
  R --include '*/' --include '*.pdf' --exclude '*' "$REMOTE:$REMOTE_ROOT/data/companies/" data/companies/
fi
if [ "$WITH_ENV" = 1 ]; then
  echo "==> .env (keys) over SSH"
  [ -z "$DRY" ] && { rsync -a -e "$SSH" "$REMOTE:$REMOTE_ROOT/.env" .env && chmod 600 .env; }
fi
echo
echo "Done${DRY:+ (dry run)}. Next: re-run  bash scripts/setup_new_mac.sh  (it will see the database and continue with init + the background jobs)."
echo "Old Mac: turn Remote Login off again, and re-install its tick if you paused it (bash scripts/tracker_schedule.sh install)."
