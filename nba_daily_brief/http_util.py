"""Small HTTP helper. Identifies itself and fails without inventing a body."""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

USER_AGENT = (
    "nba-daily-brief/0.1 (+https://github.com/yang1266566556/nba-daily-brief)"
)


def fetch_json(
    url: str,
    *,
    source: str,
    failures: list[dict],
    headers: dict | None = None,
    timeout: float = 30,
    attempts: int = 3,
    pause: float = 0.2,
) -> dict | list | None:
    merged = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    if headers:
        merged.update(headers)
    last_message = "unknown error"
    status = None
    for attempt in range(attempts):
        request = urllib.request.Request(url, headers=merged)
        try:
            with urllib.request.urlopen(request, timeout=timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
            if pause:
                time.sleep(pause)
            return payload
        except urllib.error.HTTPError as exc:
            status = exc.code
            last_message = f"HTTP {exc.code}"
            if exc.code in {429, 500, 502, 503, 504} and attempt + 1 < attempts:
                time.sleep(1.5 * (attempt + 1))
                continue
            break
        except Exception as exc:  # noqa: BLE001 - record and continue the brief
            last_message = str(exc)
            if attempt + 1 < attempts:
                time.sleep(1.0 * (attempt + 1))
                continue
            break
    failures.append(
        {
            "source": source,
            "url": url,
            "status": status,
            "error": last_message,
        }
    )
    return None
