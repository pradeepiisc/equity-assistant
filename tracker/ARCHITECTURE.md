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
                                                         breadth.py: holdings' green / red, % over →  Today: Market
                                                         DMA50 → Deploy / Hold / Hold cash          breadth card
                                                         movers.py: unusual moves (own σ, volume) →  one "Movers" card
                                                         + tracker events + Google News headlines     with the trigger
                                                         → local model names the trigger              per stock
 PIB releases          →  policy.py (every 3 h)       →  local model: which tracked companies     →  one "Policy" card
                                                         a policy moves, and how                       per release
 Screener pages,       →  profiles.py (5 a day)       →  local model: what the company does,      →  "About the
 concall notes,                                          its end-markets and exposures                 company" card
 research reports
 Zerodha tradebooks,   →  portfolio_history.py        →  what you held each session, value,  →  Today: your money
 the day's Kite trades    (positions walked back from    flows, charges, daily return            vs the same stocks,
                          the Kite save, splits, IPOs)   (pf_daily, pf_positions, pf_quotes)     stopped trading, index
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
pm_surveillance (pm.py), thesis_state, thesis_history and challenges (thesis.py), conviction_checks and conviction_targets (conviction.py), kv. Raw exchange files, PDFs, page-text and LLM caches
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

## Thesis analyst (thesis.py)

One state per held or watched stock: `intact`, `weakening`, `broken` or `unknown`, by rules, from what the tracker
already holds. Weakening flags, each with the row ids behind it:
- F1: the latest results review is `behind`.
- F2: the latest quarter's PAT is down 10%+ YoY.
- F3: under 60% of 3+ checked commitments were kept.
- F4: the order book is down 10%+ in a year, unless the last 90 days' order wins are 10%+ of the book.
- F5: a company-view trigger was missed.
- F6: bad news in 90 days: a resignation, a pledge, high-severity litigation, the exit of a 2%+ holder, promoters down
  2+ pp, a promoter's bulk / block sale, or a credit downgrade.
- F7: a story-test trigger fired (watch.py; its commitments kind is left to F3).
- F8: 5 of the last 10 closes were under bear × 0.95.
- F9: 10 of the last 20 closes were under the 200-DMA, with a 40-session return 10+ points under the median tracked
  stock.

F8 / F9 count once together. Once on, they hold until 10 of 20 closes are back over the 200-DMA and the 40-session
return is at or above the median.

A thesis is broken on any of: 3+ flags; the last two results behind with PAT down 25%+; a pledge and promoter selling
within 90 days. It stays broken until a repair signal arrives after the break: the price recovered; results ahead or
PAT +15%; order wins 10%+ of the book; guidance raised; or a view trigger done. It then goes to weakening, never
straight to intact.

Every stock is checked once a trading day, after watch.py saves the levels. In between, a stock with a new event,
review, commitment check, order book, order, guidance or view is checked again. gpt-4.1 writes one or two sentences
only when a state changes (`thesis.ai_per_day`), and these are number-checked against the rule lines.

`challenges` is the channel between agents. `thesis.challenge(from_agent, sid, claim, proposal_id)` opens one; the
analyst re-runs the check, then either confirms or re-underwrites. Re-underwriting writes kv `valuation_stale:<sid>`,
which `valuation.stale()` honours. `thesis.for_zone()` gives zones a one-line read; it is not wired into the zone
prompt yet.

Shadow mode: tables only. pm.py reads `thesis_state`. `python -m tracker.thesis show [SID] | run | challenge | answer
| close`; the tick runs `thesis_job` before the ledger. Tests: `python -m unittest tests.test_thesis`.

## Conviction adds (conviction.py)

Held stocks with strong business evidence and a low weight, whatever the price did lately (zones only add in the bear
zone). Seven checklist items, each evaluated as of the call's day, with every table cut at that date. An item with no
data is n/a.
- C1: the order book is up 10%+ in a year, or the last 90 days' dated order wins (deduped by day and value) are 10%+ of
  the book. The `total` scope is used, else the largest scope.
- C2: 70%+ of 3+ checked commitments were delivered.
- C3: the latest quarter's revenue is +15% YoY and PAT is not down.
- C4: a promoter-group name (latest SHP) net-buys in bulk / block deals within 60 days, or promoters are up within 120
  days. PIT insider filings are listed but not scored, because the buyer and direction are unread.
- C5: a medium-or-higher update, capacity, order-win or guidance filing within 30 days.
- C6: the thesis is intact (weakening = off; broken = never proposed).
- C7: the price is at or under the base case.

A stock qualifies with 5+ items on, including C1 or C5. Weight = quantity × last price ÷ all holdings. Target = 1/N of
the qualifying held names, capped at 5%, or your own (`target SID PCT`). Under-allocated = under 70% of the target.

Every row states the chase risk: the distance from the base case, the rise from the 60-session low, the sessions since
that low, and the room to the bull case. No rule acts on it.

A stock goes to the ledger as agent `conviction`, side `add`, when it first qualifies and is under-allocated; again after
20 sessions, or after it drops out and qualifies again. Lines are templates over row values, each with its row ids, and
are checked with `zones.check_figures`. No model.

Your own buys come from Kite tradebook CSVs (`manual FILE…`) as agent `manual`, acted 1, each with the checklist as of
the trade day.

Shadow mode (`conviction.mode`): tables and ledger rows only, no events or alerts. pm.py does not read these rows yet.
`python -m tracker.conviction show [SID] [--as-of D] | run | target | manual`; the tick runs `conviction_job` after the
thesis and before the ledger. Tests: `python -m unittest tests.test_conviction`.
