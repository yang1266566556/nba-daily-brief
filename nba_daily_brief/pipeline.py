"""Fetch one slate and write its report folder."""

from __future__ import annotations

import json
import shutil
import traceback
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from nba_daily_brief.analyze import (
    build_judgment,
    choose_featured,
    choose_figures,
    choose_flow,
    figure_skip_reasons,
    night_context,
    overlooked_notes,
)
from nba_daily_brief.espn import (
    calendar_dates,
    parse_schedule_games,
    parse_scoreboard_event,
    parse_standings,
    parse_summary,
    parse_team_season,
    season_label,
)
from nba_daily_brief.figures import render_figures
from nba_daily_brief.issue_html import render_issue_html
from nba_daily_brief.http_util import fetch_json
from nba_daily_brief.quotes import extract_quotes, is_rumor_headline
from nba_daily_brief.report import render_report
from nba_daily_brief.x_source import fetch_posts, window_for

SHANGHAI = ZoneInfo("Asia/Shanghai")
ESPN = "https://site.api.espn.com/apis/site/v2/sports/basketball/nba"
CDN_SCOREBOARD = "https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json"
REPO_ROOT = Path(__file__).resolve().parents[1]
# Inclusive Shanghai calendar days, counting today. A dropped cron is filled by
# the same-day backup run or by the next successful run while the slate is
# still inside this window.
CATCHUP_DAYS = 7


class ReportAlreadyComplete(Exception):
    """A finished reports/<date>/ folder must not be rewritten."""

    def __init__(self, path: Path):
        self.path = path
        super().__init__(f"报告已完整，跳过 {path}")


@dataclass
class SlateResult:
    slate: date
    status: str
    path: Path | None = None
    detail: str = ""


@dataclass
class RunOutcome:
    results: list[SlateResult]
    window: tuple[date, date] | None = None


@dataclass
class CatchupPlan:
    window: tuple[date, date]
    pending: list[tuple[date, str]]
    skipped: list[date]
    waiting: list[date]
    unavailable: list[tuple[date, str]]


def catchup_dates(today: date, days: int = CATCHUP_DAYS) -> list[date]:
    """Oldest-first Shanghai calendar dates, including today."""
    if days < 1:
        raise ValueError("days must be positive")
    start = today - timedelta(days=days - 1)
    return [start + timedelta(days=offset) for offset in range(days)]


def report_is_complete(folder: Path, slate: date, *, require_figures: bool) -> bool:
    """True when this folder is a finished slate and must be left untouched.

    Text artifacts plus a brief whose games are all closed (and at least one
    final) count. A full run also requires the cover, so a text-only folder
    can still receive figures later. ``--skip-figures`` does not require it.
    """
    report = folder / "report.md"
    issue = folder / "issue.html"
    brief_path = folder / "data" / "brief.json"
    if not _nonempty(report) or not _nonempty(issue) or not _nonempty(brief_path):
        return False
    if require_figures and not _nonempty(folder / "figures" / "cover.png"):
        return False
    try:
        brief = json.loads(brief_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError):
        return False
    if not isinstance(brief, dict) or brief.get("slate") != slate.isoformat():
        return False
    games = brief.get("games")
    if not isinstance(games, list):
        return False
    return slate_is_complete(games)


def select_pending_slates(
    today: date,
    events_by_date: dict[date, list[dict]],
    output_root: Path,
    *,
    require_figures: bool,
    calendar: set[date] | None = None,
    window_days: int = CATCHUP_DAYS,
) -> tuple[list[tuple[date, str]], list[date], list[date]]:
    """Choose completed slates that still need a report.

    Returns ``(pending, skipped, waiting)``. ``pending`` is oldest first.
    The newest completed slate in the window is ``latest_completed``; every
    earlier gap is ``backfill``. Dates with no events are off days. Dates
    missing from ``events_by_date`` are left for the caller (usually a failed
    scoreboard fetch) and are not treated as finished.
    """
    window = catchup_dates(today, window_days)
    if calendar:
        candidates = [day for day in window if day in calendar]
    else:
        candidates = [day for day in window if day in events_by_date]
    completed: list[date] = []
    waiting: list[date] = []
    for slate in candidates:
        events = events_by_date.get(slate)
        if events is None:
            continue
        if slate_is_complete(events):
            completed.append(slate)
            continue
        if events:
            waiting.append(slate)
    latest = completed[-1] if completed else None
    pending: list[tuple[date, str]] = []
    skipped: list[date] = []
    for slate in completed:
        if report_is_complete(output_root / slate.isoformat(), slate, require_figures=require_figures):
            skipped.append(slate)
            continue
        label = "latest_completed" if slate == latest else "backfill"
        pending.append((slate, label))
    return pending, skipped, waiting


