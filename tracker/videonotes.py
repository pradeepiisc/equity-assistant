"""
YouTube link → notes, with a review step.

  python -m tracker video-notes ask [--slot evening|morning]   pop-up asking for link(s); runs `add` in the background
  python -m tracker video-notes add URL [URL …] [--force]      captions → English → facts → DRAFT in notes/_inbox/
  python -m tracker video-notes list                           drafts waiting for review
  python -m tracker video-notes show ID                        the tracker note, symbols and doubts of a draft
  python -m tracker video-notes approve ID|--all               draft → notes/, archive, knowledge; re-index
  python -m tracker video-notes reject ID                      draft → notes/_inbox/_rejected/

Nothing reaches notes/ (the only folder the tracker reads) until you approve. Drafts live in notes/_inbox/<id>/
(a sub-folder, which the notes indexer ignores): tracker.md, archive.md, knowledge/*.md, meta.json.
Translation and extraction use the local ollama model (free; slow is fine).
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

import requests

from . import config, localllm
from .config import NOTES_DIR, ROOT
from .util import IST, now_ist

INBOX = NOTES_DIR / "_inbox"
FF_DIR = ROOT / "data" / "ff-notes"
OTHER_DIR = ROOT / "data" / "video-notes"
STATE = ROOT / "data" / "tracker" / "video_prompt.json"
LOG = ROOT / "data" / "tracker" / "logs" / "video_notes.log"
def _ytdlp() -> Path:
    for p in (Path(sys.executable).parent / "yt-dlp", ROOT / ".venv" / "bin" / "yt-dlp"):
        if p.exists():
            return p
    return Path(shutil.which("yt-dlp") or "yt-dlp")


YTDLP = _ytdlp()
COOKIES = FF_DIR / "cookies.txt"
TRANSLATE_MODEL = "gemma4:26b-a4b"
URL_RE = re.compile(r"https?://(?:www\.|m\.)?(?:youtube\.com/(?:watch\?v=|live/|shorts/)|youtu\.be/)([\w-]{11})[^\s,]*")


def _log(msg: str) -> None:
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(f"{now_ist():%Y-%m-%d %H:%M:%S} {msg}\n")
    print(msg, flush=True)


def slugify(s: str, n: int = 60) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:n].strip("-") or "video"


def video_ids(text: str) -> list[tuple[str, str]]:
    seen, out = set(), []
    for m in URL_RE.finditer(text):
        if m.group(1) not in seen:
            seen.add(m.group(1))
            out.append((m.group(1), m.group(0).rstrip(").,")))
    return out


def _dest(channel: str) -> Path:
    return FF_DIR if "financially free" in channel.lower() else OTHER_DIR / slugify(channel, 40)


def _manifests() -> list[dict]:
    out = []
    for p in (FF_DIR / "_manifest.json", *OTHER_DIR.glob("*/_manifest.json")):
        if p.exists():
            out.append(json.loads(p.read_text()).get("videos", {}))
    return out


def already_known(vid: str) -> str | None:
    if any(vid in m for m in _manifests()):
        return "already in a manifest"
    for d in (INBOX.glob("*/meta.json") if INBOX.exists() else []):
        if json.loads(d.read_text()).get("video_id") == vid:
            return f"draft waiting for review ({d.parent.name})"
    return None


# ---------------------------------------------------------------- fetch
def fetch(vid: str, url: str, work: Path) -> tuple[dict, list[tuple[int, str]], str]:
    """(info, [(minute, text)], caption language)."""
    work.mkdir(parents=True, exist_ok=True)
    info_p = work / f"{vid}.info.json"
    err = ""
    for langs in ("hi-orig,en-orig", "en,hi"):          # originals first; "en"/"hi" may be auto-translations (429-prone)
        cmd = [str(YTDLP), "-q", "--no-warnings", "--skip-download", "--ignore-no-formats-error", "--write-info-json", "--write-subs", "--write-auto-subs",
               "--sub-langs", langs, "--sub-format", "json3", "-o", str(work / "%(id)s.%(ext)s"),
               f"https://www.youtube.com/watch?v={vid}"]
        if COOKIES.exists():
            cmd[1:1] = ["--cookies", str(COOKIES)]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        err = (r.stderr.strip().splitlines() or ["no output"])[-1][:300]
        if any((work / f"{vid}.{l}.json3").exists() for l in ("hi-orig", "en-orig", "en", "hi")):
            break
    if not info_p.exists():
        raise RuntimeError("yt-dlp: " + err)
    info = json.loads(info_p.read_text())
    for lang in ("hi-orig", "en-orig", "en", "hi"):
        p = work / f"{vid}.{lang}.json3"
        if p.exists():
            chunks: dict[int, list[str]] = {}
            for e in json.loads(p.read_text()).get("events", []):
                t = "".join(s.get("utf8", "") for s in e.get("segs", [])).replace("\n", " ").strip()
                if t:
                    chunks.setdefault(e["tStartMs"] // 60000, []).append(t)
            if chunks:
                return info, [(m, " ".join(v)) for m, v in sorted(chunks.items())], lang
    raise RuntimeError("no captions available yet (fresh uploads may need hours) or membership level too low")


# ---------------------------------------------------------------- translate + extract
def _ollama(settings: dict, model: str, prompt: str, timeout: float = 900) -> str:
    url = (settings["llm"].get("local_url") or "http://127.0.0.1:11434").rstrip("/")
    for _ in range(3):
        try:
            r = requests.post(f"{url}/api/generate", json={"model": model, "prompt": prompt, "stream": False, "think": False,
                                                           "options": {"temperature": 0.1, "num_ctx": 8192}}, timeout=timeout)
            return r.json()["response"].strip()
        except Exception as e:  # noqa: BLE001
            err = e
    raise RuntimeError(f"ollama translation failed: {err}")


def translate(settings: dict, minutes: list[tuple[int, str]], lang: str) -> str:
    """Markdown transcript with a header per 2 minutes; English captions are kept as spoken."""
    out = []
    for k in range(0, len(minutes), 2):
        grp = minutes[k:k + 2]
        text = " ".join(t for _, t in grp)
        if not lang.startswith("en"):
            text = _ollama(settings, TRANSLATE_MODEL,
                           "Translate this Hindi/Hinglish auto-generated (ASR) transcript of an Indian stock-market video "
                           "into clear English. Keep company names, numbers, percentages and tickers exact; fix obvious ASR "
                           "garbles only when certain, otherwise mark [?]. Output only the translation.\n\n" + text)
        m = grp[0][0]
        out.append(f"### [{m // 60}:{m % 60:02d}:00]\n{text}\n")
    return "\n".join(out)


PROMPT = """You turn the English transcript of an investing video into structured notes for a personal stock tracker.
Rules: use ONLY what the speaker says; keep every number exactly (with units, years, % and Rs/cr); never invent a view or a
stance; if the speaker states no clear stance use "none"; mark anything an ASR garble might have damaged in "uncertain".
Ignore promotions (webinars, subscriptions) and disclaimers.

