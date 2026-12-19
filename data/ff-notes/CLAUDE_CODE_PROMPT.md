# Task: Bulk-extract and translate Financially Free (members-only) YouTube transcripts

## How to run this (phases — I will invoke ONE phase at a time)

Each phase is a separate run with its own model/thinking setting. I'll trigger a
phase by saying its trigger phrase (e.g. "ff-notes phase 1"). When I trigger a
phase, do ONLY that phase, then stop and report. Every phase reads its state
from the manifest, so phases are independently resumable and can be re-run.

| Phase | Trigger phrase | What it does | Model / thinking |
|---|---|---|---|
| 0 — Setup (once) | "ff-notes phase 0" | Validate pipeline on ONE video end-to-end, show me the note for approval. Use extended thinking here. | Sonnet, **think hard** |
| 1 — Download | "ff-notes phase 1" | Download subtitles for all NEW urls (loop/poll for appended urls). Pure mechanics. | Sonnet, thinking **off** |
| 2 — Translate | "ff-notes phase 2" | Translate all downloaded-but-untranslated transcripts into notes. Batch 3–5 per exchange. | Sonnet, thinking **off** |
| 3 — Status | "ff-notes status" | Report: counts per status, failures with reasons, cursor position, what's pending. | Haiku is fine |

Priority rule: my membership can lapse at any moment, so if I say just
"ff-notes run" (no phase), default to Phase 1 first — subtitles on disk are what
survive a lapse; translation can always catch up later.

## Goal
30–60 YouTube URLs from the "Financially Free™" channel (members-only), one per
line in `data/ff-notes/video_urls.txt`. For each video:
1. Download the transcript (Hindi auto-generated captions).
2. Translate it to English.
3. Save one note per video in `data/ff-notes/`, named after the main companies
   discussed in that video (e.g. `kitex-honasa-sswl.md`).

## Incremental URL intake (applies to every phase)
- The URL list lives at `data/ff-notes/video_urls.txt`, one URL per line. I will
  paste new URLs at the END of the file whenever I have them — do NOT wait for
  me to say "done" or give me the full list upfront.
- Track your position with a cursor in the manifest
  (`data/ff-notes/_manifest.json` → `last_processed_line` / `last_processed_url`).
  On every pass, read only lines AFTER your cursor; skip duplicates by video id.
  Never reprocess a URL already in the manifest.
- Phase 1 keeps polling the file for appended URLs until I tell you to stop.
  Phases 0/2/3 are single-pass (no polling) unless I say otherwise.
- If there's nothing new, say so briefly rather than ending silently.

## Proven context from a prior working session (trust this, it saves you time)
- yt-dlp is installed in the conda env `equity-assistant`. Use
  `yt-dlp` (env active), `/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/yt-dlp`,
  or `python -m yt_dlp` with that env's python.
- Members-only access works via a cookies file: `--cookies <path>/cookies.txt`
  (Netscape format) at `data/ff-notes/cookies.txt` — if it's missing, STOP and
  ask me for it. NEVER print, log, or commit cookie contents; `cookies.txt` is
  already in `.gitignore`.
- IMPORTANT: video/audio stream downloads fail with `HTTP Error 403: Forbidden`
  (YouTube's SABR experiment). This is EXPECTED and harmless — we only need
  subtitles. Do not treat these errors as failures. Success = subtitle file
  exists on disk with non-trivial size.
- Captions are Hindi auto-generated (ASR), no manual English track. Working recipe:
  `yt-dlp --cookies cookies.txt --skip-download --write-auto-subs \
   --sub-langs "hi-orig,hi.*" --sub-format json3 -o "data/ff-notes/raw/%(id)s.%(ext)s" <url>`
  The `hi-orig` track is the original ASR; `hi` may be an auto-translated
  variant — prefer `hi-orig`.
- json3 format: transcript text is in `events[].segs[].utf8`, timing in
  `events[].tStartMs`. Working examples already exist in this repo:
  - example final note: `data/ff-notes/kitex-honasa-sswl.md`
    (TL;DR per company + timestamped ~60s translated paragraphs — follow this format)
  - example manifest/index: `data/ff-notes/_manifest.json`, `data/ff-notes/index.md`
- LESSON (from a failed prior run — do not repeat): a naive batch run marked 12
  videos `no-captions` and wrote garbage metadata. Rules:
  1. NEVER parse `--print` output by splitting on `|` — video titles contain
     pipes. Use `--print "%(id)s\t%(title)s\t%(channel)s\t%(duration)s"` and
     split on TAB, or use `--write-info-json` / the Python API instead.
  2. `no-captions` is a VERIFIED status, not a failure default. Before marking
     it, confirm with `yt-dlp --list-subs <url>` that no caption tracks exist,
     and retry the download once. Many fresh uploads have no auto-captions yet
     (YouTube generates them hours/days later) — mark those `pending-captions`
     with a timestamp, NOT `no-captions`, and re-check them on later passes.
  3. Only advance the manifest cursor for a URL after its status is decided
     (`downloaded` / `pending-captions` / `no-captions`), never on error.

## Phase details

### Phase 0 — Setup & validation (once, with thinking)
- Create `video_urls.txt` if missing. Verify cookies.txt exists (don't read it).
- Pick the first unprocessed URL, run the full pipeline on it (download → parse →
  identify companies → translate → write note → update manifest/index), and show
  me the resulting note for approval before any bulk run.
- While you're at it, decide and tell me briefly: translation engine (you inline
  vs. this repo's `llm/client.py`), note slug rules for multi-company videos,
  and the no-captions fallback plan (different yt-dlp clients, Whisper — note
  the 403/SABR issue may block audio too; investigate before promising it).

### Phase 1 — Download subtitles (mechanical, no thinking)
- For every new URL after the cursor: fetch metadata (title, channel, duration),
  download `hi-orig` json3 into `data/ff-notes/raw/`, mark status in manifest.
- Parallelize (4–8 concurrent), resumable — skip videos whose sub file exists.
- On each pass, also re-check `pending-captions` entries (fresh uploads often
  get auto-captions hours later); promote to `downloaded` when they appear.
- Keep polling for appended URLs until I stop you. End with a summary:
  X downloaded, Y pending-captions, Z no-captions (verified), W failed-with-reason,
  new cursor position.

### Phase 2 — Translate & write notes (no thinking, batch 3–5 per exchange)
- For each manifest entry with status `downloaded` (not yet `done`): parse json3,
  identify companies discussed (title + content), translate to English, write
  `data/ff-notes/<slug>.md` following the example note's format (TL;DR per
  company, per-minute timestamped sections, translation-notes footer for garbled
  ASR numbers), update manifest status → `done` and append to `index.md`.
- Clean up obvious ASR garbles in numbers (e.g. "506 ka PE" = 50–60x) but flag
  them in the footer. Don't invent figures you can't recover from context.
- End with a summary and updated cursor.

### Phase 3 — Status (cheap)
- Read the manifest and report: counts by status, failures with reasons, cursor
  position, list of pending downloads/translations. No other action.

## Decisions I'm leaving to you (pick the best approach and tell me why briefly)
- Translation engine (Phase 0 decision): you translating inline vs. this repo's
  existing LLM client (`llm/client.py`) vs. anything else — whichever is fastest
  and most reliable for 30–60 videos.
- Exact note file naming/slug rules when a video covers many companies.
- How to handle videos where captions are missing entirely. If truly
  unavailable, list it in the manifest as `no-captions` and move on.
- Deduplication: if I accidentally give you the same video twice, skip it.
