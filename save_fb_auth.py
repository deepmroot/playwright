#!/usr/bin/env python3
"""
Save Facebook authentication to auth.json file.
Opens a browser for manual login and saves the session.
"""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


async def save_facebook_auth():
    """Open browser for Facebook login and save auth."""
    storage_path = Path(".profiles/facebook/auth.json")
    storage_path.parent.mkdir(parents=True, exist_ok=True)
    
    print("🌐 Opening browser for Facebook login...")
    print("📝 Please log in to your Facebook account")
    print("⏳ Waiting for you to complete login...")
    
    async with async_playwright() as p:
        browser = await p.firefox.launch(headless=False)
        context = await browser.new_context()
        page = await context.new_page()
        
        # Navigate to Facebook
        await page.goto("https://www.facebook.com")
        
        # Wait for user to log in (check for logged-in state)
        print("\n✋ Please log in to Facebook in the browser window")
        print("   Once logged in, press Enter here to save the session...")
        input()
        
        # Save the storage state
        await context.storage_state(path=str(storage_path))
        
        await browser.close()
        
        print(f"\n✅ Authentication saved to {storage_path}")
        print("🎉 You can now use Facebook workflows!")


if __name__ == "__main__":
    asyncio.run(save_facebook_auth())
