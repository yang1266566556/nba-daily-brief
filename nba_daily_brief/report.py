"""Render the Chinese daily memo from an already-parsed bundle."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from nba_daily_brief.recaps import slate_notes
from nba_daily_brief.textutil import num, pct, pp, result_phrase, winner_loser
from nba_daily_brief.x_source import section_note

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
    "Heel": "脚跟",
}
KEEP_STATUS = set(STATUS_ZH)


def render_report(bundle: dict) -> str:
    if not any(game.get("final") for game in bundle.get("games") or []):
        return _empty(bundle)
    parts = [
        _header(bundle),
        _judgment(bundle),
        _slate(bundle),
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
    cover = bundle.get("cover") or {}
    lines = []
    image = (bundle.get("figure_run") or {}).get("cover")
    if image:
        lines.extend(
            [
                f'<p align="center"><img src="{image}" alt="{cover.get("alt") or "封面"}" width="640"></p>',
                "",
            ]
        )
    lines.extend(
        [
            f"# {cover.get('issue_title') or '今天没有终场'}",
            "",
            cover.get("dek") or f"ESPN 赛程日 {slate} 没有已结束的 NBA 比赛。",
            "",
            f"*{_dateline(bundle, 0)}*",
            "",
        ]
    )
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
    cover = bundle.get("cover") or {}
    href = bundle.get("methods_href", "../docs/methods.md")
    lines = []
    image = (bundle.get("figure_run") or {}).get("cover")
    if image:
        alt = cover.get("alt") or "本期封面"
        lines.extend(
            [
                f'<p align="center"><img src="{image}" alt="{alt}" width="640"></p>',
                "",
            ]
        )
    title = cover.get("issue_title") or f"画报 · {bundle['slate']}"
    dek = cover.get("dek") or f"已结束 {len(finals)} 场。"
    open_games = [game for game in bundle["games"] if not game.get("final")]
    if open_games:
        dek += f" 另有 {len(open_games)} 场还没结束，不放进效率。"
    lines.extend(
        [
            f"# {title}",
            "",
            dek,
            "",
            f"*{_dateline(bundle, len(finals))}*",
            "",
            f"单场样本很吵，观察和解释分开。完整公式与坐标在[方法说明]({href})。想按版式看这一期，打开 [issue.html](issue.html)。",
            "",
        ]
    )
    return "\n".join(lines)


def _judgment(bundle: dict) -> str:
    item = bundle.get("judgment") or {}
    lines = [
        "## 今夜判断",
        "",
        f"**{item.get('headline') or '没有形成判断。'}**",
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
    lines.append("这一判断只解释上面这一场，不自动覆盖同夜每一场。TS% 把罚球算进得分效率，式子在方法说明。")
    lines.append("")
    return "\n".join(lines)


def _slate(bundle: dict) -> str:
    notes = slate_notes(bundle)
    if not notes:
        return ""
    lines = [
        "## 当晚场次",
        "",
        "封面故事只占一场。下面每场用终场和一到两个能核对的事实带过，不另起一篇。",
        "",
    ]
    for note in notes:
        mark = "封面 · " if note.get("featured") else ""
        lines.append(f"**{mark}{note['heading']}**")
        lines.append("")
        lines.append(note["body"])
        lines.append("")
    return "\n".join(lines)


def _scores(bundle: dict) -> str:
    lines = [
        "## 赛果",
        "",
        "同一晚的比分再列成表，客队在前。胜者单独一列。",
        "",
    ]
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
            f"当夜球队 TS% 的中位数是 {pct(night['ts_median'])}，一场一条，共 {night.get('teams')} 个球队-场次，没有按回合加权。"
        )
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
        "eFG% 只看投篮，TOV% 越低越好，ORB% 是进攻篮板占可抢篮板的比例，FTA/FGA 是罚球相对出手。ORtg / DRtg 是估算的每百回合得分和失分，不是官方回合。式子在方法说明。",
        "",
    ]
    if not game or not (game["home"].get("box") and game["away"].get("box")):
        lines.append("焦点比赛没有完整的球队技术统计，这张对照表空着。")
        lines.append("")
        return "\n".join(lines)
    home, away = game["home"], game["away"]
    night = bundle.get("night") or {}
    lines.append(f"焦点是{result_phrase(game)}。中位数含本场，是对照，不是赛季基线。")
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
        f"下面是 {_match(game)} 对得上播报距离的 {len(game.get('shots') or [])} 个出手，剔掉了 {game.get('shot_reject', 0)} 个对不上的点。"
    )
    lines.append("色块比的是和同夜其他比赛的差距，不含本场。少于 8 次的区域不进图，分母仍写在这里。")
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
    """A short bulletin for the featured game only. Empty means omit the section."""
    game = _focus(bundle)
    if not game:
        return ""
    teams = {game["home"].get("abbr"), game["away"].get("abbr")}
    played = bundle.get("played_minutes") or {}
    bullets: list[str] = []
    seen: set[str] = set()
    for item in bundle.get("injuries") or []:
        if item.get("team") not in teams:
            continue
        if item.get("status") not in {"Out", "Doubtful"}:
            continue
        if played.get(item.get("id")):
            continue
        name = item.get("name") or ""
        if not name or name in seen:
            continue
        seen.add(name)
        detail = item.get("detail") or ""
        bit = DETAIL_ZH.get(detail, detail)
        status = "未出场" if item.get("status") == "Out" else "出战成疑"
        extra = f"{bit}，" if bit else ""
        bullets.append(f"- {item.get('team_zh') or ''} {name}，{extra}{status}。（ESPN）")
        if len(bullets) >= 4:
            break
    for note in bundle.get("inactive_notes") or []:
        if len(bullets) >= 4:
            break
        if not any(note.startswith(side.get("zh") or "\0") for side in (game["home"], game["away"])):
            continue
        if any(name and name in note for name in seen):
            continue
        reason = note.split("：", 1)[-1].strip().upper()
        if reason in {"", "COACH'S DECISION", "COACHSDECISION"}:
            continue
        reason_zh = {"ILLNESS": "病", "INJURY": "伤", "REST": "休息", "PERSONAL": "个人原因"}.get(reason, reason.title())
        who = note.split("：", 1)[0].strip()
        seen.add(who)
        bullets.append(f"- {who}，{reason_zh}，未出场。（ESPN box score）")
    if not bullets:
        return ""
    return "## 伤停\n\n" + "\n".join(bullets) + "\n"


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
    lines = ["## 相关帖文", "", section_note(payload), ""]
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
    lines.append("封面在最上面，不重复。下面是分析图的 annotated 版；同名 `-clean` 去掉标题和说明，数据和几何不变。")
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
    reason = {
        "latest_completed": "这一期是默认选择：亚洲/上海时间下，最近一个全部比赛已经结束的 ESPN 赛程日。",
        "backfill": "这一期是补写：自动运行会检查最近 7 个亚洲/上海日历日，补上已经全部结束、但还没有完整报告的赛程日。这一天不是其中最新的一个。",
        "requested": "这一期的赛程日由命令指定。",
        "no_completed_slate": "回看窗口里没有找到全部结束的赛程日。",
    }.get(bundle.get("selection"))
    lines = ["## 来源与缺失", ""]
    if reason:
        lines.append(reason)
        lines.append("")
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
    lines.append(
        "若 `reports/"
        + bundle["slate"]
        + "/` 已经完整，再次运行会跳过，不覆盖。缺了正文或当时比赛还没全部结束时，下次会重写这一天。"
    )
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


def _dateline(bundle: dict, n_finals: int) -> str:
    return (
        f"{bundle['slate']} · {_clock(bundle.get('generated_at'))} 亚洲/上海 · "
        f"已结束 {n_finals} 场"
    )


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
