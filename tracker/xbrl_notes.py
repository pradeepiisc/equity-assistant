"""
What an XBRL-only filing says (since 2026-11-29).

NSE files a machine-readable copy (XBRL) of many Reg 30 disclosures next to, or instead of, the PDF. When no PDF
announcement took it as its copy, its event showed only the exchange's line ("… has informed the Exchange about Change
in Directors/KMP/SMP/Auditor/RTA"). The XBRL's fields say what happened, so one line comes from them — no AI:

  CIM                     change in directors / KMP / SMP / auditor   "Samarao Murali appointed Non-Executive Independent Director (3 years)"
  AIATOP                  action taken or order passed (sub-para 20)   "Fine of ₹28.9 lakh by BSE, NSE for Quarter ending 30.09.2026 — …"
  ALTERATION_OF_CAPITAL…  allotment / issue / alteration of capital    "Allots 58,662 equity shares (ESOP/ESPS); shares 9,61,39,997 → 9,61,98,659"
  SAIIM                   analyst / institutional investor meet       "Analyst meet (one to one, in-person) in Mumbai on 2 Dec"
  REG30_Restructuring     acquisition / incorporation / merger / sale  "Invests ₹250 Cr in Exide Energy Solutions Limited (cash) — …"
  NOTICE_OF_SHAREHOLDERS… AGM / EGM / postal ballot                    "Postal ballot (voting till 19 Dec): Appointment: Mr. Biren Chandrakant Gabhawala"
  BUYBACK_TENDER_ROUTE    buyback                                      "Buyback (tender offer) of 11,59,199 shares at ₹425, up to ₹49.3 Cr; …"
  ANN_AGREEMENT           agreements                                   "Joint venture agreement (execution) with …: …"
  CLOSURE_TRADING_WINDOW  trading window                               "Trading window closed 1 Oct – 5 Nov: …"
  REG30_PARA_B            para-B events other than orders (approvals, guarantees, production start, ESOP grants, …);
                          an order's XBRL is documents.xbrl_order_facts'

The same disclosure is often also a PDF announcement that the classifier typed differently (a CIM XBRL is "update",
its PDF "management_change"), so feeds.primary_for never paired them. Here the XBRL becomes the PDF's copy when the
PDF names what the XBRL names — a person, the number of shares, the amount, the target, the meeting date — within a
day; a PDF without a summary of its own (not read, unreadable) takes the XBRL's line. An XBRL stands as its own event
only after 30 minutes without such a PDF, so a filing alerts once. An XBRL copy whose PDF has no summary gives that
PDF its line too. Files are cached under data/tracker/raw/xbrl.
"""
from __future__ import annotations

import json
import re
import sqlite3
import xml.etree.ElementTree as ET
from datetime import date, datetime, timedelta

from .util import Http, now_ist

# XBRL file-name prefix → (title label, event types its PDF carries, what a PDF of another type must be about,
# event type for a bare "update")
KINDS: dict[str, tuple[str, tuple[str, ...], str, str | None]] = {
    "CIM": ("Management change", ("management_change", "kmp_resignation", "auditor_resignation"),
            r"appoint|resign|cessation|ceas|retire|re-?designat|tenure|change in (management|directors)|key managerial|"
            r"senior management|auditor", "management_change"),
    "AIATOP": ("Regulatory action", ("litigation",),
               r"penalt|\bfine|demand|show cause|order.in.(original|appeal)|notice|\btax|gst|authority|tribunal|court|"
               r"appeal|regulator|sebi|rbi|litigation", "litigation"),
    "ALTERATION_OF_CAPITAL_AND_FUND_RAISING": ("Fund raising", ("fund_raising", "allotment"),
                                               r"allot|esop|esps|preferential|warrant|ncd|debenture|qip|rights issue|"
                                               r"fund.?rais|share capital|authori[sz]ed capital", None),
    "SAIIM": ("Analyst / investor meet", ("concall",), r"analyst|investor|conference|earnings call|con-?call", None),
    "REG30_Restructuring": ("Acquisition / restructuring", ("acquisition",),
                            r"acqui|merger|amalgamat|subsidiar|stake|invest|incorporat|divest|disinvest|sale of|scheme of|"
                            r"joint venture|wound up|winding", None),
    "NOTICE_OF_SHAREHOLDERS_MEETINGS": ("Shareholder meeting", (),
                                        r"postal ballot|general meeting|\begm\b|\bagm\b|e-voting|shareholders.? meeting", None),
    "BUYBACK_TENDER_ROUTE": ("Buyback", (), r"buy.?back", None),
    "ANN_AGREEMENT": ("Agreement", (), r"agreement|\bmou\b|joint venture|\bjv\b|contract", None),
    "CLOSURE_TRADING_WINDOW": ("Trading window", (), r"trading window", None),
    "REG30_PARA_B": ("Company update", (),
                     r"approv|licen[cs]e|guarantee|surety|commenc|production|capacity|launch|stock option|esop|litigation|"
                     r"dispute|disruption|strike|agreement|contract|arrangement", None),
}
_KIND_RX = re.compile(r"/xbrl/(" + "|".join(KINDS) + r")_", re.I)
_SKIP_TYPES = ("results", "results_review", "board_meeting", "concall_transcript", "order_win")
_NA = re.compile(r"^\s*(not applicable|n\.?\s*a\.?|nil|none|-+|not available|not disclosed|na,?\s*not applicable)\s*\.?\s*$",
                 re.I)
_SEV = ["low", "medium", "high"]
WAIT_MIN = 30


def kind_of(url: str | None) -> str | None:
    m = _KIND_RX.search(url or "")
    if not m:
        return None
    return next(k for k in KINDS if k.lower() == m.group(1).lower())


# ── facts ───────────────────────────────────────────────────────────────────

class Facts:
    """An XBRL instance's facts: the filing's own (contexts MainI / OneD …) and per repeated item (contexts
    D_ChangeInManagement1, I_DetailofResolution2 …: one group per person, resolution, meeting, action)."""

    def __init__(self, content: bytes):
        root = ET.fromstring(content)
        self.main: dict[str, str] = {}
        self.groups: dict[str, dict[str, str]] = {}
        self.units: dict[str, str] = {}
        for el in root.iter():
            ctx = el.attrib.get("contextRef")
            txt = (el.text or "").strip()
            if not ctx or not txt:
                continue
            tag = el.tag.rsplit("}", 1)[-1]
            g = re.sub(r"^[DI]_", "", ctx)
            into = self.groups.setdefault(g, {}) if re.search(r"\d$", g) else self.main
            into.setdefault(tag, txt)
            if el.attrib.get("unitRef"):
                self.units.setdefault(tag, el.attrib["unitRef"])

    def get(self, *names: str, src: dict | None = None) -> str | None:
        return _get(self.main if src is None else src, *names)

    def each(self, prefix: str) -> list[dict[str, str]]:
        """The groups of one repeated item, in order (ChangeInManagement1, 2 …; never the nested ones under them)."""
        rx = re.compile(re.escape(prefix) + r"\w*?(\d+)$", re.I)
        found = [(int(m.group(1)), g) for name, g in self.groups.items() if (m := rx.match(name)) and "_" not in name]
        return [g for _, g in sorted(found, key=lambda x: x[0])]

    def anywhere(self, *names: str) -> str | None:
        return self.get(*names) or next((v for g in self.groups.values() if (v := _get(g, *names))), None)

    def rupees(self, *names: str, usd: float = 88.0, src: dict | None = None) -> float | None:
        d = self.main if src is None else src
        for n in names:
            for k, v in d.items():
                if k.lower().startswith(n.lower()):
                    try:
                        x = float(v.replace(",", ""))
                    except ValueError:
                        continue
                    if x <= 0:
                        continue
                    return x * (usd if (self.units.get(k) or "").upper().startswith("USD") else 1.0)
        return None


def _get(d: dict, *names: str) -> str | None:
    for n in names:
        for k, v in d.items():
            if k.lower().startswith(n.lower()) and not _NA.match(v):
                return v
    return None


# ── formatting ──────────────────────────────────────────────────────────────

def _t(s: str | None) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("“", '"').replace("”", '"')).strip(" ;,")


def _short(s: str | None, words: int = 18) -> str:
    """The first sentence, at most `words` words."""
    from .reg30 import _sentences
    s = re.sub(r"(?i)\b(i)\.(e)\.|\b(e)\.(g)\.", lambda m: "".join(x for x in m.groups() if x), _t(s))
    s = re.sub(r"\b(Mr|Ms|Mrs|Dr|Shri|Smt|M/s|Hon'ble)\.\s*", r"\1 ", s)
    if not s:
        return ""
    sents = _sentences(s) or [s]
    if _BOILER.match(sents[0]):
        rest = re.split(r",\s+(?=(?:the|we|our|it|this|[A-Z]))", sents[0], maxsplit=1)
        sents = ([rest[1]] if len(rest) > 1 and not _BOILER.match(rest[1]) else []) + sents[1:]
        if not sents:
            return ""
    first = sents[0]
    w = first.split()
    return " ".join(w[:words]) + ("…" if len(w) > words else "")


