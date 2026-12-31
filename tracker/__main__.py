"""
Tracker CLI.

  python -m tracker init                 # exchange master data + universe (holdings, watchlist, notes)
  python -m tracker prices [--days 400]  # official NSE/BSE bhavcopy → prices (back-fills gaps)
  python -m tracker signals              # DMAs, phases, crossovers → events
  python -m tracker feeds                # NSE filings RSS (orders, fund raising, SAST, pledges…)
  python -m tracker deals                # NSE bulk / block deals
  python -m tracker shareholding         # quarterly shareholding history from Screener files
  python -m tracker notes                # index notes/*.md
  python -m tracker alerts [--no-push]   # raise alerts for new events, push macOS notifications
  python -m tracker docs [--seconds 600] [--no-llm]   # filings → PDFs → LLM extraction (daily budget)
  python -m tracker results              # quarterly numbers from NSE results XBRL
  python -m tracker bse                  # one due BSE-only company via Screener (Chrome debug session)
  python -m tracker tick [--force]       # one scheduler pass (runs only what is due; --force polls every feed)
  python -m tracker serve [--port 7788]  # dashboard + background polling (tick at start-up, then every 3 min)
  python -m tracker reread ID [ID …]     # read documents again with the current pipeline; rewrites their events
  python -m tracker eval-nightly [--force]   # comparison week: local reads 17:00–21:00, grading, <mon>-<d>-eval.md
  python -m tracker eval-final [--force]     # comparison week: overall table and decision, once after 7 evenings
  python -m tracker priority                 # 21:00: held/watched stocks with new filings, invest more → exit
  python -m tracker video-notes ask|add URL|list|show ID|approve ID|reject ID   # YouTube link → reviewed notes
  python -m tracker breadth [--grid]         # holdings' market breadth: regime, washouts, 12-month back-test
  python -m tracker breakouts [--backtest]   # Today's breakout card (followed stocks under 0.5%) / its back-test
  python -m tracker portfolio-history [--rebuild]   # your real portfolio day by day, from tradebooks + daily Kite saves
  python -m tracker ff-master [--fetch | --file DIR]   # FF Master Tracker: quality grades, verdicts, targets (weekly)
  python -m tracker ff-concall [--fetch | --file DIR | --validate | --adopt | --reread N]   # FF concall matrix as our benchmark
  python -m tracker ff-orders [--fetch | --file DIR | --validate | --reread N [--books] | --feed]   # FF Order Tracking vs ours
  python -m tracker ff-mood [--fetch | --file DIR | --rebuild | --validate | --adopt]   # FF Market Mood vs our rebuild
  python -m tracker quality --validate | --weekly | --adopt | --grade SID … | --refresh N   # our grade vs FF's
  python -m tracker status
"""
from __future__ import annotations

import argparse
import sys

