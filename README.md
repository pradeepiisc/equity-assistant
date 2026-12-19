# Equity Assistant

A personal research system for one investor's Indian equity book (NSE/BSE listed, mostly small and mid caps). It
reads exchange feeds and filings, keeps prices and technicals, reads results with an LLM and checks every figure
against the statement table, and puts alerts on a local dashboard. Everything runs on the investor's Mac. Market
data comes from NSE/BSE, Screener.in and Zerodha Kite; the LLM work uses Azure OpenAI (gpt-4.1, gpt-5.2) and a
free local model (Qwen 3.8 under ollama).

Last reviewed: 2026-11-29.

---

## What is in the repo

| Part | Where | State | Docs |
|---|---|---|---|
| **Stock tracker** (main, runs every few minutes) | `tracker/`, `tracker.yaml` | live | [tracker/README.md](tracker/README.md) · [ARCHITECTURE.md](tracker/ARCHITECTURE.md) · [SETUP.md](tracker/SETUP.md) |
| **Swing book** (₹ swing plan, evening job) | `swing/`, `data/swing/`, `scripts/swing_schedule.sh` | live; next-session orders to `portfolio/swing/plan.md` | this file, §Swing |
| **Background jobs and schedules** | LaunchAgents in `~/Library/LaunchAgents/` | live | [BACKGROUND_JOBS.md](BACKGROUND_JOBS.md) |
| **Per-company research and reports** (older workflows) | `workflows/`, `skills/`, `integrations/`, `llm/`, `prompts/` | in use for reports, valuation and sector work | §Research workflows |
| **Investor data** (watchlists, notes, sector map) | `watchlist.yaml`, `portfolio_companies.yaml`, `notes/`, `sector_map.yaml` | edited by hand and by the Kite save | §Configuration |

## New machine

The step-by-step runbook is [tracker/SETUP.md](tracker/SETUP.md). It covers the Python environment, secrets, tesseract,
ollama and the local models, the Chrome profile, the LaunchAgents, and what happens to the database. Start there.

Short version:

1. Install Xcode Command Line Tools, Homebrew, and a Python 3.11 environment (`requirements.lock.txt` pins the versions
   that run today).
2. Clone the repo, create `.env` from `.env.example`, and copy the secrets from the password manager.
3. `brew install tesseract ollama`, then `ollama pull qwen3.8:27b` (18 GB).
4. Copy the data folders you want to keep (`data/tracker/tracker.db`, `data/swing/live/`, `data/companies/`) from the
   old Mac. Otherwise start from a fresh database. See SETUP §7 for what each choice keeps and loses.
5. Install the LaunchAgents, then check with `python -m tracker status`.

## What goes in git and what does not

The repo is a code and configuration repo. It is not a data store.

