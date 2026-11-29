"""
The P/E a small-cap investor would pay — the multiple behind each company's bear / base / bull prices (model.py).

  1. The kind of business sets the band: floor (de-rated) · typical · ceiling (re-rated), `pe.types` in tracker.yaml.
     The market won't pay a govt EPC contractor 40× however big its order book, and rarely pays a CDMO with
     multi-year contracts under 35×. The type also says what margin, ROCE and order cover are normal for it (9% is a
     good margin for EMS and a poor one for specialty chemicals). gpt-4.1 tags each company once
     (`python -m tracker pe-types`): type, share of recurring revenue, policy / demand tailwind. `pe.overrides` wins.
  2. Premiums and discounts on the typical P/E place the stock in its band:
       growth       EPS growth in the year after the valued one (what the market will look at then) — worth a higher
                    P/E only above the cost of capital (ROCE > 12%) or when it comes from existing capacity (capital
                    employed growing less than half as fast as revenue)
       margin       level vs the type's norm (scaled down when growth is low: quality without growth earns a modest
                    P/E) and direction (the last four periods vs the four before)
       ROCE         vs the type's norm — for growth on flat capital, where ROCE is heading
       visibility   order cover above the type's norm; order inflow (book-to-bill ≥ 1.2 +15%, < 0.8 −20%);
                    capacity being built (CWIP ≥ 30% of the block); recurring revenue
       tailwind     a policy / demand tailwind, counted only while orders or growth confirm it
       management   share of past concall commitments kept
       balance      debt ÷ EBITDA, CFO ÷ EBITDA, receivable days
       size         micro-caps and SME listings
  3. The base keeps today's valuation — the multiple the market pays now for the next twelve months' EPS, applied when
     the valued year is reported to the twelve months after it — and drifts 30% of the way toward the scorecard
     (`pe.drift`). The back-test (data/tracker/evals/pe-backtest-2026-11-29.md: the tracker rebuilt as of Aug 2024 – Feb
     2025, scored on FY26) found valuations sticky but pulled ~30% toward fundamentals in 18 months; capping at a
     scorecard bull or forcing a de-rating on "story" triggers both did worse.
  4. Bear and bull sit at the back-test's spread around the base (`pe.bear_x` 0.70, `pe.bull_x` 1.60; 0.60 bear for
     cyclicals); their P/E follows from the bear / bull earnings. Triggers — orders below revenue, commitments missed,
     margins falling — are shown and alerted (watch.py), not priced: in the back-test they did not predict falls.
  5. A company with new businesses (Sudeep's battery materials, Acutaas's semiconductor chemicals) is tagged with up to
     three segments and their share of profit in about three years; its band is the blend of the segments' bands.

No LLM at request time: everything is recomputed from stored data; the tags are read from `pe_types`.
"""
from __future__ import annotations

import hashlib
import json
import re
import sqlite3
import statistics
from datetime import date

from .config import COMPANIES_DIR
from .util import now_ist

DOWNTREND = ("Bearish", "Bearish Rally")
UPTREND = ("Strong Bullish", "Bullish Pullback")
CYCLICAL = ("commodity",)                     # mid-cycle margins in the estimate, a wider bear
INTRINSIC_RECURRING = ("cdmo", "ip_platform", "financial_platform")     # the band already prices the annuity
GUESS = [  # listed sector / profile → type, until gpt-4.1 has tagged the company
    (r"\bbank|nbfc|non.banking|housing finance|microfinance|lending|insurance", "lender"),
    (r"broking|wealth|asset management|\bamc\b|exchange|depositor", "financial_platform"),
    (r"\bepc\b|construction|contractor|civil|infra(structure)? projects", "epc"),
    (r"defen[cs]e|aerospace", "defence_niche"),
    (r"electronics manufacturing|\bems\b", "ems"),
    (r"hospital|healthcare|diagnostic|\bivf\b", "healthcare_svc"),
    (r"cdmo|crams|contract research", "cdmo"),
    (r"semiconductor|electronic.grade", "electronic_chemicals"),
    (r"batter|cathode|electrolyte|lithium", "energy_materials"),
    (r"speciality chem|specialty chem|\bapi\b|intermediates|agrochem", "specialty_chem"),
    (r"pharma", "pharma"),
    (r"software|saas|\bit\b|technology|platform", "ip_platform"),
    (r"steel|metal|alumin|copper|zinc|sugar|paper|textile|yarn|spinning|cement|fertili[sz]er|recycling|commodit|agri", "commodity"),
    (r"capital goods|engineering|electrical equipment|transformer|power (equipment|infrastructure|transmission)|railway|"
     r"industrial (equipment|machinery)|machinery|engines", "capital_goods"),
    (r"real estate|realty", "real_estate"),
    (r"hotel|hospitality|entertainment|media|cinema|events", "hospitality_media"),
    (r"distribut|trading|e-?commerce|marketplace", "distribution"),
    (r"fmcg|consumer|retail|apparel|footwear|jewel|food", "consumer"),
    (r"logistics|services|staffing", "services"),
    (r"auto|forging|casting|pipes|tubes|plastics|packaging|industrial|manufactur", "manufacturing"),
]

