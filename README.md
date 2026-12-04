# NBA 每日简报

无人值守的一天一份中文画报。命令拉完当天公开数据，先出封面，再写 `reports/YYYY-MM-DD/report.md`，并用 R / ggplot2 画分析图。同目录的 `issue.html` 是同一期的版式页。

仓库是公开的。合并并开始每日运行之后，简报、短引语和帖文节选都会公开。不要把 token、`.env` 或私人路径提交进来。

## 编辑标准

简报先给一条当晚判断，再用数字支撑。判断和「被忽视的回合」都由固定门槛生成：门槛不到，就写明没有第二条故事，而不是补一句好听的话。

- 优先写效率、对照和样本边界。TS%、eFG%、四要素、区域命中率相对同夜其他比赛、估算的百回合得分，都比单纯的得分榜重要。
- 观察和解释分开。单场很吵的地方会直接说。
- 不编造比分、引语、伤停或引用。接口失败就在「来源与缺失」里留白。
- 开拓者当天打了，或赛程上还有下一场，就保留一节短的「开拓者」。全篇仍然覆盖所有已结束的比赛。
- 标题以 `Sources:` 开头的匿名信源稿不转述。
- 固定栏目：封面、今夜判断、当晚场次、赛果、效率对照、热区与出手结构、被忽视的回合、开拓者、排名语境、资讯与原声、相关帖文、图、来源与缺失。伤停只有焦点战确有缺阵时才出现，而且很短。
- 正文用更短的句子。长公式留在方法说明，正文只在第一次需要时说一句这个数在比什么。

公式和门槛写在 [docs/methods.md](docs/methods.md)。每天的简报都会链到它。

## 图的菜单

