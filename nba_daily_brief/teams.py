"""NBA team names used in the Chinese brief.

Abbreviations follow ESPN's scoreboard, which differs from the usual
three-letter stats codes for a few teams (NY, GS, NO, SA, WSH, UTAH).
"""

from __future__ import annotations

# abbr -> (Chinese, English nickname). Nicknames are for prose only.
# X search does not use them: bare words like Heat or Spurs match the wrong posts.
TEAMS: dict[str, tuple[str, str]] = {
    "ATL": ("老鹰", "Hawks"),
    "BOS": ("凯尔特人", "Celtics"),
    "BKN": ("篮网", "Nets"),
    "CHA": ("黄蜂", "Hornets"),
    "CHI": ("公牛", "Bulls"),
    "CLE": ("骑士", "Cavaliers"),
    "DAL": ("独行侠", "Mavericks"),
    "DEN": ("掘金", "Nuggets"),
    "DET": ("活塞", "Pistons"),
    "GS": ("勇士", "Warriors"),
    "GSW": ("勇士", "Warriors"),
    "HOU": ("火箭", "Rockets"),
    "IND": ("步行者", "Pacers"),
    "LAC": ("快船", "Clippers"),
    "LAL": ("湖人", "Lakers"),
    "MEM": ("灰熊", "Grizzlies"),
    "MIA": ("热火", "Heat"),
    "MIL": ("雄鹿", "Bucks"),
    "MIN": ("森林狼", "Timberwolves"),
    "NO": ("鹈鹕", "Pelicans"),
    "NOP": ("鹈鹕", "Pelicans"),
    "NY": ("尼克斯", "Knicks"),
    "NYK": ("尼克斯", "Knicks"),
    "OKC": ("雷霆", "Thunder"),
    "ORL": ("魔术", "Magic"),
    "PHI": ("76人", "76ers"),
    "PHX": ("太阳", "Suns"),
    "POR": ("开拓者", "Trail Blazers"),
    "SA": ("马刺", "Spurs"),
    "SAS": ("马刺", "Spurs"),
    "SAC": ("国王", "Kings"),
    "TOR": ("猛龙", "Raptors"),
    "UTA": ("爵士", "Jazz"),
    "UTAH": ("爵士", "Jazz"),
    "WSH": ("奇才", "Wizards"),
    "WAS": ("奇才", "Wizards"),
}

POR_ABBRS = {"POR"}

# ESPN scoreboard spellings that should share one full name.
ABBR_CANON = {
    "GSW": "GS",
    "NOP": "NO",
    "NYK": "NY",
    "SAS": "SA",
    "UTA": "UTAH",
    "WAS": "WSH",
}

# Full names as ESPN's team directory spells them. "LA Clippers" is their
# display name; "Los Angeles Clippers" is the other unambiguous full form.
FULL_NAMES: dict[str, tuple[str, ...]] = {
    "ATL": ("Atlanta Hawks",),
    "BOS": ("Boston Celtics",),
    "BKN": ("Brooklyn Nets",),
    "CHA": ("Charlotte Hornets",),
    "CHI": ("Chicago Bulls",),
    "CLE": ("Cleveland Cavaliers",),
    "DAL": ("Dallas Mavericks",),
    "DEN": ("Denver Nuggets",),
    "DET": ("Detroit Pistons",),
    "GS": ("Golden State Warriors",),
    "HOU": ("Houston Rockets",),
    "IND": ("Indiana Pacers",),
    "LAC": ("LA Clippers", "Los Angeles Clippers"),
    "LAL": ("Los Angeles Lakers",),
    "MEM": ("Memphis Grizzlies",),
    "MIA": ("Miami Heat",),
    "MIL": ("Milwaukee Bucks",),
    "MIN": ("Minnesota Timberwolves",),
    "NO": ("New Orleans Pelicans",),
    "NY": ("New York Knicks",),
    "OKC": ("Oklahoma City Thunder",),
    "ORL": ("Orlando Magic",),
    "PHI": ("Philadelphia 76ers",),
    "PHX": ("Phoenix Suns",),
    "POR": ("Portland Trail Blazers",),
    "SA": ("San Antonio Spurs",),
    "SAC": ("Sacramento Kings",),
    "TOR": ("Toronto Raptors",),
    "UTAH": ("Utah Jazz",),
    "WSH": ("Washington Wizards",),
}


def normalize_abbr(abbr: str | None) -> str:
    if not abbr:
        return ""
    return abbr.upper()


def canonical_abbr(abbr: str | None) -> str:
    key = normalize_abbr(abbr)
    return ABBR_CANON.get(key, key)


def zh_name(abbr: str | None) -> str:
    key = normalize_abbr(abbr)
    if key in TEAMS:
        return TEAMS[key][0]
    return key or "未知球队"


def en_nickname(abbr: str | None) -> str:
    key = normalize_abbr(abbr)
    if key in TEAMS:
        return TEAMS[key][1]
    return key or "Unknown"


def en_full_names(abbr: str | None) -> tuple[str, ...]:
    return FULL_NAMES.get(canonical_abbr(abbr), ())


def team_label(abbr: str | None) -> str:
    key = normalize_abbr(abbr)
    return f"{zh_name(key)}（{key}）" if key else "未知球队"


def is_blazers(abbr: str | None) -> bool:
    return normalize_abbr(abbr) in POR_ABBRS
