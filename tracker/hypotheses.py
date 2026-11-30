"""
The pre-registered hypotheses the review (review.py) tests: what each agent's calls should do, written down before the
live data exists. The commit that adds or changes this file is the registration's timestamp.

Each hypothesis has an id and a version, a claim, a population (a function of the review's context over proposals /
outcomes / decisions / thesis_history / conviction rows / zone_signals / prices), a metric, a horizon in sessions, a
predicted direction against a null value, a baseline, and minimums: 30 rows, 10 stocks, 10 sessions (for a comparison,
each group needs 30 rows). The one pre-registered exception is H8: 20 swing fills.

Kinds — how the effect and its placebo are computed (review.py):
  one     effect = mean of the rows' values; placebo = the same metric on random other tracked stocks on the same days
  two     effect = mean(group 1) − mean(group 0); placebo = the group labels shuffled
  paired  effect = mean of per-row differences; placebo = random sign flips
  drift   effect = live − back-test (H8); supported = live inside the back-test's intervals, refuted = drift

Never edit a hypothesis in place: change it and bump its version. The `hypotheses` table keeps a content hash per
(id, version); an edit without a bump is refused (not stored) and flagged by the review.

    python -m tracker.hypotheses md        # write data/tracker/reviews/hypotheses.md
    python -m tracker.hypotheses register  # store the current versions' hashes (the review does this too)
"""
from __future__ import annotations

import hashlib
import inspect
import json
import sqlite3
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).resolve().parent.parent
REVIEWS_DIR = ROOT / "data" / "tracker" / "reviews"
LIVE_START = "2026-11-30"          # first session of live calls
BUY_SIDES = ("add", "buy")
SELL_SIDES = ("reduce", "exit", "book")
UP = {"Add more": 1, "Buy": 1}
DOWN = {"Reduce": -1, "Exit": -1, "Book profits": -1, "Sell the rest": -1}
FLAT_BAND = 2.0                    # H6: a neutral verdict is right when the stock moved within ±2 pts of the median
F9_MARKS = ("closes under the 200-DMA", "price not yet recovered")      # thesis.py's F9 lines
BEHIND = ("behind", "miss", "missed")                                   # thesis.BEHIND


@dataclass(frozen=True)
class Hypothesis:
    id: str
    version: int
    claim: str
    population: Callable
    metric: str
    horizon: int
    direction: int                 # +1: effect above `null`; −1: below; 0: two-sided (drift)
    baseline: str
    kind: str = "one"
    null: float = 0.0
    placebo: str | None = "vs"     # kind one: the metric the placebo draws from random stock-days ('vs' / 'half_ret')
    groups: tuple[str, str] = ("", "")       # kind two: (group 1, group 0) names
    min_n: int = 30
    min_stocks: int = 10
    min_days: int = 10
    prior: bool = False            # the back-test (source 'backtest') has rows for this population: shown, never pooled
    also: tuple[int, ...] = ()     # other horizons reported (no status)
    if_supported: str = ""
    if_refuted: str = ""
    notes: str = ""

    def spec(self) -> dict:
        return {k: getattr(self, k) for k in ("id", "version", "claim", "metric", "horizon", "direction", "baseline",
                                              "kind", "null", "placebo", "groups", "min_n", "min_stocks", "min_days",
                                              "prior", "also", "if_supported", "if_refuted", "notes")}

    def content_hash(self) -> str:
        src = inspect.getsource(self.population)
        return hashlib.sha256((json.dumps(self.spec(), sort_keys=True, default=str) + src).encode()).hexdigest()[:16]


# ── populations ─────────────────────────────────────────────────────────────
# Each takes the review's context (review.Ctx) and the horizon, and returns rows
# {"id": "<table>:<key>", "sid", "d", "value", ["group"]}. ctx.ledger() already leaves out withdrawn proposals,
# rows not scored by the as-of day, unfilled swing GTTs and any outcome whose horizon spans an ex-date.

def pop_h1(ctx, h):
    rows = ctx.ledger("zone", ("add",), h, setups=("bear_zone",))
    if ctx.source == "backtest":
        return rows                # the back-fill assumed the story intact (evidence.story_assumed)
    return [r for r in rows if ctx.thesis_at(r["sid"], r["d"]) == "intact"]


def pop_h2(ctx, h):
    return ctx.ledger("zone", ("book",), h, setups=("bull_zone",))


def pop_h3(ctx, h):
    return ctx.ledger("zone", ("reduce",), h, setup_like="break%")


