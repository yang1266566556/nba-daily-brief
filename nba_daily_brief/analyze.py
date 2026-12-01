"""Choose the night's judgment, the overlooked note, and the figure menu.

Every sentence is filled from parsed numbers. Thresholds are explicit so a
one-game sample is not written up as a stable trait.
"""

from __future__ import annotations

from nba_daily_brief.metrics import ZONE_ORDER, median
from nba_daily_brief.textutil import margin_of, num, pct, pp, result_phrase, winner_loser

FIGURE_PRIORITY = [
    "shot_hotspot",
    "zone_efficiency",
    "lead_tracker",
    "four_factors",
    "usage_ts",
    "quarter_heat",
    "point_diff",
    "assist_links",
    "minutes_load",
    "ortg_drtg",
    "standings",
    "player_heat",
    "correlation",
]
MAX_FIGURES = 8

FIGURE_TITLES = {
    "shot_hotspot": "投篮热区",
    "zone_efficiency": "区域效率对照",
    "lead_tracker": "分差走势",
    "four_factors": "四要素",
    "usage_ts": "使用率与真实命中率",
    "quarter_heat": "分节得分",
    "point_diff": "终场分差",
    "assist_links": "助攻连接",
    "minutes_load": "出场时间",
    "ortg_drtg": "单场攻防评分",
    "standings": "胜率位置",
    "player_heat": "球员技术热图",
    "correlation": "球队技术相关",
}


def finals(games: list[dict]) -> list[dict]:
    return [
        game
        for game in games
        if game.get("final") and game.get("home") and game.get("away") and game["home"].get("score") is not None
    ]


def choose_featured(games: list[dict]) -> dict | None:
    done = finals(games)
    blazers = [game for game in done if game.get("blazers")]
    if blazers:
        return blazers[0]
    if not done:
        return None

    def key(game: dict):
        margin = margin_of(game) or 99
        changes = game.get("lead_changes_espn") or 0
        return (margin, -changes)

    return min(done, key=key)


def choose_flow(games: list[dict], featured: dict | None) -> dict | None:
    def drama(game: dict):
        return (game.get("lead_changes_espn") or 0, -(margin_of(game) or 99))

    if featured and featured.get("flow"):
        margin = margin_of(featured) or 99
        changes = featured.get("lead_changes_espn") or 0
        if margin <= 8 or changes >= 6:
            return featured
    options = [game for game in finals(games) if game.get("flow")]
    if not options:
        return None
    return max(options, key=drama)


def night_context(games: list[dict]) -> dict:
    rates = {"ts": [], "efg": [], "tov_pct": [], "orb_pct": [], "ftr": [], "ortg": [], "drtg": []}
    for game in finals(games):
        for side_name in ("home", "away"):
            box = (game.get(side_name) or {}).get("box") or {}
            for key in rates:
                if box.get(key) is not None:
                    rates[key].append(box[key])
    return {f"{key}_median": median(values) for key, values in rates.items()} | {
        "teams": len(rates["ts"])
    }


def build_judgment(games: list[dict], featured: dict | None) -> dict:
    done = finals(games)
    if not done:
        return {
            "kind": "none",
            "game_id": None,
            "headline": "没有已结束的比赛可供判断。",
            "observation": "记分板上没有终场比分。",
            "interpretation": "在终场之前，效率差不能被写成结论。",
            "boundary": "未结束的比分不进入后文的效率表。",
            "evidence": [],
        }
    candidates = []
    for game in done:
        candidates.extend(_game_candidates(game))
    slate = _slate_candidate(done)
    if slate:
        candidates.append(slate)
    if not candidates:
        game = max(done, key=lambda item: margin_of(item) or 0)
        return _fallback(game, done)
    best = max(candidates, key=lambda item: item["score"])
    if featured and best.get("game_id") != featured.get("id"):
        featured_options = [item for item in candidates if item.get("game_id") == featured.get("id")]
        if featured_options and best["score"] - max(item["score"] for item in featured_options) < 4:
            best = max(featured_options, key=lambda item: item["score"])
    best["boundary"] = (
        "这是这一晚的描述，不是球员或球队的稳定能力。"
        "真实命中率和四要素在单场里波动很大，后文不再把它们说成趋势。"
    )
    return best