_BOILER = re.compile(r"(?i)^(pursuant to|in terms of|in compliance with|with reference to|this is to inform|we wish to "
                     r"inform|further to|in continuation|as per regulation|under regulation)\b")


def indian(n: float | int) -> str:
    n = int(round(n))
    s = str(abs(n))
    head, tail = s[:-3], s[-3:]
    while len(head) > 2:
        tail = head[-2:] + "," + tail
        head = head[:-2]
    return ("-" if n < 0 else "") + (f"{head},{tail}" if head else tail)


def money(rupees: float | None) -> str:
    if not rupees:
        return ""
    cr = rupees / 1e7
    if cr >= 100:
        return f"₹{cr:,.0f} Cr"
    if cr >= 1:
        return f"₹{cr:,.1f} Cr".replace(".0 Cr", " Cr")
    lakh = rupees / 1e5
    if lakh >= 1:
        return f"₹{lakh:,.1f} lakh".replace(".0 lakh", " lakh")
    return f"₹{indian(rupees)}"


def _day(s: str | None, ref: date) -> str:
    try:
        d = date.fromisoformat((s or "")[:10])
    except ValueError:
        return _t(s)
    return f"{d.day} {d:%b}" + ("" if d.year == ref.year else f" {d.year}")


def _pct(s: str | None) -> float | None:
    try:
        v = float((s or "").replace("%", "").replace(",", ""))
    except ValueError:
        return None
    return round(v * 100 if v <= 1 else v, 2)


def _pct_s(v: float | None) -> str:
    return f"{v:g}%" if v is not None else ""


def _case(s: str) -> str:
    """"NARENDER TULSIDAS KABRA" → "Narender Tulsidas Kabra" (short acronyms stay)."""
    return " ".join(w if len(w) <= 4 and not re.search(r"[aeiou]{2}", w.lower()) else w.capitalize()
                    for w in s.split()) if s.isupper() and len(s) > 5 else s


def _name(s: str | None) -> str:
    s = _case(re.sub(r"^(Mr|Ms|Mrs|Dr|Prof|Shri|Smt)\.?\s+", "", _t(s)))
    return re.split(r",\s*(?=[A-Z][a-z]+\s*$)", s)[0] if s else ""     # "… Company Secretaries, Navi Mumbai" → firm


_GENERIC = re.compile(r"^(analysts?|investors?|institutional investors|general public|various|multiple|several|"
                      r"fund managers|participants|shareholders|all\b|group\b|group meeting|one.on.one|meeting with)", re.I)


def _names(s: str | None, n: int = 3) -> list[str]:
    """Names listed in a field (lines, ";" or ", "), a name wrapped over two lines kept whole."""
    s = re.sub(r"(?i)(\b(?:and|&|of|the)\s*)\n\s*", r"\1 ", s or "")
    s = re.sub(r"\n\s*(?=(?:Company|Limited|Ltd|LLP|Private|Pvt|Corporation|Bank|Fund|Trust)\b)", " ", s)
    parts = [_t(re.sub(r"\((“|\")?\w+(”|\")?\)", "", x)) for x in re.split(r"\n|;|,\s*(?=[A-Z])", s)]
    parts = [p for p in parts if p and not _NA.match(p) and len(p) > 2]
    out: list[str] = []
    for p in parts:
        if out and " " not in out[-1]:
            out[-1] = f"{out[-1]}, {p}"              # "Bennett, Coleman …": a one-word piece is the start of a name
        else:
            out.append(p)
    return out[:n]


_PLAIN = {"limited", "ltd", "private", "pvt", "the", "and", "llp", "company", "inc", "india", "national", "indian",
          "global", "shree", "shri", "bharat", "hindustan", "united", "international", "asian", "royal", "premier",
          "capital", "general", "first", "new"}


def _key_words(name: str, firm: bool = False) -> str:
    """A name's distinctive words for finding it in a PDF: a person's first two ("amit gupta"), a company's first
    distinctive one when it is long enough ("Restar Corporation" → "restar", "Exide Energy Solutions" → "exide")."""
    w = [x for x in re.findall(r"[a-z0-9]+", (name or "").lower()) if len(x) >= 3 and x not in _PLAIN]
    if firm and w and len(w[0]) >= 5:
        return w[0]
    return " ".join(w[:2] if len(w) > 1 else w)


# ── one kind each ───────────────────────────────────────────────────────────

_VERBS = [(r"re-?appoint", "re-appointed"), (r"appoint", "appointed"), (r"resign", "resigns as"),
          (r"tenure completion|complet\w* (of )?(the )?(tenure|term)", "completes tenure as"),
          (r"cessation|cease", "ceases as"), (r"retire", "retires as"), (r"change in designation|re-?designat", "re-designated"),
          (r"remov", "removed as"), (r"death|demise|passed away", "passes away;")]
_EXIT = re.compile(r"resign|cease|removed|passes away|retires", re.I)
_TOP = re.compile(r"\b(ceo|cfo|chief executive|chief financial|managing director|md|whole[- ]?time director|"
                  r"executive director|chairman|chairperson|statutory auditor)\b", re.I)


def _cim(f: Facts, ref: date, ctx: dict) -> dict | None:
    reasons = {}
    for g in [f.main, *f.groups.values()]:
        r, who = _get(g, "ReasonOfResignationInBrief", "DetailedReasonForResignation"), \
            _get(g, "NameOfTheDirectorOrKeyManagerialPersonnel", "NameOfDirector", "NameOfTheStatutoryAuditor")
        if r:
            reasons[_key_words(_name(who or ""))] = r
    people: dict[tuple, dict] = {}            # (name, verb) → one phrase: a person's roles together
    sev = 0
    for g in f.each("ChangeInManagement"):
        name = _name(f.get("NameOfDesignatedPerson", src=g))
        if not name:
            continue
        typ = f.get("TypeOfChange", src=g) or ""
        if typ.lower().startswith("other"):
            typ = f.get("DetailsOfOtherChange", src=g) or typ
        verb = next((v for rx, v in _VERBS if re.search(rx, typ, re.I)), typ.lower() + ":")
        desig = f.get("DesignationOfDesignatedPerson", src=g) or ""
        if desig.lower().startswith("other"):
            desig = f.get("DescriptionOfOtherDesignation", src=g) or f.get("CategoryForChange", src=g) or ""
        desig = _t(re.sub(r"\bNon\s*-\s*", "Non-", desig))
        p = people.setdefault((name, verb), {"roles": [], "term": None, "when": None,
                                             "prev": f.get("PreviousDesignationOfDesignatedPerson", src=g)})
        if desig and desig.lower() not in (r.lower() for r in p["roles"]):
            p["roles"].append(desig)
        term = f.get("TermOfAppointmentInMonths", src=g)
        if term and term.isdigit() and int(term) > 0 and "appoint" in verb:
            p["term"] = int(term)
        p["when"] = p["when"] or f.get("EffectiveDateOfReasonOfChange", "EffectiveDateOfResignation", src=g)
        cat = f.get("CategoryForChange", src=g) or ""
        board = bool(re.search(r"director|key managerial|auditor", cat, re.I))
        top = board and (bool(_TOP.search(desig)) or (cat == "Auditors" and "statutory" in desig.lower()))
        if _EXIT.search(verb) and "completes" not in verb:
            sev = max(sev, 2 if top else 1 if board else 0)
        elif top and verb == "appointed":
            sev = max(sev, 1)
    if not people:
        return None
    phrases, keys = [], []
    for (name, verb), p in people.items():
        roles = " and ".join(p["roles"]) if len(p["roles"]) <= 2 else ", ".join(p["roles"][:-1]) + " and " + p["roles"][-1]
        if verb == "re-designated":
            ph = f"{name} re-designated {('from ' + _t(p['prev']) + ' to ') if p['prev'] else ''}{roles}"
        else:
            ph = f"{name} {verb} {roles}".replace(" as as ", " as ").strip()
        if p["term"]:
            m = p["term"]
            ph += f" ({m // 12} year{'s' if m >= 24 else ''})" if m % 12 == 0 else f" ({m} month{'s' if m > 1 else ''})"
        reason = reasons.get(_key_words(name)) or (next(iter(reasons.values())) if len(reasons) == 1 else None)
        if reason and _EXIT.search(verb):
            ph += f" — {_short(reason, 12)}"
        phrases.append((ph, p["when"]))
        keys.append(_key_words(name))
    dates = {d for _, d in phrases if d}
    line = "; ".join(ph for ph, _ in phrases)
    if len(dates) == 1:
        line += f" — effective {_day(next(iter(dates)), ref)}"
    head = phrases[0][0].split(" — ")[0] + (f" (+{len(phrases) - 1} more)" if len(phrases) > 1 else "")
    return {"headline": head, "line": line, "keys": keys, "severity": _SEV[sev]}


