"""Render the Chinese daily memo from an already-parsed bundle."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from nba_daily_brief.textutil import num, pct, pp, result_phrase, winner_loser

SHANGHAI = ZoneInfo("Asia/Shanghai")

STATUS_ZH = {
    "Out": "缺阵",
    "Doubtful": "出战成疑",
    "Questionable": "能否出战不确定",
    "Day-To-Day": "每日观察",
}
DETAIL_ZH = {
    "Ankle": "踝",
    "Back": "背",
    "Calf": "小腿",
    "Foot": "脚",
    "Groin": "腹股沟",
    "Hamstring": "腿筋",
    "Hip": "髋",
    "Illness": "疾病",
    "Knee": "膝",
    "Rest": "休息",
    "Shoulder": "肩",
    "Toe": "脚趾",
    "Wrist": "手腕",
    "Achilles": "跟腱",
    "Adductor": "内收肌",
    "Oblique": "腹斜肌",
    "Quad": "股四头",
    "Elbow": "肘",
    "Neck": "颈",
    "Head": "头",
    "Concussion": "脑震荡",
    "Personal": "个人原因",
    "Finger": "手指",
    "Thumb": "拇指",
    "Hand": "手",
}
KEEP_STATUS = set(STATUS_ZH)


def render_report(bundle: dict) -> str:
    if not any(game.get("final") for game in bundle.get("games") or []):
        return _empty(bundle)
    parts = [
        _header(bundle),
        _judgment(bundle),
        _scores(bundle),
        _efficiency(bundle),
        _zones(bundle),
        _overlooked(bundle),
        _blazers(bundle),
        _availability(bundle),
        _standings(bundle),
        _news(bundle),
        _x(bundle),
        _figures(bundle),
        _sources(bundle),
    ]
    return "\n\n".join(part.strip() for part in parts if part.strip()) + "\n"


def _empty(bundle: dict) -> str:
    slate = bundle["slate"]
    lines = [
        f"# NBA 每日简报 · {slate}",
        "",
        f"生成于 {_clock(bundle['generated_at'])}（亚洲/上海）。",
        "",
        f"ESPN 赛程日 {slate} 没有已结束的 NBA 比赛。效率、热区和分差图都没有可计算的终场样本，所以这份简报停在赛程。",
        "",
    ]
    scheduled = [game for game in bundle.get("games") or [] if not game.get("final")]
    if scheduled:
        lines.append("抓取时尚未结束的场次：")
        lines.append("")
        for game in scheduled:
            lines.append(
                f"- {_tip(game.get('tip'))} {game.get('short_name') or _match(game)}，状态 {game.get('status') or '未知'}。"
            )
        lines.append("")
    upcoming = bundle.get("next_games") or []
    if upcoming:
        lines.append("随后能对上的赛程：")
        lines.append("")
        for game in upcoming:
            lines.append(f"- {_tip(game.get('tip'))} {game.get('short_name') or _match(game)}。")
        lines.append("")
    else:
        lines.append("向前查看公开赛程时，没有拿到下一场的列表。")
        lines.append("")
    blazers = _blazers(bundle)
    if blazers:
        lines.append(blazers)
    lines.append(_x(bundle))
    lines.append(_sources(bundle))
    return "\n".join(line.rstrip() for line in lines).strip() + "\n"


def _header(bundle: dict) -> str:
    finals = [game for game in bundle["games"] if game.get("final")]
    reason = {
        "latest_completed": "日期是默认值：亚洲/上海时间下，最近一个全部比赛已经结束的 ESPN 赛程日。",
        "requested": "日期由命令行指定。",
        "no_completed_slate": "回看窗口里没有找到全部结束的赛程日。",
    }.get(bundle.get("selection"), "日期来自本次运行的选择规则。")
    open_games = [game for game in bundle["games"] if not game.get("final")]
    extra = ""
    if open_games:
        extra = f" 另有 {len(open_games)} 场在抓取时尚未结束，不进入效率计算。"
    return "\n".join(
        [
            f"# NBA 每日简报 · {bundle['slate']}",
            "",
            f"生成于 {_clock(bundle['generated_at'])}（亚洲/上海）。比赛日 {bundle['slate']} 是 ESPN 的赛程日，不是北京时间的自然日。已结束 {len(finals)} 场。{extra}",
            "",
            reason,
            "",
            "这是一份公开数据备忘。观察和解释分开写；单场样本默认很吵。指标公式、坐标和失败时的处理见[方法说明]("
            + bundle.get("methods_href", "../docs/methods.md")
            + ")。",
            "",
        ]
    )


def _judgment(bundle: dict) -> str:
    item = bundle.get("judgment") or {}
    lines = [
        "## 今夜判断",
        "",
        f"**{item.get('headline') or '没有形成判断。'}**",
        "",
        "真实命中率（TS%）= 得分 / [2 × (投篮出手 + 0.44 × 罚球出手)]。后文第一次出现的其他指标，在「效率对照」里说明。",
        "",
        item.get("observation") or "",
        "",
        item.get("interpretation") or "",
        "",
        item.get("boundary") or "",
        "",
    ]
    evidence = item.get("evidence") or []
    if evidence:
        lines.append("证据：")
        lines.append("")
        lines.extend(f"- {row}" for row in evidence)
        lines.append("")
    lines.append("同夜其余终场在下一节。这一判断不自动覆盖每一场。")
    lines.append("")
    return "\n".join(lines)


def _scores(bundle: dict) -> str:
    lines = ["## 赛果", ""]
    finals = [game for game in bundle["games"] if game.get("final")]
    lines.append("| 开球（上海） | 客 @ 主 | 比分（客–主） | 胜者 | 胜方 TS% | 负方 TS% |")
    lines.append("| --- | --- | --- | --- | --- | --- |")
    for game in sorted(finals, key=lambda item: item.get("tip") or ""):
        winner, loser = winner_loser(game)
        if not winner or not loser:
            continue
        lines.append(
            "| {tip} | {away} @ {home} | {ascore}–{hscore} | {winner} | {wts} | {lts} |".format(
                tip=_tip(game.get("tip")),
                away=game["away"]["zh"],
                home=game["home"]["zh"],
                ascore=game["away"].get("score"),
                hscore=game["home"].get("score"),
                winner=winner["zh"],
                wts=pct((winner.get("box") or {}).get("ts")),
                lts=pct((loser.get("box") or {}).get("ts")),
            )
        )
    lines.append("")
    night = bundle.get("night") or {}
    if night.get("ts_median") is not None:
        lines.append(
            f"当夜已结束比赛里，球队 TS% 的中位数是 {pct(night['ts_median'])}（{night.get('teams')} 个球队-场次，一场一条，不是按回合加权）。"
        )
        lines.append("")
    lines.append("比分按客队–主队书写，和「客 @ 主」同一方向。胜者战绩仍在各场页面上，多半已经计入这场；这一表不再把战绩和比分挤在一起。TS% 用记分板得分和球队出手重算。")
    lines.append("")
    pending = [game for game in bundle["games"] if not game.get("final")]
    if pending:
        lines.append("抓取时还没结束：")
        lines.append("")
        for game in pending:
            lines.append(f"- {_tip(game.get('tip'))} {_match(game)}，状态 {game.get('status') or '未知'}。")
        lines.append("")
    return "\n".join(lines)


def _efficiency(bundle: dict) -> str:
    game = _focus(bundle)
    lines = [
        "## 效率对照",
        "",
        "有效命中率（eFG%）= (投篮命中 + 0.5 × 三分命中) / 投篮出手。失误率（TOV%）= 失误 / (投篮出手 + 0.44 × 罚球出手 + 失误)，越低越好。进攻篮板率（ORB%）= 进攻篮板 / (进攻篮板 + 对手防守篮板)。罚球率 = 罚球出手 / 投篮出手。",
        "",
        "进攻评分和防守评分共用这场两队估算回合的平均值。单队回合约等于投篮出手 − 进攻篮板 + 失误 + 0.44 × 罚球出手。ORtg 是每百回合得分，DRtg 是每百回合失分。这不是官方 tracking 回合。",
        "",
        "使用率（USG%）= (个人出手负担 × 球队分钟 / 5) / (个人分钟 × 球队出手负担)。出手负担 = 投篮出手 + 0.44 × 罚球出手 + 失误。",
        "",
    ]
    if not game or not (game["home"].get("box") and game["away"].get("box")):
        lines.append("焦点比赛没有完整的球队技术统计，这张对照表空着。")
        lines.append("")
        return "\n".join(lines)
    home, away = game["home"], game["away"]
    night = bundle.get("night") or {}
    lines.append(f"焦点比赛是{result_phrase(game)}。参照列是当夜中位数，含本场。")
    lines.append("")
    lines.append(f"| 指标 | {home['zh']} | {away['zh']} | 当夜中位数 |")
    lines.append("| --- | --- | --- | --- |")
    for label, key, kind in (
        ("TS%", "ts", "pct"),
        ("eFG%", "efg", "pct"),
        ("TOV%", "tov_pct", "pct"),
        ("ORB%", "orb_pct", "pct"),
        ("FTA/FGA", "ftr", "pct"),
        ("ORtg", "ortg", "num"),
        ("DRtg", "drtg", "num"),
    ):
        fmt = pct if kind == "pct" else lambda value: num(value, 1)
        lines.append(
            f"| {label} | {fmt((home.get('box') or {}).get(key))} | {fmt((away.get('box') or {}).get(key))} | {fmt(night.get(key + '_median'))} |"
        )
    lines.append("")
    lines.extend(_season_lines(bundle, [home, away]))
    other = _judgment_game(bundle)
    if other and other.get("id") != game.get("id"):
        lines.append(f"判断里提到的另一场是{result_phrase(other)}。")
        lines.append("")
        lines.extend(_season_lines(bundle, [other["home"], other["away"]]))
    return "\n".join(lines)


def _season_lines(bundle: dict, teams: list[dict]) -> list[str]:
    lines = []
    season = bundle.get("season") or {}
    for team in teams:
        row = season.get(team.get("abbr"))
        if not row or row.get("ts") is None:
            continue
        night = (team.get("box") or {}).get("ts")
        gap = None if night is None else night - row["ts"]
        text = (
            f"{team['zh']}本场 TS% {pct(night)}，抓取时赛季场均推算 TS% {pct(row['ts'])}"
            f"（{row.get('season') or '当季'}，{num(row.get('games'), 0)} 场）。"
        )
        if gap is not None and abs(gap) < 0.03:
            text += "和赛季累计的差距小于 3 个百分点，留在单场噪声里，不写成状态变化。"
        elif gap is not None:
            text += f"相差 {pp(gap)}。赛季数字包含本场；如果抓取前还有更晚的比赛已经结束，那些场次也在里面。"
        lines.append(text)
        lines.append("")
    if not lines and teams:
        lines.append("这几支球队的赛季技术统计没有取到，不做赛季对照。")
        lines.append("")
    return lines


def _zones(bundle: dict) -> str:
    game = _by_id(bundle, bundle.get("featured_id"))
    lines = ["## 热区与出手结构", ""]
    if not game or not game.get("zones"):
        lines.append("焦点比赛没有可用的投篮坐标，这一节不画热区，也不用别的数字代替。")
        lines.append("")
        return "\n".join(lines)
    lines.append(
        f"坐标来自 {_match(game)} 的 ESPN play-by-play。篮筐按 (25, 1) 对齐播报的英尺数；对不上或越界的 {game.get('shot_reject', 0)} 个点已剔除，保留 {len(game.get('shots') or [])} 个。"
    )
    lines.append("区域命中率的对照是同夜其他比赛，不含本场。图上只比较该队至少 8 次、对照至少 10 次的区域；下面的分母包括更小的样本。")
    lines.append("")
    for side in (game["home"], game["away"]):
        zones = (game.get("zones") or {}).get(side["abbr"]) or {}
        if not zones:
            lines.append(f"- {side['zh']}没有通过校验的出手。")
            continue
        bits = []
        for name, cell in zones.items():
            rate = cell["fgm"] / cell["fga"] if cell.get("fga") else None
            bits.append(f"{name} {cell['fgm']}/{cell['fga']}（{pct(rate)}）")
        lines.append(f"- {side['zh']}：" + "；".join(bits) + "。")
    lines.append("")
    return "\n".join(lines)


def _overlooked(bundle: dict) -> str:
    lines = ["## 被忽视的回合", ""]
    notes = bundle.get("overlooked") or []
    if not notes:
        lines.append("公开技术统计里没有第二条跨过门槛的支线。单场回合少，勉强再写一条会把噪声写成结论。")
        lines.append("")
        return "\n".join(lines)
    for note in notes:
        lines.append(note["text"])
        lines.append("")
    return "\n".join(lines)


def _blazers(bundle: dict) -> str:
    por = bundle.get("por") or {}
    if not por.get("include"):
        return ""
    lines = ["## 开拓者", ""]
    played = _by_id(bundle, por.get("game_id"))
    if played:
        home = played["home"]["abbr"] == "POR"
        place = "主场" if home else "客场"
        lines.append(f"开拓者这场在{place}，{result_phrase(played)}。全联盟的判断见开头；这里只保留他们自己的出场和下一场。")
        lines.append("")
        side = played["home"] if home else played["away"]
        players = sorted(side.get("players") or [], key=lambda item: item.get("minutes") or 0, reverse=True)[:5]
        if players:
            lines.append("出场时间前五：")
            lines.append("")
            for player in players:
                role = "首发" if player.get("starter") else "替补"
                lines.append(
                    f"- {player['name']}，{role}，{num(player.get('minutes'), 0)} 分钟，{player.get('pts')} 分，"
                    f"TS% {pct(player.get('ts'))}，USG% {pct(player.get('usg'))}。"
                )
            leader = max(side.get("players") or [], key=lambda item: item.get("pts") or 0)
            if leader["name"] not in {player["name"] for player in players}:
                lines.append(
                    f"- 得分更高的是 {leader['name']}，{leader.get('pts')} 分，"
                    f"{num(leader.get('minutes'), 0)} 分钟，TS% {pct(leader.get('ts'))}。没有进入出场时间前五。"
                )
            lines.append("")
    else:
        lines.append(f"开拓者在 {bundle['slate']} 没有比赛。")
        lines.append("")
    nxt = por.get("next")
    if nxt:
        status_zh = {
            "STATUS_SCHEDULED": "未开始",
            "STATUS_FINAL": "已结束",
            "STATUS_IN_PROGRESS": "进行中",
        }.get(nxt.get("status") or "", nxt.get("status") or "未开始")
        lines.append(
            f"下一场：{_tip(nxt.get('tip'))} {nxt.get('where')}对{nxt.get('opponent')}，{status_zh}。"
        )
        lines.append("")
    elif por.get("schedule_error"):
        lines.append("开拓者赛程没有取到，不能确认下一场。")
        lines.append("")
    recent = por.get("recent") or []
    if recent:
        if played:
            lines.append("含这场在内的近五场，比分来自赛程页：")
        else:
            lines.append("下面是开球时间不晚于这个日期的近五场，比分来自赛程页，不等同于 ESPN 赛程日：")
        lines.append("")
        for game in recent:
            lines.append(
                f"- {_tip(game.get('tip'))} {game.get('where')}对{game.get('opponent')}，{game.get('result')} {game.get('score')}。"
            )
        lines.append("")
    return "\n".join(lines)


def _availability(bundle: dict) -> str:
    lines = ["## 可用性", ""]
    injuries = bundle.get("injuries") or []
    if not injuries and not bundle.get("inactive_notes"):
        lines.append("出场球队的伤停名单没有取到，或者名单是空的。这里不补传闻。")
        lines.append("")
        return "\n".join(lines)
    played = bundle.get("played_minutes") or {}
    shown = 0
    stale = 0
    conflicts = []
    fresh = [item for item in injuries if _injury_is_current(item, bundle.get("generated_at"))]
    stale = len(injuries) - len(fresh)
    for item in fresh:
        status = item.get("status") or ""
        if status not in KEEP_STATUS:
            continue
        minutes = played.get(item.get("id"))
        if minutes:
            conflicts.append(f"{item.get('team_zh')}的 {item.get('name')} 仍在名单上，但本场出场 {num(minutes, 0)} 分钟。出场记录优先。")
            continue
        detail = item.get("detail") or ""
        detail_text = f"{DETAIL_ZH[detail]}（{detail}）" if detail in DETAIL_ZH else (f"ESPN 原文：{detail}" if detail else "部位未写")
        return_date = f" 名单上的日期 {item['return_date'][:10]} 是来源字段，不是本报的预测。" if item.get("return_date") else ""
        lines.append(
            f"- {item.get('team_zh')} {item.get('name')}：{STATUS_ZH.get(status, status)}，{detail_text}。更新时间 {_clock(item.get('updated'))}。{return_date}"
        )
        shown += 1
        if shown >= 12:
            break
    if not shown and not conflicts:
        lines.append("近三周更新过的名单里，没有缺阵、出战成疑、不确定或每日观察的条目。")
    if stale:
        lines.append("")
        lines.append(f"另有 {stale} 条更早的赛季缺阵记录，不在这里展开。")
    if len(fresh) > shown:
        lines.append("")
        lines.append("更长的名单没有整表贴出。上面只保留和本场球队有关、且状态明确的条目。")
    if conflicts:
        lines.append("")
        lines.extend(conflicts)
    coach = bundle.get("coach_decision_count") or 0
    if coach:
        lines.append("")
        lines.append(f"另有 {coach} 人因教练决定未出场。不逐一点名。")
    other = bundle.get("inactive_notes") or []
    if other:
        lines.append("")
        lines.append("box score 里、不是教练决定的未出场：")
        lines.append("")
        for note in other:
            lines.append(f"- {note}")
    lines.append("")
    lines.append("伤停是抓取时 ESPN 的名单，不是赛后官方医疗复盘。")
    lines.append("")
    return "\n".join(lines)


def _standings(bundle: dict) -> str:
    lines = ["## 排名语境", ""]
    table = bundle.get("standings") or {}
    if not table:
        lines.append("排名接口没有返回可用结果。赛果表里的战绩仍以各场页面为准。")
        lines.append("")
        return "\n".join(lines)
    wanted = []
    for abbr in bundle.get("standings_focus") or []:
        if abbr in table and abbr not in {row["abbr"] for row in wanted}:
            wanted.append(table[abbr])
    lines.append(
        f"下面的顺位取自 {_clock(bundle.get('standings_at'))} 的 ESPN 排名。它不是比赛日结束那一刻的冻结表；如果此后还有比赛结束，顺位已经变了。"
    )
    lines.append("")
    if not wanted:
        lines.append("焦点球队没有对上排名行。")
        lines.append("")
        return "\n".join(lines)
    for row in wanted:
        seed = num(row.get("seed"), 0) if row.get("seed") is not None else "—"
        record = "—"
        if row.get("wins") is not None and row.get("losses") is not None:
            record = f"{num(row['wins'], 0)}-{num(row['losses'], 0)}"
        lines.append(
            f"- {row['zh']}，{row.get('conference') or '分区未知'}第 {seed}，抓取时 {record}，胜场差 {row.get('gb') or '—'}。"
        )
    lines.append("")
    return "\n".join(lines)


def _news(bundle: dict) -> str:
    lines = ["## 资讯与原声", ""]
    recaps = bundle.get("recaps") or []
    quotes = bundle.get("quotes") or []
    if not recaps and not quotes:
        lines.append("赛后稿没有取到。这一节不编导语，也不编引语。")
        lines.append("")
    else:
        lines.append("赛后综述是链接和导语，不是采访全文。导语来自来源页面，本报不把它改写成自己的判断。")
        lines.append("")
        for recap in recaps:
            if recap.get("url") and recap.get("headline"):
                lines.append(f"- [{recap['headline']}]({recap['url']})")
            elif recap.get("headline"):
                lines.append(f"- {recap['headline']}（没有链接）")
        lines.append("")
        ledes = [recap for recap in recaps if recap.get("lede") and recap.get("focus")]
        for recap in ledes[:2]:
            lines.append(f"> 综述导语：{recap['lede']}")
            lines.append(f"> 来源：{recap['url']}")
            lines.append("")
    if quotes:
        lines.append("直接引语只保留正文里不少于 12 个字符的引号内容。更短的片段不收。")
        lines.append("")
        for quote in quotes[:5]:
            speaker = f"{quote['speaker']}：" if quote.get("speaker") else "发言人未在引号前写明："
            lines.append(f"- {speaker}“{quote['text']}” [来源]({quote['url']})")
        lines.append("")
    elif recaps:
        lines.append("已核对赛后正文。没有足够完整的直接引语，所以不放原声。短于 12 个字符的引号片段没有凑成一节。")
        lines.append("")
    headlines = bundle.get("headlines") or []
    if headlines:
        lines.append("同一窗口里的其他媒体标题，只作链接，不当成事实：")
        lines.append("")
        for item in headlines[:4]:
            if item.get("url"):
                lines.append(f"- [{item['headline']}]({item['url']})")
            else:
                lines.append(f"- {item['headline']}")
        lines.append("")
    if bundle.get("rumors_skipped"):
        lines.append(f"另有 {bundle['rumors_skipped']} 条标题以 Sources 起头。匿名信源的断言没有转述。")
        lines.append("")
    return "\n".join(lines)


def _x(bundle: dict) -> str:
    payload = bundle.get("x") or {}
    lines = ["## 相关帖文", "", payload.get("note") or "X 一节没有结果。", ""]
    for post in payload.get("posts") or []:
        who = post.get("name") or "未命名"
        user = f"@{post['username']}" if post.get("username") else ""
        link = f" [原帖]({post['url']})" if post.get("url") else ""
        flag = "（帖文较长，这里截断）" if post.get("truncated") else ""
        lines.append(f"- {who} {user}：{post.get('text')}{flag}{link}")
    if payload.get("posts"):
        lines.append("")
    return "\n".join(lines)


def _figures(bundle: dict) -> str:
    lines = ["## 图", ""]
    files = bundle.get("figure_files") or []
    if not files:
        note = (bundle.get("figure_run") or {}).get("note") or "这次没有生成图。"
        lines.append(note)
        lines.append("")
        return "\n".join(lines)
    lines.append("下面嵌的是带标题的 annotated 版。同名 `-clean.pdf` 和 `-clean.png` 去掉了标题、副标题和说明，数据和几何不变。热图描边不超过 0.25 磅。")
    lines.append("")
    for item in files:
        lines.append(f"### {item['title']}")
        lines.append("")
        lines.append(f"![{item['title']}]({item['png']})")
        lines.append("")
    skipped = bundle.get("figure_skips") or []
    if skipped:
        lines.append("没有进这 8 张的类型：")
        lines.append("")
        for row in skipped:
            lines.append(f"- {row}")
        lines.append("")
    if (bundle.get("figure_run") or {}).get("note"):
        lines.append(bundle["figure_run"]["note"])
        lines.append("")
    return "\n".join(lines)


def _sources(bundle: dict) -> str:
    lines = ["## 来源与缺失", ""]
    lines.append(f"抓取时间 {_clock(bundle.get('generated_at'))}。识别用的 User-Agent 是 `nba-daily-brief/0.1`。")
    lines.append("")
    for source in bundle.get("sources") or []:
        lines.append(f"- {source['name']}：{source['url']}")
    if bundle.get("cdn_note"):
        lines.append(f"- {bundle['cdn_note']}")
    lines.append("")
    audits = bundle.get("audits") or []
    if audits:
        lines.append("核对：")
        lines.append("")
        for row in audits:
            lines.append(f"- {row}")
        lines.append("")
    failures = bundle.get("failures") or []
    if failures:
        lines.append("这些请求失败了，对应的数字没有被补上：")
        lines.append("")
        for failure in failures:
            status = f" HTTP {failure['status']}" if failure.get("status") else ""
            lines.append(f"- {failure.get('source')}{status}：{failure.get('error')} ({failure.get('url')})")
        lines.append("")
    else:
        lines.append("本次列出的来源请求没有记录到失败。")
        lines.append("")
    lines.append("重跑同一天会覆盖 `reports/" + bundle["slate"] + "/`，不会另存一份。")
    lines.append("")
    return "\n".join(lines)


def _focus(bundle: dict) -> dict | None:
    return _by_id(bundle, bundle.get("featured_id")) or _judgment_game(bundle)


def _judgment_game(bundle: dict) -> dict | None:
    return _by_id(bundle, (bundle.get("judgment") or {}).get("game_id"))


def _by_id(bundle: dict, game_id: str | None) -> dict | None:
    if not game_id:
        return None
    for game in bundle.get("games") or []:
        if game.get("id") == game_id:
            return game
    return None


def _match(game: dict) -> str:
    home = (game.get("home") or {}).get("zh") or "?"
    away = (game.get("away") or {}).get("zh") or "?"
    return f"{away} @ {home}"


def _injury_is_current(item: dict, generated: str | None) -> bool:
    updated = _parse_stamp(item.get("updated"))
    moment = _parse_stamp(generated)
    if updated is None or moment is None:
        return True
    return abs((moment - updated).total_seconds()) <= 21 * 24 * 3600


def _parse_stamp(value: str | None):
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _tip(value: str | None) -> str:
    if not value:
        return "时间未知"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(SHANGHAI)
    except ValueError:
        return value
    return moment.strftime("%m-%d %H:%M")


def _clock(value: str | None) -> str:
    if not value:
        return "时间未知"
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(SHANGHAI)
    except ValueError:
        return value
    return moment.strftime("%Y-%m-%d %H:%M")
