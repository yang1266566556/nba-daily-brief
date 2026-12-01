"""Short, sourced notes for every final that is not the cover story."""

from __future__ import annotations

from nba_daily_brief.analyze import _max_deficit
from nba_daily_brief.textutil import margin_of, pct, winner_loser


def slate_notes(bundle: dict) -> list[dict]:
    games = [game for game in bundle.get("games") or [] if game.get("final")]
    featured_id = (bundle.get("judgment") or {}).get("game_id") or bundle.get("featured_id")
    notes = []
    for game in sorted(games, key=lambda item: item.get("tip") or ""):
        featured = game.get("id") == featured_id
        notes.append(_note(game, featured))
    return notes


def _note(game: dict, featured: bool) -> dict:
    away, home = game["away"], game["home"]
    winner, loser = winner_loser(game)
    margin = margin_of(game)
    heading = f"{away.get('zh')} {away.get('score')}–{home.get('score')} {home.get('zh')}"
    if not winner or not loser:
        return {"heading": heading, "body": "这场没有分出可用的胜负。", "featured": featured}
    if featured:
        return {
            "heading": heading,
            "body": "封面和今夜判断写的是这场，这里不重复展开。",
            "featured": True,
        }
    facts = _facts(game, winner, loser, margin)
    return {"heading": heading, "body": "".join(facts[:2]), "featured": False}


def _facts(game: dict, winner: dict, loser: dict, margin: int | None) -> list[str]:
    facts: list[str] = []
    deficit = _max_deficit(game, winner)
    changes = game.get("lead_changes_espn")
    wts = (winner.get("box") or {}).get("ts")
    lts = (loser.get("box") or {}).get("ts")
    gap = None if wts is None or lts is None else abs(wts - lts)
    if deficit is not None and deficit >= 8 and margin is not None:
        facts.append(f"{winner['zh']}曾落后 {int(round(deficit))} 分，终场净胜 {margin} 分。")
    elif changes is not None and changes >= 6 and margin is not None and margin <= 6:
        facts.append(f"领先权交换 {changes} 次，终场只差 {margin} 分。")
    if gap is not None and gap >= 0.06:
        facts.append(f"TS% {pct(wts)} 对 {pct(lts)}，差了 {gap * 100:.1f} 个百分点。")
    elif gap is not None and len(facts) < 2:
        facts.append(f"两队 TS% 是 {pct(wts)} 对 {pct(lts)}。")
    swing = _quarter_swing(winner, loser)
    if swing and len(facts) < 2:
        facts.append(swing)
    scorer = _top_scorer(game)
    if scorer and scorer["pts"] >= 28 and len(facts) < 2:
        ts = f"，TS% {pct(scorer.get('ts'))}" if scorer.get("ts") is not None else ""
        facts.append(
            f"{scorer['name']} 得到 {scorer['pts']} 分{ts}，出手 {scorer['fga']} 次。"
        )
    wefg = (winner.get("box") or {}).get("efg")
    lefg = (loser.get("box") or {}).get("efg")
    if (
        wefg is not None
        and lefg is not None
        and wefg + 0.03 < lefg
        and len(facts) < 2
    ):
        facts.append(f"胜方 eFG% {pct(wefg)}，低于负方的 {pct(lefg)}。")
    if not facts and margin is not None:
        facts.append(f"终场净胜 {margin} 分。公开技术统计没有更稳的第二条事实。")
    return facts


def _quarter_swing(winner: dict, loser: dict) -> str | None:
    best = None
    for index, (left, right) in enumerate(zip(winner.get("lines") or [], loser.get("lines") or []), start=1):
        deficit = right - left
        if deficit < 8:
            continue
        if best is None or deficit > best[0]:
            label = f"第 {index} 节" if index <= 4 else f"加时 {index - 4}"
            best = (deficit, f"{winner['zh']}在{label}以 {left}–{right} 落后 {deficit} 分。")
    return best[1] if best else None


def _top_scorer(game: dict) -> dict | None:
    best = None
    for side in (game.get("home"), game.get("away")):
        if not side:
            continue
        for player in side.get("players") or []:
            points = player.get("pts") or 0
            if best is None or points > best["pts"]:
                best = player
    return best
