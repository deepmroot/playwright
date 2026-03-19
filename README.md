# Facebook Automation API

**Complete Facebook automation service** built with FastAPI and Playwright for scraping groups, marketplace listings, and sending messages. Production-ready REST API with multi-workspace session management.

## What This Does

This service provides a REST API to automate Facebook interactions without using the official API:

- **Scrape Facebook Groups** - Extract posts with author info, timestamps, content, and phone numbers
- **Search Marketplace** - Find listings by query, location, price range, and condition
- **Browse Marketplace** - Scrape any marketplace URL for listings
- **Get Listing Details** - Extract full information for specific marketplace items
- **Send Messages** - Message marketplace sellers via GraphQL
- **Manage Sessions** - Multi-workspace authentication with persistent browser sessions

All operations use Playwright browser automation with saved authentication sessions, so you don't need Facebook API keys or app approval.

## Features

- 🔐 **Multi-Workspace Sessions**: Separate authentication profiles per workspace
- 📝 **Smart Group Scraping**: Auto-expands "See More" buttons, extracts phone numbers
- 🛒 **Advanced Marketplace Search**: Filter by price, condition, location, date listed
- 📦 **Detailed Listing Data**: Images, seller info, condition, posted date
- 💬 **GraphQL Messaging**: Direct message sending to sellers
- 🌐 **REST API**: FastAPI with automatic OpenAPI docs
- 🐳 **Docker Ready**: Full containerization with nginx reverse proxy
- ⚡ **Async Operations**: Non-blocking Playwright automation
- 📊 **Structured Output**: Clean JSON responses with Pydantic validation

## Installation & Setup

### Prerequisites
- Python 3.12+
- Git
- 2GB+ RAM (for Playwright browsers)
- Facebook account with access to target groups/marketplace

## Quick Start

If you just want to get the repo running as fast as possible:

```bash
# Clone repository
git clone https://github.com/deepmroot/playwright.git
cd playwright

# Create virtual environment
python -m venv .venv

# Activate virtual environment
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows

# Install dependencies
pip install -r requirements.txt
playwright install chromium

# Create Facebook auth session
python save_fb_auth.py

# Start the API
python -m uvicorn api.main:app --host 0.0.0.0 --port 8887 --reload
```

Then open:
- Browser UI: `http://localhost:8887/ui/`
- Root redirect: `http://localhost:8887/`
- Swagger docs: `http://localhost:8887/docs`
- Health check: `http://localhost:8887/health`

### Step 1: Clone and Install

```bash
# Clone repository
git clone https://github.com/deepmroot/playwright.git
cd playwright

# Create virtual environment
python -m venv .venv

# Activate virtual environment
source .venv/bin/activate  # Linux/Mac
# or
.venv\Scripts\activate     # Windows

# Install Python dependencies
pip install -r requirements.txt

# Install Playwright browsers (downloads Chromium)
playwright install chromium
```

**Dependencies installed:**
- `fastapi` - Web framework
- `uvicorn` - ASGI server
- `playwright` - Browser automation
- `pydantic` - Data validation

### Step 2: Create Authentication Session

You need to authenticate with Facebook once to create a reusable session:

```bash
python save_fb_auth.py
```

**What happens:**
1. Opens Chromium browser to Facebook login page
2. You manually log in with your credentials
3. Script saves cookies and session to `.profiles/facebook/auth.json`
4. Browser closes automatically after successful login

**Important:** 
- Keep `.profiles/facebook/` directory safe - it contains your session
- Add `.profiles/` to `.gitignore` (already configured)
- Session lasts ~30 days before requiring re-authentication

### Step 3: Start the API Server

```bash
# Using the startup script (recommended)
./start.sh

# Or manually with uvicorn
python -m uvicorn api.main:app --host 0.0.0.0 --port 8887 --reload

# Or with Docker
docker-compose up -d
```

**Server will start on:**
- Local: `http://localhost:8887`
- API Docs: `http://localhost:8887/docs` (Swagger UI)
- Health: `http://localhost:8887/health`

### Step 4: Verify Installation

```bash
# Test health endpoint
curl http://localhost:8887/health

# Expected response:
# {
#   "status": "healthy",
#   "service": "facebook-scraper-api",
#   "timestamp": "2026-03-02T14:27:00.000000",
#   "uptime": 5.2
# }
```

## Easiest Way to Use This Repo

Once the server is running, open the built-in browser UI:

