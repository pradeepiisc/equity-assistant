#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────────────────────────
# NEW Mac: restore the data snapshot that scripts/make_data_snapshot.sh published on the GitHub branch
# `data-snapshot` (database, paid LLM reads, evals, intraday readings, tradebooks, swing book ...).
# Plain `git clone` of a public repo: no login, no Mac-to-Mac copy. Needs zstd (brew install zstd).
#
#   bash scripts/restore_data_snapshot.sh            # refuses to overwrite an existing database
#   FORCE=1 bash scripts/restore_data_snapshot.sh    # overwrite
#
# Not in the snapshot (by design): .env and cookies.txt (secrets), data/tracker/filings and backups, filing PDFs
# (all over 500 MB or re-downloadable: the tick fetches them again), Kite tokens (log in again).
# ──────────────────────────────────────────────────────────────────────────────────────────────────
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
URL="$(git remote get-url origin 2>/dev/null || echo https://github.com/pradeepiisc/equity-assistant.git)"
URL="${URL/git@github.com:/https://github.com/}"          # public repo: use https so no SSH key is needed
command -v zstd >/dev/null || { echo "install zstd first: brew install zstd"; exit 1; }
if [ -f data/tracker/tracker.db ] && [ "$(stat -f%z data/tracker/tracker.db)" -gt 1000000 ] && [ -z "${FORCE:-}" ]; then
  echo "data/tracker/tracker.db already exists; nothing restored (FORCE=1 to overwrite)."; exit 0
fi
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT
echo "==> Downloading branch data-snapshot (about 360 MB)"
git clone --depth 1 --branch data-snapshot "$URL" "$TMP/snap"
( cd "$TMP/snap/snapshot" && shasum -a 256 -c SHA256SUMS >/dev/null ) && echo "    checksums ok"
mkdir -p data/tracker data/swing
for name in db tracker swing; do
  ls "$TMP"/snap/snapshot/$name.tar.zst.part* >/dev/null 2>&1 || continue
  echo "==> Unpacking $name"
  cat "$TMP"/snap/snapshot/$name.tar.zst.part* | zstd -d -q | tar -x -C "$ROOT"
done
[ "$(sqlite3 data/tracker/tracker.db 'PRAGMA integrity_check;')" = ok ] && echo "==> tracker.db integrity ok"
echo "Restored. Reminder: the snapshot branch is public; delete it once all is well: git push origin --delete data-snapshot"
