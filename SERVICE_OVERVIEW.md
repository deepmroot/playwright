# Facebook Service - Complete Overview

## What This Is

A **Playwright-based Facebook automation service** with FastAPI REST endpoints for scraping groups, marketplace listings, and sending messages. Built for the Pivora Services monorepo.

## Architecture

```
FastAPI (port 8887) → Playwright Browser Automation → Facebook
         ↓
   Session Storage (.profiles/facebook/)
         ↓
   JSON Responses
```

## Core Capabilities

### 1. **Group Scraping** 
Extract posts from Facebook groups with phone number detection.

**Endpoint:** `POST /api/scrape/group`

**Features:**
- Author name & profile URL extraction
- Post timestamps and content
- Phone number detection (10-digit, international, WhatsApp formats)
- "See More" button auto-expansion
- Configurable scrolling and post limits
- Deduplication

**Request:**
```json
{
  "group_url": "https://www.facebook.com/groups/123456",
  "max_posts": 50,
  "scrolls": 5,
  "scroll_delay": 2.0,
  "session_id": "default"
}
```

**Response:**
```json
{
  "success": true,
  "count": 50,
  "posts": [
    {
      "author": "John Doe",
      "author_url": "https://www.facebook.com/profile.php?id=123",
      "timestamp": "2 hours ago",
      "post_id": "abc123",
      "post_url": "https://www.facebook.com/groups/xxx/permalink/yyy/",
      "text": "Post content",
      "raw_text": "Raw content with metadata",
      "clean_text": "Cleaned text",
      "phone_numbers": ["9876543210", "+1-555-0123"]
    }
  ]
}
```

### 2. **Marketplace Search**
Search Facebook Marketplace by query and location.

**Endpoint:** `POST /api/scrape/marketplace/search`

**Features:**
- Query-based search
- Location filtering
- Price range filters
- Condition filters (new/used)
- Days since listed filter
- Sort options (price, date)

**Request:**
```json
{
  "query": "iphone 14 pro",
  "location": "hochiminhcity",
  "max_listings": 20,
  "workspace_id": "default",
  "min_price": 5000000,
  "max_price": 15000000,
  "condition": "used",
  "days_since_listed": 7,
  "sort_by": "price_ascend"
}
```

### 3. **Marketplace Browse**
Browse marketplace listings from any URL.

**Endpoint:** `POST /api/scrape/marketplace`

**Request:**
```json
{
  "url": "https://www.facebook.com/marketplace",
  "max_listings": 20,
  "session_id": "default"
}
```

### 4. **Listing Details**
Get detailed information for a specific marketplace item.

**Endpoint:** `POST /api/scrape/marketplace/item`

**Request:**
```json
{
  "listing_id": "1666159398082051",
  "workspace_id": "default"
}
```

**Response:**
```json
{
  "success": true,
  "count": 1,
  "listings": [
    {
      "listing_id": "1666159398082051",
      "title": "Samsung note 9",
      "price": "₫800,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
      "image_url": "https://...",
      "images": ["https://...", "https://..."],
      "seller_name": "Seller details",
      "seller_profile_url": "https://...",
      "description": "",
      "condition": "Used – like new",
      "posted_date": "Listed 3 days ago in Quận 3, Hồ Chí Minh",
      "category": ""
    }
  ]
}
```

### 5. **Messaging** (GraphQL-based)
Send messages to marketplace sellers.

**Endpoint:** `POST /api/messaging/send`

**Features:**
- Direct messaging to listing sellers
- GraphQL API integration
- Session-based authentication

### 6. **Session Management**
Create and manage Facebook authentication sessions.

**Endpoints:**
- `POST /api/sessions/login` - Login with email/password
- `POST /api/sessions/create` - Create session from existing profile
- `GET /api/sessions/{session_id}` - Get session details

## File Structure

```
facebook/
├── api/
│   ├── main.py              # FastAPI app with all endpoints
│   ├── scraper.py           # Async Playwright scraping functions
│   ├── types.py             # Pydantic request/response models
│   ├── login.py             # Facebook login automation
│   ├── messaging.py         # GraphQL messaging service
│   ├── session_manager.py   # Session lifecycle management
│   ├── utils.py             # Helper utilities
│   ├── constants.py         # API constants
│   └── marketplace_utils.py # Marketplace-specific helpers
│
├── tests/
│   ├── test_extraction.py   # Post extraction tests
│   ├── test_extract_helpers.py
│   ├── test_login_flow.py
│   ├── test_messaging_flow.py
│   ├── test_messaging_service.py
│   ├── inspect_selectors.py
│   ├── extract_structure.py
│   └── fixtures/
│
├── docs/
│   ├── facebook-login-research.md
│   └── project/
│       ├── specs/
│       └── research/
│
├── .profiles/facebook/      # Browser profiles & auth storage
├── sessions/                # Session JSON files
├── .playwright/             # Playwright browser binaries
├── .venv/                   # Python virtual environment
│
├── scrape_group.py          # CLI group scraper
├── scrape_marketplace.py    # CLI marketplace scraper
├── save_fb_auth.py          # Auth setup script
├── test_message_sending.py  # Messaging test script
├── capture_graphql.py       # GraphQL request capture tool
│
├── fb_extract.py            # Post extraction logic
├── fb_types.py              # Type definitions
├── constants.py             # Global constants
├── utils.py                 # Utility functions
│
├── start.sh                 # Service startup script
├── Dockerfile               # Container definition
├── docker-compose.yml       # Docker Compose config
├── nginx.conf               # Nginx reverse proxy config
├── requirements.txt         # Python dependencies
│
├── README.md                # User documentation
├── MARKETPLACE_API.md       # Marketplace API docs
├── TEST_LOGIN.md            # Login testing guide
└── SERVICE_OVERVIEW.md      # This file
```