def pop_h4(ctx, h):
    out = []
    for r in ctx.zone_signals(verdict="Let it run", situation="blowoff_below_bull"):
        f = ctx.fwd(r["sid"], r["d"], h)
        if f:
            out.append({"id": f"zone_signals:{r['sid']}/{r['d']}", "sid": r["sid"], "d": r["d"], "value": 0.5 * f["ret"]})
    return out


def pop_h5(ctx, h):
    out = []
    for p, status in ctx.pm_sources(actions=BUY_SIDES):
        rows = ctx.ledger_ids([p], h)
        for r in rows:
            out.append({**r, "group": 1 if status == "vetoed" else 0})
    return out


def pop_h6(ctx, h):
    def hit(direction, vs):
        return int(direction * vs > 0) if direction else int(abs(vs) <= FLAT_BAND)
    out = []
    for r in ctx.zone_signals(ai_disagrees=True):
        rule_v, ai_v = r["rule_verdict"], r["ai_verdict"]
        f = ctx.fwd(r["sid"], r["d"], h)
        if not f or f["vs"] is None:
            continue
        a = hit(UP.get(ai_v) or DOWN.get(ai_v) or 0, f["vs"])
        b = hit(UP.get(rule_v) or DOWN.get(rule_v) or 0, f["vs"])
        out.append({"id": f"zone_signals:{r['sid']}/{r['d']}", "sid": r["sid"], "d": r["d"], "value": float(a - b)})
    return out


def pop_h7(ctx, h):
    out = []
    for r in ctx.rows("SELECT id, sid, at FROM thesis_history WHERE to_state='broken' AND from_state IN "
                      "('intact', 'weakening', 'unknown') ORDER BY at"):
        d = ctx.session_on_or_before(r["at"][:10])
        f = ctx.fwd(r["sid"], d, h) if d else None
        if f and f["vs"] is not None:
            out.append({"id": f"thesis_history:{r['id']}", "sid": r["sid"], "d": d, "value": f["vs"]})
    return out


def pop_h8(ctx, h):
    """Live swing GTTs scored at +1: value = the plan's exit return net of round-trip costs (filled, exit known);
    also returns the fill flags for the fill rate (review.drift)."""
    return ctx.swing_trades()


def pop_h9(ctx, h):
    out = []
    for r in ctx.ledger("conviction", ("add",), h):
        rise = ((r["evidence"] or {}).get("chase") or {}).get("rise_pct")
        if rise is not None:
            out.append({**r, "group": 1 if rise > 20 else 0})
    return out


def pop_h10(ctx, h):
    agents = ("zone", "swing", "conviction")
    calls = []
    for a in agents:
        calls += [{**r, "agent": a} for r in ctx.ledger(a, BUY_SIDES, h)]
    out = []
    for r in calls:
        near = {c["agent"] for c in calls if c["sid"] == r["sid"] and c["agent"] != r["agent"]
                and ctx.sessions_between(r["d"], c["d"]) <= 1}
        if near and near <= {"zone", "conviction"} and r["agent"] in ("zone", "conviction"):
            ctx.aside("H10", r)    # zone + conviction share the anchored levels (C7): reported apart, not tested
            continue
        out.append({**r, "group": 1 if near else 0})
    return out


def pop_h11(ctx, h):
    return ctx.ledger("conviction", ("add",), h)


def pop_h12(ctx, h):
    conv = ctx.ledger("conviction", ("add",), h)
    if not conv:
        return []
    start = min(r["d"] for r in conv)
    man = [r for r in ctx.ledger("manual", ("add",), h) if r["d"] >= start]
    return [{**r, "group": 1} for r in conv] + [{**r, "group": 0} for r in man]


def pop_h13(ctx, h):
    out = []
    for r in ctx.rows("SELECT r.sid, r.period, r.review, r.updated_at, e.d AS ed FROM results_reviews r LEFT JOIN events e "
                      "ON e.id = r.event_id WHERE r.review IS NOT NULL"):
        d = r["ed"] or (r["updated_at"] or "")[:10]
        if not d or d < LIVE_START or d > ctx.as_of:
            continue
        reasons = ctx.thesis_reasons_before(r["sid"], d)
        if reasons is None:
            continue
        verdict = (json.loads(r["review"] or "{}") or {}).get("verdict")
        if not verdict:
            continue
        f9 = any(m in line for line in reasons for m in F9_MARKS)
        out.append({"id": f"results_reviews:{r['sid']}/{r['period']}", "sid": r["sid"], "d": d,
                    "value": 100.0 * (verdict in BEHIND), "group": int(f9)})
    return out