_bal_cache: dict[str, tuple[float, dict]] = {}


def types(settings: dict) -> dict:
    return (settings.get("pe") or {}).get("types") or {}


def _guess(conn: sqlite3.Connection, s) -> str:
    text = s["sector"] or ""
    try:
        r = conn.execute("SELECT sector, business_type FROM company_profiles WHERE sid=?", (s["sid"],)).fetchone()
        if r:
            text += f" {r['sector'] or ''} {r['business_type'] or ''}"
    except sqlite3.OperationalError:
        pass
    for rx, key in GUESS:
        if re.search(rx, text, re.I):
            return key
    return "generic"


def type_of(conn: sqlite3.Connection, s, settings: dict) -> dict:
    """The company's kind of business: `pe.overrides` → the gpt-4.1 tag → a guess from the listed sector."""
    ts = types(settings)
    try:
        row = conn.execute("SELECT * FROM pe_types WHERE sid=?", (s["sid"],)).fetchone()
    except sqlite3.OperationalError:
        row = None
    tag = dict(row) if row else {}
    ov = ((settings.get("pe") or {}).get("overrides") or {}).get(s["sid"])
    if ov in ts:
        key, source = ov, "your override"
    elif tag.get("type") in ts:
        try:
            from llm.client import get_model_name
            who = get_model_name(tag.get("model"))
        except Exception:
            who = tag.get("model") or "the model"
        key, source = tag["type"], f"tagged by {who}"
    else:
        key, source = _guess(conn, s), "guessed from the listed sector (not tagged yet)"
        key = key if key in ts else "generic"
    out = {"key": key, **ts[key], "source": source, "recurring_pct": tag.get("recurring_pct"),
           "order_driven": tag.get("order_driven"), "tailwind": tag.get("tailwind"),
           "tailwind_why": tag.get("tailwind_why"), "reason": tag.get("reason"), "segments": None}
    try:
        segs = json.loads(tag.get("segments") or "[]") if ov not in ts else []
    except ValueError:
        segs = []
    segs = [g for g in segs if isinstance(g, dict) and g.get("type") in ts and (g.get("profit_share_3y_pct") or 0) >= 10]
    tot = sum(g["profit_share_3y_pct"] for g in segs)
    if len(segs) >= 2 and tot > 0:
        # a company with new businesses: the band is the blend of its segments' bands, by their profit in ~3 years
        w = [(ts[g["type"]], g["profit_share_3y_pct"] / tot) for g in segs]
        for f in ("floor", "mid", "ceil"):
            out[f] = sum(b[f] * x for b, x in w)
        for f in ("opm", "roce"):
            have = [(b[f], x) for b, x in w if b.get(f)]
            if have:
                out[f] = sum(v * x for v, x in have) / sum(x for _, x in have)
        out["label"] = " · ".join(f"{ts[g['type']]['label']} {g['profit_share_3y_pct'] / tot:.0%}" for g in segs) + " (profit in ~3 years)"
        out["segments"] = [{"type": g["type"], "what": g.get("what"), "now_pct": g.get("profit_share_now_pct"),
                            "in_3y_pct": round(g["profit_share_3y_pct"] / tot * 100)} for g in segs]
    return out


# ── inputs ──────────────────────────────────────────────────────────────────

