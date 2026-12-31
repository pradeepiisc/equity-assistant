# Hypothesis register

Generated from `tracker/hypotheses.py` (the commit that changed it is the registration date). Edit the code and bump the version; never edit this file.

Live data from 2026-11-30. Minimums: 30 rows (each group for a comparison), 10 stocks, 10 sessions; H8 needs 20 filled swing trades. Status: insufficient below a minimum; supported when the 95% interval (2,000 draws, resampled by stock) is past the null in the predicted direction and the placebo is beaten after Holm across all 15; refuted when the interval is past it the other way; otherwise inconclusive. The default recommendation is no change.

## H1 v1 — Zone 'Add more' at the bear case with the thesis intact beats the median stock.

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts (also reported at +5)
- Horizon: 20 sessions
- Predicted: effect above 0
- Baseline: 0 = the median tracked stock
- Kind: one; placebo: random stock-days (vs)
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: shown, never pooled
- Population: `pop_h1` (hash 02b8a3148ccd09dd)
- Notes: thesis state as of the call day (thesis_history); the back-test prior assumed the story intact
- If supported: Adds at the bear case paid; keep the rule (no change).
- If refuted: Adds at the bear case lagged the median: consider a shadow candidate zone~bear_add that waits for a close in the upper half of the range or halves the add.

## H2 v1 — Zone 'Book profits' at the bull case: the stock lags the median over the next 20 sessions.

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts
- Horizon: 20 sessions
- Predicted: effect below 0
- Baseline: 0 = the median tracked stock
- Kind: one; placebo: random stock-days (vs)
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: shown, never pooled
- Population: `pop_h2` (hash 84537944b9ad36d2)
- If supported: Booking at the bull case avoided a lag; keep the rule (no change).
- If refuted: Booked stocks beat the median afterwards: consider a shadow candidate zone~bull_trail that books a third (not a half) and trails the rest.

## H3 v1 — Zone 'Reduce' on a weak close under a broken average lags the median over 5 sessions.

- Metric: +5 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts (also reported at +20)
- Horizon: 5 sessions
- Predicted: effect below 0
- Baseline: 0 = the median tracked stock
- Kind: one; placebo: random stock-days (vs)
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: shown, never pooled
- Population: `pop_h3` (hash 4d7ac1aaef2c9778)
- If supported: Reducing on a weak close avoided a lag; keep the rule (no change).
- If refuted: Reduced stocks beat the median in the next 5 sessions: consider a shadow candidate zone~weak_close_2d that needs a second weak close.

## H4 v1 — 'Let it run' on a blow-off below the bull case: holding all beats selling half over 20 sessions.

