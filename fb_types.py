"""Type definitions for Facebook scraper."""
from __future__ import annotations
from typing import TypedDict

PostPayload = dict[str, str | None | list[str]]


class MarketplaceListing(TypedDict, total=False):
    """Marketplace listing data."""
    listing_id: str
    title: str
    price: str
    location: str
    listing_url: str
    image_url: str
    images: list[str]
    seller_name: str
    seller_profile_url: str
    description: str
    condition: str
    posted_date: str
    category: str


class PostIdScore:
    """Relative confidence scores for post ID extraction sources."""
    story_fbid = 100
    permalink = 90
    posts = 80
    pcb_set = 70
    source_id = 60
    fbid = 50
    fallback = -1
