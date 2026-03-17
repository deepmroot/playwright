"""Async scraper functions for API use."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from textwrap import dedent
from urllib.parse import urlencode, urlsplit

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

from fb_extract import ensure_required_fields, extract_post_id_from_urls, extract_structured_lead_fields, select_best_post_url
from constants import *
from fb_types import PostPayload, MarketplaceListing
from utils import FEED_READY_SCRIPT, extract_phone_numbers, expand_see_more, warm_posts


MARKETPLACE_CONDITION_VALUES = (
    "Mới",
    "Đã qua sử dụng - Như mới",
    "Đã qua sử dụng - Tốt",
    "Đã qua sử dụng - Khá tốt",
    "Đã qua sử dụng - Kém",
)

MARKETPLACE_LOCATION_EQUIVALENCE_GROUPS = (
    frozenset({"vienna", "wien"}),
    frozenset({"hochiminhcity", "ho chi minh city", "ho chi minh", "saigon", "sai gon"}),
)

MARKETPLACE_LOCATION_CANONICAL_SLUGS = {
    "vienna": "vienna",
    "wien": "vienna",
    "hochiminhcity": "hochiminhcity",
    "ho chi minh city": "hochiminhcity",
    "ho chi minh": "hochiminhcity",
    "saigon": "hochiminhcity",
    "sai gon": "hochiminhcity",
}

MARKETPLACE_LOCATION_QUERY_HINTS = {
    "argentina": ("buenos aires argentina",),
    "peru": ("lima peru",),
    "poland": ("warsaw poland",),
    "ireland": ("dublin ireland",),
    "austria": ("vienna austria",),
    "united kingdom": ("london united kingdom",),
    "uk": ("london united kingdom",),
    "england": ("london united kingdom",),
}


@dataclass(frozen=True)
class MarketplaceLocationErrorDetails:
    code: str
    requested_location: str
    rendered_location: str = ""
    final_url: str = ""
    reason: str = ""
    suggested_slug: str | None = None
    safe_direct_url: str | None = None
    technical_message: str | None = None


class MarketplaceLocationError(RuntimeError):
    def __init__(
        self,
        message: str,
        *,
        code: str,
        requested_location: str,
        rendered_location: str = "",
        final_url: str = "",
        reason: str = "",
        suggested_slug: str | None = None,
        safe_direct_url: str | None = None,
        technical_message: str | None = None,
    ) -> None:
        super().__init__(message)
        self.user_message = message
        self.details = MarketplaceLocationErrorDetails(
            code=code,
            requested_location=requested_location,
            rendered_location=rendered_location,
            final_url=final_url,
            reason=reason,
            suggested_slug=suggested_slug,
            safe_direct_url=safe_direct_url,
            technical_message=technical_message,
        )


def _normalize_marketplace_text(value: str) -> str:
    return re.sub(r"\s+", " ", (value or "").strip())


def _extract_price_text(value: str) -> str:
    normalized = _normalize_marketplace_text(value)
    match = re.search(
        r"(?:"
        r"(?:[A-Z]{2,4}\$?|[$£€₫đ¥₹])(?:\s|\u00a0)*(?:\d{1,3}(?:[.,]\d{3})+|\d+)"
        r"|"
        r"(?:\d{1,3}(?:[.,]\d{3})+|\d+)(?:\s|\u00a0)*(?:[A-Z]{2,4}|[$£€₫đ¥₹])"
        r")",
        normalized,
    )
    return match.group(0) if match else normalized[:80]


def _is_fragment_only_marketplace_location(value: str) -> bool:
    normalized = _normalize_marketplace_text(value)
    if not normalized:
        return True

    fragment_tokens = {
        "Ap",
        "Ấp",
        "Phường",
        "Xã",
        "Quận",
        "Huyện",
        "Thành phố",
    }
    if normalized in fragment_tokens:
        return True

    if len(normalized) < 6:
        return True

    # Reject bare administrative prefixes without any real locality detail.
    if re.fullmatch(r"(?:Ap|Ấp|Phường|Xã|Quận|Huyện|Thành phố)\s*\d*", normalized):
        return True

    return False


def _extract_location_text(value: str) -> str:
    normalized = _normalize_marketplace_text(value)
    for stop_marker in ("Nhắn tin", "Lưu", "Chia sẻ", "Chi tiết", "Mô tả", "Lựa chọn hôm nay"):
        if stop_marker in normalized:
            normalized = normalized.split(stop_marker, 1)[0].strip()
    match = re.search(
        r"((?:Ap|Ấp|Phường|Xã|Quận|Huyện|Thành phố)[^.]*?(?:Việt Nam|Vietnam|Hồ Chí Minh|Bình Dương|Đồng Nai)?(?:\s*·\s*Trong vòng\s*\d+\s*km)?)",
        normalized,
    )
    candidate = _normalize_marketplace_text(match.group(1)) if match else normalized[:120]
    if match and len(candidate) < len(normalized) and any(token in normalized for token in (",", "Vietnam", "Việt Nam", "Hồ Chí Minh", "Bình Dương", "Đồng Nai")):
        candidate = normalized[:120]
    return "" if _is_fragment_only_marketplace_location(candidate) else candidate


def _extract_condition_text(value: str) -> str:
    normalized = _normalize_marketplace_text(value)
    for condition in MARKETPLACE_CONDITION_VALUES:
        if condition in normalized:
            return condition
    return ""


def _score_marketplace_description_candidate(value: str, title: str) -> int:
    normalized = _normalize_marketplace_text(value)
    if not normalized or normalized == title:
        return -100
    if normalized in MARKETPLACE_CONDITION_VALUES:
        return -100
    if re.fullmatch(r"(?:\d{1,3}(?:[.,]\d{3})+|\d+)(?:\s|\u00a0)*(?:₫|đ|\$)", normalized):
        return -100

    banned_tokens = (
        "Lựa chọn hôm nay",
        "Nhắn tin",
        "Lưu",
        "Chia sẻ",
        "Chi tiết",
        "Mô tả",
        "Seller details",
        "Người bán",
        "facebook",
        "notifications",
        "Marketplace",
    )
    if any(token.lower() in normalized.lower() for token in banned_tokens):
        return -100

    score = len(normalized)
    noisy_tokens = (
        "Hồ Chí Minh",
        "Vietnam",
        "Việt Nam",
        "Trong vòng",
        "Joined",
        "seller",
        "profile",
    )
    for token in noisy_tokens:
        if token.lower() in normalized.lower():
            score -= 40

    if normalized.count("|") > 1 or normalized.count("·") > 2:
        score -= 40

    return score


def _extract_description_text(value: str, title: str) -> str:
    lines = [line.strip() for line in re.split(r"\n+", value or "") if line.strip()]
    candidates: list[str] = []
    stop_markers = {"Lựa chọn hôm nay", "Nhắn tin", "Lưu", "Chia sẻ", "Chi tiết", "Mô tả"}
    for line in lines:
        normalized = _normalize_marketplace_text(line)
        if not normalized:
            continue
        if any(marker in normalized for marker in stop_markers):
            break
        if len(normalized) < 20:
            continue
        candidates.append(normalized)

    description = max(candidates, key=lambda candidate: _score_marketplace_description_candidate(candidate, title), default="")
    if "Ẩn bớt" in description:
        description = description.split("Ẩn bớt", 1)[0].strip()
    if _score_marketplace_description_candidate(description, title) < 20:
        return ""
    return description[:2000]


def _sanitize_marketplace_listing(result: MarketplaceListing | None) -> MarketplaceListing | None:
    if not result:
        return result

    title = _normalize_marketplace_text(result.get("title", ""))
    price = _extract_price_text(result.get("price", ""))
    location = _extract_location_text(result.get("location", ""))
    condition = _extract_condition_text(result.get("condition", ""))
    description = _extract_description_text(result.get("description", ""), title)

    result["title"] = title
    result["price"] = price
    result["location"] = location
    result["condition"] = condition
    result["description"] = description
    return result


def _ascii_fold(value: str) -> str:
    return unicodedata.normalize("NFKD", value or "").encode("ascii", "ignore").decode("ascii")


def _normalize_location_name(value: str) -> str:
    normalized = re.sub(r"\s+", " ", _ascii_fold((value or "").strip().lower()))
    normalized = re.sub(r"\s*·.*$", "", normalized)
    normalized = normalized.split(",", 1)[0].strip()
    normalized = re.sub(r"[^a-z0-9]+", " ", normalized)
    return re.sub(r"\s+", " ", normalized).strip()


def _normalize_marketplace_location_match_text(value: str) -> str:
    normalized = re.sub(r"\s+", " ", _ascii_fold((value or "").strip().lower()))
    normalized = re.sub(r"\s*·.*$", "", normalized)
    normalized = re.sub(r"\s*within\s+\d+\s*km\s*$", "", normalized)
    normalized = re.sub(r"\s*trong\s+vong\s+\d+\s*km\s*$", "", normalized)
    normalized = re.sub(r"[^a-z0-9,]+", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    return normalized.strip(" ,")


def _split_marketplace_location_segments(value: str) -> list[str]:
    normalized = _normalize_marketplace_location_match_text(value)
    if not normalized:
        return []
    return [segment.strip() for segment in normalized.split(",") if segment.strip()]


def _slugify_marketplace_location(value: str) -> str:
    return _normalize_location_name(value).replace(" ", "")


def canonicalize_marketplace_location_slug(value: str) -> str:
    normalized = _normalize_location_name(value)
    slugified = _slugify_marketplace_location(value)
    for candidate in (normalized, slugified):
        if candidate in MARKETPLACE_LOCATION_CANONICAL_SLUGS:
            return MARKETPLACE_LOCATION_CANONICAL_SLUGS[candidate]
    return slugified


def _generate_marketplace_location_query_variants(requested_location: str) -> list[str]:
    normalized = _normalize_marketplace_text(requested_location)
    slug = canonicalize_marketplace_location_slug(requested_location)

    variants: list[str] = []
    for value in (*MARKETPLACE_LOCATION_QUERY_HINTS.get(slug, ()), normalized):
        cleaned = _normalize_marketplace_text(value)
        if cleaned and cleaned not in variants:
            variants.append(cleaned)
    return variants


def _extract_marketplace_option_label(option_text: str) -> str:
    lines = [_normalize_marketplace_text(line) for line in re.split(r"\n+", option_text or "") if _normalize_marketplace_text(line)]
    if not lines:
        return ""

    if len(lines) >= 2 and lines[1].lower() == "city":
        return f"{lines[0]} City"

    if len(lines) >= 2 and "," in lines[1]:
        return lines[1].split("·", 1)[0].strip()

    return lines[0].split("·", 1)[0].strip()


def _score_marketplace_location_option(requested_location: str, option_text: str) -> int:
    label = _extract_marketplace_option_label(option_text)
    label_normalized = _normalize_marketplace_location_match_text(label)
    if not label_normalized:
        return -100

    label_tokens = set(label_normalized.replace(",", " ").split())
    requested_aliases = _expand_marketplace_location_aliases(requested_location)
    score = -100

    for alias in requested_aliases:
        alias_normalized = _normalize_marketplace_location_match_text(alias)
        if not alias_normalized:
            continue

        alias_tokens = set(alias_normalized.split())
        if label_normalized == alias_normalized:
            score = max(score, 120)
        elif label_normalized.endswith(f"{alias_normalized} city"):
            score = max(score, 110)
        elif re.search(rf"(^| )({re.escape(alias_normalized)})( |$)", label_normalized):
            score = max(score, 95)
        elif alias_tokens and alias_tokens.issubset(label_tokens):
            score = max(score, 85)

    lowered_option = (option_text or "").lower()
    if "city" in label_normalized:
        score += 10
    if "checked in here" in lowered_option:
        score -= 35

    return score


def _find_best_marketplace_location_option_index(requested_location: str, option_texts: list[str]) -> int | None:
    best_index: int | None = None
    best_score = -100

    for index, option_text in enumerate(option_texts):
        score = _score_marketplace_location_option(requested_location, option_text)
        if score > best_score:
            best_score = score
            best_index = index

    if best_score < 80:
        return None
    return best_index


def build_marketplace_search_url(
    *,
    query: str,
    location_slug: str,
    min_price: int | None = None,
    max_price: int | None = None,
    days_since_listed: int | None = None,
    condition: str | None = None,
    sort_by: str | None = None,
) -> str:
    params: dict[str, str] = {"query": query}
    if min_price is not None:
        params["minPrice"] = str(min_price)
    if max_price is not None:
        params["maxPrice"] = str(max_price)
    if days_since_listed is not None:
        params["daysSinceListed"] = str(days_since_listed)
    if condition:
        params["itemCondition"] = condition
    if sort_by:
        params["sortBy"] = sort_by
    return f"https://www.facebook.com/marketplace/{location_slug}/search?{urlencode(params)}"


def _extract_marketplace_location_slug(url: str) -> str:
    match = re.search(r"/marketplace/([^/?#]+)/search", url or "")
    return _normalize_location_name(match.group(1)) if match else ""


def _expand_marketplace_location_aliases(value: str) -> set[str]:
    normalized = _normalize_location_name(value)
    slugified = _slugify_marketplace_location(value)
    match_text = _normalize_marketplace_location_match_text(value)
    segments = _split_marketplace_location_segments(value)

    candidates = {
        candidate
        for candidate in (
            normalized,
            slugified,
            match_text,
            match_text.replace(" ", ""),
            *(segment for segment in segments),
            *(segment.replace(" ", "") for segment in segments),
        )
        if candidate
    }

    for group in MARKETPLACE_LOCATION_EQUIVALENCE_GROUPS:
        if any(candidate in group for candidate in candidates):
            candidates.update(group)
    return {candidate for candidate in candidates if candidate}


def _rewrite_marketplace_url_with_slug(url: str, suggested_slug: str | None) -> str | None:
    if not suggested_slug:
        return None

    query = urlsplit(url or "").query
    if not query:
        return None

    return f"https://www.facebook.com/marketplace/{suggested_slug}/search?{query}"


async def _read_marketplace_location_text(page) -> str:
    selectors = [
        '[role="button"][aria-label*="Within"]',
        '[role="button"][aria-label*="kilomet"]',
        '[role="button"][aria-label*="Location"]',
        '[role="button"]',
        'button',
    ]
    for selector in selectors:
        try:
            locators = page.locator(selector)
            count = min(await locators.count(), 20)
            for index in range(count):
                try:
                    text = await locators.nth(index).inner_text(timeout=1000)
                except Exception:
                    continue
                cleaned = _normalize_marketplace_text(text)
                if cleaned and ('Within' in cleaned or 'kilomet' in cleaned or 'Location' in cleaned):
                    return cleaned
        except Exception:
            continue

    try:
        return await page.evaluate("""() => {
            const controls = Array.from(document.querySelectorAll('[role="button"], button'));
            const candidate = controls.find((control) => {
                const text = (control.innerText || control.textContent || '').trim();
                return text.includes('Within') || text.includes('kilomet') || text.includes('Location');
            });
            return (candidate?.innerText || candidate?.textContent || '').trim();
        }""")
    except Exception:
        return ""


def _marketplace_location_matches(requested_location: str, rendered_location: str, final_url: str = "") -> bool:
    requested_aliases = _expand_marketplace_location_aliases(requested_location)
    rendered_aliases = _expand_marketplace_location_aliases(rendered_location)
    final_slug = _extract_marketplace_location_slug(final_url)

    if requested_aliases and rendered_aliases and requested_aliases.intersection(rendered_aliases):
        return True

    if final_slug and final_slug in requested_aliases and not rendered_aliases:
        return True

    return False


async def _select_marketplace_location_via_ui(page, requested_location: str) -> tuple[bool, str]:
    try:
        location_button = page.get_by_role("button", name=re.compile(r"Within|kilomet|Location", re.I)).first
        await location_button.click(timeout=5000)
        await page.wait_for_timeout(1000)

        location_input = page.get_by_role("combobox", name="Location").first
        option_locator = page.locator('[role="option"]')
        apply_button = page.get_by_role("button", name="Apply").first
        attempted_queries: list[str] = []

        for query in _generate_marketplace_location_query_variants(requested_location):
            attempted_queries.append(query)
            await location_input.fill(query)

            best_option_index: int | None = None
            for _ in range(8):
                await page.wait_for_timeout(500)
                option_count = await option_locator.count()
                option_texts: list[str] = []
                for index in range(option_count):
                    try:
                        option_texts.append(await option_locator.nth(index).inner_text(timeout=1000))
                    except Exception:
                        option_texts.append("")

                best_option_index = _find_best_marketplace_location_option_index(requested_location, option_texts)
                if best_option_index is not None:
                    break

            if best_option_index is None:
                continue

            await option_locator.nth(best_option_index).click(timeout=5000)

            for _ in range(6):
                await page.wait_for_timeout(400)
                if await apply_button.get_attribute("aria-disabled") != "true":
                    break

            if await apply_button.get_attribute("aria-disabled") == "true":
                continue

            await apply_button.click(timeout=5000)
            await page.wait_for_timeout(4000)
            return True, f"applied via '{query}'"

        attempted = ", ".join(attempted_queries) if attempted_queries else requested_location
        return False, f"No Marketplace location suggestion matched '{requested_location}' using queries: {attempted}"
    except Exception as err:  # noqa: BLE001
        return False, str(err)


async def _ensure_marketplace_location(page, requested_location: str) -> None:
    rendered_location = await _read_marketplace_location_text(page)
    if _marketplace_location_matches(requested_location, rendered_location, page.url):
        return

    fallback_detected = "/marketplace/category/search" in page.url
    requested_slug = _slugify_marketplace_location(requested_location)
    suggested_slug = canonicalize_marketplace_location_slug(requested_location)
    safe_direct_url = _rewrite_marketplace_url_with_slug(page.url, suggested_slug) if suggested_slug and suggested_slug != requested_slug else None

    if not fallback_detected and rendered_location:
        technical_message = (
            f"Marketplace location mismatch: requested='{requested_location}' rendered='{rendered_location}' final_url='{page.url}'"
        )
        raise MarketplaceLocationError(
            "We couldn't confirm the Marketplace location for this search. Try a broader city name such as 'vienna' or 'london' and run the scrape again.",
            code="marketplace_location_mismatch",
            requested_location=requested_location,
            rendered_location=rendered_location,
            final_url=page.url,
            reason="Rendered Marketplace location did not match the requested location.",
            suggested_slug=suggested_slug or None,
            safe_direct_url=safe_direct_url,
            technical_message=technical_message,
        )

    applied, reason = await _select_marketplace_location_via_ui(page, requested_location)
    if not applied:
        technical_message = (
            f"Marketplace location fallback detected and UI location selection failed: requested='{requested_location}' rendered='{rendered_location}' final_url='{page.url}' reason='{reason}'"
        )
        raise MarketplaceLocationError(
            "We couldn't resolve that Marketplace location. Try a broader city name such as 'vienna' or 'london' and run the scrape again.",
            code="marketplace_location_ui_selection_failed",
            requested_location=requested_location,
            rendered_location=rendered_location,
            final_url=page.url,
            reason=reason,
            suggested_slug=suggested_slug or None,
            safe_direct_url=safe_direct_url,
            technical_message=technical_message,
        )

    rendered_location = await _read_marketplace_location_text(page)
    if not _marketplace_location_matches(requested_location, rendered_location, page.url):
        technical_message = (
            f"Marketplace UI location selection did not resolve requested location: requested='{requested_location}' rendered='{rendered_location}' final_url='{page.url}'"
        )
        raise MarketplaceLocationError(
            "Facebook resolved a different Marketplace location than the one you requested. Try a broader city name and run the scrape again.",
            code="marketplace_location_ui_validation_failed",
            requested_location=requested_location,
            rendered_location=rendered_location,
            final_url=page.url,
            reason="Marketplace UI location selection did not resolve to the requested location.",
            suggested_slug=suggested_slug or None,
            safe_direct_url=safe_direct_url,
            technical_message=technical_message,
        )


async def scrape_marketplace_listings(
    url: str,
    storage_path: Path,
    max_listings: int = 20,
    headless: bool = True,
    requested_location: str | None = None,
) -> list[MarketplaceListing]:
    """Scrape marketplace listings with full details asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")
    
    CONDITION_LABEL = "Tình trạng"
    BRAND_LABEL = "Thương hiệu"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless, args=CHROME_NO_SANDBOX_ARGS)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)

            if requested_location:
                await _ensure_marketplace_location(page, requested_location)
                await page.wait_for_timeout(1500)

            # Scroll to load more listings
            for _ in range(3):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)

            # Extract visible result cards directly from the validated search page.
            search_results = await page.evaluate("""() => {
                const anchors = Array.from(document.querySelectorAll('a[href*="/marketplace/item/"]'));
                const seen = new Set();
                const results = [];

                const normalize = (value) => (value || '').replace(/\s+/g, ' ').trim();
                const isPrice = (value) => /^(Free|Gratis|Miễn phí|(?:[A-Z]{2,4}\$?|[$£€₫¥₹])\s?[\d,.]+|[\d,.]+\s?(?:[A-Z]{2,4}|[$£€₫¥₹]))$/i.test(normalize(value));
                const looksLikeLocation = (value) => {
                    const text = normalize(value);
                    return text.includes(',') || text.includes('United Kingdom') || text.includes('Vietnam') || text.includes('km');
                };

                for (const anchor of anchors) {
                    const href = anchor.getAttribute('href') || '';
                    const match = href.match(/\/marketplace\/item\/(\d+)/);
                    if (!match) continue;
                    const listingId = match[1];
                    if (seen.has(listingId)) continue;
                    seen.add(listingId);

                    const lines = (anchor.innerText || anchor.textContent || '')
                        .split('\\n')
                        .map((line) => normalize(line))
                        .filter(Boolean);
                    if (!lines.length) continue;

                    const price = lines.find((line) => isPrice(line)) || '';
                    const location = [...lines].reverse().find((line) => looksLikeLocation(line)) || '';
                    const title = lines.find((line) => !isPrice(line) && line !== location) || 'Untitled';
                    const images = Array.from(anchor.querySelectorAll('img'))
                        .map((img) => img.src || img.getAttribute('src'))
                        .filter(Boolean);

                    results.push({
                        listing_id: listingId,
                        title,
                        price,
                        location,
                        listing_url: href.startsWith('http') ? href : `https://www.facebook.com${href}`,
                        image_url: images[0] || '',
                        images,
                        seller_name: '',
                        seller_profile_url: '',
                        seller_joined: '',
                        description: '',
                        condition: '',
                        posted_date: '',
                        category: '',
                    });
                }

                return results;
            }""")

            print(f"[INFO] Found {len(search_results)} visible Marketplace result cards")
            listings = [result for result in search_results[:max_listings] if result]
            return [_sanitize_marketplace_listing(listing) for listing in listings if listing]

            
        finally:
            await context.close()
            await browser.close()


