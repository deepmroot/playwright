"""Facebook login automation using Playwright."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeout


async def login_facebook(email: str, password: str, workspace_id: str) -> dict:
    """
    Automate Facebook login and save session.
    
    Args:
        email: Facebook email/phone
        password: Facebook password
        workspace_id: Workspace ID to tie the profile to
        
    Returns:
        dict with success status and message
    """
    profile_dir = Path(f".profiles/facebook/{workspace_id}")
    profile_dir.mkdir(parents=True, exist_ok=True)
    auth_path = profile_dir / "auth.json"
    
    try:
        async with async_playwright() as p:
            # Launch browser with fresh profile - USE CHROMIUM to match scraper
            browser = await p.chromium.launch(
                headless=True,
                args=["--no-sandbox"]
            )
            context = await browser.new_context()
            page = await context.new_page()
            
            # Navigate to Facebook
            await page.goto("https://www.facebook.com", wait_until="networkidle")
            
            # Fill email
            await page.get_by_role("textbox", name="Email address or mobile number").fill(email)
            
            # Fill password
            await page.get_by_role("textbox", name="Password").fill(password)
            
            # Click login button
            await page.get_by_role("button", name="Log in").click()
            
            # Wait for navigation (either to home or 2FA page)
            try:
                await page.wait_for_url("**/", timeout=15000)
            except PlaywrightTimeout:
                pass
            
            # Wait a bit for page to load
            await page.wait_for_timeout(3000)
            
            # Check if login was successful (look for logged-in indicators)
            # Try multiple indicators
            is_logged_in = (
                await page.query_selector('[aria-label="Account"]') is not None or
                await page.query_selector('[aria-label="Your profile"]') is not None or
                await page.query_selector('[data-pagelet="LeftRail"]') is not None or
                "checkpoint" not in page.url
            )
            
            if not is_logged_in:
                await browser.close()
                return {
                    "success": False,
                    "error": "LOGIN_FAILED",
                    "message": "Login failed. Please check your credentials."
                }
            
            # Save storage state
            await context.storage_state(path=str(auth_path))
            
            await browser.close()
            
            return {
                "success": True,
                "message": "Successfully logged in and saved session",
                "profile_path": str(auth_path)
            }
            
    except Exception as e:
        return {
            "success": False,
            "error": "EXCEPTION",
            "message": f"Error during login: {str(e)}"
        }
