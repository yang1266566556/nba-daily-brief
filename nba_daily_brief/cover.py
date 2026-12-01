"""Choose the magazine cover from the night's judgment.

The cover is type, team color, and court geometry. It never asks an image
model for a face or a likeness.
"""

from __future__ import annotations

from nba_daily_brief.analyze import _max_deficit
from nba_daily_brief.textutil import margin_of, winner_loser

# Primary colors used as flat ink. Not a data source.
TEAM_INK = {
    "ATL": "#E03A3E",
    "BOS": "#007A33",
    "BKN": "#FFFFFF",
    "CHA": "#1D1160",
    "CHI": "#CE1141",
    "CLE": "#860038",
    "DAL": "#00538C",
    "DEN": "#0E2240",
    "DET": "#C8102E",
    "GS": "#1D428A",
    "GSW": "#1D428A",
    "HOU": "#CE1141",
    "IND": "#002D62",
    "LAC": "#C8102E",
    "LAL": "#552583",
    "MEM": "#5D76A9",
    "MIA": "#98002E",
    "MIL": "#00471B",
    "MIN": "#0C2340",
    "NO": "#0C2340",
    "NOP": "#0C2340",
    "NY": "#006BB6",
    "NYK": "#006BB6",
    "OKC": "#007AC1",
    "ORL": "#0077C0",
    "PHI": "#006BB6",
    "PHX": "#1D1160",
    "POR": "#E03A3E",
    "SA": "#C4CED4",
    "SAS": "#C4CED4",
    "SAC": "#5A2D81",
    "TOR": "#CE1141",
    "UTA": "#002B5C",
    "UTAH": "#002B5C",
    "WSH": "#002B5C",
    "WAS": "#002B5C",
}

PAPER = "#F3EEE4"
INK = "#141414"
GOLD = "#C6A15B"


def build_cover(bundle: dict) -> dict:
    slate = bundle.get("slate") or ""
    games = [game for game in bundle.get("games") or [] if game.get("final")]
    judgment = bundle.get("judgment") or {}
    game = _cover_game(bundle, games, judgment)
    player = _player_subject(games, judgment) if judgment.get("kind") in {"slate_efficiency", "fallback"} else None
    if player and judgment.get("kind") != "comeback":
        cover = _player_cover(player, slate, len(games))
    elif game:
        cover = _game_cover(game, judgment, slate, len(games))
    else:
        cover = _empty_cover(slate)
    featured_id = (game or {}).get("id") or judgment.get("game_id")
    cover["slate_games"] = _slate_rows(games, featured_id)
    cover["slate_title"] = f"当晚 {len(games)} 场" if games else ""
    cover["alt"] = _alt(cover)
    return cover


def _cover_game(bundle: dict, games: list[dict], judgment: dict) -> dict | None:
    wanted = judgment.get("game_id") or bundle.get("featured_id")
    for game in games:
        if game.get("id") == wanted:
            return game
    return games[0] if games else None


def _player_subject(games: list[dict], judgment: dict) -> dict | None:
    """A player cover only when the night's judgment is not already a single game."""
    best = None
    for game in games:
        for side_name in ("home", "away"):
            side = game.get(side_name) or {}
            other = game.get("away") if side_name == "home" else game.get("home")
            for player in side.get("players") or []:
                if (player.get("pts") or 0) < 40:
                    continue
                if (player.get("minutes") or 0) < 28 or (player.get("fga") or 0) < 12:
                    continue
                if best is None or player["pts"] > best["pts"]:
                    best = {
                        "name": player["name"],
                        "pts": player["pts"],
                        "ts": player.get("ts"),
                        "team": side.get("zh") or side.get("abbr"),
                        "abbr": side.get("abbr"),
                        "opponent": (other or {}).get("zh"),
                        "score": f"{side.get('score')}–{(other or {}).get('score')}",
                    }
    if judgment.get("kind") == "fallback" and (best is None or best["pts"] < 40):
        return None
    return best


