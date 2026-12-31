# Equity Assistant

A personal research system for one investor's Indian equity book (NSE/BSE listed, mostly small and mid caps). It
reads exchange feeds and filings, keeps prices and technicals, reads results with an LLM and checks every figure
against the statement table, and puts alerts on a local dashboard. Everything runs on the investor's Mac. Market
data comes from NSE/BSE, Screener.in and Zerodha Kite; the LLM work uses Azure OpenAI (gpt-4.1, gpt-5.2) and a
free local model (Qwen 3.8 under ollama).

Last reviewed: 2027-01-01.

---

## What is in the repo

| Part | Where | State | Docs |
|---|---|---|---|
| **Stock tracker** (main, runs every few minutes) | `tracker/`, `tracker.yaml` | live | [tracker/README.md](tracker/README.md) · [ARCHITECTURE.md](tracker/ARCHITECTURE.md) · [SETUP.md](tracker/SETUP.md) |
| **Swing book** (₹ swing plan, evening job) | `swing/`, `data/swing/`, `scripts/swing_schedule.sh` | live; next-session orders to `portfolio/swing/plan.md` | this file, §Swing |
| **Background jobs and schedules** | LaunchAgents in `~/Library/LaunchAgents/` | live | [BACKGROUND_JOBS.md](BACKGROUND_JOBS.md) |
| **Per-company research and reports** (older workflows) | `workflows/`, `skills/`, `integrations/`, `llm/`, `prompts/` | in use for reports, valuation and sector work | §Research workflows |
| **Evening agent** (observations L1–L4, the evening brief in two designs on forward test, video notes) | `tracker/agent/`, `scripts/evening_agent_schedule.sh` | live, forward test since 19 Dec 2026 | [tracker/README.md](tracker/README.md#evening-brief-and-observations-l1--l4-two-agent-designs-on-test-since-2026-12-19) |
| **FF member tools as benchmarks** (Master Tracker, Concall, Order Tracking, Market Mood) | `tracker/ff_*.py`, `tracker/quality*.py`, `tracker/discovery.py` | live, weekly pulls while `data/tracker/ff/cookies.txt` exists | [tracker/README.md](tracker/README.md#ff-member-tools-as-benchmarks-since-2026-12-31) · [AGENTS.md](AGENTS.md) |
| **Investor data** (watchlists, notes, sector map) | `watchlist.yaml`, `portfolio_companies.yaml`, `notes/`, `sector_map.yaml` | edited by hand and by the Kite save | §Configuration |

## New machine

One script does it: [`scripts/setup_new_mac.sh`](scripts/setup_new_mac.sh). Start it on a fresh Mac and read the `MANUAL` lines it prints.

```bash
curl -fsSL https://raw.githubusercontent.com/pradeepiisc/equity-assistant/tracker-phase3-agentic/scripts/setup_new_mac.sh -o setup_new_mac.sh
bash setup_new_mac.sh          # safe to re-run; each step skips what is already done
```

What it sets up, in order: Xcode command-line tools, Homebrew, the brew tools (git, gh, sqlite, tesseract, ollama, jq,
zstd) and apps (Chrome, VS Code, Devin Desktop, Claude app, Claude Code), Miniconda with the one Python environment the repo
uses (conda env `equity-assistant`, Python 3.11, `requirements.lock.txt` + yt-dlp; there is no repo `.venv`), the repo,
`.env` from `.env.example`, the Ollama service and all the local models (`PULL_MODELS=core` for just `qwen3.8:27b`), the
Hugging Face faster-whisper models, the database and data, `python -m tracker init`, and the LaunchAgents. Only you can do:
sudo password, the Xcode dialog, the keys in `.env` (the script prints which key is which and how to get a new Azure OpenAI
key), the daily Kite login, `cookies.txt` for the YouTube notes, and the macOS permission prompts.

Where the data comes from: the database, the paid LLM reads, evals, intraday readings, tradebooks and the swing book are
**not** on the main branch. `scripts/make_data_snapshot.sh` (old Mac) publishes them, compressed and cut into 90 MB parts, to the
branch `data-snapshot`; `scripts/restore_data_snapshot.sh` (called by the setup script) unpacks them on the new Mac. Every file
is scanned for the values in `.env` before the push. Anything over 500 MB (`data/tracker/filings`, `backups`, filing PDFs) is
left out and downloaded again by the tick. `scripts/migrate_data_from_old_mac.sh` (rsync over SSH) is an optional alternative.
Re-run the snapshot script just before the cutover; delete the branch afterwards (`git push origin --delete data-snapshot`).

Other projects on the same Mac (atterns, studio) add their needs to the `EXTRA_*` block at the top of the setup script.
The manual runbook behind it, with the reasons, is [tracker/SETUP.md](tracker/SETUP.md).

## Branches

One working branch: **`main`** (local). On 1 Jan 2027 everything that runs was consolidated into it: the observation-agent
work (`scratch/devin/observation-agent`), the FF benchmarks (`v2/ff-master-quality`, built in the `equity-assistant-v2`
worktree), the Companies holding column (`scratch/devin/companies-holding`), and the uncommitted fixes that were already
running from this checkout. The older feature branches (`tracker-phase2`, `tracker-phase3-agentic`, `zones-live`,
`audit-tests`, `ledger-backfill`, `swing-paper-book`, `tracker-review`, `tracker-sectors`, `insights-wip`,
`minimal_version`) were already contained in it.

- Left out on purpose: `swing-trend-research` (the trend-continuation back-test tested negative and would change the live
  swing engine; kept as a branch for reference).
- `main` on GitHub is still the unrelated "Initial commit"; the first push of the local `main` replaces it
  (`git push --force-with-lease origin main`). Push only after the repo is private (next section).
- New work: a short-lived branch in its own worktree, merged back into `main` when it is tested. The tick runs the code of
  this checkout, so whatever is on `main` here is what runs.

## What goes in git and what does not

The repo is **public** (github.com/pradeepiisc/equity-assistant) until it is made private: GitHub → the repo → Settings →
General → Danger Zone → Change repository visibility → Make private (the owner can do this on a free account; forks and
copies others already made are not affected). Code and configuration live on `main`; the big and private data is not in
the normal history.

| Keep in git (working branch) | Not in the normal history |
|---|---|
| Code (`tracker/`, `swing/`, `workflows/`, `skills/`, `llm/`, `integrations/`, `scripts/`) | `data/tracker/tracker.db` (257 MB, changes every minute; above GitHub's 100 MB per-file limit): the `data-snapshot` branch only |
| Docs and prompts (`prompts/`, READMEs, `SETUP.md`) | `data/tracker/` other than small text: filings (2 GB) and backups (2 GB) never go to GitHub; caches and tradebooks only in the snapshot |
| Config templates: `tracker.yaml`, `config.yaml`, `.env.example`, `requirements.txt`, `requirements.lock.txt` | `data/companies/**/*.pdf` (8.5 GB; `.gitignore`) and DMA chart PNGs |
| Reference data: `sector_map.yaml`, `watchlist.yaml`, `notes/`, company text / json / md, FF notes, portfolio reports and holdings | `data/swing/live`, logs, `panel.pkl`: the live book is in the snapshot, the rest is rebuilt |
| Back-test and forward-test reports: `data/tracker/evals/` (except the zones `panel_all.pkl`), `alloc/`, `agent/*.md`, `intraday/*.md`, `reviews/*.md`, `data/swing/results/` — kept as the record of what was tried, for write-ups later (`data/tracker/.gitignore`) | |
| | FF member data: `data/tracker/ff/` (raw tool snapshots, the member cookie file) and the full webinar transcripts in `data/ff-notes/webinar/` |
| | `.env`, `data/ff-notes/cookies.txt` (never committed, never in the snapshot), the conda env, `~/.ollama` and `~/.cache/huggingface` model stores |

Rules that keep the push clean:

- Nothing from ServiceNow internal sources goes into the repo. A search of the tracked files for "servicenow",
  "snowflake" and "ssc-connector" found nothing on 2026-11-29; keep it that way.
- No key, token or cookie is ever committed. The pre-commit hook blocks key-like text and any `.env*` file name
  (`.env.example` holds names only and needs `git commit --no-verify` for that one file). The snapshot script aborts if any
  value from `.env` appears in a file it packs.
- Because the repo is public, holdings, tradebooks and the paid FF notes are visible to anyone. Delete the snapshot branch
  once the new Mac works, or make the repo private.
- Do not commit PDFs (third-party documents) or model weights.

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
- **Intraday reader**: `com.equity-assistant.intraday` from 09:10 on weekdays: 5-minute readings for the intraday paper
  test and live breakout alerts.
- **Evening agent**: `com.equity-assistant.evening-agent` 21:00–23:30, every 10 min until done: new videos, observation
  cards, the evening brief (`data/tracker/agent/brief-<date>-A|B.md`).
- **FF pulls**: inside the tick, weekly (Market Mood daily after 19:45), only while the member cookie file exists; the
  event "FF …: login needed" means export the cookies again.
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