def _rates(team: dict) -> dict:
    return (team or {}).get("box") or {}


def _game_candidates(game: dict) -> list[dict]:
    home, away = game["home"], game["away"]
    winner, loser = winner_loser(game)
    if not winner or not loser:
        return []
    wbox, lbox = _rates(winner), _rates(loser)
    margin = margin_of(game) or 0
    changes = game.get("lead_changes_espn")
    ts_gap = None
    if wbox.get("ts") is not None and lbox.get("ts") is not None:
        ts_gap = abs(wbox["ts"] - lbox["ts"])
    out = []
    efg_gap = None
    if wbox.get("efg") is not None and lbox.get("efg") is not None:
        efg_gap = abs(wbox["efg"] - lbox["efg"])
    deficit = _max_deficit(game, winner)
    if deficit is not None and deficit >= 8 and margin <= 6:
        out.append(_comeback(game, winner, loser, margin, deficit, ts_gap, efg_gap))
    if (
        margin <= 4
        and changes is not None
        and changes >= 8
        and (ts_gap is None or ts_gap < 0.04)
        and (efg_gap is None or efg_gap < 0.04)
    ):
        out.append(_volatile_close(game, winner, loser, margin, changes, ts_gap))
    elif margin <= 5 and ts_gap is not None and ts_gap >= 0.06:
        out.append(_close_efficiency(game, winner, loser, margin, changes, ts_gap))
    if ts_gap is not None and ts_gap >= 0.06 and margin >= 8 and wbox.get("ts", 0) > lbox.get("ts", 0):
        out.append(_efficiency(game, winner, loser, margin, ts_gap))
    if (
        wbox.get("efg") is not None
        and lbox.get("efg") is not None
        and wbox["efg"] + 0.03 < lbox["efg"]
        and margin >= 1
    ):
        note = _possession(game, winner, loser, margin)
        if note:
            out.append(note)
    return out


def _max_deficit(game: dict, winner: dict) -> float | None:
    margins = [row["margin"] for row in game.get("flow") or []]
    if not margins:
        return None
    if winner is game.get("home") or winner.get("abbr") == (game.get("home") or {}).get("abbr"):
        return float(-min(margins))
    return float(max(margins))


def _comeback(game, winner, loser, margin, deficit, ts_gap, efg_gap) -> dict:
    efficiency = ""
    if efg_gap is not None and efg_gap >= 0.05:
        efficiency = "有效命中率并不接近，所以小分差不是两队射术相同的证据。"
    return {
        "kind": "comeback",
        "game_id": game["id"],
        "score": 78 + deficit - margin,
        "headline": f"{result_phrase(game)}。{winner['zh']}一度落后 {int(round(deficit))} 分，终场只赢 {margin} 分。",
        "observation": (
            f"观察。逐回合比分里，{winner['zh']}最多落后 {int(round(deficit))} 分，终场净胜 {margin} 分。"
            f"TS% 是 {pct(_rates(winner).get('ts'))} 对 {pct(_rates(loser).get('ts'))}，"
            f"eFG% 是 {pct(_rates(winner).get('efg'))} 对 {pct(_rates(loser).get('efg'))}。"
        ),
        "interpretation": (
            "解释。终场接近，过程不是均势。后段把两位数的落后追了回来，这一场的结果是在那里改变的。"
            + efficiency
            + "一次追分不是稳定的逆转能力。"
        ),
        "evidence": _evidence(game, winner, loser, game.get("lead_changes_espn")),
    }


