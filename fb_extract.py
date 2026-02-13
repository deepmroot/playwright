from __future__ import annotations

import re
from collections.abc import Iterable

FACEBOOK_BASE = "https://www.facebook.com"


class PostIdScore:
    """Relative confidence scores for post ID extraction sources."""

    story_fbid = 100
    permalink = 90
    posts = 80
    pcb_set = 70
    source_id = 60
    fbid = 50
    fallback = -1


# Minimum length for keeping a line during cleanup.
SINGLE_CHAR_LENGTH = 1

# Output fields required for downstream processing.
REQUIRED_FIELDS = [
    "author",
    "author_url",
    "timestamp",
    "post_id",
    "post_url",
    "text",
    "raw_text",
    "clean_text",
]

# Initial length used for tie-breaking URL selection.
URL_LENGTH_FALLBACK = -1

POST_ID_PATTERNS: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"story_fbid=(\d+)"), PostIdScore.story_fbid),
    (re.compile(r"/permalink/(\d+)"), PostIdScore.permalink),
    (re.compile(r"/posts/(\d+)"), PostIdScore.posts),
    (re.compile(r"set=pcb\.(\d+)"), PostIdScore.pcb_set),
    (re.compile(r"source_id=(\d+)"), PostIdScore.source_id),
    (re.compile(r"fbid=(\d+)"), PostIdScore.fbid),
]


def extract_post_id_from_url(url: str | None) -> str | None:
    """Extract a candidate post ID from a single URL."""
    if not url:
        return None
    for pattern, _score in POST_ID_PATTERNS:
        match = pattern.search(url)
        if match:
            return match.group(1)
    return None


def extract_post_id_from_urls(urls: Iterable[str]) -> str | None:
    """Choose the most reliable post ID from a list of URLs."""
    best_score = PostIdScore.fallback
    best_id: str | None = None
    for url in urls:
        if not url:
            continue
        for pattern, score in POST_ID_PATTERNS:
            match = pattern.search(url)
            if match and score > best_score:
                best_score = score
                best_id = match.group(1)
    return best_id


def select_best_post_url(urls: Iterable[str]) -> str | None:
    """Choose the most likely post URL from a list of URLs."""
    best_url: str | None = None
    best_score = PostIdScore.fallback
    best_length = URL_LENGTH_FALLBACK
    for url in urls:
        if not url:
            continue
        score = PostIdScore.fallback
        for pattern, pattern_score in POST_ID_PATTERNS:
            if pattern.search(url):
                score = max(score, pattern_score)
        if score > best_score or (score == best_score and len(url) > best_length):
            best_score = score
            best_length = len(url)
            best_url = url
    return best_url


def normalize_facebook_url(url: str | None) -> str | None:
    """Normalize Facebook URLs into absolute form when possible."""
    if not url:
        return None
    url = url.strip()
    if not url or url.startswith("#") or url.startswith("?"):
        return None
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if url.startswith("/"):
        return f"{FACEBOOK_BASE}{url}"
    if url.startswith("facebook.com") or url.startswith("www.facebook.com"):
        return f"https://{url}"
    return url


def build_group_permalink(group_id: str | None, post_id: str | None) -> str | None:
    """Build a group permalink from `group_id` and `post_id`."""
    if not group_id or not post_id:
        return None
    return f"{FACEBOOK_BASE}/groups/{group_id}/permalink/{post_id}/"


def clean_text(raw: str | None) -> str | None:
    """Remove boilerplate UI text from raw post content."""
    if not raw:
        return None
    lines = [ln.strip() for ln in raw.splitlines()]
    cleaned = []
    for ln in lines:
        if not ln:
            continue
        low = ln.lower()
        if low in {
            "facebook",
            "like",
            "comment",
            "share",
            "write a public comment…",
            "write a public comment...",
        }:
            continue
        if len(ln) == SINGLE_CHAR_LENGTH:
            continue
        cleaned.append(ln)
    return "\n".join(cleaned) or None


def ensure_required_fields(
    post: dict[str, str | None],
    group_id: str | None,
    fill_value: str = "(missing)",
) -> dict[str, str]:
    """Fill missing fields with derived values or `fill_value`."""
    data = dict(post)

    post_url = data.get("post_url")
    post_id = data.get("post_id")

    if not post_id:
        post_id = extract_post_id_from_url(post_url)
        data["post_id"] = post_id

    if not post_url:
        post_url = build_group_permalink(group_id, post_id)
        data["post_url"] = post_url

    author_url = normalize_facebook_url(data.get("author_url"))
    if author_url:
        data["author_url"] = author_url

    post_url = normalize_facebook_url(data.get("post_url"))
    if post_url:
        data["post_url"] = post_url

    raw_text = data.get("raw_text")
    cleaned = data.get("clean_text") or clean_text(raw_text)
    if cleaned:
        data["clean_text"] = cleaned

    if not data.get("text"):
        data["text"] = cleaned or raw_text

    if not data.get("author"):
        if cleaned:
            first_line = cleaned.split("\n", 1)[0].strip()
            if first_line:
                data["author"] = first_line

    for key in REQUIRED_FIELDS:
        if not data.get(key):
            data[key] = fill_value

    final_data: dict[str, str] = {}
    for key, value in data.items():
        final_data[key] = value if isinstance(value, str) else fill_value
    return final_data
