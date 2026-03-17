from __future__ import annotations

import hashlib
import re
from collections.abc import Iterable

from constants import *
from fb_types import PostIdScore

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

    text = raw
    text = re.sub(r'[a-zA-Z]{2,}[0-9]+[a-zA-Z]+[0-9]+[a-zA-Z0-9]+', '', text)
    text = text.replace('\u00a0', ' ').replace('\u200e', '').replace('\u200f', '')

    lines = [re.sub(r'\s+', ' ', ln).strip() for ln in text.splitlines()]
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
    if len(trimmed) > 100:
        return True
    if any(domain in trimmed.lower() for domain in ['.com', '.net', '.org', 'contact no', 'contact number', 'whatsapp']):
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
    if len(timestamp) > 50:
        return True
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
            if is_reasonable_author_candidate(first_line):
                data["author"] = first_line

    for key in REQUIRED_FIELDS:
        if not data.get(key):
            data[key] = fill_value

    final_data: dict[str, str] = {}
    for key, value in data.items():
        final_data[key] = value if isinstance(value, str) else fill_value
    return final_data


EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.(?:com|net|org|io|co|in|biz|me|ai)(?:\.(?:uk|in))?(?![A-Z])", re.IGNORECASE)
URL_PATTERN = re.compile(r"(?:https?://[^\s]+|www\.[^\s]+)", re.IGNORECASE)
LOCATION_PATTERN = re.compile(r"([A-Z][A-Z\s]+\([A-Z][A-Z\s]+\))")
DEALER_NOTE_PATTERN = re.compile(r"([^\n.!?]*(?:dealer|wholesaler)[^\n.!?]*(?:preferred|inquiry)[^\n.!?]*)", re.IGNORECASE)
CTA_PATTERN = re.compile(r"([^\n.!?]*(?:contact|order now|whatsapp|inquiry|get special|discount)[^\n.!?]*)", re.IGNORECASE)
WHATSAPP_PATTERN = re.compile(r"(?:https?://)?(?:wa\.me|api\.whatsapp\.com)/(?:send/)?\d+[^\s]*", re.IGNORECASE)


def looks_like_url_text(value: str | None) -> bool:
    """Return True when a string looks like a URL rather than human-readable text."""
    if not value:
        return False
    trimmed = value.strip().lower()
    return trimmed.startswith('http://') or trimmed.startswith('https://') or 'wa.me/' in trimmed or 'www.' in trimmed or '.com' in trimmed


def is_reasonable_author_candidate(value: str | None) -> bool:
    """Return True for short, human-readable author or brand names."""
    if not value:
        return False
    trimmed = value.strip()
    if not trimmed or looks_like_url_text(trimmed):
        return False
    if len(trimmed) > 80:
        return False
    if len(trimmed.split()) > 8:
        return False
    lowered = trimmed.lower()
    if any(token in lowered for token in ['contact', 'whatsapp', 'e-mail', 'email', 'http://', 'https://']):
        return False
    return True


def clean_url_candidate(value: str) -> str:
    """Trim common trailing punctuation from URL-like values."""
    return value.strip().rstrip('.,;:)]}')


def normalize_phone_number(value: str | None) -> str | None:
    """Normalize phone numbers into digit strings with optional leading plus."""
    if not value:
        return None
    trimmed = value.strip()
    digits = re.sub(r'\D', '', trimmed)
    if len(digits) < 10 or len(digits) > 15:
        return None
    return f'+{digits}' if trimmed.startswith('+') else digits