- Metric: +20 session raw return × 0.5 (hold all − sell half at the call's close), %
- Horizon: 20 sessions
- Predicted: effect above 0
- Baseline: 0 = selling half at the call's close
- Kind: one; placebo: random stock-days (half_ret)
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h4` (hash cf26224a9bd2a40c)
- Notes: zone_signals keeps one reading per stock and day (the latest), so a verdict changed later in the day is not in the population
- If supported: Letting blow-offs below the bull case run paid; keep the rule (no change).
- If refuted: Selling half would have done better: consider a shadow candidate zone~blowoff_book_third.

## H5 v1 — PM vetoes: the vetoed buys / adds did worse than the ones let through over 5 sessions.

- Metric: +5 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts; vetoed − let through
- Horizon: 5 sessions
- Predicted: effect below 0 (vetoed vs let through)
- Baseline: 0 = no difference between vetoed and passed calls
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h5` (hash 1060a3f141a0ac2d)
- Notes: the proposals each decision came from (decisions.sources); unfilled swing GTTs are left out
- If supported: The vetoes kept out worse calls; keep them (no change).
- If refuted: Vetoed calls did better than the ones let through: list which veto (results, band, turnover, surveillance, concentration, thesis) cost the most, as a shadow candidate pm~<veto>_off.

## H6 v1 — When gpt-4.1's zone verdict differs from the rule's, the AI's side is right more often.

- Metric: per disagreement: AI hit − rule hit at +20 sessions (hit: an up verdict and the stock beat the median, a down verdict and it lagged, a neutral verdict and it moved within ±2 pts)
- Horizon: 20 sessions
- Predicted: effect above 0
- Baseline: 0 = AI and rule right equally often
- Kind: paired; placebo: random sign flips
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h6` (hash 32e3293578ec7e7e)
- If supported: AI overrides beat the rule; keep them (no change).
- If refuted: The rule beat the AI on disagreements: consider running zones with the AI as a note only (shadow candidate zone~rule_only).

## H7 v1 — A stock entering 'broken' lags the median over the next 20 sessions.

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts from the close of the session it turned broken
- Horizon: 20 sessions
- Predicted: effect below 0
- Baseline: 0 = the median tracked stock (placebo: random stock-dates on the same days)
- Kind: one; placebo: random stock-days (vs)
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h7` (hash 78bc743a69b4e89a)
- Notes: only transitions (from intact / weakening / unknown), not first evaluations
- If supported: 'Broken' precedes underperformance; keep the thesis rules (no change).
- If refuted: Stocks turning broken beat the median afterwards: review which flags (F1–F9) fired, as a shadow candidate thesis~<flag>_off.

## H8 v1 — Live swing fill rate, win rate and net mean trade sit inside the back-test's intervals.

- Metric: fill rate, win rate, and the plan's exit return net of buy + sell costs (swing/engine.py), %; gross of STCG
- Horizon: 5 sessions
- Predicted: effect inside (two-sided) 0
- Baseline: the back-test's swing GTTs (source 'backtest'), each with a 95% interval
- Kind: drift; no placebo (drift)
- Minimums: 20 rows, 10 stocks, 10 sessions
- Back-test prior: shown, never pooled
- Population: `pop_h8` (hash b8810b4b84032cd7)
- Notes: pre-registered exception: 20 filled trades, not 30
- If supported: Live swing matches its back-test; keep it (no change).
- If refuted: Live swing drifted from its back-test: re-check the setup on recent data before more slots go in (no automatic change).

## H9 v1 — Conviction adds after a >20% run from the 60-session low are no worse than other conviction adds.

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts; after a run − others
- Horizon: 20 sessions
- Predicted: effect above -2 (after a >20% run vs other adds)
- Baseline: −2 pts non-inferiority margin (supported when the interval's low end is above −2)
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h9` (hash c181548bac65604c)
- If supported: Adding after a run did no worse; keep the chase line as is (no change).
- If refuted: Adds after a run lagged by more than 2 pts: consider a shadow candidate conviction~chase15 that stops adds after a 15% run.

## H10 v1 — Buys / adds two agents agree on (within a session) beat single-agent calls over 5 sessions.

- Metric: +5 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts; confluence − single
- Horizon: 5 sessions
- Predicted: effect above 0 (two agents vs one agent)
- Baseline: 0 = single-agent calls
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h10` (hash 85bc9b2db80807d9)
- Notes: agents zone, swing, conviction; zone + conviction pairs share the anchored levels (C7) and are left out of the test
- If supported: Agreement adds information; pm could rank confluence first (shadow candidate pm~confluence).
- If refuted: Agreement did worse than single calls: no change; agreement is not evidence.

## H11 v1 — Conviction adds beat the median stock over 20 sessions.

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts
- Horizon: 20 sessions
- Predicted: effect above 0
- Baseline: 0 = the median tracked stock
- Kind: one; placebo: random stock-days (vs)
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h11` (hash 34eeac335e4b6987)
- If supported: Conviction adds beat the median; keep them in shadow until you choose (no change).
- If refuted: Conviction adds lagged the median: no change; keep it in shadow.

## H12 v1 — Conviction adds beat your manual adds over the same dates (20 sessions).

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts; conviction − manual
- Horizon: 20 sessions
- Predicted: effect above 0 (conviction vs manual)
- Baseline: 0 = your manual adds since the first conviction add
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h12` (hash e4c0f1e7b36c9ad6)
- If supported: The agent's adds beat yours over the same dates (no automatic change).
- If refuted: Your adds beat the agent's: no change; keep conviction in shadow.

## H13 v1 — With F9 (price weakness) on before results, the results are 'behind' more often.

- Metric: share of results reviews rated behind / miss, %; F9 on − F9 off
- Horizon: the results day
- Predicted: effect above 0 (F9 on vs F9 off)
- Baseline: 0 = the base rate of 'behind' among results reviewed since live start
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h13` (hash 328a5d6260e0a49c)
- Notes: F9 from the latest thesis_history row before the results day (its reason lines)
- If supported: Price weakness foretells weak results; pm could weigh F9 before results (shadow candidate pm~f9_results).
- If refuted: F9 stocks reported better: no change.

## H14 v1 — Thesis state ranks forward returns: intact beats broken over 20 sessions.

- Metric: +20 session the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts; intact − broken
- Horizon: 20 sessions
- Predicted: effect above 0 (intact vs broken)
- Baseline: 0 = no difference by state
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h14` (hash bc9b990094031b15)
- Notes: one sample per stock every 20 sessions from its first thesis evaluation; weakening reported apart
- If supported: The thesis state ranks returns; keep it (no change).
- If refuted: Broken stocks beat intact ones: review the thesis flags (no automatic change).

## H15 v1 — Buys within 2 sessions before a board meeting show a larger worst move over 5 sessions.

- Metric: worst move in the 5 sessions after the call, %; near a meeting − others
- Horizon: 5 sessions
- Predicted: effect below 0 (near a meeting vs others)
- Baseline: 0 = buys with no board meeting within 2 sessions
- Kind: two; placebo: shuffled labels
- Minimums: 30 rows, 10 stocks, 10 sessions
- Back-test prior: none
- Population: `pop_h15` (hash 708aaf7a63226b0e)
- Notes: any board meeting with a parsed date (a purpose not read counts, as in pm); agents zone, swing (filled), conviction, manual
- If supported: Buying just before meetings costs a larger drawdown; the pm veto earns its keep (no change).
- If refuted: No larger drawdown near meetings: consider a shadow candidate pm~results_veto_off.