def balance(folder: str | None) -> dict:
    """ROCE, debt, capacity being built, cash conversion, receivable days, and two-year growth of revenue and of
    capital employed — from the company's latest Screener file (cached by file time)."""
    from . import model

    if not folder:
        return {}
    files = sorted((COMPANIES_DIR / folder / "financials").glob("*_financials_*.txt"))
    if not files:
        return {}
    f = files[-1]
    mt = f.stat().st_mtime
    hit = _bal_cache.get(str(f))
    if hit and hit[0] == mt:
        return hit[1]
    text = f.read_text(errors="replace")
    out: dict = {}
    m = re.search(r"^ROCE\s+(-?[\d.]+)\s*%", text, re.M)
    out["roce"] = float(m.group(1)) if m else None
    bc, br = model._section(text, "Balance Sheet")
    pc, pr = model._section(text, "Annual Profit & Loss")
    cc, cr = model._section(text, "Cash Flow Statement")
    kc, kr = model._section(text, "Historical Key Ratios")

    def last(rows, cols, name):
        vals = [v for v in (rows.get(name) or [])[:len(cols)] if v is not None]
        return vals[-1] if vals else None

    def at(rows, cols, name, col):
        v = rows.get(name) or []
        i = cols.index(col)
        return v[i] if i < len(v) else None

    out["debt"] = last(br, bc, "Borrowings")
    fa, cw = last(br, bc, "Fixed Assets"), last(br, bc, "CWIP")
    out["cwip_ratio"] = round(cw / fa, 2) if fa and cw is not None and fa > 0 else None
    key = next((k for k in cr if k.startswith("CFO/EBITDA")), None)
    ce = [v for v in (cr.get(key) or [])[:len(cc)] if v is not None] if key else []
    out["cfo_ebitda"] = round(statistics.mean(ce[-3:])) if ce else None
    out["debtor_days"] = last(kr, kc, "Debtor Days")
    mar = [c for c in pc if c.startswith("Mar ") and c in bc][-3:]
    if len(mar) == 3:
        s0 = at(pr, pc, "Sales", mar[0]) or at(pr, pc, "Revenue", mar[0])
        s1 = at(pr, pc, "Sales", mar[2]) or at(pr, pc, "Revenue", mar[2])
        ce0 = sum(at(br, bc, k, mar[0]) or 0 for k in ("Equity Capital", "Reserves", "Borrowings"))
        ce1 = sum(at(br, bc, k, mar[2]) or 0 for k in ("Equity Capital", "Reserves", "Borrowings"))
        if s0 and s1 and s0 > 0 and ce0 > 0:
            out["rev_growth_2y"], out["ce_growth_2y"] = round(s1 / s0 - 1, 3), round(ce1 / ce0 - 1, 3)
    _bal_cache[str(f)] = (mt, out)
    return out


def inputs(conn: sqlite3.Connection, s, h: dict, est: dict, close: float | None, t: dict) -> dict:
    from . import model

    per = h["per_year"]
    acts = [p for p in h["periods"] if p["sales"] is not None]
    ttm = acts[-per:]
    ttm_sales = sum(p["sales"] for p in ttm)
    ttm_ebitda = sum(p["ebitda"] for p in ttm) if all(p["ebitda"] is not None for p in ttm) else None
    ttm_pat = sum(p["pat"] for p in ttm) if all(p["pat"] is not None for p in ttm) else None
    yrs = est.get("years") or []
    b = balance(s["folder"])
    # EPS growth in the year after the valued one (FY+2 over FY+1), else a year's growth from the trailing year to FY+1
    eps1, eps2 = (yrs[1].get("eps") if len(yrs) > 1 else None), (yrs[2].get("eps") if len(yrs) > 2 else None)
    g = None
    if eps1 and eps1 > 0 and eps2 and eps2 > 0:
        g = (eps2 / eps1 - 1) * 100
    elif eps1 and eps1 > 0 and ttm_pat and ttm_pat > 0 and yrs[1].get("pat"):
        span = max(1.0, (date(yrs[1]["fy"], 3, 31) - date.fromisoformat(str(acts[-1]["end"])[:10])).days / 365.25)
        g = ((yrs[1]["pat"] / ttm_pat) ** (1 / span) - 1) * 100
    g = round(max(-20.0, min(60.0, g)), 1) if g is not None else None
    # today's valuation: the multiple the market pays now for the next twelve months' EPS (the rest of this fiscal year,
    # then the next), applied when the next year is reported to the twelve months after it — as a P/E on next year's EPS
    eps0 = yrs[0].get("eps") if yrs else None
    fwd = hold = None
    if close and eps1 and eps1 > 0:
        left = max(0.0, min(12.0, (date(yrs[0]["fy"], 3, 31) - now_ist().date()).days / 30.44))
        a = left / 12 if eps0 and eps0 > 0 else 0.0
        fwd = close / (a * (eps0 or 0) + (1 - a) * eps1)
        hold = fwd * ((eps2 if eps2 and eps2 > 0 else eps1) / eps1)
    q = [p for p in acts if p.get("ebitda") is not None and p["sales"]]
    trend = None                   # margin, the last four periods vs the four before
    if len(q) >= 2 * per:
        now_m = sum(p["ebitda"] for p in q[-per:]) / sum(p["sales"] for p in q[-per:]) * 100
        then_m = sum(p["ebitda"] for p in q[-2 * per:-per]) / sum(p["sales"] for p in q[-2 * per:-per]) * 100
        trend = round(now_m - then_m, 1)
    opm = yrs[1].get("opm") if len(yrs) > 1 else None
    recent = [p["ebitda"] / p["sales"] * 100 for p in q[-2:]]
    if recent and (trend or 0) > 0:
        opm = max(opm or 0, statistics.mean(recent))        # a rising margin is judged where it is now
    opm = opm if opm is not None else est.get("opm_ttm")
    light = b.get("rev_growth_2y") is not None and b["rev_growth_2y"] > 0.15 and b["ce_growth_2y"] < b["rev_growth_2y"] / 2
    roce = b.get("roce")
    roce_fwd = roce
    if light and roce is not None and ttm_ebitda and ttm_ebitda > 0 and len(yrs) > 1 and yrs[1].get("ebitda"):
        roce_fwd = round(roce * max(0.5, min(2.5, yrs[1]["ebitda"] / ttm_ebitda)), 1)
    pace = est.get("pace") or {}
    cover = round(pace["book"] / ttm_sales, 2) if pace.get("book") and ttm_sales else None
    order_book = bool(cover and cover >= 0.5)
    dlv = est.get("delivery") or {}
    hit, hit_n = (dlv.get("kept"), dlv.get("checked", 0)) if dlv else model.delivery_record(conn, s["sid"])
    sh = est.get("shares_cr")
    g_next = yrs[1].get("sales_yoy") if len(yrs) > 1 else None
    confirmed = (pace.get("b2b") or 0) >= 1.2 if order_book else (g_next or 0) >= 15
    keys = s.keys()
    return {"g": g, "fy": (yrs[1]["label"].rstrip("E") if len(yrs) > 1 else "FY+1"), "fwd": round(fwd, 1) if fwd else None,
            "fwd_fy": round(close / eps1, 1) if close and eps1 and eps1 > 0 else None,
            "hold": round(hold, 1) if hold else None, "opm": round(opm, 1) if opm is not None else None, "trend": trend, "roce": roce, "roce_fwd": roce_fwd,
            "capital_light": bool(light), "cover": cover, "order_book": order_book, "b2b": pace.get("b2b"),
            "capacity": (b.get("cwip_ratio") or 0) >= 0.3, "cwip_ratio": b.get("cwip_ratio"),
            "recurring_pct": t.get("recurring_pct"), "tailwind_tag": t.get("tailwind"),
            "tailwind_why": t.get("tailwind_why"), "tailwind_ok": t.get("tailwind") in ("strong", "moderate") and confirmed,
            "hit": hit, "hit_n": hit_n or 0,
            "de": round(b["debt"] / ttm_ebitda, 1) if b.get("debt") is not None and ttm_ebitda and ttm_ebitda > 0 else None,
            "cfo_ebitda": b.get("cfo_ebitda"), "debtor_days": b.get("debtor_days"),
            "mcap": round(close * sh) if close and sh else None, "sme": bool(s["is_sme"]) if "is_sme" in keys else False,
            "phase": s["phase"] if "phase" in keys else None}