def _volatile_close(game, winner, loser, margin, changes, ts_gap) -> dict:
    wts, lts = _rates(winner).get("ts"), _rates(loser).get("ts")
    gap_text = f"两队真实命中率相差 {pp(ts_gap)}。" if ts_gap is not None else "有一侧缺少出手，真实命中率算不出差距。"
    recount = game.get("lead_changes_recount")
    recount_text = ""
    if recount is not None and recount != changes:
        recount_text = f" 按逐回合比分重数，领先方交换了 {recount} 次，和 ESPN 汇总的 {changes} 次不是同一口径。"
    return {
        "kind": "volatile_close",
        "game_id": game["id"],
        "score": 70 + (changes or 0) - margin * 2,
        "headline": f"{result_phrase(game)}，终场只差 {margin} 分，领先权却交换了 {changes} 次。",
        "observation": (
            f"观察。{result_phrase(game)}。ESPN 的领先变化次数是 {changes}。{gap_text}"
            f"胜方 TS% 为 {pct(wts)}，负方为 {pct(lts)}。"
            f"{recount_text}"
        ),
        "interpretation": (
            "解释。效率接近，分差又小于一次普通的多回合得分，因此这一场更像终段回合的执行，"
            "而不是整场射术被一边拉开。这个解释只在「效率接近、领先反复变化」时使用。"
        ),
        "evidence": _evidence(game, winner, loser, changes),
    }


def _close_efficiency(game, winner, loser, margin, changes, ts_gap) -> dict:
    return {
        "kind": "close_efficiency",
        "game_id": game["id"],
        "score": 62 + ts_gap * 100 - margin,
        "headline": f"{result_phrase(game)}。比分接近，但真实命中率已经分开 {pp(ts_gap)}。",
        "observation": (
            f"观察。终场分差 {margin} 分"
            + (f"，ESPN 记录领先变化 {changes} 次。" if changes is not None else "。")
            + f"胜方 TS% {pct(_rates(winner).get('ts'))}，负方 {pct(_rates(loser).get('ts'))}。"
        ),
        "interpretation": (
            "解释。小分差不等于两队打得一样。这里的差距和投篮效率同向，"
            "所以不能把这场写成纯粹的末段偶然。单场仍可能被罚球和出手次数带着走。"
        ),
        "evidence": _evidence(game, winner, loser, changes),
    }


def _efficiency(game, winner, loser, margin, ts_gap) -> dict:
    wefg, lefg = _rates(winner).get("efg"), _rates(loser).get("efg")
    same_direction = wefg is not None and lefg is not None and wefg > lefg
    direction = "有效命中率与真实命中率同向。" if same_direction else "有效命中率并没有完全同向，解释要收着。"
    return {
        "kind": "efficiency_gap",
        "game_id": game["id"],
        "score": 48 + ts_gap * 100 + margin / 4,
        "headline": f"{result_phrase(game)}，分差和真实命中率是对齐的。",
        "observation": (
            f"观察。净胜 {margin} 分。胜方 TS% {pct(_rates(winner).get('ts'))}，"
            f"负方 {pct(_rates(loser).get('ts'))}，相差 {pp(ts_gap)}。"
            f"eFG% 分别为 {pct(wefg)} 和 {pct(lefg)}。{direction}"
        ),
        "interpretation": (
            "解释。在这场的估算回合里，得分效率和记分板上的分差指向同一侧。"
            "这不证明赢球只靠投篮，只说明这一晚这一场，效率差已经大到不能忽略。"
        ),
        "evidence": _evidence(game, winner, loser, game.get("lead_changes_espn")),
    }


