# Setup on a new Mac — runbook

The whole system (tracker, swing book, daily Kite save, priority list, local model) on a fresh macOS install. Written
from the working setup on 2026-11-29; the last full install check was 2026-11-04 on an M4 Pro with 48 GB. Architecture:
[ARCHITECTURE.md](ARCHITECTURE.md). What each page shows: [README.md](README.md). Jobs: [../BACKGROUND_JOBS.md](../BACKGROUND_JOBS.md).

**Automated:** `bash scripts/setup_new_mac.sh` does §2–§9 and §8 below end to end (Homebrew, Miniconda, packages, ollama, model, LaunchAgents) and
stops at the steps only you can do (keys, data copy, Kite login). The data (database, reads, tradebooks, swing book) comes from the GitHub branch `data-snapshot`: `scripts/make_data_snapshot.sh` on the old
Mac publishes it, `scripts/restore_data_snapshot.sh` on the new one unpacks it (no Mac-to-Mac copy). `scripts/migrate_data_from_old_mac.sh`
(rsync over SSH) is an optional alternative to §7.
This runbook is the manual version of the same steps. The scripts use `$HOME/miniconda3/...`, so the path trap in §2 and §10 only bites if the
environment is somewhere else (then set `TRACKER_PYTHON`).

Commands run from the repo root (`~/Documents/learning/equity-assistant` on the current Mac; any path works, see §10).

## 1. Before you start

| Need | Why | Check |
|---|---|---|
| Apple silicon, **48 GB unified memory or more** | qwen3.8:27b runs on the GPU at about 28 GB while loaded | `sysctl -n hw.memsize` (bytes; 51539607552 = 48 GB) |
| About 60 GB free disk | models 18 GB (+29 GB for the optional q8_0), repo, data about 11 GB | `df -h ~` |
| Xcode Command Line Tools | git, compilers | `xcode-select -p` |
| Homebrew | tesseract, ollama | `brew --version` |
| miniconda (or any Python 3.11) | the one interpreter every script and LaunchAgent uses (§2) | `conda --version` |
| Password manager | the API keys and Kite keys (§3) | — |
| External drive or Mac-to-Mac transfer | the database and data folders (§7) | — |
| Chrome | only for BSE-only stocks via Screener (§6) | — |

What moves and how:

| Thing | Moves by | Notes |
|---|---|---|
| Code, docs, config templates | `git clone` | Everything tracked. Nothing personal is needed to build. |
| `.env` (keys) | password manager | Never copy it through cloud sync, email or git. |
| Kite access tokens | log in again each day | They expire daily. Not worth copying. |
| `data/tracker/tracker.db` and data folders | external drive | §7 says what each part keeps. Backups and lab folders can stay behind. |
| `~/.ollama/models` (weights) | `ollama pull`, or copy the folder | §5 |
| LaunchAgents | **reinstalled**, never copied | The plists hold absolute paths. |
| Python environment | **recreated** (§2) | The conda env is the only one needed (yt-dlp included). The old repo `.venv/` (Python 3.9) is a leftover — do not copy or recreate it. |

## 2. Python 3.11 — the one interpreter

```bash
conda create -n equity-assistant python=3.11 -y
conda activate equity-assistant
cd ~/Documents/learning/equity-assistant
pip install -r requirements.lock.txt yt-dlp   # exact versions of the working environment (2026-11-29) + yt-dlp
python -c "import sys; print(sys.version)"   # must say 3.11.x
```

`requirements.txt` has the minimum versions only; use the lock file for a reproducible install.

**Path trap.** The scripts and LaunchAgents use `/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/python`
(`scripts/run_tracker.sh`, `tracker_tick.sh`, `kite_daily_schedule.sh`, `evening_schedule.sh`, and about 20 `run_*.sh`).
Either create the environment at that exact path (same macOS user, default miniconda location), or change that one line
in each script before installing the agents. `TRACKER_PYTHON` does not help the tracker's LaunchAgent: it runs
`tracker_tick.sh` with no shell environment, so the variable is never set there. The swing and Kite agents bake the
interpreter into their plist at install time, so `SWING_PYTHON=/path/to/python bash scripts/swing_schedule.sh install`
works for them.

Other interpreters on this Mac to avoid: `python3` on the PATH (3.13 in the base install) and any repo
`.venv/bin/python` (the old one was 3.9, from Command Line Tools). Everything — tracker, swing plan
(`scripts/swing_schedule.sh` defaults to the conda env), yt-dlp (`pip install yt-dlp` into the conda env,
`tracker/videonotes.py` resolves it dynamically) — runs on the 3.11 conda environment.

## 3. Secrets (never committed, never synced)