```text
http://localhost:8887/ui/
```

From there, a user can:
- create a workspace login
- import a Playwright storage state
- scrape a Facebook group
- search Marketplace
- scrape a Marketplace URL
- fetch listing details
- check session status

If you prefer raw API calls instead of the UI, use the endpoints documented below or open Swagger at `http://localhost:8887/docs`.

## Usage Guide

### 1. Group Scraping

Extract posts from Facebook groups with automatic phone number detection.

**Endpoint:** `POST /api/scrape/group`

**Request:**
```bash
curl -X POST http://localhost:8887/api/scrape/group \
  -H "Content-Type: application/json" \
  -d '{
    "group_url": "https://www.facebook.com/groups/123456789",
    "max_posts": 50,
    "scrolls": 5,
    "scroll_delay": 2.0,
    "session_id": "default"
  }'
```

**Parameters:**
- `group_url` (required): Full Facebook group URL
- `max_posts` (optional, default: 0 = unlimited): Maximum posts to extract
- `scrolls` (optional, default: 5): Number of scroll actions to load more posts
- `scroll_delay` (optional, default: 2.0): Seconds to wait between scrolls
- `session_id` (optional, default: "default"): Which auth session to use

**Response:**
```json
{
  "success": true,
  "count": 50,
  "posts": [
    {
      "author": "John Doe",
      "author_url": "https://www.facebook.com/profile.php?id=100012345678",
      "timestamp": "2 hours ago",
      "post_id": "pfbid0abc123xyz",
      "post_url": "https://www.facebook.com/groups/123456789/permalink/987654321/",
      "text": "Selling iPhone 14 Pro. Contact: 0912345678",
      "raw_text": "John Doe\n2 hours ago\nSelling iPhone 14 Pro. Contact: 0912345678",
      "clean_text": "Selling iPhone 14 Pro. Contact: 0912345678",
      "phone_numbers": ["0912345678"]
    }
  ],
  "error": null
}
```

**Phone Number Detection:**
Automatically extracts:
- 10-digit numbers: `0912345678`, `9876543210`
- International format: `+84912345678`, `+1-555-123-4567`
- Formatted numbers: `(555) 123-4567`, `555.123.4567`
- Contact labels: "Contact: 123456", "Phone: 123456"

**Features:**
- Auto-clicks "See More" buttons to reveal hidden content
- Deduplicates posts by URL and content
- Extracts from both visible and expanded text
- Handles infinite scroll loading

**CLI Alternative:**
```bash
python scrape_group.py \
  --url "https://www.facebook.com/groups/123456789" \
  --max-posts 50 \
  --scrolls 5 \
  --scroll-delay 2 \
  --headless
```

### 2. Marketplace Search

Search Facebook Marketplace with filters.

**Endpoint:** `POST /api/scrape/marketplace/search`

**Request:**
```bash
curl -X POST http://localhost:8887/api/scrape/marketplace/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "iphone 14 pro",
    "location": "hochiminhcity",
    "max_listings": 20,
    "workspace_id": "default",
    "min_price": 5000000,
    "max_price": 15000000,
    "condition": "used",
    "days_since_listed": 7,
    "sort_by": "price_ascend"
  }'
```

**Parameters:**
- `query` (required): Search keywords (e.g., "iphone 14 pro", "laptop gaming")
- `location` (optional, default: "hochiminhcity"): Location slug
  - Common: `hochiminhcity`, `hanoi`, `danang`, `newyork`, `losangeles`
- `max_listings` (optional, default: 20): Maximum results to return
- `workspace_id` (optional, default: "default"): Auth workspace
- `min_price` (optional): Minimum price filter (in local currency)
- `max_price` (optional): Maximum price filter
- `condition` (optional): `"new"` or `"used"`
- `days_since_listed` (optional): `1`, `7`, `30` (days)
- `sort_by` (optional): 
  - `"creation_time_descend"` (newest first)
  - `"price_ascend"` (cheapest first)
  - `"price_descend"` (most expensive first)

**Response:**
```json
{
  "success": true,
  "count": 15,
  "listings": [
    {
      "listing_id": "1595572998251875",
      "title": "iPhone 14 Pro 256GB",
      "price": "₫8,600,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1595572998251875/",
      "image_url": "https://scontent.fsgn2-1.fna.fbcdn.net/...",
      "images": ["https://..."],
      "seller_name": "",
      "seller_profile_url": "",
      "description": "",
      "condition": "",
      "posted_date": "",
      "category": ""
    }
  ],
  "error": null
}
```

