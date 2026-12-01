"""Command line entry for one slate."""

from __future__ import annotations

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from nba_daily_brief.pipeline import REPO_ROOT, generate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成一天的 NBA 中文简报和学术图。")
    parser.add_argument("--date", help="ESPN 赛程日，格式 YYYY-MM-DD。省略时取上海时区最近一个已全部结束的赛程日。")
    parser.add_argument("--output-root", default=str(REPO_ROOT / "reports"), help="报告根目录，默认是仓库里的 reports/。")
    parser.add_argument("--skip-figures", action="store_true", help="只写文字和数据，不调用 R。")
    args = parser.parse_args(argv)
    slate = None
    if args.date:
        try:
            slate = date.fromisoformat(args.date)
        except ValueError:
            print("日期必须是 YYYY-MM-DD。", file=sys.stderr)
            return 2
    try:
        out_dir = generate(slate, Path(args.output_root), skip_figures=args.skip_figures)
    except Exception as exc:  # noqa: BLE001
        print(f"简报没有写成：{exc}", file=sys.stderr)
        return 1
    print(f"写成 {out_dir / 'report.md'}")
    print(f"REPORT_DIR={out_dir.relative_to(REPO_ROOT) if out_dir.is_relative_to(REPO_ROOT) else out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
