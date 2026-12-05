"""Catch-up window, skip-if-complete, and the two-cron schedule.

These tests do not hit the network and do not publish a fake slate into reports/.
"""

from __future__ import annotations

import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date, datetime
from io import StringIO
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from nba_daily_brief.cli import main
from nba_daily_brief.pipeline import (
    CATCHUP_DAYS,
    SHANGHAI,
    SlateResult,
    _publish_dir,
    catchup_dates,
    generate,
    report_is_complete,
    run,
    select_pending_slates,
)
from nba_daily_brief.report import render_report

REPO = Path(__file__).resolve().parents[1]
FINAL = {"closed": True, "final": True}
LIVE = {"closed": False, "final": False}


def _complete_game(event_id: str = "1") -> dict:
    return {
        "id": event_id,
        "competitions": [
            {
                "status": {"type": {"name": "STATUS_FINAL", "completed": True}},
                "competitors": [],
            }
        ],
    }


def _live_game() -> dict:
    return {
        "id": "live",
        "competitions": [
            {
                "status": {"type": {"name": "STATUS_IN_PROGRESS", "completed": False}},
                "competitors": [],
            }
        ],
    }


def _board(events: list[dict], calendar: list[date] | None = None) -> dict:
    payload: dict = {"events": events}
    if calendar is not None:
        payload["leagues"] = [{"calendar": [f"{day.isoformat()}T08:00Z" for day in calendar]}]
    return payload


def _write_report(root: Path, slate: date, *, games: list[dict] | None = None, cover: bool = True, brief_slate: str | None = None) -> Path:
    folder = root / slate.isoformat()
    (folder / "data").mkdir(parents=True, exist_ok=True)
    (folder / "figures").mkdir(exist_ok=True)
    (folder / "report.md").write_text("# 已有简报\n", encoding="utf-8")
    (folder / "issue.html").write_text("<p>已有版式</p>\n", encoding="utf-8")
    payload = {
        "slate": brief_slate if brief_slate is not None else slate.isoformat(),
        "games": games if games is not None else [dict(FINAL), dict(FINAL)],
    }
    (folder / "data" / "brief.json").write_text(json.dumps(payload), encoding="utf-8")
    if cover:
        (folder / "figures" / "cover.png").write_bytes(b"\x89PNG\r\n")
    return folder


class WindowTests(unittest.TestCase):
    def test_window_is_seven_shanghai_days_ending_today(self):
        days = catchup_dates(date(2026, 12, 4))
        self.assertEqual(CATCHUP_DAYS, 7)
        self.assertEqual(len(days), 7)
        self.assertEqual(days[0], date(2026, 11, 28))
        self.assertEqual(days[-1], date(2026, 12, 4))

    def test_gap_is_backfilled_and_complete_neighbors_are_skipped(self):
        """2026-12-03 run: 11-30 and 12-02 exist, 12-01 is final but missing."""
        today = date(2026, 12, 3)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            kept = _write_report(root, date(2026, 11, 30))
            newer = _write_report(root, date(2026, 12, 2))
            before = {
                kept: (kept / "report.md").read_text(encoding="utf-8"),
                newer: (newer / "report.md").read_text(encoding="utf-8"),
            }
            events = {
                date(2026, 11, 30): [dict(FINAL)],
                date(2026, 12, 1): [dict(FINAL), dict(FINAL)],
                date(2026, 12, 2): [dict(FINAL)],
                date(2026, 12, 3): [dict(LIVE)],
                date(2026, 11, 27): [dict(FINAL)],
            }
            pending, skipped, waiting = select_pending_slates(
                today,
                events,
                root,
                require_figures=True,
                calendar={date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)},
            )
            self.assertEqual(pending, [(date(2026, 12, 1), "backfill")])
            self.assertEqual(skipped, [date(2026, 11, 30), date(2026, 12, 2)])
            self.assertEqual(waiting, [date(2026, 12, 3)])
            self.assertEqual((kept / "report.md").read_text(encoding="utf-8"), before[kept])
            self.assertEqual((newer / "report.md").read_text(encoding="utf-8"), before[newer])

    def test_newest_missing_slate_is_latest_completed(self):
        today = date(2026, 12, 3)
        events = {
            date(2026, 12, 1): [dict(FINAL)],
            date(2026, 12, 2): [dict(FINAL)],
            date(2026, 12, 3): [dict(LIVE)],
        }
        with tempfile.TemporaryDirectory() as tmp:
            pending, skipped, waiting = select_pending_slates(
                today, events, Path(tmp), require_figures=True
            )
        self.assertEqual(
            pending,
            [(date(2026, 12, 1), "backfill"), (date(2026, 12, 2), "latest_completed")],
        )
        self.assertEqual(skipped, [])
        self.assertEqual(waiting, [date(2026, 12, 3)])

    def test_empty_scoreboard_is_an_off_day(self):
        today = date(2026, 12, 3)
        events = {date(2026, 12, 2): [], date(2026, 12, 1): [dict(FINAL)]}
        with tempfile.TemporaryDirectory() as tmp:
            pending, skipped, waiting = select_pending_slates(
                today, events, Path(tmp), require_figures=True
            )
        self.assertEqual(pending, [(date(2026, 12, 1), "latest_completed")])
        self.assertEqual(waiting, [])
        self.assertEqual(skipped, [])

    def test_outside_the_window_is_ignored(self):
        today = date(2026, 12, 10)
        events = {date(2026, 12, 1): [dict(FINAL)], date(2026, 12, 9): [dict(FINAL)]}
        with tempfile.TemporaryDirectory() as tmp:
            pending, _, _ = select_pending_slates(today, events, Path(tmp), require_figures=True)
        self.assertEqual(pending, [(date(2026, 12, 9), "latest_completed")])


