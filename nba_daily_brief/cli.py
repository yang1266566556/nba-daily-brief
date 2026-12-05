"""Command line entry for one slate or a short catch-up window."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path

from nba_daily_brief.pipeline import CATCHUP_DAYS, REPO_ROOT, run


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成一天的 NBA 中文简报和学术图。")
    parser.add_argument(
        "--date",
        help=(
            "ESPN 赛程日，格式 YYYY-MM-DD。填写时只处理这一天。"
            f"省略时按亚洲/上海日期，补写最近 {CATCHUP_DAYS} 个日历日里已全部结束、且报告还不完整的赛程日。"
        ),
    )
    parser.add_argument("--output-root", default=str(REPO_ROOT / "reports"), help="报告根目录，默认是仓库里的 reports/。")
    parser.add_argument("--skip-figures", action="store_true", help="只写文字和数据，不调用 R。")
    args = parser.parse_args(argv)
    slate = None
    requested = (args.date or "").strip()
    if requested:
        try:
            slate = date.fromisoformat(requested)
        except ValueError:
            print("日期必须是 YYYY-MM-DD。", file=sys.stderr)
            return 2
    try:
        outcome = run(slate, Path(args.output_root), skip_figures=args.skip_figures)
    except Exception as exc:  # noqa: BLE001
        print(f"简报没有写成：{exc}", file=sys.stderr)
        return 1
    if outcome.window:
        start, end = outcome.window
        print(f"自动补写窗口（亚洲/上海）{start.isoformat()} 至 {end.isoformat()}。")
    wrote = skipped = waiting = failed = 0
    for item in outcome.results:
        if item.status == "wrote" and item.path is not None:
            wrote += 1
            print(f"写成 {item.path / 'report.md'}")
            shown = item.path.relative_to(REPO_ROOT) if item.path.is_relative_to(REPO_ROOT) else item.path
            print(f"REPORT_DIR={shown}")
        elif item.status == "skipped":
            skipped += 1
            print(f"SKIP date={item.slate.isoformat()} reason={item.detail or 'complete'}")
        elif item.status == "waiting":
            waiting += 1
            print(f"WAIT date={item.slate.isoformat()} reason={item.detail or 'not_complete'}")
        else:
            failed += 1
            print(f"FAIL date={item.slate.isoformat()} {item.detail}", file=sys.stderr)
    print(f"结果：写成 {wrote}，跳过 {skipped}，未结束 {waiting}，失败 {failed}。")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