from . import jobs


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m tracker", description="Stock tracker")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    sp = sub.add_parser("prices")
    sp.add_argument("--days", type=int, default=None)
    sub.add_parser("signals")
    sub.add_parser("feeds")
    sub.add_parser("deals")
    sub.add_parser("shareholding")
    sub.add_parser("notes")
    sd = sub.add_parser("docs")
    sd.add_argument("--seconds", type=float, default=600)
    sd.add_argument("--no-llm", action="store_true", help="discover, download and prepare only")
    sub.add_parser("results")
    sub.add_parser("bse")
    sa = sub.add_parser("alerts")
    sa.add_argument("--no-push", action="store_true")
    st = sub.add_parser("tick")
    st.add_argument("--no-push", action="store_true")
    st.add_argument("--force", action="store_true", help="poll every feed now, ignoring cadence")
    st.add_argument("--source", default="cli", help=argparse.SUPPRESS)
    sv = sub.add_parser("serve")
    sv.add_argument("--port", type=int, default=None)
    sv.add_argument("--no-poll", action="store_true", help="serve pages only; don't poll in the background")
    sub.add_parser("status")
    sph = sub.add_parser("portfolio-history", help="your real portfolio day by day (tradebooks in data/tracker/tradebook/ "
                                                   "+ the daily Kite saves) and the reconciliation")
    sph.add_argument("--rebuild", action="store_true", help="rebuild even if no input changed")
    sff = sub.add_parser("ff-master", help="FF Master Tracker → the tracker: pull (cookie in data/tracker/ff/cookies.txt) "
                                           "or load saved JSON, then list what FF holds for followed stocks")
    sff.add_argument("--fetch", action="store_true", help="pull the feeds now")
    sff.add_argument("--file", help="load the newest saved master-*.json in this folder instead of pulling")
    sfc = sub.add_parser("ff-concall", help="FF's concall guidance matrix as the benchmark for our Concall board: pull, "
                                            "store, validate (75/25 by symbol), propose a tag rule")
    sfc.add_argument("--fetch", action="store_true", help="pull the matrix now (all nine quarters on the first pull)")
    sfc.add_argument("--file", help="load the newest saved matrix-off*.json.gz of each offset in this folder")
    sfc.add_argument("--validate", action="store_true", help="re-validate now: report + rule proposal (not adopted)")
    sfc.add_argument("--adopt", action="store_true", help="approve the proposed tag rule: the board uses it from now on")
    sfc.add_argument("--reread", type=int, metavar="N", help="re-read up to N queued transcripts now (LLM, back-fill budget)")
    sfo = sub.add_parser("ff-orders", help="FF Order Tracking: pull order books and orders, add FF's companies to the discovery "
                                           "universe, validate ours (75/25 by symbol), re-read FF's source filings ourselves")
    sfo.add_argument("--fetch", action="store_true", help="pull the feeds now")
    sfo.add_argument("--file", help="load the newest saved raw feeds (timeline-*, orders-* …) in this folder")
    sfo.add_argument("--validate", action="store_true", help="validate now and write the report")
    sfo.add_argument("--reread", type=int, metavar="N", help="read up to N of FF's source filings ourselves (back-fill budget)")
    sfo.add_argument("--books", action="store_true", help="with --reread: order-book sources only")
    sfo.add_argument("--feed", action="store_true", help="read discovery companies' filings from the market-wide feed now")
    sfm = sub.add_parser("ff-mood", help="FF Market Mood: pull FF's whole-market breadth, rebuild it from the NSE panel, "
                                         "validate ours (first 75%% of days fit, last 25%% held out)")
    sfm.add_argument("--fetch", action="store_true", help="pull FF's feeds now")
    sfm.add_argument("--file", help="load the newest saved raw feeds (mood-*, rsi-*, breadth-* …) in this folder")
    sfm.add_argument("--rebuild", action="store_true", help="rebuild our whole-market breadth now (market-cap files first)")
    sfm.add_argument("--validate", action="store_true", help="validate now: report + definitions proposal (not adopted)")
    sfm.add_argument("--adopt", action="store_true", help="make the proposed definitions the ones in use, then rebuild")
    sq = sub.add_parser("quality", help="business quality Good / Moderate / Poor from Screener numbers; "
                                        "--validate fits the rule on 75%% of FF's grades and tests the rest")
    sq.add_argument("--validate", action="store_true", help="refit on FF's grades: report + proposal (not adopted)")
    sq.add_argument("--weekly", action="store_true", help="the weekly re-check now: change since last week, FF grade changes")
    sq.add_argument("--adopt", action="store_true", help="make the latest proposal the rule in use; re-grade all")
    sq.add_argument("--grade", nargs="*", metavar="SID")
    sq.add_argument("--refresh", type=int, metavar="N", help="grade the N most overdue followed stocks")
    sbo = sub.add_parser("breakouts", help="breakouts in followed stocks under 0.5% of the portfolio, and the back-test")
    sbo.add_argument("--backtest", action="store_true")
    sbr = sub.add_parser("breadth", help="holdings' market breadth: regime (Deploy / Hold / Hold cash) and its back-test")
    sbr.add_argument("--grid", action="store_true", help="also the neighbouring thresholds")
    sk = sub.add_parser("kite-daily", help="save today's holdings for every Kite account (the 16:00 job)")
    sk.add_argument("--force", action="store_true", help="also accounts already saved today")
    sv2 = sub.add_parser("valuations", help="write the valuation memo (analyst prompt) for held / watched companies")
    sv2.add_argument("--all", action="store_true", help="every held and watched company, not just stale ones")
    sv2.add_argument("--sid", action="append", help="only these companies (repeatable)")
    sv2.add_argument("--workers", type=int, default=4)
    spt = sub.add_parser("pe-types", help="tag held / watched companies with their kind of business for the P/E scorecard")
    spt.add_argument("--all", action="store_true", help="re-tag every held and watched company, not just untagged ones")
    spt.add_argument("--sid", action="append", help="only these companies (repeatable)")
    spt.add_argument("--workers", type=int, default=4)
    st2 = sub.add_parser("transcripts", help="old concall transcripts: what has been read, and moving them to the Trash")
    st2.add_argument("--trash", action="store_true", help="move the read ones to the Trash (asks first)")
    sib = sub.add_parser("insights-backfill", help="past filings get what new ones now get: one event per filing, "
                                                  "order values from the annexure / XBRL, one-line briefs (queued)")
    sib.add_argument("--since", default="2026-10-01")
    sib.add_argument("--no-xbrl", action="store_true", help="don't fetch the XBRL twins of order filings")
    sxn = sub.add_parser("xbrl-notes", help="XBRL-only filings (management change, allotment, acquisition, analyst meet …) "
                                            "get one line from their fields; the XBRL joins its PDF when they name the same")
    sxn.add_argument("--since", default=None, help="from this date (default: the last 3 days)")
    sub.add_parser("repair-financials", help="once: tidy merged duplicate stocks, derive quarters filed only inside a "
                                             "half-year / year-to-date total, refresh their results events")
    sr = sub.add_parser("reread", help="read documents again with the current pipeline (OCR, tables as rows, number check)")
    sr.add_argument("ids", type=int, nargs="+", help="document ids")
    se = sub.add_parser("eval-nightly", help="comparison week: local reads (17:00-21:00), grading, tonight's eval file")
    se.add_argument("--force", action="store_true", help="read even outside the evening window")
    sf = sub.add_parser("eval-final", help="comparison week: the overall table and the decision (once)")
    sf.add_argument("--force", action="store_true", help="decide now, with however many evenings are graded")
    bt = sub.add_parser("backtest", help="prompt / config back-test: re-read the eval filings and re-grade blind")
    bt.add_argument("phase", nargs="?", choices=["reads", "grade", "report", "all"], default="all")
    bt.add_argument("--models", default="qwen3.8:27b", help="comma-separated local models")
    bt.add_argument("--arms", default="s1,s1r,think,q8", help="configuration arms to run (see backtest.ARMS)")
    bt.add_argument("--limit", type=int, default=None, help="only the first N filings")
    bt.add_argument("--subset", choices=["errors", "all"], default=None,
                   help="errors = the filings the base config got wrong, plus --controls clean ones")
    bt.add_argument("--controls", type=int, default=10, help="clean filings added to the errors subset")
    bt.add_argument("--no-repair", action="store_true", help="skip the verify-and-repair second pass")
    sub.add_parser("priority", help="tonight's priority list: held and watched stocks with new filings, add more → exit")
    sz = sub.add_parser("zones", help="price zones now: read prices (market hours), each stock's zone and hold / add / exit")
    sz.add_argument("--sid", nargs="*", help="only these stocks")
    sz.add_argument("--no-ai", action="store_true", help="the back-test's rule only, no gpt-4.1 verdicts")
    szr = sub.add_parser("zones-replay", help="what the zones would have said on a past day: at its low and at the closing call")
    szr.add_argument("sid")
    szr.add_argument("day", help="YYYY-MM-DD")
    szr.add_argument("--ai", action="store_true", help="also ask gpt-4.1 (counts against the LLM budget)")
    szr.add_argument("--held", choices=["yes", "no"], help="replay as held / not held (default: as the stock is today)")
    szb = sub.add_parser("zones-backtest", help="back-test behind the zone verdicts → data/tracker/evals/zones-backtest-<date>.md")
    szb.add_argument("--force", action="store_true", help="rebuild the price panel")
    ssec = sub.add_parser("sectors", help="fetch NSE's daily all-indices files for the Sectors page (back-fill)")
    ssec.add_argument("--days", type=int, default=400, help="calendar days back")
    ssec.add_argument("--tag", action="store_true", help="also tag held companies not tagged to a sector yet (gpt-4.1 "
                      "for the ones in no sector list)")
    ssec.add_argument("--set", nargs=2, metavar=("SYMBOL", "LABEL"), help="tag one held company by hand, then stop")
    svn = sub.add_parser("video-notes", help="YouTube link → draft notes for review (ask | add | list | show | approve | reject)")
    vsub = svn.add_subparsers(dest="vcmd", required=True)
    va = vsub.add_parser("ask", help="pop-up asking for link(s) (the 21:00 / 09:00 job)")
    va.add_argument("--slot", choices=["evening", "morning"], default="evening")
    va.add_argument("--force", action="store_true", help="ask even if already answered / weekend")
    vd = vsub.add_parser("add", help="process link(s) into drafts in notes/_inbox/")
    vd.add_argument("urls", nargs="+")
    vd.add_argument("--force", action="store_true", help="even if the video is already known")
    vsub.add_parser("list")
    vs = vsub.add_parser("show"); vs.add_argument("id")
    vp = vsub.add_parser("approve"); vp.add_argument("id", nargs="?"); vp.add_argument("--all", action="store_true")
    vr = vsub.add_parser("reject"); vr.add_argument("id")
    args = p.parse_args(argv)

    if args.cmd == "video-notes":
        from . import videonotes as vn
        return {"ask": lambda: vn.ask(args.slot, args.force), "add": lambda: vn.add(" ".join(args.urls), args.force),
                "list": vn.list_, "show": lambda: vn.show(args.id),
                "approve": lambda: vn.approve(args.id, args.all), "reject": lambda: vn.reject(args.id)}[args.vcmd]()

    if args.cmd == "sectors":
        from . import sectors
        from .db import connect
        if args.set:
            print(sectors.set_tag(connect(), *args.set))
            return 0
        print(sectors.sync(args.days))
        if args.tag:
            print(sectors.ensure_tags(connect()))
        return 0

    if args.cmd == "zones":
        import json as _json
        with jobs.tick_lock("zones") as got:            # never beside a tick: one reading, one set of AI calls
            if not got:
                print("a tick is running — try again in a minute")
                return 1
            res = jobs.zones_job(force=True, ai=False if args.no_ai else None, only=args.sid or None)
        print(_json.dumps(res, ensure_ascii=False, indent=1, default=str))
        return 0 if res is not False else 1
    if args.cmd == "zones-replay":
        import json as _json
        from . import config, zones
        from .db import connect
        held = None if args.held is None else args.held == "yes"
        print(_json.dumps(zones.replay(connect(), config.load_settings(), args.sid, args.day, ai=args.ai, held=held),
                          ensure_ascii=False, indent=1, default=str))
        return 0
    if args.cmd == "portfolio-history":
        import json as _json
        from . import breadth, portfolio_history, technicals
        from .db import connect, kv_get
        conn = connect()
        print(_json.dumps(portfolio_history.refresh(conn, force=args.rebuild), ensure_ascii=False, indent=1, default=str))
        print(_json.dumps(kv_get(conn, "pf_history"), ensure_ascii=False, indent=1, default=str))
        latest = technicals.latest_trading_day(conn)
        breadth.refresh(conn, latest.isoformat() if latest else None)
        return 0
    if args.cmd == "ff-master":
        from pathlib import Path as _Path
        from . import ff_master
        from .db import session
        with session() as conn:
            if args.fetch or args.file:
                print(ff_master.run(conn, ff_master.load_files(_Path(args.file)) if args.file else None))
            rows = [r for r in ff_master.summary(conn) if r["sid"]]
        for r in sorted(rows, key=lambda r: (r["quality"] or "z", -(r["base_cagr"] or -999))):
            v = "" if r["vscore"] is None else f"V{r['vscore']} {r['base_cagr']:+.1f}%"
            print(f"{r['sid']:<12} {(r['quality'] or '-'):<9} {(r['last_quarter'] or ''):<7} "
                  f"{(r['last_verdict'] or ''):<7} {v:<14} {r['status'] or ''}")
        print(f"{len(rows)} followed stocks in FF's Master Tracker")
        return 0
    if args.cmd == "ff-concall":
        import json as _json
        from pathlib import Path as _Path
        from . import ff_concall
        from .db import session
        with session() as conn:
            if args.fetch or args.file:
                res = ff_concall.run(conn, ff_concall.load_files(_Path(args.file)) if args.file else None)
                print(_json.dumps(res, indent=1, default=str))
            elif args.validate:
                res = ff_concall.run_validation(conn)
                if res.get("ok"):
                    print("report:", ff_concall.save(conn, res))
                    print(_json.dumps(ff_concall._summary(res), indent=1, default=str))
                else:
                    print(res)
            if args.adopt:
                print(_json.dumps(ff_concall.adopt(), indent=1))
            for _ in range(args.reread or 0):
                r = ff_concall.reread_one(conn)
                print(r)
                if not r or r.get("deferred"):
                    break
            if not (args.fetch or args.file or args.validate or args.adopt or args.reread):
                print(_json.dumps({"fetch": ff_concall.kv_get(conn, ff_concall.FETCH_KV),
                                   "last_report": (ff_concall.kv_get(conn, ff_concall.HISTORY_KV) or [None])[-1],
                                   "rereads": ff_concall.reread_status(conn)}, indent=1, default=str))
        return 0
    if args.cmd == "ff-orders":
        import json as _json
        from pathlib import Path as _Path
        from . import discovery, ff_orders, ff_orders_validate
        from .config import load_settings as _ls
        from .db import kv_get as _kv, session
        with session() as conn:
            if args.fetch or args.file:
                res = ff_orders.run(conn, ff_orders.load_dir(_Path(args.file)) if args.file else None)
                res["unresolved"] = res.get("unresolved", [])[:20]
                print(_json.dumps(res, indent=1, default=str))
            elif args.validate:
                res = ff_orders_validate.run(conn)
                print("report:", res.get("path"))
                print(_json.dumps(ff_orders_validate._summary(res), indent=1, default=str))
            if args.reread:
                print(ff_orders.reread(conn, _ls(), limit=args.reread, kinds=ff_orders.BOOK_KINDS if args.books else None))
            if args.feed:
                from .config import USER_AGENT as _UA
                from .util import Http as _Http
                print(discovery.orders_from_feed(conn, _ls(), http=_Http(_UA, min_interval=1.0), since_days=30))
            if not (args.fetch or args.file or args.validate or args.reread or args.feed):
                print(_json.dumps({"fetch": _kv(conn, "ff_orders_fetch"),
                                   "last_report": (_kv(conn, "ff_orders_validation_history") or [None])[-1]},
                                  indent=1, default=str))
        return 0
    if args.cmd == "ff-mood":
        import json as _json
        from pathlib import Path as _Path
        from . import ff_mood, ff_mood_validate
        from .db import kv_get as _kv, session
        with session() as conn:
            if args.fetch or args.file:
                res = ff_mood.run(conn, ff_mood.load_dir(_Path(args.file)) if args.file else None)
                print(_json.dumps(res, indent=1, default=str))
            if args.adopt:
                print(_json.dumps(ff_mood.adopt(), indent=1, default=str))
            if args.rebuild or args.adopt:
                from .config import USER_AGENT as _UA
                from .util import Http as _Http
                M = ff_mood.mats()
                ff_mood.mcap_sync(_Http(_UA, min_interval=1.0), list(M["C"].index), log=print)
                print(ff_mood.rebuild(conn, ff_mood.mats()))
            if args.validate:
                res = ff_mood_validate.run(conn)
                print("report:", res.get("report") or res.get("error"))
                print(_json.dumps(ff_mood_validate.summary(res) if res.get("date") else res, indent=1, default=str))
            if not (args.fetch or args.file or args.rebuild or args.validate or args.adopt):
                print(_json.dumps({"fetch": _kv(conn, "ff_mood_fetch"), "strip": ff_mood.strip(conn),
                                   "last_report": (_kv(conn, "ff_mood_validation_history") or [None])[-1]},
                                  indent=1, default=str))
        return 0
    if args.cmd == "quality":
        import json as _json
        from . import quality, quality_validate
        from .db import session
        with session() as conn:
            if args.validate:
                res = quality_validate.run(conn)
                path = quality_validate.save(res)
                print(_json.dumps({k: res[k] for k in ("stocks", "train", "test", "with_numbers", "train_acc", "test_acc",
                                                       "baseline_test_acc", "rule", "chosen")}, indent=1, default=str))
                print(_json.dumps(res["part1"], indent=1, default=str))
                print("report:", path, "| proposal:", quality_validate.PROPOSED, "(adopt with --adopt)")
            if args.weekly:
                print(_json.dumps(quality_validate.weekly(conn), indent=1, default=str))
            if args.adopt:
                print(_json.dumps(quality_validate.adopt(conn), indent=1, default=str))
            for sid in args.grade or []:
                print(_json.dumps(quality.grade_stock(conn, sid), ensure_ascii=False, default=str))
            if args.refresh:
                print(quality.refresh(conn, args.refresh))
        return 0
    if args.cmd == "breakouts":
        from . import breakouts
        return breakouts._main(["--backtest"] if args.backtest else [])
    if args.cmd == "breadth":
        import json as _json
        from . import breadth
        from .db import connect
        conn = connect()
        C = breadth.closes(conn)
        F = breadth.frame(C)
        c = breadth.card(conn, C)
        print(f"{c['as_of']} · {c['stocks']} holdings · {c['label']} since {c['since']} ({c['sessions']} sessions) · "
              f"{c['rows'][-1]['g']} green / {c['rows'][-1]['r']} red · {c['rows'][-1]['a50']:.0%} above DMA50")
        print(_json.dumps({"today's holdings, equal weight": c["backtest"], "your real portfolio": c["backtest_p"]},
                          ensure_ascii=False, indent=1))
        if args.grid:
            for r in breadth.grid(F):
                print(r)
        return 0
    if args.cmd == "zones-backtest":
        import json as _json
        from . import zones_backtest
        from .db import connect
        print(_json.dumps(zones_backtest.run(connect(), force=args.force), ensure_ascii=False, indent=1))
        return 0

    if args.cmd == "priority":
        import json as _json
        from . import config, priority
        print(_json.dumps(priority.run(config.load_settings()), ensure_ascii=False, indent=1))
        return 0
    if args.cmd in ("eval-nightly", "eval-final"):
        import json as _json
        from . import config, llm_eval
        settings = config.load_settings()
        fn = llm_eval.nightly if args.cmd == "eval-nightly" else llm_eval.final
        print(_json.dumps(fn(settings, force=args.force), ensure_ascii=False, indent=1, default=str))
        return 0
    if args.cmd == "backtest":
        import json as _json
        from . import backtest
        models = [m.strip() for m in args.models.split(",") if m.strip()]
        arms = [a.strip() for a in args.arms.split(",") if a.strip()]
        if args.phase in ("reads", "all"):
            print(_json.dumps(backtest.reads(models, arms=arms, limit=args.limit, subset=args.subset,
                                             controls=args.controls), ensure_ascii=False, indent=1, default=str))
        if args.phase in ("grade", "all"):
            print(_json.dumps(backtest.grade(models, arms=arms, config=True), ensure_ascii=False, indent=1, default=str))
        if args.phase in ("report", "all"):
            print(backtest.report(models, config=True))
        return 0
    if args.cmd == "insights-backfill":
        import json as _json
        from . import config, db, insights_backfill
        from .config import USER_AGENT
        from .util import Http
        settings = config.load_settings()
        with db.session() as conn:
            res = insights_backfill.run(conn, settings, args.since,
                                        http=None if args.no_xbrl else Http(USER_AGENT, min_interval=1.0))
        print(_json.dumps(res, ensure_ascii=False, indent=1, default=str))
        return 0
    if args.cmd == "xbrl-notes":
        import json as _json
        from datetime import date as _date
        from . import config, db, xbrl_notes
        from .config import USER_AGENT
        from .util import Http, now_ist as _now
        settings = config.load_settings()
        days = (_now().date() - _date.fromisoformat(args.since)).days + 1 if args.since else 3
        with db.session() as conn:
            res = xbrl_notes.run(conn, Http(USER_AGENT, min_interval=1.0), settings, limit=5000, since_days=days)
        print(_json.dumps(res, ensure_ascii=False, indent=1, default=str))
        return 0
    if args.cmd == "repair-financials":
        import json as _json
        from . import db, financials, identity, results
        from .util import now_ist
        out: dict = {"tidied": {}, "derived": {}}
        with db.session() as conn:
            identity.ensure(conn)
            for a in conn.execute("SELECT alias, sid FROM stock_aliases WHERE kind='sid'").fetchall():
                out["tidied"][f"{a['alias']}→{a['sid']}"] = identity.tidy(conn, a["alias"], a["sid"])
            recent = (now_ist().date().toordinal() - 120)
            # derived rows are rebuilt from scratch with the current rule (an earlier one took a 6-month row at 31 Mar
            # for a year-to-date total)
            out["derived_dropped"] = conn.execute("DELETE FROM financials_q WHERE url LIKE ?",
                                                  (f"%{financials.DERIVED}",)).rowcount
            for (sid,) in conn.execute("SELECT sid FROM stocks").fetchall():
                d = financials.derive_periods(conn, sid)
                if d:
                    out["derived"][sid] = [f"{x['period_end']}/{x['months']}/{x['basis']}" for x in d]
                    for x in d:
                        if x["months"] == 3 and financials.date.fromisoformat(x["period_end"]).toordinal() >= recent:
                            r = conn.execute("SELECT url, filed_at FROM financials_q WHERE sid=? AND period_end=? AND months=3 "
                                             "AND basis=?", (sid, x["period_end"], x["basis"])).fetchone()
                            results.from_xbrl(conn, sid, x["period_end"], x["basis"], r["url"], r["filed_at"])
            conn.commit()
        print(_json.dumps(out, ensure_ascii=False, indent=1, default=str))
        return 0
    if args.cmd == "reread":
        import json as _json
        from . import config, db, extract
        settings = config.load_settings()
        with db.session() as conn:
            for i in args.ids:
                print(i, _json.dumps(extract.reread(conn, i, settings), ensure_ascii=False, indent=1))
        return 0
    if args.cmd == "kite-daily":
        from . import kite_daily
        import json as _json
        print(_json.dumps(kite_daily.attempt(force=args.force), indent=1))
        return 0
    if args.cmd == "valuations":
        from . import valuation
        print(valuation.run_batch(all_=args.all, sids=args.sid, workers=args.workers))
        return 0
    if args.cmd == "pe-types":
        from . import pe
        print(pe.run_batch(all_=args.all, sids=args.sid, workers=args.workers))
        return 0
    if args.cmd == "transcripts":
        from . import transcripts
        return transcripts.cli(trash=args.trash)
    if args.cmd == "serve":
        from .server import run
        run(args.port, poll=not args.no_poll)
        return 0
    fn = {
        "init": lambda: jobs.init(),
        "prices": lambda: jobs.prices_job(args.days),
        "signals": lambda: jobs.signals_job(),
        "feeds": lambda: jobs.feeds_job(),
        "deals": lambda: jobs.deals_job(),
        "shareholding": lambda: jobs.shareholding_job(),
        "notes": lambda: jobs.notes_job(),
        "alerts": lambda: jobs.alerts_job(push=not args.no_push),
        "docs": lambda: jobs.documents_job(max_seconds=args.seconds, llm=False if args.no_llm else None),
        "results": lambda: jobs.results_job(),
        "bse": lambda: jobs.bse_job(),
        "tick": lambda: jobs.tick(push=not args.no_push, source=args.source, force=args.force),
        "status": lambda: jobs.status(),
    }[args.cmd]
    ok = fn()
    return 0 if ok is not False else 1


if __name__ == "__main__":
    sys.exit(main())