def _game_cover(game: dict, judgment: dict, slate: str, n_games: int) -> dict:
    winner, loser = winner_loser(game)
    margin = margin_of(game)
    deficit = _max_deficit(game, winner) if winner else None
    kind = judgment.get("kind")
    home, away = game["home"], game["away"]
    away_ink = TEAM_INK.get(away.get("abbr") or "", GOLD)
    home_ink = TEAM_INK.get(home.get("abbr") or "", GOLD)
    if kind == "comeback" and deficit is not None and deficit >= 8:
        hero = str(int(round(deficit)))
        unit = "分的洞"
        deck = f"终场只赢 {margin} 分"
        title = f"{hero}分的洞"
        dek = (
            f"{winner['zh']}曾落后 {hero} 分，终场 {winner['score']}–{loser['score']} 赢下{loser['zh']}。"
            "封面上下两队对等，底下是同夜全部终场。"
        )
        kicker = "焦点战"
    elif kind in {"efficiency_gap", "close_efficiency"} and winner and loser:
        wts = (winner.get("box") or {}).get("ts")
        lts = (loser.get("box") or {}).get("ts")
        gap = None if wts is None or lts is None else abs(wts - lts) * 100
        hero = f"{gap:.0f}" if gap is not None else str(winner.get("score"))
        unit = "个百分点" if gap is not None else "分"
        deck = f"{winner['zh']} {winner.get('score')}–{loser.get('score')} {loser['zh']}"
        title = "效率分开的那一场" if gap is not None else f"{winner['zh']}赢下终场"
        dek = f"{deck}。真实命中率相差 {gap:.1f} 个百分点。" if gap is not None else deck
        kicker = "焦点战"
    elif kind == "volatile_close" and margin is not None:
        changes = game.get("lead_changes_espn")
        hero = str(changes if changes is not None else margin)
        unit = "次易手" if changes is not None else "分的终场"
        deck = f"终场只差 {margin} 分"
        title = "领先权换了好几次"
        dek = f"终场差距 {margin} 分。领先权交换了 {changes} 次。" if changes is not None else deck
        kicker = "焦点战"
    elif kind == "possession_win" and winner and loser:
        hero = str(margin if margin is not None else winner.get("score"))
        unit = "分，不是射术"
        deck = f"{winner['zh']}的有效命中率更低，还是赢了"
        title = "赢在球权上"
        dek = f"{winner['zh']} {winner.get('score')}–{loser.get('score')} {loser['zh']}。投篮效率不是这场的胜负手。"
        kicker = "焦点战"
    elif kind == "slate_efficiency":
        hero = str(n_games)
        unit = "场终场"
        deck = "这一晚更常见的是效率差"
        title = "效率之夜"
        dek = judgment.get("headline") or deck
        kicker = "这一晚"
    else:
        hero = str((winner or home).get("score") or "")
        unit = (winner or home).get("zh") or "终场"
        deck = judgment.get("headline") or ""
        title = f"{(winner or home).get('zh', '终场')}的这一场"
        dek = deck
        kicker = "焦点战"
    return _poster(
        mode="game",
        slate=slate,
        kicker=kicker,
        hero=hero,
        unit=unit,
        deck=deck,
        issue_title=title,
        dek=dek,
        n_games=n_games,
        accent=home_ink,
        second=away_ink,
        away_zh=away.get("zh") or "",
        away_score=str(away.get("score") if away.get("score") is not None else ""),
        away_ink=away_ink,
        away_on=_on_ink(away_ink),
        home_zh=home.get("zh") or "",
        home_score=str(home.get("score") if home.get("score") is not None else ""),
        home_ink=home_ink,
        home_on=_on_ink(home_ink),
        winner_side="home" if winner and winner.get("abbr") == home.get("abbr") else "away",
        subject_name="",
    )


def _player_cover(player: dict, slate: str, n_games: int) -> dict:
    accent = TEAM_INK.get(player.get("abbr") or "", GOLD)
    return _poster(
        mode="player",
        slate=slate,
        kicker="当日最佳",
        hero=str(player["pts"]),
        unit="分",
        deck=f"{player['team']}对{player.get('opponent') or '对手'} {player.get('score') or ''}".strip(),
        issue_title=player["name"],
        dek=f"{player['name']}得到 {player['pts']} 分。封面只有名字和这个数字，没有肖像。",
        n_games=n_games,
        accent=accent,
        second=PAPER,
        away_zh="",
        away_score="",
        home_zh=player.get("team") or "",
        home_score=str(player["pts"]),
        winner_side="home",
        subject_name=player["name"],
    )


def _empty_cover(slate: str) -> dict:
    day = slate[-2:] if len(slate) >= 2 else slate
    return _poster(
        mode="empty",
        slate=slate,
        kicker="无终场",
        hero=day,
        unit="没有终场",
        deck="公开赛程里这一天没有已结束的比赛",
        issue_title="今天没有终场",
        dek="这一天没有已结束的比赛。封面照样出，里面只留赛程。",
        n_games=0,
        accent=GOLD,
        second=PAPER,
        away_zh="",
        away_score="",
        home_zh="",
        home_score="",
        winner_side="",
        subject_name="",
    )


def _slate_rows(games: list[dict], featured_id: str | None) -> list[dict]:
    rows = []
    for game in sorted(games, key=lambda item: item.get("tip") or ""):
        away, home = game.get("away") or {}, game.get("home") or {}
        if away.get("score") is None or home.get("score") is None:
            continue
        rows.append(
            {
                "away_zh": away.get("zh") or away.get("abbr") or "",
                "away_score": str(away.get("score")),
                "away_ink": TEAM_INK.get(away.get("abbr") or "", GOLD),
                "home_zh": home.get("zh") or home.get("abbr") or "",
                "home_score": str(home.get("score")),
                "home_ink": TEAM_INK.get(home.get("abbr") or "", GOLD),
                "featured": bool(featured_id and game.get("id") == featured_id),
            }
        )
    return rows


def _on_ink(color: str) -> str:
    text = color.lstrip("#")
    if len(text) != 6:
        return PAPER
    red, green, blue = int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return INK if luminance > 170 else PAPER


def _poster(**fields) -> dict:
    fields.update(
        {
            "masthead": "NBA 画报",
            "date_display": (fields.get("slate") or "").replace("-", "."),
            "ink": INK,
            "paper": PAPER,
            "gold": GOLD,
        }
    )
    return fields


def _alt(cover: dict) -> str:
    if cover["mode"] == "player":
        return f"{cover['date_display']} 画报封面：{cover['subject_name']} {cover['hero']} 分。没有肖像。"
    if cover["mode"] == "empty":
        return f"{cover['date_display']} 画报封面：这一天没有终场。"
    n = len(cover.get("slate_games") or [])
    return (
        f"{cover['date_display']} 画报封面：{cover['away_zh']} {cover['away_score']}，"
        f"{cover['home_zh']} {cover['home_score']}。{cover['hero']}{cover['unit']}。"
        f"同夜 {n} 场终场都在封面上。"
    )
