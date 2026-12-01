"""Parse the public ESPN site JSON. Missing fields stay missing."""

from __future__ import annotations

import re
from datetime import date, datetime

from nba_daily_brief.metrics import (
    CLOSED_STATUSES,
    FINAL_STATUSES,
    count_lead_changes,
    coordinate_matches_label,
    effective_fg,
    estimate_possessions,
    free_throw_rate,
    offensive_rebound_rate,
    parse_int,
    parse_minutes,
    rating_per_100,
    shared_possessions,
    shot_zone,
    split_made_attempted,
    true_shooting,
    turnover_rate,
    usage_rate,
    valid_shot_coordinate,
)
from nba_daily_brief.teams import en_nickname, is_blazers, team_label, zh_name

FOOT_RE = re.compile(r"(\d+)-foot", re.IGNORECASE)
ASSIST_RE = re.compile(
    r"^(?P<scorer>.+?) makes .+ \((?P<passer>.+?) assists\)\s*$",
    re.IGNORECASE,
)
CLOCK_RE = re.compile(r"^(?P<min>\d+):(?P<sec>\d+(?:\.\d+)?)$")


def parse_clock_seconds(value: str | None) -> float | None:
    """ESPN uses M:SS, and also bare seconds once the clock is under one minute."""
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    match = CLOCK_RE.match(text)
    if match:
        return int(match.group("min")) * 60 + float(match.group("sec"))
    try:
        seconds = float(text)
    except ValueError:
        return None
    if 0 <= seconds < 60:
        return seconds
    return None


def elapsed_seconds(period: int, clock_display: str | None) -> float | None:
    remaining = parse_clock_seconds(clock_display)
    if remaining is None or period is None:
        return None
    if period <= 4:
        length = 12 * 60
        base = (period - 1) * length
    else:
        length = 5 * 60
        base = 4 * 12 * 60 + (period - 5) * length
    if remaining > length + 1:
        return None
    return base + (length - remaining)


def calendar_dates(payload: dict) -> list[date]:
    leagues = payload.get("leagues") or []
    if not leagues:
        return []
    found: list[date] = []
    for item in leagues[0].get("calendar") or []:
        if isinstance(item, str) and len(item) >= 10:
            try:
                found.append(date.fromisoformat(item[:10]))
            except ValueError:
                continue
    return found


def season_label(payload: dict) -> str | None:
    leagues = payload.get("leagues") or []
    if not leagues:
        return None
    season = (leagues[0].get("season") or {})
    return season.get("displayName")


def _record_summary(competitor: dict) -> str | None:
    for record in competitor.get("records") or competitor.get("record") or []:
        if record.get("type") == "total" and record.get("summary"):
            return record["summary"]
    records = competitor.get("records") or competitor.get("record") or []
    if records and records[0].get("summary"):
        return records[0]["summary"]
    return None


def _score_value(competitor: dict) -> int | None:
    score = competitor.get("score")
    if isinstance(score, dict):
        score = score.get("displayValue")
    if score is None or score == "":
        return None
    try:
        return int(float(score))
    except (TypeError, ValueError):
        return None


def parse_scoreboard_event(event: dict) -> dict:
    competition = (event.get("competitions") or [{}])[0]
    status = ((competition.get("status") or event.get("status") or {}).get("type") or {})
    state_name = status.get("name") or ""
    teams = []
    for competitor in competition.get("competitors") or []:
        team = competitor.get("team") or {}
        abbr = team.get("abbreviation") or ""
        teams.append(
            {
                "abbr": abbr,
                "id": str(team.get("id") or ""),
                "zh": zh_name(abbr),
                "nickname": en_nickname(abbr),
                "label": team_label(abbr),
                "home": competitor.get("homeAway") == "home",
                "score": _score_value(competitor),
                "winner": bool(competitor.get("winner")),
                "record": _record_summary(competitor),
            }
        )
    home = next((t for t in teams if t["home"]), teams[0] if teams else None)
    away = next((t for t in teams if not t["home"]), None)
    return {
        "id": str(event.get("id") or ""),
        "tip": event.get("date") or competition.get("date"),
        "short_name": event.get("shortName"),
        "status": state_name,
        "completed": bool(status.get("completed")) or state_name in FINAL_STATUSES,
        "closed": state_name in CLOSED_STATUSES or bool(status.get("completed")),
        "final": state_name in FINAL_STATUSES or (
            bool(status.get("completed")) and state_name not in {"STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED"}
        ),
        "home": home,
        "away": away,
        "blazers": any(is_blazers(t["abbr"]) for t in teams),
    }


