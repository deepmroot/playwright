from api.scraper import (
    _extract_description_text,
    _extract_location_text,
    _extract_price_text,
    _is_fragment_only_marketplace_location,
    _sanitize_marketplace_listing,
)


def test_extract_location_text_rejects_fragment_only_quan() -> None:
    assert _extract_location_text("Quận") == ""
    assert _extract_location_text("Quận   ") == ""


def test_extract_location_text_keeps_full_location_phrase() -> None:
    assert _extract_location_text("Quận 1, Hồ Chí Minh, Vietnam") == "Quận 1, Hồ Chí Minh, Vietnam"


def test_fragment_only_location_helper_rejects_bare_admin_tokens() -> None:
    assert _is_fragment_only_marketplace_location("Quận")
    assert _is_fragment_only_marketplace_location("Phường")
    assert not _is_fragment_only_marketplace_location("Quận 1, Hồ Chí Minh")


def test_extract_description_text_ignores_location_and_ui_noise() -> None:
    raw = """
    iPhone 14 Pro Max
    Quận 1, Hồ Chí Minh, Vietnam
    Trong vòng 9 km
    Nhắn tin
    Không trầy xước, máy zin đẹp, pin tốt, tặng kèm ốp lưng và kính cường lực.
    """
    assert _extract_description_text(raw, "iPhone 14 Pro Max") == ""


def test_extract_price_text_handles_non_symbol_currency_prefixes() -> None:
    assert _extract_price_text("CA$150") == "CA$150"
    assert _extract_price_text("PLN390") == "PLN390"
    assert _extract_price_text("49 PEN") == "49 PEN"


def test_sanitize_marketplace_listing_clears_fragment_only_location() -> None:
    listing = {
        "title": "iPhone 14 Pro Max",
        "price": "12.000.000 ₫",
        "location": "Quận",
        "description": "Không trầy xước, máy zin đẹp, pin tốt, tặng kèm ốp lưng và kính cường lực.",
        "condition": "Đã qua sử dụng - Tốt",
    }

    sanitized = _sanitize_marketplace_listing(listing)

    assert sanitized is not None
    assert sanitized["location"] == ""
    assert sanitized["condition"] == "Đã qua sử dụng - Tốt"
