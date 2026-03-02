#!/usr/bin/env python3
"""Test messaging flow with actual Facebook page."""
import asyncio
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from playwright.async_api import async_playwright
from api.constants import (
    MESSAGE_BUTTON_SELECTOR,
    MESSAGE_DIALOG_SELECTOR,
    TEXTAREA_SELECTOR,
    SEND_BUTTON_ARIA_LABEL,
    DELAY_AFTER_PAGE_LOAD,
    DELAY_BEFORE_CLICK,
    DELAY_AFTER_DIALOG_OPEN,
    DELAY_BEFORE_SEND,
)
from api.utils import (
    random_delay,
    random_mouse_movement,
    random_scroll,
    type_message,
)


async def test_message_flow():
    """Test complete message sending flow."""
    print("🧪 Testing Facebook messaging flow...")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(
            storage_state=".profiles/facebook/auth.json"
        )
        page = await context.new_page()
        
        try:
            # Step 1: Navigate to listing
            print("\n1️⃣ Navigating to listing...")
            # Use a fresh listing we haven't messaged yet
            await page.goto(
                "https://www.facebook.com/marketplace/item/1633702130991082/",
                wait_until="domcontentloaded"
            )
            await random_delay(*DELAY_AFTER_PAGE_LOAD)
            print("   ✅ Page loaded")
            
            # Step 2: Random mouse movement
            print("\n2️⃣ Simulating human behavior...")
            await random_mouse_movement(page)
            await random_delay(0.5, 1.0)
            await random_scroll(page)
            print("   ✅ Mouse moved and scrolled")
            
            # Step 3: Find and click message button
            print("\n3️⃣ Finding message button...")
            message_btn = await page.evaluate(f"""() => {{
                return Array.from(document.querySelectorAll('{MESSAGE_BUTTON_SELECTOR}'))
                    .find(b => b.textContent.includes('Message'));
            }}""")
            
            if not message_btn:
                print("   ❌ Message button not found!")
                return False
            
            print("   ✅ Message button found")
            
            # Click with delay
            await random_delay(*DELAY_BEFORE_CLICK)
            
            # Try clicking with JavaScript and wait longer
            clicked = await page.evaluate("""() => {
                const btn = Array.from(document.querySelectorAll('[role="button"]'))
                    .find(b => b.textContent.includes('Message'));
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""")
            
            if not clicked:
                print("   ❌ Failed to click button")
                return False
                
            print("   ✅ Message button clicked")
            
            # Wait longer and check multiple times
            print("   ⏳ Waiting for dialog to appear...")
            dialog_appeared = False
            message_dialog = None
            for attempt in range(10):
                await asyncio.sleep(0.5)
                all_dialogs = await page.query_selector_all('[role="dialog"]')
                for dialog_check in all_dialogs:
                    label = await dialog_check.get_attribute('aria-label')
                    # Check for "Message" in any language (English or Vietnamese "Message")
                    if label and ('Message' in label or 'Tin nhắn' in label):
                        dialog_appeared = True
                        message_dialog = dialog_check
                        print(f"   ✅ Dialog appeared: {label}")
                        break
                
                if dialog_appeared:
                    break
                    
                if attempt == 0:
                    print(f"   ⏳ Attempt {attempt+1}: Waiting...")
            
            if not dialog_appeared:
                print("   ❌ Message dialog never appeared")
                # Check all dialogs
                all_dialogs = await page.query_selector_all('[role="dialog"]')
                print(f"   Found {len(all_dialogs)} total dialog(s):")
                for i, d in enumerate(all_dialogs):
                    label = await d.get_attribute('aria-label')
                    print(f"     {i+1}. {label}")
                return False
            
            # Step 4: Wait for dialog
            print("\n4️⃣ Waiting for dialog...")
            # (dialog detection moved above)
            await random_delay(*DELAY_AFTER_DIALOG_OPEN)
            print("   ✅ Dialog ready")
            
            # Step 5: Find textarea
            print("\n5️⃣ Finding textarea...")
            textarea = await message_dialog.query_selector(TEXTAREA_SELECTOR)
            
            if not textarea:
                print("   ❌ Textarea not found!")
                return False
            
            print("   ✅ Textarea found")
            
            # Step 6: Type message
            print("\n6️⃣ Typing message...")
            test_message = "TEST - Please ignore this automated test message"
            await type_message(textarea, test_message)
            print(f"   ✅ Typed: {test_message}")
            
            # Step 7: Find send button
            print("\n7️⃣ Finding send button...")
            send_btn_exists = await message_dialog.evaluate(f"""(dialog) => {{
                const btn = Array.from(dialog.querySelectorAll('[role="button"]'))
                    .find(b => b.getAttribute('aria-label')?.includes('{SEND_BUTTON_ARIA_LABEL}') || 
                               b.getAttribute('aria-label')?.includes('Gửi'));
                return btn !== null;
            }}""")
            
            if not send_btn_exists:
                print("   ❌ Send button not found!")
                return False
            
            print("   ✅ Send button found")
            
            # Step 8: Wait before sending (DON'T ACTUALLY SEND IN TEST)
            await random_delay(*DELAY_BEFORE_SEND)
            print("\n⚠️  NOT SENDING - This is a test run")
            print("   To actually send, uncomment the click line in the code")
            
            # Uncomment to actually send:
            # await message_dialog.evaluate(f"""(dialog) => {{
            #     const btn = Array.from(dialog.querySelectorAll('[role="button"]'))
            #         .find(b => b.getAttribute('aria-label')?.includes('{SEND_BUTTON_ARIA_LABEL}') ||
            #                    b.getAttribute('aria-label')?.includes('Gửi'));
            #     if (btn) btn.click();
            # }}""")
            
            print("\n✅ ALL STEPS SUCCESSFUL - Flow works!")
            await asyncio.sleep(3)
            return True
            
        except Exception as e:
            print(f"\n❌ ERROR: {e}")
            import traceback
            traceback.print_exc()
            return False
        finally:
            await browser.close()


if __name__ == "__main__":
    result = asyncio.run(test_message_flow())
    sys.exit(0 if result else 1)