**Location Slugs:**
Find location slug from marketplace URL:
- `https://www.facebook.com/marketplace/hochiminhcity/` → `hochiminhcity`
- `https://www.facebook.com/marketplace/newyork/` → `newyork`

### 3. Marketplace Browse

Scrape listings from any marketplace URL.

**Endpoint:** `POST /api/scrape/marketplace`

**Request:**
```bash
curl -X POST http://localhost:8887/api/scrape/marketplace \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.facebook.com/marketplace/hochiminhcity/vehicles",
    "max_listings": 30,
    "session_id": "default"
  }'
```

**Parameters:**
- `url` (required): Any marketplace URL
  - Homepage: `https://www.facebook.com/marketplace`
  - Category: `https://www.facebook.com/marketplace/category/vehicles`
  - Location: `https://www.facebook.com/marketplace/hochiminhcity/`
  - Search: `https://www.facebook.com/marketplace/hochiminhcity/search?query=laptop`
- `max_listings` (optional, default: 20): Maximum listings to scrape
- `session_id` (optional, default: "default"): Auth session

**Use Cases:**
- Browse specific categories (vehicles, electronics, property)
- Scrape location-specific listings
- Extract from custom filtered URLs

### 4. Get Listing Details

Get full details for a specific marketplace item.

**Endpoint:** `POST /api/scrape/marketplace/item`

**Request:**
```bash
curl -X POST http://localhost:8887/api/scrape/marketplace/item \
  -H "Content-Type: application/json" \
  -d '{
    "listing_id": "1666159398082051",
    "workspace_id": "default"
  }'
```

**Parameters:**
- `listing_id` (required): Extract from listing URL
  - URL: `https://www.facebook.com/marketplace/item/1666159398082051/`
  - ID: `1666159398082051`
- `workspace_id` (optional, default: "default"): Auth workspace

**Response:**
```json
{
  "success": true,
  "count": 1,
  "listings": [
    {
      "listing_id": "1666159398082051",
      "title": "Samsung Galaxy Note 9",
      "price": "₫800,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
      "image_url": "https://scontent.fsgn2-1.fna.fbcdn.net/...",
      "images": [
        "https://scontent.fsgn2-1.fna.fbcdn.net/v/t45.5328-4/...",
        "https://scontent.fsgn2-1.fna.fbcdn.net/v/t45.5328-4/..."
      ],
      "seller_name": "Seller Name",
      "seller_profile_url": "https://www.facebook.com/marketplace/profile/100021214445466/",
      "description": "Used phone in good condition. Battery health 85%.",
      "condition": "Used – like new",
      "posted_date": "Listed 3 days ago in Quận 3, Hồ Chí Minh",
      "category": "Electronics"
    }
  ],
  "error": null
}
```

**Extracted Data:**
- All images (not just thumbnail)
- Seller profile link
- Full description
- Item condition
- Posted date and location
- Category

### 5. Send Messages

Send messages to marketplace sellers via GraphQL.

**Endpoint:** `POST /api/messaging/send?session_id={session_id}`

**Request:**
```bash
curl -X POST "http://localhost:8887/api/messaging/send?session_id=default" \
  -H "Content-Type: application/json" \
  -d '{
    "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
    "message": "Hi, is this still available? Can you do ₫750,000?"
  }'
```

**Parameters:**
- `session_id` (query param, required): Auth session to use
- `listing_url` (required): Full marketplace item URL
- `message` (required): Message text to send

**Response:**
```json
{
  "success": true,
  "message_id": "mid.abc123xyz",
  "error": null
}
```

**Notes:**
- Uses Facebook's GraphQL API (not browser automation)
- Requires valid authenticated session
- Message appears in seller's Messenger
- Rate limits apply (avoid spam)

### 6. Session Management

Manage multiple Facebook authentication sessions.

#### Login with Credentials

**Endpoint:** `POST /api/sessions/login`

**Request:**
```bash
curl -X POST http://localhost:8887/api/sessions/login \
  -H "Content-Type: application/json" \
  -d '{
    "workspace_id": "my-workspace",
    "email": "your-email@example.com",
    "password": "your-password"
  }'
```

**Response:**
```json
{
  "success": true,
  "sessionId": "uuid-session-id",
  "workspaceId": "my-workspace",
  "message": "Login successful"
}
```