def pop_h14(ctx, h):
    out = []
    for sid, d, state in ctx.thesis_samples(every=20):
        if state not in ("intact", "broken"):
            continue
        f = ctx.fwd(sid, d, h)
        if f and f["vs"] is not None:
            out.append({"id": f"thesis_sample:{sid}/{d}", "sid": sid, "d": d, "value": f["vs"],
                        "group": 1 if state == "intact" else 0})
    return out


def pop_h15(ctx, h):
    out = []
    for a, sides in (("zone", BUY_SIDES), ("swing", ("buy",)), ("conviction", ("add",)), ("manual", ("add",))):
        for r in ctx.ledger(a, sides, h, field="max_adv_pct"):
            end = ctx.session_after(r["d"], 2)
            near = any(r["d"] <= m <= (end or r["d"]) for m in ctx.meetings(r["sid"]))
            out.append({**r, "group": int(near)})
    return out


# ── the register ────────────────────────────────────────────────────────────

VS = "the stock's return minus the median tracked (held / watched, non-SME) stock's over the same sessions, % pts"

HYPOTHESES: list[Hypothesis] = [
    Hypothesis("H1", 1, "Zone 'Add more' at the bear case with the thesis intact beats the median stock.", pop_h1,
               f"+20 session {VS}", 20, +1, "0 = the median tracked stock", prior=True, also=(5,),
               if_supported="Adds at the bear case paid; keep the rule (no change).",
               if_refuted="Adds at the bear case lagged the median: consider a shadow candidate zone~bear_add that waits "
                          "for a close in the upper half of the range or halves the add.",
               notes="thesis state as of the call day (thesis_history); the back-test prior assumed the story intact"),
    Hypothesis("H2", 1, "Zone 'Book profits' at the bull case: the stock lags the median over the next 20 sessions.",
               pop_h2, f"+20 session {VS}", 20, -1, "0 = the median tracked stock", prior=True,
               if_supported="Booking at the bull case avoided a lag; keep the rule (no change).",
               if_refuted="Booked stocks beat the median afterwards: consider a shadow candidate zone~bull_trail that books "
                          "a third (not a half) and trails the rest."),
    Hypothesis("H3", 1, "Zone 'Reduce' on a weak close under a broken average lags the median over 5 sessions.", pop_h3,
               f"+5 session {VS}", 5, -1, "0 = the median tracked stock", prior=True, also=(20,),
               if_supported="Reducing on a weak close avoided a lag; keep the rule (no change).",
               if_refuted="Reduced stocks beat the median in the next 5 sessions: consider a shadow candidate "
                          "zone~weak_close_2d that needs a second weak close."),
    Hypothesis("H4", 1, "'Let it run' on a blow-off below the bull case: holding all beats selling half over 20 sessions.",
               pop_h4, "+20 session raw return × 0.5 (hold all − sell half at the call's close), %", 20, +1,
               "0 = selling half at the call's close", placebo="half_ret",
               if_supported="Letting blow-offs below the bull case run paid; keep the rule (no change).",
               if_refuted="Selling half would have done better: consider a shadow candidate zone~blowoff_book_third.",
               notes="zone_signals keeps one reading per stock and day (the latest), so a verdict changed later in the "
                     "day is not in the population"),
    Hypothesis("H5", 1, "PM vetoes: the vetoed buys / adds did worse than the ones let through over 5 sessions.", pop_h5,
               f"+5 session {VS}; vetoed − let through", 5, -1, "0 = no difference between vetoed and passed calls",
               kind="two", placebo=None, groups=("vetoed", "let through"),
               if_supported="The vetoes kept out worse calls; keep them (no change).",
               if_refuted="Vetoed calls did better than the ones let through: list which veto (results, band, turnover, "
                          "surveillance, concentration, thesis) cost the most, as a shadow candidate pm~<veto>_off.",
               notes="the proposals each decision came from (decisions.sources); unfilled swing GTTs are left out"),
    Hypothesis("H6", 1, "When gpt-4.1's zone verdict differs from the rule's, the AI's side is right more often.", pop_h6,
               "per disagreement: AI hit − rule hit at +20 sessions (hit: an up verdict and the stock beat the median, a "
               "down verdict and it lagged, a neutral verdict and it moved within ±2 pts)", 20, +1,
               "0 = AI and rule right equally often", kind="paired", placebo=None,
               if_supported="AI overrides beat the rule; keep them (no change).",
               if_refuted="The rule beat the AI on disagreements: consider running zones with the AI as a note only "
                          "(shadow candidate zone~rule_only)."),
    Hypothesis("H7", 1, "A stock entering 'broken' lags the median over the next 20 sessions.", pop_h7,
               f"+20 session {VS} from the close of the session it turned broken", 20, -1,
               "0 = the median tracked stock (placebo: random stock-dates on the same days)",
               if_supported="'Broken' precedes underperformance; keep the thesis rules (no change).",
               if_refuted="Stocks turning broken beat the median afterwards: review which flags (F1–F9) fired, as a "
                          "shadow candidate thesis~<flag>_off.",
               notes="only transitions (from intact / weakening / unknown), not first evaluations"),
    Hypothesis("H8", 1, "Live swing fill rate, win rate and net mean trade sit inside the back-test's intervals.", pop_h8,
               "fill rate, win rate, and the plan's exit return net of buy + sell costs (swing/engine.py), %; gross of "
               "STCG", 5, 0, "the back-test's swing GTTs (source 'backtest'), each with a 95% interval", kind="drift",
               placebo=None, min_n=20, prior=True,
               if_supported="Live swing matches its back-test; keep it (no change).",
               if_refuted="Live swing drifted from its back-test: re-check the setup on recent data before more slots go "
                          "in (no automatic change).",
               notes="pre-registered exception: 20 filled trades, not 30"),
    Hypothesis("H9", 1, "Conviction adds after a >20% run from the 60-session low are no worse than other conviction adds.",
               pop_h9, f"+20 session {VS}; after a run − others", 20, +1,
               "−2 pts non-inferiority margin (supported when the interval's low end is above −2)", kind="two",
               null=-2.0, placebo=None, groups=("after a >20% run", "other adds"),
               if_supported="Adding after a run did no worse; keep the chase line as is (no change).",
               if_refuted="Adds after a run lagged by more than 2 pts: consider a shadow candidate conviction~chase15 "
                          "that stops adds after a 15% run."),
    Hypothesis("H10", 1, "Buys / adds two agents agree on (within a session) beat single-agent calls over 5 sessions.",
               pop_h10, f"+5 session {VS}; confluence − single", 5, +1, "0 = single-agent calls", kind="two",
               placebo=None, groups=("two agents", "one agent"),
               if_supported="Agreement adds information; pm could rank confluence first (shadow candidate pm~confluence).",
               if_refuted="Agreement did worse than single calls: no change; agreement is not evidence.",
               notes="agents zone, swing, conviction; zone + conviction pairs share the anchored levels (C7) and are left "
                     "out of the test"),
    Hypothesis("H11", 1, "Conviction adds beat the median stock over 20 sessions.", pop_h11, f"+20 session {VS}", 20, +1,
               "0 = the median tracked stock",
               if_supported="Conviction adds beat the median; keep them in shadow until you choose (no change).",
               if_refuted="Conviction adds lagged the median: no change; keep it in shadow."),
    Hypothesis("H12", 1, "Conviction adds beat your manual adds over the same dates (20 sessions).", pop_h12,
               f"+20 session {VS}; conviction − manual", 20, +1, "0 = your manual adds since the first conviction add",
               kind="two", placebo=None, groups=("conviction", "manual"),
               if_supported="The agent's adds beat yours over the same dates (no automatic change).",
               if_refuted="Your adds beat the agent's: no change; keep conviction in shadow."),
    Hypothesis("H13", 1, "With F9 (price weakness) on before results, the results are 'behind' more often.", pop_h13,
               "share of results reviews rated behind / miss, %; F9 on − F9 off", 0, +1,
               "0 = the base rate of 'behind' among results reviewed since live start", kind="two", placebo=None,
               groups=("F9 on", "F9 off"),
               if_supported="Price weakness foretells weak results; pm could weigh F9 before results (shadow candidate "
                            "pm~f9_results).",
               if_refuted="F9 stocks reported better: no change.",
               notes="F9 from the latest thesis_history row before the results day (its reason lines)"),
    Hypothesis("H14", 1, "Thesis state ranks forward returns: intact beats broken over 20 sessions.", pop_h14,
               f"+20 session {VS}; intact − broken", 20, +1, "0 = no difference by state", kind="two", placebo=None,
               groups=("intact", "broken"),
               if_supported="The thesis state ranks returns; keep it (no change).",
               if_refuted="Broken stocks beat intact ones: review the thesis flags (no automatic change).",
               notes="one sample per stock every 20 sessions from its first thesis evaluation; weakening reported apart"),
    Hypothesis("H15", 1, "Buys within 2 sessions before a board meeting show a larger worst move over 5 sessions.", pop_h15,
               "worst move in the 5 sessions after the call, %; near a meeting − others", 5, -1,
               "0 = buys with no board meeting within 2 sessions", kind="two", placebo=None,
               groups=("near a meeting", "others"),
               if_supported="Buying just before meetings costs a larger drawdown; the pm veto earns its keep (no change).",
               if_refuted="No larger drawdown near meetings: consider a shadow candidate pm~results_veto_off.",
               notes="any board meeting with a parsed date (a purpose not read counts, as in pm); agents zone, swing "
                     "(filled), conviction, manual"),
]
BY_ID = {h.id: h for h in HYPOTHESES}

