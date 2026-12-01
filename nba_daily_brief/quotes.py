"""Pull short, sourced quotations out of recap text. Never invent them."""

from __future__ import annotations

import html
import re

TAG_RE = re.compile(r"(?is)<(script|style).*?>.*?</\1>")
BREAK_RE = re.compile(r"(?i)<br\s*/?>|</p>")
ANY_TAG_RE = re.compile(r"<[^>]+>")
SAID_RE = re.compile(
    r"([A-Z][A-Za-z'’.\-]+(?:\s+[A-Z][A-Za-z'’.\-]+){0,3})\s+said\b"
    r".{0,80}?[“\"]([^”\"]{12,180})[”\"]"
)
BARE_RE = re.compile(r"[“\"]([^”\"]{12,180})[”\"]")
RUMOR_HEADLINE_RE = re.compile(r"^\s*sources?\s*:", re.IGNORECASE)


def html_to_text(raw: str | None) -> str:
    if not raw:
        return ""
    text = TAG_RE.sub(" ", raw)
    text = BREAK_RE.sub("\n", text)
    text = ANY_TAG_RE.sub(" ", text)
    text = html.unescape(text)
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return text.strip()


def is_rumor_headline(headline: str | None) -> bool:
    return bool(headline and RUMOR_HEADLINE_RE.search(headline))


def extract_quotes(raw: str | None, limit: int = 2) -> list[dict]:
    """Return short direct quotes only.

    Fragments under 12 characters are dropped. A one-word quotation is not
    treated as an interview excerpt.
    """
    text = html_to_text(raw)
    if not text:
        return []
    found: list[dict] = []
    seen: set[str] = set()
    for match in SAID_RE.finditer(text):
        speaker = match.group(1).strip()
        speaker = re.sub(r"^(Coach|Head coach)\s+", "", speaker)
        quote = _clean_quote(match.group(2))
        if not quote or quote in seen:
            continue
        seen.add(quote)
        found.append({"speaker": speaker, "text": quote})
        if len(found) >= limit:
            return found
    for match in BARE_RE.finditer(text):
        quote = _clean_quote(match.group(1))
        if not quote or quote in seen:
            continue
        seen.add(quote)
        found.append({"speaker": None, "text": quote})
        if len(found) >= limit:
            break
    return found


def _clean_quote(quote: str) -> str:
    text = re.sub(r"\s+", " ", quote).strip(" \n\t-—")
    if len(text) < 12 or len(text) > 180:
        return ""
    if "http://" in text or "https://" in text:
        return ""
    return text
