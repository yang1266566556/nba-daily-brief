"""Recent search against the official X API, limited to known accounts.

Posts come from three groups: players who appeared in that night's games,
head coaches of the teams that played, and ESPN NBA reporters or
commentators. Handles live in data/x_handles.json. Each one cites a public
source. Names that do not match a verified handle are skipped.

There is no web-scrape fallback and no keyword search on team nicknames.
"""

from __future__ import annotations

import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

from nba_daily_brief.http_util import USER_AGENT
from nba_daily_brief.teams import canonical_abbr, en_full_names

SEARCH_URL = "https://api.x.com/2/tweets/search/recent"
DIRECTORY_PATH = Path(__file__).with_name("data") / "x_handles.json"
QUERY_LIMIT = 512
MAX_QUERIES = 8
QUERY_TAIL = " lang:en -is:retweet -is:reply"
EXCERPT_CHARS = 180
MAX_POSTS = 6
HANDLE_RE = re.compile(r"^[A-Za-z0-9_]{1,15}$")

OK_NOTE = (
    "下面是短摘录，来自当晚出场的球员、当值主教练，或 ESPN 的记者与评论员，并附上原帖。"
    "只收录已核实的官方账号，不是按队名关键词去搜的。"
)
EMPTY_NOTE = (
    "已用当晚球员、当值主教练和 ESPN 记者与评论员的官方账号查询 X 最近搜索，"
    "这个时间窗里没有可引用的帖文。"
)
NO_HANDLES_NOTE = (
    "当晚出场的球员和当值主教练对不上已核实的官方账号，ESPN 名单里也没有可用账号，"
    "所以没有发起搜索。没有编造用户名。"
)
NO_TOKEN_NOTE = (
    "这次运行的环境里没有 X_BEARER_TOKEN（或等价的 TWITTER_BEARER_TOKEN），"
    "相关帖文省略，也不抓取网页。仓库里的 Actions secret 不会进入这次生成；"
    "在这个分支上重跑同一天时，secret 会写进同一份 reports 目录。"
)


def load_token() -> str | None:
    for name in ("X_BEARER_TOKEN", "TWITTER_BEARER_TOKEN"):
        value = os.environ.get(name)
        if value and value.strip():
            return value.strip()
    return None


def load_directory(path: Path | None = None) -> dict:
    source = path or DIRECTORY_PATH
    if not source.exists():
        return {"players": [], "coaches": [], "espn": []}
    payload = json.loads(source.read_text(encoding="utf-8"))
    return {
        "players": list(payload.get("players") or []),
        "coaches": list(payload.get("coaches") or []),
        "espn": list(payload.get("espn") or []),
    }


def normalize_name(value: str | None) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower().replace("'", "").replace("’", "").replace("`", "")
    text = text.replace(".", "")
    text = text.replace("-", " ")
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    return " ".join(text.split())


def match_player(name: str | None, team: str | None, directory: dict) -> dict | None:
    key = normalize_name(name)
    if not key:
        return None
    hits = [
        row
        for row in directory.get("players") or []
        if row.get("handle") and normalize_name(row.get("name")) == key
    ]
    if len(hits) == 1:
        return hits[0]
    if len(hits) > 1:
        same_team = [
            row for row in hits if canonical_abbr(row.get("team")) == canonical_abbr(team)
        ]
        if len(same_team) == 1:
            return same_team[0]
    return None


def match_coach(team: str | None, directory: dict) -> dict | None:
    key = canonical_abbr(team)
    if not key:
        return None
    hits = [
        row
        for row in directory.get("coaches") or []
        if row.get("handle") and canonical_abbr(row.get("team")) == key
    ]
    if len(hits) == 1:
        return hits[0]
    return None


def build_search_plan(
    games: list[dict],
    featured_id: str | None = None,
    directory: dict | None = None,
) -> dict:
    directory = directory if directory is not None else load_directory()
    featured_players: list[dict] = []
    featured_coaches: list[dict] = []
    other_players: list[dict] = []
    other_coaches: list[dict] = []
    seen: set[str] = set()

    def add(bucket: list[dict], row: dict | None, group: int) -> None:
        if not row:
            return
        handle = str(row.get("handle") or "")
        if not HANDLE_RE.fullmatch(handle):
            return
        key = handle.lower()
        if key in seen:
            return
        seen.add(key)
        bucket.append({**row, "handle": handle, "group": group})

    for game in games or []:
        featured = _is_featured(game, featured_id)
        player_bucket = featured_players if featured else other_players
        coach_bucket = featured_coaches if featured else other_coaches
        group = 0 if featured else 2
        coach_group = 1 if featured else 3
        for side in (game.get("away"), game.get("home")):
            if not side:
                continue
            for player in _chosen_players(side, featured=featured):
                add(player_bucket, match_player(player.get("name"), side.get("abbr"), directory), group)
            add(coach_bucket, match_coach(side.get("abbr"), directory), coach_group)
    espn = []
    for row in directory.get("espn") or []:
        add(espn, {**row, "kind": "espn"}, 4)

    featured_rows = featured_players + featured_coaches
    rest_rows = other_players + other_coaches + espn
    featured_queries = pack_handles([row["handle"] for row in featured_rows])
    rest_queries = pack_handles([row["handle"] for row in rest_rows])
    room = max(0, MAX_QUERIES - len(featured_queries))
    queries = featured_queries + rest_queries[:room]
    return {
        "queries": queries,
        "people": featured_rows + rest_rows,
        "truncated": len(rest_queries) > room,
        "phrases": slate_phrases(games or []),
    }


