# Project Notes

## Branches (since 1 Jan 2027)
- One working branch, `main` (local; GitHub's `main` is still the unrelated "Initial commit" until the first
  `git push --force-with-lease origin main`, which waits until the repo is private). Everything that runs was merged into
  it on 1 Jan 2027 (README "Branches"). Do new work on a short-lived branch in its own worktree and merge it back once
  tested; the tick runs this checkout's files, so `main` here is what runs. `swing-trend-research` stays unmerged (negative
  back-test that would change the live swing engine).
- Back-test and forward-test reports are kept in git (the owner wants them for presentations later): never delete them;
  a new back-test writes its report under `data/tracker/evals/` (tracked by `data/tracker/.gitignore`) and gets committed.

## Running the tracker (Python environment)
- The tracker runs from the conda env `equity-assistant` (Python 3.11, has fastapi).
  As of 2026-12-19 the conda env is the ONLY environment the repo needs: yt-dlp is
  installed in it, `tracker/videonotes.py` resolves yt-dlp dynamically (interpreter
  dir → `.venv` → PATH), and the swing LaunchAgent runs the conda python
  (`scripts/swing_schedule.sh`: `SWING_PYTHON` > `TRACKER_PYTHON` > conda env).
  The old repo `.venv` (Python 3.9) is a leftover, kept only as a yt-dlp fallback —
  do not rely on it; a `conda()` wrapper in `~/.zshrc` auto-deactivates any active
  virtualenv before `conda activate`, so plain `conda activate equity-assistant`
  works even in IDE terminals that auto-activate `.venv`.
- Bulletproof: always launch by absolute path, no activation needed:
  `/Users/pradeep.bansal1/miniconda3/envs/equity-assistant/bin/python -m tracker serve`
- The launchd job (`com.equity-assistant.tracker`) uses this same absolute path.

## Financially Free (FF) YouTube transcript pipeline
- Members-only videos from the "Financially Free™" channel are archived as
  translated notes in `data/ff-notes/` (one file per video, named after the
  companies discussed; see `data/ff-notes/index.md`).
- URLs are appended to `data/ff-notes/video_urls.txt` (one per line, always at
  the end); the processing cursor (`last_processed_url`) lives in
  `data/ff-notes/_manifest.json` — never reprocess URLs already in the manifest.
- Access requires cookies: `yt-dlp --cookies <cookies.txt>` (Netscape format,
  kept at `data/ff-notes/cookies.txt`, gitignored — never print or commit it).
- Video/audio streams return HTTP 403 (YouTube SABR experiment) — expected and
  harmless; only subtitles are needed. Success check = subtitle file exists.
- Captions are Hindi auto-generated (ASR). Working recipe:
  `yt-dlp --cookies data/ff-notes/cookies.txt --skip-download --write-auto-subs --sub-langs "hi-orig,hi.*" --sub-format json3 -o "out/%(id)s.%(ext)s" <url>`
  (`hi-orig` = original ASR track; `hi` may be auto-translated).
- json3 parsing: text in `events[].segs[].utf8`, timing in `events[].tStartMs`.
  Example parser output: `notes/kitex_mama_earth_steel_strip_wheel_transcript.txt`.
- yt-dlp is installed in the conda env `equity-assistant`.
- Full prompt for running this bulk job in Claude Code:
  `data/ff-notes/CLAUDE_CODE_PROMPT.md`.
- Each processed FF video yields: full note `data/ff-notes/<date>-<slug>.md`, a condensed
  tracker note `notes/<date>-ff-<slug>.md` (`$SYMBOL` lines; the tracker's Companies page
  Notes section aggregates by symbol, so same-company notes accumulate automatically; run
  `python -m tracker notes` to re-index), and generic method videos also go to
  `data/ff-notes/knowledge/`. Cursor is line 127 (lines 110-127 done 2026-12-18; two
  videos, MMJjlTCY1TI and EtrSpba_mRs, are `members-locked` for the current membership level).
- Video link → notes automation: `python -m tracker video-notes add|list|show|approve|reject`
  (code `tracker/videonotes.py`, schedule `scripts/video_notes_schedule.sh install`). Drafts sit in
  `notes/_inbox/` (ignored by the tracker) until approved; UNRESOLVED(name) lines must be fixed first.