def _possession(game, winner, loser, margin) -> dict | None:
    wbox, lbox = _rates(winner), _rates(loser)
    advantages = []
    if wbox.get("tov_pct") is not None and lbox.get("tov_pct") is not None:
        gap = lbox["tov_pct"] - wbox["tov_pct"]
        if gap >= 0.03:
            advantages.append(("失误率", gap, f"胜方 TOV% {pct(wbox['tov_pct'])}，负方 {pct(lbox['tov_pct'])}"))
    if wbox.get("orb_pct") is not None and lbox.get("orb_pct") is not None:
        gap = wbox["orb_pct"] - lbox["orb_pct"]
        if gap >= 0.05:
            advantages.append(("进攻篮板率", gap, f"胜方 ORB% {pct(wbox['orb_pct'])}，负方 {pct(lbox['orb_pct'])}"))
    if wbox.get("ftr") is not None and lbox.get("ftr") is not None:
        gap = wbox["ftr"] - lbox["ftr"]
        if gap >= 0.08:
            advantages.append(("罚球率", gap, f"胜方 FTA/FGA {pct(wbox['ftr'])}，负方 {pct(lbox['ftr'])}"))
    if not advantages:
        return None
    advantages.sort(key=lambda item: item[1], reverse=True)
    name, _, detail = advantages[0]
    return {
        "kind": "possession_win",
        "game_id": game["id"],
        "score": 58 + margin + advantages[0][1] * 20,
        "headline": f"{result_phrase(game)}，但胜方的有效命中率更低。",
        "observation": (
            f"观察。胜方 eFG% {pct(wbox.get('efg'))}，负方 {pct(lbox.get('efg'))}，"
            f"净胜仍有 {margin} 分。能对上的非投篮优势在{name}：{detail}。"
        ),
        "interpretation": (
            f"解释。这场赢球和投篮效率不同向，{name}提供了另一条说得通的路径。"
            "一条路径不是风格定论，回合估算本身也有误差。"
        ),
        "evidence": _evidence(game, winner, loser, game.get("lead_changes_espn")),
    }


def _slate_candidate(games: list[dict]) -> dict | None:
    aligned = []
    for game in games:
        winner, loser = winner_loser(game)
        if not winner or not loser:
            continue
        wts, lts = _rates(winner).get("ts"), _rates(loser).get("ts")
        if wts is None or lts is None:
            continue
        if wts - lts >= 0.05 and (margin_of(game) or 0) >= 10:
            aligned.append(game)
    if len(aligned) < 3:
        return None
    closest = min(games, key=lambda game: margin_of(game) or 99)
    return {
        "kind": "slate_efficiency",
        "game_id": None,
        "score": 36 + len(aligned) * 4,
        "headline": f"{len(games)} 场里有 {len(aligned)} 场是两位数分差，并且胜方真实命中率至少高出 5 个百分点。",
        "observation": (
            f"观察。满足这个条件的比赛有 {len(aligned)} 场。"
            f"最接近的终场是{result_phrase(closest)}，分差 {margin_of(closest)} 分。"
        ),
        "interpretation": (
            "解释。这一晚更常见的终场形态是效率差，而不是一直胶着。"
            "「更常见」只描述这几场的方向，不表示每场都是同一个原因。"
        ),
        "evidence": [f"{result_phrase(game)}，分差 {margin_of(game)} 分。" for game in aligned],
    }


def _fallback(game: dict, games: list[dict]) -> dict:
    return {
        "kind": "fallback",
        "game_id": game["id"],
        "score": 1,
        "headline": f"这一晚没有同时跨过效率差和分差门槛的比赛。最悬殊的终场是{result_phrase(game)}。",
        "observation": (
            f"观察。已结束 {len(games)} 场。最大净胜分是 {margin_of(game)} 分。"
            "没有任何一场同时满足预先写下的判断门槛。"
        ),
        "interpretation": "解释。门槛没到，就不补一个机制故事。",
        "boundary": "下面的表仍然列出能算出来的效率，供对照，不另作因果。",
        "evidence": [f"{result_phrase(game)}。"],
    }


def _evidence(game, winner, loser, changes) -> list[str]:
    rows = [
        f"比分：{result_phrase(game)}。",
        f"TS%：{winner['zh']} {pct(_rates(winner).get('ts'))}，{loser['zh']} {pct(_rates(loser).get('ts'))}。",
        f"eFG%：{winner['zh']} {pct(_rates(winner).get('efg'))}，{loser['zh']} {pct(_rates(loser).get('efg'))}。",
    ]
    if changes is not None:
        rows.append(f"ESPN 领先变化次数：{changes}。")
    wbox, lbox = _rates(winner), _rates(loser)
    if wbox.get("ortg") is not None and wbox.get("drtg") is not None:
        rows.append(
            f"估算百回合得分：{winner['zh']}进攻 {num(wbox['ortg'])} / 防守 {num(wbox['drtg'])}，"
            f"{loser['zh']}进攻 {num(lbox.get('ortg'))} / 防守 {num(lbox.get('drtg'))}。"
            "攻防评分用两队估算回合的平均值，不是官方 tracking。"
        )
    return rows