def pack_handles(handles: list[str]) -> list[str]:
    queries: list[str] = []
    current: list[str] = []
    for handle in handles:
        if not HANDLE_RE.fullmatch(handle):
            continue
        trial = current + [handle]
        if len(format_query(trial)) <= QUERY_LIMIT:
            current = trial
            continue
        if current:
            queries.append(format_query(current))
        current = [handle] if len(format_query([handle])) <= QUERY_LIMIT else []
    if current:
        queries.append(format_query(current))
    return queries


def format_query(handles: list[str]) -> str:
    body = " OR ".join(f"from:{handle}" for handle in handles)
    return f"({body}){QUERY_TAIL}"


def slate_phrases(games: list[dict]) -> list[str]:
    phrases: list[str] = []
    seen: set[str] = set()
    for game in games or []:
        for side in (game.get("home"), game.get("away")):
            if not side:
                continue
            for full_name in en_full_names(side.get("abbr")):
                _add_phrase(phrases, seen, full_name)
            for bucket in ("players", "inactive"):
                for player in side.get(bucket) or []:
                    _add_phrase(phrases, seen, player.get("name"))
    return phrases


def mentions_slate(text: str | None, phrases: list[str]) -> bool:
    haystack = normalize_name(text)
    if not haystack:
        return False
    for phrase in phrases:
        needle = normalize_name(phrase)
        if len(needle) < 5:
            continue
        if needle in haystack:
            return True
    return False


def keep_post(post: dict, author: dict | None, phrases: list[str]) -> bool:
    if not author:
        return False
    if author.get("kind") == "espn" or author.get("general"):
        return mentions_slate(post.get("text"), phrases)
    return True


def section_note(payload: dict | None) -> str:
    payload = payload or {}
    posts = payload.get("posts") or []
    note = (payload.get("note") or "").strip()
    if posts:
        if note and "没有结果" not in note:
            return note
        return OK_NOTE
    if note:
        return note
    return "X 一节没有结果。"


def fetch_posts(
    games: list[dict],
    window_start: datetime,
    window_end: datetime,
    featured_id: str | None = None,
    *,
    searcher=None,
    directory: dict | None = None,
    pause: float = 1.1,
) -> dict:
    caller = searcher
    if caller is None:
        token = load_token()
        if not token:
            return {"status": "skipped", "note": NO_TOKEN_NOTE, "posts": []}

        def caller(query: str, _token: str = token) -> dict:
            return _http_search(_token, query, window_start, window_end)

    plan = build_search_plan(games, featured_id, directory)
    queries = plan["queries"]
    if not queries:
        return {
            "status": "empty",
            "note": NO_HANDLES_NOTE,
            "posts": [],
            "queries": [],
        }
    authors = {row["handle"].lower(): row for row in plan["people"]}
    collected: list[dict] = []
    seen_ids: set[str] = set()
    errors: list[str] = []
    for index, query in enumerate(queries):
        if index and pause:
            time.sleep(pause)
        result = caller(query)
        if not result.get("ok"):
            errors.append(result.get("note") or "X 官方接口没有返回帖文。")
            if result.get("stop"):
                break
            continue
        for post in result.get("posts") or []:
            post_id = str(post.get("id") or "")
            if post_id and post_id in seen_ids:
                continue
            if not (post.get("text") or "").strip():
                continue
            author = authors.get(str(post.get("username") or "").lower())
            if not keep_post(post, author, plan["phrases"]):
                continue
            if _is_repost(post):
                continue
            if post_id:
                seen_ids.add(post_id)
            public = _public_post(post)
            public["group"] = (author or {}).get("group", 9)
            collected.append(public)
    collected.sort(key=lambda post: (post.get("group", 9), _stamp(post.get("created_at"))))
    posts = []
    for post in collected:
        posts.append({key: value for key, value in post.items() if key != "group"})
    posts = posts[:MAX_POSTS]
    if errors and not posts:
        return {
            "status": "error",
            "note": errors[0],
            "queries": queries,
            "posts": [],
        }
    if not posts:
        return {
            "status": "empty",
            "note": EMPTY_NOTE,
            "queries": queries,
            "posts": [],
        }
    note = OK_NOTE
    if errors:
        note = OK_NOTE + "有的查询没有完成，这里只保留已经取回的帖。"
    elif plan["truncated"]:
        note = OK_NOTE + "名单较长，靠后的账号这一轮没有全部查询；焦点战的球员和教练在查询里。"
    return {"status": "ok", "note": note, "query": queries[0], "queries": queries, "posts": posts}


