"""Utility functions for Facebook Marketplace scraping."""
from typing import Any


def extract_field_after_label(elements: list[dict[str, Any]], label: str) -> str:
    """Extract field value that appears after a label.
    
    Args:
        elements: List of {text, tag, classes} dicts from page
        label: Label text to search for (e.g., "Tình trạng", "Thương hiệu")
    
    Returns:
        Value text that appears after the label, or empty string
    
    Example:
        elements = [
            {"text": "Tình trạng", ...},
            {"text": "Mới", ...},
        ]
        extract_field_after_label(elements, "Tình trạng") -> "Mới"
    """
    for i, elem in enumerate(elements):
        if elem.get("text") == label and i + 1 < len(elements):
            return elements[i + 1].get("text", "")
    return ""


def validate_marketplace_listing(data: dict[str, Any]) -> tuple[bool, list[str]]:
    """Validate marketplace listing has all required fields.
    
    Args:
        data: Listing data dictionary
    
    Returns:
        (is_valid, missing_fields)
    """
    from facebook.constants import MARKETPLACE_FIELDS
    
    missing = []
    for field in MARKETPLACE_FIELDS:
        if field not in data or not data[field]:
            # Allow empty arrays for images
            if field == "images" and field in data:
                continue
            missing.append(field)
    
    return len(missing) == 0, missing


def normalize_condition(text: str) -> str:
    """Normalize condition text to standard values.
    
    Args:
        text: Raw condition text (e.g., "Mới", "Đã sử dụng", "New", "Used")
    
    Returns:
        Normalized condition: "new", "used", or original text
    """
    text_lower = text.lower().strip()
    
    if text_lower in ["mới", "new"]:
        return "new"
    elif text_lower in ["đã sử dụng", "used"]:
        return "used"
    
    return text


def extract_price_from_text(text: str) -> str:
    """Extract price from text containing currency symbols.
    
    Args:
        text: Text containing price (e.g., "5.500.000 US$", "Miễn phí")
    
    Returns:
        Price string or "Free" if no price found
    """
    import re
    
    # Check for "free" indicators
    if any(word in text.lower() for word in ["miễn phí", "free", "0 đ"]):
        return "Free"
    
    # Extract price with currency
    price_pattern = r'[\d.,]+\s*(?:đ|₫|\$|USD|VND)'
    match = re.search(price_pattern, text, re.IGNORECASE)
    
    if match:
        return match.group(0).strip()
    
    return ""