_ACTION = [(r"fine|penalt", "Fine"), (r"show cause", "Show cause notice"), (r"settlement", "Settlement"),
           (r"closure of operations", "Closure order"), (r"suspen", "Suspension"), (r"warning", "Warning"),
           (r"demand", "Demand")]


def _aiatop(f: Facts, ref: date, ctx: dict) -> dict | None:
    usd = ctx["usd"]
    out, keys, sev, top = [], [], 0, None
    for g in f.each("ActionsTaken"):
        act = f.get("TypeOfActionsTakenOrOrdersPassed", src=g) or ""
        if act.lower().startswith("any other"):
            act = f.get("DetailsOfAnyOtherSimilarActions", src=g) or act
        word = next((w for rx, w in _ACTION if re.search(rx, act, re.I)), _short(act, 6))
        auth = ", ".join(re.sub(r"\s+(Limited|Ltd\.?)$", "", a)
                         for a in _names(f.get("NameOfAuthorityFromWhomActionsTakenOrOrdersPassed", src=g), 3)) or \
            (f.get("ActionsTakenOrOrdersPassedBy", src=g) or "").lower()
        amt = f.rupees("AmountOfFineOrPenalty", usd=usd, src=g)
        pen = f.get("DetailsOfAnyPenaltyOrRestriction", src=g)
        if amt is None and pen:
            from .util import money_to_crore
            cr = money_to_crore(re.sub(r"(?<=\d)\s+(?=\d)", "", pen), usd)
            amt = cr * 1e7 if cr else None
        period = f.get("PeriodForWhichCommunication", src=g)
        why = f.get("DetailsOfAnyAberrations", "BriefDetailsOfTheMaterialContents", "NatureAndDetailsOfTheActions", src=g)
        impact = f.get("ExpectedImpactOfActions", src=g)
        s = f"{word}{' of ' + money(amt) if amt else ''} by {auth}" if auth else f"{word}{' of ' + money(amt) if amt else ''}"
        if period and len(period) <= 40 and re.search(r"\d", period):
            s += f" for {_t(period)}"
        if why:
            s += f" — {_short(why, 16)}"
        if impact:
            s += f". Impact: {_short(impact, 12)}"
        out.append(s)
        cr = (amt or 0) / 1e7
        sev = max(sev, 2 if cr >= 10 else 1 if cr >= 1 or re.search(r"closure|suspen", act, re.I) else 0)
        top = max(top or 0, cr) or None
        if amt:
            keys.append(str(int(round(amt))))
        for a in _names(auth, 2):
            keys.append(_key_words(a))
        pen_digits = re.findall(r"\d[\d,]{4,}", pen or "")
        keys += [re.sub(r"\D", "", x) for x in pen_digits[:2]]
    if not out:
        return None
    return {"headline": out[0].split(" — ")[0].split(". Impact")[0], "line": "; ".join(out), "keys": keys,
            "severity": _SEV[sev], "value_cr": round(top, 2) if top else None}


def _capital(f: Facts, ref: date, ctx: dict) -> dict | None:
    usd = ctx["usd"]
    ev = f.get("TypeOfEvent") or ""
    if re.search(r"allotment", ev, re.I):
        sec = f.get("TypeOfSecuritiesAllotted") or ""
        if sec.lower().startswith("other"):
            sec = f.get("DetailsOfOtherSecuritiesAllotted") or sec
        how = f.get("TypeOfIssuanceForAllotment") or ""
        if how.lower().startswith("any other"):
            how = f.get("AnyOtherMethodForAllotment") or how
        how = _short(how, 6)
        try:
            pre = int(float(f.get("NumberOfSharesPaidUpPreAllotment") or 0))
            post = int(float(f.get("NumberOfSharesPaidUpPostAllotment") or 0))
        except ValueError:
            pre = post = 0
        price = f.get("IssuePriceOrAllottedPrice") or ""
        outcome = f.get("OutcomeOfTheSubscriptionPostAllotment") or ""
        inv = f.get("NumberOfInvestorsForAllotment")
        n = post - pre
        if re.search(r"esop|esps", how, re.I) and pre and n > pre * 0.5:
            n = 0                     # pre / post counts on different face values (a split): not this allotment's size
        value = None
        pm = re.search(r"(\d[\d,]*(?:\.\d+)?)", price)
        if n > 0 and re.search(r"equity", sec, re.I):
            line = f"Allots {indian(n)} equity shares ({how})"
            if price and pm and not re.search(r"esop|esps", how, re.I):
                line += f" at {_t(price)}" if not re.fullmatch(r"[\d,.]+", price) else f" at ₹{price}"
                value = n * float(pm.group(1).replace(",", "")) / 1e7
            if inv and inv.isdigit() and int(inv) > 1:
                line += f" to {inv} investors"
            line += f"; shares {indian(pre)} → {indian(post)}"
            keys = [str(n), str(post)]
            head = f"Allots {indian(n)} shares ({how})" + (f", {money(value * 1e7)}" if value else "")
        elif not re.search(r"equity", sec, re.I) or n < 0:
            cnt = re.search(r"(\d[\d,]*)\s*(?:secured\s+|senior\s+|listed\s+|rated\s+)*(ncds?|debentures?|bonds?|"
                            r"commercial papers?|warrants|securities|preference shares)", re.sub(r"\([^)]*\)", "", outcome + " " +
                            (f.get("AnyOtherDisclosureWithRespect", "AnyOtherInformationRelatedToAllotment") or "")), re.I)
            if cnt:
                line = f"Allots {cnt.group(1)} {cnt.group(2)}" + (f" at {_t(price)}" if price else "")
                if pm:
                    value = int(cnt.group(1).replace(",", "")) * float(pm.group(1).replace(",", "")) / 1e7
                    line += f" — {money(value * 1e7)}"
                rest = re.sub(r"(?i);?\s*" + re.escape(cnt.group(0)) + r"\s*allotted", "", outcome).strip(" ;,.")
                if rest and cnt.group(1) not in rest:
                    line += f"; {_short(rest, 10).lower()}"
                head = f"Allots {cnt.group(1)} {cnt.group(2)}" + (f", {money(value * 1e7)}" if value else "")
            else:
                line = f"{_short(sec, 6)} allotted ({how})" + (f": {_short(outcome, 14)}" if outcome else "") + \
                       (f", at {_t(price)}" if price else "")
                head = f"{_short(sec, 4)} allotted"
            keys = [cnt.group(1).replace(",", "")] if cnt else []
        else:
            line = head = f"Equity shares allotted ({how})"
            keys = []
        sev = 0 if re.search(r"esop|esps|debt|non.?convert", how + sec, re.I) else (
            2 if value and value >= 100 else 1)
        return {"headline": head, "line": line, "keys": keys, "severity": _SEV[sev],
                "value_cr": round(value, 2) if value else None,
                "type": "allotment" if re.search(r"esop|esps", how, re.I) else "fund_raising",
                "label": "ESOP allotment" if re.search(r"esop|esps", how, re.I) else "Allotment"}
    if re.search(r"issuance", ev, re.I):
        typ = f.get("TypeOfSecuritiesProposedToBeIssued") or "securities"
        num = f.get("TotalNumberOfSecuritiesProposed")
        amt = f.rupees("TotalAmountForWhichTheSecuritiesWillBeIssued", usd=usd)
        price = f.get("IssuePriceOrAllottedPriceOfPreferentialIssue")
        who = _names(f.get("NamesOfTheInvestors"), 3)
        count = indian(float(num)) + " " if num and re.fullmatch(r"[\d.]+", num) else ""
        line = f"Proposes preferential issue of {count}{_short(typ, 6)}" + (f" at ₹{price}" if price and re.fullmatch(r"[\d,.]+", price) else f" at {price}" if price else "") + \
               (f" — {money(amt)}" if amt else "") + (f"; investors: {', '.join(who)}" if who else "")
        if not (num or amt or who):
            line = f"{_t(ev)}: {_short(f.get('AnyOtherInformation', 'ReasonsForBoardDidNotDecide') or '', 18)}".strip(": ")
        cr = (amt or 0) / 1e7
        return {"headline": f"Preferential issue{' of ' + money(amt) if amt else ''} proposed", "line": line,
                "keys": [num] if num else [], "severity": _SEV[2 if cr >= 100 else 1], "value_cr": round(cr, 2) or None,
                "type": "fund_raising"}
    if re.search(r"alteration", ev, re.I):
        a, b = f.get("NumberOfExistingSharesAuthorised"), f.get("NumberOfProposedSharesAuthorised")
        fv = f.get("FaceValueOfProposedSharesAuthorised")
        if a and b:
            typ = f.get("TypeOfShares")
            line = f"Authorised {(typ + ' ') if typ and len(typ) < 30 else ''}capital: {indian(float(a))} → " \
                   f"{indian(float(b))} shares" + (f" of ₹{fv}" if fv else "")
            return {"headline": line, "line": line, "keys": [b], "severity": "low", "label": "Share capital"}
    return None