# ── the scorecard ───────────────────────────────────────────────────────────

def premiums(t: dict, x: dict, case: str) -> dict[str, tuple[float, str]]:
    """Premium (+) or discount (−) on the type's typical P/E, with its reason, under the bear / base / bull story."""
    g, opm, trend, inflow, capacity, tail = x["g"], x["opm"], x["trend"], x["b2b"], x["capacity"], x["tailwind_ok"]
    if case == "bear":
        g = g / 2 if g is not None else None
        opm = opm - min(3.0, max(0.5, abs(opm) / 5)) if opm is not None else None
        trend, inflow, capacity, tail = min(trend or 0, 0), (0.7 if x["order_book"] else None), False, False
    elif case == "bull":
        g = g + 8 if g is not None else None
        opm = opm + min(2.0, max(0.5, abs(opm) / 5)) if opm is not None else None
        trend, inflow = max(trend or 0, 2), (1.3 if x["order_book"] else None)
        capacity, tail = capacity or x["order_book"], x["tailwind_tag"] in ("strong", "moderate")
    p: dict[str, tuple[float, str]] = {}
    lender = t["key"] == "lender"
    roce = x["roce_fwd"]
    if g is not None:
        vg = 1.0 if lender else max(0.0, min(1.5, ((roce if roce is not None else 15) - 12) / 12))
        if x["capital_light"]:
            vg = max(vg, 1.0)                  # growth on existing capacity needs little new capital
        v = max(-0.45, min(0.35, 0.025 * (g - 18) * (vg if g > 18 else 1)))
        p["growth"] = (v, f"EPS growth {g:.0f}% after {x['fy']}" + (f", at {roce:.0f}% ROCE" if g > 18 and vg < 1 and roce is not None else ""))
    qs = max(0.3, min(1.0, (g if g is not None else 15) / 15))   # quality without growth earns a modest P/E
    if not lender:
        if opm is not None and t.get("opm"):
            v = max(-0.25, min(0.25, 0.02 * (opm - t["opm"])))
            p["margin"] = (v * qs if v > 0 else v, f"margin {opm:.1f}% vs ~{t['opm']:g}% for the type")
        if trend is not None and trend:
            v = 0.10 if trend >= 4 else 0.05 if trend >= 2 else -0.10 if trend <= -4 else -0.05 if trend <= -2 else 0.0
            p["margin_trend"] = (v, f"margin {trend:+.1f} pts on a year ago")
        if roce is not None and t.get("roce"):
            v = max(-0.15, min(0.15, 0.01 * (roce - t["roce"])))
            p["roce"] = (v * qs if v > 0 else v, f"ROCE {roce:.0f}%" + (" where it is heading" if roce != x["roce"] else "")
                         + f" vs ~{t['roce']:g}%")
        vis, why = 0.0, []
        if x["order_book"]:
            c = max(0.0, min(0.10, 0.04 * ((x["cover"] or 0) - t.get("book", 1.5))))
            if c:
                vis += c
                why.append(f"order book {x['cover']:.1f}× revenue")
            if inflow is not None:
                vis += 0.15 if inflow >= 1.2 else 0.05 if inflow >= 1.0 else -0.05 if inflow >= 0.8 else -0.20
                why.append(f"order inflow {inflow:.1f}× revenue")
        if capacity:
            vis += 0.10
            why.append("capacity being built" if case != "bull" or x["capacity"] else "capacity / orders on time")
        rp = x["recurring_pct"]
        if rp is not None and rp >= 50 and t["key"] not in INTRINSIC_RECURRING:
            vis += 0.10
            why.append(f"{rp:.0f}% recurring revenue")
        if why:
            p["visibility"] = (max(-0.25, min(0.35, vis)), ", ".join(why))
    if tail:
        p["tailwind"] = (0.10, "policy / demand tailwind" + (", confirmed by orders" if x["order_book"] and case == "base" else ""))
    if x["hit"] is not None and x["hit_n"] >= 4:
        v = 0.05 if x["hit"] >= 0.8 else -0.15 if x["hit"] < 0.5 else 0.0
        p["management"] = (v, f"{x['hit']:.0%} of {x['hit_n']} checked commitments kept")
    bs, why = 0.0, []
    if x["de"] is not None and x["de"] > 2:
        bs -= 0.15 if x["de"] > 3 else 0.07
        why.append(f"debt {x['de']:.1f}× EBITDA")
    if x["cfo_ebitda"] is not None and x["cfo_ebitda"] < 60:
        bs -= 0.15 if x["cfo_ebitda"] < 40 else 0.07
        why.append(f"cash from operations {x['cfo_ebitda']:.0f}% of EBITDA")
    if (x["debtor_days"] or 0) > 180:
        bs -= 0.10
        why.append(f"receivables {x['debtor_days']:.0f} days")
    if bs:
        p["balance_sheet"] = (bs, ", ".join(why))
    if x["mcap"] and (x["mcap"] < 500 or x["sme"]):
        p["size"] = (-0.20, f"micro-cap / SME (₹{x['mcap']:,.0f} Cr)")
    elif x["mcap"] and x["mcap"] < 2000:
        p["size"] = (-0.10, f"small company (₹{x['mcap']:,.0f} Cr)")
    return {k: (round(v, 3), w) for k, (v, w) in p.items() if v}


