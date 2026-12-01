"""Formatting helpers for the Chinese brief."""

from __future__ import annotations


def pct(value, digits: int = 1) -> str:
    if value is None:
        return "—"
    return f"{100 * value:.{digits}f}%"


def pp(delta, digits: int = 1) -> str:
    if delta is None:
        return "—"
    return f"{100 * delta:+.{digits}f} 个百分点"


def num(value, digits: int = 1) -> str:
    if value is None:
        return "—"
    if isinstance(value, int) or (isinstance(value, float) and value.is_integer() and digits == 0):
        return str(int(value))
    return f"{value:.{digits}f}"


def result_phrase(game: dict) -> str:
    home = game["home"]
    away = game["away"]
    if home.get("winner"):
        return f"{home['zh']}以 {home.get('score')}–{away.get('score')} 击败{away['zh']}"
    if away.get("winner"):
        return f"{away['zh']}以 {away.get('score')}–{home.get('score')} 击败{home['zh']}"
    return f"{away['zh']} {away.get('score')}–{home.get('score')} {home['zh']}"


def margin_of(game: dict) -> int | None:
    home = (game.get("home") or {}).get("score")
    away = (game.get("away") or {}).get("score")
    if home is None or away is None:
        return None
    return abs(int(home) - int(away))


def winner_loser(game: dict) -> tuple[dict | None, dict | None]:
    home = game.get("home") or {}
    away = game.get("away") or {}
    if home.get("winner") and not away.get("winner"):
        return home, away
    if away.get("winner") and not home.get("winner"):
        return away, home
    home_score, away_score = home.get("score"), away.get("score")
    if home_score is None or away_score is None or home_score == away_score:
        return None, None
    if home_score > away_score:
        return home, away
    return away, home