Return one JSON object:
{{"kind": "company" | "knowledge" | "mixed",
 "tldr": ["3-8 bullets for the whole video"],
 "companies": [{{"name": "as spoken, full company name", "symbol_hint": "NSE symbol if you are sure, else empty",
   "stance": "add|reduce|exit|watch|hold|avoid|none (only if the speaker clearly says it)",
   "business": "one sentence", "facts": ["each fact with its numbers"], "triggers": [], "risks": [], "valuation": ["cases, PE, CAGR, targets said"]}}],
 "knowledge": [{{"title": "generic lesson title", "points": ["generic, not company-specific"]}}],
 "uncertain": ["doubts"]}}

Video title: {title}
Transcript:
{text}"""


def extract(conn, settings: dict, title: str, transcript: str, vid: str) -> dict:
    model = settings["llm"].get("videonotes_model") or settings["llm"].get("local_model") or TRANSLATE_MODEL
    return localllm.chat_json(conn, settings, PROMPT.format(title=title, text=transcript), purpose="video_notes",
                              cache_name=f"video_notes_{vid}", max_tokens=7000, model=model, timeout=1800)


# ---------------------------------------------------------------- company names
# Spoken names reach us through Hindi ASR and a translation: "Sambhav Steel" (Sambhv Steel Tubes), "Sunsera" (Sansera),
# "Bajaj Health Care" (Bajaj Healthcare), "Kens" (Kaynes). An exact name match misses all of them, so a name that
# doesn't match goes through name_candidates(): the same letters without spaces (two words or more) is taken as it is;
# anything else — close spellings (difflib), at most six candidates — goes to gpt-4.1 with what the speaker said the
# company does, which picks one or names the right NSE symbol only when it is sure. A foreign company is never matched.
_REF: list | None = None
FOREIGN_RE = re.compile(r"US[- ]listed|listed (?:in|on) the US|\bNasdaq\b|\bNYSE\b|\bS&P 500\b|Wall Street|"   # listed abroad
                        r"(?:mover|gainer|loser)s?\b[^.;]{0,20}\bin the US\b|\bin the US market|"
                        r"\$\s?\d[\d.,]*\s?(?:billion|bn|trillion)", re.I)
NAME_PROMPT = """A stock-market video (title: "{title}") mentions a company by a name that came through Hindi speech
recognition and a translation, so the spelling may be off. Is it a company listed in India (NSE / BSE), and which one?