## Market breadth (Today page, right column)
- `tracker/breadth.py` → `/api/t/market` → `tracker/web/market.js` (`MarketCard`, above Trend phases).
  Regime = % of held stocks above their own DMA50: ≥60% Deploy, ≤40% Hold cash, else Hold (2-session confirm);
  washout = ≥80% of holdings red. Cached in kv `market_breadth`, refreshed by the `signals` job (≈7 s for 168 stocks).
- Back-test / threshold grid: `python -m tracker breadth --grid`; tests `python -m unittest tests.test_breadth`.
- Full suite: `python -m unittest discover -s tests` (one long-standing "unexpected success" makes it report FAILED).

## Real portfolio history (Today card, top panel)
- `tracker/portfolio_history.py`: Zerodha tradebooks in `data/tracker/tradebook/tradebook-<ACCT>-EQ.csv` (git-ignored; keep
  them — a rebuild needs them) + the 16:00 Kite save (`portfolio/<acct>/holdings/`, which now also writes `trades/<date>.csv`).
  Kite's saved `quantity` leaves out the previous session's buys (T1) and already has the day's sells off.
- Tables `pf_daily` (account + 'ALL'), `pf_positions`, `pf_quotes`; rebuilt by the signals job only when inputs change.
  `python -m tracker portfolio-history [--rebuild]`; tests `python -m unittest tests.test_portfolio_history`.
- CQN676 (HUF) got its own Kite keys on 2026-12-19 (`KITE_API_KEY_CQN676` / `KITE_API_SECRET_CQN676` in `.env`):
  the 16:00 job saves its holdings like the other accounts. A CNC buy still shows quantity 0 in Kite until it
  settles (T+1), so a Friday buy appears in Monday's save.
- ETFs (GOLDIETF, SILVERIETF, NIFTYBEES …) are not in the equity bhavcopy cache, so they're left out (listed as "unpriced").

## Breakouts (Today page, right column, under the intraday paper test)
- `tracker/breakouts.py` → `/api/t/breakouts` → `tracker/web/breakouts.js` (`BreakoutCard`). Followed stocks
  (held/watch/exited/notes, or a sold holdings row) not held or under 0.5% weight; signal = +5% close, 5× 50-day median
  traded value, ₹5 cr+ day, high over the 120-session high with the close within 2%. Cached in kv `breakouts`
  (+ `breakouts_levels` for the live check), refreshed by the `signals` job; live alerts from `intraday_reader.py`
  (event type `breakout_live`, severity high, once per stock per day).
- Back-test: `python -m tracker breakouts --backtest` → `tracker/breakouts_stats.json` (uses `swing.data.build()`, the
  NSE panel since Jan 2024; ~10 s when a new bhavcopy day forces a rebuild). Finding (19 Dec 2026): edge only in
  followed stocks (+3.0% avg / 20 sessions, n=374); not-followed breakouts and "spikes from lower down" lose; the day
  after a breakout is not a day trade. Tests: `python -m unittest tests.test_breakouts`.
- Intraday paper test: split/bonus ex-dates are adjusted via `corp_actions` (`intraday.ex_date_adjust`); CHOICEIN
  (18 Dec) and SPAL (10 Dec) were phantom trades, days re-finalized with `python -m tracker.intraday finalize <d> --force`.


## Paper test: allocation agent, run 2 (started at the 18 Dec 2026 close, 30 sessions)
- `tracker/allocation.py` (the `alloc` job, once a session after the close). Run 1 (2 sessions) is archived in
  `alloc_*_run1` tables and `data/tracker/alloc/run1/`.
- Rules: the original A1–A4 / T1 / X1 / W1 / R1–R2 plus the rotation back-test's X2 / H2 / T2 / A5 / E1
  (`data/tracker/evals/rotation-backtest-2026-12-18.md`); every order is reviewed by gpt-4.1 with the company's latest
  updates + last 15 sessions (follow / reduce / skip). Books: agent (reviewed), rules (rules only), frozen.
- Reports `data/tracker/alloc/day-<date>.md`; milestones after sessions 10 / 20 / 30 → `milestone-N.md` + macOS
  notification. Milestone check-in with the user: read the milestone report, give feedback on the rules and the review,
  record the user's points with `python -m tracker.allocation feedback "…"` (later reviews read them); parameter changes
  only after that conversation (`auto_adopt` off). `python -m tracker.allocation show` = today's calls + session count.

