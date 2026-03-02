# Research: FastAPI Service for Facebook Scraper

**Date:** 2026-03-02

**Author:** AI Assistant

**Status:** In Progress

## Overview

Create a FastAPI service that exposes the Facebook scraper functionality via REST API with session management, following the patterns established in pivora-services (telegram, TikTok-Api).

## Questions to Answer

1. How should session management work for Facebook authentication?
2. What API endpoints are needed?
3. How should we handle browser sessions and lifecycle?
4. What request/response models are needed?
5. Should we support webhooks like the telegram service?

## Scope

**Included:**
- FastAPI application with OpenAPI schema
- Session-based authentication (reuse saved auth.json)
- REST endpoints for scraping operations
- Request/response type definitions
- Health check endpoint
- Browser lifecycle management

**Excluded:**
- Webhook subscriptions (can add later if needed)
- Real-time streaming
- Multi-user authentication
- Rate limiting (initial version)

## Findings

### Pattern Analysis from pivora-services

**WhatsApp/Baileys Service Pattern (Most Uniform):**
```typescript
// Structure:
- src/index.ts: Entry point, starts server
- src/app.ts: Express app factory with routes
- src/session-manager.ts: Session lifecycle management
- src/routes/: Separate route modules
- package.json scripts: dev (tsx watch), start, build
- No .sh scripts needed - npm run dev/start
- Health endpoint with uptime tracking
```

**Telegram Service Pattern:**
```python
# main.py structure:
- FastAPI app with lifespan context manager
- Client initialization in lifespan (start/close)
- Session management via store
- Webhook subscription system
- Type-safe request/response models
```

**TikTok-Api Service Pattern:**
```python
# main.py structure:
- FastAPI app with typed endpoints
- Separate types.py for request/response models
- Session creation per request (async with)
- Environment variable configuration
- Health check endpoint
```

### Proposed Architecture

#### File Structure
```
facebook_playwright/
├── api/
│   ├── __init__.py
│   ├── main.py           # FastAPI app
│   ├── types.py          # Request/response models
│   └── client.py         # Facebook scraper client wrapper
├── constants.py
├── fb_types.py
├── fb_extract.py
├── scrape_group.py       # Keep as CLI
└── utils.py
```

#### API Endpoints

**GET /health**
- Returns service health status

**POST /api/scrape/group**
- Request: `{ "group_url": str, "max_posts": int, "scrolls": int, "session_id": str }`
- Response: `{ "success": bool, "count": int, "posts": [...], "error": str? }`

**POST /api/sessions/create**
- Request: `{ "session_id": str, "auth_path": str? }`
- Response: `{ "success": bool, "session_id": str, "error": str? }`

**GET /api/sessions/{session_id}/status**
- Response: `{ "exists": bool, "valid": bool }`

### Session Management Strategy

**Option A: Shared Browser Context (Like Telegram)**
- Single browser instance in lifespan
- Multiple contexts per session_id
- Pros: Efficient, persistent
- Cons: Complex state management

**Option B: Per-Request Browser (Like TikTok)**
- Create browser for each request
- Use saved auth.json
- Pros: Simple, stateless
- Cons: Slower startup per request

**Option C: Hybrid (Recommended)**
- Browser pool with context reuse
- Session contexts cached by session_id
- Lazy initialization
- Pros: Balance of speed and simplicity
- Cons: Need cleanup logic

## Options Considered

### Option A: Minimal API (Recommended for MVP)

**Description:** Single endpoint, per-request browser, use existing auth.json

**Pros:**
- Simplest to implement
- Reuses existing scrape logic
- No complex state management
- Easy to test

**Cons:**
- Slower (browser startup per request)
- No session reuse benefits

**Endpoints:**
- GET /health
- POST /api/scrape/group

### Option B: Full Session Management

**Description:** Session store, browser pool, multiple endpoints

**Pros:**
- Better performance
- More flexible
- Supports multiple users

**Cons:**
- More complex
- Requires session cleanup
- Harder to debug

**Endpoints:**
- GET /health
- POST /api/sessions/create
- GET /api/sessions/{id}/status
- DELETE /api/sessions/{id}
- POST /api/scrape/group

### Option C: Webhook-Enabled Service

**Description:** Like telegram service with subscriptions

**Pros:**
- Event-driven architecture
- Async notifications
- Scalable

**Cons:**
- Most complex
- Requires webhook infrastructure
- Overkill for initial version

## Recommendations

**Recommend Option A: Minimal API for MVP**

Start simple, iterate based on needs:

1. Create `api/types.py` with Pydantic models
2. Create `api/main.py` with FastAPI app
3. Single endpoint: POST /api/scrape/group
4. Use existing scrape_group.py logic
5. Per-request browser with saved auth.json
6. Return JSON response matching current output

Later enhancements:
- Add session management if needed
- Add browser pooling for performance
- Add webhook support if async needed

## Next Steps

- [ ] Create `api/` directory structure
- [ ] Create `api/types.py` with request/response models
- [ ] Create `api/main.py` with FastAPI app and /health endpoint
- [ ] Refactor scrape logic into reusable function
- [ ] Add POST /api/scrape/group endpoint
- [ ] Add error handling and validation
- [ ] Create `start.sh` script for server management
- [ ] Add uvicorn with --reload for development
- [ ] Test with curl requests
- [ ] Document API in README.md

### Server Management Requirements

**start.sh script must support:**
- `./start.sh` - Start server
- `./start.sh restart` - Restart server
- `./start.sh stop` - Stop server
- Development mode with auto-reload (uvicorn --reload)

**Testing checklist:**
- Server starts successfully
- Health endpoint responds
- Scrape endpoint accepts requests
- Server can be stopped/restarted
- Auto-reload works during development

## References

- `/home/bozo/projects/business/pivora-services/telegram/backend/main.py`
- `/home/bozo/projects/business/pivora-services/TikTok-Api/api/main.py`
- FastAPI documentation
- Playwright async API