def _team_stat_map(statistics: list[dict]) -> dict[str, str]:
    found = {}
    for item in statistics or []:
        name = item.get("name")
        if name:
            found[name] = item.get("displayValue")
    return found


def _count_pair(stats: dict, key: str) -> tuple[int | None, int | None]:
    pair = split_made_attempted(stats.get(key))
    if not pair:
        return None, None
    return pair


def _attach_team_rates(home: dict, away: dict) -> None:
    for team, opp in ((home, away), (away, home)):
        if team is None or opp is None:
            continue
        if not team.get("box"):
            continue
        box = team["box"]
        opp_box = opp.get("box") or {}
        box["efg"] = effective_fg(box.get("fgm"), box.get("tpm"), box.get("fga"))
        box["ts"] = true_shooting(team.get("score"), box.get("fga"), box.get("fta"))
        box["tov_pct"] = turnover_rate(box.get("tov"), box.get("fga"), box.get("fta"))
        box["orb_pct"] = offensive_rebound_rate(box.get("oreb"), opp_box.get("dreb"))
        box["ftr"] = free_throw_rate(box.get("fta"), box.get("fga"))
        box["poss_raw"] = estimate_possessions(
            box.get("fga"), box.get("oreb"), box.get("tov"), box.get("fta")
        )
        attempts = box.get("fga") or 0
        box["tpa_rate"] = (box["tpa"] / attempts) if box.get("tpa") is not None and attempts else None
        box["three_pct"] = (
            box["tpm"] / box["tpa"] if box.get("tpm") is not None and box.get("tpa") else None
        )
    poss = None
    if home and away and home.get("box") and away.get("box"):
        poss = shared_possessions(home["box"].get("poss_raw"), away["box"].get("poss_raw"))
    for team, opp in ((home, away), (away, home)):
        if not team or not team.get("box"):
            continue
        team["box"]["poss"] = poss
        team["box"]["ortg"] = rating_per_100(team.get("score"), poss)
        opp_score = opp.get("score") if opp else None
        team["box"]["drtg"] = rating_per_100(opp_score, poss)


def _player_rows(side: dict) -> tuple[list[dict], list[dict]]:
    played = []
    inactive = []
    statistics = side.get("statistics") or []
    if not statistics:
        return played, inactive
    block = statistics[0]
    keys = block.get("keys") or block.get("names") or []
    for athlete in block.get("athletes") or []:
        person = athlete.get("athlete") or {}
        name = person.get("displayName") or person.get("fullName")
        if not name:
            continue
        if athlete.get("didNotPlay"):
            inactive.append(
                {
                    "name": name,
                    "id": str(person.get("id") or ""),
                    "reason": athlete.get("reason"),
                }
            )
            continue
        values = dict(zip(keys, athlete.get("stats") or []))
        fgm, fga = split_made_attempted(values.get("fieldGoalsMade-fieldGoalsAttempted")) or (None, None)
        tpm, tpa = split_made_attempted(
            values.get("threePointFieldGoalsMade-threePointFieldGoalsAttempted")
        ) or (None, None)
        ftm, fta = split_made_attempted(values.get("freeThrowsMade-freeThrowsAttempted")) or (None, None)
        if fga is None:
            continue
        minutes = parse_minutes(values.get("minutes"))
        points = parse_int(values.get("points"), default=0)
        row = {
            "name": name,
            "id": str(person.get("id") or ""),
            "starter": bool(athlete.get("starter")),
            "minutes": minutes if minutes is not None else 0.0,
            "pts": points,
            "fgm": fgm or 0,
            "fga": fga or 0,
            "tpm": tpm or 0,
            "tpa": tpa or 0,
            "ftm": ftm or 0,
            "fta": fta or 0,
            "oreb": parse_int(values.get("offensiveRebounds")),
            "dreb": parse_int(values.get("defensiveRebounds")),
            "reb": parse_int(values.get("rebounds")),
            "ast": parse_int(values.get("assists")),
            "tov": parse_int(values.get("turnovers")),
            "stl": parse_int(values.get("steals")),
            "blk": parse_int(values.get("blocks")),
            "pm": parse_int(values.get("plusMinus"), default=None) if values.get("plusMinus") not in {None, "", "--"} else None,
        }
        row["ts"] = true_shooting(row["pts"], row["fga"], row["fta"])
        row["efg"] = effective_fg(row["fgm"], row["tpm"], row["fga"])
        played.append(row)
    return played, inactive