def verb_of(stage: str) -> str:
    return {"outcome": "held", "cancellation": "cancelled", "reschedule": "rescheduled"}.get((stage or "").lower(), "")


def _meet(f: Facts, ref: date, ctx: dict) -> dict | None:
    purpose = f.get("PurposeOfDisclosure") or ""
    stage = f.get("StageOfMeetingOrCallOrConferenceOrEvent") or ""
    meets = []
    for g in f.groups.values():
        d = _get(g, "DateOfMeetingOrCallOrConferenceOrEvent", "DateOfMeeting")
        typ = _get(g, "TypeOfMeetingForWhichIntimationIsGiven", "TypeOfMeetingForWhich")
        if not (d or typ):
            continue
        funds = [x for x in _names(_get(g, "NameOfTheFundOrCompanyOfAnalyst", "NameOfTheFund"), 6) if not _GENERIC.match(x)]
        how = _get(g, "TypeOfMeetingOrCallOrConferenceOrEvent")
        mode = _get(g, "ModeOfMeetingOrCallOrConferenceOrEvent")
        place = _case(_t(_get(g, "PlaceOfMeetingOrCallOrConferenceOrEvent")))
        host = _case(_t(_get(g, "NameOfHostOfMeeting")))
        meets.append({"d": (d or "")[:10], "typ": typ or "Meeting", "funds": funds, "how": how, "mode": mode,
                      "place": place, "host": host})
    if re.match(r"audio|video", purpose, re.I) and not re.search(r"schedule", purpose, re.I):
        what = (f.anywhere("TypeOfAudioRecordingOrVideoRecording") or "Audio / video recording").lower()
        when = f.anywhere("DateOfCallForAudioRecording", "DateOfCallFor", "DateOfMeetingOrCall")
        line = f"{what[:1].upper() + what[1:]} of the call" + (f" of {_day(when, ref)}" if when else "") + " posted"
        return {"headline": line, "line": line, "keys": [], "severity": "low"}
    if not meets:
        det = f.get("DetailsOfCancelledMeeting", "DetailsOfRescheduledMeeting", "DetailsOf")
        if not (det and verb_of(stage)):
            return None
        why = f.get("ReasonForCancellation", "ReasonFor")
        line = f"Meeting {verb_of(stage)}: {_short(det, 22)}" + (f" — {_short(why, 8)}" if why else "")
        return {"headline": line.split(":")[0], "line": line, "keys": [], "severity": "low"}
    meets.sort(key=lambda m: m["d"])
    verb = verb_of(stage)

    def one(m: dict) -> str:
        s = m["typ"]
        bits = [x.lower() for x in (m["how"], m["mode"]) if x]
        s += f" ({', '.join(bits)})" if bits else ""
        s += f" {verb}" if verb else ""
        s += f" on {_day(m['d'], ref)}" if m["d"] else ""
        s += f" in {_t(m['place'])}" if m["place"] and len(m["place"]) < 40 and not re.search(
            r"virtual|online|call|zoom|teams|webex|video|audio", m["place"], re.I) else ""
        if m["funds"]:
            s += " with " + ", ".join(m["funds"][:4]) + (f" and {len(m['funds']) - 4} more" if len(m["funds"]) > 4 else "")
        elif m["host"] and len(m["host"]) < 60:
            s += f", hosted by {_t(m['host'])}"
        return s
    if len(meets) <= 3:
        line = "; ".join(dict.fromkeys(one(m) for m in meets))
    else:
        funds = [x for m in meets for x in m["funds"]]
        line = f"{len(meets)} investor meetings {_day(meets[0]['d'], ref)} – {_day(meets[-1]['d'], ref)}" + \
               (" with " + ", ".join(dict.fromkeys(funds[:5])) + (" and others" if len(funds) > 5 else "") if funds else "")
    first = meets[0]
    head = (f"Meets {', '.join(first['funds'][:2])}" if first["funds"] else first["typ"]) + \
           (f" {verb}" if verb else "") + (f" on {_day(first['d'], ref)}" if first["d"] else "")
    keys = [f"date:{m['d']}" for m in meets if m["d"]][:3] + [_key_words(x) for m in meets for x in m["funds"][:2]]
    return {"headline": head, "line": line, "keys": keys, "severity": "low"}


def _stated(f: Facts, rupees: float | None, *text_fields: str, usd: float = 88.0) -> float | None:
    """A rupee figure checked against the company's own words: "Cash Consideration of Rs. 1,46,64,990" wins over a
    field keyed 10⁷ times too large; a figure above ₹1 lakh crore without such words is a keying slip, dropped."""
    from .util import money_to_crore
    txt = " ".join(x for x in (f.get(t) for t in text_fields) if x)
    cr = money_to_crore(re.sub(r"(?<=\d)\s+(?=\d)", "", txt), usd) if txt else None
    if cr and (rupees is None or abs(rupees / 1e7 / cr - 1) > 0.05):
        return cr * 1e7
    return rupees if rupees is None or rupees / 1e7 < 1e5 else None


