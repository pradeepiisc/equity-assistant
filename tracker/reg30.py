"""
Order disclosures read without the LLM: SEBI's standard Reg 30 annexure for "Bagging / receiving of orders /
contracts" (circular SEBI/HO/CFD/CFD-PoD-1/P/CIR/2023/123, July 2023) and the cover letter's own sentence.

Almost every order filing since 2023 carries the annexure table — name of the entity awarding the order, significant
terms, domestic / international, nature, time period of execution, broad consideration or size. The figures the
dashboard needs (value, period, customer) are in it, often on page 2, while page 1 is an intimation letter.

  order_facts(pages, usd_inr)  → {value_cr, value_text, duration_months, customer, domestic, nature, terms, page, quote}
  order_line(facts)            → "₹136 Cr order (USD 14.63 Mn) over 36 months from an international AI foundation model
                                  developer — provision of GPU cloud computing and related services"
"""
from __future__ import annotations

import re
from datetime import date

from .util import _MONEY, _MONEY_SUFFIX, fmt_cr, money_to_crore, to_float

_OC1 = r"(?:work\s+orders?|purchase\s+orders?|orders?|contracts?|contacts?|letters?\s+of\s+(?:award|intent)|loa|loi|agreements?|projects?)(?:\s*\(\s*s\s*\))?"
_OC = rf"{_OC1}(?:\s*(?:/|\bor\b|\band\b|&)\s*{_OC1})*"
_THE = r"(?:the\s+|such\s+)?"

# label → its regex (SEBI's wording and the common variants); a field's value is the text up to the next label
LABELS: list[tuple[str, str]] = [
    ("customer", rf"name\s+of\s+{_THE}(?:entity|entities|party|parties|customer|client|company|authority|organi[sz]ation)"
                 rf"(?:\s*\(\s*s\s*\))?\s+(?:awarding|which\s+(?:has\s+)?awarded|that\s+(?:has\s+)?awarded|who\s+(?:has\s+)?awarded|"
                 rf"from\s+whom|placing|issuing)\s+{_THE}{_OC}(?:\s+(?:is|has\s+been|have\s+been)\s+(?:received|awarded|bagged))?"
                 rf"|name\s+of\s+{_THE}(?:entity|party|customer|client)\s+to\s+(?:which|whom)\s+{_THE}{_OC}\s+(?:is|has\s+been|have\s+been)\s+awarded"),
    ("terms", rf"significant\s+terms\s+(?:and|&)\s+conditions?\s+of\s+{_THE}{_OC}(?:\s+(?:awarded|received|bagged))?(?:\s*,?\s*in\s+brief)?"),
    ("awarded_by", rf"whether\s+{_THE}{_OC}\s+(?:has\s+been\s+|have\s+been\s+|is\s+|are\s+)?(?:awarded|received)\s+(?:by|from)\s+"
                   rf"(?:a\s+|the\s+)?domestic\s*(?:/|or)\s*international\s+(?:entity|entities|party|parties)"),
    ("nature", rf"nature\s+of\s+{_THE}{_OC}"),
    ("domestic", r"whether\s+(?:the\s+)?(?:supply\s+of\s+goods\s+)?(?:is\s+)?(?:in\s+)?domestic\s+or\s+international(?:\s+territory)?"),
    ("ordinary", rf"whether\s+{_THE}{_OC}\s+(?:is|are)\s+(?:in\s+the\s+)?(?:ordinary|normal)\s+course\s+of\s+business\s*\??"),
    ("period", rf"time\s+(?:period|frame|line)\s+(?:by|within)\s+which\s+{_THE}{_OC}\s+(?:is|are|has|have)\s+(?:to\s+be\s+|been\s+)?(?:executed|completed)?"
               r"|time\s+period\s+(?:for|of)\s+(?:the\s+)?execution|(?:execution|completion)\s+period"),
    ("size", rf"broad\s+consideration\s+(?:or|/)\s+size\s+of\s+{_THE}{_OC}|(?:broad\s+)?(?:consideration|size|value)\s+of\s+{_THE}{_OC}"),
    ("promoter", r"whether\s+(?:the\s+)?promoters?\s*/?[^?]{0,220}?\?(?:\s*if\s+yes,?\s+nature\s+of\s+interest\s+and\s+details\s+thereof)?"),
    ("rpt", rf"whether\s+{_THE}{_OC}\s+would\s+fall\s+within\s+related\s+party\s+transactions?\s*\??"
            r"(?:\s*if\s+yes,?\s+whether\s+the\s+same\s+is\s+done\s+at\s+[\"“”']?\s*arm[’'`s\s]*length\s*[\"“”']?)?"),
]
_LABEL_RX = [(k, re.compile(rx, re.I)) for k, rx in LABELS]
_ANNEX = re.compile(r"broad\s+consideration|size\s+of\s+(?:the\s+)?order|time\s+period\s+by\s+which|name\s+of\s+the\s+entity\s+awarding|"
                    r"bagging\s*/\s*receiving", re.I)

