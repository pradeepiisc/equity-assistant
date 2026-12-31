# Stock Tracker

A dashboard + alert engine for every stock in the portfolio (both Kite accounts), the
watchlist, and stocks named in your research notes. It pulls **official exchange files**
on a schedule, detects milestones and corporate events, and pushes the important ones as
macOS notifications. It reuses — and never rewrites — the research the existing workflows
produce (concall analysis, master reports, valuations, Screener files).

**New Mac?** `bash scripts/setup_new_mac.sh` installs everything (one conda env `equity-assistant`, ollama + models, data restored from the
`data-snapshot` branch, LaunchAgents); see [SETUP.md](SETUP.md) and the root [README](../README.md#new-machine).

```
bash scripts/run_tracker.sh                 # dashboard → http://127.0.0.1:7788 (polls while open)
bash scripts/tracker_schedule.sh install    # keep polling when it is closed (macOS LaunchAgent, every 3 min)
```

**Polling.** The dashboard runs one scheduler pass (`tick`) at start-up and then every 3 minutes;
the LaunchAgent does the same while the dashboard is closed. A lock file
(`data/tracker/tick.lock`) lets only one pass run at a time, and each job inside a pass runs
only when it is due, so two pollers never double the requests sent to NSE. The Status page
shows both pollers, every feed's cadence, the last ticks and the job log, and installs or
removes the LaunchAgent. On first install macOS may ask to let `python3.11` read the
Documents folder — until that is allowed the agent's ticks hang (the Status page says so).

## What it tracks

| Area | Source | Cadence |
|---|---|---|
| Prices, DMA 20/40/50/100/200, 52-week range, volume | NSE + BSE bhavcopy (UDiFF), all boards incl. SME | daily, after 18:15 |
| Intraday prices of held and watched stocks (price zones) | NSE stocks-traded list, SME board, index list; BSE quotes | every 15 min, 09:15–15:35 on trading days |
| Split / bonus adjustment | NSE PR archive `Bc*.csv` ex-dates; BSE-only stocks inferred from gaps no circuit band allows | daily |
| Trend phase | price vs DMA40 vs DMA100 — same rule as `workflows/shared_sections.classify_trend` | daily |
| Your real portfolio, day by day (Today → Market breadth, top panel): what you held each session, its value, money added / taken out, estimated charges and the day's return; against the same stocks equal-weight, "if you'd stopped trading" and Smallcap 250 (`portfolio_history.py`) | Zerodha Console tradebooks in `data/tracker/tradebook/` (one-time back-fill) + the 16:00 Kite save, which now also keeps the day's trades (`portfolio/<acct>/holdings/trades/<date>.csv`) | with `signals`, only when a tradebook, a day's trades, a Kite save or a day's prices is new |
| Market breadth of the holdings (Today → Market breadth): green vs red count, % above DMA50, equal-weight basket; regime Deploy (≥60% above DMA50) / Hold / Hold cash (≤40%), changed after 2 sessions in a row; washout days (≥80% red); 12-month back-test on the card (`breadth.py`) | the holdings' adjusted closes; live green / red from the 15-minute readings | daily with `signals`; live count every 15 min |
| Breakouts (Today → right column, under the intraday paper test): followed stocks (held / watched / exited / notes) not held or under 0.5% of the portfolio with a +5% day on 5× traded value that takes out the 120-session high (close within 2%) — stage day by day (breakout, first pullback, holding, extended, weak, failed), "N-month high" label, memo base-case upside; spikes from lower down and breakouts in stocks you don't follow listed separately with their (weak) back-test; live "breaking out now" from the 5-minute readings with a pushed alert (`breakouts.py`) | NSE bhavcopy panel (`swing/data.py`), the intraday reader's readings | daily with `signals`; live every 5 min |
| Crossovers | close × DMA40 / DMA200 (0.5% confirmation), golden / death cross (DMA50 × DMA200), entered Strong Bullish / Bearish, 52-week high/low, volume spikes | daily |
| Filings: order wins (with ₹ value and % of TTM revenue), capacity expansion, fund raising (preferential / QIP / rights / warrants), acquisitions, results, concall transcripts & meets, board meetings, credit ratings, auditor / KMP resignations, litigation | NSE `Online_announcements` RSS, classified by SEBI LODR subject | every 3 min on weekdays 09:00–18:00, else every 10 min, 07:00–23:30 |
| SAST Reg 29 (substantial stake changes), Reg 31 pledges, encumbrance, insider (PIT), shareholding filings, corporate actions | NSE RSS feeds | every 10 min |
| Bulk & block deals — tagged FII / DII / fund / promoter / your tracked investors / prop-HFT | NSE `bulk.csv`, `block.csv` | daily, after 17:15 |
| Quarterly shareholding, tracked-investor entries/exits | Screener files from `workflows.earnings_season` / `data_fetch` | when those files change |
| Named holders — anchor investors (non-institutional ≥1%), FIIs, DIIs, promoters — by quarter, with new / exited flags and events | NSE shareholding-pattern XBRL (linked from the SHP RSS item) for NSE stocks; Screener files for history and BSE-only stocks | as filed |
| Quarterly revenue, EBITDA, PAT, EPS, share capital | NSE results XBRL (linked from the Integrated_Filing_Financials RSS item) | as filed |
| Order book, order inflow, individual orders, revenue / margin / EPS guidance, capex, tailwinds, headwinds, policy, interest-rate sensitivity — each with its verbatim quote, page and PDF | attachment PDFs of tracked stocks' NSE filings, read by gpt-4.1 within a daily budget; PDFs already on disk as back-fill | as filed |
| BSE-only stocks: filings, financials, shareholding | Screener page through the Chrome debug session (≤30 a day, ≥9 s apart, stops on the first block); PDFs straight from BSE | when due |
| Concall guidance, guidance-vs-delivery, capex, KPIs, order book, decision framework | existing `reports/*.json` + `insights_values.json` | read on demand |
| Your notes | `notes/*.md` (see `notes/README.md`) | on change |

All data is public and fetched with an honest user agent, one request per second per host.
Everything is stored locally in `data/tracker/` (git-ignored): `tracker.db` plus the raw
exchange files, so a newly added stock is back-filled without downloading again.

## Evening brief and observations: L1 → L4, two agent designs on test (since 2026-12-19)

The owner's rule: **observation, not recommendation** — what happened (L1), what it can mean in numbers (L2), by when
(L3), what the price already pays (L4); the owner decides. `tracker/agent/`:

- **Observations** (`observe.py`, rules, no model): one card per held / watched company, the same shape for all —
  L1 price and volume against its own averages, your position and your trades in the last 90 days, the latest results,
  order book and orders won, capacity being built, guidance, commitments kept / missed / open, insider / investor /
  capital moves, filings of the week, your notes and video notes; the story check (thesis); L2 capex × the company's own
  fixed-asset turnover (Screener's March years) = revenue it can add, order book ÷ revenue, guidance in ₹, the estimate;
  L3 the quarter each capacity is due (from the filing's timeline) → revenue from the next quarter, a full run-rate about
  four quarters later (an assumption, shown as one), overdue plans, open commitments, guidance years; L4 trailing and
  forward P/E, bear / base / bull, EPS revision between memos, the zone. Every evening a snapshot (table `observations`)
  and the **changes since the last session**, each tagged with its level (`obs_changes`). Company page → **Observations**
  (the first tab) shows the card and its history.
- **Tools** the agent calls (`tools.py`): observation card, price action, fundamentals / thesis, valuation, external
  info (notes, videos, news, investors, policy), the market (`macro.py`: ICE dollar index, Brent, USD/INR, US 10-year,
  gold, S&P 500, Nifty, India VIX from Yahoo's daily chart API; FII / DII from NSE; breadth; sectors against your
  allocation; policy cards), your portfolio, your feedback.
- **External** (`external.py`): the Financially Free and Weekend Investing channels are listed every evening (yt-dlp,
  members-only with the cookies); a new upload is captioned, translated, read by the local model and **approved on its
  own** (lines naming a company the tracker can't resolve are held back and listed); its TL;DR goes to `video_insights`.
  Any other link: the Brief page's box. Tracked investors (investor_watchlist.yaml) in Google News: one gpt-4.1 read keeps
  only headlines that name both the investor and the company → `investor_news` events (Discovery when you don't follow it).
- **The brain** (`brain.py`), an expert small-cap investor persona, in two designs run side by side every evening:
  **A** pipeline (the day's changes pick ≤18 held + 7 watched + video-named companies; one write-up each from its card;
  one market part; ~₹17, ~40 s) and **B** tool agent (gpt-4.1 with the tools as functions decides what to look into,
  ≤8 calls a turn, ≤40 in all; ~₹140, ~2.5 min). Both drop any line with a figure no tool returned and any line that
  tells you to trade. Your lessons (Brief page → Teach the agent, or a rating's note) go into every prompt; every 5th
  brief day gpt-4.1 distils ratings and notes into ≤15 lessons.
- **Forward test** (`memory.py`): useful / wrong / missed share of your ratings, lines dropped, ₹ and minutes per brief,
  and coverage (of held / watched stocks that moved 10%+ in the next 5 sessions, the share the brief had written about
  that evening). After 22 and 44 sessions: `data/tracker/agent/milestone-N.md` + a notification → keep one design
  (`agent.variants`).
- **When** (`evening.py`, LaunchAgent `com.equity-assistant.evening-agent`, `scripts/evening_agent_schedule.sh`): every
  day 21:00–23:30, every 10 minutes until done — videos, investors, market, observations, both briefs (waiting for the
  videos until 22:00), rewritten once if a video finishes after the first brief; one notification; markdown copies in
  `data/tracker/agent/brief-<day>-<A|B>.md`. It replaced the 21:00 / 09:00 link pop-ups. **Brief** page: both designs
  side by side, ratings per company, lessons, the video box, the market tool, the scorecard; a card on Today.

**Added 20 Dec 2026** (the owner's review of the first briefs):
- **Local-model twins**: designs A and B also run on qwen3.8:27b (ollama, ₹0) after the cloud briefs and the videos, stored as
  `shadow` (Brief page → "Local model"); a blind gpt-5.2 judge scores each against its cloud twin every night (accuracy,
  coverage, insight, clarity). If the local model holds up over 22 / 44 sessions, the cloud designs can stop.
- **B's critique**: B gets A's picks and must say, for each one it leaves out, why it doesn't matter tonight (`left_out`).
  B's cost fell from ~₹139 to ~₹30: compact tool answers (`tools.compact`), older tool answers trimmed as the conversation
  grows, several tool calls a turn, at most 30.
- **Philosophy consultant** (`knowledge.py`): the owner's 35 method notes (Financially Free, the Shubham webinar, Weekend
  Investing knowledge notes) → 192 principles by lens; a ≤12-line core philosophy in every prompt; per company, which
  principles it meets / breaks / can't be judged on, with the note each comes from (a tool for B, a fixed step for A, a
  button on the company's Observations tab). Cached per company until its facts or the notes change (~₹1 a consult).
- **House evidence** (`house_evidence.md`): the owner's back-test findings (his trades, developments, Tomorrow signals,
  zones, breakouts, valuation) in every prompt, so an observation is weighed ("a generic order win — no edge").
- **Contradictions** must be named with the data that explains them (guidance raised but the estimate cut …).
- **Learning from the price** (`learn.py`): each company in a brief carries 1–4 signal tags {kind, lean}; 5 / 10 / 20 sessions
  later its return against the median of the held and watched stocks is recorded → which observations came before moves.
  Every 10 sessions a post-mortem of each 10%+ mover: the price leg by leg with the dated filings and headlines (Google News
  after: / before:), → foreseen / contradicted / missed (a lesson for the agent) / unexplained (a data gap). Shaily, 24 Nov →
  18 Dec, as a look back: the +16.3% day on 31× volume (26 Nov) is unexplained — the headlines that day only report the move
  or repeat the 29 Oct results; the Abu Dhabi agreement explains only the 18 Dec leg.
- **useful / noise** on every event and alert (`event_ratings`): the agent reads which sources you value; the Brief page
  lists them.
- **Videos in full**: every TL;DR point, the lines about companies you follow, the method notes (`video_insights.for_you`,
  `.method`); the brief's external part keeps every point that touches your holdings, sectors or the market regime.

**Insider / SAST / pledge filings in plain words** (`disclosures.py`, in the tick right after the feeds, before the
alerts): NSE PIT XBRL read directly; SAST Reg 29 / 31 and Form C PDFs (NSE zips, BSE PDFs) through one gpt-4.1 read whose
every figure must be printed in the filing. The PIT percentage is checked against paid-up capital ÷ face value (filers
write it as a fraction, a percent or nonsense). "Promoter Rajendra Nagin Agarwal bought 8,445 sh ₹52.3 L · 47.05%→47.10%";
promoter / director market buys and sells high (▲ / ▼), gifts and inter-se transfers low, outside holders medium (high
for a holding on a 2%+ move or a tracked investor), pledges high ▼. `python -m tracker.disclosures run [--again]`.

**Tomorrow opens at once**: the list is cached per session (and in kv, so a restart doesn't rebuild it); a newer filing or
thesis state rebuilds it in the background; the tick builds the new session's list once after the evening prices.

## FF member tools as benchmarks (since 2026-12-31)

Financially Free's member tools are pulled through one client (`ff_client.py`: cookie file
`data/tracker/ff/cookies.txt`, login kept alive daily) and used as an **answer key**, not as a source of
signals: FF figures are never alert levels. For each tool our own pipeline is fitted on 75 % of FF's
companies (or the first 75 % of its sessions) and scored on the other 25 %, so the tracker can stand on
its own once the membership lapses (31 Dec 2027). Full details and current scores are in
[AGENTS.md](../AGENTS.md).

| Tool | Where it shows | Our own version | Report |
|---|---|---|---|
| Master Tracker (`ff_master.py`) | `#/ff`, company page → Quality tab | business-quality grade (`quality.py`, Screener figures, gates rule): 69 % held out | `data/tracker/evals/quality-validation-<date>.md` |
| Concall (`ff_concall.py`) | `#/concall`: FF's figure where it has one, ours elsewhere, checked against FF | guidance reading (`extract.py` → `concall.py`) | `ff-concall-validation-<date>.md` |
| Order Tracking (`ff_orders.py`) | Order books page, stock Orders tab; FF's companies in a discovery universe (`discovery.py`) | order-book series from filings | `ff-orders-validation-<date>.md` |
| Market Mood (`ff_mood.py`) | Today card, "Whole market" strip | whole-market breadth rebuilt from bhavcopy + NSE market caps | `ff-mood-validation-<date>.md` |

Refits are proposals only; each tool has an `--adopt` step (`python -m tracker ff-mood --adopt`,
`quality --adopt`, `ff-concall --adopt`).

## Companies: results, estimates, bear / base / bull (since 2026-11-02)

The **Companies** page replaces Stocks, Priorities and the per-company notes list (old links still work).
Portfolio · Watchlist & exited · All. One row per company: price, day move and DMA40 / DMA200 position;
revenue bars (reported solid, estimates hatched); the latest period with YoY; next two fiscal years'
revenue and EPS; the order book with its bars and book ÷ revenue; bear / base / bull prices with the
move from today; and the score's action (held) or a watch signal (not held — Consider / Improving /
Wait, from the latest results' tone, the DMA position and the base-case upside). Click a row (or open
the stock's **Financials & estimates** tab) for the model:

- **Screener-style tables**, quarters (half-years for SME companies that report half-yearly) and
  fiscal years: revenue, YoY, EBITDA, margin, PAT, PAT YoY, EPS — eight reported periods, then the
  next eight as estimates (shaded), then the order book per period and the company's own operating
  KPIs from its concall insights (`insights/insights_values.json`: beds, rooms, capacity, utilisation …).
- **History** (`model.py`): the company's Screener file, NSE results XBRL on top (a quarter missing
  from the feed is the year-to-date figure less the next quarter), then the read results filings for
  any gap. NSE's per-company results lists fill each held / watched company's last nine quarters once
  (integrated filings from 2025, the older format before; `financials.backfill_history`).
- **Estimates**: from the valuation memo when there is one, else a rule — revenue from full-year
  guidance (a quarter's or a half's target, or one beyond 2.5× last year, is not used; a company that kept
  fewer than 80% of its checked commitments gets that share of the growth it guides; for an order-book
  company at most 1.3× what its book bills), else the order book at the company's **own billing pace** —
  revenue in the year after each order-book date ÷ that book, the median of the last four readings
  (BHEL ~18%), not the period it states; next year the book is refilled at its recent book-to-bill
  (0.8–1.3×), a book that grew 50%+ in two years bills up to 25% faster as young orders mature, and growth
  is no faster than this year's (20–50%); a memo's revenue ahead of that pace is ignored — else the trend; the rest of the current year never below the year-to-date run-rate; a
  margin target only for the year it names, stepped in from the typical recent margin (one-off
  periods excluded); PAT at the typical EBITDA→PAT conversion; EPS on the share count that agrees
  with the latest reported PAT ÷ EPS; split over periods by the company's seasonality. EBITDA
  excludes exceptional items; a filing keyed in the wrong unit is dropped.
- **Bear / base / bull** (since 2026-11-29, calibrated on a back-test) on next-year EPS:
  - **base P/E** = today's valuation — the multiple the market pays now for the next twelve months' EPS, applied when
    the valued year is reported — drifting 30% of the way to the scorecard (`pe.drift`). The back-test
    (`data/tracker/evals/pe-backtest-2026-11-29.md`: the tracker rebuilt as of Aug 2024 – Feb 2025 with only what it knew
    then, scored on FY26 EPS and 30 Jun 2026 prices) found valuations sticky but pulled ~30% toward fundamentals; capping
    at the scorecard or de-rating on triggers both did worse;
  - the **scorecard** (`pe.py`): the kind of business sets the band (`pe.types`; gpt-4.1 tags each company, with up to
    three segments and their profit share in ~3 years — Sudeep's battery materials, Acutaas's semiconductor chemicals —
    blending their bands); premiums for growth the year after (worth more above 12% ROCE or on existing capacity),
    margin vs the type's norm and direction, ROCE, order cover and **order inflow**, capacity being built, recurring
    revenue, a tailwind confirmed by orders or growth, commitments kept, debt / cash conversion / receivables, size;
  - **bear / bull** prices at the back-test's spread around the base (0.70× / 1.60×; 0.60× bear for cyclicals): about
    1 in 5 outcomes fell below the bear and 1 in 4 rose above the bull; their P/E follows from their earnings (growth
    halved / 1.5×, margin −3 / +2 pts, at most a fifth of the margin);
  - **triggers** (orders below revenue, commitments missed, margin falling) are shown as "Watch" and alerted, not priced.
  EPS at most 3× trailing within two years; no price when earnings are too small or negative. A memo written with the
  scorecard may move its base by ±20%. Cyclical businesses' estimates use a mid-cycle margin (halfway to the 5-year
  median).
- **The daily story test** (`watch.py`, after the evening prices): every held / watched company's bear / base / bull is
  saved in `scenario_history`; an event is raised when a trigger appears, the price closes below its bear (held: high,
  pushed) or above its bull, or the base moves 15%+.
- **The valuation memo** (`valuation.py`) runs your analyst prompt — the commitment & pipeline
  tracker, macro & regulatory transmission, the 3- and 5-year matrix, the risk dashboard (section 4,
  allocation, is left out) — over everything the tracker holds for the company, and returns the
  projections the table uses. Written for every held and watched company once
  (`python -m tracker valuations --all`), then rewritten automatically when new results, a concall
  note, an order-book figure, guidance or a capex fact arrives (2 per tick), or after 120 days; a
  button on the company rewrites it on demand. About ₹3–5 per memo.

**Watchlist & exited.** `watchlist.yaml` holds your list (replaced on 2026-11-02 from the Zerodha
watchlist; the previous one is `watchlist_previous_2026-11-02.yaml`; `group:` keeps Zerodha's group
names, `watch_reason:` your note, which the memo reads). A stock that leaves every Kite account is
recorded as exited (`exits` table, on the next holdings save) and stays watched for a year.

**Alerts that say "look at this".** Strong results (revenue ≥ 15% and PAT ≥ 20% YoY, a profit
turnaround, margin +200 bp on ≥ 10% growth, or ahead of commitments) are high importance — pushed,
titled "Strong …", ▲ in the inbox; a fall is ▼. DMA40 crosses are pushed like DMA200 crosses.

## Concall: guidance raised, cut or kept (since 2026-12-18)

The **Concall** page (between Companies and Orders) shows, for every company, what management guided in each quarter's
call — one block per company with **Sales**, **Margin** and **Profit** rows, across a four-quarter window (← → moves it).
A cell is the quarter of the call (Q2 FY27 = the call after September 2026's results): the range (`18–20%`, `≥13%`,
`~30%`, `+300–400 bps`), what it was given for (EBITDA / PAT / gross / NIM margin; loan book, AUM, volume growth), and a
status against the company's earlier word — **▲ raised**, **▼ lowered**, **= maintained**, **+ new** — compared with the
latest earlier figure for the same metric and target year, else last quarter's figure (a target rolled to the next year).
Tags: *Segment* (only a segment was guided), *Volume*, *derived* (a ₹ Cr target turned into growth over the last
reported year, a CAGR when 2–3 years out), *+N* (more figures that quarter). Hover or click a cell: the quote and its
source (PDF and page), what was said before, the other figures, the quarter's actual revenue / margin / PAT growth and —
once the target year is reported — whether it met the guidance, and the quarter's headline statements.

Current quarter (companies whose latest call is in the window's last quarter) · All quarters · search · ★ shortlist
(kept in the browser) · filters (portfolio / watchlist / tracked, status, verified figures only, rows, segment figures) ·
sort by upgrades, downgrades, latest call, most guidance, name, or any quarter's Sales / Margin / Profit column.

Sources (`concall.py`, read-only, no LLM): the `guidance` table read from transcripts, presentations and results filings
(credit-rating rationales left out); each quarter's guidance lines in `company_notes`; `reports/transcript_analysis.json`
(guidance evolution, forward estimates — also report folders the tracker does not follow); and
`screener-concall-summary-<Mon>-<YYYY>.md` files. A note or report line becomes a figure only when a clause names the metric
and its number, and only for a cell the filings left empty. `/api/t/concall` is rebuilt when any of these change.

## Price zones: hold, add or exit — every 15 minutes (since 2026-11-29)

The **Zones** page (and pushed alerts) answers the question a falling or flying stock raises during the session.
`live.py` reads every held and watched stock every 15 minutes, 09:15–15:35 on trading days — NSE's "stocks traded" list
(last price, volume) and SME board (with the day's open, high, low), NSE's index list (Smallcap 250, Microcap 250, SME
Emerge, Nifty 50), and BSE's quote for BSE-priced stocks; main-board stocks get the day's high and low from BSE for the 12
that matter most (the biggest movers, then those near a level), the rest keep the range of the tracker's own readings.
One reading always lands just after 15:10 (the closing call) and one after 15:30 (the close). `zones.py` then gives each:

- **the zone** — within ±5% of the bear, base or bull case (the levels set when the estimate was made, watch.py's anchor,
  so they don't follow the price down), under the bear or over the bull; alerted on entry, not every day it stays there;
- **the situation** — an intraday break of the 50 / 100 / 200-day average (after five closes above it), a panic-low day
  (7%+ under the previous close on 3× the usual volume, the 50-session median), where the price sits in today's range,
  a blow-off (+8% on 4× volume after a 25% run over the 50-day average or +30% in 20 sessions), the day after one, and the
  market's own move (the median small cap / SME);
- **the verdict** — the back-test's rule, then gpt-4.1 (`llm.client`) on the company's own story: the position, the last
  quarters, order book and orders won, guidance, commitments kept, the company view, filings and deals since the last
  close. Held: Add more · Hold · Wait for the close · Reduce · Exit · Book profits · Sell the rest · Let it run;
  watchlist: Buy · Watch · Wait for the close · Avoid. Every figure the model writes must be one it was given (a line
  with any other figure is dropped). The model is asked only when there is something to weigh — a strong verdict, news
  since the close, or the closing call — and again only when the situation changes; at most 6 a pass, 80 a day.

**The rules come from a back-test** (`python -m tracker zones-backtest` → `data/tracker/evals/zones-backtest-<date>.md`;
the numbers the verdicts quote are in `tracker/zones_stats.json`): 2,483 NSE small, micro and SME stocks, Jan 2024 – Nov
2026, plus the four point-in-time bear / base / bull rebuilds of the P/E back-test.

1. **Before 15:10 a fall is not a decision** — "wait for the close", unless the company's own news explains it. Breaks of the
   200-day average that recovered into the top quarter of the day's range closed above a sale at the break 94% of the time
   the next day (median +4.6%); panic-low days that recovered, 94% (median +6.2%). Those that closed at the low didn't
   bounce (49%; panic lows 20%). After the close, a break alone told nothing about the next 60 sessions against the typical
   small cap.
2. **From 15:10 the range decides.** Upper half → hold. Bottom 30% and 3%+ under the broken average, on the stock's own
   fall (not a market-wide sell-off) → reduce, or sell into the bounce back to the average within ten sessions (60 sessions
   on: −6.5%, 33% higher; in a healthy market −11%, 23% higher). A market-wide sell-off is not the stock's break.
3. **The bear zone with the story intact is where adding paid** — 120 sessions after reaching within 5% of the bear:
   +20.6% median, 72% higher, 70% beat the typical small cap; half reached the base within a year. In tranches, not on a day
   that closes weak, not when results, inflow or commitments broke (`zones.thesis`).
4. **The bull zone and blow-offs are where booking paid** — bull touches: −12% 120 sessions on (44% higher); blow-offs:
   −4.6% after 60 sessions, a typical −17% fall within them; a 5%+ fall the next day: −15% (23% higher). Sell half into
   strength, trail the rest 15% under its peak (the same mean as selling all, with the upside kept). Unless results drove
   the move (+13% after 60 sessions): let it run.
5. **The base case** is informational: the estimate's value a year out — reaching it early is a reason to look.

Replays of the cases behind it (`python -m tracker zones-replay SID YYYY-MM-DD [--held yes] [--ai]`): Merritonix, 25 Nov
2026 — at 11:30 (₹325, −10.8%, 5.6× volume, at its bear case): *wait for the close*; at 15:20 (₹351.7, back to 80% of the
range): *add more* — it closed ₹399 the next day. Yasho — 31 Jul (results, +20%): *let it run*; 18 Aug (₹4,915, +12.7% on 9×
volume, no news, 50% over its 50-day average): *book half*; 19 Aug (−9%): *sell the rest* (₹3,387 by 27 Nov).

`python -m tracker zones [--sid X] [--no-ai]` runs a pass now. Settings under `zones:` (config.py defaults). Decision
support, not an order.

## Local model, government policy, company profiles (since 2026-11-04)

- **Local model** (`localllm.py`): `qwen3.8:27b` under ollama on this Mac (`brew services start ollama`), free, so its
  calls never count against `llm.daily_budget_inr` (logged in `llm_calls` as `local:<model>`, ₹0). It writes company
  profiles, matches policy and names the movers' triggers (one call per tick at most, most time-sensitive first).
  From 5 to 13 Nov 2026 it also reads every live filing a second time (with one worked example), only on weekday
  evenings 17:00–21:00 (`llm_eval.py`, `llm_eval` in config.py), beside `gemma4:26b-a4b`; its lines appear under
  gpt-4.1's on the event, and gpt-5.2 grades all the reads into `data/tracker/evals/<mon>-<d>-eval.md`, then
  `final-eval.md` after 7 evenings. See [../BACKGROUND_JOBS.md](../BACKGROUND_JOBS.md).
- **Priority list** (`priority.py`, `python -m tracker priority`, every day at 21:00): every held and watched stock
  with a results, press release, presentation or concall filing in the last 7 days. The filings' summaries, the
  reported quarters, the cash-flow and debt rows of the results, the order book, capex, guidance, the weight in the
  portfolio and the close against DMA40/50/100/200 are graded by gpt-5.2 (`priority.client`) as a small-cap momentum
  investor: tier 1 (everything improving, price above every average) to 6 (exit). For SME stocks the EBITDA margin,
  net cash and cash from operations weigh most. It writes `data/tracker/priority/<mon>-<d>-priority.md`: invest more,
  start, trim or exit, rotations, then the full list best first.
- **Government policy** (`policy.py`): PIB's release list (all ministries) every 3 hours, 07:00–23:30. Releases from
  the Cabinet and the economic ministries, or whose title names a scheme, outlay, duty, PLI … are read, and the local
  model names the tracked companies the policy can move — positive / negative, how strongly, and through which channel
  (direct, supplier, customer, competitor) — as **Policy** events on those companies (high for a holding with a
  strong link). A release the ministry reposts is matched once. One release is matched per tick.
- **Company profiles** (`profiles.py`): what the company does, how its products are used and which markets its revenue
  depends on — directly and indirectly — with exposure tags; shown as "About the company" on the company page and fed
  to the policy matching. Five a day, least-invested holdings first, then the watchlist; sources are Screener's
  About / Key Points / sector chain plus the tracker's own concall notes, research reports and filing summaries;
  rewritten after 180 days.

## One card for many companies: policy, movers, technicals (since 2026-11-04)

- **Policy** — one card per PIB release: the companies it can move, a row each with impact, strength, channel and
  the reason, most affected first (holdings and direct links first among equals). Pushed only when a holding is hit
  directly, strongly and one way; a proposal or draft is at most "medium".
- **Movers** (`movers.py`) — after the session's prices: held and watched stocks that moved unusually *for them* —
  main board: ≥ 4% and ≥ 2σ of its own 60-session daily moves, or ≥ 3σ, or ≥ 2.5% on ≥ 3× its usual volume; SME: a
  move beyond its last 5 sessions on ≥ 2× their volume, or ≥ 3σ; plus DMA200 / golden / death crosses and phase
  changes. For each, the tracker's own events of the last 36 hours and the day's news headlines (Google News search)
  → the local model names the specific trigger (or "no specific trigger found") and an action (review / watch /
  none). One "Movers" card, at most 20 rows, reasons filled a few per tick. Thresholds under `movers:` in
  `tracker.yaml`.
- **Technicals** — the session's DMA crosses, golden / death crosses, phase changes, 52-week highs / lows and volume
  spikes are one "Technicals" card (a row per company, biggest first) instead of an alert each; each signal stays on
  its company's timeline at low importance. Pushed once, when a holding crossed DMA200 or had a golden / death cross.
- Each card also appears on the timeline of every company it lists.

**Order book between disclosures.** The order book is the last figure the company disclosed; the Order books page
now adds the dated orders won since (each counted once) as a running estimate — "≈ ₹1,706 Cr incl. +₹131.6 Cr
since" — and "Last updated" follows the latest of the two. A company with orders but no order book on record (never
disclosed, or its figure not found in the PDF — E2E, Jyoti Structures) still gets a row (since 2026-11-29): "not
disclosed · +₹136 Cr won in 1Y", the dated orders of the last year each counted once, linked to them on Orders. An
order filing's NSE / BSE / XBRL copies are one order there too (one row per filing, the read one when there is a
read). An order filing counts as "filed again" only when its
orders' values match the earlier filing's; an order win's title carries its value and customer once read, and its
importance follows its size (≥ 5% of TTM revenue or ≥ ₹100 Cr → high).

## Missed updates, BSE-only stocks, daily Kite save (since 2026-11-02)

- **Catch-up.** The NSE RSS feeds keep only the latest items, so filings made while the laptop slept
  were lost. `feeds.catch_up` reads NSE's date-range APIs (announcements and integrated results
  filings, main board and SME, plus SAST Reg 29 stake changes) from the last sync to now — every 30
  minutes and on the first tick after a gap (up to 14 days back). Items are matched by attachment URL,
  so nothing is stored twice; a filing stored while its company wasn't tracked becomes an event once it
  is (e.g. added to the watchlist). Insider (PIT) and pledge filings still come only from the RSS.
- **BSE-only stocks** come through Screener in the dedicated Chrome profile (BSE's own API refuses
  automated clients, and the tracker doesn't disguise itself): checked every 45 minutes on the
  company's board-meeting day and the day after (the date its own intimation gives), every 3 hours in
  results season, else every 12 hours. A new period column in Screener's results table becomes a
  results event at once; the BSE PDFs are then read like NSE filings. The Chrome profile is started
  when it isn't running (your own Chrome is left alone). Caps: 300 page loads a day, 9 s apart, paused
  for the day at the first sign of a block.
- **Daily Kite save** for ZV3899, WN5759 and CQN676: weekdays 16:00, then every 30 minutes until
  21:00, until each account has saved today's holdings and written its daily report
  (`bash scripts/kite_daily_schedule.sh install|status|logs`). Skipped on NSE market holidays
  (the holiday calendar is fetched once and cached for the year). An account whose token expired gets the
  Kite login page opened in your browser — you sign in; nothing here sees your password. An account
  without `KITE_API_KEY_<ID>` / `KITE_API_SECRET_<ID>` in `.env` gets one notification a day.

**LLM budget.** `llm.daily_budget_inr` in `tracker.yaml` (now ₹10,000); the next tick reads it.

**Old transcripts.** `python -m tracker transcripts` shows how many are read; `--trash` moves the read
ones to the macOS Trash after asking (unread ones never move). Moved files are listed in
`transcripts/.archived.json`, so the concall fetcher doesn't download them again, and its own pruning
now moves files to the Trash — skipping any the tracker hasn't read — instead of deleting them.

## One company, one row · results that arrive · what a filing says (since 2026-11-28)

- **One company, one stock row** (`identity.py`). A company could reach the tracker as its NSE symbol and as its BSE
  code — Knowledge Marine was KMEW (watchlist, NSE master of 11 Oct still on the pre-split ISIN INE0CJD01029) and
  543273 (the Kite holding, new ISIN INE0CJD01037), each with its own events, results and profile; SMT and FUSIONCX
  (new listings the stale master didn't know) were BSE codes only. Now: the NSE master is refreshed every day
  (`refdata` job, then a universe sync); `universe.resolve` pairs a one-exchange match with the same issuer on the
  other exchange (the ISIN's issuer part `INE0CJD01`, or the same ticker and name); `upsert_stock` never adds a company
  already tracked under its other code; and any two rows that are one company are merged into the NSE symbol (every
  table re-pointed, collisions resolved, duplicate events and orders dropped, the old sid and ISIN kept in
  `stock_aliases` so old links and filings still land). A move from one sid to the other is no longer an "exit".
  The research folder is the one that holds the research (TECHERA-SM over a thin TECHERA, ACLD over 544213, INFLAME
  over 541083 …), and a newly linked folder's old shareholding quarters are history, not alerts.
- **Results that arrive** (`financials.py`). A results XBRL that NSE hadn't published yet (HTTP 404 at the first try)
  is retried — 20 min, 1 h, 3 h, 8 h, 1 day, 2 days, alternating the .com / .in archive hosts — instead of being
  written off (22 quarters were). The history back-fill (v2, every tracked stock once more) takes one filing per
  quarter on the basis of the company's latest filing (EIMCOELECO files standalone only since FY25 but was held to its
  last consolidated quarter, Mar 2024). A quarter filed only inside a half-year total ("Half yearly" XBRL: BALUFORGE,
  DEEPAKFERT, GUJAPOLLO …) is derived — Q2 = H1 − Q1, Q4 = FY − 9M, H2 = FY − H1 — and stored marked `#derived`.
  A **reconciliation** job (`reconcile`) re-reads NSE's per-company results list for any tracked stock whose latest
  due quarter / half-year is still missing: daily before the filing deadline, twice a day after it, three stocks a
  tick, for 120 days. SMEs are half-yearly unless their two latest periods are quarters. A Screener header split
  over lines is read whole (COSMICCRF, PATELCHEM); an XBRL keyed in the wrong unit no longer blanks the period the
  results PDF read can fill (RADIOWALLA); a calendar-year company's "Q3" is not a future quarter (RAIN). Companies
  that trade on NSE but file only with BSE (KIRLFER, WPIL, BPLPHARMA, DHABRIYA, FREDUN, ECORECO) go through the BSE
  fallback, and their BSE PDFs are read; a Chrome hiccup pauses the fallback for 2 hours, not the whole day.
- **What a filing says** (`reg30.py`, `extract.brief`). Order filings are read from SEBI's standard Reg 30 annexure
  (name of the entity awarding, nature, domestic / international, period of execution, broad consideration) and the
  cover letter, or from NSE's REG30 XBRL twin — value in ₹ Cr (the company's own rupee figure over a converted USD
  one), duration, customer — with no LLM call: *"₹136 Cr (USD 14.63 Mn) order over 36 months from AI foundation
  model developer (international) — provision of GPU cloud computing and related services"*, titled
  "Order win ₹136 Cr · AI foundation model developer". Short filings the keyword gate used to drop (press releases,
  acquisitions, fund raising, ratings, litigation, management changes, analyst meets) get a one-line brief: a
  headline in the title and one sentence with every figure in the detail, each figure checked against the filing.
  The NSE PDF, its .in twin, the BSE copy and the XBRL copy of one filing are **one event** — the others are copies
  on it (no alert, no order row, no second read) — and a filing that only intimates carries the figures of the filing
  filed next to it ("… (figures from the filing at 18:27)"). An event created more than three days ago, or a filing
  dated more than three days back, never alerts, whatever re-reads it later.
- **One file, one read — within one company** (`documents.fold_twins`, since 2026-11-29). The same PDF bytes under
  another link are read once, but only as the same company's: two companies filing one file (a joint scheme, a group
  press release) each read it, and `feeds.mark_copy` never makes one company's event a copy of another's. Files read
  twice before that check existed — a research folder's transcript saved under `ppt/` and `transcripts/`, or under two
  months' names (E2ERAIL, AEQUS, HFCL, KMEW, QPOWER … 44 files), and duplicates still holding their own read's rows —
  become one document. The copy kept is a read one, a duplicate an earlier rule set aside included: the one dated
  nearest the date the PDF prints ("Date: 31.10.2026", "31st October, 2026"; a re-saved or misdated copy loses —
  Texel's results filed 31 Oct, not Screener's 30 Sep; KAYNES's Q2 results, not its copy filed as an acquisition), then
  the presentation over a transcript-labelled copy of it, then the read that stored most. The other read's rows are
  matched one by one: an order of the same value, an order-book figure of the same scope, guidance of the same period,
  scope and range, a fact of the same section and value (or the same point reworded), the same commitment — dropped,
  the better-checked of the two kept; anything only it found moves to the kept document (KMEW's two port orders,
  MATRIMONY's H2 FY27 guidance). Its events become copies of the kept read's, or point at the kept document; a
  transcripts/ file whose copy was read counts as read. Part of `insights-backfill`.
- **XBRL-only filings** (`xbrl_notes.py`, since 2026-11-29). Many disclosures reach NSE's feed only as XBRL — change in
  directors / KMP / auditors, regulatory actions and fines, allotments and preferential issues, analyst meets and call
  recordings, acquisitions / incorporations / mergers / sales, AGM / EGM / postal-ballot notices, buybacks,
  agreements, trading-window closures, para-B events (approvals, guarantees, production start, capacity, ESOP
  grants). Their fields give the line, no LLM: *"Suresh Narayan appointed Chief Financial Officer; RM Subramanian
  ceases as Chief Financial Officer — Professional Opportunity"*, *"Fine of ₹28.9 lakh by BSE, National Stock Exchange
  of India for Quarter ending 30.09.2026 — …"*, *"Allots 4,750 NCDs at INR 1,00,000 per NCD (at par) — ₹47.5 Cr"*.
  The XBRL becomes the copy of its PDF when the PDF is of the kind's type or about its topic **and** names what the
  XBRL names (the person, the share count, the target, the meeting date) within a day; a PDF that said nothing but
  the exchange's line takes the XBRL's line; an XBRL that an earlier rule had made the copy of an unrelated PDF (a CFO
  change on a results press release) stands on its own again. An XBRL waits 30 minutes for its PDF before it stands
  as its own event, so a filing alerts once. Files are cached in `data/tracker/raw/xbrl`.
- **Back-fill**: `python -m tracker insights-backfill --since 2026-10-01` (copies, order values, re-queue; the briefs
  then go through the document queue after live filings), `python -m tracker xbrl-notes --since 2026-10-01` (the
  XBRL-only filings) and `python -m tracker repair-financials` (derived quarters, merge tidy-up).

## Order books, orders, priorities (phase 2)

- **Order books** — every tracked stock with an order book on record, and those with orders won in the last
  year but no order book (their orders' total instead): growth over 3M / 6M / 1Y
  (latest figure vs one at least that far back — "—" when there is none), order book,
  revenue (TTM, source named), book/revenue, market cap, history sparkline. Click a sparkline
  for the quarterly history with the sentence each figure came from and a link to its PDF page.
- **Orders** — by company (orders as % of revenue over 3M / 6M / 1Y, expandable to each order:
  customer, type, value, duration, annual value) or as a chronological feed.
- **Priorities** — expected revenue for the next twelve months (from guidance, else the order
  book at the company's own billing pace, else the trailing trend), forward EPS and P/E, and a
  rule-based Add / Hold / Trim / Exit / Watch with its reasons. Weights live in `tracker.yaml`;
  a note with add / reduce / exit overrides the action. Decision support, not an order.

**What a filing turns into (since 2026-10-20).** A tracked company's filing that goes to the LLM
first appears at low importance; after the read (usually within the same 3-minute tick) its event
carries a 3–5 line summary — numbers first — and its real importance, so the inbox gets one informative
alert instead of "Results filed".

- **Results:** one event per company per quarter, however many filings arrive (results PDF, press
  release, standalone and consolidated XBRL, newspaper extract). The headline uses the company's own
  numbers with YoY / QoQ; the summary covers margins, profit and anything unusual (one-offs, other-income
  or tax swings), and checks the quarter against what management committed to earlier — only commitments
  actually on record; with none, no "ahead / behind" verdict. EBITDA from a results PDF is computed from
  the printed P&L lines (PBT − exceptional items + finance cost + depreciation − other income, the same
  basis as the XBRL path), never the model's own figure; the YoY change in basis points comes from the
  year-ago quarter's printed lines. Summary lines that only say what a filing lacks ("no order book
  disclosed") are dropped. If the headline's quote isn't found word-for-word in the PDF, the event says so.
  NSE's XBRL figures are added as a labelled cross-check. A revision or correction gets its own event. The
  bare "Results filed" RSS item and XBRL copies of PDF announcements stay at low importance.
- **Concall transcripts and presentations:** summary on the event, plus a quarterly note (business,
  guidance with numbers, commitments and by when, triggers, tailwinds and policy, risks, tone) and a
  check of every open commitment (delivered / partly / missed / pending / changed).
- **Guidance events** list only guidance with numbers ("FY27 revenue growth 55–60%; FY27 EBITDA margin
  35–40%"); direction-only remarks stay in the summary.
- **Notes → Company notes:** one row per company; open it for the last four quarters (oldest → newest)
  and the latest view as the last column — what the company does, sector drivers and policies, the
  story and when it should play out, triggers with status, what to watch, delivery record, trend. For
  the past it is condensed once from the reports the earlier workflows wrote (only quarters those
  reports cover); afterwards each new transcript or results filing updates it. Also on the stock page
  under "Concall & outlook". Until every tracked company has its notes, each tick spends its LLM time on
  them before reading old PDFs (both share the back-fill cap); a company whose condensing call fails is
  retried on later days, three times at most.

**What the LLM is allowed to do.** Only `documents.py`/`extract.py` call it, only for new or
unread PDFs of tracked stocks, only on pages whose keywords matter, at most once per PDF (the
response is cached by file hash), plus small calls that condense notes, within `llm.daily_budget_inr`
(₹1,000 a day; back-fill of old PDFs and old reports capped at 60% of it, so new filings always have room).
Each call times out after `llm.request_timeout_s` (120 s, one retry), so a stalled request can't hold a
tick. Every call is logged and the Status page shows today's tokens and ₹ estimate. Every
extracted figure is checked against the PDF text: ✓ verbatim, ≈ approximate (near match, or
number and term on the same slide), ✗ not found — the last are kept but never plotted or scored.
An order-book figure whose quote never says "order book" (bids, inflow, revenue) is rejected.

**What the LLM reads (since 2026-11-04, `layout.py`).** The model never gets the PDF or its link — only page
text. Scanned pages (a page-sized image whose only text is the scanner's invisible OCR layer, or none) are OCR'd
again locally with tesseract at 300 dpi (`brew install tesseract`; ~2 s a page, no LLM cost); the scanner's layer
used to turn tables into column-by-column number lists with "I 8,899.76"-style misreads, and the model mixed up
quarters and the standalone and consolidated statements (AEROENTER Q2 FY27). Table pages are rebuilt one row per
line, every figure under its column (`Revenue from operations | 24,990.49 | 18,899.76 | 17,234.97 | …`).

**Number check (`numcheck.py`, no LLM).** Before a read is stored, every figure in its summary lines, headline,
anomalies and results numbers is looked up in the statement tables: the row that holds a ₹ figure gives its
year-ago and previous-quarter figures, so YoY / QoQ %, "7.7x", "from ₹z Cr" and up/down are recomputed; a figure
named for revenue, PAT, EPS, PBT or other income that no row holds is replaced by the statement's (consolidated
when the read is). The statement's arithmetic (revenue + other income = total income, …) and NSE's stored XBRL
quarters confirm the columns. A line whose figure the filing doesn't contain is dropped and the summary says
"check the PDF". A later read whose numbers were table-checked replaces an earlier one that wasn't.

## Alerts

Every detected item is an *event*. New events at **medium+** go to the dashboard inbox;
**high** ones are pushed as macOS notifications (more than 4 at once → one summary;
held during quiet hours 23:00–07:00). Severity is importance, not direction — the ▲/▼ glyph
shows whether the event is positive or negative. Thresholds live in `tracker.yaml`.

High by default: DMA200 crosses, golden/death cross, order wins ≥ 5% of TTM revenue (or
≥ ₹100 Cr), equity fund raising, SAST Reg 29, pledges, auditor/KMP resignations, rating
downgrades, promoter holding moves ≥ 1 pp, tracked investors entering/exiting, promoter or
tracked-investor bulk deals, institutional deals ≥ ₹10 Cr, and your note's entry/target/stop
levels being reached.

## CLI

```
python -m tracker init           # exchange master data + universe
python -m tracker prices         # bhavcopy back-fill / daily load (+ corporate actions)
python -m tracker signals        # indicators, phases, technical events, note levels
python -m tracker feeds          # NSE filing feeds
python -m tracker deals          # bulk / block deals
python -m tracker shareholding   # Screener shareholding history
python -m tracker notes          # re-index notes/ and the universe
python -m tracker alerts         # inbox + notifications
python -m tracker tick [--force] # one scheduler pass (what the LaunchAgent runs; --force polls every feed)
python -m tracker docs [--seconds 600] [--no-llm]   # filings → PDFs → extraction, within the budget
python -m tracker results        # quarterly numbers from NSE results XBRL
python -m tracker bse            # due BSE-only companies via Screener (starts the Chrome debug profile)
python -m tracker valuations [--all] [--sid X] [--workers 4]   # valuation memos (stale ones, or every company)
python -m tracker kite-daily [--force]   # save today's holdings for every Kite account (the 16:00 job)
python -m tracker transcripts [--trash]  # old transcripts: read or not; move the read ones to the Trash
python -m tracker insights-backfill [--since 2026-10-01]   # past filings: one event per filing, order values, briefs queued
python -m tracker xbrl-notes [--since 2026-10-01]   # XBRL-only filings: a line from their fields (the tick does the last 3 days)
python -m tracker repair-financials   # derived quarters (Q2 = H1 − Q1 …), tidy merged duplicate stocks
python -m tracker zones [--sid X] [--no-ai]   # price zones now: readings (market hours), zone, rule and AI verdict
python -m tracker zones-replay SID DAY [--held yes] [--ai]   # what the zones would have said on a past day
python -m tracker zones-backtest [--force]   # the back-test behind the zone rules → data/tracker/evals/
python -m tracker breadth [--grid]   # holdings' breadth regime (Deploy / Hold / Hold cash) and its 12-month back-test
python -m tracker breakouts [--backtest]   # the Today breakout card as text / its back-test → tracker/breakouts_stats.json
python -m tracker.allocation show | feedback "…" | milestone N   # paper test run 2: today's calls, your feedback, a milestone report
python -m tracker portfolio-history [--rebuild]   # your real portfolio from the tradebooks + daily Kite saves; reconciliation
python -m tracker.agent.evening run [--force] | status   # the evening agent now (what 21:00–23:30 runs)
python -m tracker.agent.brain run [--variant A|B]       # tonight's brief(s) only
python -m tracker.agent.observe card SID | snapshot | changes   # the L1–L4 card, all cards, today's changes
python -m tracker.agent.external videos | add URL | investors | status
python -m tracker.agent.memory lesson "…" [--sid X] | scorecard
python -m tracker.agent.brain local --d D | judge [--d D]   # the local-model twins / the blind judge
python -m tracker.agent.knowledge refresh | core | consult SID   # the philosophy consultant
python -m tracker.agent.learn outcomes | stats | postmortems | postmortem SID --from D --to D
python -m tracker.disclosures run [--again] | show EVENT_ID     # insider / SAST / pledge filings in plain words
python -m tracker status
python -m tracker serve [--no-poll]   # dashboard (also mounts the old workflow launcher at /legacy)
```

## Code map

| Module | Role |
|---|---|
| `refdata.py` | NSE mainboard + Emerge lists, BSE scrip master |
| `universe.py` | holdings ∪ watchlist ∪ notes → resolved stocks (ISIN, NSE symbol, BSE code, research folder) |
| `identity.py` | one company, one row: duplicate detection, merge into the canonical sid, aliases (old sid / ISIN) |
| `reg30.py` | order facts from SEBI's Reg 30 annexure, the cover letter and NSE's REG30 XBRL; the one-line order summary |
| `xbrl_notes.py` | XBRL-only filings (management change, regulatory action, allotment, meet, acquisition, notices …): one line from the fields; the XBRL joins its PDF |
| `insights_backfill.py` | one-off: past filings get copies grouped, order values and briefs |
| `prices.py`, `corpactions.py` | bhavcopy download/cache/load; split/bonus-adjusted series |
| `technicals.py` | indicators, phase rule, crossover events |
| `feeds.py`, `classify.py` | NSE RSS polling, company matching, filing taxonomy, ₹ value extraction |
| `deals.py`, `shareholding.py` | bulk/block deals with client tagging; quarterly holding history |
| `notes.py` | notes parsing, stance + price levels, level alerts |
| `research.py` | reads existing LLM reports for the stock page |
| `alerts.py` | inbox + macOS notifications |
| `jobs.prune_events` | events whose data already lives in its own table move to `events_archive` after 7 days (in the signals job) |
| `jobs.py`, `scheduler.py`, `__main__.py` | orchestration, tick lock, due-feed cadence, server poll loop, LaunchAgent control, CLI |
| `holders.py` | named holders from NSE SHP XBRL and Screener; anchor / tracked-investor events |
| `financials.py` | NSE results XBRL → quarterly revenue, EBITDA, PAT, EPS |
| `documents.py`, `extract.py` | filing PDFs → relevant pages → LLM extraction (summary, figures, results review, quarter note) with quote checks; insights back-fill |
| `layout.py`, `numcheck.py` | page text with tables as rows (local tesseract OCR for scanned pages); every AI figure checked and fixed against the statement |
| `localllm.py`, `policy.py`, `profiles.py` | the local model (ollama); PIB policy → companies it can move; company profiles (what it does, end-markets) |
| `movers.py` | the session's unusual moves among held and watched stocks, with the trigger (tracker events + news) |
| `live.py`, `zones.py`, `api_zones.py` | 15-minute readings in market hours; price zones, the back-tested rule and the gpt-4.1 verdict; the Zones page API |
| `zones_backtest.py` | the back-test behind the zone rules (panel with SME boards, breaks, panic lows, blow-offs, bear / bull touches) |
| `results.py` | one results record and event per company per quarter (company numbers + NSE XBRL cross-check) |
| `company_notes.py` | quarterly notes, commitment checks, the company view; back-fill from earlier reports |
| `metrics.py`, `score.py` | order-book series and growth, revenue / market cap, forward estimates, Add/Reduce score |
| `bse_fallback.py` | BSE-only stocks via Screener (Chrome session) + BSE PDFs |
| `intraday.py`, `intraday_reader.py` | intraday paper test; the reader holds readings in memory through a database lock and puts a hard deadline on NSE calls |
| `agent/` | evening agent: observation cards, the two brief designs, video notes, judge, learning from the price |
| `ff_client.py`, `ff_master.py`, `ff_concall.py`, `ff_orders.py`, `ff_mood.py` | FF member tools: shared access, pulls, tables, board figures |
| `quality.py`, `quality_validate.py`, `quality_models.py`, `quality_ai.py` | our business-quality grade, its validation against FF, other model kinds, the AI grader experiment |
| `ff_orders_validate.py`, `ff_mood_validate.py`, `discovery.py` | validation of our order books and market mood against FF; FF's companies as a discovery universe |
| `api.py`, `api_orders.py`, `server.py`, `web/` | dashboard API and UI (`orders.js`, `priorities.js`, `status.js` are phase 2) |

## Known gaps

- **BSE-only stocks** (29 today) get filings only through the Screener fallback, which needs the
  Chrome debug session (`scripts/launch_chrome_debug.sh`); BSE's announcement API refuses
  non-browser clients (HTTP 403). Without the session they still get prices and technicals.
- **Order-book history** starts thin: it fills as the ~700 PDFs already on disk are read within
  the daily budget (about two to three weeks) and as new filings arrive.
- **Financials** for growth and margins still come from the Screener files until a stock has
  eight quarters of NSE results XBRL.
- NSE's RSS feeds are rolling windows. Filings published while the Mac is asleep for long
  stretches can be missed; bulk/block deals for a missed evening are not recoverable
  (NSE only publishes the latest day).
- SAST / pledge items name the party but not the direction or size — those are inside the
  attached PDF (next phase).
- Concall insights are only as fresh as the last `transcript_analysis` run.
