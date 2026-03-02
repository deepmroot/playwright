"""Messaging functionality for Facebook Marketplace."""
import asyncio
from typing import Optional
from playwright.async_api import async_playwright, Browser, BrowserContext, Page
from .types import SendMessageRequest, SendMessageResponse
from .session_manager import get_session_manager
from .constants import (
    DELAY_AFTER_PAGE_LOAD,
    DELAY_BEFORE_CLICK,
    DELAY_AFTER_DIALOG_OPEN,
    DELAY_BEFORE_SEND,
)
from .utils import (
    random_delay,
    random_mouse_movement,
    random_scroll,
    type_message,
)


class MessagingService:
    """Service for sending messages on Facebook Marketplace."""
    
    def __init__(self, session_id: str):
        self.session_id = session_id
        self.session_manager = get_session_manager()
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None
    
    async def initialize(self):
        """Initialize browser context from session."""
        from pathlib import Path
        
        # Handle default session - use direct path to auth.json
        if self.session_id == "default":
            storage_state_path = ".profiles/facebook/auth.json"
            if not Path(storage_state_path).exists():
                raise ValueError(f"Default session auth file not found at {storage_state_path}")
        else:
            session = self.session_manager.get_session(self.session_id)
            if not session:
                raise ValueError(f"Session {self.session_id} not found")
            storage_state_path = session.profile_path
        
        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(headless=False)
        self.context = await self.browser.new_context(
            storage_state=storage_state_path
        )
        
        # Update session status if not default
        if self.session_id != "default":
            self.session_manager.update_session_status(self.session_id, 'active')
    
    async def close(self):
        """Close browser context."""
        if self.context:
            await self.context.close()
        if self.browser:
            await self.browser.close()
    
    async def send_message(self, request: SendMessageRequest) -> SendMessageResponse:
        """Send message to marketplace listing seller."""
        page: Page | None = None
        
        try:
            if not self.context:
                await self.initialize()
            
            page = await self.context.new_page()
            
            # Step 1: Navigate to listing
            await page.goto(request.listing_url, wait_until="domcontentloaded")
            await random_delay(*DELAY_AFTER_PAGE_LOAD)
            
            # Step 2: Human-like behavior
            await random_mouse_movement(page)
            await random_delay(0.5, 1.0)
            await random_scroll(page)
            
            # Step 3: Find and click message button
            await random_delay(*DELAY_BEFORE_CLICK)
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
                return SendMessageResponse(
                    success=False,
                    error="Message button not found"
                )
            
            # Step 4: Wait for dialog
            message_dialog = None
            for _ in range(10):
                await asyncio.sleep(0.5)
                all_dialogs = await page.query_selector_all('[role="dialog"]')
                for dialog in all_dialogs:
                    label = await dialog.get_attribute('aria-label')
                    if label and ('Message' in label or 'Tin nhắn' in label):
                        message_dialog = dialog
                        break
                if message_dialog:
                    break
            
            if not message_dialog:
                return SendMessageResponse(
                    success=False,
                    error="Message dialog did not appear"
                )
            
            await random_delay(*DELAY_AFTER_DIALOG_OPEN)
            
            # Step 5: Find textarea
            textarea = await message_dialog.query_selector('textarea')
            if not textarea:
                return SendMessageResponse(
                    success=False,
                    error="Textarea not found in dialog"
                )
            
            # Step 6: Type message
            await type_message(textarea, request.message)
            
            # Step 7: Find and click send button
            await random_delay(*DELAY_BEFORE_SEND)
            send_clicked = await message_dialog.evaluate("""(dialog) => {
                const btn = Array.from(dialog.querySelectorAll('[role="button"]'))
                    .find(b => {
                        const label = b.getAttribute('aria-label');
                        return label && (label.includes('Send') || label.includes('Gửi'));
                    });
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""")
            
            if not send_clicked:
                return SendMessageResponse(
                    success=False,
                    error="Send button not found"
                )
            
            # Wait a bit to confirm send
            await asyncio.sleep(2)
            
            return SendMessageResponse(
                success=True,
                message_id=None  # Facebook doesn't return message ID easily
            )
            
        except Exception as e:
            return SendMessageResponse(
                success=False,
                error=str(e)
            )
        finally:
            if page:
                await page.close()


# Singleton instances per session
_messaging_services: dict[str, MessagingService] = {}


async def get_messaging_service(session_id: str) -> MessagingService:
    """Get or create messaging service for session."""
    if session_id not in _messaging_services:
        service = MessagingService(session_id)
        await service.initialize()
        _messaging_services[session_id] = service
    return _messaging_services[session_id]