_NUM_TAIL = re.compile(r"(?:\s*(?:\||\*|\b\d{1,2}\s*[.)]|\s\d{1,2}|\(?\b(?:[a-i]|i{1,3}|iv|vi{0,3}|ix)\s*[.)]|sl\.?\s*no\.?|"
                       r"particulars|remarks|details))+\s*$", re.I)
_NUM_HEAD = re.compile(r"^(?:\s*(?:\||\*|:|-|–|—|\)|\(s\)|/|\bremarks\b|\bdetails\b|\d{1,2}\s*[.)](?=\s)|\(?(?:[a-i]|i{1,3}|iv|vi{0,3}|ix)\)(?=\s)))+\s*", re.I)
_LIGATURES = {"Ɵ": "ti", "Ʃ": "tt", "ﬁ": "fi", "ﬂ": "fl", "ﬀ": "ff", "ﬃ": "ffi", "ﬄ": "ffl", "’": "'", "\u00a0": " "}
_DUR = re.compile(r"(\d+(?:\.\d+)?)\s*(?:\(\s*[a-z\- ]+\)\s*)?(months?|years?|yrs?|days?|weeks?)\b", re.I)
_BY_MONTH = re.compile(r"\b(?:by|till|until|up\s*to|before|on\s+or\s+before)\s+(?:the\s+)?(?:\d{1,2}(?:st|nd|rd|th)?\s+)?"
                       r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[\s,'’-]*(\d{2,4})\b", re.I)
_MON = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_INR = re.compile(r"(?:rs\.?|inr|₹)\s*\d", re.I)
_NOT_STATED = re.compile(r"\b(confidential|not\s+disclosed|undisclosed|cannot\s+be\s+disclosed|n\.?a\.?|nil|not\s+applicable)\b", re.I)
_COVER_SKIP = re.compile(r"aggregat|cumulative|total\s+(value\s+of\s+)?orders|order\s*book|\bGDV\b|gross development|"
                         r"project\s+cost|estimated\s+value\s+of\s+the\s+project|turnover|revenue|authori[sz]ed capital", re.I)
_ORDER_WORD = re.compile(r"\b(orders?|contracts?|work\s+orders?|lo[ai]s?|letters?\s+of\s+(award|intent)|agreements?)\b", re.I)


def _sentences(text: str) -> list[str]:
    """Sentences, not split at "Rs." / "No." / "approx." or inside "1,250.50"."""
    t = re.sub(r"(?i)\b(rs|no|approx|nos|pvt|ltd|co)\.\s*", r"\1 ", text or "")
    return [x.strip() for x in re.split(r"(?<!\d)\.(?!\d)|\n\s*\n", t) if x.strip()]


def _clean(v: str) -> str:
    v = re.sub(r"\s+", " ", v or "").strip()
    for _ in range(3):
        v = _NUM_HEAD.sub("", v)
        v = _NUM_TAIL.sub("", v).strip()
    return v.strip(" .;,|")


def normalise(text: str) -> str:
    for a, b in _LIGATURES.items():
        text = text.replace(a, b)
    return text


def fields(text: str) -> dict[str, str]:
    """The annexure's label → value pairs (the first occurrence of each label)."""
    text = normalise(text or "")
    hits: list[tuple[int, int, str]] = []
    for key, rx in _LABEL_RX:
        m = rx.search(text)
        if m:
            hits.append((m.start(), m.end(), key))
    hits.sort()
    # a label found inside another label's span (e.g. "nature of order" inside a longer one) is not a field
    kept: list[tuple[int, int, str]] = []
    for h in hits:
        if kept and h[0] < kept[-1][1]:
            continue
        kept.append(h)
    out: dict[str, str] = {}
    for i, (s, e, key) in enumerate(kept):
        end = kept[i + 1][0] if i + 1 < len(kept) else min(len(text), e + 400)
        val = _clean(text[e:end])
        if val and key not in out:
            out[key] = val[:400]
    return out


def months_of(text: str, on: date | None = None) -> float | None:
    """Execution period in months: "36 (Thirty-six) months", "2 years", "180 days", "by March 2027"."""
    m = _DUR.search(text or "")
    if m:
        n, unit = float(m.group(1)), m.group(2).lower()
        if unit.startswith(("year", "yr")):
            return round(n * 12, 1)
        if unit.startswith("day"):
            return round(n / 30.4, 1)
        if unit.startswith("week"):
            return round(n / 4.35, 1)
        return n
    b = _BY_MONTH.search(text or "")
    if b and on:
        yr = int(b.group(2))
        yr = yr + 2000 if yr < 100 else yr
        months = (yr - on.year) * 12 + _MON[b.group(1).lower()[:3]] - on.month
        return float(months) if 0 < months <= 180 else None
    return None


_AMT = re.compile(r"(?P<cur>rs\.?|inr|₹)?\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*"
                  r"(?P<unit>lakh\s*crores?|crores?|cr\b\.?|crs\b|lakhs?|lacs?|million|mn\b|billion|bn\b)?", re.I)
_FX = re.compile(r"(?P<cur>usd|us\$|\$|eur|€)\s*(?P<num>\d[\d,]*(?:\.\d+)?)\s*(?P<unit>million|mn\b|billion|bn\b|thousand|k\b)?", re.I)
_NET = re.compile(r"excl(uding|\.|usive)?\b|without\s+(gst|tax)|net\s+of|before\s+(gst|tax)|ex[- ]gst", re.I)
_SHARE = re.compile(r"(company'?s|our|its)\s+share|share\s+of\s+the\s+company", re.I)
_RANGE_SEP = re.compile(r"^\s*(?:-|–|—|to|and)\s*$", re.I)


def _inr_amounts(text: str) -> list[tuple[float, int, int]]:
    """(₹ crore, start, end) for each rupee amount: a currency sign or a crore / lakh unit (a bare "36" isn't money)."""
    out = []
    for m in _AMT.finditer(text):
        cur, unit = (m.group("cur") or ""), (m.group("unit") or "").lower().replace(" ", "").rstrip(".")
        if not cur and not unit:
            continue
        try:
            num = float(m.group("num").replace(",", ""))
        except ValueError:
            continue
        if unit.startswith("lakhcrore"):
            cr = num * 1e5
        elif unit.startswith(("crore", "cr")):
            cr = num
        elif unit.startswith(("lakh", "lac")):
            cr = num / 100
        elif unit in ("million", "mn"):
            cr = num / 10
        elif unit in ("billion", "bn"):
            cr = num * 100
        else:                                     # "Rs. 45,38,85,993/-": rupees
            if num < 1e5:
                continue
            cr = num / 1e7
        out.append((cr, m.start(), m.end()))
    return out


def pick_inr(text: str, usd_inr: float = 88.0) -> tuple[float | None, bool]:
    """(₹ crore, ambiguous) for an order's size: the company's own rupee figure (USD 14.63 Mn ≈ INR 136 Cr → 136).
    Several figures: a range gives its lower end (ambiguous), the figure excluding GST or the company's own share wins,
    else the first one (ambiguous) — never the largest (a GST-inclusive total, a JV's whole value)."""
    if not text or (_NOT_STATED.search(text) and not re.search(r"\d", text)):
        return None, False
    t = re.sub(r"(?i)\b(rs|approx|no)\.\s*", r"\1 ", text)
    amts = _inr_amounts(_FX.sub(lambda m: " " * len(m.group(0)), t))   # "USD 14.63 Million" is not rupees
    if not amts:
        fx = list(_FX.finditer(t))
        if not fx:
            return None, False
        m = fx[0]
        num = float(m.group("num").replace(",", ""))
        unit = (m.group("unit") or "").lower()
        mult = {"million": 1e6, "mn": 1e6, "billion": 1e9, "bn": 1e9, "thousand": 1e3, "k": 1e3}.get(unit, 1)
        rate = usd_inr if m.group("cur").lower() in ("usd", "us$", "$") else usd_inr * 1.08
        v = num * mult * rate / 1e7
        return (round(v, 2) if v >= 0.01 else None), len(fx) > 1
    if len(amts) == 1:
        return round(amts[0][0], 2), False
    rng = inr_range(text)
    if rng:                                       # "Rs. 600 Cr. - Rs. 900 Cr.", "₹120 to ₹140 crore"
        return rng[0], True
    for v, st, en in amts:                        # "Rs 120 Crore (excluding GST)", "ex-GST value of Rs 120 Crore"
        after, before = t[en: en + 30], t[max(0, st - 25): st]
        if (_NET.search(after) and not re.search(r"includ", after.split(")")[0], re.I)) or _NET.search(before):
            return round(v, 2), False
    for v, st, en in amts:                        # "(Company's share Rs. 612 Crore)"
        if _SHARE.search(t[max(0, st - 40): st]):
            return round(v, 2), False
    return round(amts[0][0], 2), True


def inr_range(text: str) -> tuple[float, float] | None:
    """(low, high) when the size is a range of rupee figures."""
    t = re.sub(r"(?i)\b(rs|approx|no)\.\s*", r"\1 ", text or "")
    amts = _inr_amounts(_FX.sub(lambda m: " " * len(m.group(0)), t))
    for (a, _, ae), (b, bs, _) in zip(amts, amts[1:]):
        if _RANGE_SEP.match(t[ae:bs]):
            return round(min(a, b), 2), round(max(a, b), 2)
    return None


def inr_crore(text: str, usd_inr: float) -> float | None:
    return pick_inr(text, usd_inr)[0]


def _foreign(text: str) -> str | None:
    m = re.search(r"(usd|us\$|\$|eur|€)\s*(\d[\d,]*(?:\.\d+)?)\s*(million|mn|billion|bn|thousand|k)?", text or "", re.I)
    if not m:
        return None
    cur = {"us$": "USD", "$": "USD", "€": "EUR"}.get(m.group(1).lower(), m.group(1).upper())
    unit = (m.group(3) or "").lower()
    unit = {"million": " Mn", "mn": " Mn", "billion": " Bn", "bn": " Bn", "thousand": "K", "k": "K"}.get(unit, "")
    return f"{cur} {m.group(2)}{unit}"


def has_annexure(pages: list[str]) -> bool:
    return sum(len(_ANNEX.findall(p or "")) for p in pages) >= 2


def order_facts(pages: list[str], usd_inr: float = 88.0, on: date | None = None) -> dict | None:
    """The order the filing discloses, from its annexure table and cover letter; None when it states nothing usable."""
    best: dict | None = None
    pages = [normalise(p or "") for p in pages]
    for i, text in enumerate(pages, 1):
        if not text or not _ANNEX.search(text):
            continue
        f = fields(text)
        if len(f) < 2:
            continue
        f["page"] = i
        if best is None or len(f) > len(best):
            best = f
    f = dict(best or {})
    size = f.get("size") or ""
    value, ambiguous = pick_inr(size, usd_inr) if size else (None, False)
    source = "annexure" if value is not None else None
    quote = size
    cover_page = None
    if value is None:                 # the annexure says "as per the letter" / nothing: the cover letter's own sentence
        for i, text in enumerate(pages[:3], 1):
            for sent in _sentences(text):
                sent = re.sub(r"\s+", " ", sent)[:400]
                if not _ORDER_WORD.search(sent) or _COVER_SKIP.search(sent):
                    continue
                v, amb = pick_inr(sent, usd_inr)
                if v is not None:
                    value, ambiguous, quote, cover_page, source = v, amb, sent, i, "cover"
                    break
            if value is not None:
                break
    duration = months_of(f.get("period") or "", on)
    if duration is None:
        for text in pages[:2]:
            m = re.search(r"(?:over|for|within|during)\s+(?:a\s+)?(?:period\s+of\s+|tenure\s+of\s+)?"
                          r"(\d+(?:\.\d+)?\s*(?:\(\s*[a-z\- ]+\)\s*)?(?:months?|years?|days?))", text or "", re.I)
            if m:
                duration = months_of(m.group(1), on)
                break
    if value is None and duration is None and not f.get("customer"):
        return None
    domestic = f.get("domestic") or f.get("awarded_by") or ""
    dom = "international" if re.search(r"international|foreign|overseas", domestic, re.I) else \
        "domestic" if re.search(r"domestic|india", domestic, re.I) else None
    customer = f.get("customer")
    if customer and _NOT_STATED.search(customer) and len(customer) < 90:
        customer = None                     # "Not disclosed due to confidentiality"
    return {
        "value_cr": value,
        "value_source": source,           # annexure | cover — only an annexure figure skips the LLM read
        "range": inr_range(quote or size or ""),
        "ambiguous": ambiguous,           # a range or several figures: the LLM read decides
        "value_text": (size or quote or "")[:200] or None,
        "foreign": _foreign(size or quote or ""),
        "duration_months": duration,
        "customer": (customer or "")[:160] or None,
        "domestic": dom,
        "nature": (f.get("nature") or f.get("terms") or "")[:200] or None,
        "terms": (f.get("terms") or "")[:300] or None,
        "page": f.get("page") or cover_page,
        "quote": (quote or "")[:400] or None,
    }


def order_line(f: dict | None) -> str | None:
    """One line for the event: value, period, customer, nature."""
    if not f:
        return None
    v = f.get("value_cr")
    rng = f.get("range")
    line = (f"₹{rng[0]:,.0f}–{rng[1]:,.0f} Cr" if rng else fmt_cr(v)) if v is not None else "Order of undisclosed value"
    if v is not None:
        line += (f" ({f['foreign']})" if f.get("foreign") else "") + " order"
    d = f.get("duration_months")
    if d:
        line += f" over {round(d * 30.4):g} days" if d < 2 else f" over {d:g} months"
    cust, dom = f.get("customer"), f.get("domestic")
    if cust:
        line += f" from {cust}" + (f" ({dom})" if dom and dom not in cust.lower() else "")
    elif dom:
        line += f" from an undisclosed {dom} customer"
    nature = f.get("nature")
    if nature and nature.lower()[:40] not in line.lower() and (not cust or nature.lower()[:30] != cust.lower()[:30]):
        line += f" — {nature if len(nature) <= 140 else nature[:139].rstrip(' ,;-') + '…'}"
    return line[:320]


# ── NSE's XBRL twin of the filing (REG30_PARA_B_*.xml) ───────────────────────
# NameOfTheEntityAwardingTheOrdersOrContracts, AmountOfTheOrdersOrContracts (₹, unitRef INR),
# BroadConsiderationForTheOrdersOrContracts, TimePeriodByWhichTheOrdersOrContractsIsToBeExecuted,
# NatureOfOrdersOrContracts, WhetherOrdersOrContractsIsAwardedByDomesticOrInternationalEntity,
# DateOfBaggingOrReceivingOfOrdersOrContracts, TypeOfAnnouncement… (New / Update)

def _xml_fields(content: bytes) -> dict[str, tuple[str, dict]]:
    import xml.etree.ElementTree as ET
    root = ET.fromstring(content)
    out: dict[str, tuple[str, dict]] = {}
    for el in root.iter():
        tag = el.tag.rsplit("}", 1)[-1]
        txt = (el.text or "").strip()
        if txt and tag not in out:
            out[tag] = (txt, dict(el.attrib))
    return out


def _field(f: dict, *names: str) -> str | None:
    for n in names:
        for k, (v, _) in f.items():
            if k.lower().startswith(n.lower()):
                return v
    return None


def xbrl_order(content: bytes, usd_inr: float = 88.0) -> dict | None:
    """Order facts from the REG30_PARA_B XBRL; None when it isn't an order disclosure."""
    try:
        f = _xml_fields(content)
    except Exception:
        return None
    customer = _field(f, "NameOfTheEntityAwardingTheOrders", "NameOfTheEntityAwarding")
    amount = _field(f, "AmountOfTheOrdersOrContracts", "AmountOfOrders")
    broad = _field(f, "BroadConsiderationForTheOrders", "BroadConsideration") or ""
    if customer is None and amount is None and not broad:
        return None
    value = None
    if amount:
        try:
            unit = next((a for k, (v, a) in f.items() if k.lower().startswith("amountoftheorders")), {})
            raw = float(amount.replace(",", ""))
            cur = (unit.get("unitRef") or "INR").upper()
            value = raw / 1e7 * (usd_inr if cur.startswith("USD") else 1.0)
            value = round(value, 2) if value >= 0.01 else None      # never "₹0 lakh"
        except ValueError:
            value = None
    # the amount field is often keyed in crore or lakh: the company's own words decide when they disagree
    bv, bamb = pick_inr(broad, usd_inr) if broad and not _COVER_SKIP.search(broad.split(";")[0]) else (None, False)
    if bv is None and broad:
        first = next((x for x in _sentences(broad) if not _COVER_SKIP.search(x)), "")
        bv, bamb = pick_inr(first, usd_inr) if first else (None, False)
    if bv is not None and (value is None or abs(value / bv - 1) > 0.05):
        value = bv if not bamb or value is None else value
    period = _field(f, "TimePeriodByWhichTheOrders", "TimePeriod") or ""
    dom = _field(f, "WhetherOrdersOrContractsIsAwardedByDomesticOrInternational", "WhetherDomesticOrInternational") or ""
    date_s = _field(f, "DateOfBaggingOrReceivingOfOrders", "DateOfOccurrence")
    if customer and _NOT_STATED.search(customer) and len(customer) < 90:
        customer = None
    return {
        "value_cr": value,
        "value_text": broad[:200] or None,
        "foreign": _foreign(broad),
        "duration_months": months_of(period),
        "customer": (customer or "")[:160] or None,
        "domestic": "international" if re.search(r"international|foreign", dom, re.I) else
                    "domestic" if re.search(r"domestic", dom, re.I) else None,
        "nature": (_field(f, "NatureOfOrdersOrContracts", "NatureOfOrder") or "")[:200] or None,
        "terms": (_field(f, "SignificantTermsAndConditions") or "")[:300] or None,
        "page": None,
        "quote": broad[:400] or None,
        "date": date_s[:10] if date_s and re.match(r"\d{4}-\d{2}-\d{2}", date_s) else None,
    }
