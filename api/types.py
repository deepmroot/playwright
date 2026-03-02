"""Request and response models for Facebook scraper API."""
from pydantic import BaseModel, Field
from typing import Optional


class SendMessageRequest(BaseModel):
    listing_url: str
    message: str


class SendMessageResponse(BaseModel):
    success: bool
    message_id: Optional[str] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    service: str = "facebook-scraper-api"
    timestamp: str
    uptime: float


class ScrapeGroupRequest(BaseModel):
    group_url: str = Field(..., description="Facebook group URL to scrape")
    max_posts: int = Field(default=0, description="Maximum posts to return (0 = no limit)")
    scrolls: int = Field(default=5, description="Number of scrolls to load posts")
    scroll_delay: float = Field(default=2.0, description="Delay between scrolls in seconds")
    session_id: str = Field(default="default", description="Session ID for authentication")


class PostData(BaseModel):
    author: str
    author_url: str
    timestamp: str
    post_id: str
    post_url: str
    text: str
    raw_text: str
    clean_text: str
    phone_numbers: list[str]


class ScrapeGroupResponse(BaseModel):
    success: bool
    count: int = 0
    posts: list[PostData] = []
    error: str | None = None


class ScrapeMarketplaceRequest(BaseModel):
    url: str = Field(..., description="Marketplace URL to scrape")
    max_listings: int = Field(default=20, description="Maximum listings to return")
    session_id: str = Field(default="default", description="Session ID for authentication")


class MarketplaceListingData(BaseModel):
    listing_id: str
    title: str
    price: str
    location: str
    listing_url: str
    image_url: str
    images: list[str] = []
    seller_name: str = ""
    seller_profile_url: str = ""
    seller_joined: str = ""
    description: str = ""
    condition: str = ""
    posted_date: str = ""
    category: str = ""


class ScrapeMarketplaceResponse(BaseModel):
    success: bool
    count: int = 0
    listings: list[MarketplaceListingData] = []
    error: str | None = None


class ScrapeMarketplaceItemRequest(BaseModel):
    listing_id: str = Field(..., description="Marketplace listing ID")
    workspace_id: str = Field(default="default", description="Workspace ID for authentication")


class SearchMarketplaceRequest(BaseModel):
    query: str = Field(..., description="Search query (e.g., 'iphone 14 pro')")
    location: str = Field(default="hochiminhcity", description="Location slug (e.g., 'hochiminhcity')")
    max_listings: int = Field(default=20, description="Maximum listings to return")
    workspace_id: str = Field(default="default", description="Workspace ID for authentication")
    
    # Filters
    min_price: int | None = Field(default=None, description="Minimum price filter")
    max_price: int | None = Field(default=None, description="Maximum price filter")
    days_since_listed: int | None = Field(default=None, description="Days since listed (1, 7, 30)")
    condition: str | None = Field(default=None, description="Condition filter (new, used)")
    sort_by: str | None = Field(default=None, description="Sort by (creation_time_descend, price_ascend, price_descend)")