Name as heard: {name}
What the speaker said about it: {business}
Other companies named in the same video: {others}

Close spellings among Indian listed companies (may all be wrong):
{cands}

Answer one JSON object: {{"pick": <a candidate's number, or 0>, "nse_symbol": "<when none of the candidates is it but
you know the right Indian listed company, its NSE symbol (or BSE code); else empty>", "foreign": true|false,
"sure": true|false}}.
Rules: "sure" only when the name is a plausible mishearing of that company AND what the speaker said fits its business.
When what was said is too thin to tell the candidates apart (e.g. only "a finance company"), sure is false.
A company listed only abroad (US etc. — when the video lists US stocks, a famous foreign name like HP, Oracle or AMD is
that foreign company, not an Indian namesake), a private or unlisted company, a sector, or a group name shared by several
listed companies ("Adani", "Jubilant", "Tata") with nothing saying which one, is not a match: pick 0, empty symbol.
Never guess."""


def _ref(conn) -> list:
    global _REF
    if _REF is None:
        _REF = [r for r in conn.execute("SELECT exch, code, isin, symbol, name, norm_name FROM refdata "
                                        "WHERE norm_name IS NOT NULL AND norm_name != ''")]
    return _REF


def name_candidates(conn, name: str, k: int = 6) -> tuple[object | None, list]:
    """(the one sure match or None, [(score, refdata row)] candidates, one per issuer, best first).
    Sure = the same letters without spaces, two words or more, one issuer ("Bajaj Health Care" → Bajaj Healthcare)."""
    from difflib import SequenceMatcher

    from .util import norm_name
    q = norm_name(name)
    toks = q.split()
    if not toks:
        return None, []
    qs = q.replace(" ", "")
    best: dict[str, tuple[float, object]] = {}
    for r in _ref(conn):
        n = r["norm_name"]
        ns = n.replace(" ", "")
        key = (r["isin"] or r["code"])[:7]              # the issuer: one company on NSE and BSE counts once
        if ns == qs:
            score = 1.0
        else:
            nt = n.split()
            score = min(0.99, max(SequenceMatcher(None, qs, ns).ratio(),
                                  SequenceMatcher(None, qs, "".join(nt[:len(toks)])).ratio(),
                                  SequenceMatcher(None, toks[0], nt[0]).ratio() * (0.9 if len(toks[0]) >= 5 else 0.85)))
        if score >= 0.78 and score > best.get(key, (0, None))[0]:
            best[key] = (score, r)
    ranked = sorted(best.values(), key=lambda x: -x[0])[:k]
    exact = [r for s, r in ranked if s == 1.0]
    return (exact[0] if len(exact) == 1 and len(toks) >= 2 else None), ranked


def _pick(conn, settings: dict | None, c: dict, title: str, ranked: list, others: str = "") -> dict | None:
    """gpt-4.1's match for a name the spelling rules can't settle → universe.resolve() result, or None."""
    from . import extract, universe
    if settings is None:
        return None
    cands = "\n".join(f"{i}. {r['name']} ({r['exch']}: {r['symbol'] or r['code']})" for i, (_, r) in enumerate(ranked, 1))
    said = "; ".join(str(x) for x in ([c.get("business")] + list(c.get("facts") or [])[:3]) if x) or "not given"
    if FOREIGN_RE.search(said):
        return None                                     # the speaker placed it abroad: never an Indian namesake
    prompt = NAME_PROMPT.format(title=title, name=c.get("name"), business=said[:600], cands=cands or "none",
                                others=others[:700] or "none")
    key = re.sub(r"[^a-z0-9]+", "_", (c.get("name") or "").lower())[:40] + "_" + \
        __import__("hashlib").sha256(prompt.encode()).hexdigest()[:12]
    try:
        out = extract.llm_json(conn, settings, prompt, purpose="video_names", sid=None, cache_name=f"video_name_{key}",
                               max_tokens=120)
    except Exception as exc:                            # noqa: BLE001 — budget / network: the name stays unresolved
        _log(f"name check '{c.get('name')}': {exc.__class__.__name__}: {str(exc)[:80]}")
        return None
    if out.get("sure") is not True or out.get("foreign") is True:
        return None
    try:
        i = int(out.get("pick") or 0)
    except (TypeError, ValueError):
        i = 0
    if 1 <= i <= len(ranked):
        row = ranked[i - 1][1]
        return universe.resolve(conn, isin=row["isin"] or "", symbol=row["code"] if row["exch"] == "NSE" else "",
                                bse_code=row["code"] if row["exch"] == "BSE" else "")
    sym = str(out.get("nse_symbol") or "").strip().upper()
    return universe.resolve(conn, symbol=sym, exchange="BSE" if sym.isdigit() else "NSE") if sym else None


def _sid(conn, c: dict, title: str = "", settings: dict | None = None, few: bool = True, others: str = "") -> dict | None:
    """`few`: the video is about a handful of companies; in a long recap a name with no close spelling (most are
    US companies) is not sent to gpt-4.1."""
    from . import universe
    res = None
    if c.get("symbol_hint"):
        res = universe.resolve(conn, symbol=c["symbol_hint"])
    res = res or universe.resolve(conn, name=c.get("name") or "")
    if res or not (c.get("name") or "").strip():
        return res
    sure, ranked = name_candidates(conn, c["name"])
    if sure is not None:
        res = universe.resolve(conn, isin=sure["isin"] or "", symbol=sure["code"] if sure["exch"] == "NSE" else "",
                               bse_code=sure["code"] if sure["exch"] == "BSE" else "")
    elif ranked or few:
        res = _pick(conn, settings, c, title, ranked, others)
    if res:
        _log(f"name '{c['name']}' → {res['sid']} ({res['name']}){'' if sure is not None else ' [gpt check]'}")
    return res


# ---------------------------------------------------------------- render
def company_lines(conn, ex: dict, short: str, d: str, title: str, settings: dict | None = None) -> tuple[list, list, list]:
    """The tracker note's `$SYMBOL` lines for an extraction → (lines, names as spoken, unresolved names)."""
    unresolved, lines, names = [], [], []
    allc = [c for c in ex.get("companies") or [] if isinstance(c, dict)]
    few = len(allc) <= 6
    for c in allc:
        others = ", ".join(str(o.get("name")) for o in allc if o is not c)
        res = _sid(conn, c, title, settings, few, others)
        names.append(c.get("name", "?"))
        stance = c.get("stance") if c.get("stance") in ("add", "reduce", "exit", "watch", "hold", "avoid") else "mention"
        label = f"${res['sid']}" if res else f"UNRESOLVED({c.get('name')})"
        if not res:
            unresolved.append(c.get("name"))
        tag = f"{short} ({date.fromisoformat(d):%-d %b %Y})"
        first = True
        for kind, items in (("business", [c.get("business")] if c.get("business") else []), ("facts", c.get("facts") or []),
                            ("triggers", c.get("triggers") or []), ("risks", c.get("risks") or []),
                            ("valuation", c.get("valuation") or [])):
            if not items:
                continue
            body = "; ".join(str(i).strip().rstrip(".") for i in items)
            if first:
                lines.append(f"{label} {stance} — {tag}: {kind} — {body}." if kind != "facts" else f"{label} {stance} — {tag}: {body}.")
                first = False
            else:
                lines.append(f"{label} {kind}: {body}.")
    return lines, names, unresolved