| Keep in git | Keep out of git (move by external drive or encrypted archive) |
|---|---|
| Code (`tracker/`, `swing/`, `workflows/`, `skills/`, `llm/`, `integrations/`, `scripts/`) | `data/tracker/tracker.db` (128 MB; changes every minute; above GitHub's 100 MB per-file limit) |
| Docs and prompts (`prompts/`, READMEs, `SETUP.md`) | `data/tracker/` other than small text (filings 1.7 GB, raw and text caches ~200 MB, backups 640 MB) |
| Config templates: `tracker.yaml`, `config.yaml`, `.env.example`, `requirements.txt`, `requirements.lock.txt` | `data/companies/` (about 8 GB of PDFs, transcripts, extracts) |
| Reference data that changes rarely: `sector_map.yaml`, `watchlist.yaml`, `notes/` | `data/swing/` live book, logs, `panel.pkl` (116 MB) and NSE caches (45 MB) |
| | `.env` (secrets), the conda env (recreate it, §2 of SETUP.md), the ollama model store (`~/.ollama`, 18–29 GB per model) |

Rules that keep the code push clean:

- Nothing from ServiceNow internal sources goes into the repo. A search of the tracked files for "servicenow",
  "snowflake" and "ssc-connector" found nothing on 2026-11-29; keep it that way.
- Personal holdings, account numbers, Kite tokens and the database stay out. Tracked `portfolio/.cache/` files (DMA
  caches) are already in git history. Check that the GitHub remote is private before pushing more.
- Do not commit PDFs, which are third-party documents, or the model weights.

## Configuration

| File | What it controls | Read by |
|---|---|---|
| `tracker.yaml` | Tracker settings: accounts, schedule, alerts, LLM budget and clients, local model, scoring weights, P/E types. Every key is commented with its default in `tracker/config.py`. | `tracker/config.py` |
| `config.yaml` | Model and paths for the per-company workflows | `llm/client.py`, `workflows/` |
| `.env` | Secrets and daily Kite tokens (template: `.env.example`) | all |
| `watchlist.yaml`, `portfolio_companies.yaml`, `sector_map.yaml`, `investor_watchlist.yaml` | Universe, sector map and tracked investors | workflows, tracker |

LLM clients: `llm/client.py` names four Azure configs. The default is `client_gpt41_itam` (gpt-4.1). The tracker's
grader is `gpt-5.2` (`client_gpt52_azure`). The local model is `qwen3.8:27b` through ollama on `127.0.0.1:11434`.
It is free, and the tracker uses it for company profiles, policy matching and the reasons for large moves.

## Daily operation

Most of it runs without you (see [BACKGROUND_JOBS.md](BACKGROUND_JOBS.md)).

- **Tracker**: `com.equity-assistant.tracker` ticks every few minutes. The dashboard is `bash scripts/run_tracker.sh`
  at http://127.0.0.1:7788.
- **Kite holdings**: `com.equity-assistant.kite-daily` saves holdings each weekday 16:00–21:00. The Kite login
  (`python -m integrations.kite_connect --login`) is needed once a day per account.
- **Swing**: `com.equity-assistant.swing` runs the evening plan (weekdays 18:40–21:40) and writes the next session's orders
  to `portfolio/swing/plan.md`.
- **Priority list**: `com.equity-assistant.priority` at 21:00 every day.
- **Local model**: ollama runs at login (`brew services start ollama`).

## Swing

`swing/` holds the swing book: a backtested RSI-2 bounce rule, the ₹ book replay (`engine.py`, `live.py`), NSE data
fetchers (`fetch_history.py`, `fetch_corpactions.py`) and research helpers. The live state is `data/swing/live/`
(`book.json`, `plans/`) and is not in git. Copying that folder keeps the book. An empty folder starts a new book.
Run it with the same Python 3.11 conda environment as the tracker (`scripts/swing_schedule.sh` defaults to it;
`SWING_PYTHON` overrides).

## Research workflows (per company)

The older per-company pipeline is still used for reports, valuation memos and sector profiles:

| Use | Command | Output |
|---|---|---|
| Portfolio health report | `python -m workflows.portfolio_daily_report` | `portfolio/.../daily_report.md` |
| Conviction review | `python -m workflows.conviction_builder --top-losers 5` | `conviction_review.md` |
| Watchlist entry alerts | `python -m workflows.watchlist_alerts` | console and markdown |
| News digest | `python -m workflows.news_digest` | `portfolio/.../news_digest.md` |
| Full company analysis | `python -m workflows.full_company_analysis SYM` | `data/companies/SYM/reports/master_report.md` |
| Onboard a watchlist company | `python -m workflows.onboard_company SYM --name "..." --sector "..."` | data and master report |
| Fetch concalls and news | `python -m workflows.data_fetch SYM` | `data/companies/SYM/transcripts/` |
| Earnings-season fetch | `python -m workflows.earnings_season --fetch-sh` or `--fetch-fin` | `data/earnings_season/` |
| Valuation, top holdings | `python -m workflows.top_holdings_valuation` | per-company valuation reports |

Per-company layout: `data/companies/{SYMBOL}/` holds `transcripts/`, `financials/`, `shareholding/`, `news/`, `ppt/`,
`insights/`, `filings/` and `reports/`. The generated reports are the skill outputs (`.md` plus `.json` per skill).

To add a company to the watchlist, add an entry under `stocks:` in `watchlist.yaml` (symbol, name, exchange, sector,
Screener URL, BSE code, peers), then create its folder with `mkdir -p data/companies/SYM/{transcripts,news,shareholding,financials,reports}`.
`python -m workflows.onboard_company SYM` is the one-command route for the full pipeline.

## Repo hygiene

- The conda env `equity-assistant` (Python 3.11) is the only interpreter the repo needs (tracker, swing, yt-dlp).
  An old `.venv/` (Python 3.9, Command Line Tools) may still exist as a leftover — ignore it; do not create one.
- `requirements.txt` lists the minimum versions. `requirements.lock.txt` is the exact set from the working 3.11
  environment (`pip freeze`, 2026-11-29). Install from the lock file on a new machine.
- Loose files at the top level (`append_estimates.py`, `build_exit_estimates.py`, `extract_top5.py`,
  `remaining_data.json`, `top5_data.json`, `actual_financials.json`) look like one-off analysis from July. Move them
  into `portfolio/` or delete them once you have confirmed nothing reads them.