async def scrape_marketplace_item(
    listing_id: str,
    storage_path: Path,
    headless: bool = True,
) -> MarketplaceListing | None:
    """Scrape marketplace item details asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")
    
    url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
    
    # Vietnamese labels
    CONDITION_LABEL = "Tình trạng"
    BRAND_LABEL = "Thương hiệu"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless, args=CHROME_NO_SANDBOX_ARGS)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(2000)  # Brief pause for content rendering
            
            # Wait for the listing content to load
            try:
                await page.wait_for_selector("h1", timeout=10000)
            except Exception as e:
                print(f"[DEBUG] h1 not found, continuing anyway: {e}")
            
            # Wait longer for dynamic content to load
            for _ in range(5):
                await page.evaluate("window.scrollTo(0, 0)")
                await page.wait_for_timeout(800)
            
            # Click all "See more" buttons to expand full description
            print("[INFO] Clicking 'See more' buttons to expand content...")
            clicked_count = 0
            for attempt in range(5):  # Try multiple times to click all "See more" buttons
                see_more_buttons = await page.evaluate("""() => {
                    const buttons = Array.from(document.querySelectorAll('button, [role="button"]'))
                        .filter(btn => {
                            const text = btn.textContent.toLowerCase();
                            return text.includes('see more') || text.includes('xem thêm');
                        });
                    return buttons.length;
                }""")
                
                if see_more_buttons == 0:
                    break
                
                await page.evaluate("""() => {
                    const btn = Array.from(document.querySelectorAll('button, [role="button"]'))
                        .find(btn => {
                            const text = btn.textContent.toLowerCase();
                            return text.includes('see more') || text.includes('xem thêm');
                        });
                    if (btn) btn.click();
                }""")
                clicked_count += 1
                await page.wait_for_timeout(500)
            
            print(f"[INFO] Clicked {clicked_count} 'See more' buttons")
            await page.wait_for_timeout(2000)
            
            # Debug: Save screenshot
            await page.screenshot(path="debug_marketplace.png", full_page=True)
            
            script = dedent(f"""
                () => {{
                  const url = window.location.href;
                  const match = url.match(/\\/marketplace\\/item\\/(\\d+)/);
                  if (!match) return null;
                  
                  const listingId = match[1];
                  
                  const normalize = (value) => (value || '').replace(/\s+/g, ' ').trim();
                  const isNoiseText = (value) => ['Notifications', 'Marketplace', 'Facebook'].includes(normalize(value));

                  // Find the main marketplace item container
                  let itemContainer = document.querySelector('[data-testid*="marketplace"]') ||
                                      document.querySelector('main') ||
                                      document.querySelector('[role="main"]') ||
                                      document.body;

                  // Prefer a container anchored around the first plausible listing title.
                  const headingCandidates = Array.from(itemContainer.querySelectorAll('h1, h2, [class*="heading"], [class*="title"]'));
                  const titleHeading = headingCandidates.find((heading) => {{
                    const text = normalize(heading.textContent || heading.innerText || '');
                    return text.length > 5 && text.length < 200 && !isNoiseText(text);
                  }}) || null;
                  if (titleHeading) {{
                    const anchoredContainer = titleHeading.closest('[role="main"] > div, [data-testid*="marketplace"], main > div, article, section, div');
                    if (anchoredContainer) {{
                      itemContainer = anchoredContainer;
                    }}
                  }}
                  
                  // Title - look for a plausible heading, skipping chrome like Notifications.
                  let title = '';
                  if (titleHeading) {{
                    title = normalize(titleHeading.textContent || titleHeading.innerText || '');
                  }} else {{
                    // Fallback: find first large text
                    const headings = itemContainer.querySelectorAll('h1, h2, [class*="heading"], [class*="title"]');
                    if (headings.length > 0) {{
                      for (const h of headings) {{
                        const text = normalize(h.textContent || h.innerText || '');
                        if (text.length > 5 && text.length < 200 && !isNoiseText(text)) {{
                          title = text;
                          break;
                        }}
                      }}
                    }}
                  }}
                  
                  // Get all text from the container for field extraction
                  const allText = itemContainer.textContent;
                  const lines = allText.split('\\n').map(l => l.trim()).filter(l => l);
                  
                  // Description - find longest block that looks like product description
                  let description = '';
                  const descLines = lines.filter(l => 
                    l.length > 50 && l.length < 3000 &&
                    !l.includes('Người bán') && !l.includes('Seller') &&
                    !l.toLowerCase().includes('facebook') &&
                    !l.toLowerCase().includes('notifications') &&
                    !l.match(/^[₫$\\d,.\s]+$/)  // not just prices
                  );
                  if (descLines.length > 0) {{
                    // Pick the LONGEST description candidate (not the first)
                    description = descLines.reduce((a, b) => a.length > b.length ? a : b, '');
                    // If it's still the title, try to find a longer one
                    if (description === title && descLines.length > 1) {{
                      description = descLines.slice(1).reduce((a, b) => a.length > b.length ? a : b, '');
                    }}
                  }}
                  
                  // Price
                  let price = '';
                  for (const line of lines) {{
                    if (line.match(/[\\d.,]+\\s*[₫$]/)) {{
                      // Found a price-like string
                      const match = line.match(/([₫$]?[\\d.,]+\\s*[₫$]?)/);
                      if (match && match[1].length > 0) {{
                        price = line.substring(0, 50);  // Get context around price
                        break;
                      }}
                    }}
                  }}
                  
                  // Location
                  let location = '';
                  for (const line of lines) {{
                    const normalizedLine = normalize(line);
                    if (!normalizedLine) continue;
                    if (
                      normalizedLine.includes('Vietnam') ||
                      normalizedLine.includes('Hồ Chí Minh') ||
                      normalizedLine.includes('Listed in') ||
                      /(?:Quận|Huyện|Phường|Xã|Ấp|Ap|Thành phố)\s+\S+/.test(normalizedLine)
                    ) {{
                      location = normalizedLine;
                      break;
                    }}
                  }}
                  
                  // Condition
                  let condition = '';
                  const condIDX = lines.findIndex(l => l === '{CONDITION_LABEL}' || l.includes('Tình trạng'));
                  if (condIDX >= 0 && condIDX + 1 < lines.length) {{
                    condition = lines[condIDX + 1];
                  }}
                  
                  // Category/Brand
                  let category = '';
                  const catIDX = lines.findIndex(l => l === '{BRAND_LABEL}' || l.includes('Thương hiệu'));
                  if (catIDX >= 0 && catIDX + 1 < lines.length) {{
                    category = lines[catIDX + 1];
                  }}
                  
                  // Seller info
                  const sellerLinks = Array.from(itemContainer.querySelectorAll('a[href]'))
                    .filter(a => {{
                      const href = a.getAttribute('href') || '';
                      const text = a.textContent.trim();
                      return (href.includes('/marketplace/profile/') || href.includes('profile.php?id')) &&
                             text.length > 2 && text.length < 50;
                    }});
                  
                  const sellerName = sellerLinks.length > 0 ? sellerLinks[0].textContent.trim() : '';
                  const sellerProfileUrl = sellerLinks.length > 0 ? sellerLinks[0].getAttribute('href') : '';
                  
                  // Seller join date
                  let sellerJoinDate = '';
                  if (sellerLinks.length > 0) {{
                    const section = sellerLinks[0].closest('div');
                    if (section) {{
                      const joinMatch = section.textContent.match(/(?:Joined\\s+(?:Facebook\\s+)?(?:in\\s+)?)(\\d{{4}}|\\w+\\s+\\d{{4}}|\\d+\\s+\\w+\\s+ago)/i);
                      if (joinMatch) {{
                        sellerJoinDate = joinMatch[1].trim();
                      }}
                    }}
                  }}
                  
                  // Images
                  const images = Array.from(itemContainer.querySelectorAll('img'))
                    .map(img => img.src || img.getAttribute('src'))
                    .filter(src => src && (src.includes('scontent') || src.includes('fbcdn')))
                    .slice(0, 10);
                  
                  return {{
                    listing_id: listingId,
                    title: title || 'Untitled',
                    price: price,
                    location: location,
                    listing_url: url,
                    image_url: images[0] || '',
                    images: images,
                    seller_name: sellerName,
                    seller_profile_url: sellerProfileUrl ? `https://www.facebook.com${{sellerProfileUrl}}` : '',
                    seller_joined: sellerJoinDate,
                    description: description,
                    condition: condition,
                    posted_date: '',
                    category: category
                  }};
                }}
            """)
            
            result = await page.evaluate(script)
            result = _sanitize_marketplace_listing(result)
            
            # Debug
            if result and '_debug' in result:
                debug = result['_debug']
                print(f"[DEBUG] Total spans: {debug['totalSpans']}, conditionIndex: {debug['conditionIndex']}")
                print(f"[DEBUG] hasDescSpan: {debug.get('hasDescSpan')}, longTextCount: {debug.get('longTextCount')}")
                print(f"[DEBUG] hasSellerLink: {debug.get('hasSellerLink')}, allLinksCount: {debug.get('allLinksCount')}")
                print(f"[DEBUG] price={result.get('price')}, seller={result.get('seller_name')}, desc_len={len(result.get('description', ''))}")
            
            return result
            
        finally:
            await context.close()
            await browser.close()


async def scrape_facebook_group(
    group_url: str,
    storage_path: Path,
    max_posts: int = 0,
    scrolls: int = 5,
    scroll_delay: float = 2.0,
    headless: bool = True,
) -> dict:
    """Scrape Facebook group posts asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")

    group_id: str | None = None
    m = re.search(r"/groups/(\d+)", group_url)
    if m:
        group_id = m.group(1)

    results: list[dict[str, str]] = []
    seen = set()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless,
            args=CHROME_NO_SANDBOX_ARGS,
        )
        context = await browser.new_context(
            storage_state=str(storage_path),
            viewport={"width": DEFAULT_VIEWPORT_WIDTH, "height": DEFAULT_VIEWPORT_HEIGHT},
        )
        page = await context.new_page()

        await page.goto(group_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(WAIT_AFTER_NAVIGATION_MS)

        try:
            await page.get_by_role(
                "button", name=re.compile(r"allow all cookies|accept all|accept cookies", re.I)
            ).first.click(timeout=WAIT_AFTER_NAVIGATION_MS)
        except Exception:
            pass

        try:
            await page.wait_for_selector("div[role='article']", timeout=WAIT_FOR_FEED_TIMEOUT_MS)
            await page.wait_for_function(FEED_READY_SCRIPT, timeout=WAIT_FOR_FEED_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            pass

        scroll_delay_ms = int(scroll_delay * MS_PER_SECOND)
        for _ in range(max(scrolls, NO_SCROLLS)):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(scroll_delay_ms)

        await expand_see_more_async(page)
        await warm_posts_async(page)
        
        await page.wait_for_timeout(3000)

        raw_posts = await extract_posts_via_eval_async(page)
        for data in raw_posts:
            candidate_hrefs = data.pop("candidate_hrefs", []) if isinstance(data, dict) else []
            if candidate_hrefs:
                if not data.get("post_url"):
                    data["post_url"] = select_best_post_url(candidate_hrefs)
                if not data.get("post_id"):
                    data["post_id"] = extract_post_id_from_urls(candidate_hrefs)

            data = ensure_required_fields(data, group_id, fill_value=MISSING_FIELD_VALUE)
            data["phone_numbers"] = extract_phone_numbers(data.get("text"), data.get("raw_text"))
            data.update(extract_structured_lead_fields(data))

            author = data.get("author") or ""
            text = data.get("text") or ""
            key = data.get("post_url") or f"{author}|{text}"
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            results.append(data)
            if max_posts != MAX_POSTS_NO_LIMIT and len(results) >= max_posts:
                break

        await context.close()
        await browser.close()

    return {"count": len(results), "posts": results}


async def extract_posts_via_eval_async(page) -> list[PostPayload]:
    """Extract post payloads from the current page DOM via JS evaluation."""
    from textwrap import dedent
    
    script = dedent(
        f"""
        () => {{
          const maxCandidateHrefs = {MAX_CANDIDATE_HREFS};
          const maxParentTraversal = {MAX_PARENT_TRAVERSAL};
          const pick = (root, sel) => root.querySelector(sel);
          const normalizeHref = (href) => {{
            if (!href) return null;
            const trimmed = href.trim();
            if (!trimmed || trimmed === '#' || trimmed.startsWith('?')) return null;
            if (trimmed.startsWith('javascript:')) return null;
            return trimmed;
          }};

          const getCandidateHrefs = (root) => {{
            const anchors = Array.from(root.querySelectorAll('a'));
            const hrefs = [];
            for (const a of anchors) {{
              const attrHref = normalizeHref(a.getAttribute('href'));
              const propHref = normalizeHref(a.href);
              const candidate = attrHref || propHref;
              if (!candidate) continue;
              if (candidate === window.location.href) continue;
              hrefs.push(candidate);
            }}
            return Array.from(new Set(hrefs)).slice(0, maxCandidateHrefs);
          }};

          const isPostHref = (href) =>
            href &&
            (href.includes('/posts/') ||
             href.includes('/permalink/') ||
             href.includes('permalink.php') ||
             href.includes('story_fbid=') ||
             (href.includes('/groups/') && href.includes('/posts/')));

          const bestPostHref = (hrefs) => {{
            const candidates = hrefs.filter(isPostHref);
            if (!candidates.length) return null;
            candidates.sort((a, b) => b.length - a.length);
            return candidates[0];
          }};

          const isTimestampLabel = (label) => {{
            if (!label) return false;
            const lower = label.toLowerCase();
            return lower.includes(' at ') ||
              lower.includes('yesterday') ||
              lower.includes('today') ||
              lower.includes('just now') ||
              /\\d{{1,2}}:\\d{{2}}/.test(lower) ||
              /\\d{{4}}/.test(lower) ||
              /\\b\\d+\\s*(m|min|mins|h|hr|hrs|d|day|days|w|wk|wks|y|yr|yrs)\\b/.test(lower) ||
              /\\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\\b/.test(lower);
          }};

          const extractTimestamp = (root, postHref) => {{
            const abbr = pick(root, 'abbr');
            if (abbr) {{
              const t = (abbr.getAttribute('title') || abbr.innerText || '').trim();
              if (t) return t;
              const utime = abbr.getAttribute('data-utime');
              if (utime) return utime;
            }}
            const utimeEl = pick(root, '[data-utime]');
            if (utimeEl) {{
              const ut = utimeEl.getAttribute('data-utime');
              if (ut) return ut;
            }}
            const timeLink = Array.from(root.querySelectorAll('a[aria-label][href]'))
              .find(a => isPostHref(a.getAttribute('href') || '') && isTimestampLabel(a.getAttribute('aria-label')));
            if (timeLink) {{
              const t = (timeLink.getAttribute('aria-label') || '').trim();
              if (t) return t;
            }}
            const visibleTimeLink = Array.from(root.querySelectorAll('a[href]'))
              .find(a => isPostHref(a.getAttribute('href') || '') && isTimestampLabel(a.innerText || a.textContent || ''));
            if (visibleTimeLink) {{
              const t = (visibleTimeLink.innerText || visibleTimeLink.textContent || '').trim();
              if (t) return t;
            }}
            const timeTextEl = Array.from(root.querySelectorAll('a, span'))
              .find(el => isTimestampLabel(el.getAttribute('aria-label') || el.innerText || ''));
            if (timeTextEl) {{
              const label = (timeTextEl.getAttribute('aria-label') || '').trim();
              const text = (timeTextEl.innerText || timeTextEl.textContent || '').trim();
              return label || text || null;
            }}
            return null;
          }};

          const pickAuthor = (root) => {{
            const normalizeText = (value) => (value || '').replace(/\\s+/g, ' ').trim();
            const looksLikeUrlText = (value) => /https?:\/\//i.test(value || '') || /wa\.me\//i.test(value || '') || /www\./i.test(value || '') || /\.(com|net|org|io|co|in|biz)\b/i.test(value || '');
            const isFacebookNativeHref = (href) => !!href && (href.startsWith('/') || href.includes('facebook.com'));
            const isExternalOrRedirectHref = (href) => !!href && (href.includes('l.facebook.com') || href.includes('/l.php') || (!href.startsWith('/') && !href.includes('facebook.com')));
            const headingCandidates = Array.from(root.querySelectorAll('h1, h2, h3, h4, [role="heading"]'))
              .map(node => normalizeText(node.textContent || node.innerText))
              .filter(text => text && !looksLikeUrlText(text) && !isTimestampLabel(text));
            const headingName = headingCandidates[0] || null;

            const anchors = Array.from(root.querySelectorAll('a[role="link"][href], a[href]'))
              .filter(a => normalizeText(a.innerText || a.textContent));
            const isProfileHref = (href) =>
              isFacebookNativeHref(href) && (
                href.includes('/user/') ||
                href.includes('profile.php') ||
                href.includes('/people/')
              );
            const preferred = anchors.filter(a => isProfileHref(a.getAttribute('href') || ''));
            const filtered = anchors.filter(a => {{
              const href = a.getAttribute('href') || '';
              const text = normalizeText(a.textContent || a.innerText);
              return !isExternalOrRedirectHref(href) &&
                     !looksLikeUrlText(text) &&
                     !href.includes('/posts/') &&
                     !href.includes('/permalink/') &&
                     !href.includes('story_fbid=') &&
                     !href.includes('/photo') &&
                     !href.includes('/stories/') &&
                     !href.includes('/hashtag/');
            }});
            const target = preferred[0] || filtered[0] || null;
            const targetName = target ? normalizeText(target.textContent || target.innerText) : null;
            const name = headingName || targetName;
            const url = target ? target.getAttribute('href') : null;
            return {{ name: name || null, url: url || null }};
          }};

          const messageNodes = Array.from(document.querySelectorAll('div[data-ad-preview=\"message\"]'));
          if (messageNodes.length) {{
            return messageNodes.map(msg => {{
              let root = msg.closest('div[role=\"article\"]');
              if (!root) {{
                root = msg;
                for (let i = 0; i < maxParentTraversal && root; i++) {{
                  const hrefs = getCandidateHrefs(root);
                  if (hrefs.length) break;
                  root = root.parentElement;
                }}
              }}
              if (!root) root = msg.parentElement || msg;
              const candidate_hrefs = getCandidateHrefs(root);
              const linkHref = bestPostHref(candidate_hrefs);
              const authorPick = pickAuthor(root);
              const timestamp = extractTimestamp(root, linkHref);
              const text = (msg.innerText || msg.textContent || '').trim() || null;
              const raw_text = ((root.innerText || root.textContent) || '').trim() || null;

              return {{
                author: authorPick.name,
                author_url: authorPick.url,
                timestamp,
                post_id: null,
                post_url: linkHref,
                text,
                raw_text,
                candidate_hrefs
              }};
            }});
          }}

          const articles = Array.from(document.querySelectorAll('div[role=\"article\"]'));
          return articles.map(a => {{
            const candidate_hrefs = getCandidateHrefs(a);
            const linkHref = bestPostHref(candidate_hrefs);
            const msgEl = pick(a, \"div[data-ad-preview='message']\");
            const authorPick = pickAuthor(a);
            const timestamp = extractTimestamp(a, linkHref);
            const text = msgEl ? (msgEl.innerText || '').trim() || null : null;
            const raw_text = ((a.innerText || a.textContent) || '').trim() || null;
            return {{
              author: authorPick.name,
              author_url: authorPick.url,
              timestamp,
              post_id: null,
              post_url: linkHref,
              text,
              raw_text,
              candidate_hrefs
            }};
          }});
        }}
        """
    ).strip()
    return await page.evaluate(script)


async def expand_see_more_async(page) -> None:
    """Async version of expand_see_more."""
    print("[DEBUG] expand_see_more starting - clicking 'See more' to reveal hidden content")
    
    try:
        script = """
        () => {
            let clicked = 0;
            let allElements = document.querySelectorAll('*');
            
            for (let elem of allElements) {
                const text = (elem.innerText || elem.textContent || '').trim();
                
                if (text === 'See more' || text === 'See more…' || text === '… See more') {
                    try {
                        if (elem.offsetHeight > 0) {
                            elem.click();
                            clicked++;
                        }
                    } catch (e) {
                        try {
                            if (elem.parentElement && elem.parentElement.offsetHeight > 0) {
                                elem.parentElement.click();
                                clicked++;
                            }
                        } catch (e2) {}
                    }
                }
            }
            return clicked;
        }
        """
        
        for attempt in range(3):
            clicked = await page.evaluate(script)
            print(f"[DEBUG] Attempt {attempt+1}: Clicked {clicked} 'See more' elements")
            
            if clicked == 0:
                break
            
            await page.wait_for_timeout(2000)
                
    except Exception as e:
        print(f"[DEBUG] Error in expand_see_more: {e}")


async def warm_posts_async(page, limit: int = MAX_WARM_POSTS) -> None:
    """Async version of warm_posts."""
    try:
        articles = page.locator("div[role='article']")
        count = min(await articles.count(), limit)
        for i in range(count):
            item = articles.nth(i)
            try:
                await item.scroll_into_view_if_needed(timeout=SCROLL_INTO_VIEW_TIMEOUT_MS)
            except Exception:
                pass
            try:
                await item.hover(timeout=HOVER_TIMEOUT_MS)
            except Exception:
                pass
            await page.wait_for_timeout(WARM_POST_WAIT_MS)
    except Exception:
        pass