class CompletenessTests(unittest.TestCase):
    def test_checked_in_reports_are_complete(self):
        root = REPO / "reports"
        for slate in (date(2026, 11, 29), date(2026, 11, 30), date(2026, 12, 2)):
            self.assertTrue(
                report_is_complete(root / slate.isoformat(), slate, require_figures=True),
                slate.isoformat(),
            )

    def test_missing_cover_text_only_and_open_games(self):
        slate = date(2026, 12, 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = _write_report(root, slate, cover=False)
            self.assertFalse(report_is_complete(folder, slate, require_figures=True))
            self.assertTrue(report_is_complete(folder, slate, require_figures=False))
            _write_report(root, slate, games=[dict(LIVE)], cover=True)
            self.assertFalse(report_is_complete(folder, slate, require_figures=False))
            _write_report(root, slate, brief_slate="2026-12-02", cover=True)
            self.assertFalse(report_is_complete(folder, slate, require_figures=False))
            (folder / "data" / "brief.json").write_text("{", encoding="utf-8")
            self.assertFalse(report_is_complete(folder, slate, require_figures=False))

    def test_generate_refuses_a_complete_folder_without_fetching(self):
        slate = date(2026, 12, 2)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = _write_report(root, slate)
            before = (folder / "report.md").read_bytes()
            with patch("nba_daily_brief.pipeline.fetch_json", side_effect=AssertionError("network")):
                outcome = run(slate, root, skip_figures=False)
            self.assertEqual([(item.status, item.detail) for item in outcome.results], [("skipped", "complete")])
            self.assertIsNone(outcome.window)
            self.assertEqual((folder / "report.md").read_bytes(), before)
            with patch("nba_daily_brief.pipeline.fetch_json", side_effect=AssertionError("network")):
                with self.assertRaises(Exception) as caught:
                    generate(slate, root, skip_figures=False)
            self.assertIn("跳过", str(caught.exception))
            self.assertEqual((folder / "report.md").read_bytes(), before)

    def test_failed_write_keeps_the_existing_folder_and_drops_staging(self):
        slate = date(2026, 12, 1)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / slate.isoformat()
            dest.mkdir()
            (dest / "keep.txt").write_text("old", encoding="utf-8")

            def blow(_slate, out_dir, **_kwargs):
                out_dir.mkdir(parents=True)
                (out_dir / "half.md").write_text("partial", encoding="utf-8")
                raise RuntimeError("espn down")

            with patch("nba_daily_brief.pipeline._write_slate", side_effect=blow):
                with self.assertRaises(RuntimeError):
                    generate(slate, root, skip_figures=True)
            self.assertEqual((dest / "keep.txt").read_text(encoding="utf-8"), "old")
            self.assertFalse((root / f".{slate.isoformat()}.partial").exists())
            self.assertFalse((root / f".{slate.isoformat()}.previous").exists())


class PublishTests(unittest.TestCase):
    def test_replace_removes_the_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "2026-12-01"
            dest.mkdir()
            (dest / "keep.txt").write_text("old", encoding="utf-8")
            staging = root / ".2026-12-01.partial"
            staging.mkdir()
            (staging / "report.md").write_text("new", encoding="utf-8")
            _publish_dir(staging, dest)
            self.assertEqual((dest / "report.md").read_text(encoding="utf-8"), "new")
            self.assertFalse((dest / "keep.txt").exists())
            self.assertFalse(staging.exists())
            self.assertFalse((root / ".2026-12-01.previous").exists())

    def test_replace_failure_restores_the_previous_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "2026-12-01"
            dest.mkdir()
            (dest / "keep.txt").write_text("old", encoding="utf-8")
            staging = root / ".2026-12-01.partial"
            staging.mkdir()
            real_rename = Path.rename

            def boom(self, target):
                if self == staging:
                    raise OSError("disk full")
                return real_rename(self, target)

            with patch.object(Path, "rename", boom):
                with self.assertRaises(OSError):
                    _publish_dir(staging, dest)
            self.assertEqual((dest / "keep.txt").read_text(encoding="utf-8"), "old")
            self.assertFalse((root / ".2026-12-01.previous").exists())


class PlannerTests(unittest.TestCase):
    def test_run_backfills_only_the_gap(self):
        today = datetime(2026, 12, 3, 14, 17, tzinfo=SHANGHAI)
        calendar = [date(2026, 11, 30), date(2026, 12, 1), date(2026, 12, 2), date(2026, 12, 3)]
        boards = {
            date(2026, 12, 3): _board([_live_game()], calendar),
            date(2026, 11, 30): _board([_complete_game("30")]),
            date(2026, 12, 1): _board([_complete_game("1"), _complete_game("2")]),
            date(2026, 12, 2): _board([_complete_game("20")]),
        }

        def fake_fetch(url, **_kwargs):
            found = url.split("dates=", 1)[1][:8]
            day = date(int(found[0:4]), int(found[4:6]), int(found[6:8]))
            self.assertIn(day, boards)
            return boards[day]

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = _write_report(root, date(2026, 11, 30))
            newer = _write_report(root, date(2026, 12, 2))
            old_bytes = (old / "report.md").read_bytes()
            newer_bytes = (newer / "report.md").read_bytes()
            with patch("nba_daily_brief.pipeline.fetch_json", side_effect=fake_fetch):
                with patch("nba_daily_brief.pipeline.generate", return_value=root / "2026-12-01") as write:
                    outcome = run(None, root, now=today)
            self.assertEqual(write.call_count, 1)
            self.assertEqual(write.call_args.args[0], date(2026, 12, 1))
            self.assertEqual(write.call_args.kwargs["selection"], "backfill")
            by_status = {item.slate: item.status for item in outcome.results}
            self.assertEqual(by_status[date(2026, 11, 30)], "skipped")
            self.assertEqual(by_status[date(2026, 12, 1)], "wrote")
            self.assertEqual(by_status[date(2026, 12, 2)], "skipped")
            self.assertEqual(by_status[date(2026, 12, 3)], "waiting")
            self.assertEqual(outcome.window, (date(2026, 11, 27), date(2026, 12, 3)))
            self.assertEqual((old / "report.md").read_bytes(), old_bytes)
            self.assertEqual((newer / "report.md").read_bytes(), newer_bytes)

    def test_missing_scoreboard_does_not_pretend_the_day_is_done(self):
        today = datetime(2026, 12, 3, 18, 47, tzinfo=ZoneInfo("Asia/Shanghai"))
        calendar = [date(2026, 12, 1), date(2026, 12, 2)]

        def fake_fetch(url, **_kwargs):
            found = url.split("dates=", 1)[1][:8]
            day = date(int(found[0:4]), int(found[4:6]), int(found[6:8]))
            if day == date(2026, 12, 3):
                return _board([], calendar)
            if day == date(2026, 12, 1):
                return None
            if day == date(2026, 12, 2):
                return _board([_complete_game()])
            raise AssertionError(day)

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_report(root, date(2026, 12, 2))
            with patch("nba_daily_brief.pipeline.fetch_json", side_effect=fake_fetch):
                with patch("nba_daily_brief.pipeline.generate", side_effect=AssertionError("should not write")):
                    outcome = run(None, root, now=today)
        statuses = {item.slate: item.status for item in outcome.results}
        self.assertEqual(statuses[date(2026, 12, 1)], "failed")
        self.assertEqual(statuses[date(2026, 12, 2)], "skipped")
        self.assertNotIn(date(2026, 12, 3), statuses)

    def test_without_a_calendar_every_day_in_the_window_is_checked(self):
        today = datetime(2026, 12, 3, 14, 17, tzinfo=SHANGHAI)
        seen: list[date] = []

        def fake_fetch(url, **_kwargs):
            found = url.split("dates=", 1)[1][:8]
            day = date(int(found[0:4]), int(found[4:6]), int(found[6:8]))
            seen.append(day)
            if day == date(2026, 12, 1):
                return _board([_complete_game()])
            return _board([])

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch("nba_daily_brief.pipeline.fetch_json", side_effect=fake_fetch):
                with patch("nba_daily_brief.pipeline.generate", return_value=root / "2026-12-01") as write:
                    outcome = run(None, root, now=today)
        self.assertEqual(write.call_args.kwargs["selection"], "latest_completed")
        self.assertEqual([item.slate for item in outcome.results if item.status == "wrote"], [date(2026, 12, 1)])
        self.assertEqual(seen[0], date(2026, 12, 3))
        self.assertEqual(set(seen), set(catchup_dates(date(2026, 12, 3))))


class CliTests(unittest.TestCase):
    def test_explicit_date_is_only_that_date(self):
        with patch("nba_daily_brief.cli.run") as runner:
            runner.return_value = type("Outcome", (), {"results": [], "window": None})()
            stdout = StringIO()
            with redirect_stdout(stdout):
                code = main(["--date", "2026-12-01", "--skip-figures"])
        self.assertEqual(code, 0)
        self.assertEqual(runner.call_args.args[0], date(2026, 12, 1))
        self.assertTrue(runner.call_args.kwargs["skip_figures"])
        with patch("nba_daily_brief.cli.run") as runner:
            runner.return_value = type("Outcome", (), {"results": [], "window": None})()
            with redirect_stdout(StringIO()):
                code = main(["--date", " 2026-12-01 "])
        self.assertEqual(code, 0)
        self.assertEqual(runner.call_args.args[0], date(2026, 12, 1))
        self.assertFalse(runner.call_args.kwargs["skip_figures"])

    def test_omitted_date_is_catchup(self):
        with patch("nba_daily_brief.cli.run") as runner:
            runner.return_value = type("Outcome", (), {"results": [], "window": (date(2026, 11, 28), date(2026, 12, 4))})()
            stdout = StringIO()
            with redirect_stdout(stdout):
                code = main([])
        self.assertEqual(code, 0)
        self.assertIsNone(runner.call_args.args[0])
        self.assertFalse(runner.call_args.kwargs["skip_figures"])
        self.assertIn("2026-11-28 至 2026-12-04", stdout.getvalue())

    def test_bad_date_does_not_run(self):
        with patch("nba_daily_brief.cli.run", side_effect=AssertionError("ran")):
            stderr = StringIO()
            with redirect_stderr(stderr):
                code = main(["--date", "12/01"])
        self.assertEqual(code, 2)
        self.assertIn("YYYY-MM-DD", stderr.getvalue())

    def test_logs_report_dirs_skips_and_failures(self):
        outcome = type(
            "Outcome",
            (),
            {
                "window": (date(2026, 11, 27), date(2026, 12, 3)),
                "results": [
                    SlateResult(date(2026, 12, 1), "wrote", REPO / "reports" / "2026-12-01", "backfill"),
                    SlateResult(date(2026, 12, 2), "skipped", REPO / "reports" / "2026-12-02", "complete"),
                    SlateResult(date(2026, 12, 3), "failed", None, "记分板没有取到"),
                ],
            },
        )()
        stdout, stderr = StringIO(), StringIO()
        with patch("nba_daily_brief.cli.run", return_value=outcome):
            with redirect_stdout(stdout), redirect_stderr(stderr):
                code = main([])
        self.assertEqual(code, 1)
        text = stdout.getvalue()
        self.assertIn("REPORT_DIR=reports/2026-12-01", text)
        self.assertIn("SKIP date=2026-12-02 reason=complete", text)
        self.assertIn("FAIL date=2026-12-03", stderr.getvalue())
        self.assertIn("写成 1", text)
        self.assertIn("失败 1", text)


class ScheduleDocTests(unittest.TestCase):
    def test_workflow_has_primary_and_backup_off_the_hour(self):
        text = (REPO / ".github/workflows/daily-brief.yml").read_text(encoding="utf-8")
        self.assertIn('- cron: "17 6 * * *"', text)
        self.assertIn('- cron: "47 10 * * *"', text)
        self.assertNotIn('"0 6 * * *"', text)
        self.assertIn("contents: write", text)
        self.assertIn("cancel-in-progress: false", text)
        self.assertIn("nba-daily-brief-${{ github.ref }}", text)

    def test_readme_lists_both_clocks(self):
        readme = (REPO / "README.md").read_text(encoding="utf-8")
        report = (REPO / "nba_daily_brief" / "report.py").read_text(encoding="utf-8")
        for stamp in ("06:17", "14:17", "10:47", "18:47", "最近 7 个"):
            self.assertIn(stamp, readme, stamp)
        self.assertIn("最近 7 个", report)
        self.assertNotIn("重跑同一天会覆盖", report)

    def test_backfill_report_says_it_will_skip_a_complete_folder(self):
        text = render_report(
            {
                "slate": "2026-12-01",
                "generated_at": "2026-12-03T18:47:00+08:00",
                "selection": "backfill",
                "games": [],
                "next_games": [],
                "failures": [],
                "sources": [],
                "x": {"note": "未配置 X_BEARER_TOKEN。"},
                "por": {"include": False},
                "methods_href": "../../docs/methods.md",
            }
        )
        self.assertIn("补写", text)
        self.assertIn("最近 7 个", text)
        self.assertIn("跳过", text)
        self.assertNotIn("重跑同一天会覆盖", text)


if __name__ == "__main__":
    unittest.main()