风格跟公开技能 [r-academic-plots](https://github.com/yang1266566556/prototypes/tree/main/skills/r-academic-plots) 一致。本仓库只收了复用所需的 `scripts/academic_plot_helpers.R` 和 `references/style-guide.md`，没有私人书稿或本机路径。

白底，不用彩虹色。连续量用 cassatt、hiroshige 或 bluegreen；有正负或相关时用 rdbu，并把 0 放在中间。每张图同时导出 `-clean` 与 `-annotated`，以及 PDF 和 600 dpi PNG。clean 版没有标题和说明，数据和几何与 annotated 相同。热图描边低于 0.25 磅。

每天按下面的顺序，挑数据真正够用的前 8 张，其余跳过并在简报里写原因：

1. `shot_hotspot`：焦点比赛的出手热区。格子是出手次数，不是命中率。
2. `zone_efficiency`：限制区、中距离、底角三分、弧顶三分，相对同夜其他比赛的命中率差。
3. `lead_tracker`：分差走势。优先胶着或领先反复变化的那场。
4. `four_factors`：焦点比赛的 eFG%、TOV%、ORB%、FTA/FGA，横线是当夜中位数。
5. `usage_ts`：出场至少 12 分钟的球员，使用率对真实命中率。
6. `quarter_heat`：分节得分。
7. `point_diff`：终场分差。
8. `assist_links`：play-by-play 里反复出现的助攻对。不够就不画，也不把稀疏传球画成网络。
9. `minutes_load`：焦点球队的出场时间。
10. `ortg_drtg`：单场进攻评分对防守评分。
11. `standings`：出场球队在抓取时刻的胜率。
12. `player_heat`：焦点球队轮换内部的 z 分数。
13. `correlation`：只有缺少投篮坐标、且至少有 16 个球队-场次时才考虑。

焦点比赛优先是开拓者；他们没打时，用终场分差最小的那场。

## 封面

每天在分析图之外另出一张封面，放在简报最上面。它由 `scripts/render_cover.R` 用 ggplot2 画成竖版海报：刊头「NBA 画报」、日期、一句大标题、两队队名和比分、半场弧线。封面永远只留给焦点战或当日球星，不放当晚其他场次，也不做全联盟比分条。两队各有一条自己的队色，字号相同，避免整张海报只剩胜方一种颜色。没有球员肖像，也不调用图像模型或付费素材。

判断落在一场上时，封面就是这场。只有判断本身不是单场、且有人得到至少 40 分时，才改成当日最佳，版面上只有名字和那个数字。2026-11-29 的封面是开拓者落后 15 分后 112–109 赢下鹈鹕。同夜其余终场写在正文「当晚场次」，不写在封面上。伤停只留焦点战里真正没上场的几个人，一行一个；没有值得写的就不单开一节。

文件是 `reports/YYYY-MM-DD/figures/cover.png` 和同名 PDF。GitHub Actions 不需要额外的 secret。手动运行时如果填了日期，只生成那一天；这一天的报告已经完整就会跳过，不覆盖封面和 X 一节。留空则走下面的自动补写。不要对 `main` 触发。仓库 secret 只在 Actions 里注入，本地或云端代理重跑时如果环境里没有 token，帖文一节会写明省略。

## 本地运行

在仓库根目录：

```bash
python -m nba_daily_brief
python -m nba_daily_brief --date 2026-11-29
python -m unittest discover -s tests -v
```

不写 `--date` 时，用亚洲/上海的当前日期，检查含今天在内的最近 7 个日历日。只生成「ESPN 上已经全部结束」且「`reports/YYYY-MM-DD/` 还不完整」的赛程日。已经完整的目录会跳过，不覆盖，也不另存一份。

一份报告算完整，需要同时有这些条件：

- `report.md` 和 `issue.html` 非空
- `data/brief.json` 能解析，其中的 `slate` 与目录名一致，而且记录的比赛都已结束、至少有一场终场
- 正常出图时还有非空的 `figures/cover.png`

`--skip-figures` 不要求封面。这样写出的文字目录，下次正常出图仍会补封面。比赛还没全部结束就写下来的目录也不算完整，下次会重写。要强制重做一份已经完整的报告，先删掉那个日期目录。`--date` 只处理填入的那一天，目录已完整则跳过。

Python 只需要 3.11 及以上的标准库，没有第三方包。见 `requirements.txt`。

R 图需要本机已有这些包，脚本自己不会调用 `install.packages()`：

```bash
sudo apt-get install -y r-base r-cran-ggplot2 r-cran-scales r-cran-jsonlite r-cran-ragg fonts-noto-cjk
```

版本见 `scripts/r-packages.txt`。中文标注使用 `Noto Sans CJK SC`。没有 R 时可以加 `--skip-figures`，文字和 `data/brief.json` 仍会写，图的位置会说明没有画。

## 数据从哪来

主要是 ESPN 网站公开的 scoreboard、summary、standings、球队技术统计和赛程 JSON，加上赛后稿接口。请求使用 `User-Agent: nba-daily-brief/0.1`，失败会退避重试。这些接口没有公开的速率合同，可能变更或返回 403。

`cdn.nba.com` 只做探测。构建样本时它返回 403，因此比分不依赖它。`stats.nba.com` 不在每日请求里。投篮坐标来自 ESPN play-by-play，并与播报的英尺数核对。细节在方法说明。

## GitHub Actions

工作流是 `.github/workflows/daily-brief.yml`。

定时有两次，都避开第 0 分钟。GitHub 在整点负载高时会推迟 schedule，推迟太久的排队任务可能被直接丢掉，而且不会自动补跑。

| 角色 | cron（UTC） | UTC | 亚洲/上海 |
| --- | --- | --- | --- |
| 主定时 | `17 6 * * *` | 06:17 | 14:17 |
| 同日备份 | `47 10 * * *` | 10:47 | 18:47 |

14:17 沿用原来下午出报的时段。美国西部较晚开球的比赛有时要到上海时间傍晚才全部终场，所以 18:47 再看一次。两次都没排上时，下一次成功运行仍会补窗口里的缺口。

- 手动运行可以可选填 `YYYY-MM-DD`。
- 留空是自动补写：最近 7 个上海日历日里，已经全部结束、但报告还不完整的赛程日都会生成。已完整的日期跳过。
- 填了日期就只处理那一天。该日报告已完整则跳过，不会顺带改写别的日期。窗口之外的旧日期也可以这样补。
- 运行时安装 Python 3.12 和上面的 R 包，执行 `python -m nba_daily_brief`，再把 `reports/` 里的新目录提交回当前分支。同一次运行写出多天时，提交说明会带上这些日期。

GitHub 只在默认分支上执行 schedule。这份工作流进 `main` 之前，定时任务不会跑，也不会自动往 `main` 推简报。合并之后，每日运行才会开始把新的一天提交到 `main`。请在确认草稿之前不要手动对 `main` 触发这个工作流。

手动运行时如果填了日期，用的是 workflow 的 `date` 输入。留空则和本地不写 `--date` 一样。

## 配置 X_BEARER_TOKEN

相关帖文只走 X 官方最近搜索 `GET https://api.x.com/2/tweets/search/recent`。查询只用已核实的官方账号（当晚出场的球员、当值主教练、ESPN 记者与评论员的 `from:`），不用 Heat、Spurs 这类绰号。名单和来源在 `nba_daily_brief/data/x_handles.json`。没有 token 时，简报会写明这一节省略，其余部分照常生成。不要去抓 X 的网页。报告一旦完整，之后的运行会跳过这一天，不会为了补上帖文而重写。

本地：

```bash
export X_BEARER_TOKEN="从 X 开发者后台复制的 bearer token"
python -m nba_daily_brief
```

`TWITTER_BEARER_TOKEN` 会当作同一个值。不要把 token 写进仓库或命令行历史里打算提交的文件。`.gitignore` 已经忽略 `.env`。

GitHub：

1. 打开仓库的 Settings → Secrets and variables → Actions。
2. New repository secret。
3. Name 填 `X_BEARER_TOKEN`，Value 填 bearer token。
4. 工作流通过 `${{ secrets.X_BEARER_TOKEN }}` 注入。日志里不会也不应该打印它。

最近搜索通常需要付费 API 层级。token 存在但接口返回 401、402、403 或 429 时，简报只记录状态码和原因，不编造帖文。

## 样本

如果环境能取到数据，`reports/` 里会有最近一个已结束赛程日的真实简报和图。数字以那天的 `data/brief.json` 为准。接口失败时，简报会写失败原因，不会用假图填上。