```bash
cp .env.example .env
chmod 600 .env
```

Open `.env` and fill the values from the password manager. The names are in `.env.example`:

- `AZURE_OPENAI_API_KEY_ITAM` — gpt-4.1, the filing reader and valuation memos (`llm.client`, default `client_gpt41_itam`).
- `AZURE_OPENAI_API_KEY_GPT52` — gpt-5.2, grades the local-model reads (`llm_eval.judge_client`, also used by the
  priority list). Needed for the priority list and evals; the tracker's filing reads do not use it.
- `KITE_API_KEY_<ACCOUNT>` and `KITE_API_SECRET_<ACCOUNT>` for each account in `tracker.yaml` → `accounts`
  (ZV3899, WN5759, CQN676). Unsuffixed `KITE_API_KEY` / `KITE_API_SECRET` are the single-account fallback.
- `KITE_ACCESS_TOKEN_<ACCOUNT>` — leave empty. The Kite login writes it: `python -m integrations.kite_connect --login`
  (once per account per day). The kite-daily agent opens the login page when a token has expired.

Without an LLM key the tracker still polls prices, filings and signals; it just does not read the filings. A stray
`CLAE_KEY` line in an older `.env` is not read by any code and can be deleted.

## 4. OCR — tesseract (scanned results PDFs)

```bash
brew install tesseract
tesseract --version                 # 5.x
tesseract --list-langs              # must list "eng"
```

`layout.py` looks for tesseract on the PATH, in `/opt/homebrew/bin` and in `/usr/local/bin`. The LaunchAgents' PATH
has no Homebrew, so it relies on those fixed locations. Without tesseract, scanned pages keep their embedded text.

## 5. Local models — ollama

```bash
brew install ollama
brew services start ollama          # serves http://127.0.0.1:11434 and starts at login
ollama pull qwen3.8:27b             # 18 GB, ID 47951e4a6661
ollama list
```

| Tag | Size | Used for | Needed on the new Mac? |
|---|---|---|---|
| `qwen3.8:27b` | 18 GB | `tracker.yaml` → `llm.local_model`: company profiles, policy matching, movers' reasons, and the local second read of filings (thinking mode, decided 2026-11-27) | **Yes** |
| `qwen3.8:27b-q8_0` | 29 GB | the q8_0 arm of `tracker/backtest.py`; the 2026-11-27 back-test rejected q8_0 for the tracker | Optional for the tracker (only the back-test, `scripts/backtest_night.sh`); `setup_new_mac.sh` pulls it anyway for other work |
| `gemma4:26b-a4b` | 16 GB | second model of the 5–13 Nov comparison (`llm_eval.models`) | Optional (comparison finished); pulled anyway |
| `qwen2.5:7b-instruct` | 4.7 GB | not referenced in the code | Optional (unused here); pulled anyway for other work |

`setup_new_mac.sh` pulls all four (`PULL_MODELS=core` pulls only qwen3.8:27b) and also downloads the Hugging Face faster-whisper models
(tiny, base, small, large-v3-turbo) used for other work; nothing in this repo calls them.

Shortcut: copy the model folder from the old Mac instead of downloading again (same ollama version or newer):
`~/.ollama/models/` (its `blobs/` holds the weights, `manifests/` the names). Then confirm with `ollama list` that the
`qwen3.8:27b` ID is `47951e4a6661`.

The tracker asks for a 32K context and turns thinking on or off per task; it does not use ollama's JSON mode (this
model answers 501 to it). Smaller Mac: `gemma4:26b-a4b` (16 GB) is the fallback, set in `tracker.yaml`. Its
quality differs, so re-check the local reads before trusting them.

## 6. Chrome debug profile (BSE-only stocks via Screener)

```bash
bash scripts/launch_chrome_debug.sh
```

It starts a separate Chrome profile with remote debugging. Sign in to Screener once in that window. Your own Chrome is
not touched. Skip this section if every tracked stock is listed on NSE.

## 7. The database and the data — what happens

### 7.1 What the database is

- One SQLite file: `data/tracker/tracker.db` (128 MB today). It holds stocks and holdings, prices and technicals, feed
  items, events, documents with their extracted facts, order books, results and XBRL financials, notes, company views,
  valuations, P/E types, scenario history, alerts, the LLM spend ledger, job runs and a small `kv` table.
- It is in **WAL mode**: while the tracker runs there are also `tracker.db-wal` and `tracker.db-shm` beside it. Copy the
  database with `.backup` (below), never by copying the three files while it is open.
