<p align="center"><img src="figures/cover.png" alt="2026.12.04 画报封面：76人 98，老鹰 107。9个百分点。" width="640"></p>

# 效率分开的那一场

老鹰 107–98 76人。真实命中率相差 8.8 个百分点。

*2026-12-04 · 2026-12-05 23:19 亚洲/上海 · 已结束 2 场*

单场样本很吵，观察和解释分开。完整公式与坐标在[方法说明](../../docs/methods.md)。想按版式看这一期，打开 [issue.html](issue.html)。

## 今夜判断

**老鹰以 107–98 击败76人，分差和真实命中率是对齐的。**

观察。净胜 9 分。胜方 TS% 59.9%，负方 51.0%，相差 +8.8 个百分点。eFG% 分别为 56.8% 和 44.7%。有效命中率与真实命中率同向。

解释。在这场的估算回合里，得分效率和记分板上的分差指向同一侧。这不证明赢球只靠投篮，只说明这一晚这一场，效率差已经大到不能忽略。

这是这一晚的描述，不是球员或球队的稳定能力。真实命中率和四要素在单场里波动很大，后文不再把它们说成趋势。

证据：

- 比分：老鹰以 107–98 击败76人。
- TS%：老鹰 59.9%，76人 51.0%。
- eFG%：老鹰 56.8%，76人 44.7%。
- ESPN 领先变化次数：3。
- 估算百回合得分：老鹰进攻 111.2 / 防守 101.9，76人进攻 101.9 / 防守 111.2。攻防评分用两队估算回合的平均值，不是官方 tracking。

这一判断只解释上面这一场，不自动覆盖同夜每一场。TS% 把罚球算进得分效率，式子在方法说明。

## 当晚场次

封面故事只占一场。下面每场用终场和一到两个能核对的事实带过，不另起一篇。

**封面 · 76人 98–107 老鹰**

封面和今夜判断写的是这场，这里不重复展开。

**马刺 129–122 独行侠**

TS% 63.7% 对 57.2%，差了 6.6 个百分点。Victor Wembanyama 得到 40 分，TS% 74.9%，出手 21 次。

## 赛果

同一晚的比分再列成表，客队在前。胜者单独一列。

| 开球（上海） | 客 @ 主 | 比分（客–主） | 胜者 | 胜方 TS% | 负方 TS% |
| --- | --- | --- | --- | --- | --- |
| 12-05 08:00 | 76人 @ 老鹰 | 98–107 | 老鹰 | 59.9% | 51.0% |
| 12-05 10:30 | 马刺 @ 独行侠 | 129–122 | 马刺 | 63.7% | 57.2% |

当夜球队 TS% 的中位数是 58.5%，一场一条，共 4 个球队-场次，没有按回合加权。

## 效率对照

eFG% 只看投篮，TOV% 越低越好，ORB% 是进攻篮板占可抢篮板的比例，FTA/FGA 是罚球相对出手。ORtg / DRtg 是估算的每百回合得分和失分，不是官方回合。式子在方法说明。

焦点是马刺以 129–122 击败独行侠。中位数含本场，是对照，不是赛季基线。

| 指标 | 独行侠 | 马刺 | 当夜中位数 |
| --- | --- | --- | --- |
| TS% | 57.2% | 63.7% | 58.5% |
| eFG% | 53.1% | 60.2% | 54.9% |
| TOV% | 8.6% | 6.5% | 9.0% |
| ORB% | 31.9% | 16.7% | 22.6% |
| FTA/FGA | 22.7% | 34.1% | 26.4% |
| ORtg | 120.3 | 127.2 | 115.8 |
| DRtg | 127.2 | 120.3 | 115.8 |

独行侠本场 TS% 57.2%，抓取时赛季场均推算 TS% 56.8%（2026-27，22 场）。和赛季累计的差距小于 3 个百分点，留在单场噪声里，不写成状态变化。

马刺本场 TS% 63.7%，抓取时赛季场均推算 TS% 58.3%（2026-27，24 场）。相差 +5.4 个百分点。赛季数字包含本场；如果抓取前还有更晚的比赛已经结束，那些场次也在里面。

判断里提到的另一场是老鹰以 107–98 击败76人。

老鹰本场 TS% 59.9%，抓取时赛季场均推算 TS% 55.9%（2026-27，22 场）。相差 +4.0 个百分点。赛季数字包含本场；如果抓取前还有更晚的比赛已经结束，那些场次也在里面。

