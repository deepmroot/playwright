#!/usr/bin/env python3
import asyncio
import json
from playwright.async_api import async_playwright

async def capture_message_send():
    graphql_requests = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(storage_state=".profiles/facebook/auth.json")
        page = await context.new_page()
        
        # Capture GraphQL requests
        async def handle_request(request):
            if "/api/graphql/" in request.url and request.method == "POST":
                try:
                    post_data = request.post_data
                    graphql_requests.append({
                        "url": request.url,
                        "headers": dict(request.headers),
                        "body": post_data
                    })
                except:
                    pass
        
        page.on("request", handle_request)
        
        # Navigate to listing
        await page.goto("https://www.facebook.com/marketplace/item/1666159398082051/", wait_until="domcontentloaded")
        await page.wait_for_timeout(3000)
        
        # Click message button with JavaScript
        await page.evaluate("""() => {
            const btn = Array.from(document.querySelectorAll('[role="button"]'))
                .find(b => b.textContent.includes('Message'));
            if (btn) btn.click();
        }""")
        await page.wait_for_timeout(2000)
        
        # Wait for dialog
        await page.wait_for_selector('[role="dialog"][aria-label*="Message"]', timeout=5000)
        dialog = page.locator('[role="dialog"][aria-label*="Message"]')
        
        # Type message
        textarea = dialog.locator('textarea')
        await textarea.fill("Test automation message")
        
        # Clear previous requests
        graphql_requests.clear()
        
        # Click send button
        send_btn = dialog.locator('[role="button"][aria-label*="Send"]')
        await send_btn.click()
        
        # Wait for request
        await page.wait_for_timeout(3000)
        
        # Save captured requests
        with open("graphql_requests.json", "w") as f:
            json.dump(graphql_requests, f, indent=2)
        
        print(f"Captured {len(graphql_requests)} GraphQL requests")
        for i, req in enumerate(graphql_requests):
            print(f"\nRequest {i+1}:")
            print(f"  URL: {req['url']}")
            print(f"  Body length: {len(req['body']) if req['body'] else 0}")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(capture_message_send())
