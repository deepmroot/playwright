# Research: Facebook Marketplace Scraper with Playwright

**Date:** 2026-03-02

**Author:** AI Assistant

**Status:** In Progress

## Overview

Investigate Facebook Marketplace scraping using Playwright CLI to understand DOM structure, authentication requirements, and data extraction patterns. Goal is to build a scraper similar to the existing Facebook group scraper that can extract marketplace listings with product details, prices, seller info, and images.

## Questions to Answer

1. What is the DOM structure of Facebook Marketplace pages (search results, listing details)?
2. How does authentication work for Marketplace access?
3. What selectors are needed to extract listing data (title, price, location, description, images, seller)?
4. Can we reuse the existing auth.json session from the group scraper?
5. What are the pagination and infinite scroll patterns?
6. How should the API endpoints be structured (follow existing /api/scrape/group pattern)?

## Scope

**Included:**
- Use playwright-cli to inspect Marketplace DOM structure
- Identify selectors for listing extraction
- Test authentication with existing auth.json
- Document pagination/scroll behavior
- Define data model for marketplace listings
- Plan API endpoint structure
- Create curl test commands for ngrok server

**Excluded:**
- Image downloading (just extract URLs initially)
- Advanced filtering/search parameters (start with basic search)
- Real-time monitoring/webhooks
- Multi-account support

## Findings

### Playwright CLI Investigation

**Commands to run:**
```bash
# Launch with existing auth
playwright codegen --load-storage=auth.json https://www.facebook.com/marketplace

# Inspect search results page
playwright codegen --load-storage=auth.json "https://www.facebook.com/marketplace/category/search?query=<term>"

# Inspect listing detail page
playwright codegen --load-storage=auth.json "https://www.facebook.com/marketplace/item/<id>"
```

### DOM Structure Analysis

**Search Results Page (Browse All):**
- Main container: `main[aria-label="Collection of Marketplace items"]`
- Listing cards: Links with pattern `/marketplace/item/{id}/`
- Each card contains:
  - Image: `img` with alt text "{title} in {location}"
  - Price: `generic` element with currency symbol (₫)
  - Title: `generic` element with product name
  - Location: `generic` element with city/region

**Listing Detail Page:**
- Title: `heading[level=1]` with product name
- Price: `generic` element after title (₫800,000)
- Posted date: `generic` with text "Listed {time} ago in {location}"
- Location link: `link` to `/marketplace/{city}/`
- Condition: Under "Details" heading, list item with "Condition" label
- Description: `generic` element with full text description
- Seller name: `link` with seller profile URL pattern `/marketplace/profile/{id}/`
- Seller profile: `/marketplace/profile/{user_id}/?product_id={listing_id}`
- Seller join date: `generic` with "Joined Facebook in {year}"
- Images: Multiple `button[aria-label="Thumbnail {n}"]` with product photos

**Key Patterns:**
- Listing ID in URL: `/marketplace/item/{id}/`
- Seller ID in profile URL: `/marketplace/profile/{user_id}/`
- Location format: "Quận 3, Hồ Chí Minh" or "Ho Chi Minh City, Vietnam"
- Price format: "₫{amount}" (Vietnamese Dong)
- Relative timestamps: "3 days ago", "Listed {time} ago"

### Authentication & Session Management

**Findings:**
- ✅ Existing auth.json CAN be reused after login
- ✅ playwright-cli session management works: `-s=facebook` flag
- ✅ `state-load` and `state-save` commands work correctly
- ✅ Auth persists across page navigations
- Session workflow:
  1. Open browser with named session: `playwright-cli -s=facebook open {url}`
  2. Load auth: `playwright-cli -s=facebook state-load .profiles/facebook/auth.json`
  3. Navigate/interact with authenticated session
  4. Save updated auth: `playwright-cli -s=facebook state-save .profiles/facebook/auth.json`

### Data Model

```python
class MarketplaceListing(TypedDict):
    listing_id: str
    title: str
    price: str
    currency: str
    location: str
    description: str
    seller_name: str
    seller_profile_url: str
    listing_url: str
    images: list[str]
    posted_date: str
    category: str
    condition: str  # new, used, etc.
    raw_html: str  # for debugging
```

## Options Considered

### Option A: Extend Existing Scraper

**Description:** Add marketplace scraping to existing scrape_group.py and API

**Pros:**
- Reuse authentication logic
- Reuse browser setup
- Single codebase
- Shared utilities

**Cons:**
- Mixing concerns (groups vs marketplace)
- Larger file complexity
- Different data models

### Option B: Separate Marketplace Scraper (Recommended)

**Description:** Create scrape_marketplace.py and separate API endpoint

**Pros:**
- Clean separation of concerns
- Independent development
- Easier to maintain
- Can reuse constants.py, utils.py, fb_extract.py
- Clear API boundaries

**Cons:**
- Some code duplication
- Need separate CLI entry point

### Option C: Unified Scraper with Strategy Pattern

**Description:** Generic scraper with pluggable strategies for groups/marketplace

**Pros:**
- Maximum code reuse
- Extensible to other FB features
- Clean architecture

**Cons:**
- Over-engineering for current needs
- More complex initial setup
- Harder to understand

## Recommendations

**Recommend Option B: Separate Marketplace Scraper**

Create parallel structure:
```
facebook_playwright/
├── scrape_group.py          # Existing
├── scrape_marketplace.py    # New
├── api/
│   ├── main.py              # Add marketplace endpoints
│   └── types.py             # Add MarketplaceListing types
├── constants.py             # Shared
├── utils.py                 # Shared
├── fb_extract.py            # Shared utilities
└── auth.json                # Shared session
```

## Next Steps

- [x] Run playwright codegen with auth.json on Marketplace pages
- [x] Document DOM selectors for search results
- [x] Document DOM selectors for listing details
- [x] Test auth.json session reuse
- [ ] Create scrape_marketplace.py with basic extraction
- [ ] Add MarketplaceListing type to api/types.py
- [ ] Add POST /api/scrape/marketplace endpoint
- [ ] Create curl test commands for ngrok server
- [ ] Test end-to-end via ngrok
- [ ] Document API in README.md

### Curl Test Commands (for ngrok)

```bash
# Health check
curl https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/health

# Scrape marketplace listings (browse all)
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.facebook.com/marketplace",
    "max_listings": 20,
    "session_id": "default"
  }'

# Scrape specific category
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.facebook.com/marketplace/hochiminhcity/search/?category_id=479353692612078&query=Electronics",
    "max_listings": 10,
    "session_id": "default"
  }'

# Get listing details
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace/item \
  -H "Content-Type: application/json" \
  -d '{
    "listing_id": "1666159398082051",
    "session_id": "default"
  }'
```

### Implementation Beads

After playwright-cli investigation, create beads for:
1. Create scrape_marketplace.py with DOM extraction
2. Add MarketplaceListing types and API endpoint
3. Add curl test commands and ngrok integration
4. Document marketplace API usage

## References

- Existing Facebook group scraper: `scrape_group.py`
- Playwright codegen docs: https://playwright.dev/docs/codegen
- Facebook Marketplace URL patterns
- Existing API structure: `api/main.py`