- **Created automatically.** `tracker/db.py` runs `CREATE TABLE IF NOT EXISTS` and then the column and table migrations
  on the first connection. Nothing needs to be run by hand. A database copied from the old Mac is upgraded the same way
  on its first run; the migrations run again each time, and re-running them is harmless.
- Exchange data can be fetched again. Your own decisions and the paid reads cannot, so those are what to carry over.
- `kv.live_since` marks when live tracking started. On a fresh database the first `signals` run sets it to the latest
  trading day, so history is not turned into alerts.
- The database stores almost no absolute paths, so it works in a new folder.
- There is no `backup` or `restore` command yet. §7.4 is the manual procedure.

### 7.2 What survives a move, and what does not

| Item | Where | Rebuilt by | Cost of rebuilding |
|---|---|---|---|
| Stocks, universe, master data | `tracker.db` | `python -m tracker init` (NSE and BSE masters, Kite holdings, watchlist, notes) | Network only |
| Prices (about 400 sessions) and DMA technicals | `tracker.db` | `python -m tracker prices` and `signals` | Network, a few minutes |
| Exchange raw files and filing caches | `data/tracker/raw`, `text`, `filings` (1.7 GB) | Downloaded again by the tick; deduplicated by hash | Bandwidth and time |
| Filing PDFs in company folders | `data/companies/*/filings`, `transcripts` | Downloaded again from NSE and BSE | Bandwidth; old transcripts may have gone |
| **Paid LLM reads** (filing summaries, figures, results reviews, document facts, company views, valuations) | `tracker.db`, `data/tracker/llm` cache | Read again with gpt-4.1 under `daily_budget_inr` (₹10,000 a day) | **Money**, and days of budget |
| Local-model reads, profiles, movers' reasons | `tracker.db`, `data/tracker/llm` | Local model again (free, but slow: 4–8 minutes per filing) | Time |
| Notes | `notes/` (in git) and `company_notes` | `python -m tracker notes` re-indexes the files; manual notes in the table need the database | Low, if `notes/` has them |
| Scenario history (daily bear / base / bull) | `scenario_history` | Not rebuildable | History lost |
| Exits, alert history, job runs, spend ledger (`llm_calls`) | `tracker.db` | Not rebuildable | History lost; the day's spend restarts at zero |
| Kite holdings for past days | `portfolio/<account>/holdings/` | Not for past days; today's comes from the login | History lost |
| Swing book (positions, plans) | `data/swing/live/book.json`, `plans/` | Not rebuildable; an empty folder starts a new book | Book state |
| Swing caches (NSE bhavcopy 45 MB, corporate actions, `panel.pkl` 116 MB) | `data/swing/` | Re-downloaded by the swing job | Bandwidth, minutes |
| `.env` secrets | `.env` | Password manager | — |
| Model weights | `~/.ollama` | `ollama pull` | 18 GB download |

### 7.3 Three ways to start

**A. Fresh.** Nothing copied. Run `init`, `prices`, `signals`. Prices, technicals and holdings come back; history,
notes, valuations, scenario history and paid reads do not. Costs the full LLM budget again for each old filing as the
backfill reaches it. Choose this only if the old data is not worth keeping.

**B. Database only (minimum).** Copy `tracker.db` from the old Mac. Keeps the reads, notes, exits, scenario history and
spend ledger. Caches and PDFs fill in by themselves.

**C. Database and data folders (recommended).** B, plus `data/tracker/{raw,text,filings,llm,evals,priority}`,
`data/companies/` and `data/swing/live/`. About 11 GB. Leave out `data/tracker/backups/` (643 MB of older database
copies), `data/tracker/lab/` and `data/swing/panel.pkl` (rebuilt).

### 7.4 Copy procedure

On the old Mac (drive mounted at `/Volumes/DRIVE`):

```bash
cd ~/Documents/learning/equity-assistant
bash scripts/tracker_schedule.sh uninstall      # pause the tick so the copy is quiet; stop `tracker serve` too (Ctrl-C)
mkdir -p /Volumes/DRIVE/equity-assistant-backup/data
sqlite3 data/tracker/tracker.db ".backup '/Volumes/DRIVE/equity-assistant-backup/tracker.db'"
sqlite3 /Volumes/DRIVE/equity-assistant-backup/tracker.db "PRAGMA integrity_check;"    # expect: ok
rsync -a --exclude 'tracker.db*' --exclude 'backups/' --exclude 'lab/' data/tracker/ /Volumes/DRIVE/equity-assistant-backup/data/tracker/
rsync -a data/companies/ /Volumes/DRIVE/equity-assistant-backup/data/companies/
rsync -a data/swing/live/ /Volumes/DRIVE/equity-assistant-backup/data/swing/live/
```

`.env` is not on the drive. Take it from the password manager on the new Mac.

