"""X allowlist queries, name matching, and the report note. No network."""

from __future__ import annotations

import json
import os
import re
import unittest
from datetime import datetime, timezone
from pathlib import Path

from nba_daily_brief.report import render_report
from nba_daily_brief.x_source import (
    EMPTY_NOTE,
    MAX_QUERIES,
    NO_HANDLES_NOTE,
    NO_TOKEN_NOTE,
    QUERY_LIMIT,
    build_search_plan,
    fetch_posts,
    format_query,
    keep_post,
    load_directory,
    match_coach,
    match_player,
    mentions_slate,
    normalize_name,
    section_note,
)

REPO = Path(__file__).resolve().parents[1]
QUERY_RE = re.compile(
    r"^\(from:[A-Za-z0-9_]+(?: OR from:[A-Za-z0-9_]+)*\) lang:en -is:retweet -is:reply$"
)
START = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
END = datetime(2026, 11, 30, 12, 0, tzinfo=timezone.utc)


def _player(name, *, starter=False, pts=0, minutes=10):
    return {"name": name, "starter": starter, "pts": pts, "minutes": minutes}


def _side(abbr, *players, nickname=""):
    return {"abbr": abbr, "nickname": nickname, "players": list(players)}


def _game(game_id, away, home):
    return {"id": game_id, "away": away, "home": home, "tip": "2026-11-29T23:00:00Z"}


class HandleMatchingTests(unittest.TestCase):
    def setUp(self):
        self.directory = {
            "players": [
                {"name": "Karl-Anthony Towns", "team": "NY", "handle": "KarlTowns"},
                {"name": "De'Aaron Fox", "team": "SA", "handle": "swipathefox"},
                {"name": "P.J. Washington", "team": "DAL", "handle": "PJWashington"},
                {"name": "Chris Paul", "team": "GS", "handle": "CP3"},
                {"name": "Chris Paul", "team": "PHX", "handle": "OtherPaul"},
            ],
            "coaches": [
                {"name": "JJ Redick", "team": "LAL", "handle": "jj_redick"},
                {"name": "Will Hardy", "team": "UTAH", "handle": "WillHardy"},
            ],
            "espn": [],
        }

    def test_normalized_names_match_box_score_spellings(self):
        self.assertEqual(normalize_name("Karl Anthony Towns"), normalize_name("Karl-Anthony Towns"))
        self.assertEqual(normalize_name("DeAaron Fox"), normalize_name("De'Aaron Fox"))
        self.assertEqual(normalize_name("PJ Washington"), normalize_name("P.J. Washington"))
        self.assertEqual(match_player("Karl Anthony Towns", "NY", self.directory)["handle"], "KarlTowns")
        self.assertEqual(match_player("DeAaron Fox", "SA", self.directory)["handle"], "swipathefox")
        self.assertEqual(match_player("PJ Washington", "DAL", self.directory)["handle"], "PJWashington")

    def test_unknown_and_ambiguous_names_are_skipped(self):
        self.assertIsNone(match_player("Scoot Henderson", "POR", self.directory))
        self.assertIsNone(match_player("Chris Paul", "BOS", self.directory))
        self.assertEqual(match_player("Chris Paul", "GSW", self.directory)["handle"], "CP3")

    def test_coach_matches_the_team_that_played(self):
        self.assertEqual(match_coach("LAL", self.directory)["handle"], "jj_redick")
        self.assertEqual(match_coach("UTA", self.directory)["handle"], "WillHardy")
        self.assertIsNone(match_coach("POR", self.directory))