DDL = ("CREATE TABLE IF NOT EXISTS hypotheses (id TEXT NOT NULL, version INTEGER NOT NULL, hash TEXT NOT NULL, "
       "registered_at TEXT, spec TEXT, PRIMARY KEY (id, version))")


def register(conn: sqlite3.Connection) -> list[str]:
    """Store each hypothesis version's hash the first time it is seen. Returns problems: an (id, version) whose stored
    hash differs (an edit without a version bump — never overwritten)."""
    from .util import now_ist
    conn.execute(DDL)
    problems = []
    for h in HYPOTHESES:
        got = conn.execute("SELECT hash FROM hypotheses WHERE id=? AND version=?", (h.id, h.version)).fetchone()
        hc = h.content_hash()
        if got is None:
            conn.execute("INSERT INTO hypotheses VALUES(?,?,?,?,?)", (h.id, h.version, hc,
                                                                   now_ist().isoformat(timespec="seconds"),
                                                                   json.dumps(h.spec(), default=str)))
        elif got[0] != hc:
            problems.append(f"{h.id} v{h.version} changed without a version bump (stored {got[0]}, now {hc})")
    return problems


def check(conn: sqlite3.Connection) -> list[str]:
    """register()'s problems without writing (for a read-only run)."""
    try:
        stored = {(r[0], r[1]): r[2] for r in conn.execute("SELECT id, version, hash FROM hypotheses")}
    except sqlite3.OperationalError:
        return []
    return [f"{h.id} v{h.version} changed without a version bump (stored {stored[(h.id, h.version)]}, now "
            f"{h.content_hash()})" for h in HYPOTHESES
            if (h.id, h.version) in stored and stored[(h.id, h.version)] != h.content_hash()]


