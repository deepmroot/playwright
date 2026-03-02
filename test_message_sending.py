#!/usr/bin/env python3
"""Test script to send a message and capture network traffic."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright

async def test_message_sending():
    """Test sending a message to a marketplace seller."""
    
    storage_path = Path(".profiles/facebook/auth.json")
    listing_url = "https://www.facebook.com/marketplace/item/1666159398082051/"
    
    # Store network requests
    requests = []
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        # Capture network requests
        def handle_request(request):
            if 'graphql' in request.url or 'message' in request.url.lower():
                requests.append({
                    'url': request.url,
                    'method': request.method,
                    'headers': dict(request.headers),
                    'post_data': request.post_data
                })
                print(f"[{request.method}] {request.url}")
        
        page.on('request', handle_request)
        
        # Navigate to listing
        print(f"Navigating to {listing_url}")
        await page.goto(listing_url)
        await page.wait_for_timeout(3000)
        
        # Find and click message button
        print("Looking for message button...")
        message_buttons = await page.query_selector_all('[role="button"]')
        
        for button in message_buttons:
            text = await button.text_content()
            if text and 'Message' in text:
                print(f"Found button: {text}")
                print("Clicking message button...")
                await button.click()
                await page.wait_for_timeout(5000)
                break
        
        # Check if message dialog opened
        print("Checking for message input...")
        
        # Try to find message input field
        input_field = await page.query_selector('[contenteditable="true"]')
        if input_field:
            print("Found message input field!")
            
            # Type a test message
            test_message = "Hi, is this still available?"
            print(f"Typing message: {test_message}")
            await input_field.fill(test_message)
            await page.wait_for_timeout(2000)
            
            # Look for send button
            send_button = await page.query_selector('[aria-label*="Send"]')
            if send_button:
                print("Found send button - clicking...")
                await send_button.click()
                await page.wait_for_timeout(3000)
            else:
                print("Send button not found, trying Enter key...")
                await page.keyboard.press('Enter')
                await page.wait_for_timeout(3000)
        else:
            print("Message input field not found")
            print("Current URL:", page.url)
        
        # Wait to see results
        await page.wait_for_timeout(5000)
        
        # Save captured requests
        print(f"\nCaptured {len(requests)} relevant requests")
        for req in requests:
            print(f"\n{req['method']} {req['url']}")
            if req['post_data']:
                print(f"POST data: {req['post_data'][:200]}...")
        
        await browser.close()

if __name__ == "__main__":
    asyncio.run(test_message_sending())
