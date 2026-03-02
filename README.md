# Facebook Automation API

FastAPI service for Facebook automation with Playwright - group scraping, marketplace search, and messaging.

## Features

- 🔐 **Session Management**: Multi-workspace authentication with persistent sessions
- 📝 **Group Scraping**: Extract posts with phone number detection
- 🛒 **Marketplace Search**: Search by query, location, price, condition
- 📦 **Listing Details**: Get detailed marketplace item information
- 💬 **Messaging**: Send messages to sellers via GraphQL
- 🌐 **REST API**: FastAPI endpoints with Pydantic validation
- 🐳 **Docker Ready**: Containerized deployment with nginx proxy

## Quick Start

### 1. Install Dependencies
```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
playwright install chromium
```

### 2. Create Authentication Session
```bash
python save_fb_auth.py
# Opens browser - login manually, session saved to .profiles/facebook/
```

### 3. Start API Server
```bash
./start.sh
# or
python -m uvicorn api.main:app --host 0.0.0.0 --port 8887
```

### 4. Test Endpoints
```bash
# Health check
curl http://localhost:8887/health

# Scrape group
curl -X POST http://localhost:8887/api/scrape/group \
  -H "Content-Type: application/json" \
  -d '{"group_url": "https://www.facebook.com/groups/123456", "max_posts": 10}'

# Search marketplace
curl -X POST http://localhost:8887/api/scrape/marketplace/search \
  -H "Content-Type: application/json" \
  -d '{"query": "iphone", "location": "hochiminhcity", "max_listings": 5}'
```

## API Endpoints

### Group Scraping
**POST** `/api/scrape/group`
```json
{
  "group_url": "https://www.facebook.com/groups/123456",
  "max_posts": 50,
  "scrolls": 5,
  "scroll_delay": 2.0,
  "session_id": "default"
}
```

### Marketplace Search
**POST** `/api/scrape/marketplace/search`
```json
{
  "query": "iphone 14 pro",
  "location": "hochiminhcity",
  "max_listings": 20,
  "min_price": 5000000,
  "max_price": 15000000,
  "condition": "used"
}
```

### Marketplace Browse
**POST** `/api/scrape/marketplace`
```json
{
  "url": "https://www.facebook.com/marketplace",
  "max_listings": 20
}
```

### Listing Details
**POST** `/api/scrape/marketplace/item`
```json
{
  "listing_id": "1666159398082051",
  "workspace_id": "default"
}
```

### Session Management
- **POST** `/api/sessions/login` - Login with email/password
- **POST** `/api/sessions/create` - Create session from profile
- **GET** `/api/sessions/{session_id}` - Get session details

### Messaging
**POST** `/api/messaging/send`
```json
{
  "listing_url": "https://www.facebook.com/marketplace/item/123/",
  "message": "Is this still available?"
}
```

## Docker Deployment

```bash
docker-compose up -d
```

Service available at `http://localhost:8887` or via nginx proxy at `/facebook/`

## CLI Tools

### Group Scraper
```bash
python scrape_group.py --url "https://www.facebook.com/groups/123" --max-posts 50 --headless
```

### Marketplace Scraper
```bash
python scrape_marketplace.py --url "https://www.facebook.com/marketplace" --max-listings 20
```

## Documentation

- **SERVICE_OVERVIEW.md** - Complete technical documentation
- **MARKETPLACE_API.md** - Marketplace endpoint details
- **TEST_LOGIN.md** - Authentication setup guide

## Architecture

```
FastAPI (port 8887)
    ↓
Playwright Browser Automation
    ↓
Facebook (Groups, Marketplace, Messaging)
    ↓
Session Storage (.profiles/facebook/)
    ↓
JSON Responses
```

## Tech Stack

- **FastAPI** - REST API framework
- **Playwright** - Browser automation (Chromium)
- **Pydantic** - Request/response validation
- **Uvicorn** - ASGI server
- **Python 3.12**

## File Structure

```
facebook/
├── api/                     # FastAPI application
│   ├── main.py             # 9 REST endpoints
│   ├── scraper.py          # Async Playwright scrapers
│   ├── types.py            # Pydantic models
│   ├── login.py            # Authentication
│   ├── messaging.py        # GraphQL messaging
│   └── session_manager.py  # Session lifecycle
├── tests/                   # Test suite
├── .profiles/facebook/      # Browser profiles & auth
├── sessions/                # Session metadata
├── scrape_group.py         # CLI group scraper
├── scrape_marketplace.py   # CLI marketplace scraper
├── save_fb_auth.py         # Auth setup tool
└── start.sh                # Service startup
```

## Security

⚠️ **Important:**
- `.profiles/` contains sensitive session data - never commit to git
- Use environment variables for credentials
- Rotate sessions regularly
- Respect Facebook's Terms of Service
- Only scrape data you have permission to access

## Known Issues

- Marketplace title/price parsing can be inconsistent
- Sessions expire and require re-authentication
- No built-in rate limiting (Facebook may block aggressive scraping)
- Playwright browsers consume significant memory

## Future Improvements

- Better marketplace text extraction
- Auto-refresh expired sessions
- Retry logic for failed requests
- Browser connection pooling
- Comment scraping
- Image/video download

---

**Last Updated**: March 1, 2026  
**Version**: 1.0.0