def markdown() -> str:
    dirs = {1: "above", -1: "below", 0: "inside (two-sided)"}
    out = ["# Hypothesis register", "",
           "Generated from `tracker/hypotheses.py` (the commit that changed it is the registration date). Edit the code "
           "and bump the version; never edit this file.", "",
           f"Live data from {LIVE_START}. Minimums: 30 rows (each group for a comparison), 10 stocks, 10 sessions; "
           "H8 needs 20 filled swing trades. Status: insufficient below a minimum; supported when the 95% interval "
           "(2,000 draws, resampled by stock) is past the null in the predicted direction and the placebo is beaten "
           "after Holm across all 15; refuted when the interval is past it the other way; otherwise inconclusive. "
           "The default recommendation is no change.", ""]
    for h in HYPOTHESES:
        out += [f"## {h.id} v{h.version} — {h.claim}", "",
                f"- Metric: {h.metric}" + (f" (also reported at +{', +'.join(map(str, h.also))})" if h.also else ""),
                f"- Horizon: {h.horizon} sessions" if h.horizon else "- Horizon: the results day",
                f"- Predicted: effect {dirs[h.direction]} {h.null:g}" + (f" ({h.groups[0]} vs {h.groups[1]})"
                                                                          if h.kind == "two" else ""),
                f"- Baseline: {h.baseline}",
                f"- Kind: {h.kind}" + (f"; placebo: random stock-days ({h.placebo})" if h.kind == "one" else
                                       "; placebo: shuffled labels" if h.kind == "two" else
                                       "; placebo: random sign flips" if h.kind == "paired" else "; no placebo (drift)"),
                f"- Minimums: {h.min_n} rows, {h.min_stocks} stocks, {h.min_days} sessions",
                f"- Back-test prior: {'shown, never pooled' if h.prior else 'none'}",
                f"- Population: `{h.population.__name__}` (hash {h.content_hash()})"]
        if h.notes:
            out.append(f"- Notes: {h.notes}")
        out += [f"- If supported: {h.if_supported}", f"- If refuted: {h.if_refuted}", ""]
    return "\n".join(out)


def write_md(path: Path | None = None) -> Path:
    p = path or REVIEWS_DIR / "hypotheses.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".md.tmp")
    tmp.write_text(markdown())
    tmp.replace(p)
    return p


def main(argv: list[str] | None = None) -> None:
    a = list(sys.argv[1:] if argv is None else argv) or ["md"]
    if a[0] == "md":
        print(write_md())
    elif a[0] == "register":
        from .db import session
        with session() as conn:
            print("\n".join(register(conn)) or "registered")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
