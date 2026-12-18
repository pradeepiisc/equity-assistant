#!/usr/bin/env bash
# ──────────────────────────────────────────────────────────────────────────────────────────────────
# OLD Mac: publish the local-only data (database, paid LLM reads, tradebooks, swing book ...) to GitHub as a
# compressed snapshot on its own orphan branch `data-snapshot`, so the new Mac can get it with a plain `git clone`
# (no Mac-to-Mac copy, no external drive). Restore on the new Mac: scripts/restore_data_snapshot.sh
#
#   bash scripts/make_data_snapshot.sh            # build, secret-scan, push (force-pushes the one snapshot commit)
#   DRY_RUN=1 bash scripts/make_data_snapshot.sh  # build and scan only, no push
#
# Rules it follows
#   * any data folder over 500 MB is skipped (data/tracker/filings 2 GB, data/tracker/backups 2 GB, filing PDFs)
#   * GitHub rejects files over 100 MB, so the archives are cut into 90 MB parts
#   * databases are copied with `sqlite3 .backup` (consistent even while the tick is running)
#   * NO secrets: .env, cookies.txt, Kite tokens are never included, and every staged file is scanned for the VALUES
#     of everything in .env (abort if one is found). Nothing is pushed unless the scan is clean.
#   * the snapshot lives on its own branch, so `main` / `tracker-phase3-agentic` stay light. Delete the branch
#     (git push origin --delete data-snapshot) once the new Mac works.
# WARNING: the repo is PUBLIC. The snapshot contains your tradebooks, notes, the database. Delete the branch after use.
# ──────────────────────────────────────────────────────────────────────────────────────────────────
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
BRANCH=data-snapshot; PART=90m; MAX_MB=500
STAGE="${TMPDIR:-/tmp}/equity-snapshot-stage"; REPO="${TMPDIR:-/tmp}/equity-snapshot-repo"
REMOTE_URL="$(git remote get-url origin)"
command -v zstd >/dev/null || { echo "install zstd first: brew install zstd"; exit 1; }
rm -rf "$STAGE" "$REPO"; mkdir -p "$STAGE/tree/data/tracker" "$STAGE/tree/data/swing" "$REPO"

echo "==> Consistent database copies"
for db in tracker dev_history; do
  sqlite3 "data/tracker/$db.db" ".backup '$STAGE/tree/data/tracker/$db.db'"
  [ "$(sqlite3 "$STAGE/tree/data/tracker/$db.db" 'PRAGMA integrity_check;')" = ok ] || { echo "integrity check failed: $db"; exit 1; }
done

echo "==> Folders (skipping any over ${MAX_MB} MB, and logs / lab / backups / filings)"
for d in llm evals priority reviews alloc intraday tradebook text raw; do
  [ -d "data/tracker/$d" ] || continue
  mb=$(du -sm "data/tracker/$d" | cut -f1)
  if [ "$mb" -gt "$MAX_MB" ]; then echo "    skip data/tracker/$d (${mb} MB)"; continue; fi
  cp -cR "data/tracker/$d" "$STAGE/tree/data/tracker/$d" && echo "    data/tracker/$d (${mb} MB)"
done
[ -d data/swing/live ] && cp -cR data/swing/live "$STAGE/tree/data/swing/live" && echo "    data/swing/live"

echo "==> Secret scan: no value from .env may appear in any staged file"
python3 - "$STAGE/tree" <<'EOF'
import os, sys
vals = {}
for l in open('.env'):
    l = l.strip()
    if not l or l.startswith('#') or '=' not in l: continue
    k, v = l.split('=', 1); v = v.split('#')[0].strip().strip('"\'')
    # config names such as LLM_CLIENT=client_gpt41_itam are not secrets
    if len(v) >= 8 and not k.startswith(('LLM_', 'KITE_REQUEST')): vals[k.strip()] = v.encode()
bad = []
for dp, _, fs in os.walk(sys.argv[1]):
    for f in fs:
        p = os.path.join(dp, f); tail = b''
        with open(p, 'rb') as fh:
            while (b := fh.read(1 << 24)):
                blob = tail + b
                bad += [(p, k) for k, v in vals.items() if v in blob]
                tail = blob[-256:]
        if f in ('cookies.txt', '.env'): bad.append((p, 'forbidden file name'))
if bad:
    print("SECRET FOUND, aborting:", sorted(set(bad))[:10]); sys.exit(1)
print(f"    clean ({len(vals)} secret values checked)")
EOF

echo "==> Compressing (zstd) and cutting into $PART parts"
mkdir -p "$REPO/snapshot"
for grp in db:"data/tracker/tracker.db data/tracker/dev_history.db" tracker:"data/tracker/llm data/tracker/evals data/tracker/priority data/tracker/reviews data/tracker/alloc data/tracker/intraday data/tracker/tradebook data/tracker/text data/tracker/raw" swing:"data/swing/live"; do
  name="${grp%%:*}"; paths=""
  for p in ${grp#*:}; do [ -e "$STAGE/tree/$p" ] && paths="$paths $p"; done
  [ -n "$paths" ] || continue
  tar -cf - -C "$STAGE/tree" $paths | zstd -T0 -15 -q | split -b "$PART" -d -a 3 - "$REPO/snapshot/$name.tar.zst.part"
  echo "    $name: $(du -ch "$REPO"/snapshot/$name.tar.zst.part* | tail -1 | cut -f1) in $(ls "$REPO"/snapshot/$name.tar.zst.part* | wc -l | tr -d ' ') part(s)"
done
cat > "$REPO/README.md" <<EOF
Data snapshot of equity-assistant, made $(date '+%Y-%m-%d %H:%M'). Restore: scripts/restore_data_snapshot.sh on the main branch.
Parts: cat snapshot/<name>.tar.zst.part* | zstd -d | tar -x   (run from the repo root of the new Mac).
Delete this branch when the new Mac works: git push origin --delete $BRANCH
EOF
( cd "$REPO/snapshot" && shasum -a 256 *.part* > SHA256SUMS )
du -sh "$REPO"
[ -z "${DRY_RUN:-}" ] || { echo "DRY_RUN: built in $REPO, not pushed."; exit 0; }

echo "==> Pushing branch $BRANCH"
cd "$REPO"; git init -q -b "$BRANCH"; git remote add origin "$REMOTE_URL"
git add -A
git -c user.name="$(git -C "$ROOT" config user.name)" -c user.email="$(git -C "$ROOT" config user.email)" commit -q -m "data snapshot $(date '+%Y-%m-%d %H:%M')"
git push -f origin "$BRANCH"
rm -rf "$STAGE"
echo "Done. New Mac: bash scripts/restore_data_snapshot.sh   (setup_new_mac.sh calls it for you)"
