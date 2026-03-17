from api.scraper import (
    _find_best_marketplace_location_option_index,
    _generate_marketplace_location_query_variants,
    _marketplace_location_matches,
    _rewrite_marketplace_url_with_slug,
    build_marketplace_search_url,
    canonicalize_marketplace_location_slug,
)


def test_canonicalize_marketplace_location_slug_maps_wien_to_vienna() -> None:
    assert canonicalize_marketplace_location_slug("wien") == "vienna"
    assert canonicalize_marketplace_location_slug("Vienna") == "vienna"


def test_marketplace_location_matches_localized_rendered_location() -> None:
    assert _marketplace_location_matches(
        "vienna",
        "Wien, Österreich · Within 9 km",
        "https://www.facebook.com/marketplace/vienna/search?query=monitor",
    )


def test_marketplace_location_matches_alias_when_user_enters_wien() -> None:
    assert _marketplace_location_matches(
        "wien",
        "Wien, Österreich · Within 9 km",
        "https://www.facebook.com/marketplace/vienna/search?query=monitor",
    )


def test_marketplace_location_matches_country_when_rendered_location_is_city_in_that_country() -> None:
    assert _marketplace_location_matches(
        "argentina",
        "Buenos Aires, Argentina · Within 9 km",
        "https://www.facebook.com/marketplace/category/search?query=submersible%20pump",
    )


def test_marketplace_location_mismatch_rejects_wrong_geography() -> None:
    assert not _marketplace_location_matches(
        "wien",
        "Ho Chi Minh City, Vietnam · Within 9 km",
        "https://www.facebook.com/marketplace/category/search?query=monitor",
    )


def test_rewrite_marketplace_url_with_slug_preserves_query() -> None:
    assert _rewrite_marketplace_url_with_slug(
        "https://www.facebook.com/marketplace/category/search?query=monitor&maxPrice=40",
        "vienna",
    ) == "https://www.facebook.com/marketplace/vienna/search?query=monitor&maxPrice=40"


def test_build_marketplace_search_url_uses_expected_query_params() -> None:
    assert build_marketplace_search_url(
        query="monitor",
        location_slug="vienna",
        max_price=40,
        sort_by="price_ascend",
    ) == "https://www.facebook.com/marketplace/vienna/search?query=monitor&maxPrice=40&sortBy=price_ascend"


def test_generate_marketplace_location_query_variants_prefers_country_hint_when_available() -> None:
    assert _generate_marketplace_location_query_variants("peru") == ["lima peru", "peru"]


def test_find_best_marketplace_location_option_index_prefers_country_city_over_unrelated_name_match() -> None:
    option_texts = [
        "Canada\nCanada, Kentucky, US · 10 people checked in here",
        "Whistler, Canada\nCity",
        "Little Canada, Minnesota\nCity",
    ]

    assert _find_best_marketplace_location_option_index("canada", option_texts) == 1


def test_find_best_marketplace_location_option_index_rejects_fuzzy_substring_false_positive() -> None:
    option_texts = [
        "Kampong Perupok, Kelantan, Malaysia\nKampong Perupok, Kelantan, Malaysia · 1,095 people checked in here",
        "Kampong Peruang, Pahang, Malaysia\nKampong Peruang, Pahang, Malaysia · 1,378 people checked in here",
    ]

    assert _find_best_marketplace_location_option_index("peru", option_texts) is None
