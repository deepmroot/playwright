"""FastAPI application for Facebook scraper."""
import time
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from api.types import (
    HealthResponse,
    SendMessageRequest,
    SendMessageResponse,
    ScrapeGroupRequest,
    ScrapeGroupResponse,
    PostData,
    ScrapeMarketplaceRequest,
    ScrapeMarketplaceResponse,
    ScrapeMarketplaceItemRequest,
    SearchMarketplaceRequest,
    MarketplaceListingData,
)
from api.scraper import scrape_facebook_group, scrape_marketplace_listings, scrape_marketplace_item
from api.messaging import get_messaging_service
from api.session_manager import get_session_manager
from api.login import login_facebook
from constants import DEFAULT_STORAGE_PATH

start_time = time.time()

app = FastAPI(
    title="Facebook Scraper API",
    description="REST API for scraping Facebook group posts",
    version="1.0.0",
)


@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.utcnow().isoformat(),
        uptime=time.time() - start_time,
    )


@app.post("/api/scrape/group", response_model=ScrapeGroupResponse)
async def scrape_group(request: ScrapeGroupRequest):
    """Scrape Facebook group posts."""
    try:
        storage_path = Path(f".profiles/facebook/{request.session_id}/auth.json")
        if not storage_path.exists():
            storage_path = DEFAULT_STORAGE_PATH
        
        if not storage_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Authentication file not found for session: {request.session_id}"
            )
        
        result = await scrape_facebook_group(
            group_url=request.group_url,
            storage_path=storage_path,
            max_posts=request.max_posts,
            scrolls=request.scrolls,
            scroll_delay=request.scroll_delay,
            headless=True,
        )
        
        posts = [PostData(**post) for post in result["posts"]]
        
        return ScrapeGroupResponse(
            success=True,
            count=result["count"],
            posts=posts,
        )
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        return ScrapeGroupResponse(
            success=False,
            error=str(e),
        )


@app.post("/api/scrape/marketplace", response_model=ScrapeMarketplaceResponse)
async def scrape_marketplace(request: ScrapeMarketplaceRequest):
    """Scrape Facebook Marketplace listings."""
    try:
        storage_path = Path(f".profiles/facebook/{request.session_id}/auth.json")
        if not storage_path.exists():
            storage_path = DEFAULT_STORAGE_PATH
        
        if not storage_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Authentication file not found for session: {request.session_id}"
            )
        
        result = await scrape_marketplace_listings(
            url=request.url,
            storage_path=storage_path,
            max_listings=request.max_listings,
            headless=True,
        )
        
        listings = [MarketplaceListingData(**listing) for listing in result]
        
        return ScrapeMarketplaceResponse(
            success=True,
            count=len(listings),
            listings=listings,
        )
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        return ScrapeMarketplaceResponse(
            success=False,
            error=str(e),
        )


@app.post("/api/scrape/marketplace/item", response_model=ScrapeMarketplaceResponse)
async def scrape_marketplace_item_endpoint(request: ScrapeMarketplaceItemRequest):
    """Scrape detailed information for a specific marketplace listing."""
    try:
        storage_path = Path(f".profiles/facebook/{request.workspace_id}/auth.json")
        if not storage_path.exists():
            storage_path = DEFAULT_STORAGE_PATH
        
        if not storage_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Authentication file not found for workspace: {request.workspace_id}"
            )
        
        result = await scrape_marketplace_item(
            listing_id=request.listing_id,
            storage_path=storage_path,
            headless=True,
        )
        
        if result is None:
            return ScrapeMarketplaceResponse(
                success=False,
                error="Failed to scrape listing details",
            )
        
        listing = MarketplaceListingData(**result)
        
        return ScrapeMarketplaceResponse(
            success=True,
            count=1,
            listings=[listing],
        )
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        return ScrapeMarketplaceResponse(
            success=False,
            error=str(e),
        )



@app.post("/api/scrape/marketplace/search", response_model=ScrapeMarketplaceResponse)
async def search_marketplace(request: SearchMarketplaceRequest):
    """Search Facebook Marketplace by query and location."""
    try:
        storage_path = Path(f".profiles/facebook/{request.workspace_id}/auth.json")
        if not storage_path.exists():
            storage_path = DEFAULT_STORAGE_PATH
        
        if not storage_path.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Authentication file not found for workspace: {request.workspace_id}"
            )
        
        # Build search URL
        from urllib.parse import quote
        query_encoded = quote(request.query)
        url = f"https://www.facebook.com/marketplace/{request.location}/search?query={query_encoded}"
        
        # Add filters
        if request.min_price is not None:
            url += f"&minPrice={request.min_price}"
        if request.max_price is not None:
            url += f"&maxPrice={request.max_price}"
        if request.days_since_listed is not None:
            url += f"&daysSinceListed={request.days_since_listed}"
        if request.condition:
            url += f"&itemCondition={request.condition}"
        if request.sort_by:
            url += f"&sortBy={request.sort_by}"
        
        result = await scrape_marketplace_listings(
            url=url,
            storage_path=storage_path,
            max_listings=request.max_listings,
            headless=True,
        )
        
        listings = [MarketplaceListingData(**listing) for listing in result]
        
        return ScrapeMarketplaceResponse(
            success=True,
            count=len(listings),
            listings=listings,
        )
    
    except FileNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        return ScrapeMarketplaceResponse(
            success=False,
            error=str(e),
        )



class LoginRequest(BaseModel):
    workspace_id: str
    email: str
    password: str


@app.post("/api/sessions/login")
async def login_session(request: LoginRequest):
    """Login to Facebook and create session."""
    try:
        result = await login_facebook(request.email, request.password, request.workspace_id)
        
        if result["success"]:
            # Create session in session manager
            session_manager = get_session_manager()
            session_id = session_manager.create_session(
                request.workspace_id,
                result["profile_path"]
            )
            
            return {
                "success": True,
                "sessionId": session_id,
                "workspaceId": request.workspace_id,
                "message": result["message"]
            }
        else:
            raise HTTPException(status_code=400, detail=result.get("message", "Login failed"))
            
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/sessions/create")
async def create_session(workspace_id: str, profile_path: str = ".profiles/facebook/auth.json"):
    """Create a new Facebook session (deprecated - use /login instead)."""
    try:
        session_manager = get_session_manager()
        session_id = session_manager.create_session(workspace_id, profile_path)
        return {
            "success": True,
            "sessionId": session_id,
            "workspaceId": workspace_id
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.get("/api/sessions/{session_id}")
async def get_session(session_id: str):
    """Get session details."""
    session_manager = get_session_manager()
    session = session_manager.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return {
        "id": session.id,
        "workspaceId": session.workspace_id,
        "status": session.status,
        "createdAt": session.created_at,
        "lastPollAt": session.last_poll_at
    }


@app.post("/api/messaging/send", response_model=SendMessageResponse)
async def send_message(session_id: str, request: SendMessageRequest):
    """Send message to marketplace listing seller."""
    try:
        service = await get_messaging_service(session_id)
        result = await service.send_message(request)
        return result
    except Exception as e:
        return SendMessageResponse(
            success=False,
            error=str(e)
        )
