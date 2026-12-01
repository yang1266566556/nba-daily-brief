"""Optional recent-search against the official X API.

Used only when X_BEARER_TOKEN or TWITTER_BEARER_TOKEN is present. There is no
web scrape fallback.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from nba_daily_brief.http_util import USER_AGENT

SEARCH_URL = "https://api.x.com/2/tweets/search/recent"


def load_token() -> str | None:
    for name in ("X_BEARER_TOKEN", "TWITTER_BEARER_TOKEN"):
        value = os.environ.get(name)
        if value and value.strip():
            return value.strip()
    return None


def fetch_posts(games: list[dict], window_start: datetime, window_end: datetime) -> dict:
    token = load_token()
    if not token:
        return {
            "status": "skipped",
            "note": (
                "这次运行的环境里没有 X_BEARER_TOKEN（或等价的 TWITTER_BEARER_TOKEN），"
                "相关帖文省略，也不抓取网页。仓库里的 Actions secret 不会进入这次生成；"
                "在这个分支上重跑同一天时，secret 会写进同一份 reports 目录。"
            ),
        }
    query = _query(games)
    params = {
        "query": query,
        "max_results": "10",
        "start_time": window_start.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "end_time": window_end.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "tweet.fields": "created_at,text,author_id",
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
            "status": "error",
            "note": (
                f"已配置 token，但 X 官方接口返回 HTTP {exc.code}（{detail}）。"
                "这一节不编造帖文，也不改用网页抓取。"
            ),
            "query": query,
        }
    except Exception as exc:  # noqa: BLE001
        return {
            "status": "error",
            "note": f"调用 X 官方接口失败（{exc}）。这一节不编造帖文。",
            "query": query,
        }
    users = {
        user.get("id"): user
        for user in ((payload.get("includes") or {}).get("users") or [])
    }
    posts = []
    for tweet in payload.get("data") or []:
        author = users.get(tweet.get("author_id")) or {}
        username = author.get("username")
        text = (tweet.get("text") or "").replace("\n", " ").strip()
        excerpt = text if len(text) <= 180 else text[:180].rstrip() + "…"
        posts.append(
            {
                "name": author.get("name"),
                "username": username,
                "created_at": tweet.get("created_at"),
                "text": excerpt,
                "truncated": len(text) > 180,
                "url": f"https://x.com/{username}/status/{tweet.get('id')}" if username else None,
            }
        )
    if not posts:
        return {
            "status": "empty",
            "note": "X 官方最近搜索没有返回落在该时间窗内的帖文。",
            "query": query,
            "posts": [],
        }
    return {"status": "ok", "query": query, "posts": posts[:6]}


def _query(games: list[dict]) -> str:
    names: list[str] = []
    for game in games:
        for side in (game.get("home"), game.get("away")):
            if not side:
                continue
            nick = side.get("nickname")
            if nick and nick not in names:
                names.append(nick)
    # Recent-search queries are limited. Featured nicknames plus NBA is enough.
    focus = names[:8] or ["NBA"]
    parts = " OR ".join(f'"{name}"' if " " in name else name for name in focus)
    return f"({parts}) lang:en -is:retweet -is:reply"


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