class QueryConstructionTests(unittest.TestCase):
    def test_queries_are_from_handles_only_and_fit_the_length_limit(self):
        directory = {
            "players": [
                {"name": "Ja Morant", "team": "POR", "handle": "JaMorant"},
                {"name": "Giannis Antetokounmpo", "team": "MIA", "handle": "Giannis_An34"},
            ],
            "coaches": [{"name": "JJ Redick", "team": "LAL", "handle": "jj_redick"}],
            "espn": [{"name": "Shams Charania", "handle": "ShamsCharania", "general": True}],
        }
        earlier = []
        for index, abbr in enumerate(("MIA", "CLE", "LAL", "MEM", "BOS", "SA", "PHX", "UTAH")):
            earlier.append(
                _game(
                    str(index),
                    _side(abbr, _player("Giannis Antetokounmpo", starter=True, pts=30), nickname="Heat"),
                    _side("DET", nickname="Pistons"),
                )
            )
        featured = _game(
            "featured",
            _side("NO", _player("Derik Queen", starter=False, pts=22), nickname="Pelicans"),
            _side("POR", _player("Ja Morant", starter=True, pts=24), nickname="Trail Blazers"),
        )
        plan = build_search_plan(earlier + [featured], "featured", directory)
        blob = " ".join(plan["queries"])
        self.assertIn("from:JaMorant", blob)
        self.assertIn("from:jj_redick", blob)
        self.assertIn("from:ShamsCharania", blob)
        self.assertNotIn("Heat", blob)
        self.assertNotIn("Spurs", blob)
        self.assertNotIn("Jazz", blob)
        for query in plan["queries"]:
            self.assertLessEqual(len(query), QUERY_LIMIT)
            self.assertRegex(query, QUERY_RE)

    def test_a_long_allowlist_splits_without_dropping_the_featured_game(self):
        def handle(number):
            return f"u{number:014d}"

        players = [
            {"name": f"Player {number}", "team": "POR" if number < 30 else "MIA", "handle": handle(number)}
            for number in range(230)
        ]
        directory = {"players": players, "coaches": [], "espn": []}
        featured_names = [f"Player {number}" for number in range(30)]
        other_names = [f"Player {number}" for number in range(30, 230)]
        featured = _game(
            "featured",
            _side("NO"),
            _side("POR", *[_player(name, starter=True, pts=10) for name in featured_names]),
        )
        other = _game(
            "other",
            _side("MIA", *[_player(name, starter=True, pts=10) for name in other_names], nickname="Heat"),
            _side("CLE"),
        )
        plan = build_search_plan([other, featured], "featured", directory)
        blob = " ".join(plan["queries"])
        self.assertGreater(len(plan["queries"]), 1)
        self.assertLessEqual(len(plan["queries"]), MAX_QUERIES + 2)
        for query in plan["queries"]:
            self.assertLessEqual(len(query), QUERY_LIMIT)
        for number in range(30):
            self.assertIn(f"from:{handle(number)}", blob)
        self.assertTrue(plan["truncated"])
        self.assertNotIn(f"from:{handle(229)}", blob)
        self.assertNotIn("Heat", blob)

    def test_real_directory_keeps_the_blazers_and_skips_unverified_names(self):
        brief = json.loads((REPO / "reports/2026-11-29/data/brief.json").read_text(encoding="utf-8"))
        plan = build_search_plan(brief["games"], brief["featured_id"])
        blob = " ".join(plan["queries"])
        self.assertIn("from:JaMorant", blob)
        self.assertIn("from:Jrue_Holiday11", blob)
        self.assertNotIn("from:wemby", blob.lower())
        self.assertNotIn("from:thereal013", blob.lower())
        self.assertNotIn("from:stevekerr", blob.lower())
        self.assertNotRegex(blob, r"(^|\s)(Heat|Spurs|Jazz|Suns|Magic|Nets|Kings)(\s|$)")
        for query in plan["queries"]:
            self.assertLessEqual(len(query), QUERY_LIMIT)
            self.assertRegex(query, QUERY_RE)
        self.assertLessEqual(len(format_query(["JaMorant"])), QUERY_LIMIT)