def overlooked_notes(games: list[dict], judgment: dict) -> list[dict]:
    notes = []
    for game in finals(games):
        notes.extend(_quarter_notes(game))
        notes.extend(_bench_notes(game))
        notes.extend(_low_usage_notes(game))
        if judgment.get("kind") != "possession_win" or judgment.get("game_id") != game["id"]:
            extra = _possession_note(game)
            if extra:
                notes.append(extra)
        notes.extend(_three_point_notes(game))
    notes = [note for note in notes if not _same_story(note, judgment)]
    notes.sort(key=lambda note: note["score"], reverse=True)
    chosen = []
    kinds = set()
    for note in notes:
        if note["kind"] in kinds:
            continue
        chosen.append(note)
        kinds.add(note["kind"])
        if len(chosen) == 2:
            break
    return chosen


def _same_story(note: dict, judgment: dict) -> bool:
    return note["kind"] == judgment.get("kind") and note.get("game_id") == judgment.get("game_id")


def _quarter_notes(game: dict) -> list[dict]:
    winner, loser = winner_loser(game)
    if not winner or not loser:
        return []
    wlines, llines = winner.get("lines") or [], loser.get("lines") or []
    margin = margin_of(game) or 0
    if margin > 12:
        return []
    found = []
    for index, (left, right) in enumerate(zip(wlines, llines), start=1):
        deficit = right - left
        if deficit < 8:
            continue
        label = f"第 {index} 节" if index <= 4 else f"加时 {index - 4}"
        found.append(
            {
                "kind": "quarter_hole",
                "game_id": game["id"],
                "score": deficit + 10,
                "text": (
                    f"{result_phrase(game)}，但{winner['zh']}在{label}以 {left}–{right} 落后 {deficit} 分，"
                    f"大于全场净胜的 {margin} 分。一节的样本更短，只能说明赢球并不等于每节都占优。"
                ),
            }
        )
    if not found:
        return []
    return [max(found, key=lambda note: note["score"])]


def _bench_notes(game: dict) -> list[dict]:
    winner, _loser = winner_loser(game)
    notes = []
    for side in (game.get("home"), game.get("away")):
        if not side:
            continue
        for player in side.get("players") or []:
            if player.get("starter") or player.get("minutes", 0) < 20 or player.get("pts", 0) < 25:
                continue
            if player.get("fga", 0) < 12:
                continue
            notes.append(
                {
                    "kind": "bench_scorer",
                    "game_id": game["id"],
                    "score": player["pts"],
                    "text": (
                        f"{side['zh']}的 {player['name']} 在 box score 里不是首发，出场 {num(player['minutes'], 0)} 分钟，"
                        f"得到 {player['pts']} 分，TS% {pct(player.get('ts'))}"
                        f"（投篮 {player['fga']} 次，罚球 {player['fta']} 次），使用率 {pct(player.get('usg'))}。"
                        "这只记录这一场的角色和效率，不能单独说明轮换已经改变。"
                        + (f" 这场赛后综述：{game['article']['url']}" if (game.get("article") or {}).get("url") else "")
                    ),
                }
            )
    return notes


def _low_usage_notes(game: dict) -> list[dict]:
    notes = []
    for side in (game.get("home"), game.get("away")):
        if not side:
            continue
        for player in side.get("players") or []:
            usg, ts = player.get("usg"), player.get("ts")
            if usg is None or ts is None:
                continue
            if usg > 0.18 or ts < 0.68 or player.get("fga", 0) < 8 or player.get("minutes", 0) < 16:
                continue
            notes.append(
                {
                    "kind": "low_usage",
                    "game_id": game["id"],
                    "score": ts * 100,
                    "text": (
                        f"{side['zh']}的 {player['name']} 使用率只有 {pct(usg)}，TS% 为 {pct(ts)}，"
                        f"出手 {player['fga']} 次，出场 {num(player['minutes'], 0)} 分钟。"
                        "低使用率上的高命中很不稳定，这里只把它当作没有进入主叙事的一场效率，而不是被埋没的核心。"
                    ),
                }
            )
    return notes