def multiple(t: dict, prem: dict, case: str) -> float:
    v = t["mid"] * (1 + max(-0.5, min(0.6, sum(v for v, _ in prem.values()))))
    if case == "base":
        return max(t["floor"] * 1.15, min(t["ceil"] * 0.85, v))
    return max(t["floor"], min(t["ceil"], v))


def _memo_multiple(memo: dict | None) -> float | None:
    """The memo's base multiple — only from a memo written with the scorecard in its prompt."""
    if not memo or memo.get("_pe_scorecard") is None:
        return None
    v = memo.get("valuation") or {}
    if not str(v.get("metric") or "P/E").upper().startswith("P"):
        return None
    try:
        m = float(str((v.get("base") or {}).get("multiple")).replace("×", "").replace("x", "").strip())
    except (TypeError, ValueError):
        return None
    return m if 2 < m < 300 else None


def assess(conn: sqlite3.Connection, s, h: dict, est: dict, close: float | None, settings: dict,
           memo: dict | None = None) -> dict:
    """The base P/E on the next fiscal year's EPS, the scorecard behind it, the bear / bull spread and the triggers."""
    from . import model

    cfg = settings.get("pe") or {}
    t = type_of(conn, s, settings)
    x = inputs(conn, s, h, est, close, t)
    prem = premiums(t, x, "base")
    score = multiple(t, prem, "base")
    today, hold = model.current_pe(h, close, est.get("shares_cr")), x["hold"]
    trig = []
    if x["order_book"] and x["b2b"] is not None and x["b2b"] < 1.0:
        trig.append(("inflow", f"order inflow {x['b2b']:.1f}× revenue (the book is not being refilled)"))
    if x["hit"] is not None and x["hit_n"] >= 4 and x["hit"] < 0.6:
        trig.append(("commitments", f"only {x['hit']:.0%} of {x['hit_n']} checked commitments kept"))
    if x["trend"] is not None and x["trend"] <= -2:
        trig.append(("margin", f"margin {x['trend']:+.1f} pts on a year ago"))
    drift = float(cfg.get("drift", 0.3))
    now = (f"today {today:.0f}× trailing, {x['fwd_fy']:.0f}× {x['fy']} EPS" if today and x["fwd_fy"]
           else f"{x['fwd_fy']:.0f}× {x['fy']} EPS today" if x["fwd_fy"] else "no meaningful P/E today")
    if hold:
        base = hold * (score / hold) ** drift
        rule = (f"base keeps today's valuation ({hold:.0f}× on {x['fy']} EPS by then) and drifts {drift:.0%} of the way "
                f"to the scorecard's {score:.0f}× — {base:.0f}×")
    else:
        base, rule = score, "no meaningful P/E today: base at the scorecard"
    memo_note = None
    mb = _memo_multiple(memo)              # a memo written with the scorecard may move the base it was shown by ±20%
    if mb and base:
        adj = max(base * 0.8, min(base * 1.2, mb))
        if abs(adj - base) >= 0.5:
            memo_note = f"the memo moved the base to {adj:.0f}× (it asked {mb:g}×; ±20% allowed)"
            base = adj
    cyc = t["key"] in CYCLICAL
    bear_x = float(cfg.get("bear_x_cyclical", 0.60) if cyc else cfg.get("bear_x", 0.70))
    bull_x = float(cfg.get("bull_x", 1.60))
    return {"type": {"key": t["key"], "label": t.get("label") or t["key"], "band": [round(t["floor"]), round(t["mid"]), round(t["ceil"])],
                     "source": t["source"], "reason": t.get("reason"), "tailwind": t.get("tailwind"),
                     "tailwind_why": t.get("tailwind_why"), "recurring_pct": t.get("recurring_pct"), "segments": t.get("segments")},
            "scorecard": round(score, 1), "today": today, "hold": round(hold, 1) if hold else None, "now": now, "rule": rule,
            "triggers": [w for _, w in trig], "trigger_kinds": [k for k, _ in trig], "memo": memo_note,
            "base_pe": round(base, 1), "drift": drift, "bear_x": bear_x, "bull_x": bull_x, "cyclical": cyc,
            "premiums": [{"factor": k, "pct": round(v * 100), "why": w} for k, (v, w) in sorted(prem.items(), key=lambda kv: -abs(kv[1][0]))],
            "inputs": x}