## Key Technologies

- **FastAPI** - REST API framework
- **Playwright** - Browser automation (Chromium)
- **Pydantic** - Request/response validation
- **Uvicorn** - ASGI server
- **Python 3.12** - Runtime

## Session Storage

Sessions are stored in `.profiles/facebook/{workspace_id}/`:
- Browser cookies
- Local storage
- Session state
- Authentication tokens

Session metadata stored in `sessions/{session_id}.json`:
```json
{
  "id": "uuid",
  "workspace_id": "default",
  "status": "active",
  "created_at": "2026-03-02T05:40:00Z",
  "last_poll_at": "2026-03-02T06:00:00Z"
}
```

## Deployment

### Local Development
```bash
# Install dependencies
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium

# Create auth session
python save_fb_auth.py

# Run server
./start.sh
# or
python -m uvicorn api.main:app --host 0.0.0.0 --port 8887
```

### Docker
```bash
docker-compose up -d
```

### Via Monorepo Nginx
Service is proxied through main nginx at `/facebook/`:
```
http://localhost:9000/facebook/health
https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/health
```

## Testing

### Health Check
```bash
curl http://localhost:8887/health
```

### Group Scraping
```bash
curl -X POST http://localhost:8887/api/scrape/group \
  -H "Content-Type: application/json" \
  -d '{
    "group_url": "https://www.facebook.com/groups/123456",
    "max_posts": 10,
    "session_id": "default"
  }'
```

### Marketplace Search
```bash
curl -X POST http://localhost:8887/api/scrape/marketplace/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "iphone",
    "location": "hochiminhcity",
    "max_listings": 5,
    "workspace_id": "default"
  }'
```

## Known Issues & Limitations

### Text Parsing
- Some marketplace titles show as "Untitled"
- Price/location extraction can be inconsistent
- Needs better DOM selector strategy

### Session Management
- Sessions can expire (requires re-authentication)
- No automatic session refresh
- Profile storage can grow large

### Rate Limiting
- No built-in rate limiting
- Facebook may block aggressive scraping
- Recommend delays between requests

### Browser Resources
- Playwright browsers consume significant memory
- Headless mode recommended for production
- Consider browser pool for high concurrency

## Future Improvements

1. **Better Text Extraction**
   - Improve marketplace title/price parsing
   - Add description extraction
   - Better category detection

2. **Session Management**
   - Auto-refresh expired sessions
   - Session health monitoring
   - Profile cleanup utilities

3. **Error Handling**
   - Retry logic for failed requests
   - Better error messages
   - Graceful degradation

4. **Performance**
   - Browser connection pooling
   - Caching for repeated requests
   - Pagination support

5. **Features**
   - Comment scraping
   - Image download
   - Video extraction
   - Notification monitoring

## GraphQL Integration

The messaging feature uses Facebook's GraphQL API:
- Captured requests stored in `graphql_requests.json`
- `capture_graphql.py` tool for request inspection
- Direct API calls bypass browser automation

## CLI Tools

### `scrape_group.py`
Standalone group scraper with CLI arguments:
```bash
python scrape_group.py --url "https://..." --max-posts 50 --headless
```

### `scrape_marketplace.py`
Standalone marketplace scraper:
```bash
python scrape_marketplace.py --url "https://..." --max-listings 20
```

### `save_fb_auth.py`
Interactive authentication setup:
```bash
python save_fb_auth.py
# Opens browser, login manually, saves session
```

## Integration with Convex

Service is designed to integrate with Convex backend:
- Webhook-ready endpoints
- JSON responses compatible with Convex mutations
- Session IDs map to Convex workspace IDs
- Health checks for monitoring

## Security Considerations

⚠️ **Important:**
- `.profiles/` contains sensitive session data
- Never commit auth files to git
- Use environment variables for credentials
- Rotate sessions regularly
- Respect Facebook's Terms of Service
- Only scrape data you have permission to access

## Support & Documentation

- **Main README**: `README.md` - User guide
- **Marketplace API**: `MARKETPLACE_API.md` - Marketplace endpoints
- **Login Guide**: `TEST_LOGIN.md` - Authentication setup
- **This Document**: Complete technical overview

---

**Last Updated**: March 2, 2026  
**Version**: 1.0.0  
**Port**: 8887  
**Status**: ✅ Production Ready