def _possession_note(game: dict) -> dict | None:
    winner, loser = winner_loser(game)
    if not winner or not loser:
        return None
    built = next((item for item in _game_candidates(game) if item["kind"] == "possession_win"), None)
    if not built:
        return None
    return {
        "kind": "possession_win",
        "game_id": game["id"],
        "score": built["score"] - 20,
        "text": built["observation"] + built["interpretation"],
    }


def _three_point_notes(game: dict) -> list[dict]:
    notes = []
    for side in (game.get("home"), game.get("away")):
        if not side or not side.get("box"):
            continue
        box = side["box"]
        if box.get("tpa_rate") is None or box.get("three_pct") is None or (box.get("fga") or 0) < 40:
            continue
        if box["tpa_rate"] < 0.42 or box["three_pct"] > 0.32:
            continue
        zones = (game.get("zones") or {}).get(side["abbr"], {})
        ra = zones.get("限制区") or {}
        ra_fg = (ra["fgm"] / ra["fga"]) if ra.get("fga", 0) >= 10 else None
        if ra_fg is None or ra_fg < 0.62:
            continue
        notes.append(
            {
                "kind": "shot_mix",
                "game_id": game["id"],
                "score": 40 + box["tpa_rate"] * 20,
                "text": (
                    f"{side['zh']}有 {pct(box['tpa_rate'])} 的出手来自三分，三分命中率只有 {pct(box['three_pct'])}"
                    f"（{box.get('tpm')} / {box.get('tpa')}）。限制区是 {ra['fgm']} / {ra['fga']}，命中率 {pct(ra_fg)}。"
                    "出手结构和这些出手的命中不是一回事：三分占得多，并不等于三分打得好。"
                ),
            }
        )
    return notes


def choose_figures(games: list[dict], featured: dict | None, flow: dict | None, standings: dict) -> list[str]:
    selected = []
    for figure_id in FIGURE_PRIORITY:
        if _figure_available(figure_id, games, featured, flow, standings, selected):
            selected.append(figure_id)
        if len(selected) >= MAX_FIGURES:
            break
    return selected


def _figure_available(figure_id, games, featured, flow, standings, selected) -> bool:
    done = finals(games)
    if figure_id == "shot_hotspot":
        return bool(featured and len(featured.get("shots") or []) >= 20)
    if figure_id == "zone_efficiency":
        return bool(featured and _zone_rows(done, featured))
    if figure_id == "lead_tracker":
        return bool(flow and len(flow.get("flow") or []) >= 20)
    if figure_id == "four_factors":
        return bool(featured and _both_boxes(featured))
    if figure_id == "usage_ts":
        return len(_rotation_players(done)) >= 8
    if figure_id == "quarter_heat":
        return any((game.get("home") or {}).get("lines") for game in done)
    if figure_id == "point_diff":
        return len(done) >= 1
    if figure_id == "assist_links":
        pairs = [row for row in (featured or {}).get("assists") or [] if row["assists"] >= 1]
        return sum(row["assists"] for row in pairs) >= 8 and len(pairs) >= 4
    if figure_id == "minutes_load":
        players = (featured or {}).get("home", {})
        side = _featured_side(featured)
        return bool(side and sum(1 for p in side.get("players") or [] if p.get("minutes", 0) > 0) >= 5)
    if figure_id == "ortg_drtg":
        return sum(1 for game in done for name in ("home", "away") if ((game.get(name) or {}).get("box") or {}).get("ortg") is not None) >= 4
    if figure_id == "standings":
        return sum(1 for game in done for name in ("home", "away") if (game.get(name) or {}).get("abbr") in standings) >= 4
    if figure_id == "player_heat":
        side = _featured_side(featured)
        return bool(side and sum(1 for p in side.get("players") or [] if p.get("minutes", 0) >= 16) >= 8)
    if figure_id == "correlation":
        # A rich shooting night already has clearer charts. Correlation is the
        # fallback high-order view when coordinates are missing.
        if "shot_hotspot" in selected or (featured and len(featured.get("shots") or []) >= 20):
            return False
        return _team_rows(done).__len__() >= 16
    return False


