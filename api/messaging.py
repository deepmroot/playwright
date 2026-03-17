"""Messaging functionality for Facebook Marketplace."""
import asyncio
from pathlib import Path

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

from .constants import (
    DELAY_AFTER_DIALOG_OPEN,
    DELAY_AFTER_PAGE_LOAD,
    DELAY_BEFORE_CLICK,
    DELAY_BEFORE_SEND,
)
from .types import SendMessageRequest, SendMessageResponse
from .utils import random_delay, random_mouse_movement, random_scroll, type_message


class MessagingService:
    """Service for sending messages on Facebook Marketplace."""

    def __init__(self, workspace_id: str):
        self.workspace_id = workspace_id
        self.browser: Browser | None = None
        self.context: BrowserContext | None = None

    async def initialize(self):
        """Initialize browser context from workspace auth state."""
        storage_state_path = Path(f".profiles/facebook/{self.workspace_id}/auth.json")
        if not storage_state_path.exists():
            raise ValueError(
                f"Workspace auth file not found at {storage_state_path}"
            )

        playwright = await async_playwright().start()
        self.browser = await playwright.chromium.launch(headless=True)
        self.context = await self.browser.new_context(
            storage_state=str(storage_state_path)
        )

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
            await page.goto(request.listing_url, wait_until="domcontentloaded")
            await random_delay(*DELAY_AFTER_PAGE_LOAD)

            await random_mouse_movement(page)
            await random_delay(0.5, 1.0)
            await random_scroll(page)

            await random_delay(*DELAY_BEFORE_CLICK)
            clicked = await page.evaluate("""() => {
                const btn = Array.from(document.querySelectorAll('[role="button"]'))
                    .find(b => b.textContent.includes('Message') || b.textContent.includes('Nhắn tin') || b.textContent.includes('Gửi tin nhắn'));
                if (btn) {
                    btn.click();
                    return true;
                }
                return false;
            }""")

            if not clicked:
                return SendMessageResponse(
                    success=False,
                    error="Message button not found",
                )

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
                    error="Message dialog did not appear",
                )

            await random_delay(*DELAY_AFTER_DIALOG_OPEN)

            textarea = await message_dialog.query_selector('textarea')
            if not textarea:
                return SendMessageResponse(
                    success=False,
                    error="Textarea not found in dialog",
                )

            await type_message(textarea, request.message)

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
                    error="Send button not found",
                )

            await asyncio.sleep(2)

            return SendMessageResponse(
                success=True,
                message_id=None,
            )

        except Exception as err:  # noqa: BLE001
            return SendMessageResponse(
                success=False,
                error=str(err),
            )
        finally:
            if page:
                await page.close()


_messaging_services: dict[str, MessagingService] = {}


async def get_messaging_service(workspace_id: str) -> MessagingService:
    """Get or create messaging service for workspace."""
    if workspace_id not in _messaging_services:
        service = MessagingService(workspace_id)
        await service.initialize()
        _messaging_services[workspace_id] = service
    return _messaging_services[workspace_id]