def _usage_for(team: dict) -> None:
    players = team.get("players") or []
    box = team.get("box") or {}
    team_minutes = sum(p["minutes"] for p in players)
    for player in players:
        player["usg"] = usage_rate(
            player["fga"],
            player["fta"],
            player["tov"],
            player["minutes"],
            team_minutes,
            box.get("fga"),
            box.get("fta"),
            box.get("tov"),
        )


def parse_summary(event_id: str, payload: dict, base: dict) -> dict:
    game = dict(base)
    game["id"] = event_id
    header = (payload.get("header") or {}).get("competitions") or [{}]
    header_comp = header[0]
    by_id = {}
    for competitor in header_comp.get("competitors") or []:
        team = competitor.get("team") or {}
        abbr = team.get("abbreviation")
        lines = []
        for item in competitor.get("linescores") or []:
            try:
                lines.append(int(item.get("displayValue")))
            except (TypeError, ValueError):
                continue
        by_id[str(team.get("id"))] = {
            "abbr": abbr,
            "lines": lines,
            "score": _score_value(competitor),
            "winner": bool(competitor.get("winner")),
            "record": _record_summary(competitor),
        }
    box_teams = {str(item.get("team", {}).get("id")): item for item in (payload.get("boxscore") or {}).get("teams") or []}
    player_sides = {
        str(item.get("team", {}).get("id")): item
        for item in (payload.get("boxscore") or {}).get("players") or []
    }
    for side_name in ("home", "away"):
        side = game.get(side_name)
        if not side:
            continue
        extra = by_id.get(side["id"], {})
        if extra.get("score") is not None:
            side["score"] = extra["score"]
        if extra.get("record"):
            side["record"] = extra["record"]
        if "winner" in extra:
            side["winner"] = extra["winner"]
        side["lines"] = extra.get("lines") or []
        raw = box_teams.get(side["id"]) or {}
        stats = _team_stat_map(raw.get("statistics") or [])
        if stats:
            fgm, fga = _count_pair(stats, "fieldGoalsMade-fieldGoalsAttempted")
            tpm, tpa = _count_pair(stats, "threePointFieldGoalsMade-threePointFieldGoalsAttempted")
            ftm, fta = _count_pair(stats, "freeThrowsMade-freeThrowsAttempted")
            tov = parse_int(stats.get("totalTurnovers"), default=None)
            if tov is None:
                tov = parse_int(stats.get("turnovers"), default=None)
            side["box"] = {
                "fgm": fgm,
                "fga": fga,
                "tpm": tpm,
                "tpa": tpa,
                "ftm": ftm,
                "fta": fta,
                "oreb": parse_int(stats.get("offensiveRebounds"), default=None),
                "dreb": parse_int(stats.get("defensiveRebounds"), default=None),
                "tov": tov,
                "ast": parse_int(stats.get("assists"), default=None),
                "paint": parse_int(stats.get("pointsInPaint"), default=None),
                "largest_lead": parse_int(stats.get("largestLead"), default=None),
                "lead_changes": parse_int(stats.get("leadChanges"), default=None),
            }
        played, inactive = _player_rows(player_sides.get(side["id"]) or {})
        side["players"] = played
        side["inactive"] = inactive
    _attach_team_rates(game.get("home"), game.get("away"))
    for side_name in ("home", "away"):
        if game.get(side_name):
            _usage_for(game[side_name])
    lead_values = [
        (game.get(name) or {}).get("box", {}).get("lead_changes")
        for name in ("home", "away")
    ]
    lead_values = [v for v in lead_values if isinstance(v, int)]
    game["lead_changes_espn"] = max(lead_values) if lead_values else None
    game["article"] = _article(payload.get("article") or {})
    game["injuries"] = _injuries(payload.get("injuries") or [])
    game["shots"], game["shot_reject"] = _shots(payload.get("plays") or [], game)
    game["assists"] = _assists(payload.get("plays") or [])
    game["flow"] = _flow(payload.get("plays") or [])
    _anchor_final_margin(game)
    margins = [row["margin"] for row in game["flow"]]
    game["lead_changes_recount"] = count_lead_changes(margins) if margins else None
    game["zones"] = _zones(game["shots"])
    return game