On the new Mac, after §2 and §3 and before §8:

```bash
cd ~/Documents/learning/equity-assistant
mkdir -p data/tracker data/companies data/swing
cp /Volumes/DRIVE/equity-assistant-backup/tracker.db data/tracker/tracker.db
rsync -a /Volumes/DRIVE/equity-assistant-backup/data/tracker/ data/tracker/
rsync -a /Volumes/DRIVE/equity-assistant-backup/data/companies/ data/companies/
rsync -a /Volumes/DRIVE/equity-assistant-backup/data/swing/live/ data/swing/live/
sqlite3 data/tracker/tracker.db "PRAGMA integrity_check;"   # expect: ok
```

For option B (database only), run only the `cp` and `PRAGMA` lines above.

On the old Mac, when the copy is done, put the tick back: `bash scripts/tracker_schedule.sh install`.

## 8. First run and the LaunchAgents

```bash
conda activate equity-assistant
cd ~/Documents/learning/equity-assistant
python -m tracker init                 # on a copied database it refreshes the masters and universe
python -m tracker prices               # bhavcopy back-fill (about 400 sessions); skip if the copied prices are current
python -m tracker signals
bash scripts/run_tracker.sh            # dashboard at http://127.0.0.1:7788 (optional: the agent ticks without it)
```

Install the agents. Each writes a plist with the interpreter path at install time.

```bash
bash scripts/tracker_schedule.sh install            # the tick, every 60 s; each pass runs only what is due
bash scripts/kite_daily_schedule.sh install         # holdings save, weekdays 16:00–21:00
bash scripts/swing_schedule.sh install              # evening swing plan, weekdays 18:40–21:40 (set SWING_PYTHON first, see §2)
bash scripts/evening_schedule.sh install            # installs three jobs; remove two of them (next)
launchctl bootout gui/$(id -u)/com.equity-assistant.llm-eval 2>/dev/null; rm -f ~/Library/LaunchAgents/com.equity-assistant.llm-eval.plist
launchctl bootout gui/$(id -u)/com.equity-assistant.llm-eval-final 2>/dev/null; rm -f ~/Library/LaunchAgents/com.equity-assistant.llm-eval-final.plist
```

`llm-eval` and `llm-eval-final` were the 5–13 November comparison. The comparison is over, so they only add load.
`priority` (21:00 daily) stays. It is installed by `evening_schedule.sh`, so keep it.

Do not run `scripts/backtest_night.sh` unless you want the back-test. It waits for 23:00 and pulls the 29 GB q8_0 model.

On the first tick macOS may ask whether `python` may read the Documents folder. Until that is allowed the tick hangs,
and the Status page says so. Allow it. Alert notifications need permission too (System Settings → Notifications).

## 9. Checks

```bash
python -m tracker status                          # pollers, feed cadence, today's LLM spend, job log
curl -s http://127.0.0.1:11434/api/tags | grep -o '"name":"qwen3.8:27b"'
launchctl list | grep equity-assistant            # four lines: tracker, kite-daily, swing, priority
tail -n 20 data/tracker/logs/tick.log
```

Working means: the Status page shows the pollers running; the tick log has no traceback; once qwen is loaded the job
log shows `policy`, `profiles` and `movers`; the swing job log (`data/swing/logs/evening.log`) reports a run at its
slot. Sanity-check the numbers: a stock's last close on the dashboard should match the NSE bhavcopy for the last day.

## 10. Known traps

- **Interpreter paths.** About 20 scripts and some plists hard-code `/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/python`.
  A different username or a different environment path breaks them silently. Fix it by changing one line in each script,
  or by making the new Mac match that path (§2).
- **Repo location.** The `cron_setup.sh` (old cron jobs) has the project path hard-coded. Do not install the old cron
  jobs on the new Mac unless you need them; the LaunchAgents replace them.
- **The tick runs the code in the working copy.** Every tick imports `tracker/` from the checkout, so an edit takes effect
  on the next tick. Test risky changes in a separate worktree with a database copy, not in the live checkout.
- **Sleep.** A slot missed while the Mac sleeps runs on wake (the agents' own comments say so). The evening jobs still
  need the Mac awake in their windows, so set the power schedule to allow that.
- **Model memory.** qwen3.8:27b uses about 28 GB while loaded. Close heavy apps while the evening reads run
  (BACKGROUND_JOBS §2 explains the memory use).
- **Kite tokens expire daily**, so the first login of each day is part of the routine, not a one-off.
- **Database copies are not backups.** Keep at least one copy of `tracker.db` on a drive other than the Mac, updated
  before each big change, as `data/tracker/backups/` does here.