## Evening agent and observations (since 2026-12-19; `tracker/agent/`, README "Evening brief and observations")
- Owner's rule: observations in four levels (L1 facts → L2 numbers → L3 by when → L4 valuation), never buy/sell advice.
  `observe.py` builds the card (rules); `brain.py` writes the brief in two designs, A (pipeline) and B (tool-calling
  agent), forward-tested side by side from 19 Dec 2026 for 22, then 44 sessions (`memory.scorecard`, milestone reports in
  `data/tracker/agent/`); then keep one via `agent.variants`. Both drop lines with figures no tool returned.
- LaunchAgent `com.equity-assistant.evening-agent` (`scripts/evening_agent_schedule.sh install|status|logs`): daily
  21:00–23:30 every 10 min until done; log `data/tracker/logs/agent.log`. It replaced the video-notes pop-ups.
- Videos from Financially Free + Weekend Investing are found and processed automatically (`external.py`, auto-approve,
  unresolved company lines held back in `video_insights.held_back`); FF videos are appended to `video_urls.txt` and the
  manifest cursor moves. The worker takes the local-model lock (`data/tracker/localllm.lock`).
- Company names from video ASR (since 1 Jan 2027, `videonotes.name_candidates` / `_pick`): an exact-name miss is matched
  by spelling (same letters without spaces, 2+ words = taken as is) or by gpt-4.1 over ≤ 6 close spellings with what the
  speaker said and the video's other companies ("Sambhav Steel" → SAMBHV, "Kens" → KAYNES); "sure" only, never a foreign
  name (`FOREIGN_RE`: US-listed, Nasdaq, $ bn caps …). Held-back lines of processed videos: `python -m tracker.agent.external
  reresolve [--since D] [--dry]` (from the cached extraction; adds lines to the video's note; run it under `jobs.tick_lock`
  when the server tick is busy). Tests `python -m unittest tests.test_video_names`.
- Video notes feed the valuation memo: `valuation.video_lines` (last 180 days, as the channel's reading, block "WHAT
  INVESTING CHANNELS SAID") and `stale()` → "new video note" when a video note (≤ 60 days old) is newer than the memo.
- `tracker/disclosures.py` rewrites insider / SAST / pledge events in plain words inside the tick (before alerts).
- Tests: `python -m unittest tests.test_agent`.
- Since 20 Dec 2026: local-model twins (A-local / B-local, status `shadow`, blind gpt-5.2 judge in `agent_judgements`),
  B's `left_out` critique of A, the philosophy consultant (`tracker/agent/knowledge.py`, principles from
  `data/ff-notes/knowledge/**` and `data/video-notes/*/knowledge/**`), house evidence (`tracker/agent/house_evidence.md` —
  update it when a back-test changes a finding), signal tags scored against the price + post-mortems every 10 sessions
  (`tracker/agent/learn.py`), useful / noise on every event (`event_ratings`).

## FF Master Tracker (page `#/ff` + company page → "Quality" tab; since 31 Dec 2026)
- `tracker/ff_master.py` pulls FF's members' Master Tracker (mastertracker.financiallyfree.in `/api/stocks/tracked` +
  `/api/valuation/fy-targets`) once a week in the tick (`jobs.ff_master_job`), only when the member cookie file
  `data/tracker/ff/cookies.txt` exists (Netscape export for financiallyfree.in only; re-export when the event
  "FF Master Tracker: login needed" shows). Raw JSON snapshots also land in `data/tracker/ff/` — member data, git-ignored.