76人本场 TS% 51.0%，抓取时赛季场均推算 TS% 57.1%（2026-27，24 场）。相差 -6.1 个百分点。赛季数字包含本场；如果抓取前还有更晚的比赛已经结束，那些场次也在里面。

## 热区与出手结构

下面是 马刺 @ 独行侠 对得上播报距离的 186 个出手，剔掉了 52 个对不上的点。
色块比的是和同夜其他比赛的差距，不含本场。少于 8 次的区域不进图，分母仍写在这里。

- 独行侠：底角三分 4/14（28.6%）；弧顶三分 9/29（31.0%）；限制区 24/36（66.7%）；中距离 8/18（44.4%）。
- 马刺：中距离 18/25（72.0%）；弧顶三分 8/23（34.8%）；底角三分 4/13（30.8%）；限制区 17/28（60.7%）。

## 被忽视的回合

老鹰的 Dyson Daniels 使用率只有 15.9%，TS% 为 85.0%，出手 10 次，出场 38 分钟。低使用率上的高命中很不稳定，这里只把它当作没有进入主叙事的一场效率，而不是被埋没的核心。

独行侠有 44.3% 的出手来自三分，三分命中率只有 30.2%（13 / 43）。限制区是 24 / 36，命中率 66.7%。出手结构和这些出手的命中不是一回事：三分占得多，并不等于三分打得好。

## 开拓者

开拓者在 2026-12-04 没有比赛。

下一场：12-06 11:00 主场对灰熊，未开始。

下面是开球时间不晚于这个日期的近五场，比分来自赛程页，不等同于 ESPN 赛程日：

- 11-26 11:00 主场对马刺，胜 116–111。
- 11-28 10:30 主场对勇士，胜 116–94。
- 11-30 07:00 主场对鹈鹕，胜 112–109。
- 12-02 12:00 主场对森林狼，负 104–113。
- 12-04 11:00 主场对爵士，胜 118–109。

## 伤停

- 独行侠 Marcus Sasser，Leg，未出场。（ESPN）
- 独行侠 Caleb Martin，踝，未出场。（ESPN）
- 独行侠 Tarik Biberovic，脚跟，未出场。（ESPN）
- 独行侠 Dereck Lively II，脚，未出场。（ESPN）

## 排名语境

下面的顺位取自 2026-12-05 23:19 的 ESPN 排名。它不是比赛日结束那一刻的冻结表；如果此后还有比赛结束，顺位已经变了。

- 独行侠，西部第 8，抓取时 12-10，胜场差 6。
- 马刺，西部第 1，抓取时 19-5，胜场差 -。
- 开拓者，西部第 5，抓取时 15-7，胜场差 3。
- 老鹰，东部第 4，抓取时 14-8，胜场差 3。
- 76人，东部第 1，抓取时 18-6，胜场差 -。

## 资讯与原声

赛后综述是链接和导语，不是采访全文。导语来自来源页面，本报不把它改写成自己的判断。