def _restructuring(f: Facts, ref: date, ctx: dict) -> dict | None:
    usd = ctx["usd"]
    ev = _t(f.get("TypeOfEventOfAnnouncementPertainingToRegulation30Restructuring") or "")
    update = (f.get("TypeOfAnnouncementPertainingToRegulation30Restructuring") or "").lower().startswith("update")
    keys: list[str] = []
    value = None
    sev = 0
    if f.get("NameOfTheTargetEntity"):
        target = _t(f.get("NameOfTheTargetEntity"))
        cost = _stated(f, f.rupees("CostOfAcquisitionOrThePrice", "AmountOfCashConsideration", usd=usd),
                       "DetailsOfConsiderationForAcquisition", usd=usd)
        pct = _pct(f.get("PercentageOfControlAcquired", "PercentageOfAdditionalSharesAcquired"))
        have = _pct(f.get("ExistingPercentageOfShareholdingHeldByAcquirer"))
        acq = _t(f.get("NameOfAcquirer"))
        rel = f.get("RelationshipOfAcquirerWithTheListedEntity") or ""
        if pct:
            line = f"Acquires {_pct_s(pct)} of {target}" + (f" for {money(cost)}" if cost else "")
        elif have and have >= 100:
            line = f"Invests{' ' + money(cost) if cost else ''} more in subsidiary {target}"
        else:
            line = f"Acquires {target}" + (f" for {money(cost)}" if cost else "")
        nat = f.get("NatureOfConsiderationForAcquisition")
        if nat and len(nat) < 30:
            line += f" ({nat.lower()})"
        if acq and not re.search(r"self", rel, re.I):
            line += f" via {acq}"
        ind = f.get("IndustryToWhichTheEntityBeingAcquiredBelongs")
        if ind and not re.search(r"no entity|not applicable", ind, re.I):
            line += f" — {_short(ind, 10)}"
        to = f.rupees("TurnoverOfTargetEntity", usd=usd)
        pat = f.get("ProfitAfterTaxOfTargetEntity")
        fy = next((g.get("DescriptionOfFinancialYear") for g in f.each("FinancialYear")), None)
        if to:
            line += f"; turnover {money(to)}" + (f" ({fy})" if fy else "")
            try:
                p = float(pat or "")
                line += f", {'loss' if p < 0 else 'profit'} {money(abs(p))}" if p else ""
            except ValueError:
                pass
        if (f.get("WhetherTheAcquisitionWouldFallWithinRelatedPartyTransactions") or "").lower() == "true":
            line += "; related-party deal"
        if update:
            upd = f.get("UpdateForTheEvent", "ReasonForUpdate")
            done = f.rupees("AmountOfTransactionCompleted", usd=usd)
            line = (f"Update — {_short(upd, 14)}: " if upd else "Update: ") + line
            if done:
                line += f"; {money(done)} completed" + (f" on {_day(f.get('DateOfTransactionCompleted'), ref)}"
                                                       if f.get("DateOfTransactionCompleted") else "")
        value = cost / 1e7 if cost else None
        keys = [_key_words(target, True)]
        sev = 2 if value and ctx["order_sev"](value) == "high" else 1 if (value or 0) >= 10 or pct else 0
        if have and have >= 100:
            sev = min(sev, 1)         # money into a wholly owned subsidiary: notable, not news
        head = line.split(" — ")[0].split(";")[0]
    elif f.get("NameOfTheIncorporatedEntity"):
        ent = re.split(r"\s+or such other name", _t(f.get("NameOfTheIncorporatedEntity")), flags=re.I)[0]
        if re.search(r"yet to be|to be (finali[sz]ed|decided|approved)", ent, re.I):
            ent = "a new company (name to be finalised)"
        where = f.get("CountryInWhichTheEntityIsIncorporated")
        where = where if where and re.search(r"[A-Za-z]{3}", where) else None
        hold = _t(f.get("NameOfHoldingCompany"))
        rel = f.get("RelationshipOfHoldingCompanyWithTheListedEntity") or ""
        named = hold and len(hold) <= 60 and not re.search(r"\b(has|is|no|the jv)\b", hold, re.I)
        line = f"Incorporates {ent}" + (f" in {where}" if where else "") + (
            f" under {hold}" if named and not re.search(r"self", rel, re.I) else "")
        ind = f.get("IndustryToWhichTheEntityBeingIncorporatedBelongs")
        if ind:
            line += f" — {_short(ind, 10)}"
        cap = f.get("DetailsOfConsiderationForIncorporation", "DetailsOfCostOfSubscription")
        if cap:
            line += f"; capital: {_short(cap, 10)}"
        keys, head = [_key_words(ent, True)], line.split(" — ")[0]
    elif f.each("AmalgamatedEntity"):
        ents = f.each("AmalgamatedEntity")
        def who(role: str) -> list[dict]:
            return [g for g in ents if role in (g.get("TypeOfAmalgamatedEntity") or "").lower()]
        frm, to = who("transferor"), who("transferee")
        names = lambda gs: ", ".join(_t(g.get("NameOfTheAmalgamatedEntity")) for g in gs if g.get("NameOfTheAmalgamatedEntity"))
        if frm and to:
            rel = (frm[0].get("RelationshipOfAmalgamatedEntityWithListedEntities") or "").lower()
            line = f"Merger of {names(frm)}" + (f" ({rel})" if rel and "self" not in rel else "") + f" into {names(to)}"
        else:
            line = f"{ev or 'Merger'}: {names(ents)}"
        size = frm[0].get("BriefDetailsOfTurnoverOrSizeOrOtherDetailsOfAmalgamatedEntity") if frm else None
        if size:
            t = re.search(r"turnover\s*:?\s*([\d,.]+\s*(?:crores?|cr|lakhs?|million)?)", size, re.I)
            if t:
                line += f" — its turnover {_t(t.group(1))}"
        keys = [_key_words(g.get("NameOfTheAmalgamatedEntity") or "", True) for g in frm or ents]
        head, sev = line.split(" — ")[0], 1
    elif f.get("BriefDetailsOfBuyers") or f.get("DetailsOfConsiderationForSaleOrDisposal"):
        buyer = f.get("BriefDetailsOfBuyers")
        cons = f.get("DetailsOfConsiderationForSaleOrDisposal") or ""
        by = f.get("TheExpectedDateOfCompletionOfSaleOrDisposal")
        if re.fullmatch(r"[\d,.]+", cons.strip()):
            value = float(cons.replace(",", "")) / 1e7
        else:
            from .util import money_to_crore
            value = money_to_crore(cons, usd)
        cons = money(value * 1e7) if value else _short(cons, 14)
        buyer = re.split(r",\s*(?:an?|which|who)\b|\s+(?:is|which|an entity)\b", _t(buyer), maxsplit=1)[0] if buyer else None
        line = "Sale / disposal" + (f" to {_short(buyer, 10)}" if buyer else "") + (f" for {cons}" if cons else "") + \
               (f"; completion by {_day(by, ref)}" if by else "")
        keys = [_key_words(_names(buyer, 1)[0], True)] if _names(buyer, 1) else []
        head, sev = line.split(";")[0], 1
    else:
        txt = f.anywhere("DetailsAndReasonsForOtherRestructuring", "AnyOtherBriefSignificantInformation", "OtherUpdates",
                         "UpdateForTheEvent", "BriefDetails")
        if not txt:
            return None
        body = _short(txt, 22)
        if not body:
            return None
        line = f"{ev + ': ' if ev and not re.match(r'other', ev, re.I) else ''}{body}"
        head = _short(txt, 12)
    return {"headline": head, "line": line, "keys": [k for k in keys if k], "severity": _SEV[sev],
            "value_cr": round(value, 2) if value else None}


def _notice(f: Facts, ref: date, ctx: dict) -> dict | None:
    ev = _t(f.get("EventForNoticeOfShareholdersMeeting") or "Shareholder meeting")
    when = f.get("DateOfShareholdersMeeting")
    end = f.get("EndDateOfPostalBallotVoting")
    n = f.get("NumberOfAgendaOrBusinessToBeTransacted")
    items, keys = [], []
    for g in f.each("DetailofResolution"):
        cat = f.get("CategoryOfResolution", src=g) or ""
        sub = f.get("SubCategoryOfResolution", src=g) or ""
        who = _name(f.get("NameOfDesignatedPerson", src=g))
        brief = f.get("BriefDetailsOfResolution", src=g) or ""
        if re.search(r"adoption of financial statements", cat, re.I) or (re.search(r"rotation", sub, re.I) and
                                                                        not re.search(r"not seek", brief, re.I)):
            continue
        brief = re.sub(r"(?i)^\(?[a-z0-9]\)\s*|^(to\s+)?(consider\s+and\s+)?(approve|approval\s+(of|for|to))\s+(the\s+)?", "",
                       brief.capitalize() if brief.isupper() else brief).strip()
        brief = brief[:1].upper() + brief[1:]
        if who:
            items.append(f"{sub if sub and not sub.lower().startswith('other') else 'Resolution'}: {who}")
            keys.append(_key_words(who))
        else:
            items.append(_short(brief, 9) or sub or cat)
    postal = re.search(r"postal", ev, re.I)
    line = ev + (f" (voting till {_day(end, ref)})" if postal and end else f" on {_day(when, ref)}" if when else "")
    if n and n.isdigit():
        line += f": {n} item{'s' if int(n) > 1 else ''}"
    if items:
        line += (" — " if n else ": ") + "; ".join(items[:4]) + ("; …" if len(items) > 4 else "")
    head = ev + (f" on {_day(when, ref)}" if when and not postal else "") + (f": {items[0]}" if items else "")
    if when:
        keys.append(f"date:{when[:10]}")
    return {"headline": head, "line": line, "keys": keys, "severity": "low"}


def _buyback(f: Facts, ref: date, ctx: dict) -> dict | None:
    n = f.get("NumberOfSharesOfBuybackOffer")
    price = f.get("BuybackPricePerShare")
    amt = f.rupees("AmountOfAggregateConsiderationNotExceeding", usd=ctx["usd"])
    how = _t(f.get("MethodOfBuyback") or "").lower()
    if not (n or price or amt):
        return None
    line = f"Buyback{' (' + how + ')' if how else ''}" + (f" of {indian(float(n))} shares" if n else "") + \
           (f" at ₹{price}" if price else "") + (f", up to {money(amt)}" if amt else "")
    op, cl = f.get("DateOfBuybackOpening"), f.get("DateOfBuybackClosing")
    if op and cl:
        line += f"; open {_day(op, ref)} – {_day(cl, ref)}"
    if (f.get("WhetherParticipationByPromoters") or "").lower() == "false":
        line += "; promoters not tendering"
    return {"headline": line.split(";")[0], "line": line, "keys": [x for x in (n, price) if x and len(x) >= 3],
            "severity": "medium", "value_cr": round(amt / 1e7, 2) if amt else None}


_AGREE = [(r"joint venture", "Joint venture agreement"), (r"impact on the management or control", "Agreement on management / control"),
          (r"shareholder", "Shareholders' agreement")]
_STAGE = [(r"revision|amend|alteration", "amended"), (r"rescission|terminat", "terminated")]


def _same_words(a: str, b: str) -> bool:
    """"JOINT VENTURE GAREEMENT" says nothing "Joint venture agreement" doesn't."""
    wa, wb = set(_norm(a).split()), set(_norm(b).split())
    return bool(wa) and len(wa & wb) / len(wa) >= 0.6