- Tables `ff_mt_stocks` / `ff_mt_quarters` / `ff_mt_targets` / `ff_mt_quality_log`. Labels are FF's own (quality
  good/moderate/poor = FF's AI grade from ROCE, growth, stability, debt, cash flow; quarter green/white/red = beat/neutral/missed
  guidance; white also covers "no guidance to judge"). The tracker computes the CAGR to each target (to 31 Mar of its FY, matches FF's column within ~0.1 pt) and the
  V-score (base CAGR in 5-pt bands). FF prices are never alert levels.
- `python -m tracker ff-master [--fetch | --file DIR]`; tests `python -m unittest tests.test_ff_master`; API `/api/t/quality/<sid>` (our grade + FF view, `tracker/web/ff.js`).
- `#/ff` (nav "FF", `tracker/web/ff_list.js`, API `/api/t/ff` → `ff_master.table`): all ~221 FF stocks in FF's two views —
  Tracker (status, stars, last four quarter calls, key trigger) and Valuation (base/bull/bear target, CAGR, V-score) — with
  FF's grade next to ours, filters All / Followed / Held, and the weekly re-check history. Unfollowed stocks are priced from
  the cached bhavcopy.
- Shared FF access for every FF tool: `tracker/ff_client.py` (`opener()`, `get(op, base, path)` with the tool's own Referer,
  `save_raw(tool, name, data)` → `data/tracker/ff/<tool>/`, `login_needed_event()`; an HTML page where JSON was expected
  raises `LoginNeeded`). `ff_master` re-exports `COOKIES`, `UA`, `LoginNeeded` from it.
- Staying logged in: FF's tool cookie `ff_session` lasts ~12 h, the site's login token
  (`__Secure-next-auth.session-token`) 30 days, pushed on by every visit. `ff_client.renew()` (inside every `opener()`,
  and daily from the tick via `jobs.ff_login_job` → `keep_alive`, kv `ff_login`) renews the token, gets a fresh
  `ff_session` from a tools page and writes cookies.txt back (mode 600). One export lasts as long as the tracker runs at
  least monthly and the browser login isn't signed out; "FF login: login needed" means export again. Prompts for the other FF tools
  (git-ignored): `data/tracker/ff/integration-prompts-2026-12-31.md`.

## Business quality — our own grade (company page → "Quality" tab, since 31 Dec 2026)
- `tracker/quality.py`: Screener company page (consolidated, else standalone; cached 30 days in
  `data/tracker/quality/screener/`) → annual series → the figures FF's reasons quote (ROCE 5y median, revenue 3y/5y CAGR,
  PAT 5y CAGR, cumulative CFO/PAT 5y, D/E, loss years, promoter holding) → gates: Poor on any red flag (negative
  cumulative CFO or CFO/PAT ≤ 10 %, 2+ loss years in 5, ROCE < 9 %, D/E > 2), Good when ROCE ≥ 18 % and revenue CAGR
  ≥ 18 % and CFO/PAT ≥ 80 % with no loss year, else Moderate (thresholds fitted; lenders skip the CFO / D/E gates).
  Table `quality_grades`; the tick grades one followed stock at a time (`jobs.quality_job`, only once
  `data/tracker/quality/rule.json` exists). Screener throttles anonymous reads (~1 page / 10–25 s).
