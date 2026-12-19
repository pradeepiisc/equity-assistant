Data snapshot of equity-assistant, made 2026-12-19 12:29. Restore: scripts/restore_data_snapshot.sh on the main branch.
Parts: cat snapshot/<name>.tar.zst.part* | zstd -d | tar -x   (run from the repo root of the new Mac).
Delete this branch when the new Mac works: git push origin --delete data-snapshot