def _agreement(f: Facts, ref: date, ctx: dict) -> dict | None:
    typ = f.get("TypeOfAgreement") or "Agreement"
    if typ.lower().startswith("other"):
        typ = f.get("DetailsOfOtherTypeOfAnnouncement") or "Agreement"
    else:
        typ = next((w for rx, w in _AGREE if re.search(rx, typ, re.I)), typ)
    stage = next((w for rx, w in _STAGE if re.search(rx, f.get("StageOfAgreement") or "", re.I)), "")
    raw = [_get(g, "NameOfPartiesOrCounterPartiesOfTheAgreement") or "" for g in f.groups.values()]
    raw = [x for x in raw if x] or _names(f.get("NamesOfPartiesWithWhomTheAgreement",
                                               "NameOfPartiesOrCounterPartiesOfTheAgreement"), 6)
    parties, seen = [], set()
    for x in raw:
        x = re.split(r"\s*\(|,\s*(?:each|who|which|being|and)\b|\s+and\s+(?=[A-Z])", _name(x))[0].strip(" ,")
        x = re.sub(r"^(and|&)\s+", "", x, flags=re.I)[:50]
        k = _key_words(x)
        if x and k not in seen:
            seen.add(k)
            parties.append(x)
    parties = parties[:3]
    what = next((x for x in (f.get(k) for k in ("PurposeOfEnteringIntoTheAgreement", "BriefDetailsOfRevision",
                                                 "SignificantTermsOfTheAgreement", "DetailsOfExecutionOfAgreement",
                                                 "NatureOfTheAgreement"))
                 if x and not _same_words(x, typ)), None)
    line = _short(typ, 10) + (f" {stage}" if stage and not re.search(stage[:5], typ, re.I) else "")
    if parties:
        line += " with " + ", ".join(parties)
    if what:
        line += f": {_short(what, 18)}"
    sev = 1 if re.search(r"joint venture|management / control", typ, re.I) else 0
    return {"headline": line.split(":")[0][:100], "line": line, "keys": [_key_words(p, True) for p in parties],
            "severity": _SEV[sev]}


def _window(f: Facts, ref: date, ctx: dict) -> dict | None:
    a, b = f.get("DateOfStartOfTradingWindowClosure"), f.get("DateOfEndOfTradingWindowClosure")
    why = f.get("PurposeOfTheClosureOfTradingWindow")
    if not (a or why):
        return None
    line = "Trading window closed" + (f" {_day(a, ref)}" if a else "") + (f" – {_day(b, ref)}" if b else "") + \
           (f": {_short(why, 16)}" if why else "")
    return {"headline": line.split(":")[0], "line": line, "keys": [], "severity": "low"}


_APPROVAL = {"granting": "granted by", "grant": "granted by", "withdrawal": "withdrawn by", "surrender": "surrendered to",
             "cancellation": "cancelled by", "suspension": "suspended by", "renewal": "renewed by"}


def _para_b(f: Facts, ref: date, ctx: dict) -> dict | None:
    usd = ctx["usd"]
    typ = _t(re.sub(r"\s*\(Sub-para.*$", "", f.get("TypeOfEventAsPerRegulation30ParaB") or ""))
    sub = f.get("SubTypeOfEventAsPerRegulation30ParaB") or ""
    if re.search(r"orders/contracts|bagging", typ, re.I) and not re.search(r"amendment|termination", sub, re.I):
        return None                   # an order: documents.xbrl_order_facts
    keys: list[str] = []
    value, sev = None, 1
    if f.get("NameOfRegulatoryOrLicensingAuthority"):
        auth = _t(re.sub(r"\((“|\")?\w+(”|\")?\)", "", f.get("NameOfRegulatoryOrLicensingAuthority"))).rstrip(" .")
        stage = (f.get("StageOfDisclosureOfKeyLicense") or "").lower()
        what = f.get("BriefDetailsOfApprovalOrLicense")
        impact = f.get("EstimatedImpactOfKeyLicense", "ImpactOrRelevanceOfApproval", "ActualImpactOfKeyLicense")
        kind = (f.get("EventTypeOfKeyLicenseOrRegulatoryApproval") or "Approval").rstrip("s")
        line = f"{kind} {_APPROVAL.get(stage, (stage + ' —') if stage else 'from')} {auth}" + \
               (f": {_short(what, 16)}" if what else "") + (f". Impact: {_short(impact, 14)}" if impact else "")
        keys = [_key_words(auth)]
        sev = 2 if re.search(r"withdraw|suspen|cancel|surrender", stage) else \
            0 if re.search(r"listing approval|trading approval", what or "", re.I) else 1
    elif f.get("NameOfPartyForWhomGuaranteeOrIndemnityOrSuretyWasGiven") or f.get("AmountOfGuaranteeOrIndemnityOrSurety"):
        party = _t(f.get("NameOfPartyForWhomGuaranteeOrIndemnityOrSuretyWasGiven"))
        amt = _stated(f, f.rupees("AmountOfGuaranteeOrIndemnityOrSurety", usd=usd), usd=usd)
        gk = f.get("EventTypeOfGuaranteeOrIndemnityOrSurety") or "Guarantee"
        line = next((w for rx, w in ((r"surety", "Surety"), (r"indemn", "Indemnity"), (r"guarantee", "Guarantee"))
                     if re.search(rx, gk, re.I)), _t(gk).capitalize()) + \
               (f" of {money(amt)}" if amt else "") + (f" for {party}" if party else "")
        brief = f.get("BriefDetailsOfGuaranteeOrIndemnityOrSurety")
        if brief:
            line += f" — {_short(brief, 16)}"
        value = amt / 1e7 if amt else None
        keys = [_key_words(party, True)] if party else []
        sev = 1 if value and value >= 100 else 0
    elif f.get("NameOfProductLaunched"):
        name = _t(f.get("NameOfProductLaunched"))
        cat = f.get("CategoryOfProductLaunched")
        mkt = f.get("NameOfCountriesWhereProductIsLaunched", "MarketTypeForProductLaunch")
        line = f"Launches {name}" + (f" — {_short(cat, 12)}" if cat else "") + (f"; market: {_short(mkt, 6)}" if mkt else "")
        keys = [_key_words(name, True)] if len(name) >= 4 else []
    elif f.get("ProposedCapacityAdditionInProjectOrPlant") or f.get("InvestmentRequiredForProposedCapacityAddition"):
        add = f.get("ProposedCapacityAdditionInProjectOrPlant")
        inv = _stated(f, f.rupees("InvestmentRequiredForProposedCapacityAddition", usd=usd), usd=usd)
        when = f.get("PeriodWithinWhichCapacityIsToBeAdded")
        fin = f.get("ModeOfFinancingForCapacityAddition")
        line = "Capacity addition" + (f": {_short(add.replace(chr(10), '; '), 16)}" if add else "") + \
               (f" — investment {money(inv)}" if inv else "") + (f"; {_short(fin, 8).lower()}" if fin else "") + \
               (f"; {_short(when.replace(chr(10), '; '), 14)}" if when else "")
        value = inv / 1e7 if inv else None
        nums = re.findall(r"\d[\d,]{3,}", add or "")
        keys = [n.replace(",", "") for n in nums[:2]]
        sev = 2 if value and ctx["order_sev"](value) == "high" else 1
    elif f.get("TypeOfDisruption") or f.get("DetailsOfFactoryOrUnitAffectedByDisruption"):
        what = f.get("TypeOfDisruption") or "Disruption"
        unit = f.get("DetailsOfFactoryOrUnitAffectedByDisruption")
        impact = f.get("EstimatedImpactOnProductionOrOperations", "ExpectedQuantumOfLossOrDamage")
        line = f"{_t(what)}" + (f" at {_short(unit, 10)}" if unit else "") + (
            f" — {_short(impact, 14)}" if impact else "")
        head = f"{_t(what)} disrupts operations"
        return {"headline": head, "line": line, "keys": [], "severity": "high" if re.search(r"fire|explosion|accident|flood",
                                                                                           what, re.I) else "medium"}
    elif f.get("DetailsOfCommencement") or f.get("DateOfCommencement"):
        unit = _short(re.split(r",| situated| at ", f.get("NameOfUnitOrDivisionOfTheCompany") or "")[0], 8)
        what = (f.get("DisclosureForCommencementOfCommercialProduction") or "Commercial production").lower()
        line = f"{what.capitalize()} starts" + (f" at {unit}" if unit else "") + \
               (f" on {_day(f.get('DateOfCommencement'), ref)}" if f.get("DateOfCommencement") else "")
        det = f.get("DetailsOfCommencement")
        if det:
            line += f" — {_short(det, 16)}"
        keys = [f"date:{f.get('DateOfCommencement')[:10]}"] if f.get("DateOfCommencement") else []
    elif f.get("BriefDetailsOfOptionsGranted") or f.get("DetailsOfSharesCoveredByOptions"):
        g = f.get("BriefDetailsOfOptionsGranted") or f.get("DetailsOfSharesCoveredByOptions")
        price = f.get("PricingFormulaForOptions")
        line = f"ESOP grant: {_short(g, 18)}" + (f"; price: {_short(price, 10)}" if price else "")
        nums = re.findall(r"\d[\d,]{3,}", g or "")
        keys, sev = [nums[0].replace(",", "")] if nums else [], 0
    else:
        txt = f.anywhere("DetailsOfLitigation", "DetailsOfChangeInLitigationStatus", "DetailsOfAmendment",
                         "ScopeOfBusinessOperation", "RationaleAndExpectedBenefit", "DetailsOfExecutionOfAgreement",
                         "PurposeOfEnteringIntoTheAgreement", "BriefDetails", "Details")
        if not txt:
            return None
        who = f.anywhere("NameOfEntitiesWithWhomAgreement", "NameOfPartiesToTheOrders", "NameOfPartiesOrCounterParties",
                         "LitigationAgainstParty")
        label = next((w for rx, w in ((r"^arrangement", "Strategic arrangement"), (r"orders/contracts", "Contract amended"),
                                       (r"litigation", "Litigation"), (r"^agreements?$", "Agreement"))
                      if re.search(rx, typ, re.I)), typ or "Update")
        named = who and len(who) <= 60 and not re.match(r"(?i)^(others?|company|the company|listed entity)\b", who)
        line = label + (f" with {_short(who, 8)}" if named else "") + f": {_short(txt, 22)}"
        keys = [_key_words(_names(who, 1)[0], True)] if who and _names(who, 1) else []
    head = line.split(" — ")[0].split(". Impact")[0]
    if len(head) > 110:
        head = head.split(": ")[0]
    return {"headline": head, "line": line, "keys": [k for k in keys if k], "severity": _SEV[sev],
            "value_cr": round(value, 2) if value else None}