**Security Warning:** 
- Credentials are not stored
- Session saved to `.profiles/facebook/my-workspace/`
- Use environment variables for credentials in production

#### Create Session from Profile

**Endpoint:** `POST /api/sessions/create`

**Request:**
```bash
curl -X POST http://localhost:8887/api/sessions/create \
  -H "Content-Type: application/json" \
  -d '{
    "workspace_id": "my-workspace",
    "profile_path": ".profiles/facebook/my-workspace/auth.json"
  }'
```

#### Get Session Details

**Endpoint:** `GET /api/sessions/{session_id}`

**Request:**
```bash
curl http://localhost:8887/api/sessions/abc-123-session-id
```

**Response:**
```json
{
  "id": "abc-123-session-id",
  "workspaceId": "my-workspace",
  "status": "active",
  "createdAt": "2026-03-02T05:40:00Z",
  "lastPollAt": "2026-03-02T06:00:00Z"
}
```

## CLI Tools

### Group Scraper CLI

```bash
python scrape_group.py [OPTIONS]
```

**Options:**
- `--url TEXT`: Group URL (required)
- `--max-posts INTEGER`: Maximum posts to extract (default: 0 = all)
- `--scrolls INTEGER`: Number of scroll actions (default: 5)
- `--scroll-delay FLOAT`: Delay between scrolls in seconds (default: 2.0)
- `--headless`: Run browser in headless mode (no window)

**Example:**
```bash
python scrape_group.py \
  --url "https://www.facebook.com/groups/123456789" \
  --max-posts 100 \
  --scrolls 10 \
  --scroll-delay 1.5 \
  --headless
```

**Output:** Saves to `group_posts.json`

### Marketplace Scraper CLI

```bash
python scrape_marketplace.py [OPTIONS]
```

**Options:**
- `--url TEXT`: Marketplace URL (required)
- `--max-listings INTEGER`: Maximum listings (default: 20)
- `--headless`: Run browser in headless mode

**Example:**
```bash
python scrape_marketplace.py \
  --url "https://www.facebook.com/marketplace/hochiminhcity/search?query=laptop" \
  --max-listings 50 \
  --headless
```

**Output:** Saves to `marketplace_listings.json`

## Docker Deployment

### Using Docker Compose (Recommended)

```bash
# Build and start container
docker-compose up -d

# View logs
docker-compose logs -f

# Stop container
docker-compose down
```

**Configuration (`docker-compose.yml`):**
```yaml
version: '3.8'
services:
  facebook-api:
    build: .
    ports:
      - "8887:8887"
    volumes:
      - ./.profiles:/app/.profiles
      - ./sessions:/app/sessions
    environment:
      - PORT=8887
```

### Manual Docker Build

```bash
# Build image
docker build -t facebook-api .

# Run container
docker run -d \
  -p 8887:8887 \
  -v $(pwd)/.profiles:/app/.profiles \
  -v $(pwd)/sessions:/app/sessions \
  --name facebook-api \
  facebook-api
```

## Troubleshooting

### Session Expired
```bash
# Re-authenticate
python save_fb_auth.py
```

### No Results Found
- Increase `scrolls` and `scroll_delay` parameters
- Verify you have access to the group/marketplace
- Check if Facebook changed DOM structure

### Browser Issues
```bash
# Reinstall Playwright browsers
playwright install chromium
```

### Port Already in Use
```bash
# Use different port
python -m uvicorn api.main:app --port 8888
```

## Production Deployment

### Systemd Service

Create `/etc/systemd/system/facebook-api.service`:
```ini
[Unit]
Description=Facebook Automation API
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/facebook-api
ExecStart=/opt/facebook-api/.venv/bin/uvicorn api.main:app --host 0.0.0.0 --port 8887
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable facebook-api
sudo systemctl start facebook-api
```

### Nginx Reverse Proxy

```nginx
upstream facebook_api {
    server localhost:8887;
}

server {
    listen 80;
    location /facebook/ {
        proxy_pass http://facebook_api/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

## API Documentation

**Interactive Docs:**
- Swagger UI: `http://localhost:8887/docs`
- ReDoc: `http://localhost:8887/redoc`
- OpenAPI JSON: `http://localhost:8887/openapi.json`

**Response Codes:**
- `200` - Success
- `400` - Bad Request (invalid parameters)
- `404` - Not Found (session/resource missing)
- `500` - Server Error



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
