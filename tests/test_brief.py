"""Unit tests that do not need the network and do not publish fake games."""

from __future__ import annotations

import tempfile
import unittest
from datetime import date
from pathlib import Path

from nba_daily_brief.analyze import FIGURE_PRIORITY, MAX_FIGURES, build_judgment, choose_figures
from nba_daily_brief.cover import build_cover
from nba_daily_brief.espn import parse_clock_seconds
from nba_daily_brief.metrics import (
    count_lead_changes,
    effective_fg,
    shot_zone,
    true_shooting,
    turnover_rate,
    usage_rate,
)
from nba_daily_brief.pipeline import prepare_output_dir, slate_is_complete
from nba_daily_brief.quotes import extract_quotes, is_rumor_headline
from nba_daily_brief.report import render_report

REPO = Path(__file__).resolve().parents[1]


def _team(abbr, zh, score, *, winner=False, ts=0.55, efg=0.52, tov=0.12, orb=0.25, ftr=0.2, lines=None):
    return {
        "abbr": abbr,
        "zh": zh,
        "label": f"{zh}（{abbr}）",
        "score": score,
        "winner": winner,
        "record": "1-0",
        "lines": lines or [25, 25, 25, 25],
        "players": [],
        "box": {
            "ts": ts,
            "efg": efg,
            "tov_pct": tov,
            "orb_pct": orb,
            "ftr": ftr,
            "ortg": 112,
            "drtg": 108,
            "fga": 80,
            "fta": 20,
            "tpa": 30,
            "tpm": 12,
            "tpa_rate": 0.3,
            "three_pct": 0.4,
        },
    }


def _game(game_id, home, away, *, changes=2, final=True):
    return {
        "id": game_id,
        "final": final,
        "closed": True,
        "blazers": home["abbr"] == "POR" or away["abbr"] == "POR",
        "home": home,
        "away": away,
        "lead_changes_espn": changes,
        "lead_changes_recount": changes,
        "flow": [{"elapsed_min": 1, "margin": 2}] * 25,
        "shots": [],
        "shot_reject": 0,
        "zones": {},
        "assists": [],
        "tip": "2026-11-29T23:00:00Z",
        "short_name": f"{away['abbr']} @ {home['abbr']}",
    }


class MetricTests(unittest.TestCase):
    def test_true_shooting(self):
        self.assertAlmostEqual(true_shooting(30, 20, 10), 30 / (2 * (20 + 0.44 * 10)))

    def test_usage(self):
        value = usage_rate(10, 5, 2, 36, 240, 80, 20, 12)
        load = 10 + 0.44 * 5 + 2
        team = 80 + 0.44 * 20 + 12
        self.assertAlmostEqual(value, (load * (240 / 5)) / (36 * team))

    def test_zones_follow_the_espn_rim(self):
        self.assertEqual(shot_zone(25, 1, 2), "限制区")
        self.assertEqual(shot_zone(10, 5, 2), "中距离")
        self.assertEqual(shot_zone(3, 2, 3), "底角三分")
        self.assertEqual(shot_zone(25, 24, 3), "弧顶三分")
        self.assertIsNone(shot_zone(-214748340, -214748365, 2))

    def test_clock_under_one_minute(self):
        self.assertAlmostEqual(parse_clock_seconds("54.7"), 54.7)
        self.assertAlmostEqual(parse_clock_seconds("2.9"), 2.9)
        self.assertAlmostEqual(parse_clock_seconds("12:00"), 720)
        self.assertIsNone(parse_clock_seconds("not-a-clock"))

    def test_lead_changes_ignore_ties(self):
        self.assertEqual(count_lead_changes([1, 0, 1, -1, -2, 1]), 2)

    def test_other_rates(self):
        self.assertAlmostEqual(effective_fg(8, 4, 16), (8 + 2) / 16)
        self.assertAlmostEqual(turnover_rate(10, 80, 20), 10 / (80 + 0.44 * 20 + 10))


