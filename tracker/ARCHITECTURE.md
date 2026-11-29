# Stock tracker — architecture

How the tracker turns exchange files into the dashboard, and where each model is used. Setup on a new machine:
[SETUP.md](SETUP.md). What each page shows: [README.md](README.md).

```
                ┌──────────────────────────── scheduler (jobs.py · tick every 3 min) ────────────────────────────┐
                │  dashboard server (server.py) ticks while open; the LaunchAgent ticks while it is closed;      │
                │  a lock file lets one tick run at a time, and each job runs only when it is due                │
                └────────────────────────────────────────────────────────────────────────────────────────────────┘
   sources                         ingest                              read and check                     out
 ─────────────            ─────────────────────────           ───────────────────────────────         ─────────────
 NSE RSS + date-range  →  feeds.py, classify.py       →  events ─────────────────────────────────→  inbox, alerts
 APIs (filings, SAST)     company match, filing type                                                  (alerts.py,
                                                                                                      macOS push)
 filing PDFs (NSE, BSE) → documents.py: download,     →  layout.py: page text                     →  results_reviews,
                          dedupe by SHA-256              · scanned page → tesseract OCR (300 dpi)     order book, orders,
                                                         · tables → one row per line, cells in        guidance, notes,
                                                           their columns                              events with a
                                                         extract.py: gpt-4.1 (Azure, JSON) reads      3–5 line summary
                                                         the relevant pages → numcheck.py checks
                                                         every figure against the statement table
                                                         (fixes it, or drops the line)
 NSE results XBRL      →  financials.py               →  financials_q (exact quarterly figures)
 NSE / BSE live lists  →  live.py (every 15 min in   →  zones.py: bear / base / bull zone,      →  Zones page,
 (market hours)           market hours)                  breaks, panic lows, blow-offs; the        verdict alerts
                                                         back-tested rule + gpt-4.1 on the story
 NSE / BSE bhavcopy    →  prices.py, corpactions.py   →  technicals.py: DMAs, phases, crosses     →  one "Technicals"
                                                                                                      card a session
                                                         movers.py: unusual moves (own σ, volume) →  one "Movers" card
                                                         + tracker events + Google News headlines     with the trigger
                                                         → local model names the trigger              per stock
 PIB releases          →  policy.py (every 3 h)       →  local model: which tracked companies     →  one "Policy" card
                                                         a policy moves, and how                       per release
 Screener pages,       →  profiles.py (5 a day)       →  local model: what the company does,      →  "About the
 concall notes,                                          its end-markets and exposures                 company" card
 research reports
 Kite holdings,        →  universe.py                 →  stocks (held, watched, in notes)
 watchlist.yaml
                                     all of it in data/tracker/tracker.db (SQLite) + raw files in data/tracker/
```

## Models

| Task | Model | Where | Cost |
|---|---|---|---|
| Reading filings (results, presentations, transcripts, orders): summary, figures, results review, quarter notes, company view, valuation memo | gpt-4.1 | Azure OpenAI through `llm/client.py` (config `llm.client`) | within `llm.daily_budget_inr` |
| A second read of every live filing, 5–13 Nov 2026, weekday evenings 17:00–21:00 (`llm_eval.py` → `extract.shadow_read`): same pages and prompt plus one worked example, same number check; qwen3.8's is shown under gpt-4.1's on the event | qwen3.8:27b, gemma4:26b-a4b | local | free |
| Grading those reads blind against the filing's pages (`llm_eval.judge`) → `data/tracker/evals/` | gpt-5.2 | Azure OpenAI (`llm_eval.judge_client`) | within `llm.daily_budget_inr` |
| Price-zone verdicts in market hours: the back-tested rule weighed against the company's story (`zones.py`) | gpt-4.1 | Azure OpenAI (`llm.client`) | ≤ 80 a day, within `llm.daily_budget_inr` |
| OCR of scanned pages | tesseract 5 (`eng`) | local binary | free |
| Number check of every AI figure | none — `numcheck.py` (rules) | local | free |
| Company profiles, policy matching, movers' triggers | qwen3.8:27b (27.8B, nvfp4, 18 GB) | ollama on this Mac, `localllm.py` | free |

The comparison behind the split (2026-11-04, the ten latest filings, judged blind against the PDFs): with one worked
example the local model matched or slightly beat gpt-4.1 — 4 vs 5 wrong figures, usefulness 2.8 vs 2.7, readability
4.3 vs 4.1, clarity 3.9 vs 3.7, fewer misleading lines — and covered one checklist item fewer; without the example it
left out expenses and margins more often. It takes 0.5–5 minutes a filing on an M4 Pro (gpt-4.1: 2–20 seconds): a
27B model reads all 18 GB of its weights for every token it writes, and this Mac's memory moves about 273 GB/s.
So for 7 weekdays every filing is read by both — gpt-4.1's read drives the alert, the local reads are made in the
evening and graded by gpt-5.2 — and then `python -m tracker eval-final` decides once (`llm_eval` in config.py;
schedule in `scripts/evening_schedule.sh`). In the ticks the local model does one task, most time-sensitive first:
the movers' reasons, a PIB release's companies, a company profile; while an evening read runs, it waits.

## Reading a filing (documents.py → layout.py → extract.py → numcheck.py)

