"""FastAPI application for Facebook scraper."""
import io
import json
import time
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from api.login import login_facebook, validate_saved_session
from api.messaging import get_messaging_service
from api.scraper import (
    MarketplaceLocationError,
    build_marketplace_search_url,
    canonicalize_marketplace_location_slug,
    scrape_facebook_group,
    scrape_marketplace_item,
    scrape_marketplace_listings,
)
from api.session_manager import get_session_manager
from api.types import (
    GroupExtractionSummary,
    HealthResponse,
    MarketplaceListingData,
    MarketplaceLocationErrorDetails,
    PostData,
    ScrapeGroupRequest,
    ScrapeGroupResponse,
    ScrapeMarketplaceItemRequest,
    ScrapeMarketplaceRequest,
    ScrapeMarketplaceResponse,
    SearchMarketplaceRequest,
    SendMessageRequest,
    SendMessageResponse,
)
from constants import DEFAULT_STORAGE_PATH

start_time = time.time()
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(
    title="Facebook Scraper API",
    description="REST API for scraping Facebook group posts",
    version="1.0.0",
)

app.mount("/ui", StaticFiles(directory=FRONTEND_DIR, html=True), name="ui")


@app.get("/", include_in_schema=False)
async def root():
    """Redirect to the browser UI."""
    return RedirectResponse(url="/ui/")


def get_workspace_storage_path(workspace_id: str) -> Path:
    """Resolve the auth storage path for a workspace."""
    storage_path = Path(f".profiles/facebook/{workspace_id}/auth.json")
    if storage_path.exists():
        return storage_path
    if DEFAULT_STORAGE_PATH.exists():
        return DEFAULT_STORAGE_PATH
    raise HTTPException(
        status_code=404,
        detail=f"Authentication file not found for workspace: {workspace_id}",
    )


def capture_stdout_logs(lines_buffer: io.StringIO) -> list[str]:
    """Return cleaned stdout log lines captured during scraper execution."""
    return [line.strip() for line in lines_buffer.getvalue().splitlines() if line.strip()]