class EditorialTests(unittest.TestCase):
    def test_close_game_is_the_judgment(self):
        home = _team("POR", "开拓者", 112, winner=True, ts=0.56, efg=0.53)
        away = _team("NO", "鹈鹕", 109, ts=0.55, efg=0.52)
        game = _game("1", home, away, changes=14)
        judgment = build_judgment([game], game)
        self.assertEqual(judgment["kind"], "volatile_close")
        self.assertIn("14", judgment["headline"])
        self.assertIn("观察", judgment["observation"])
        self.assertIn("解释", judgment["interpretation"])

    def test_cover_follows_the_comeback_and_has_no_portrait(self):
        home = _team("POR", "开拓者", 112, winner=True, ts=0.555, efg=0.488)
        away = _team("NO", "鹈鹕", 109, ts=0.50, efg=0.407)
        game = _game("1", home, away, changes=8)
        game["flow"] = [
            {"elapsed_min": 0, "margin": 0},
            {"elapsed_min": 30, "margin": -15},
            {"elapsed_min": 48, "margin": 3},
        ]
        judgment = build_judgment([game], game)
        cover = build_cover(
            {
                "slate": "2026-11-29",
                "games": [game],
                "judgment": judgment,
                "featured_id": "1",
            }
        )
        self.assertEqual(judgment["kind"], "comeback")
        self.assertEqual(cover["mode"], "game")
        self.assertEqual(cover["hero"], "15")
        self.assertIn("开拓者", cover["home_zh"])
        self.assertNotEqual(cover["away_ink"], cover["home_ink"])
        self.assertNotIn("slate_games", cover)
        blob = " ".join(str(value) for value in cover.values()).lower()
        self.assertNotIn("openai", blob)
        self.assertNotIn("dall", blob)

    def test_empty_report_states_the_gap(self):
        text = render_report(
            {
                "slate": "2026-11-26",
                "generated_at": "2026-12-01T02:00:00+00:00",
                "selection": "requested",
                "games": [],
                "next_games": [{"tip": "2026-11-27T00:00:00Z", "short_name": "BOS @ DET"}],
                "failures": [],
                "sources": [],
                "x": {"note": "未配置 X_BEARER_TOKEN（或等价的 TWITTER_BEARER_TOKEN）。相关帖文一节省略，不抓取网页。"},
                "por": {"include": False},
                "methods_href": "../../docs/methods.md",
            }
        )
        self.assertIn("没有已结束的 NBA 比赛", text)
        self.assertIn("未配置 X_BEARER_TOKEN", text)
        self.assertNotIn("112–109", text)

    def test_figure_menu_skips_missing_shots_and_caps(self):
        home = _team("POR", "开拓者", 112, winner=True)
        away = _team("NO", "鹈鹕", 109)
        game = _game("1", home, away, changes=10)
        selected = choose_figures([game], game, game, {})
        self.assertNotIn("shot_hotspot", selected)
        self.assertLessEqual(len(selected), MAX_FIGURES)
        self.assertIn("point_diff", selected)

    def test_quotes_require_a_real_span(self):
        text = 'Coach Kenny Atkinson said Mobley is “improving” after the game. He added “the toe is still the limit”.'
        quotes = extract_quotes(text)
        self.assertEqual(len(quotes), 1)
        self.assertEqual(quotes[0]["text"], "the toe is still the limit")
        self.assertTrue(is_rumor_headline("Sources: someone said something private"))

    def test_same_folder_is_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = prepare_output_dir(Path(tmp) / "2026-11-29")
            stale = path / "figures" / "old.png"
            stale.write_text("stale", encoding="utf-8")
            prepare_output_dir(path)
            self.assertFalse(stale.exists())
            self.assertTrue((path / "figures").is_dir())

    def test_complete_slate_rule(self):
        self.assertFalse(slate_is_complete([]))
        self.assertFalse(slate_is_complete([{"closed": False, "final": False}]))
        self.assertTrue(slate_is_complete([{"closed": True, "final": True}, {"closed": True, "final": False}]))


class RepoHygieneTests(unittest.TestCase):
    def test_r_scripts_do_not_install_packages_or_private_paths(self):
        for path in (REPO / "scripts").glob("*.R"):
            text = path.read_text(encoding="utf-8")
            self.assertNotIn("install.packages", text)
            self.assertNotIn("D:\\", text)
            self.assertNotIn("D:/", text)

    def test_readme_lists_the_figure_menu_in_order(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        cursor = 0
        for figure_id in FIGURE_PRIORITY:
            found = readme.find(figure_id, cursor)
            self.assertGreater(found, cursor, figure_id)
            cursor = found


if __name__ == "__main__":
    unittest.main()