def plan_catchup(now: datetime, output_root: Path, *, require_figures: bool) -> CatchupPlan:
    """Look up the recent window. Scoreboards only; summaries and X stay in generate."""
    moment = _as_shanghai(now)
    today = moment.date()
    window = catchup_dates(today, CATCHUP_DAYS)
    failures: list[dict] = []
    probe_url = f"{ESPN}/scoreboard?dates={today.strftime('%Y%m%d')}&limit=100"
    probe = fetch_json(probe_url, source="ESPN scoreboard", failures=failures)
    full_calendar = set(calendar_dates(probe or {}))
    candidates = [day for day in window if day in full_calendar] if full_calendar else list(window)
    events_by_date: dict[date, list[dict]] = {}
    unavailable: list[tuple[date, str]] = []
    if isinstance(probe, dict) and today in candidates:
        events_by_date[today] = _scoreboard_events(probe)
    for slate in candidates:
        if slate in events_by_date:
            continue
        url = f"{ESPN}/scoreboard?dates={slate.strftime('%Y%m%d')}&limit=100"
        payload = fetch_json(url, source=f"ESPN scoreboard {slate.isoformat()}", failures=failures)
        if not isinstance(payload, dict):
            unavailable.append((slate, _scoreboard_failure(failures, slate)))
            continue
        events_by_date[slate] = _scoreboard_events(payload)
    pending, skipped, waiting = select_pending_slates(
        today,
        events_by_date,
        output_root,
        require_figures=require_figures,
        calendar=full_calendar or None,
    )
    return CatchupPlan(
        window=(window[0], window[-1]),
        pending=pending,
        skipped=skipped,
        waiting=waiting,
        unavailable=unavailable,
    )


def run(
    slate: date | None,
    output_root: Path,
    skip_figures: bool = False,
    *,
    now: datetime | None = None,
) -> RunOutcome:
    """Write one requested date, or backfill the recent completed window."""
    output_root.mkdir(parents=True, exist_ok=True)
    if slate is not None:
        return RunOutcome(results=[_write_one(slate, output_root, skip_figures, "requested")])
    moment = _as_shanghai(now or datetime.now(SHANGHAI))
    plan = plan_catchup(moment, output_root, require_figures=not skip_figures)
    results: list[SlateResult] = []
    for day in plan.skipped:
        results.append(SlateResult(day, "skipped", output_root / day.isoformat(), "complete"))
    for day, detail in plan.unavailable:
        results.append(SlateResult(day, "failed", None, detail))
    for day in plan.waiting:
        results.append(SlateResult(day, "waiting", None, "not_complete"))
    for day, selection in plan.pending:
        results.append(_write_one(day, output_root, skip_figures, selection))
    results.sort(key=lambda item: item.slate)
    return RunOutcome(results=results, window=plan.window)


def generate(
    slate: date,
    output_root: Path,
    skip_figures: bool = False,
    *,
    selection: str = "requested",
) -> Path:
    """Write reports/<slate>/. A complete folder is refused before any fetch."""
    if not isinstance(slate, date):
        raise TypeError("slate 必须是 datetime.date")
    dest = output_root / slate.isoformat()
    if report_is_complete(dest, slate, require_figures=not skip_figures):
        raise ReportAlreadyComplete(dest)
    staging = output_root / f".{slate.isoformat()}.partial"
    if staging.exists():
        shutil.rmtree(staging)
    try:
        _write_slate(slate, staging, skip_figures=skip_figures, selection=selection)
        _publish_dir(staging, dest)
    except Exception:
        if staging.exists():
            shutil.rmtree(staging)
        raise
    return dest