def _fmt_date(ud: str) -> str:
    return f"{ud[:4]}-{ud[4:6]}-{ud[6:]}" if len(ud) == 8 else ud


def render(conn, vid: str, url: str, info: dict, lang: str, ex: dict, transcript: str) -> dict:
    d = _fmt_date(info.get("upload_date") or now_ist().strftime("%Y%m%d"))
    channel = (info.get("channel") or info.get("uploader") or "unknown").replace("™", "").replace("(TM)", "").strip()
    title = info.get("title") or vid
    dur = info.get("duration_string") or ""
    short = "FF" if "financially free" in channel.lower() else channel
    slug = slugify(title)
    doubts = list(ex.get("uncertain") or [])
    lines, names, unresolved = company_lines(conn, ex, short, d, title, config.load_settings())
    tracker_title = f"{short} · {', '.join(names[:4]) or title}"[:110]
    tracker_md = (f'---\ntitle: "{tracker_title}"\nsource: https://www.youtube.com/watch?v={vid}\nchannel: {channel}\n'
                  f'date: {d}\n---\n' + "\n".join(lines) + "\n")
    tl = "\n".join(f"- {t}" for t in ex.get("tldr") or [])
    archive_md = (f"# {title}\n\n- **Upload date:** {d}\n- **Video:** {title}\n- **Channel:** {channel}\n- **URL:** {url}\n"
                  f"- **Duration:** {dur}\n- **Source:** captions ({lang}); translated with the local model, summarised by the "
                  f"local model — review before relying on numbers\n- **Companies covered:** {', '.join(names) or '-'}\n\n"
                  f"## TL;DR\n{tl}\n\n---\n## Full transcript (English)\n\n{transcript}\n"
                  + ("\n---\n## Doubts flagged by the extractor\n" + "\n".join(f"- {u}" for u in doubts) + "\n" if doubts else ""))
    knowledge = {}
    for k in ex.get("knowledge") or []:
        if k.get("points"):
            knowledge[f"{d}-{slugify(k.get('title') or 'lesson')}.md"] = (
                f"# {k.get('title')}\n\n- **Type:** Generic method (knowledge note)\n- **Video:** {title}\n- **Channel:** {channel}\n"
                f"- **Upload date:** {d}\n- **URL:** {url}\n\n## Points\n" + "\n".join(f"- {p}" for p in k["points"]) + "\n")
    return {"video_id": vid, "url": url, "title": title, "channel": channel, "date": d, "duration": dur,
            "duration_s": info.get("duration"), "slug": slug, "kind": ex.get("kind"), "companies": names,
            "unresolved": unresolved, "doubts": doubts, "lang": lang,
            "tracker_name": f"{d}-{slugify(short, 12)}-{slug}.md", "archive_name": f"{d}-{slug}.md",
            "tracker_md": tracker_md if lines else "", "archive_md": archive_md, "knowledge": knowledge}


