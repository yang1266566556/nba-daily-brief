"""Rate formulas and shot-zone geometry.

Rates are fractions, not percentages. Display code multiplies by 100.

Shot geometry is the ESPN play-by-play coordinate system checked against the
foot distances in play text: the rim sits near (25, 1), x and y are in feet,
and both teams' shots are already folded onto one offensive half-court.
"""

from __future__ import annotations

import math

BASKET_X = 25.0
BASKET_Y = 1.0
RA_RADIUS = 4.0
THREE_RADIUS = 23.75
CORNER_X = 22.0
FT_FROM_RIM = 13.75
BASELINE_FROM_RIM = -5.25
LANE_HALF_WIDTH = 8.0
BREAK_DY = math.sqrt(THREE_RADIUS**2 - CORNER_X**2)

ZONE_ORDER = ("限制区", "中距离", "底角三分", "弧顶三分")

FINAL_STATUSES = {"STATUS_FINAL", "STATUS_FORFEIT"}
CLOSED_STATUSES = FINAL_STATUSES | {
    "STATUS_POSTPONED",
    "STATUS_CANCELED",
    "STATUS_CANCELLED",
}


def split_made_attempted(value) -> tuple[int, int] | None:
    if value is None:
        return None
    text = str(value).strip()
    if "-" not in text:
        return None
    made, attempted = text.split("-", 1)
    try:
        return int(made), int(attempted)
    except ValueError:
        return None


def parse_int(value, default: int = 0) -> int:
    if value is None:
        return default
    text = str(value).strip().replace("+", "")
    if text in {"", "--", "—", "DNP"}:
        return default
    try:
        return int(float(text))
    except ValueError:
        return default


def parse_minutes(value) -> float | None:
    if value is None:
        return None
    text = str(value).strip()
    if text in {"", "--", "—", "DNP"}:
        return None
    try:
        if ":" in text:
            minutes, seconds = text.split(":", 1)
            return int(minutes) + float(seconds) / 60.0
        return float(text)
    except ValueError:
        return None


def true_shooting(points, fga, fta) -> float | None:
    if points is None or fga is None or fta is None:
        return None
    denom = 2.0 * (fga + 0.44 * fta)
    if denom <= 0:
        return None
    return points / denom


def effective_fg(fgm, tpm, fga) -> float | None:
    if fgm is None or tpm is None or fga is None or fga <= 0:
        return None
    return (fgm + 0.5 * tpm) / fga


def turnover_rate(tov, fga, fta) -> float | None:
    if None in (tov, fga, fta):
        return None
    denom = fga + 0.44 * fta + tov
    if denom <= 0:
        return None
    return tov / denom


def offensive_rebound_rate(oreb, opp_dreb) -> float | None:
    if None in (oreb, opp_dreb):
        return None
    denom = oreb + opp_dreb
    if denom <= 0:
        return None
    return oreb / denom


def free_throw_rate(fta, fga) -> float | None:
    if fta is None or fga is None or fga <= 0:
        return None
    return fta / fga


def estimate_possessions(fga, oreb, tov, fta) -> float | None:
    if None in (fga, oreb, tov, fta):
        return None
    return fga - oreb + tov + 0.44 * fta


def shared_possessions(left, right) -> float | None:
    if left is None or right is None or left <= 0 or right <= 0:
        return None
    return (left + right) / 2.0


def rating_per_100(points, possessions) -> float | None:
    if points is None or possessions is None or possessions <= 0:
        return None
    return 100.0 * points / possessions


def usage_rate(fga, fta, tov, minutes, team_minutes, team_fga, team_fta, team_tov) -> float | None:
    if None in (fga, fta, tov, minutes, team_minutes, team_fga, team_fta, team_tov):
        return None
    if minutes <= 0 or team_minutes <= 0:
        return None
    player_load = fga + 0.44 * fta + tov
    team_load = team_fga + 0.44 * team_fta + team_tov
    if team_load <= 0:
        return None
    return (player_load * (team_minutes / 5.0)) / (minutes * team_load)


def shot_distance(x: float, y: float) -> float:
    return math.hypot(x - BASKET_X, y - BASKET_Y)


def valid_shot_coordinate(x, y) -> bool:
    if x is None or y is None:
        return False
    try:
        xf, yf = float(x), float(y)
    except (TypeError, ValueError):
        return False
    return -5 <= xf <= 55 and -8 <= yf <= 50


def coordinate_matches_label(x, y, labeled_feet) -> bool:
    """Drop coordinates that contradict the play text's foot distance."""
    if labeled_feet is None:
        return valid_shot_coordinate(x, y)
    if not valid_shot_coordinate(x, y):
        return False
    return abs(shot_distance(float(x), float(y)) - float(labeled_feet)) <= 6.0


def shot_zone(x, y, points_attempted: int) -> str | None:
    if not valid_shot_coordinate(x, y):
        return None
    dx = float(x) - BASKET_X
    dy = float(y) - BASKET_Y
    dist = math.hypot(dx, dy)
    if points_attempted >= 3:
        if dy < BREAK_DY:
            return "底角三分"
        return "弧顶三分"
    if dist <= RA_RADIUS:
        return "限制区"
    return "中距离"


def count_lead_changes(margins: list[float]) -> int:
    """Count flips of the leader. Ties do not count as a change."""
    changes = 0
    leader = 0
    for margin in margins:
        if margin == 0:
            continue
        now = 1 if margin > 0 else -1
        if leader != 0 and now != leader:
            changes += 1
        leader = now
    return changes


def pearson(xs: list[float], ys: list[float]) -> float | None:
    n = len(xs)
    if n < 8 or n != len(ys):
        return None
    mean_x = sum(xs) / n
    mean_y = sum(ys) / n
    num = sum((a - mean_x) * (b - mean_y) for a, b in zip(xs, ys))
    den_x = math.sqrt(sum((a - mean_x) ** 2 for a in xs))
    den_y = math.sqrt(sum((b - mean_y) ** 2 for b in ys))
    if den_x == 0 or den_y == 0:
        return None
    return num / (den_x * den_y)


def median(values: list[float]) -> float | None:
    nums = sorted(v for v in values if v is not None)
    if not nums:
        return None
    mid = len(nums) // 2
    if len(nums) % 2:
        return nums[mid]
    return (nums[mid - 1] + nums[mid]) / 2.0