- `tracker/quality_validate.py` (`python -m tracker quality --validate`): FF's graded stocks split 75 / 25 per grade by a
  hash of the symbol; part 1 picks how each figure is worked out on the 75 % and scores it on the 25 %; part 2 fits the
  rule's thresholds on the 75 % and scores the label on the 25 % → `data/tracker/evals/quality-validation-<date>.md` and
  `rule.json`. FF admin overrides are left out. Result 31 Dec 2026 (193 AI grades, 144 fit / 49 held out): numbers match
  FF within tolerance for revenue 5y CAGR 21/28, CFO/PAT 18/19, D/E 13/18, ROCE 12/35 (23/35 within 2.5 pt — FF's ROCE
  is not Screener's row); label agreement 78 % fit, **69 % held out** (always-Moderate 61 %); no FF-Poor graded Good.
- Weekly re-check (`jobs.quality_recheck_job` → `quality_validate.weekly`, ~30 s, every 7 days once rule.json exists): the
  same validation on that week's FF grades, the rule in use scored on the same held-out set, the change since the last check
  (kv `quality_validation_history`) and FF's grade changes (`ff_mt_quality_log`) → report at the top of
  `quality-validation-<date>.md` + a low event. The refit is only a proposal (`data/tracker/quality/rule-proposed.json`);
  `python -m tracker quality --adopt` makes it the rule (old one kept as `rule-<time>.json`) and queues all grades for
  re-grading. `--validate` refits now, `--weekly` runs the re-check now. When no followed stock needs grading, the tick
  re-reads one stale Screener page of an FF stock we don't follow (`quality.refresh_ff_pages`), so the check uses current
  numbers.
- Other kinds of model (`tracker/quality_models.py`, plain numpy): logistic regression, a small decision tree, k-nearest
  and a majority vote, on the same numbers and split, settings and the best challenger picked by 5-fold CV inside the 75 %
  (never by the held-out 25 %). In the weekly report and history; the event flags a challenger only when it beats the
  gates rule by ≥ 3 pt in CV and ≥ 2 pt held out. 31 Dec 2026: gates 73 % CV / 69 % held out; logistic 66 / 63, tree
  65 / 65, kNN 64 / 74 (luck: low CV), vote 66 / 69.
- ROCE search (31 Dec 2026, ~240 definitions: EBIT pbt+interest or op−dep × capital employed with/without investments,
  CWIP, total assets × end/avg/opening × 3y/5y × median/mean × basis): ours (pbt+int over equity+reserves+borrowings at year
  end, 5y median) is the best fit — 45 % within ±1 pt, median gap 1.2 pt; no one formula explains FF (some gaps, e.g.
  Manorama 42 % vs ≤ 20 %, need different underlying financials). And it matters little: refitted with FF's own figures
  the rule scores 71 % held out vs 69 % with ours (`ceiling_test_acc` in the weekly report). The limit is the method:
  FF's grade is an AI's judgement beyond these figures.
- AI grader experiment (`python -m tracker.quality_ai`, `tracker/quality_ai.py` → `data/tracker/evals/quality-ai-<date>.md`;
  answers cached in data/tracker/llm/quality_ai_*): gpt-4.1 with FF's grade description, 30 FF-graded examples from the
  75 % and each stock's figures + six-year table. 31 Dec 2026: **65 % held out vs the rule's 69 %** (80 % vs 83 % on 30
  unseen fitting stocks); harsher than FF (10 of 30 FF-Moderate called Poor). Where AI and rule agree (33 of 49) they
  match FF 76 %. FF's own reasons switch windows (3y median, YoY, latest quarters), so ~70–75 % looks like the ceiling
  for any fixed method. 79 calls, ~0.8M tokens (≈ ₹150). Not wired into grading.
  Tests `python -m unittest tests.test_quality`.

## FF Concall — FF's concall analysis on our Concall board, and the check of our own reading (`#/concall`; since 31 Dec 2026)
- Owner's rule: the board shows ONE value per cell, the most likely correct one. Where FF has a figure, the cell is FF's
  (FF's figure and FF's raised / lowered / maintained / new tag, "FF" chip); where FF has none, our own reading stays. Our own
  reading of a cell FF also has is checked against FF (≈ agrees / ≠ differs, ours in the popover) and the held-out accuracy
  is in the header. Aim: our pipeline (extract.py → guidance → concall.py) gets FF's answer by itself from new or updated
  concalls, also where FF has none. FF figures are never alert levels.
- `tracker/ff_concall.py` pulls `tools.financiallyfree.in/concall/api/concall-analyses/matrix?quarters=4&period_offset=N&limit=5000`
  through `ff_client` (first pull offsets 0 / 4 / 8 = the nine quarters FF keeps, from Q2 FY25; then offset 0). Raw gz in
  `data/tracker/ff/concall/` (member data, git-ignored); `/concall/api/shortlist` is the member's own list (empty), saved raw only.
  FF gives no NSE/BSE code: companies are mapped by the Screener slug in `company_url` (= NSE symbol or BSE code, via
  `ff_master._sid_map`), then by name. Tables `ff_cc_companies`, `ff_cc_cells` (idx 0 = FF's cell, 1.. = its "others";
  `first_seen` for timing), `ff_cc_rereads`; kv `ff_concall_fetch`, `ff_concall_validation_history`.
- Validation after every pull (`python -m tracker ff-concall --validate`): companies split 75 / 25 by slug hash
  (`quality_validate.split`). Numbers: FF's cell against ours, total to total, segments apart; agree = same unit and the ranges
  overlap or the mids differ ≤ 1 pt (10 bps; 5 % for ₹ Cr); every miss gets a cause. Tags: our rule (`concall.RULE`: tol_pct /
  tol_bps / tol_cr, cmp mid|bounds, max_gap, roll_gap, before same_key|same_tag|prev_main, derive_cr) is fitted on FF's own
  figures of the 75 % and scored on the 25 % against always-"maintained". Report `data/tracker/evals/ff-concall-validation-<date>.md`;
  proposal `data/tracker/concall/ff_rule.json` (`approved: false`; once one is approved, later fits go to `ff_rule-proposed.json`).
  The board uses it only after `python -m tracker ff-concall --adopt` (`concall.active_rule()`).
- Result 31 Dec 2026 (292 of 1,634 FF companies mapped; 208 / 84 fit / held out): numbers agree in 83.6 % of the held-out cells
  both have, but we have only 27 % of FF's held-out cells right. The gap is coverage ("no transcript read" 398 held-out misses,
  "read, no figure" 45; extract.py's guidance metric list has no AUM / NIM / loan-book metrics). Tags on FF's figures, held out:
  rule in use 80.2 %, fitted 89.2 %, always-maintained 24.8 %; the big step is `before: same_tag` (compare with the same metric
  whatever its target year). Our own tags where the numbers agree: 50.6 % (missing quarters make our figures "new").
  FF is not always right: HFCL Q3 FY26 FF "10-15 %" is Q4's sequential growth, ours "~20 % FY26" is the year's guidance — the
  "Our reading differs" filter lists such cells for a look.
- Rule adopted 31 Dec 2026 (`ff_rule.json` approved: tol_bps 5, cmp bounds, max_gap 8, before same_tag, derive_cr).
- Doubtful FF values are held back (owner's rule: never use a wrong FF value; `ff_concall.doubts`): a quarter's or sequential
  growth given as sales/profit guidance (`not_annual`), a number FF worked out itself (`derived`), FF's own "numbers don't match"
  flag when the number is not in FF's quote either (`number_not_in_quote`; 100 bps may be quoted as 1 %), and a quote FF couldn't
  find (`quote_not_found`). Held values never lead a cell, aren't in the answer key, and show as "FF?" with the reason (filter
  "FF held back"); our reading stays. 31 Dec 2026: 2,914 cells held (derived 1,445, not in quote 1,275, not annual 279); where
  we also have a figure, held values differ from ours 40 % vs 14.5 % for the values used — but ~60 % of the held ones agree,
  so some correct FF figures are lost where we have nothing. A segment's FF figure or a margin of unknown type doesn't beat our
  company-wide figure (`ff_lead`); it is checked against ours instead. Held out after this: numbers 86.6 %, reproduced 29.2 %,
  tags on FF's figures 86.8 % (always-maintained 26.7 %), our own tags 54.9 %.
- Re-reads (owner chose yes, capped): each pull queues up to 5 transcripts behind a disagreement or a missing figure (fit-set
  followed stocks only, so the held-out score stays clean); between pulls the tick re-reads one per tick with a guidance-only
  prompt that knows every `concall.METRICS` key (`reread_one`, back-fill budget, cache `<sha>_<model>_ffreread1`); new figures
  go into `guidance`. FF's answer is never in the prompt. `--reread N` runs them now.
- Board: `concall.build(with_ff="mapped"|"all")` adds FF's figures as the best source (`ff_concall.board_figures`: FF's cell
  figure leads the cell via `ff_main`, keeps FF's tag and FF's "before" quarter; FF's figures never supersede ours);
  `concall.build()` without it is our own reading only (what the validation scores). `ff_concall.annotate(conn, merged,
  ours)` puts `check` on every cell (agree / differs / missing / ours_only / ff_blank). Filters → "FF check" (Any / Our reading
  differs / Only FF has it / Only ours) and "also companies the tracker doesn't follow" (`/api/t/concall?ff=all`). Responses
  are gzipped (`server.py`, GZipMiddleware).
- Job `jobs.ff_concall_job` (tick, after `quality_recheck_job`): weekly, every 3.5 days in Jan/Feb/Apr/May/Jul/Aug/Oct/Nov, only
  when `data/tracker/ff/cookies.txt` exists. Tests `python -m unittest tests.test_ff_concall tests.test_concall`.

## FF Order Tracking + the discovery universe (Order books page + stock Orders tab; since 31 Dec 2026)
- Owner's rule: one shown figure per company, the most likely correct one. Same quarter: ours when within 5 % of FF (we hold
  the quote) or when triage finds FF wrong; FF's when triage finds ours wrong or can't tell; a newer quarter on either side wins.
  Our pipeline becomes the default once held-out agreement reaches 90 % (kv `ff_orders_flip`). FF figures are never alert levels.
