"""Write figure data and ask R to render the academic pairs."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

from nba_daily_brief.analyze import _featured_side, _zone_rows
from nba_daily_brief.cover import build_cover
from nba_daily_brief.metrics import (
    BASELINE_FROM_RIM,
    BASKET_X,
    BASKET_Y,
    CORNER_X,
    FT_FROM_RIM,
    LANE_HALF_WIDTH,
    RA_RADIUS,
    THREE_RADIUS,
    ZONE_ORDER,
    median,
    pearson,
)

STEMS = {
    "shot_hotspot": "shot-hotspot",
    "zone_efficiency": "zone-efficiency",
    "lead_tracker": "lead-tracker",
    "four_factors": "four-factors",
    "usage_ts": "usage-ts",
    "quarter_heat": "quarter-heat",
    "point_diff": "point-diff",
    "assist_links": "assist-links",
    "minutes_load": "minutes-load",
    "ortg_drtg": "ortg-drtg",
    "standings": "standings",
    "player_heat": "player-heat",
    "correlation": "correlation",
}

QUARTERS = ["第1节", "第2节", "第3节", "第4节", "加时1", "加时2", "加时3"]


def render_figures(bundle: dict, out_dir: Path, repo_root: Path) -> dict:
    data_dir = out_dir / "data"
    fig_dir = out_dir / "figures"
    data_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)
    for old in fig_dir.iterdir():
        if old.is_file():
            old.unlink()
    specs = []
    for figure_id in bundle.get("figures") or []:
        spec = _spec(figure_id, bundle, data_dir)
        if spec:
            _write_csv(data_dir / spec["csv"], spec.pop("rows"))
            specs.append(spec)
    cover = build_cover(bundle)
    bundle["cover"] = cover
    plan = {
        "font_family": "Noto Sans CJK SC",
        "dpi": 600,
        "figures_dir": str(fig_dir),
        "figures": specs,
        "cover": cover,
    }
    plan_path = data_dir / "figure_plan.json"
    plan_path.write_text(json.dumps(plan, ensure_ascii=False, indent=2), encoding="utf-8")
    script = repo_root / "scripts" / "render_figures.R"
    if not script.exists():
        return {"ok": False, "note": "缺少 scripts/render_figures.R。", "files": [], "log": "", "cover": None}
    completed = subprocess.run(
        ["Rscript", "--encoding=UTF-8", str(script), str(plan_path)],
        cwd=repo_root,
        text=True,
        capture_output=True,
        check=False,
    )
    log = (completed.stdout or "") + (completed.stderr or "")
    (fig_dir / "render.log").write_text(log, encoding="utf-8")
    files = []
    for spec in specs:
        stem = fig_dir / spec["stem"]
        annotated = stem.with_name(stem.name + "-annotated.png")
        if annotated.exists():
            files.append(
                {
                    "id": spec["id"],
                    "title": spec["title"],
                    "png": f"figures/{annotated.name}",
                    "caption": spec.get("caption") or "",
                }
            )
    cover_png = fig_dir / "cover.png"
    note = ""
    if completed.returncode != 0:
        note = f"Rscript 退出码 {completed.returncode}。已生成的图仍会放进简报，失败写在 render.log。"
    elif not files and not cover_png.exists():
        note = "R 脚本跑完了，但没有产出 PNG。"
    return {
        "ok": completed.returncode == 0 and (bool(files) or cover_png.exists()),
        "note": note,
        "files": files,
        "log": log,
        "cover": "figures/cover.png" if cover_png.exists() else None,
    }


def _write_csv(path: Path, rows: list[dict]) -> None:
    import csv

    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows:
        path.write_text("", encoding="utf-8")
        return
    fields = list(rows[0].keys())
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def _spec(figure_id: str, bundle: dict, data_dir: Path) -> dict | None:
    games = [game for game in bundle["games"] if game.get("final")]
    featured = _by_id(games, bundle.get("featured_id"))
    flow = _by_id(games, bundle.get("flow_id"))
    builders = {
        "point_diff": _point_diff,
        "usage_ts": _usage,
        "shot_hotspot": _shots,
        "zone_efficiency": _zones,
        "four_factors": _factors,
        "quarter_heat": _quarters,
        "lead_tracker": _lead,
        "assist_links": _assists,
        "minutes_load": _minutes,
        "ortg_drtg": _ratings,
        "standings": _standings,
        "player_heat": _player_heat,
        "correlation": _correlation,
    }
    built = builders[figure_id](games, featured, flow, bundle)
    if not built:
        return None
    rows = built.pop("rows")
    csv_name = f"{STEMS[figure_id]}.csv"
    return {
        "id": figure_id,
        "stem": STEMS[figure_id],
        "csv": csv_name,
        "rows": rows,
        "width_mm": built.get("width_mm", 178),
        "height_mm": built.get("height_mm", 110),
        "title": built["title"],
        "subtitle": built.get("subtitle") or "",
        "caption": built.get("caption") or "",
        **{key: value for key, value in built.items() if key not in {"title", "subtitle", "caption", "width_mm", "height_mm"}},
    }


def _by_id(games: list[dict], game_id: str | None) -> dict | None:
    for game in games:
        if game.get("id") == game_id:
            return game
    return None


def _matchup(game: dict) -> str:
    return f"{game['away']['zh']} @ {game['home']['zh']}"


def _point_diff(games, featured, flow, bundle) -> dict | None:
    rows = []
    for game in games:
        margin = (game["home"].get("score") or 0) - (game["away"].get("score") or 0)
        if margin > 0:
            result = "主队胜"
        elif margin < 0:
            result = "客队胜"
        else:
            result = "平局"
        rows.append({"label": _matchup(game), "margin": margin, "result": result})
    if not rows:
        return None
    return {
        "rows": rows,
        "title": "终场分差",
        "subtitle": f"已结束 {len(rows)} 场。纵轴为主队得分减客队得分。",
        "caption": "蓝色表示主队获胜，橙色表示客队获胜。分差来自 ESPN 记分板。",
        "height_mm": max(90, 28 + 8 * len(rows)),
    }


def _usage(games, featured, flow, bundle) -> dict | None:
    rows = []
    for game in games:
        for side in (game.get("home"), game.get("away")):
            if not side:
                continue
            for player in side.get("players") or []:
                if player.get("minutes", 0) < 12 or player.get("ts") is None or player.get("usg") is None:
                    continue
                if (player.get("fga") or 0) + (player.get("fta") or 0) <= 0:
                    continue
                rows.append(
                    {
                        "player": player["name"],
                        "team": side["zh"],
                        "abbr": side["abbr"],
                        "usg": round(player["usg"], 4),
                        "ts": round(player["ts"], 4),
                        "minutes": round(player["minutes"], 1),
                        "fga": player["fga"],
                        "highlight": 0,
                        "label": 0,
                    }
                )
    if len(rows) < 8:
        return None
    ts_values = [row["ts"] for row in rows]
    usg_values = [row["usg"] for row in rows]
    ts_cut_hi = sorted(ts_values)[max(0, int(len(ts_values) * 0.9) - 1)]
    ts_cut_lo = sorted(ts_values)[int(len(ts_values) * 0.1)]
    labels = 0
    for row in rows:
        por = row["abbr"] == "POR" and row["minutes"] >= 24
        extreme = row["abbr"] != "POR" and row["fga"] >= 10 and (row["ts"] >= ts_cut_hi or row["ts"] <= ts_cut_lo)
        if por or (extreme and labels < 8):
            row["highlight"] = 1
            row["label"] = 1
            labels += 1
        elif row["abbr"] == "POR" and row["minutes"] >= 18:
            row["highlight"] = 1
    rows.sort(key=lambda row: (-row["label"], -row["minutes"]))
    return {
        "rows": rows,
        "title": "使用率与真实命中率",
        "subtitle": f"出场至少 12 分钟的 {len(rows)} 人。十字线是这组球员的中位数。",
        "caption": "点的大小是出场分钟。名字只留给开拓者轮换，以及出手不少于 8 次、真实命中率落在两端的人。重叠的名字不硬挤。",
        "ts_median": median(ts_values),
        "usg_median": median(usg_values),
        "height_mm": 120,
    }


def _shots(games, featured, flow, bundle) -> dict | None:
    if not featured or len(featured.get("shots") or []) < 20:
        return None
    rows = [
        {
            "x": shot["x"],
            "y": shot["y"],
            "team_zh": shot["team_zh"],
            "made": int(shot["made"]),
        }
        for shot in featured["shots"]
    ]
    ymax = max(row["y"] for row in rows)
    return {
        "rows": rows,
        "title": f"{_matchup(featured)}的出手位置",
        "subtitle": f"保留 {len(rows)} 个坐标，剔除 {featured.get('shot_reject', 0)} 个越界或与播报英尺数不符的点。",
        "caption": "颜色是约 2 英尺格子里的出手次数，不是命中率。篮筐取在 (25, 1)，这是和 ESPN 播报距离对齐后的坐标，不是官方 tracking 的声明。",
        "court": {
            "basket_x": BASKET_X,
            "basket_y": BASKET_Y,
            "three_r": THREE_RADIUS,
            "corner_x": CORNER_X,
            "ra_r": RA_RADIUS,
            "lane_half_w": LANE_HALF_WIDTH,
            "ft_dy": FT_FROM_RIM,
            "baseline_dy": BASELINE_FROM_RIM,
            "ylim": max(34, ymax + 3),
        },
        "height_mm": 125,
    }


def _zones(games, featured, flow, bundle) -> dict | None:
    if not featured:
        return None
    rows = _zone_rows(games, featured)
    if not rows:
        return None
    caption = "颜色是该队区域命中率减去同夜其他比赛的命中率，单位为百分点，0 放在中间。对照不含本场。出手次数写在简报正文。"
    return {
        "rows": [
            {"team": row["team"], "zone": row["zone"], "diff_pp": round(row["diff_pp"], 2)}
            for row in rows
        ],
        "title": f"{featured['away']['zh']}与{featured['home']['zh']}的区域效率",
        "subtitle": "只画该队至少 8 次、同夜其他比赛至少 10 次的区域。",
        "caption": caption,
        "x_order": list(ZONE_ORDER),
        "y_order": [featured["home"]["zh"], featured["away"]["zh"]],
        "legend": "百分点",
        "palette": "rdbu",
        "midpoint": 0,
        "border_width": 0.08,
        "width_mm": 168,
        "height_mm": 92,
    }


def _factors(games, featured, flow, bundle) -> dict | None:
    if not featured or not (featured["home"].get("box") and featured["away"].get("box")):
        return None
    keys = [("eFG%", "efg"), ("TOV%", "tov_pct"), ("ORB%", "orb_pct"), ("FTA/FGA", "ftr")]
    rows = []
    for label, key in keys:
        values = []
        for game in games:
            for name in ("home", "away"):
                value = ((game.get(name) or {}).get("box") or {}).get(key)
                if value is not None:
                    values.append(value)
        baseline = median(values)
        if baseline is None:
            continue
        for side in (featured["home"], featured["away"]):
            value = (side.get("box") or {}).get(key)
            if value is None:
                continue
            rows.append(
                {
                    "team": side["zh"],
                    "factor": label,
                    "value": round(value * 100, 2),
                    "baseline": round(baseline * 100, 2),
                }
            )
    if len(rows) < 4:
        return None
    return {
        "rows": rows,
        "title": f"{_matchup(featured)}的四要素",
        "subtitle": "横线是当夜全部球队这场数据的中位数，含本场。各面量纲不同。",
        "caption": "eFG% 为有效命中率，TOV% 为失误率，ORB% 为进攻篮板率，FTA/FGA 为罚球率。中位数不是赛季基线。",
        "height_mm": 110,
    }


def _quarters(games, featured, flow, bundle) -> dict | None:
    rows = []
    order = []
    for game in games:
        for side, opp in ((game["home"], game["away"]), (game["away"], game["home"])):
            lines = side.get("lines") or []
            if not lines:
                continue
            label = f"{side['zh']} vs {opp['zh']}"
            order.append(label)
            for index, points in enumerate(lines):
                quarter = QUARTERS[index] if index < len(QUARTERS) else f"加时{index - 3}"
                rows.append({"team": label, "quarter": quarter, "points": points})
    if not rows:
        return None
    quarters = []
    for row in rows:
        if row["quarter"] not in quarters:
            quarters.append(row["quarter"])
    height = min(230, max(100, 24 + 6.2 * len(order)))
    return {
        "rows": rows,
        "title": "分节得分",
        "subtitle": f"{len(order)} 个球队-场次，按赛程顺序，不聚类。",
        "caption": "颜色是该节得分。没有把比分差或效率写进颜色。",
        "x_order": quarters,
        "y_order": order,
        "legend": "得分",
        "palette": "bluegreen",
        "border_width": 0.04,
        "height_mm": height,
    }


def _lead(games, featured, flow, bundle) -> dict | None:
    if not flow or len(flow.get("flow") or []) < 20:
        return None
    rows = [
        {"elapsed_min": row["elapsed_min"], "margin": row["margin"]}
        for row in flow["flow"]
    ]
    recount = flow.get("lead_changes_recount")
    espn = flow.get("lead_changes_espn")
    extra = ""
    if espn is not None and recount is not None and espn != recount:
        extra = f" ESPN 汇总的领先变化是 {espn} 次，按这条曲线重数是 {recount} 次。"
    elif espn is not None:
        extra = f" ESPN 汇总的领先变化是 {espn} 次。"
    return {
        "rows": rows,
        "title": f"{_matchup(flow)}的分差",
        "subtitle": f"逐回合比分 {len(rows)} 个节点。主队是{flow['home']['zh']}。",
        "caption": "纵轴为主队得分减客队得分，零线是平局。" + extra,
        "height_mm": 96,
    }


def _assists(games, featured, flow, bundle) -> dict | None:
    if not featured:
        return None
    pairs = [row for row in featured.get("assists") or [] if row["assists"] >= 1]
    if sum(row["assists"] for row in pairs) < 8 or len(pairs) < 4:
        return None
    pairs = pairs[:8]
    return {
        "rows": pairs,
        "title": f"{_matchup(featured)}的助攻连接",
        "subtitle": "只保留 play-by-play 里出现次数最多的 8 对。",
        "caption": "句子格式是“球员 makes …（球员 assists）”。这不是全场传球网络，单场一次的连接没有画进去。",
        "height_mm": 120,
    }


def _minutes(games, featured, flow, bundle) -> dict | None:
    side = _featured_side(featured)
    if not side:
        return None
    rows = []
    for player in side.get("players") or []:
        if player.get("minutes", 0) <= 0:
            continue
        rows.append(
            {
                "player": player["name"],
                "minutes": round(player["minutes"], 1),
                "role": "首发" if player.get("starter") else "替补",
            }
        )
    if len(rows) < 5:
        return None
    return {
        "rows": rows,
        "title": f"{side['zh']}本场出场时间",
        "subtitle": f"{len(rows)} 名有出场记录的球员。",
        "caption": "深色为首发，浅色为替补。首发标记来自 ESPN box score，不是事后判断。",
        "height_mm": max(100, 24 + 7 * len(rows)),
        "width_mm": 150,
    }


def _ratings(games, featured, flow, bundle) -> dict | None:
    focus = set()
    if featured:
        focus.add(featured["home"]["abbr"])
        focus.add(featured["away"]["abbr"])
    rows = []
    for game in games:
        for side in (game.get("home"), game.get("away")):
            box = (side or {}).get("box") or {}
            if box.get("ortg") is None or box.get("drtg") is None:
                continue
            rows.append(
                {
                    "team": side["zh"],
                    "ortg": round(box["ortg"], 2),
                    "drtg": round(box["drtg"], 2),
                    "highlight": int(side["abbr"] in focus),
                }
            )
    if len(rows) < 4:
        return None
    return {
        "rows": rows,
        "title": "单场进攻评分与防守评分",
        "subtitle": f"{len(rows)} 个球队-场次。虚线表示进攻评分等于防守评分。",
        "caption": "评分用这场两队估算回合的平均值，每百回合记分。一场的噪声很大，红点只是焦点比赛的两队。",
        "height_mm": 120,
    }


def _standings(games, featured, flow, bundle) -> dict | None:
    table = bundle.get("standings") or {}
    rows = []
    seen = set()
    for game in games:
        for side in (game.get("home"), game.get("away")):
            info = table.get(side["abbr"]) if side else None
            if not info or side["abbr"] in seen or info.get("win_pct") is None:
                continue
            seen.add(side["abbr"])
            rows.append(
                {
                    "team": side["zh"],
                    "conference": info.get("conference") or "",
                    "win_pct": round(info["win_pct"], 4),
                }
            )
    if len(rows) < 4:
        return None
    return {
        "rows": rows,
        "title": "出场球队抓取时的胜率",
        "subtitle": "胜率来自抓取当下的 ESPN 排名，不是比赛日冻结值。",
        "caption": "只包含这一晚出过场、且排名接口能对上的球队。东部和西部用两种颜色区分。",
        "height_mm": max(100, 24 + 6 * len(rows)),
    }


def _player_heat(games, featured, flow, bundle) -> dict | None:
    side = _featured_side(featured)
    if not side:
        return None
    players = [p for p in side.get("players") or [] if p.get("minutes", 0) >= 16]
    if len(players) < 8:
        return None
    players = sorted(players, key=lambda p: p["minutes"], reverse=True)[:10]
    columns = [
        ("TS%", "ts"),
        ("eFG%", "efg"),
        ("USG%", "usg"),
        ("篮板", "reb"),
        ("助攻", "ast"),
        ("失误", "tov"),
    ]
    rows = []
    order = [p["name"] for p in players]
    stats = []
    for label, key in columns:
        values = [p.get(key) for p in players if p.get(key) is not None]
        if len(values) < 6:
            continue
        center = sum(values) / len(values)
        var = sum((v - center) ** 2 for v in values) / len(values)
        sd = var ** 0.5
        if sd == 0:
            continue
        stats.append(label)
        for player in players:
            raw = player.get(key)
            rows.append(
                {
                    "player": player["name"],
                    "stat": label,
                    "z": None if raw is None else round((raw - center) / sd, 3),
                }
            )
    rows = [row for row in rows if row["z"] is not None]
    if len(stats) < 3:
        return None
    return {
        "rows": rows,
        "title": f"{side['zh']}出场球员的当场分布",
        "subtitle": f"至少 16 分钟的 {len(order)} 人。颜色是这组人内部的 z 分数。",
        "caption": "z 分数不是联盟百分位。失误上的正值表示失误更多，不是更好。",
        "x_order": stats,
        "y_order": order,
        "legend": "z",
        "palette": "rdbu",
        "midpoint": 0,
        "border_width": 0.08,
        "height_mm": max(110, 28 + 8 * len(order)),
    }


def _correlation(games, featured, flow, bundle) -> dict | None:
    if featured and len(featured.get("shots") or []) >= 20:
        return None
    keys = [("分差", "margin"), ("失误率", "tov_pct"), ("篮板率", "orb_pct"), ("罚球率", "ftr"), ("三分比例", "tpa_rate")]
    records = []
    for game in games:
        home_margin = (game["home"].get("score") or 0) - (game["away"].get("score") or 0)
        for side, sign in ((game["home"], 1), (game["away"], -1)):
            box = side.get("box") or {}
            row = {"margin": sign * home_margin}
            ok = True
            for _label, key in keys[1:]:
                if box.get(key) is None:
                    ok = False
                    break
                row[key] = box[key]
            if ok:
                records.append(row)
    if len(records) < 16:
        return None
    labels = [label for label, _key in keys]
    key_of = {label: key for label, key in keys}
    rows = []
    for left in labels:
        for right in labels:
            if left == right:
                value = 1.0
            else:
                value = pearson([r[key_of[left]] for r in records], [r[key_of[right]] for r in records])
            if value is None:
                continue
            rows.append({"x": left, "y": right, "r": round(value, 3)})
    return {
        "rows": rows,
        "title": "当夜球队技术的相关",
        "subtitle": f"{len(records)} 个球队-场次。没有做聚类。",
        "caption": "相关系数来自这一晚，不是赛季。分差按该队方向。相关不是因果。",
        "x_order": labels,
        "y_order": labels,
        "legend": "r",
        "palette": "rdbu",
        "midpoint": 0,
        "border_width": 0.08,
        "fixed": True,
        "width_mm": 140,
        "height_mm": 140,
    }


def expected_outputs(fig_dir: Path, specs: list[dict]) -> list[Path]:
    files = []
    for spec in specs:
        for kind in ("clean", "annotated"):
            files.append(fig_dir / f"{spec['stem']}-{kind}.png")
            files.append(fig_dir / f"{spec['stem']}-{kind}.pdf")
    return files