def _both_boxes(game: dict) -> bool:
    return bool((game.get("home") or {}).get("box") and (game.get("away") or {}).get("box"))


def _featured_side(game: dict | None) -> dict | None:
    if not game:
        return None
    for side in (game.get("home"), game.get("away")):
        if side and side.get("abbr") == "POR":
            return side
    return game.get("home")


def _rotation_players(games: list[dict]) -> list[dict]:
    rows = []
    for game in games:
        for side in (game.get("home"), game.get("away")):
            if not side:
                continue
            for player in side.get("players") or []:
                if player.get("minutes", 0) < 12:
                    continue
                if (player.get("fga") or 0) + (player.get("fta") or 0) <= 0:
                    continue
                if player.get("ts") is None or player.get("usg") is None:
                    continue
                rows.append(player)
    return rows


def _team_rows(games: list[dict]) -> list[dict]:
    rows = []
    for game in games:
        margin = (game["home"].get("score") or 0) - (game["away"].get("score") or 0)
        for side, sign in ((game["home"], 1), (game["away"], -1)):
            box = side.get("box") or {}
            if box.get("efg") is None:
                continue
            rows.append({"margin": sign * margin, **box, "abbr": side["abbr"]})
    return rows


def _zone_rows(games: list[dict], featured: dict) -> list[dict]:
    pool = {zone: {"fga": 0, "fgm": 0} for zone in ZONE_ORDER}
    for game in games:
        if game["id"] == featured["id"]:
            continue
        for team_zones in (game.get("zones") or {}).values():
            for zone, cell in team_zones.items():
                if zone in pool:
                    pool[zone]["fga"] += cell["fga"]
                    pool[zone]["fgm"] += cell["fgm"]
    if sum(cell["fga"] for cell in pool.values()) < 30:
        return []
    rows = []
    for side in (featured.get("home"), featured.get("away")):
        if not side:
            continue
        zones = (featured.get("zones") or {}).get(side["abbr"], {})
        for zone in ZONE_ORDER:
            cell = zones.get(zone) or {"fga": 0, "fgm": 0}
            base = pool[zone]
            if cell["fga"] < 8 or base["fga"] < 10:
                continue
            team_fg = cell["fgm"] / cell["fga"]
            base_fg = base["fgm"] / base["fga"]
            rows.append(
                {
                    "team": side["zh"],
                    "zone": zone,
                    "fga": cell["fga"],
                    "fgm": cell["fgm"],
                    "fg": team_fg,
                    "baseline_fg": base_fg,
                    "diff_pp": (team_fg - base_fg) * 100,
                    "baseline_fga": base["fga"],
                }
            )
    return rows


def figure_skip_reasons(games, featured, flow, standings, selected) -> list[str]:
    reasons = []
    for figure_id in FIGURE_PRIORITY:
        if figure_id in selected:
            continue
        if figure_id == "correlation" and (
            "shot_hotspot" in selected or (featured and len(featured.get("shots") or []) >= 20)
        ):
            reasons.append("球队技术相关：已有投篮坐标，不再用一场里的代数相关代替热区。")
            continue
        if not _figure_available(figure_id, games, featured, flow, standings, selected):
            reasons.append(f"{FIGURE_TITLES[figure_id]}：这一天的数据不够，或样本低于图的门槛，已跳过。")
        elif figure_id not in selected:
            reasons.append(f"{FIGURE_TITLES[figure_id]}：数据够用，但当晚优先保留了前面的 {MAX_FIGURES} 张。")
    return reasons