class FilterTests(unittest.TestCase):
    def test_espn_posts_need_a_full_name_and_strangers_are_dropped(self):
        phrases = ["Miami Heat", "Portland Trail Blazers", "Ja Morant"]
        self.assertFalse(mentions_slate("the Heat won again", phrases))
        self.assertFalse(mentions_slate("Spurs are rolling", phrases))
        self.assertTrue(mentions_slate("Miami Heat beat Cleveland", phrases))
        self.assertTrue(mentions_slate("Ja Morant is back", phrases))
        player = {"kind": "player", "handle": "JaMorant"}
        espn = {"kind": "espn", "general": True, "handle": "ShamsCharania"}
        self.assertTrue(keep_post({"text": "we got the win"}, player, phrases))
        self.assertFalse(keep_post({"text": "the Heat won"}, espn, phrases))
        self.assertTrue(keep_post({"text": "Portland Trail Blazers completed the comeback"}, espn, phrases))
        self.assertFalse(keep_post({"text": "Ja Morant is back", "username": "fan"}, None, phrases))


class FetchTests(unittest.TestCase):
    def setUp(self):
        self.directory = {
            "players": [{"name": "Ja Morant", "team": "POR", "handle": "JaMorant"}],
            "coaches": [],
            "espn": [{"name": "Shams Charania", "handle": "ShamsCharania", "general": True}],
        }
        self.games = [
            _game(
                "featured",
                _side("NO", nickname="Pelicans"),
                _side("POR", _player("Ja Morant", starter=True, pts=24), nickname="Trail Blazers"),
            )
        ]

    def test_merges_queries_and_drops_replies_dupes_and_off_slate_espn(self):
        calls = []

        def searcher(query):
            calls.append(query)
            return {
                "ok": True,
                "posts": [
                    {
                        "id": "1",
                        "name": "Ja Morant",
                        "username": "JaMorant",
                        "created_at": "2026-11-30T02:00:00Z",
                        "text": "we got the win",
                    },
                    {
                        "id": "1",
                        "name": "Ja Morant",
                        "username": "JaMorant",
                        "created_at": "2026-11-30T02:00:00Z",
                        "text": "we got the win",
                    },
                    {
                        "id": "2",
                        "name": "Ja Morant",
                        "username": "JaMorant",
                        "created_at": "2026-11-30T03:00:00Z",
                        "text": "reply",
                        "referenced_tweets": [{"type": "replied_to", "id": "9"}],
                    },
                    {
                        "id": "3",
                        "name": "Shams Charania",
                        "username": "ShamsCharania",
                        "created_at": "2026-11-30T04:00:00Z",
                        "text": "Heat is the word of the day",
                    },
                    {
                        "id": "4",
                        "name": "Shams Charania",
                        "username": "ShamsCharania",
                        "created_at": "2026-11-30T01:00:00Z",
                        "text": "Ja Morant returned for the Portland Trail Blazers",
                    },
                    {
                        "id": "5",
                        "name": "Fan",
                        "username": "bettercallfoul",
                        "created_at": "2026-11-30T04:30:00Z",
                        "text": "Ja Morant and the Spurs",
                    },
                ],
            }

        payload = fetch_posts(
            self.games,
            START,
            END,
            "featured",
            searcher=searcher,
            directory=self.directory,
            pause=0,
        )
        self.assertEqual(payload["status"], "ok")
        self.assertNotIn("没有结果", payload["note"])
        urls = [post["url"] for post in payload["posts"]]
        self.assertEqual(urls, ["https://x.com/JaMorant/status/1", "https://x.com/ShamsCharania/status/4"])
        self.assertTrue(calls)
        self.assertTrue(all("from:" in query for query in calls))

    def test_missing_token_api_error_and_empty_allowlist_are_honest(self):
        saved = {name: os.environ.pop(name, None) for name in ("X_BEARER_TOKEN", "TWITTER_BEARER_TOKEN")}
        try:
            skipped = fetch_posts(self.games, START, END, "featured", directory=self.directory)
        finally:
            for name, value in saved.items():
                if value is not None:
                    os.environ[name] = value
        self.assertEqual(skipped["status"], "skipped")
        self.assertIn("X_BEARER_TOKEN", skipped["note"])
        self.assertEqual(skipped["posts"], [])

        failed = fetch_posts(
            self.games,
            START,
            END,
            "featured",
            searcher=lambda query: {"ok": False, "stop": True, "note": "已配置 token，但 X 官方接口返回 HTTP 429（触发速率限制）。"},
            directory=self.directory,
            pause=0,
        )
        self.assertEqual(failed["status"], "error")
        self.assertIn("429", failed["note"])
        self.assertEqual(failed["posts"], [])

        empty = fetch_posts(
            self.games,
            START,
            END,
            "featured",
            searcher=lambda query: {"ok": True, "posts": []},
            directory=self.directory,
            pause=0,
        )
        self.assertEqual(empty["status"], "empty")
        self.assertEqual(empty["note"], EMPTY_NOTE)
        self.assertNotIn("没有结果", empty["note"])

        none = fetch_posts([], START, END, searcher=lambda query: {"ok": True, "posts": []}, directory={"players": [], "coaches": [], "espn": []}, pause=0)
        self.assertEqual(none["note"], NO_HANDLES_NOTE)
        self.assertEqual(none["posts"], [])


