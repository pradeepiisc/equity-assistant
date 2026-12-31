"""Video notes: company names that came through ASR (spelling rules, the gpt-4.1 check, foreign names), re-matching
held-back lines, and the video lines in the valuation memo (its input and the rewrite trigger). No network, no model;
in-memory databases.

    python -m unittest tests.test_video_names -v
"""
from __future__ import annotations

import json
import sqlite3
import time
import unittest
from datetime import datetime, timedelta
from unittest import mock

from tracker import db, valuation, videonotes as V
from tracker.util import norm_name

REF = [("NSE", "SAMBHV", "INE0AAA01011", "SAMBHV", "EQ", "Sambhv Steel Tubes Limited"),
       ("NSE", "SAMBHAAV", "INE0BBB01011", "SAMBHAAV", "EQ", "Sambhaav Media Limited"),
       ("NSE", "BAJAJHCARE", "INE0CCC01011", "BAJAJHCARE", "EQ", "Bajaj Healthcare Limited"),
       ("BSE", "500001", "INE0CCC01011", "BAJAJHCARE", "B", "Bajaj Healthcare Ltd."),
       ("NSE", "BAJAJCON", "INE0DDD01011", "BAJAJCON", "EQ", "Bajaj Consumer Care Limited"),
       ("NSE", "KAYNES", "INE0EEE01011", "KAYNES", "EQ", "Kaynes Technology India Limited"),
       ("NSE", "KEN", "INE0FFF01011", "KEN", "SM", "Ken Enterprises Limited"),
       ("NSE", "HPAL", "INE0GGG01011", "HPAL", "EQ", "HP Adhesives Limited")]


def conn():
    c = sqlite3.connect(":memory:")
    c.row_factory = sqlite3.Row
    c.executescript(db.SCHEMA)
    c.executemany("INSERT INTO refdata(exch, code, isin, symbol, series, name, norm_name) VALUES(?,?,?,?,?,?,?)",
                  [r + (norm_name(r[5]),) for r in REF])
    V._REF = None
    return c


class Names(unittest.TestCase):
    def setUp(self):
        self.c = conn()

    def test_same_letters_two_words_is_sure(self):
        sure, ranked = V.name_candidates(self.c, "Bajaj Health Care Ltd")
        self.assertEqual(sure["code"][:5], "BAJAJ")
        self.assertEqual(len({r["isin"] for _, r in ranked if r["isin"] == "INE0CCC01011"}), 1)   # one row per issuer

    def test_close_spelling_is_a_candidate_not_sure(self):
        sure, ranked = V.name_candidates(self.c, "Sambhav Steel")
        self.assertIsNone(sure)
        self.assertEqual(ranked[0][1]["code"], "SAMBHV")

    def test_one_word_exact_is_not_sure(self):        # "HP" may be the US company: the check decides
        sure, _ = V.name_candidates(self.c, "HP Adhesives")
        self.assertIsNotNone(sure)
        self.assertIsNone(V.name_candidates(self.c, "Kens")[0])

    def _sid(self, name, answer, business="Makes electronics", others=""):
        calls = []

        def fake(conn, settings, prompt, **kw):
            calls.append(prompt)
            return answer
        with mock.patch("tracker.extract.llm_json", side_effect=fake), mock.patch.object(V, "_log"):
            res = V._sid(self.c, {"name": name, "business": business}, "t", {"llm": {}}, True, others)
        return res, calls

    def test_check_picks_candidate(self):
        res, calls = self._sid("Sambhav Steel", {"pick": 1, "sure": True, "foreign": False})
        self.assertEqual(res["sid"], "SAMBHV")
        self.assertIn("Sambhv Steel Tubes", calls[0])

    def test_check_names_a_symbol_outside_the_candidates(self):
        res, _ = self._sid("Kens", {"pick": 0, "nse_symbol": "KAYNES", "sure": True, "foreign": False})
        self.assertEqual(res["sid"], "KAYNES")

    def test_not_sure_or_foreign_stays_unresolved(self):
        self.assertIsNone(self._sid("Sambhav Steel", {"pick": 1, "sure": False})[0])
        self.assertIsNone(self._sid("HP", {"pick": 1, "sure": True, "foreign": True})[0])

    def test_listed_abroad_never_reaches_the_check(self):
        res, calls = self._sid("HP", {"pick": 1, "sure": True}, business="US-listed PC maker")
        self.assertIsNone(res)
        self.assertEqual(calls, [])
        self.assertFalse(V.FOREIGN_RE.search("Capacity expansion; US market entry"))
        self.assertTrue(V.FOREIGN_RE.search("Market cap is $400 billion"))

    def test_company_lines_unresolved_label(self):
        ex = {"companies": [{"name": "Nobody Corp", "stance": "watch", "business": "x", "facts": ["a 10%"]}]}
        with mock.patch("tracker.extract.llm_json", return_value={"pick": 0, "sure": False}), mock.patch.object(V, "_log"):
            lines, names, unresolved = V.company_lines(self.c, ex, "FF", "2026-12-21", "t", {"llm": {}})
        self.assertEqual(unresolved, ["Nobody Corp"])
        self.assertTrue(lines[0].startswith("UNRESOLVED(Nobody Corp) watch — FF (21 Dec 2026): business — x."))