def write_draft(r: dict) -> Path:
    dd = INBOX / f"{r['date']}-{r['video_id']}"
    (dd / "knowledge").mkdir(parents=True, exist_ok=True)
    if r["tracker_md"]:
        (dd / "tracker.md").write_text(r["tracker_md"])
    (dd / "archive.md").write_text(r["archive_md"])
    for n, t in r["knowledge"].items():
        (dd / "knowledge" / n).write_text(t)
    meta = {k: v for k, v in r.items() if k not in ("tracker_md", "archive_md", "knowledge")}
    meta["knowledge_files"] = list(r["knowledge"])
    meta["created_at"] = now_ist().isoformat(timespec="seconds")
    (dd / "meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False))
    return dd


def process(url: str, vid: str, *, force: bool = False) -> Path | None:
    from .db import connect
    why = None if force else already_known(vid)
    if why:
        _log(f"{vid}: skipped, {why}")
        return None
    settings = config.load_settings()
    if not localllm.available(settings, TRANSLATE_MODEL):
        raise RuntimeError(f"ollama / {TRANSLATE_MODEL} is not available")
    work = ROOT / "data" / "tracker" / "raw" / "video_notes"
    _log(f"{vid}: fetching captions")
    info, minutes, lang = fetch(vid, url, work)
    _log(f"{vid}: {info.get('title')} — {len(minutes)} min of captions ({lang}); translating")
    transcript = translate(settings, minutes, lang)
    _log(f"{vid}: extracting")
    conn = connect()
    ex = extract(conn, settings, info.get("title") or vid, transcript, vid)
    dd = write_draft(render(conn, vid, url, info, lang, ex, transcript))
    _log(f"{vid}: draft ready → {dd.relative_to(ROOT)}")
    return dd


def add(urls_text: str, force: bool = False) -> int:
    ids = video_ids(urls_text)
    if not ids:
        _log("no YouTube link found")
        return 1
    made = failed = 0
    for vid, url in ids:
        try:
            made += bool(process(url, vid, force=force))
        except Exception as e:  # noqa: BLE001
            failed += 1
            _log(f"{vid}: FAILED — {e}")
    if made or failed:
        _notify(f"{made} video note draft(s) ready for review" + (f", {failed} failed" if failed else ""),
                "python -m tracker video-notes list")
    return 1 if failed and not made else 0


# ---------------------------------------------------------------- review
def drafts() -> list[Path]:
    return sorted(p.parent for p in INBOX.glob("*/meta.json")) if INBOX.exists() else []


def _find(key: str) -> Path:
    m = [d for d in drafts() if key in d.name]
    if len(m) != 1:
        raise SystemExit(f"{len(m)} drafts match '{key}'; ids: " + ", ".join(d.name for d in drafts()))
    return m[0]


def list_() -> int:
    ds = drafts()
    for d in ds:
        m = json.loads((d / "meta.json").read_text())
        flag = f"  UNRESOLVED: {', '.join(m['unresolved'])}" if m["unresolved"] else ""
        print(f"{d.name}  {m['title'][:60]}  [{', '.join(m['companies'][:4])}]  knowledge:{len(m['knowledge_files'])}{flag}")
    print(f"{len(ds)} draft(s). Review: python -m tracker video-notes show ID  |  approve ID  |  reject ID")
    return 0


def show(key: str) -> int:
    d = _find(key)
    m = json.loads((d / "meta.json").read_text())
    print(f"# {m['title']}  ({m['channel']}, {m['date']}, {m['url']})\nFiles: {d}\n")
    if m["unresolved"]:
        print("UNRESOLVED (edit tracker.md: replace UNRESOLVED(name) by $SYMBOL, or delete the lines):", m["unresolved"], "\n")
    print((d / "tracker.md").read_text() if (d / "tracker.md").exists() else "(no company lines)")
    for n in m["knowledge_files"]:
        print(f"\n--- knowledge/{n}\n" + (d / "knowledge" / n).read_text())
    if m["doubts"]:
        print("\nDoubts:", *m["doubts"], sep="\n- ")
    return 0


def _add_manifest(dest: Path, m: dict) -> None:
    mp = dest / "_manifest.json"
    man = json.loads(mp.read_text()) if mp.exists() else {"last_processed_url": "", "last_processed_line": 0, "videos": {}}
    man["videos"][m["video_id"]] = {"url": m["url"], "title": m["title"], "channel": m["channel"], "duration_s": m["duration_s"],
                                    "upload_date": m["date"].replace("-", ""), "status": "done", "note_file": m["archive_name"],
                                    "tracker_note": m["tracker_name"] if (m.get("kind") != "knowledge") else None,
                                    "knowledge_notes": m["knowledge_files"], "companies": ", ".join(m["companies"]),
                                    "processed_at": now_ist().date().isoformat(), "translator": "local model (video-notes)"}
    mp.write_text(json.dumps(man, indent=1, ensure_ascii=False))
    ip = dest / "index.md"
    row = f"| {m['date']} | [{m['title'].replace('|', '/')}]({m['url']}) ({m['duration']}) | {', '.join(m['companies'])[:110]} | [{m['archive_name']}]({m['archive_name']}) |"
    if ip.exists():
        lines = ip.read_text().split("\n")
        i = next((k for k, l in enumerate(lines) if l.startswith("|---")), None)
        if i is not None:
            lines.insert(i + 1, row)
            ip.write_text("\n".join(lines))
            return
    ip.write_text("# Video notes index\n\n| Uploaded | Video | Companies | Note |\n|---|---|---|---|\n" + row + "\n")


def approve(key: str | None, all_: bool = False) -> int:
    for d in (drafts() if all_ else [_find(key)]):
        m = json.loads((d / "meta.json").read_text())
        tr = d / "tracker.md"
        if tr.exists() and "UNRESOLVED(" in tr.read_text():
            print(f"{d.name}: still has UNRESOLVED(...) lines — edit {tr} first")
            continue
        dest = _dest(m["channel"])
        (dest / "knowledge").mkdir(parents=True, exist_ok=True)
        if tr.exists():
            shutil.copy(tr, NOTES_DIR / m["tracker_name"])
        shutil.copy(d / "archive.md", dest / m["archive_name"])
        for n in m["knowledge_files"]:
            shutil.copy(d / "knowledge" / n, dest / "knowledge" / n)
        _add_manifest(dest, m)
        shutil.rmtree(d)
        print(f"{d.name}: approved → notes/{m['tracker_name'] if tr.exists() else '(no company note)'}, archive in {dest.relative_to(ROOT)}")
    from . import jobs
    jobs.notes_job()
    return 0


def reject(key: str) -> int:
    d = _find(key)
    (INBOX / "_rejected").mkdir(parents=True, exist_ok=True)
    shutil.move(str(d), str(INBOX / "_rejected" / d.name))
    print(f"{d.name}: moved to notes/_inbox/_rejected/")
    return 0


# ---------------------------------------------------------------- the pop-up
def _notify(msg: str, sub: str = "") -> None:
    subprocess.run(["osascript", "-e", f'display notification "{sub}" with title "Video notes" subtitle "{msg}"'],
                   capture_output=True)


def _state() -> dict:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def _answered(day: date) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps({"answered": day.isoformat()}))