def extract_structured_lead_fields(post: dict[str, object]) -> dict[str, object]:
    """Extract structured lead-intel fields from a scraped Facebook group post."""
    text_candidates = [
        str(post.get('clean_text') or '').strip(),
        str(post.get('text') or '').strip(),
        str(post.get('raw_text') or '').strip(),
    ]
    combined_text = "\n".join(candidate for candidate in text_candidates if candidate)

    author = str(post.get('author') or '').strip()
    if author == '(missing)' or not is_reasonable_author_candidate(author):
        author = ''

    whatsapp_links: list[str] = []
    seen_whatsapp: set[str] = set()
    for match in WHATSAPP_PATTERN.findall(combined_text):
        cleaned = clean_url_candidate(match)
        digits_match = re.search(r'(?:wa\.me|api\.whatsapp\.com)/(?:send/)?(\d+)', cleaned, re.IGNORECASE)
        normalized_whatsapp = f'https://wa.me/{digits_match.group(1)}' if digits_match else cleaned
        if normalized_whatsapp not in seen_whatsapp:
            seen_whatsapp.add(normalized_whatsapp)
            whatsapp_links.append(normalized_whatsapp)

    external_urls: list[str] = []
    seen_urls: set[str] = set()
    for match in URL_PATTERN.findall(combined_text):
        cleaned = clean_url_candidate(match)
        lowered = cleaned.lower()
        if lowered.startswith('facebook.com') or 'facebook.com/' in lowered:
            continue
        if any(lowered.startswith(prefix) for prefix in ('mailto:',)):
            continue
        if WHATSAPP_PATTERN.search(cleaned):
            digits_match = re.search(r'(?:wa\.me|api\.whatsapp\.com)/(?:send/)?(\d+)', cleaned, re.IGNORECASE)
            cleaned = f'https://wa.me/{digits_match.group(1)}' if digits_match else cleaned
        if cleaned not in seen_urls:
            seen_urls.add(cleaned)
            external_urls.append(cleaned)

    websites = [url for url in external_urls if not WHATSAPP_PATTERN.search(url)]
    email_addresses = []
    seen_emails: set[str] = set()
    for email in EMAIL_PATTERN.findall(combined_text):
        normalized_email = email.lower()
        if normalized_email not in seen_emails:
            seen_emails.add(normalized_email)
            email_addresses.append(normalized_email)
    for email in re.findall(r'(?:e-?mail|email)\s*[:.]?\s*([A-Z0-9._%+-]+@[A-Z0-9.-]+\.(?:com|net|org|io|co|in|biz|me|ai))', combined_text, re.IGNORECASE):
        normalized_email = email.lower()
        if normalized_email not in seen_emails:
            seen_emails.add(normalized_email)
            email_addresses.append(normalized_email)

    raw_phone_numbers = [str(item) for item in post.get('phone_numbers', []) if str(item).strip()]
    normalized_phone_numbers: list[str] = []
    seen_phone_numbers: set[str] = set()
    for phone in raw_phone_numbers:
        normalized = normalize_phone_number(phone)
        if normalized and normalized not in seen_phone_numbers:
            seen_phone_numbers.add(normalized)
            normalized_phone_numbers.append(normalized)

    location_match = LOCATION_PATTERN.search(combined_text)
    location_text = location_match.group(1).strip() if location_match else ''

    company_or_brand = author
    if not company_or_brand and location_match:
        leading_text = re.sub(r'\s+', ' ', combined_text[:location_match.start()]).strip(' -:|')
        if is_reasonable_author_candidate(leading_text):
            company_or_brand = leading_text
    if not company_or_brand:
        leading_text = re.split(r'(?:contact\s*(?:no|number)?|whatsapp|e-?mail|email)', combined_text, maxsplit=1, flags=re.IGNORECASE)[0]
        leading_text = re.sub(r'\s+', ' ', leading_text).strip(' -:|')
        if is_reasonable_author_candidate(leading_text):
            company_or_brand = leading_text

    dealer_note_match = DEALER_NOTE_PATTERN.search(combined_text)
    dealer_wholesaler_note = dealer_note_match.group(1).strip() if dealer_note_match else ''

    cta_match = CTA_PATTERN.search(combined_text)
    call_to_action_text = cta_match.group(1).strip() if cta_match else ''

    cleaned_summary = re.sub(URL_PATTERN, '', combined_text)
    cleaned_summary = EMAIL_PATTERN.sub('', cleaned_summary)
    cleaned_summary = re.sub(r'\b(?:contact\s*(?:no|number)|whatsapp)\s*[:.]?\s*[+\d][\d\s().-]{7,}\d', '', cleaned_summary, flags=re.IGNORECASE)
    cleaned_summary = re.sub(r'\s+', ' ', cleaned_summary).strip()
    product_or_offer_summary = cleaned_summary[:240].strip()

    warnings: list[str] = []
    if not company_or_brand:
        warnings.append('author_or_brand_missing')
    if str(post.get('timestamp') or '').strip() in {'', '(missing)'}:
        warnings.append('timestamp_missing')
    if str(post.get('post_id') or '').startswith('derived_'):
        warnings.append('identity_derived')
    if not normalized_phone_numbers and not email_addresses and not whatsapp_links and not websites:
        warnings.append('contact_intel_missing')

    if len(warnings) == 0:
        extraction_confidence = 'high'
    elif len(warnings) <= 2:
        extraction_confidence = 'medium'
    else:
        extraction_confidence = 'low'

    return {
        'full_expanded_text': str(post.get('raw_text') or post.get('text') or '').strip(),
        'company_or_brand': company_or_brand,
        'location_text': location_text,
        'phone_numbers_normalized': normalized_phone_numbers,
        'whatsapp_links': whatsapp_links,
        'email_addresses': email_addresses,
        'websites': websites,
        'external_urls': external_urls,
        'product_or_offer_summary': product_or_offer_summary,
        'dealer_wholesaler_note': dealer_wholesaler_note,
        'call_to_action_text': call_to_action_text,
        'extraction_confidence': extraction_confidence,
        'warnings': warnings,
    }