class Memo(unittest.TestCase):
    def setUp(self):
        self.c = conn()
        d = datetime.now().date()
        self.c.execute("INSERT INTO notes(id, path, title, source_url, channel, d, body, mtime) VALUES(?,?,?,?,?,?,?,?)",
                       ("n1", "p", "FF · X", "https://www.youtube.com/watch?v=abc", "Financially Free", d.isoformat(), "", time.time()))
        self.c.execute("INSERT INTO notes(id, path, title, source_url, channel, d, body, mtime) VALUES(?,?,?,?,?,?,?,?)",
                       ("mine", "p", "my note", None, None, d.isoformat(), "", time.time()))
        self.c.executemany("INSERT INTO note_mentions(note_id, line_no, raw_symbol, sid, stance, text) VALUES(?,?,?,?,?,?)",
                           [("n1", 1, "SAMBHV", "SAMBHV", "watch", "$SAMBHV watch — FF: capex Rs 1,000 crore."),
                            ("n1", 2, "SAMBHV", "SAMBHV", "mention", "$SAMBHV risks: steel prices."),
                            ("mine", 1, "SAMBHV", "SAMBHV", "watch", "$SAMBHV my own line")])

    def test_video_lines(self):
        out = valuation.video_lines(self.c, "SAMBHV")
        self.assertEqual(len(out), 2)                   # the investor's own note isn't a video
        self.assertTrue(out[0].endswith("watch — FF: capex Rs 1,000 crore."))
        self.assertIn("Financially Free", out[0])

    def test_new_video_note_makes_memo_stale(self):
        self.c.execute("CREATE TABLE IF NOT EXISTS valuations (id INTEGER PRIMARY KEY AUTOINCREMENT, sid TEXT NOT NULL, "
                       "created_at TEXT, model TEXT, inputs_hash TEXT, memo TEXT)")
        old = (datetime.now().astimezone() - timedelta(days=1)).isoformat(timespec="seconds")
        new = (datetime.now().astimezone() + timedelta(minutes=5)).isoformat(timespec="seconds")
        self.c.execute("INSERT INTO valuations(sid, created_at, memo) VALUES('SAMBHV', ?, '{}')", (old,))
        self.assertEqual(valuation.stale(self.c, "SAMBHV", {"valuation": {}}), "new video note")
        self.c.execute("UPDATE valuations SET created_at=?", (new,))
        self.assertNotEqual(valuation.stale(self.c, "SAMBHV", {"valuation": {}}), "new video note")


if __name__ == "__main__":
    unittest.main()
