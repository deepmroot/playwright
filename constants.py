"""Constants for Facebook scraper."""
from pathlib import Path

FACEBOOK_BASE = "https://www.facebook.com"
DEFAULT_GROUP_URL = "https://www.facebook.com/groups/462667276465477"
DEFAULT_STORAGE_PATH = Path(".profiles/facebook/auth.json")
DEFAULT_SCROLL_COUNT = 5
DEFAULT_SCROLL_DELAY_SECONDS = 2.0
DEFAULT_MAX_POSTS = 0
DEFAULT_VIEWPORT_WIDTH = 1280
DEFAULT_VIEWPORT_HEIGHT = 800

MS_PER_SECOND = 1000
NO_SCROLLS = 0
MIN_SCROLL_ATTEMPTS = 1
MAX_POSTS_NO_LIMIT = 0

WAIT_AFTER_NAVIGATION_MS = 2000
WAIT_FOR_FEED_TIMEOUT_MS = 20000
CLICK_TIMEOUT_MS = 1000
SCROLL_INTO_VIEW_TIMEOUT_MS = 2000
HOVER_TIMEOUT_MS = 1000

MAX_PARENT_TRAVERSAL = 10
MAX_CANDIDATE_HREFS = 200
MAX_EXPAND_BUTTONS = 50
MAX_WARM_POSTS = 30
WARM_POST_WAIT_MS = 150

MISSING_FIELD_VALUE = "(missing)"
CHROME_NO_SANDBOX_ARGS = ["--no-sandbox"]

SINGLE_CHAR_LENGTH = 1
URL_LENGTH_FALLBACK = -1
DERIVED_POST_ID_PREFIX = "derived_"
DERIVED_POST_ID_LENGTH = 12
MIN_AUTHOR_TOKEN_COUNT = 6
MIN_SINGLE_CHAR_TOKEN_RATIO = 0.6
MIN_AUTHOR_LENGTH = 2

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

# Marketplace listing fields (13 standard fields)
MARKETPLACE_FIELDS = [
    "listing_id",
    "title",
    "price",
    "location",
    "listing_url",
    "image_url",
    "images",
    "seller_name",
    "seller_profile_url",
    "description",
    "condition",
    "posted_date",
    "category",
]

# Marketplace selectors (based on research from tests/page_structure.txt)
MARKETPLACE_SELECTORS = {
    "title": "h1",
    "description": "span.x193iq5w.xeuugli.x13faqbe.x1vvkbs.x10flsy6.x1lliih",
    "condition_label": "span.x193iq5w.xeuugli.x13faqbe.x1vvkbs.x10flsy6.x6prxxf",  # Look for "Tình trạng"
    "brand_label": "span.x193iq5w.xeuugli.x13faqbe.x1vvkbs.x10flsy6.x6prxxf",  # Look for "Thương hiệu"
    "seller_link": "a[href*='/marketplace/profile/']",
    "location": "span.x193iq5w.xeuugli.x13faqbe.x1vvkbs.x10flsy6.x6prxxf",  # Contains location text
}

# Vietnamese field labels
MARKETPLACE_LABELS_VI = {
    "condition": "Tình trạng",
    "brand": "Thương hiệu",
    "details": "Chi tiết",
    "new": "Mới",
    "used": "Đã sử dụng",
}