def _write_one(slate: date, output_root: Path, skip_figures: bool, selection: str) -> SlateResult:
    dest = output_root / slate.isoformat()
    if report_is_complete(dest, slate, require_figures=not skip_figures):
        return SlateResult(slate, "skipped", dest, "complete")
    try:
        path = generate(slate, output_root, skip_figures=skip_figures, selection=selection)
    except ReportAlreadyComplete:
        return SlateResult(slate, "skipped", dest, "complete")
    except Exception as exc:  # noqa: BLE001 - one slate must not drop the rest of the window
        traceback.print_exc()
        return SlateResult(slate, "failed", None, str(exc))
    return SlateResult(slate, "wrote", path, selection)


def _write_slate(slate: date, out_dir: Path, *, skip_figures: bool, selection: str) -> None:
    now = datetime.now(SHANGHAI)
    failures: list[dict] = []
    sources: list[dict] = []
    bundle = collect(slate, selection, now, failures, sources)
    prepare_output_dir(out_dir)
    bundle["methods_href"] = Path(
        os_relpath(REPO_ROOT / "docs" / "methods.md", out_dir)
    ).as_posix()
    if not skip_figures:
        bundle["figure_run"] = render_figures(bundle, out_dir, REPO_ROOT)
        bundle["figure_files"] = bundle["figure_run"]["files"]
    else:
        bundle["figure_run"] = {"ok": False, "note": "未请求出图。", "files": [], "cover": None}
        bundle["figure_files"] = []
    text = render_report(bundle)
    (out_dir / "report.md").write_text(text, encoding="utf-8")
    (out_dir / "issue.html").write_text(render_issue_html(bundle, text), encoding="utf-8")
    (out_dir / "data").mkdir(parents=True, exist_ok=True)
    (out_dir / "data" / "brief.json").write_text(
        json.dumps(_slim(bundle), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def _publish_dir(staging: Path, dest: Path) -> None:
    """Replace dest only after staging is fully written. Roll back on failure."""
    backup = dest.parent / f".{dest.name}.previous"
    if backup.exists():
        shutil.rmtree(backup)
    moved = False
    if dest.exists():
        dest.rename(backup)
        moved = True
    try:
        staging.rename(dest)
    except Exception:
        if moved and not dest.exists() and backup.exists():
            backup.rename(dest)
        raise
    if backup.exists():
        shutil.rmtree(backup)


def _scoreboard_events(payload: dict) -> list[dict]:
    return [parse_scoreboard_event(event) for event in payload.get("events") or []]


def _scoreboard_failure(failures: list[dict], slate: date) -> str:
    source = f"ESPN scoreboard {slate.isoformat()}"
    for item in reversed(failures):
        if item.get("source") != source:
            continue
        status = f" HTTP {item['status']}" if item.get("status") else ""
        return f"记分板没有取到{status}：{item.get('error')}。这次不写，下次再试"
    return "记分板没有取到，这次不写，下次再试"


def _as_shanghai(moment: datetime) -> datetime:
    if moment.tzinfo is None:
        return moment.replace(tzinfo=SHANGHAI)
    return moment.astimezone(SHANGHAI)


def _nonempty(path: Path) -> bool:
    try:
        return path.is_file() and path.stat().st_size > 0
    except OSError:
        return False


def slate_is_complete(events: list[dict]) -> bool:
    return bool(events) and all(event.get("closed") for event in events) and any(event.get("final") for event in events)


def collect(slate: date, selection: str, now: datetime, failures: list[dict], sources: list[dict]) -> dict:
    url = f"{ESPN}/scoreboard?dates={slate.strftime('%Y%m%d')}&limit=100"
    payload = fetch_json(url, source=f"ESPN scoreboard {slate.isoformat()}", failures=failures)
    sources.append({"name": f"ESPN 赛程日 {slate.isoformat()}", "url": url})
    events = [parse_scoreboard_event(event) for event in (payload or {}).get("events") or []]
    games = []
    for event in events:
        if not event["final"]:
            games.append(event)
            continue
        summary_url = f"{ESPN}/summary?event={event['id']}"
        summary = fetch_json(summary_url, source=f"ESPN summary {event['id']}", failures=failures)
        sources.append({"name": f"ESPN summary {event.get('short_name') or event['id']}", "url": summary_url})
        if summary:
            games.append(parse_summary(event["id"], summary, event))
        else:
            event["summary_missing"] = True
            games.append(event)
    featured = choose_featured(games)
    flow = choose_flow(games, featured)
    judgment = build_judgment(games, featured)
    standings_url = "https://site.api.espn.com/apis/v2/sports/basketball/nba/standings"
    standings_payload = fetch_json(standings_url, source="ESPN standings", failures=failures)
    sources.append({"name": "ESPN standings", "url": standings_url})
    standings = parse_standings(standings_payload or {})
    por = _blazers_context(slate, games, failures, sources)
    season = _season_stats(games, featured, judgment, por, failures, sources)
    recaps, quotes, headlines, rumors = _news(games, featured, judgment, failures, sources)
    injuries, played_minutes, coach_count, inactive_notes = _availability(games)
    focus = []
    for abbr in [*( [featured["home"]["abbr"], featured["away"]["abbr"]] if featured else [] ), "POR"]:
        if abbr and abbr not in focus:
            focus.append(abbr)
    judged = _game_by_id(games, judgment.get("game_id"))
    if judged:
        for side in (judged["home"], judged["away"]):
            if side["abbr"] not in focus:
                focus.append(side["abbr"])
    cdn = fetch_json(
        CDN_SCOREBOARD,
        source="NBA CDN scoreboard",
        failures=failures,
        attempts=1,
        timeout=8,
        pause=0,
    )
    if cdn is None:
        cdn_note = "cdn.nba.com 的当日记分板没有取到（常见是 403 或超时）。本报比分不用它，也不把失败补成数字。"
    else:
        cdn_note = "cdn.nba.com 有响应，但本报仍统一使用 ESPN，避免两个记分板拼在一起。"
    x_payload = {"status": "skipped", "note": "没有已结束的比赛，未查询 X。"}
    finals = [game for game in games if game.get("final")]
    if finals:
        start, end = window_for(finals)
        x_payload = fetch_posts(
            finals,
            start,
            end,
            featured_id=(featured or {}).get("id"),
        )
    next_games = []
    if not finals:
        next_games = _upcoming_league_games(payload or {}, slate, failures)
    figures = choose_figures(games, featured, flow, standings) if finals else []
    skips = figure_skip_reasons(games, featured, flow, standings, figures) if finals else []
    return {
        "slate": slate.isoformat(),
        "generated_at": now.isoformat(),
        "selection": selection,
        "season_name": season_label(payload or {}) or season_label(standings_payload or {}),
        "games": games,
        "featured_id": featured.get("id") if featured else None,
        "flow_id": flow.get("id") if flow else None,
        "judgment": judgment,
        "overlooked": overlooked_notes(games, judgment) if finals else [],
        "night": night_context(games),
        "figures": figures,
        "figure_skips": skips,
        "standings": standings,
        "standings_at": now.isoformat(),
        "standings_focus": focus,
        "season": season,
        "por": por,
        "recaps": recaps,
        "quotes": quotes,
        "headlines": headlines,
        "rumors_skipped": rumors,
        "injuries": injuries,
        "played_minutes": played_minutes,
        "coach_decision_count": coach_count,
        "inactive_notes": inactive_notes,
        "audits": _audits(games),
        "failures": failures,
        "sources": _unique_sources(sources),
        "cdn_note": cdn_note,
        "x": x_payload,
        "next_games": next_games,
    }


def _blazers_context(slate: date, games: list[dict], failures: list[dict], sources: list[dict]) -> dict:
    url = f"{ESPN}/teams/por/schedule"
    payload = fetch_json(url, source="ESPN POR schedule", failures=failures)
    sources.append({"name": "开拓者赛程", "url": url})
    if not payload:
        return {"include": any(game.get("blazers") for game in games), "schedule_error": True, "recent": [], "next": None}
    played = next((game for game in games if game.get("final") and game.get("blazers")), None)
    rows = parse_schedule_games(payload)
    def tip_of(game: dict) -> datetime:
        return datetime.fromisoformat(game["tip"].replace("Z", "+00:00"))
    recent_pool = []
    for game in rows:
        if not game.get("tip") or not game.get("final"):
            continue
        if (played and game["id"] == played["id"]) or tip_of(game).date() <= slate:
            recent_pool.append(game)
    recent_pool.sort(key=tip_of)
    recent = [_por_result(game) for game in recent_pool[-5:]]
    upcoming = None
    for game in sorted(rows, key=tip_of):
        if not game.get("tip") or game.get("final"):
            continue
        if played and game["id"] == played["id"]:
            continue
        if tip_of(game).date() >= slate:
            upcoming = _por_result(game)
            break
    return {
        "include": bool(played or upcoming),
        "game_id": played.get("id") if played else None,
        "team_id": str((payload.get("team") or {}).get("id") or ""),
        "recent": recent,
        "next": upcoming,
        "schedule_error": False,
    }


def _por_result(game: dict) -> dict:
    por = next(side for side in game["competitors"] if side["abbr"] == "POR")
    opponent = next(side for side in game["competitors"] if side["abbr"] != "POR")
    if por.get("winner"):
        result = "胜"
    elif opponent.get("winner"):
        result = "负"
    else:
        result = "未赛"
    score = "—"
    if por.get("score") is not None and opponent.get("score") is not None:
        score = f"{por['score']}–{opponent['score']}"
    return {
        "tip": game.get("tip"),
        "opponent": opponent["zh"],
        "where": "主场" if por.get("home") else "客场",
        "result": result,
        "score": score,
        "status": game.get("status"),
    }


def _season_stats(games, featured, judgment, por, failures, sources) -> dict:
    wanted = {}
    for game in filter(None, [featured, _game_by_id(games, judgment.get("game_id"))]):
        for side in (game.get("home"), game.get("away")):
            if side and side.get("id"):
                wanted[side["abbr"]] = side["id"]
    if "POR" not in wanted and por.get("team_id"):
        wanted["POR"] = por["team_id"]
    found = {}
    for abbr, team_id in list(wanted.items())[:5]:
        url = f"{ESPN}/teams/{team_id}/statistics"
        payload = fetch_json(url, source=f"ESPN season {abbr}", failures=failures)
        sources.append({"name": f"{abbr} 赛季技术统计", "url": url})
        parsed = parse_team_season(payload or {})
        if parsed:
            found[abbr] = parsed
    return found


def _news(games, featured, judgment, failures, sources):
    finals = [game for game in games if game.get("final")]
    recaps = []
    quotes = []
    focus_ids = {game.get("id") for game in (featured, _game_by_id(games, judgment.get("game_id"))) if game}
    for game in finals:
        article = game.get("article") or {}
        if not article.get("id") and not article.get("headline"):
            continue
        story_quotes = []
        if article.get("id"):
            url = f"https://content.core.api.espn.com/v1/sports/news/{article['id']}"
            payload = fetch_json(url, source=f"ESPN story {article['id']}", failures=failures)
            sources.append({"name": f"赛后稿 {article.get('headline') or article['id']}", "url": article.get("url") or url})
            headlines = (payload or {}).get("headlines") or []
            if headlines:
                story_quotes = extract_quotes(headlines[0].get("story"), limit=2)
        lede = article.get("description") or ""
        if len(lede) > 320:
            lede = ""
        recap = {
            "game_id": game["id"],
            "headline": article.get("headline"),
            "url": article.get("url"),
            "lede": lede,
            "focus": game["id"] in focus_ids,
            "published": article.get("published"),
        }
        recaps.append(recap)
        for quote in story_quotes:
            if len(quotes) >= 5:
                break
            quotes.append({**quote, "url": article.get("url"), "game_id": game["id"]})
    news_url = f"{ESPN}/news?limit=20"
    news_payload = fetch_json(news_url, source="ESPN news", failures=failures)
    sources.append({"name": "ESPN NBA news", "url": news_url})
    start, end = window_for(finals) if finals else (datetime.now(timezone.utc), datetime.now(timezone.utc))
    nicknames = set()
    for game in finals:
        for side in (game.get("home"), game.get("away")):
            if side:
                nicknames.add(side.get("nickname") or "")
                nicknames.add(side.get("zh") or "")
    headlines = []
    rumors = 0
    for article in (news_payload or {}).get("articles") or []:
        title = article.get("headline") or ""
        if is_rumor_headline(title):
            rumors += 1
            continue
        published = _parse_time(article.get("published"))
        if published is None or published < start or published > end:
            continue
        if nicknames and not any(name and name in title for name in nicknames) and "NBA" not in title:
            continue
        link = ((article.get("links") or {}).get("web") or {}).get("href") or ""
        lowered = title.lower()
        if any(token in link for token in ("/preview", "/fantasy/", "betting")):
            continue
        if any(word in lowered for word in ("fantasy", "betting", "picks", "odds")):
            continue
        headlines.append({"headline": title, "url": link, "published": article.get("published")})
        if len(headlines) >= 4:
            break
    return recaps, quotes, headlines, rumors


def _availability(games: list[dict]):
    injuries = []
    played = {}
    coach = 0
    inactive_notes = []
    teams = set()
    for game in games:
        if not game.get("final"):
            continue
        for side in (game.get("home"), game.get("away")):
            if not side:
                continue
            teams.add(side.get("abbr"))
            for player in side.get("players") or []:
                if player.get("id"):
                    played[player["id"]] = player.get("minutes") or 0
            for player in side.get("inactive") or []:
                reason = (player.get("reason") or "").upper().replace(" ", "")
                if reason in {"", "COACH'SDECISION", "COACHSDECISION"}:
                    coach += 1
                else:
                    inactive_notes.append(f"{side['zh']} {player['name']}：{player.get('reason') or '原因未写'}")
        for item in game.get("injuries") or []:
            if item.get("team") in teams or item.get("team") == "POR":
                injuries.append(item)
    return injuries, played, coach, inactive_notes


def _audits(games: list[dict]) -> list[str]:
    notes = []
    for game in games:
        if not game.get("final"):
            continue
        for side in (game.get("home"), game.get("away")):
            players = (side or {}).get("players") or []
            if not players or side.get("score") is None:
                continue
            total = sum(player.get("pts") or 0 for player in players)
            if abs(total - side["score"]) >= 3:
                notes.append(
                    f"{side['zh']}球员得分合计 {total}，记分板 {side['score']}。球队得分以记分板为准。"
                )
        espn = game.get("lead_changes_espn")
        recount = game.get("lead_changes_recount")
        if espn is not None and recount is not None and espn != recount and game.get("id"):
            notes.append(
                f"{game.get('short_name') or game['id']} 的领先变化，ESPN 为 {espn}，按逐回合比分重数为 {recount}。图用逐回合比分。"
            )
    return notes


def _upcoming_league_games(payload: dict, slate: date, failures: list[dict]) -> list[dict]:
    found = []
    for day in calendar_dates(payload):
        if day <= slate:
            continue
        url = f"{ESPN}/scoreboard?dates={day.strftime('%Y%m%d')}&limit=100"
        board = fetch_json(url, source=f"ESPN upcoming {day.isoformat()}", failures=failures, pause=0.15)
        events = [parse_scoreboard_event(event) for event in (board or {}).get("events") or []]
        found.extend(events[:8])
        if found:
            break
        if day > slate + timedelta(days=10):
            break
    return found[:8]


def prepare_output_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    (path / "data").mkdir(exist_ok=True)
    figures = path / "figures"
    figures.mkdir(exist_ok=True)
    for item in figures.iterdir():
        if item.is_file():
            item.unlink()
    return path


def _game_by_id(games, game_id):
    for game in games:
        if game.get("id") == game_id:
            return game
    return None


def _parse_time(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _unique_sources(sources: list[dict]) -> list[dict]:
    seen = set()
    rows = []
    for source in sources:
        if source["url"] in seen:
            continue
        seen.add(source["url"])
        rows.append(source)
    return rows


def _slim(bundle: dict) -> dict:
    games = []
    for game in bundle.get("games") or []:
        item = {key: value for key, value in game.items() if key not in {"shots", "flow"}}
        item["shot_count"] = len(game.get("shots") or [])
        item["flow_points"] = len(game.get("flow") or [])
        games.append(item)
    slim = dict(bundle)
    slim["games"] = games
    slim.pop("figure_run", None)
    return slim


def os_relpath(target: Path, start: Path) -> str:
    return Path(os_path_relpath(target, start)).as_posix()


def os_path_relpath(target: Path, start: Path) -> str:
    import os

    return os.path.relpath(target, start)