- `tracker/ff_orders.py` pulls tools-ot.financiallyfree.in (`/api/order-book-timeline?verified=true`, `/api/orders`,
  `/api/companies`, `/api/business-updates`) through `ff_client`, weekly in the tick (`jobs.ff_orders_job`, only when
  `data/tracker/ff/cookies.txt` exists). Raw gz in `data/tracker/ff/ot/` (member data, git-ignored). Tables `ff_ot_companies`,
  `ff_ot_points` (entry totals, sub 999, + the history each entry carries; units to ₹ cr), `ff_ot_orders` (contract value ₹ → cr,
  `first_seen`), `ob_fundamentals` (our Screener FY revenue + market cap for book ÷ revenue). FF's page logic is mimicked from its
  JS: one figure per quarter end (later entry wins), latest = max date (an undated entry counts, shown at the series' last quarter),
  growth = latest vs nearest to latest − 3/6/12 months (JS setMonth), null beyond half the window; book ÷ revenue on the latest FY.
- `tracker/ff_orders_validate.py` after every pull (`python -m tracker ff-orders --validate`): 75 / 25 split by symbol hash
  (`quality_validate.split`), matching rule + revenue basis + growth rule fitted on the 75 %, scored on the 25 % (2 % / 5 %);
  every figure off by > 5 % triaged in `ff_ot_checks` (ours-wrong / FF-wrong / different-definition / unresolved) by finding both
  numbers, in any unit, on order-book pages of the cached filing text; FF is called wrong only on the text of FF's own cited
  filing. Orders: same filing, recall of FF's orders from our feed, ours FF doesn't list. Report
  `data/tracker/evals/ff-orders-validation-<date>.md` (change since the last), kv `ff_orders_validation_history`.
  31 Dec 2026: held out 69 % within 5 % but only 13 of 82 FF figures matched (coverage); same filing 17 of 18 within 2 %;
  revenue basis = latest FY from Screener (90 % held out vs TTM 29 %); parity 30 / 493 books, 102 / 1,073 recent orders.
- Re-reads of FF's sources: every FF source PDF we never read is a `documents` row with `backfill=2`, status `held`
  (`ff_orders.queue_rereads`; dated from the NSE file name, else retrieval, else as-of + 45 d) — the tick's queues never take
  them; `ff_orders.reread()` reads them (status `rereading` while it works, back-fill LLM budget, ₹2,000 reserve), three per
  tick or `python -m tracker ff-orders --reread N [--books]`.
- Discovery universe (owner: FF companies go into `stocks`; the portfolio tag says what is held): `tracker/discovery.py`, stocks
  columns `in_discovery`, `added_by` ('discovery' for rows it created), table `discovery_sources`. A discovery-only row
  (`discovery.only_sql()` — added_by discovery, not portfolio / watchlist / notes, never exited) gets no feed events, alerts,
  technicals, prices or company-view LLM refresh: gate new market-wide jobs with `discovery.not_only_sql(alias)`. Every tick
  `discovery.orders_from_feed` scans the market-wide feed (sid NULL rows): order-win filers become discovery companies, their order
  PDFs are queued, Reg 30 XBRL orders stored, and order-book companies' results / presentations queued.
- API `/api/t/orderbooks?scope=all|portfolio|watchlist|discovery|universe` (rows carry `ff`, `shown`, `ours`; "FF only, not
  checked" rows), `/api/t/orderbook/<sid>` (`ff`: FF's series vs ours with diff and verdict). UI `tracker/web/orders.js`: FF column
  (value, as-of, ≠ when > 5 %), source tag, Discovery / All companies scopes, FF reading on the stock's Order book card.
- CLI `python -m tracker ff-orders [--fetch | --file DIR | --validate | --reread N [--books] | --feed]`; tests
  `python -m unittest tests.test_ff_orders`.

## FF Market Mood — the whole market on the Today card, and our own rebuild of it (since 1 Jan 2027)
- Aim (owner): need FF no longer when the membership lapses (31 Dec 2027): our rebuild must reproduce FF's numbers by itself.
  Observations only: FF values are never alert levels; no buy / sell wording. Owner's choices 1 Jan 2027: universe = whichever
  fits FF per widget; show FF's mood AND ours; a combined regime stays shadow (never replaces the card's rule by itself).
- `tracker/ff_mood.py` pulls tools-mmt.financiallyfree.in (`/api/mood`, `/api/rsi`, `/api/breadth`, `/api/widgets/<six>`)
  through `ff_client` after 19:45 IST (FF updates ~19:30) until FF has the latest session; raw gz in `data/tracker/ff/mood/`
  (member data, git-ignored). FF serves 375 sessions (from 27 Jun 2025; RSI 300) and states the mood label for its latest
  day only, so `ff_mood_daily` (d, metric, value, label) keeps our own copy of the history and every label FF states.
- What FF's numbers are (found 1 Jan 2027): mood score = % of stocks BELOW their 200-day average, on NSE main-board stocks
  with market cap ≥ ₹500 cr and an EMA (not an SMA) over every day the stock has — FF's own count of stocks can be read off its
  percentages (`ff_mood_validate.implied_count`: ~1,435 Jun 2025 → ~1,776 Dec 2026). Momentum = % of stocks with RSI(14)
  (Wilder) above 50, on a wider universe incl. SME (~2,520 → ~3,100 stocks); FF's bands are fixed in its page script
  (<25 Extreme Weak, <50 Weak, <75 Strong). Daily moves: EQ ≥ ₹100 cr. Mood label: FF's gauge cuts 35 / 65; its one label so
  far (Bull Market at 67.5 % below) only fits reading the % BELOW (contrarian) — re-checked weekly against collected labels.
- Our rebuild (`mkt_breadth_daily`, one row per session since Jan 2024, no cookie needed) from `swing.data.build()` plus SME
  closes (`ff_mood.sme_panel()`, cached `data/tracker/mood/sme_panel.pkl`) and NSE market caps: the MCAP file of NSE's PR
  archive, monthly snapshots + the last five sessions in `data/tracker/raw/mcap/` (`mcap_sync`); between snapshots a cap =
  unadjusted close × shares. Definitions in use: `data/tracker/mood/defs.json` (else `DEFAULT_DEFS`).
- Validation `python -m tracker ff-mood --validate` (`tracker/ff_mood_validate.py`, weekly from the tick after 20:00, ~2 min):
  first 75 % of FF's sessions fit, last 25 % held out (by date: breadth is autocorrelated); per widget the best definition on
  the fit days (DMA ties within 0.05 pt broken by FF's implied stock count), labels vs always-majority, and the four regimes
  through `breadth.backtest(F, z=…)` (holdings only / FF's mood / our mood / holdings + market). Report
  `data/tracker/evals/ff-mood-validation-<date>.md` with the change since the last; kv `ff_mood_validation_history`; proposal
  `data/tracker/mood/defs-proposed.json`, made the one in use by `python -m tracker ff-mood --adopt` (old kept).
  1 Jan 2027, held out (94 sessions): mood score 0.25 pt MAE, 100 % within 2 pt; DMA20 / 50 0.23 / 0.20; momentum ~3-4 pt (band
  88 % vs always-majority 68 %); daily moves within 2 pt of the universe 99-100 %; 52-week counts ~7-9 stocks; overbought /
  oversold ~30 stocks off (open); monthly trade 6 % (scale fitted, FF's moving average = 12 months).
  Second round (1 Jan 2027, defs v4): MCAP files keep NSE's category; ~245 "Permitted" stocks are left out where that fits
  (`listed` universes). FF's momentum count matches listed stocks ≥ ₹25 cr but the value stays ~3.7 pt off held out (period,
  method, partial day and lag all ruled out — likely Chartink's own data); 52-week counts on listed main-board stocks over 252
  sessions are 100 % within 2 pt; overbought / oversold still ~30 off.
- Card: `/api/t/market` gains `market` (`ff_mood.strip`: FF's score / label / momentum next to ours, the gap, the last check)
  and each row `m50` / `m200` (whole market % above DMA50 / 200, `ff_mood.chart_rows`); `breadth.VERSION` 5. `market.js`:
  "Whole market" strip at the top of the card, "whole market" toggle overlays the two lines on the middle panel. A rebuild
  drops kv `market_breadth` so the card picks up the new day.
- Job `jobs.ff_mood_job` (tick, after `ff_orders_job`): rebuild when the bhavcopy cache has a new session (the day's MCAP file
  first), FF pull when due (login-needed event `FF Market Mood: login needed` when FF refuses the cookie), weekly validation.
  CLI `python -m tracker ff-mood [--fetch | --file DIR | --rebuild | --validate | --adopt]`; tests
  `python -m unittest tests.test_ff_mood tests.test_breadth`.