def window_for(games: list[dict]) -> tuple[datetime, datetime]:
    tips = []
    for game in games:
        tip = game.get("tip")
        if not tip:
            continue
        try:
            tips.append(datetime.fromisoformat(tip.replace("Z", "+00:00")))
        except ValueError:
            continue
    if not tips:
        now = datetime.now(timezone.utc)
        return now - timedelta(hours=30), now - timedelta(seconds=30)
    start = min(tips) - timedelta(hours=6)
    end = max(tips) + timedelta(hours=18)
    # Recent search rejects an end_time in the future or too close to now.
    latest = datetime.now(timezone.utc) - timedelta(seconds=30)
    if end > latest:
        end = latest
    if start >= end:
        start = end - timedelta(hours=12)
    return start, end


def _http_search(token: str, query: str, window_start: datetime, window_end: datetime) -> dict:
    params = {
        "query": query,
        "max_results": "25",
        "start_time": window_start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_time": window_end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tweet.fields": "created_at,text,author_id,referenced_tweets",
        "expansions": "author_id",
        "user.fields": "name,username",
    }
    url = SEARCH_URL + "?" + urllib.parse.urlencode(params)
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Authorization": f"Bearer {token}",
            "Accept": "application/json",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = {
            401: "token 无效或已过期",
            402: "当前层级不包含最近搜索",
            403: "token 没有最近搜索权限，或被拒绝",
            429: "触发速率限制",
        }.get(exc.code, "请求失败")
        return {
            "ok": False,
            "stop": exc.code in {401, 402, 403, 429},
            "note": (
                f"已配置 token，但 X 官方接口返回 HTTP {exc.code}（{detail}）。"
                "这一节不编造帖文，也不改用网页抓取。"
            ),
        }
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "stop": False, "note": f"调用 X 官方接口失败（{exc}）。这一节不编造帖文。"}
    users = {
        user.get("id"): user
        for user in ((payload.get("includes") or {}).get("users") or [])
    }
    posts = []
    for tweet in payload.get("data") or []:
        author = users.get(tweet.get("author_id")) or {}
        posts.append(
            {
                "id": tweet.get("id"),
                "name": author.get("name"),
                "username": author.get("username"),
                "created_at": tweet.get("created_at"),
                "text": tweet.get("text") or "",
                "referenced_tweets": tweet.get("referenced_tweets") or [],
            }
        )
    return {"ok": True, "posts": posts}


def _chosen_players(side: dict, *, featured: bool) -> list[dict]:
    players = list(side.get("players") or [])
    if not featured:
        ranking = sorted(
            players,
            key=lambda player: ((player.get("pts") or 0), (player.get("minutes") or 0)),
            reverse=True,
        )
        top_names = {player.get("name") for player in ranking[:3]}
        players = [
            player
            for player in players
            if player.get("starter")
            or (player.get("pts") or 0) >= 20
            or (player.get("minutes") or 0) >= 28
            or player.get("name") in top_names
        ]
    return sorted(
        players,
        key=lambda player: (
            0 if player.get("starter") else 1,
            -(player.get("pts") or 0),
            -(player.get("minutes") or 0),
            player.get("name") or "",
        ),
    )


def _is_featured(game: dict, featured_id: str | None) -> bool:
    if featured_id is None:
        return False
    return str(game.get("id")) == str(featured_id)


def _add_phrase(phrases: list[str], seen: set[str], value: str | None) -> None:
    text = (value or "").strip()
    key = normalize_name(text)
    if len(key) < 5 or key in seen:
        return
    seen.add(key)
    phrases.append(text)


def _is_repost(post: dict) -> bool:
    for ref in post.get("referenced_tweets") or []:
        if ref.get("type") in {"retweeted", "replied_to"}:
            return True
    text = (post.get("text") or "").lstrip()
    return text.startswith("RT @")


def _public_post(post: dict) -> dict:
    text = (post.get("text") or "").replace("\n", " ").strip()
    excerpt = text if len(text) <= EXCERPT_CHARS else text[:EXCERPT_CHARS].rstrip() + "…"
    username = post.get("username")
    return {
        "name": post.get("name"),
        "username": username,
        "created_at": post.get("created_at"),
        "text": excerpt,
        "truncated": len(text) > EXCERPT_CHARS,
        "url": f"https://x.com/{username}/status/{post.get('id')}" if username and post.get("id") else None,
        "group": post.get("group", 9),
    }


def _stamp(value: str | None) -> float:
    if not value:
        return 0.0
    try:
        return -datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return 0.0