BUILDERS = {"CIM": _cim, "AIATOP": _aiatop, "ALTERATION_OF_CAPITAL_AND_FUND_RAISING": _capital, "SAIIM": _meet,
            "REG30_Restructuring": _restructuring, "NOTICE_OF_SHAREHOLDERS_MEETINGS": _notice,
            "BUYBACK_TENDER_ROUTE": _buyback, "ANN_AGREEMENT": _agreement, "CLOSURE_TRADING_WINDOW": _window,
            "REG30_PARA_B": _para_b}


def note(kind: str, content: bytes, ref: date, usd: float = 88.0, order_sev=lambda v: "medium") -> dict | None:
    """The one line an XBRL of this kind says, with what to look for in its PDF; None when its fields say nothing."""
    try:
        f = Facts(content)
    except ET.ParseError:
        return None
    try:
        n = BUILDERS[kind](f, ref, {"usd": usd, "order_sev": order_sev})
    except (ValueError, TypeError, AttributeError, IndexError, KeyError):
        return None
    if not n or not n.get("line"):
        return None
    n["line"] = _t(n["line"])[:400]
    n["headline"] = _t(n.get("headline") or n["line"])[:120]
    return n


# ── which event it belongs on ───────────────────────────────────────────────

def _norm(s: str) -> str:
    return " " + re.sub(r"[^a-z0-9]+", " ", (s or "").lower()) + " "


def _dates(iso: str) -> list[str]:
    try:
        d = date.fromisoformat(iso[:10])
    except ValueError:
        return []
    mon, mo = d.strftime("%B").lower(), d.strftime("%b").lower()
    sfx = "th" if 11 <= d.day <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(d.day % 10, "th")
    out = []
    for day in {str(d.day), f"{d.day:02d}"}:
        out += [f"{day} {mon}", f"{day}{sfx} {mon}", f"{mon} {day}", f"{day} {mo}", f"{mo} {day}", f"{day}{sfx} of {mon}"]
        for sep in "-./":
            out += [f"{day}{sep}{d.month:02d}{sep}{d.year}", f"{day}{sep}{d.month}{sep}{d.year}"]
    return out


def _found(keys: list[str], text: str) -> bool:
    if not text:
        return False
    words = _norm(text)
    digits = re.sub(r"(?<=\d)[\s,]+(?=\d)", "", text)
    low = re.sub(r"\s+", " ", text.lower().replace(",", " ")).replace(" ,", ",")
    for k in keys:
        if not k:
            continue
        if k.startswith("date:"):
            if any(x in low for x in _dates(k[5:])):
                return True
        elif k.isdigit():
            if len(k) >= 4 and re.search(rf"(?<!\d){k}(?!\d)", digits):
                return True
        elif all(f" {w} " in words for w in k.split()) and len(k) >= 4:
            return True
    return False


def _text_of(conn: sqlite3.Connection, ev: sqlite3.Row) -> str:
    from .config import ROOT
    from .documents import page_texts
    parts = [ev["title"] or "", ev["detail"] or ""]
    d = json.loads(ev["data"] or "{}") if ev["data"] else {}
    parts.append(str(d.get("insight") or ""))
    for doc in conn.execute("SELECT path, sha256, summary FROM documents WHERE event_id=? AND path IS NOT NULL", (ev["id"],)):
        parts.append(doc["summary"] or "")
        try:
            parts += (page_texts(ROOT / doc["path"], doc["sha256"]) or [])[:6]
        except Exception:
            pass
    return "\n".join(p for p in parts if p)


def _short_text(c: sqlite3.Row) -> str:
    d = json.loads(c["data"] or "{}") if c["data"] else {}
    return " ".join(str(x or "") for x in (c["title"], c["detail"], d.get("subject"), d.get("insight")))


def _on_topic(c: sqlite3.Row, kind: str) -> bool:
    return c["type"] in KINDS[kind][1] or bool(re.search(KINDS[kind][2], _short_text(c), re.I))


def matches(conn: sqlite3.Connection, c: sqlite3.Row, kind: str, n: dict) -> bool:
    """Event `c` is the disclosure the XBRL states: of the kind's own type, or about its topic (a press release that
    names the new CFO is not the CFO's appointment), and its text names what the XBRL names."""
    if not _on_topic(c, kind):
        return False
    return not n.get("keys") or _found(n["keys"], _text_of(conn, c))


def find_primary(conn: sqlite3.Connection, ev: sqlite3.Row, kind: str, n: dict) -> int | None:
    """The PDF announcement of the same disclosure: same company, within a day, a type its PDF may carry, naming
    what the XBRL names. The nearest in time wins."""
    from .feeds import _XBRL
    if not n.get("keys"):
        return None
    t = datetime.fromisoformat(ev["ts"])
    lo, hi = (t - timedelta(hours=24)).isoformat(timespec="seconds"), (t + timedelta(hours=24)).isoformat(timespec="seconds")
    best = None
    for c in conn.execute("SELECT * FROM events WHERE sid=? AND kind='filing' AND id != ? AND ts BETWEEN ? AND ? "
                          f"AND type NOT IN ({','.join('?' * len(_SKIP_TYPES))}) "
                          "AND (data IS NULL OR data NOT LIKE '%\"copy_of\"%')",
                          (ev["sid"], ev["id"], lo, hi, *_SKIP_TYPES)).fetchall():
        if _XBRL.search(c["url"] or "") or not matches(conn, c, kind, n):
            continue
        gap = abs((datetime.fromisoformat(c["ts"]) - t).total_seconds())
        if best is None or gap < best[0]:
            best = (gap, c["id"])
    return best[1] if best else None


def _twin_xbrl(conn: sqlite3.Connection, ev: sqlite3.Row, kind: str, line: str) -> int | None:
    """An XBRL of the same disclosure filed again (NSE re-posts some within minutes): same company, kind and line."""
    t = datetime.fromisoformat(ev["ts"])
    for o in conn.execute("SELECT e.id, e.url, kv.v FROM events e JOIN kv ON kv.k = 'xbrlnote:' || e.id WHERE e.sid=? "
                          "AND e.id != ? AND e.kind='filing' AND e.ts BETWEEN ? AND ?",
                          (ev["sid"], ev["id"], (t - timedelta(hours=24)).isoformat(timespec="seconds"),
                           (t + timedelta(hours=24)).isoformat(timespec="seconds"))).fetchall():
        try:
            v = json.loads(o["v"])
        except ValueError:
            continue
        if kind_of(o["url"]) == kind and v.get("line") == line:
            return o["id"]
    return None


def _has_own(conn: sqlite3.Connection, ev: sqlite3.Row) -> bool:
    """The event already says what happened — its read (full or brief), a summary, an order line, a detail that is more
    than the exchange's line — or its read is still to come."""
    from .documents import _BOILERPLATE
    d = json.loads(ev["data"] or "{}") if ev["data"] else {}
    if d.get("insight") or d.get("pending_ai") or d.get("order"):
        return True
    det = (ev["detail"] or "").strip()
    if det and not _BOILERPLATE.search(det) and det.lower() != (d.get("subject") or "").strip().lower() and len(det) > 40:
        return True
    return conn.execute("SELECT 1 FROM documents WHERE event_id=? AND status IN ('queued', 'downloaded', 'prepared', "
                        "'brief', 'extracted')", (ev["id"],)).fetchone() is not None