def _article(article: dict) -> dict | None:
    if not article:
        return None
    links = article.get("links") or {}
    web = ((links.get("web") or {}).get("href")) if isinstance(links.get("web"), dict) else None
    return {
        "id": article.get("id"),
        "headline": article.get("headline"),
        "description": (article.get("description") or "").lstrip("— ").strip(),
        "url": web,
        "published": article.get("published"),
        "story": None,
        "quotes": [],
    }


def _injuries(groups: list) -> list[dict]:
    rows = []
    for group in groups:
        team = group.get("team") or {}
        abbr = team.get("abbreviation") or ""
        for item in group.get("injuries") or []:
            athlete = item.get("athlete") or {}
            details = item.get("details") or {}
            rows.append(
                {
                    "team": abbr,
                    "team_zh": zh_name(abbr),
                    "name": athlete.get("displayName") or athlete.get("fullName"),
                    "id": str(athlete.get("id") or ""),
                    "status": item.get("status") or (item.get("type") or {}).get("description"),
                    "detail": details.get("type"),
                    "location": details.get("location"),
                    "return_date": details.get("returnDate"),
                    "updated": item.get("date"),
                }
            )
    return rows


def _shots(plays: list, game: dict) -> tuple[list[dict], int]:
    id_to_abbr = {}
    for side in (game.get("home"), game.get("away")):
        if side:
            id_to_abbr[side["id"]] = side["abbr"]
    kept = []
    rejected = 0
    for play in plays:
        if not play.get("shootingPlay"):
            continue
        coord = play.get("coordinate") or {}
        x, y = coord.get("x"), coord.get("y")
        text = play.get("text") or ""
        foot = FOOT_RE.search(text)
        labeled = int(foot.group(1)) if foot else None
        if not coordinate_matches_label(x, y, labeled):
            rejected += 1
            continue
        points = play.get("pointsAttempted") or 0
        try:
            points = int(points)
        except (TypeError, ValueError):
            points = 0
        if points not in {2, 3}:
            points = 3 if "three" in text.lower() else 2
        team_id = str((play.get("team") or {}).get("id") or "")
        abbr = id_to_abbr.get(team_id, "")
        zone = shot_zone(x, y, points)
        if zone is None:
            rejected += 1
            continue
        made = (play.get("scoreValue") or 0) > 0
        kept.append(
            {
                "x": float(x),
                "y": float(y),
                "made": bool(made),
                "points": points,
                "team": abbr,
                "team_zh": zh_name(abbr),
                "zone": zone,
            }
        )
    return kept, rejected


def _assists(plays: list) -> list[dict]:
    counts: dict[tuple[str, str], int] = {}
    for play in plays:
        text = (play.get("text") or "").strip()
        match = ASSIST_RE.match(text)
        if not match:
            continue
        pair = (match.group("passer").strip(), match.group("scorer").strip())
        counts[pair] = counts.get(pair, 0) + 1
    rows = [
        {"passer": passer, "scorer": scorer, "assists": n}
        for (passer, scorer), n in counts.items()
    ]
    rows.sort(key=lambda row: (-row["assists"], row["passer"], row["scorer"]))
    return rows


def _flow(plays: list) -> list[dict]:
    rows = []
    for play in plays:
        period = (play.get("period") or {}).get("number")
        clock = (play.get("clock") or {}).get("displayValue")
        elapsed = elapsed_seconds(period, clock)
        try:
            home = int(play.get("homeScore"))
            away = int(play.get("awayScore"))
        except (TypeError, ValueError):
            continue
        if elapsed is None:
            continue
        rows.append(
            {
                "elapsed_min": round(elapsed / 60.0, 3),
                "period": int(period),
                "margin": home - away,
                "home": home,
                "away": away,
            }
        )
    rows.sort(key=lambda row: (row["elapsed_min"], row["home"] + row["away"]))
    return rows