- [Wiggins scores 18 in fourth quarter, spoils LeBron's 28 as Hawks beat 76ers 107-98 in NBA Cup](http://www.espn.com/nba/recap?gameId=401909450)
- [Wembanyama scores 40 to lead the Spurs to a 129-122 win over the Mavericks in NBA Cup quarterfinals](http://www.espn.com/nba/recap?gameId=401909451)

> 综述导语：Aaron Wiggins scored all 18 of his points in the fourth quarter to lead the Atlanta Hawks to a 107-98 win over the Philadelphia 76ers in the quarterfinals of the NBA Cup on Friday night.
> 来源：http://www.espn.com/nba/recap?gameId=401909450

> 综述导语：Victor Wembanyama had 40 points, six rebounds and two blocks and Dylan Harper had 31 points as the San Antonio Spurs beat the Dallas Mavericks 129-122 in an NBA Cup quarterfinals game Friday night.
> 来源：http://www.espn.com/nba/recap?gameId=401909451

已核对赛后正文。没有足够完整的直接引语，所以不放原声。短于 12 个字符的引号片段没有凑成一节。

同一窗口里的其他媒体标题，只作链接，不当成事实：

- [Victor Wembanyama calls Spurs' starting five NBA's best after scoring 40 in win](https://www.espn.com/nba/story/_/id/50690481/victor-wembanyama-calls-spurs-starting-five-nba-best-nba-cup-win)
- [2026 NBA Cup: Schedule, scores, quarterfinal matchups and updates](https://www.espn.com/nba/story/_/id/49577473/2026-nba-season-tournament-cup-format-highlights-updates)
- [Wembanyama scores 40 to lead the Spurs to a 129-122 win over the Mavericks in NBA Cup quarterfinals](http://www.espn.com/nba/recap?gameId=401909451)
- [Hawks end Sixers' perfect run in clutch games, advance to NBA Cup semifinals](https://www.espn.com/nba/story/_/id/50690040/hawks-rally-sixers-clutch-advance-nba-cup-semifinals)

## 相关帖文

已用当晚球员、当值主教练和 ESPN 记者与评论员的官方账号查询 X 最近搜索，这个时间窗里没有可引用的帖文。

## 图

封面在最上面，不重复。下面是分析图的 annotated 版；同名 `-clean` 去掉标题和说明，数据和几何不变。

### 马刺 @ 独行侠的出手位置

![马刺 @ 独行侠的出手位置](figures/shot-hotspot-annotated.png)

### 马刺与独行侠的区域效率

![马刺与独行侠的区域效率](figures/zone-efficiency-annotated.png)

### 马刺 @ 独行侠的分差

![马刺 @ 独行侠的分差](figures/lead-tracker-annotated.png)

### 马刺 @ 独行侠的四要素

![马刺 @ 独行侠的四要素](figures/four-factors-annotated.png)

### 使用率与真实命中率

![使用率与真实命中率](figures/usage-ts-annotated.png)

### 分节得分

![分节得分](figures/quarter-heat-annotated.png)

### 终场分差

![终场分差](figures/point-diff-annotated.png)

### 马刺 @ 独行侠的助攻连接

![马刺 @ 独行侠的助攻连接](figures/assist-links-annotated.png)

没有进这 8 张的类型：

- 出场时间：数据够用，但当晚优先保留了前面的 8 张。
- 单场攻防评分：数据够用，但当晚优先保留了前面的 8 张。
- 胜率位置：数据够用，但当晚优先保留了前面的 8 张。
- 球员技术热图：这一天的数据不够，或样本低于图的门槛，已跳过。
- 球队技术相关：已有投篮坐标，不再用一场里的代数相关代替热区。

## 来源与缺失

这一期是默认选择：亚洲/上海时间下，最近一个全部比赛已经结束的 ESPN 赛程日。

抓取时间 2026-12-05 23:19。识别用的 User-Agent 是 `nba-daily-brief/0.1`。

- ESPN scoreboard（探测赛历）：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261205&limit=100
- ESPN 赛程日 2026-12-04：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261204&limit=100
- ESPN summary PHI @ ATL：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909450
- ESPN summary SA @ DAL：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/summary?event=401909451
- ESPN standings：https://site.api.espn.com/apis/v2/sports/basketball/nba/standings
- 开拓者赛程：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/por/schedule
- DAL 赛季技术统计：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/6/statistics
- SA 赛季技术统计：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/24/statistics
- ATL 赛季技术统计：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/1/statistics
- PHI 赛季技术统计：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/20/statistics
- POR 赛季技术统计：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/teams/22/statistics
- 赛后稿 Wiggins scores 18 in fourth quarter, spoils LeBron's 28 as Hawks beat 76ers 107-98 in NBA Cup：http://www.espn.com/nba/recap?gameId=401909450
- 赛后稿 Wembanyama scores 40 to lead the Spurs to a 129-122 win over the Mavericks in NBA Cup quarterfinals：http://www.espn.com/nba/recap?gameId=401909451
- ESPN NBA news：https://site.api.espn.com/apis/site/v2/sports/basketball/nba/news?limit=20
- cdn.nba.com 的当日记分板没有取到（常见是 403 或超时）。本报比分不用它，也不把失败补成数字。

核对：

- SA @ DAL 的领先变化，ESPN 为 2，按逐回合比分重数为 6。图用逐回合比分。

这些请求失败了，对应的数字没有被补上：

- NBA CDN scoreboard HTTP 403：HTTP 403 (https://cdn.nba.com/static/json/liveData/scoreboard/todaysScoreboard_00.json)

重跑同一天会覆盖 `reports/2026-12-04/`，不会另存一份。
