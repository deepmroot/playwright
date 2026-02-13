from __future__ import annotations

import hashlib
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

# Derived post IDs for when no permalink is available.
DERIVED_POST_ID_PREFIX = "derived_"
DERIVED_POST_ID_LENGTH = 12

# Minimum token count for considering author text quality heuristics.
MIN_AUTHOR_TOKEN_COUNT = 6
# Ratio of single-character tokens that indicates garbled author text.
MIN_SINGLE_CHAR_TOKEN_RATIO = 0.6
# Minimum character length for a plausible author name.
MIN_AUTHOR_LENGTH = 2

POST_ID_PATTERNS: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"story_fbid=(\d+)"), PostIdScore.story_fbid),
    (re.compile(r"/permalink/(\d+)"), PostIdScore.permalink),
    (re.compile(r"/posts/(\d+)"), PostIdScore.posts),
    (re.compile(r"set=pcb\.(\d+)"), PostIdScore.pcb_set),
    (re.compile(r"source_id=(\d+)"), PostIdScore.source_id),
    (re.compile(r"fbid=(\d+)"), PostIdScore.fbid),
]

POST_URL_PATTERNS: list[tuple[re.Pattern[str], int]] = [
    (re.compile(r"story_fbid=(\d+)"), PostIdScore.story_fbid),
    (re.compile(r"/permalink/(\d+)"), PostIdScore.permalink),
    (re.compile(r"/posts/(\d+)"), PostIdScore.posts),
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
        for pattern, pattern_score in POST_URL_PATTERNS:
            if pattern.search(url):
                score = max(score, pattern_score)
        if score > best_score or (score == best_score and len(url) > best_length):
            best_score = score
            best_length = len(url)
            best_url = url
    if best_score == PostIdScore.fallback:
        return None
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


def build_group_fallback_url(group_id: str | None, post_id: str | None) -> str | None:
    """Build a stable fallback URL for derived IDs."""
    if not post_id:
        return None
    if group_id:
        return f"{FACEBOOK_BASE}/groups/{group_id}/?post_id={post_id}"
    return f"{FACEBOOK_BASE}/?post_id={post_id}"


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


def is_garbled_author(author: str | None) -> bool:
    """Detect author strings dominated by single-character tokens."""
    if not author:
        return False
    trimmed = author.strip()
    if len(trimmed) < MIN_AUTHOR_LENGTH:
        return True
    if trimmed.startswith("#") and " " not in trimmed:
        return True
    tokens = [token for token in re.split(r"\s+", trimmed) if token]
    if len(tokens) < MIN_AUTHOR_TOKEN_COUNT:
        return False
    single_char_tokens = sum(1 for token in tokens if len(token) == SINGLE_CHAR_LENGTH)
    return (single_char_tokens / len(tokens)) >= MIN_SINGLE_CHAR_TOKEN_RATIO


def is_garbled_timestamp(timestamp: str | None) -> bool:
    """Detect timestamp strings that look like garbled single-character noise."""
    if not timestamp:
        return False
    tokens = [token for token in re.split(r"\s+", timestamp.strip()) if token]
    if len(tokens) < MIN_AUTHOR_TOKEN_COUNT:
        return False
    single_char_tokens = sum(1 for token in tokens if len(token) == SINGLE_CHAR_LENGTH)
    return (single_char_tokens / len(tokens)) >= MIN_SINGLE_CHAR_TOKEN_RATIO


def derive_post_id(
    author: str | None,
    text: str | None,
    timestamp: str | None,
    raw_text: str | None,
    group_id: str | None,
) -> str | None:
    """Create a deterministic fallback post ID from available content."""
    parts = [group_id, author, text, timestamp, raw_text]
    seed = "|".join(part for part in parts if part)
    if not seed:
        return None
    digest = hashlib.sha1(seed.encode("utf-8")).hexdigest()[:DERIVED_POST_ID_LENGTH]
    return f"{DERIVED_POST_ID_PREFIX}{digest}"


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

    normalized_author_url = normalize_facebook_url(data.get("author_url"))
    data["author_url"] = normalized_author_url

    raw_text = data.get("raw_text")
    cleaned = data.get("clean_text") or clean_text(raw_text)
    if cleaned:
        data["clean_text"] = cleaned

    if not data.get("text"):
        data["text"] = cleaned or raw_text

    if is_garbled_timestamp(data.get("timestamp")):
        data["timestamp"] = None

    if not data.get("post_id"):
        data["post_id"] = derive_post_id(
            data.get("author"),
            data.get("text"),
            data.get("timestamp"),
            data.get("raw_text"),
            group_id,
        )
    post_id = data.get("post_id")

    if not post_url:
        if post_id and post_id.isdigit():
            post_url = build_group_permalink(group_id, post_id)
        else:
            post_url = build_group_fallback_url(group_id, data.get("post_id"))
        data["post_url"] = post_url

    normalized_post_url = normalize_facebook_url(data.get("post_url"))
    data["post_url"] = normalized_post_url

    author_garbled = is_garbled_author(data.get("author"))
    if author_garbled:
        data["author"] = None

    if not data.get("author") and not author_garbled:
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