# ── tagging (gpt-4.1, once per company) ─────────────────────────────────────

TAG_PROMPT = """Classify an Indian listed company for valuation. The market prices each kind of business in its own P/E
band, so say which kind this is (by where most of its profit comes from), how much of its revenue recurs, and whether a
policy or demand tailwind is behind it.

Company: {name} ({sid}). Listed sector: {sector}.

SOURCES
{sources}

KINDS OF BUSINESS (key: description)
{types}

Return ONE JSON object:
{{"type": "one key from the list",
  "reason": "one line: why this kind, naming the main products / customers",
  "recurring_pct": 0-100 (share of revenue under multi-year contracts, subscriptions, royalties, AUM / transaction fees,
                   long-term supply agreements or O&M — not repeat one-off orders),
  "order_driven": true | false (revenue is mainly executed from a disclosed order book),
  "tailwind": "strong | moderate | none | headwind",
  "tailwind_why": "one line naming the policy or demand driver (PLI, defence indigenisation, power capex, China+1 ...), or empty",
  "segments": [{{"type": "one key from the list", "what": "the business in 3-6 words",
                 "profit_share_now_pct": 0-100, "profit_share_3y_pct": 0-100}}]}}
"segments": 1-3 entries covering where profit comes from now and in about three years (each column adds to 100). List a
new business only when the sources show committed capacity, capex, customers or management targets for it — e.g. a
pharma-excipients maker building a battery-materials plant, or an intermediates maker opening a semiconductor-chemicals
plant. Use only the sources. When torn between two kinds, pick the one the market pays less for. JSON only."""