def _detach(conn: sqlite3.Connection, copy_id: int, root_id: int) -> None:
    """Undo a copy made on type alone (feeds.primary_for) when the PDF is about something else."""
    e = conn.execute("SELECT data FROM events WHERE id=?", (copy_id,)).fetchone()
    d = json.loads(e["data"] or "{}") if e and e["data"] else {}
    d.pop("copy_of", None)
    conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(d, default=str), copy_id))
    r = conn.execute("SELECT data FROM events WHERE id=?", (root_id,)).fetchone()
    rd = json.loads(r["data"] or "{}") if r and r["data"] else {}
    if rd.get("copies"):
        rd["copies"] = [x for x in rd["copies"] if not (isinstance(x, dict) and x.get("id") == copy_id)]
        conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(rd, default=str), root_id))


def apply(conn: sqlite3.Connection, event_id: int, kind: str, n: dict, settings: dict, *, own: bool) -> None:
    """The line on an event: its detail and data.insight, the headline in its title, its importance (never lowered on
    a PDF's event; a copy stays 'info'), its value when it had none, and a bare 'update' typed by what it is."""
    from .documents import settle_event
    ev = conn.execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
    if ev is None:
        return
    d = json.loads(ev["data"] or "{}") if ev["data"] else {}
    d["insight"] = n["line"]
    d["insight_source"] = "xbrl"
    conn.execute("UPDATE events SET data=? WHERE id=?", (json.dumps(d, default=str), event_id))
    label = n.get("label") or KINDS[kind][0]
    sev = n["severity"]
    if not own and ev["severity"] in _SEV and _SEV.index(ev["severity"]) > _SEV.index(sev):
        sev = ev["severity"]
    settle_event(conn, event_id, severity=sev, title=f"{label}: {n['headline']}"[:160], detail=n["line"])
    if n.get("value_cr") and ev["value_cr"] is None:
        conn.execute("UPDATE events SET value_cr=? WHERE id=?", (n["value_cr"], event_id))
    new_type = n.get("type") or KINDS[kind][3]
    if new_type and ev["type"] == "update":
        conn.execute("UPDATE events SET type=? WHERE id=?", (new_type, event_id))


# ── the job ─────────────────────────────────────────────────────────────────

def fetch(http: Http, url: str) -> bytes | int:
    """The XBRL (cached under data/tracker/raw/xbrl); the HTTP status when it can't be had."""
    from .config import RAW_DIR
    from .financials import _other_host
    p = RAW_DIR / "xbrl" / re.sub(r"[^\w.\-]", "_", url.rsplit("/", 1)[-1])
    if p.exists() and p.stat().st_size:
        return p.read_bytes()
    r = http.get(url)
    if r.status_code in (403, 429):
        return r.status_code
    if r.status_code != 200:
        r = http.get(_other_host(url))
    if r.status_code != 200 or not r.content.lstrip().startswith(b"<"):
        return r.status_code if r.status_code != 200 else 204
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(r.content)
    return r.content


class _Throttled(Exception):
    pass


def run(conn: sqlite3.Connection, http: Http, settings: dict, deadline=lambda: True, limit: int = 12,
        since_days: int = 3, wait_min: int = WAIT_MIN) -> dict:
    from .documents import _order_severity
    from .feeds import mark_copy, root_event

    usd = settings["orders"]["usd_inr"]
    now = now_ist()
    now_s = now.isoformat(timespec="seconds")
    out = {"read": 0, "own": 0, "paired": 0, "to_pdf": 0, "twins": 0, "empty": 0}
    rows = conn.execute(
        "SELECT e.* FROM events e WHERE e.kind='filing' AND e.sid IS NOT NULL AND e.ts >= ? AND e.ts <= ? "
        "AND e.url LIKE '%/xbrl/%.xml' AND e.type NOT IN (" + ",".join("?" * len(_SKIP_TYPES)) + ") "
        "AND NOT EXISTS (SELECT 1 FROM kv WHERE k = 'xbrlnote:' || e.id AND (v NOT LIKE '{%' OR "
        "json_extract(v, '$.done') = 1 OR json_extract(v, '$.next') > ?)) ORDER BY e.ts LIMIT ?",
        ((now - timedelta(days=since_days)).isoformat(timespec="seconds"),
         (now - timedelta(minutes=wait_min)).isoformat(timespec="seconds"), *_SKIP_TYPES, now_s, limit)).fetchall()
    for ev in rows:
        if not deadline():
            break
        kind = kind_of(ev["url"])
        key = f"xbrlnote:{ev['id']}"
        prev = conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
        try:
            tries = int((json.loads(prev["v"]) or {}).get("tries", 0)) if prev else 0
        except (ValueError, AttributeError):
            tries = 0
        v: dict = {"kind": kind, "tries": tries + 1}
        throttled = False
        try:
            copy_root = root_event(conn, ev["id"]) if ev["data"] and '"copy_of"' in ev["data"] else None
            root_row = conn.execute("SELECT * FROM events WHERE id=?", (copy_root,)).fetchone() if copy_root else None
            if kind is None:
                v.update(status="not a kind read here", done=1)
            else:
                try:
                    content = fetch(http, ev["url"])
                except Exception as exc:
                    content = f"error: {exc.__class__.__name__}"
                if content in (403, 429):
                    throttled = True              # NSE throttling: stop, nothing counted
                    raise _Throttled
                if not isinstance(content, bytes):
                    v["status"] = content if isinstance(content, str) else f"HTTP {content}"
                else:
                    out["read"] += 1
                    n = note(kind, content, date.fromisoformat(ev["ts"][:10]), usd,
                             order_sev=lambda x, sid=ev["sid"]: _order_severity(conn, sid, x, settings))
                    if n is None:
                        v.update(status="empty", done=1)
                        out["empty"] += 1
                    else:
                        v.update(status="ok", done=1, line=n["line"])
                        own_words = root_row is not None and _has_own(conn, root_row)
                        if root_row is not None and own_words and root_row["type"] not in _SKIP_TYPES and \
                                not _on_topic(root_row, kind) and not _found(n["keys"], _short_text(root_row)):
                            _detach(conn, ev["id"], root_row["id"])    # paired on type alone with a PDF about something else
                            ev = conn.execute("SELECT * FROM events WHERE id=?", (ev["id"],)).fetchone()
                            root_row = None
                            out["detached"] = out.get("detached", 0) + 1
                        if root_row is not None:
                            v["on"] = root_row["id"]
                            if own_words:
                                v["status"] = "its PDF has its own"
                                out["pdf_has_own"] = out.get("pdf_has_own", 0) + 1
                            else:                                      # an XBRL copy of a PDF that says nothing
                                apply(conn, root_row["id"], kind, n, settings, own=False)
                                apply(conn, ev["id"], kind, n, settings, own=False)
                                out["to_pdf"] += 1
                        elif (p := find_primary(conn, ev, kind, n)) is not None:
                            mark_copy(conn, ev["id"], p)
                            apply(conn, ev["id"], kind, n, settings, own=False)
                            root = root_event(conn, p)
                            rr = conn.execute("SELECT * FROM events WHERE id=?", (root,)).fetchone()
                            if rr is not None and not _has_own(conn, rr):
                                apply(conn, root, kind, n, settings, own=False)
                                out["to_pdf"] += 1
                            v["on"] = root
                            out["paired"] += 1
                        elif (tw := _twin_xbrl(conn, ev, kind, n["line"])) is not None:
                            mark_copy(conn, ev["id"], tw)
                            apply(conn, ev["id"], kind, n, settings, own=False)
                            v["on"] = root_event(conn, tw)
                            out["twins"] += 1
                        else:
                            apply(conn, ev["id"], kind, n, settings, own=True)
                            out["own"] += 1
        except _Throttled:
            pass
        except Exception as exc:             # one bad filing never stops the tick: it is retried
            conn.rollback()
            v = {"kind": kind, "tries": tries + 1, "status": f"error: {exc.__class__.__name__}: {exc}"[:200]}
        if throttled:
            break
        if not v.get("done"):
            v["done"] = int(tries + 1 >= 4)
            if not v["done"]:
                v["next"] = (now + timedelta(minutes=(30, 120, 480)[min(tries, 2)])).isoformat(timespec="seconds")
        conn.execute("INSERT OR REPLACE INTO kv(k, v, updated_at) VALUES(?,?,?)",
                     (key, json.dumps(v, ensure_ascii=False), now_s))
        conn.commit()
    return out