class ReportNoteTests(unittest.TestCase):
    def test_a_successful_fetch_does_not_say_the_section_is_empty(self):
        posts = [
            {
                "name": "Ja Morant",
                "username": "JaMorant",
                "text": "we got the win",
                "url": "https://x.com/JaMorant/status/1",
            }
        ]
        for payload in (
            {"status": "ok", "posts": posts},
            {"status": "ok", "note": "", "posts": posts},
            {"status": "ok", "note": "X 一节没有结果。", "posts": posts},
        ):
            text = section_note(payload)
            self.assertNotIn("没有结果", text)
            self.assertIn("短摘录", text)
        rendered = _render({"status": "ok", "posts": posts})
        self.assertNotIn("X 一节没有结果。", rendered)
        self.assertIn("https://x.com/JaMorant/status/1", rendered)
        self.assertIn("短摘录", rendered)

    def test_missing_token_and_empty_notes_pass_through(self):
        self.assertEqual(section_note({"status": "skipped", "note": NO_TOKEN_NOTE}), NO_TOKEN_NOTE)
        self.assertEqual(section_note({"status": "empty", "note": EMPTY_NOTE, "posts": []}), EMPTY_NOTE)
        rendered = _render({"status": "skipped", "note": NO_TOKEN_NOTE, "posts": []})
        self.assertIn("没有 X_BEARER_TOKEN", rendered)
        self.assertNotIn("https://x.com/", rendered)


class DirectoryTests(unittest.TestCase):
    def test_committed_handles_cite_a_public_source(self):
        payload = json.loads((REPO / "nba_daily_brief/data/x_handles.json").read_text(encoding="utf-8"))
        directory = load_directory()
        seen = set()
        for kind in ("players", "coaches", "espn"):
            self.assertTrue(directory[kind])
            for row in directory[kind]:
                self.assertRegex(row["handle"], r"^[A-Za-z0-9_]{1,15}$")
                self.assertTrue(row["source"].startswith("https://"))
                self.assertTrue("wikidata.org" in row["source"] or "nba.com" in row["source"])
                self.assertNotIn(row["handle"].lower(), seen)
                seen.add(row["handle"].lower())
        names = {row["name"] for row in directory["players"]}
        self.assertNotIn("Victor Wembanyama", names)
        self.assertIn("Ja Morant", names)
        self.assertTrue(all(row.get("general") for row in directory["espn"]))
        self.assertIn("不猜测", payload["note"])


def _render(x_payload):
    return render_report(
        {
            "slate": "2026-11-29",
            "generated_at": "2026-12-01T02:00:00+00:00",
            "selection": "requested",
            "games": [],
            "next_games": [],
            "failures": [],
            "sources": [],
            "x": x_payload,
            "por": {"include": False},
            "methods_href": "../../docs/methods.md",
        }
    )


if __name__ == "__main__":
    unittest.main()