TYPE_HINTS = {
    "commodity": "metals, sugar, paper, textiles / yarn, basic chemicals, cement, recycling, agri processing — spread businesses",
    "epc": "construction and EPC contractors for government / infra projects (roads, water, buildings, railways civil)",
    "capital_goods": "engineered equipment sold against orders: power, T&D, rail equipment, turbines, industrial machinery",
    "defence_niche": "defence / aerospace electronics and systems, niche technology needing approvals",
    "ems": "electronics manufacturing services, ODM, contract assembly",
    "manufacturing": "industrial, auto-component, pipes, plastics, packaging and other general manufacturing (no big order book)",
    "specialty_chem": "specialty chemicals, APIs, advanced intermediates sold product by product",
    "pharma": "pharma formulations / branded or generic medicines",
    "cdmo": "CDMO / CRDMO / contract manufacturing for innovators under multi-year contracts",
    "energy_materials": "battery and energy-transition materials: cathode / anode materials, electrolytes and additives, lithium, solar materials",
    "electronic_chemicals": "semiconductor and electronic-grade chemicals, high-purity materials and specialty gases for chip and display makers",
    "consumer": "branded consumer products, retail, QSR, consumer durables",
    "distribution": "distributors, traders, e-commerce / quick commerce, B2B marketplaces — thin margins, fast turns",
    "ip_platform": "software, SaaS, IT platforms, content / music IP and other annuity-like income",
    "financial_platform": "wealth management, broking, AMCs, exchanges, depositories, fintech fee income",
    "lender": "banks, NBFCs, housing finance, microfinance, insurers",
    "healthcare_svc": "hospitals, IVF / speciality clinics, diagnostics",
    "services": "B2B services, logistics, staffing, IT services, engineering services",
    "hospitality_media": "hotels, cinemas, entertainment, events, media",
    "real_estate": "real estate developers",
    "generic": "none of these",
}


def _sources(conn: sqlite3.Connection, s) -> str:
    parts = []
    try:
        r = conn.execute("SELECT description, sector, business_type, products, end_markets FROM company_profiles WHERE sid=?",
                         (s["sid"],)).fetchone()
    except sqlite3.OperationalError:
        r = None
    if r:
        parts.append(f"PROFILE: {r['description'] or ''} Sector: {r['sector'] or ''}. Type: {r['business_type'] or ''}. "
                     f"Products: {r['products'] or ''}. End-markets: {(r['end_markets'] or '')[:600]}")
    v = conn.execute("SELECT view FROM company_view WHERE sid=?", (s["sid"],)).fetchone()
    if v:
        view = json.loads(v["view"] or "{}")
        parts.append("VIEW: " + json.dumps({k: view.get(k) for k in ("what_it_does", "story", "sector_drivers", "delivery")},
                                           ensure_ascii=False)[:1800])
    n = conn.execute("SELECT period, note FROM company_notes WHERE sid=? ORDER BY period_end DESC LIMIT 1", (s["sid"],)).fetchone()
    if n:
        parts.append(f"LATEST QUARTER NOTE {n['period']}: {(n['note'] or '')[:1500]}")
    tw = conn.execute("SELECT section, COALESCE(text, metric) t FROM doc_facts WHERE sid=? AND verified >= 0.5 AND section IN "
                      "('tailwind','headwind','policy') ORDER BY id DESC LIMIT 8", (s["sid"],)).fetchall()
    if tw:
        parts.append("FROM FILINGS: " + " | ".join(f"[{r['section']}] {(r['t'] or '')[:140]}" for r in tw))
    return "\n".join(parts) or "(only the listed sector is known)"