def _prev_weekday(d: date) -> date:
    d -= timedelta(days=1)
    while d.weekday() >= 5:
        d -= timedelta(days=1)
    return d


def ask(slot: str = "evening", force: bool = False) -> int:
    today = now_ist().date()
    last = date.fromisoformat(_state().get("answered", "2000-01-01"))
    if not force:
        if today.weekday() >= 5:
            return 0
        if slot == "evening" and last >= today:
            return 0
        if slot == "morning" and last >= _prev_weekday(today):
            return 0                                   # yesterday evening was answered
    clip = subprocess.run(["pbpaste"], capture_output=True, text=True).stdout
    pre = " ".join(u for _, u in video_ids(clip))
    pending = len(drafts())
    msg = ("Paste YouTube link(s) to turn into notes (several: separate with spaces)." +
           (f"\\n\\n{pending} draft(s) are waiting: python -m tracker video-notes list" if pending else "") +
           ("\\n\\n(You did not answer yesterday evening.)" if slot == "morning" else ""))
    script = (f'display dialog "{msg}" default answer "{pre}" with title "Video notes" '
              f'buttons {{"Nothing today", "Process"}} default button "Process" giving up after 900')
    r = subprocess.run(["osascript", "-e", script], capture_output=True, text=True)
    out = r.stdout
    if r.returncode != 0 or "gave up:true" in out:
        _log(f"{slot}: pop-up dismissed or timed out")
        return 0
    _answered(today)
    text = out.split("text returned:", 1)[-1].split(", gave up:")[0] if "button returned:Process" in out else ""
    if not video_ids(text):
        _log(f"{slot}: nothing to process")
        return 0
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as lf:
        subprocess.Popen([sys.executable, "-m", "tracker", "video-notes", "add", *[u for _, u in video_ids(text)]],
                         cwd=ROOT, stdout=lf, stderr=lf, start_new_session=True)
    _notify("Processing started", "Drafts will appear for review; this takes a while")
    return 0
