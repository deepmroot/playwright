"""Utility functions for Facebook automation."""
import asyncio
import random
from playwright.async_api import Page, ElementHandle


async def wait_for_dialog(page: Page, timeout: int = 5000) -> ElementHandle:
    """Wait for message dialog to open."""
    from .constants import MESSAGE_DIALOG_SELECTOR
    await page.wait_for_selector(MESSAGE_DIALOG_SELECTOR, timeout=timeout)
    return await page.query_selector(MESSAGE_DIALOG_SELECTOR)


async def find_message_button(page: Page) -> ElementHandle:
    """Find message button on listing page."""
    from .constants import MESSAGE_BUTTON_SELECTOR
    return await page.evaluate(f"""() => {{
        return Array.from(document.querySelectorAll('{MESSAGE_BUTTON_SELECTOR}'))
            .find(b => b.textContent.includes('Message'));
    }}""")


async def type_message(textarea: ElementHandle, message: str) -> None:
    """Type message in textarea with human-like delays."""
    from .constants import TYPING_DELAY_MIN, TYPING_DELAY_MAX
    
    # Clear any existing text first (like "Is this available?")
    await textarea.click()
    await textarea.evaluate("el => el.value = ''")
    await asyncio.sleep(0.1)
    
    # Type each character with random delay
    for char in message:
        await textarea.type(char)
        await asyncio.sleep(random.randint(TYPING_DELAY_MIN, TYPING_DELAY_MAX) / 1000)


async def click_send_button(dialog: ElementHandle) -> None:
    """Click send button in dialog."""
    from .constants import SEND_BUTTON_ARIA_LABEL
    send_btn = await dialog.evaluate(f"""(dialog) => {{
        return Array.from(dialog.querySelectorAll('[role="button"]'))
            .find(b => b.getAttribute('aria-label')?.includes('{SEND_BUTTON_ARIA_LABEL}'));
    }}""")
    if send_btn:
        await send_btn.click()


# Human behavior simulation

async def random_delay(min_sec: float, max_sec: float) -> None:
    """Sleep for random duration."""
    await asyncio.sleep(random.uniform(min_sec, max_sec))


async def random_mouse_movement(page: Page) -> None:
    """Move mouse to random position on page."""
    viewport = page.viewport_size
    if viewport:
        x = random.randint(0, viewport['width'])
        y = random.randint(0, viewport['height'])
        await page.mouse.move(x, y)


async def random_scroll(page: Page) -> None:
    """Scroll random amount."""
    from .constants import SCROLL_AMOUNT_MIN, SCROLL_AMOUNT_MAX
    scroll_amount = random.randint(SCROLL_AMOUNT_MIN, SCROLL_AMOUNT_MAX)
    await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
    await random_delay(0.5, 1.5)


async def human_like_click(page: Page, element: ElementHandle) -> None:
    """Click element with random offset and delays."""
    # Random mouse movement first
    await random_mouse_movement(page)
    await random_delay(0.2, 0.5)
    
    # Random small scroll
    if random.random() > 0.5:
        await page.evaluate(f"window.scrollBy(0, {random.randint(-50, 50)})")
    
    await random_delay(0.3, 0.8)
    
    # Click with random offset
    box = await element.bounding_box()
    if box:
        x = box['x'] + random.uniform(5, box['width'] - 5)
        y = box['y'] + random.uniform(5, box['height'] - 5)
        await page.mouse.click(x, y)
    else:
        await element.click()