def tag(conn: sqlite3.Connection, s, settings: dict) -> dict | None:
    from . import extract

    ts = types(settings)
    prompt = TAG_PROMPT.format(name=s["name"] or s["sid"], sid=s["sid"], sector=s["sector"] or "n/a", sources=_sources(conn, s),
                               types="\n".join(f"- {k}: {TYPE_HINTS.get(k, v.get('label', k))}" for k, v in ts.items()))
    key = hashlib.sha256(prompt.encode()).hexdigest()[:24]
    client = (settings.get("pe") or {}).get("tag_client") or settings["llm"]["client"]
    out = extract.llm_json(conn, {**settings, "llm": {**settings["llm"], "client": client}}, prompt, purpose="pe_type",
                           sid=s["sid"], max_tokens=600, cache_name=f"petype_{s['sid']}_{key}",
                           system="You are a senior Indian small-cap equity analyst. Output strict JSON only.")
    if not isinstance(out, dict) or out.get("type") not in ts:
        return None
    try:
        rp = max(0.0, min(100.0, float(out.get("recurring_pct")))) if out.get("recurring_pct") is not None else None
    except (TypeError, ValueError):
        rp = None
    tw = str(out.get("tailwind") or "").strip().lower()
    segs = []
    for g in out.get("segments") or []:
        if isinstance(g, dict) and g.get("type") in ts:
            def share(v):
                try:
                    return max(0.0, min(100.0, float(v)))
                except (TypeError, ValueError):
                    return 0.0
            segs.append({"type": g["type"], "what": str(g.get("what") or "")[:60],
                         "profit_share_now_pct": share(g.get("profit_share_now_pct")), "profit_share_3y_pct": share(g.get("profit_share_3y_pct"))})
    row = {"sid": s["sid"], "type": out["type"], "recurring_pct": rp, "order_driven": 1 if out.get("order_driven") is True else 0,
           "tailwind": tw if tw in ("strong", "moderate", "none", "headwind") else None,
           "tailwind_why": str(out.get("tailwind_why") or "")[:240] or None, "reason": str(out.get("reason") or "")[:300] or None,
           "model": client, "inputs_hash": key, "created_at": now_ist().isoformat(timespec="seconds"),
           "segments": json.dumps(segs) if segs else None}
    conn.execute("INSERT OR REPLACE INTO pe_types(sid, type, recurring_pct, order_driven, tailwind, tailwind_why, reason, model, "
                 "inputs_hash, created_at, segments) VALUES(:sid, :type, :recurring_pct, :order_driven, :tailwind, :tailwind_why, "
                 ":reason, :model, :inputs_hash, :created_at, :segments)", row)
    return row


def refresh(conn: sqlite3.Connection, settings: dict, deadline=lambda: True, limit: int = 2) -> dict:
    """Tag held and watched companies that have no tag yet (held first) — after the one-off batch has run."""
    from . import extract

    out = {"tagged": 0, "failed": 0, "deferred_budget": False}
    if not conn.execute("SELECT 1 FROM kv WHERE k='pe_types_batch_done'").fetchone():
        return out
    rows = conn.execute("SELECT s.* FROM stocks s LEFT JOIN pe_types p USING(sid) WHERE (s.in_portfolio=1 OR s.in_watchlist=1) "
                        "AND p.sid IS NULL ORDER BY s.in_portfolio DESC, s.sid LIMIT ?", (limit,)).fetchall()
    for s in rows:
        if not deadline():
            break
        if not extract.can_spend(conn, settings, 2500, 300, "pe_type"):
            out["deferred_budget"] = True
            break
        try:
            ok = tag(conn, s, settings)
            conn.commit()
            out["tagged" if ok else "failed"] += 1
        except extract.BudgetExceeded:
            out["deferred_budget"] = True
            break
        except Exception as exc:
            conn.rollback()
            out["failed"] += 1
            print(f"pe type {s['sid']}: {exc.__class__.__name__}: {exc}")
    return out


def run_batch(all_: bool = False, sids: list[str] | None = None, workers: int = 4) -> dict:
    """Tag held and watched companies — every one with `all_`, else the untagged — `workers` at a time."""
    import threading
    from concurrent.futures import ThreadPoolExecutor

    from . import extract
    from .config import load_settings
    from .db import session

    settings = load_settings()
    with session() as conn:
        rows = conn.execute("SELECT s.sid, p.sid tagged FROM stocks s LEFT JOIN pe_types p USING(sid) "
                            "WHERE (s.in_portfolio=1 OR s.in_watchlist=1) ORDER BY s.in_portfolio DESC, s.sid").fetchall()
    todo = [r["sid"] for r in rows if (sids is None or r["sid"] in sids) and (all_ or sids is not None or not r["tagged"])]
    lock, stop = threading.Lock(), threading.Event()
    out = {"queued": len(todo), "tagged": 0, "failed": 0, "skipped_budget": 0}

    def one(sid: str) -> None:
        if stop.is_set():
            return
        with session() as conn:
            if not extract.can_spend(conn, settings, 2500, 300, "pe_type"):
                stop.set()
                with lock:
                    out["skipped_budget"] += 1
                return
            s = conn.execute("SELECT * FROM stocks WHERE sid=?", (sid,)).fetchone()
            try:
                ok = tag(conn, s, settings)
                conn.commit()
            except Exception as exc:
                conn.rollback()
                ok = None
                print(f"pe type {sid}: {exc.__class__.__name__}: {exc}", flush=True)
        with lock:
            out["tagged" if ok else "failed"] += 1

    with ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        list(ex.map(one, todo))
    if (all_ or sids is None) and not stop.is_set():
        with session() as conn:
            conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES('pe_types_batch_done', ?, ?)",
                         (f'"{now_ist().date().isoformat()}"', now_ist().isoformat(timespec="seconds")))
            conn.commit()
    return out