1. **discover** a tracked stock's filing (NSE announcement, or a BSE PDF via Screener for BSE-only stocks) →
   `documents` row; **download** it (deduplicated by URL and content hash).
2. **page text** (`layout.py`, cached as `data/tracker/text/<sha>.l2.json`): a page that is mostly one image with only
   an invisible OCR layer (or none) is a scan → rendered at 300 dpi and OCR'd with tesseract; the scanner's own layer
   is ignored. The word boxes are grouped into lines (after straightening a tilted scan), and in a table every figure
   is placed under its column (columns found from the figures' right edges), so a missing cell stays empty:
   `Revenue from operations | 24,990.49 | 18,899.76 | 17,234.97 | …`. Digital pages with many figures get the same
   treatment from their character boxes; other pages keep their text.
3. **prepare**: keyword scoring per page; pages worth reading.
4. **read** (`extract.py`): gpt-4.1 gets the pages and returns JSON (summary, order book, orders, guidance, capex,
   results, quarter note). Responses are cached by content hash + prompt version.
5. **check** (`numcheck.py`): the statement tables are parsed (unit per page — lakh, million, crore; consolidated or
   standalone from the title; column roles from the header dates or period labels, else the SEBI order; the
   statement's arithmetic confirms OCR); every ₹ figure, %, multiple, bps and EPS in the summary, headline and
   anomalies is located in its row and column — YoY / QoQ / margins recomputed, a figure in the wrong unit or from the
   other statement replaced, a line whose figure the filing doesn't contain dropped ("check the PDF").
6. **store** (`extract.persist`): figures with their quotes, results review (one per company per quarter — a later
   read whose numbers were table-checked replaces an earlier one), events.

`python -m tracker reread ID …` reads documents again through all of it.

## Storage

`data/tracker/tracker.db` (git-ignored): stocks, holdings, prices, technicals, feed_items, events, alerts, documents,
llm_calls, results_reviews, financials_q, order_book_history, orders, guidance, doc_facts, company_notes,
company_view, valuations, company_profiles, policy_releases, live_quotes (15-minute readings, 30 days), live_bars (the same readings kept for good, bars.py), zone_signals
(each stock's zone, rule and AI verdict per day), proposals and outcomes (ledger.py), decisions, pm_days, pm_bands and
pm_surveillance (pm.py), kv. Raw exchange files, PDFs, page-text and LLM caches
sit beside it under `data/tracker/` and `data/companies/<folder>/filings/`.

## Cards that list many companies

Policy releases, the session's movers and the session's technical signals are one event each (`sid` empty, the rows
in `data.table`), rendered as a table by `web/ui.js` (`EvTable`) and shown on each listed company's timeline too.

## Ledger (ledger.py)

Every strong price-zone verdict (zones.py) and every GTT in the evening swing plan (`data/swing/live/plans`) is written
once to `proposals` — the first call of the day for a stock and side stands. After 1, 5 and 20 sessions `outcomes`
holds the return from the call's price, the best and worst move on the way, whether the call was right and the return
against the median of the tracked stocks; a swing GTT first has to fill (the low trades 0.1% through the trigger) and
also carries the plan's own exit. A swing buy is `acted` only when it was recorded with `python -m swing.live bought` —
until the orders are automated (Jan 2027) the plan alone buys nothing in the swing book, and a call only watched is
still scored. No model. `python -m tracker.ledger scorecard | list | run`; the tick runs it (`ledger_job`).

## Portfolio manager (pm.py)

One decision per stock and book (`swing` — the ₹5 lakh book — or `long` — the long-term holdings and watchlist) for the
session you act in: today while the market is open, else the next session. Inputs: the swing GTTs of the evening plan
for that session and the plan's book (free slots, cash usable T+2, recorded positions), each stock's zone call at the
last close and during the session (the later verdict wins; one the close takes back becomes `hold`), holdings, exits,
events, prices and `thesis_state` when that table exists (missing or `unknown` = no opinion). Each call stands in its
own book: a GTT is skipped only on bad news (a zone Exit, a broken thesis); a GTT that zones also says Add more / Buy
to goes first for a slot; at most `free` GTTs within the usable cash. Long-term sizes: Add more a quarter of the shares
held, Reduce a third, Book profits half, Exit all, a watched stock's Buy ₹50k. The risk officer blocks a buy or an add —
never a sale — and names the rule: results due within 2 sessions, a pledge (30 days) or an auditor's resignation (90),
ASM / GSM, a price band ≤ 5% or trade-to-trade, a circuit hit in 5 sessions, an SME in the swing book, a buy over 2% of
the median turnover (or a median under ₹50 lakh), one stock over 5% of the portfolio, a broken thesis. The price bands
(NSE `sec_list.csv`) and ASM / GSM lists are read once a day. Rules decide; one gpt-4.1 call per pass that changed a
decision re-words the reasons, and a sentence with a figure not in its rule text keeps the rule text. Recommended
buys, adds, reductions and exits go to the ledger as agent `pm`; one the PM takes back before it is scored is withdrawn.
Shadow mode (`pm.mode`): tables only, no events or alerts. `python -m tracker.pm today | day YYYY-MM-DD`; the tick runs
it after the ledger (`pm_job`); tests: `python -m unittest tests.test_pm`.