def _anchor_final_margin(game: dict) -> None:
    flow = game.get("flow") or []
    home = (game.get("home") or {}).get("score")
    away = (game.get("away") or {}).get("score")
    if not flow or home is None or away is None:
        return
    final_margin = int(home) - int(away)
    if flow[-1]["margin"] == final_margin:
        return
    last_period = max(row["period"] for row in flow)
    end_min = 48.0 if last_period <= 4 else 48.0 + (last_period - 4) * 5.0
    flow.append(
        {
            "elapsed_min": max(end_min, flow[-1]["elapsed_min"]),
            "period": last_period,
            "margin": final_margin,
            "home": int(home),
            "away": int(away),
        }
    )


def _zones(shots: list[dict]) -> dict:
    zones: dict[str, dict[str, dict]] = {}
    for shot in shots:
        team_zones = zones.setdefault(shot["team"], {})
        cell = team_zones.setdefault(shot["zone"], {"fga": 0, "fgm": 0})
        cell["fga"] += 1
        if shot["made"]:
            cell["fgm"] += 1
    return zones


def parse_standings(payload: dict) -> dict[str, dict]:
    found = {}
    for child in payload.get("children") or []:
        conference = child.get("abbreviation") or child.get("name") or ""
        conference_zh = "东部" if "East" in (child.get("name") or "") else "西部" if "West" in (child.get("name") or "") else conference
        for entry in (child.get("standings") or {}).get("entries") or []:
            team = entry.get("team") or {}
            abbr = team.get("abbreviation")
            stats = {item.get("name"): item for item in entry.get("stats") or []}
            if not abbr:
                continue
            found[abbr] = {
                "abbr": abbr,
                "zh": zh_name(abbr),
                "conference": conference_zh,
                "seed": _stat_num(stats.get("playoffSeed")),
                "wins": _stat_num(stats.get("wins")),
                "losses": _stat_num(stats.get("losses")),
                "gb": (stats.get("gamesBehind") or {}).get("displayValue"),
                "win_pct": _stat_num(stats.get("winPercent")),
                "diff": _stat_num(stats.get("pointDifferential")),
            }
    return found


def _stat_num(item: dict | None):
    if not item:
        return None
    value = item.get("value")
    if isinstance(value, (int, float)):
        return value
    return None


def parse_team_season(payload: dict) -> dict | None:
    categories = (((payload.get("results") or {}).get("stats") or {}).get("categories") or [])
    stats = {}
    for category in categories:
        for item in category.get("stats") or []:
            if item.get("name"):
                stats[item["name"]] = item.get("value")
    if "avgPoints" not in stats:
        return None
    fga = stats.get("avgFieldGoalsAttempted")
    fta = stats.get("avgFreeThrowsAttempted")
    tpm = stats.get("avgThreePointFieldGoalsMade")
    fgm = stats.get("avgFieldGoalsMade")
    tpa = stats.get("avgThreePointFieldGoalsAttempted")
    return {
        "games": stats.get("gamesPlayed"),
        "ppg": stats.get("avgPoints"),
        "fga": fga,
        "fta": fta,
        "fgm": fgm,
        "tpm": tpm,
        "tpa": tpa,
        "ts": true_shooting(stats.get("avgPoints"), fga, fta),
        "efg": effective_fg(fgm, tpm, fga),
        "season": ((payload.get("season") or {}).get("displayName")),
    }


def parse_schedule_games(payload: dict) -> list[dict]:
    rows = []
    for event in payload.get("events") or []:
        competition = (event.get("competitions") or [{}])[0]
        status = ((competition.get("status") or {}).get("type") or {})
        competitors = []
        for competitor in competition.get("competitors") or []:
            team = competitor.get("team") or {}
            abbr = team.get("abbreviation") or ""
            competitors.append(
                {
                    "abbr": abbr,
                    "zh": zh_name(abbr),
                    "home": competitor.get("homeAway") == "home",
                    "score": _score_value(competitor),
                    "winner": bool(competitor.get("winner")),
                }
            )
        rows.append(
            {
                "id": str(event.get("id") or ""),
                "tip": event.get("date"),
                "name": event.get("shortName") or event.get("name"),
                "status": status.get("name"),
                "final": status.get("name") in FINAL_STATUSES or bool(status.get("completed")),
                "competitors": competitors,
            }
        )
    return rows


def shot_coordinate_ok(x, y) -> bool:
    return valid_shot_coordinate(x, y)