def build_marketplace_location_error_response(err: MarketplaceLocationError, stdout_buffer: io.StringIO | None = None) -> ScrapeMarketplaceResponse:
    """Create a structured Marketplace location failure response."""
    return ScrapeMarketplaceResponse(
        success=False,
        error=err.user_message,
        location_error=MarketplaceLocationErrorDetails(**err.details.__dict__),
        logs=capture_stdout_logs(stdout_buffer) if stdout_buffer else [],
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
        storage_path = get_workspace_storage_path(request.workspace_id)
        stdout_buffer = io.StringIO()
        with redirect_stdout(stdout_buffer):
            result = await scrape_facebook_group(
                group_url=request.group_url,
                storage_path=storage_path,
                max_posts=request.max_posts,
                scrolls=request.scrolls,
                scroll_delay=request.scroll_delay,
                headless=True,
            )

        posts = [PostData(**post) for post in result["posts"]]
        extraction_summary = GroupExtractionSummary(
            posts_with_author=sum(1 for post in posts if post.author and post.author != '(missing)'),
            posts_with_timestamp=sum(1 for post in posts if post.timestamp and post.timestamp != '(missing)'),
            posts_with_phone_numbers=sum(1 for post in posts if post.phone_numbers),
            posts_with_normalized_phone_numbers=sum(1 for post in posts if post.phone_numbers_normalized),
            posts_with_whatsapp_links=sum(1 for post in posts if post.whatsapp_links),
            posts_with_email_addresses=sum(1 for post in posts if post.email_addresses),
            posts_with_websites=sum(1 for post in posts if post.websites),
            posts_with_derived_post_id=sum(1 for post in posts if post.post_id.startswith('derived_')),
            posts_with_warnings=sum(1 for post in posts if post.warnings),
        )
        return ScrapeGroupResponse(
            success=True,
            count=result["count"],
            posts=posts,
            logs=capture_stdout_logs(stdout_buffer),
            extraction_summary=extraction_summary,
        )

    except FileNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except HTTPException:
        raise
    except Exception as err:  # noqa: BLE001
        return ScrapeGroupResponse(
            success=False,
            error=str(err),
            logs=capture_stdout_logs(stdout_buffer) if 'stdout_buffer' in locals() else [],
        )


@app.post("/api/scrape/marketplace", response_model=ScrapeMarketplaceResponse)
async def scrape_marketplace(request: ScrapeMarketplaceRequest):
    """Scrape Facebook Marketplace listings."""
    try:
        storage_path = get_workspace_storage_path(request.workspace_id)
        stdout_buffer = io.StringIO()
        with redirect_stdout(stdout_buffer):
            result = await scrape_marketplace_listings(
                url=request.url,
                storage_path=storage_path,
                max_listings=request.max_listings,
                headless=True,
                requested_location=request.requested_location,
            )

        listings = [MarketplaceListingData(**listing) for listing in result]
        return ScrapeMarketplaceResponse(
            success=True,
            count=len(listings),
            listings=listings,
            logs=capture_stdout_logs(stdout_buffer),
        )

    except FileNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except HTTPException:
        raise
    except MarketplaceLocationError as err:
        return build_marketplace_location_error_response(err, stdout_buffer if 'stdout_buffer' in locals() else None)
    except Exception as err:  # noqa: BLE001
        return ScrapeMarketplaceResponse(
            success=False,
            error=str(err),
            logs=capture_stdout_logs(stdout_buffer) if 'stdout_buffer' in locals() else [],
        )


@app.post("/api/scrape/marketplace/item", response_model=ScrapeMarketplaceResponse)
async def scrape_marketplace_item_endpoint(request: ScrapeMarketplaceItemRequest):
    """Scrape detailed information for a specific marketplace listing."""
    try:
        storage_path = get_workspace_storage_path(request.workspace_id)
        stdout_buffer = io.StringIO()
        with redirect_stdout(stdout_buffer):
            result = await scrape_marketplace_item(
                listing_id=request.listing_id,
                storage_path=storage_path,
                headless=True,
            )

        if result is None:
            return ScrapeMarketplaceResponse(
                success=False,
                error="Failed to scrape listing details",
                logs=capture_stdout_logs(stdout_buffer),
            )

        listing = MarketplaceListingData(**result)
        return ScrapeMarketplaceResponse(
            success=True,
            count=1,
            listings=[listing],
            logs=capture_stdout_logs(stdout_buffer),
        )

    except FileNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except HTTPException:
        raise
    except Exception as err:  # noqa: BLE001
        return ScrapeMarketplaceResponse(
            success=False,
            error=str(err),
            logs=capture_stdout_logs(stdout_buffer) if 'stdout_buffer' in locals() else [],
        )


@app.post("/api/scrape/marketplace/search", response_model=ScrapeMarketplaceResponse)
async def search_marketplace(request: SearchMarketplaceRequest):
    """Search Facebook Marketplace by query and location."""
    try:
        storage_path = get_workspace_storage_path(request.workspace_id)
        stdout_buffer = io.StringIO()

        location_slug = canonicalize_marketplace_location_slug(request.location)
        url = build_marketplace_search_url(
            query=request.query,
            location_slug=location_slug,
            min_price=request.min_price,
            max_price=request.max_price,
            days_since_listed=request.days_since_listed,
            condition=request.condition,
            sort_by=request.sort_by,
        )

        with redirect_stdout(stdout_buffer):
            result = await scrape_marketplace_listings(
                url=url,
                storage_path=storage_path,
                max_listings=request.max_listings,
                headless=True,
                requested_location=request.location,
            )

        listings = [MarketplaceListingData(**listing) for listing in result]
        return ScrapeMarketplaceResponse(
            success=True,
            count=len(listings),
            listings=listings,
            logs=capture_stdout_logs(stdout_buffer),
        )

    except FileNotFoundError as err:
        raise HTTPException(status_code=404, detail=str(err)) from err
    except HTTPException:
        raise
    except MarketplaceLocationError as err:
        return build_marketplace_location_error_response(err, stdout_buffer if 'stdout_buffer' in locals() else None)
    except Exception as err:  # noqa: BLE001
        return ScrapeMarketplaceResponse(
            success=False,
            error=str(err),
            logs=capture_stdout_logs(stdout_buffer) if 'stdout_buffer' in locals() else [],
        )


class LoginRequest(BaseModel):
    workspace_id: str
    email: str
    password: str


class ManualSessionImportRequest(BaseModel):
    workspace_id: str
    storage_state: dict


@app.post("/api/sessions/login")
async def login_session(request: LoginRequest):
    """Login to Facebook and create session."""
    try:
        result = await login_facebook(request.email, request.password, request.workspace_id)

        if result["success"]:
            session_manager = get_session_manager()
            session_id = session_manager.create_or_replace_session(
                request.workspace_id,
                result["profile_path"],
            )

            return {
                "success": True,
                "sessionId": session_id,
                "workspaceId": request.workspace_id,
                "message": result["message"],
            }

        raise HTTPException(status_code=400, detail=result.get("message", "Login failed"))

    except HTTPException:
        raise
    except Exception as err:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(err)) from err


@app.post("/api/sessions/import")
async def import_manual_session(request: ManualSessionImportRequest):
    """Import a manually captured Playwright storage state for a workspace."""
    profile_dir = Path(f".profiles/facebook/{request.workspace_id}")
    profile_dir.mkdir(parents=True, exist_ok=True)
    auth_path = profile_dir / "auth.json"

    try:
        auth_path.write_text(json.dumps(request.storage_state, indent=2), encoding="utf-8")
        is_valid, reason = await validate_saved_session(auth_path)
        if not is_valid:
            auth_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=f"Imported storage state is not a reusable authenticated Facebook session: {reason}")

        session_manager = get_session_manager()
        session_id = session_manager.create_or_replace_session(request.workspace_id, str(auth_path))
        return {
            "success": True,
            "sessionId": session_id,
            "workspaceId": request.workspace_id,
            "message": "Successfully imported authenticated Facebook session",
            "profilePath": str(auth_path),
        }
    except HTTPException:
        raise
    except Exception as err:  # noqa: BLE001
        auth_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=str(err)) from err


@app.post("/api/sessions/create")
async def create_session(workspace_id: str, profile_path: str = ".profiles/facebook/auth.json"):
    """Create a new Facebook session (deprecated - use /login instead)."""
    try:
        session_manager = get_session_manager()
        session_id = session_manager.create_or_replace_session(workspace_id, profile_path)
        return {
            "success": True,
            "sessionId": session_id,
            "workspaceId": workspace_id,
        }
    except Exception as err:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(err)) from err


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
        "lastPollAt": session.last_poll_at,
    }


@app.post("/api/messaging/send", response_model=SendMessageResponse)
async def send_message(request: SendMessageRequest):
    """Send message to marketplace listing seller."""
    try:
        service = await get_messaging_service(request.workspace_id)
        result = await service.send_message(request)
        return result
    except Exception as err:  # noqa: BLE001
        return SendMessageResponse(
            success=False,
            error=str(err),
        )
