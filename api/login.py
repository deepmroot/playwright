"""Facebook login automation using Playwright."""
import asyncio
import logging
from pathlib import Path

from playwright.async_api import BrowserContext, Locator, Page, TimeoutError as PlaywrightTimeout, async_playwright

logger = logging.getLogger(__name__)

EMAIL_SELECTORS = [
    'input[name="email"]',
    '[data-testid="royal-email"]',
]
PASSWORD_SELECTORS = [
    'input[name="pass"]',
    '[data-testid="royal-pass"]',
]
LOGIN_BUTTON_SELECTORS = [
    'button[name="login"]',
    'button[type="submit"]',
    'input[name="login"]',
    'input[type="submit"]',
    '[data-testid="royal-login-button"]',
]
AUTH_COOKIE_NAMES = {"c_user", "xs"}
MARKETPLACE_VALIDATION_URL = "https://www.facebook.com/marketplace/hochiminhcity/search?query=iphone%2014"


async def _find_first_visible(page, selectors: list[str], description: str) -> Locator | None:
    """Return the first visible locator from a selector list."""
    for selector in selectors:
        try:
            locator = page.locator(selector).first
            await locator.wait_for(state="visible", timeout=5000)
            logger.info("[Facebook Login] Using %s selector: %s", description, selector)
            return locator
        except Exception as err:  # noqa: BLE001
            logger.info(
                "[Facebook Login] %s selector failed (%s): %s",
                description,
                type(err).__name__,
                selector,
            )

    logger.warning("[Facebook Login] No primary selector matched for %s", description)
    return None


async def _submit_login(page, password_input: Locator | None) -> None:
    """Submit the Facebook login form using locale-agnostic fallbacks."""
    login_button = await _find_first_visible(page, LOGIN_BUTTON_SELECTORS, "login button")
    if login_button is not None:
        try:
            await login_button.click(timeout=5000)
            logger.info("[Facebook Login] Submitted login via clickable submit control")
            return
        except Exception as err:  # noqa: BLE001
            logger.info(
                "[Facebook Login] Submit control click failed (%s), falling back",
                type(err).__name__,
            )

    if password_input is not None:
        try:
            await password_input.press("Enter")
            logger.info("[Facebook Login] Submitted login by pressing Enter on password field")
            return
        except Exception as err:  # noqa: BLE001
            logger.info(
                "[Facebook Login] Enter key submit failed (%s), falling back to JS form submit",
                type(err).__name__,
            )

    submitted = await page.evaluate("""() => {
        const password = document.querySelector('input[name="pass"]');
        const form = password?.closest('form') || document.querySelector('form');
        if (!form) {
            return false;
        }

        const submitControl = form.querySelector('button[type="submit"], input[type="submit"], button[name="login"], input[name="login"]');
        if (submitControl instanceof HTMLElement) {
            submitControl.click();
            return true;
        }

        if (form instanceof HTMLFormElement) {
            form.requestSubmit();
            return true;
        }

        return false;
    }""")
    if not submitted:
        raise RuntimeError("Could not find a way to submit the Facebook login form")

    logger.info("[Facebook Login] Submitted login via JS form submit fallback")


async def _get_cookie_names(context: BrowserContext) -> set[str]:
    cookies = await context.cookies()
    return {cookie.get("name", "") for cookie in cookies}


async def _has_authenticated_cookies(context: BrowserContext) -> bool:
    cookie_names = await _get_cookie_names(context)
    logger.info("[Facebook Login] Current cookie names: %s", sorted(cookie_names))
    return AUTH_COOKIE_NAMES.issubset(cookie_names)


async def _has_login_wall(page: Page) -> bool:
    return await page.evaluate("""() => {
        const bodyText = document.body?.innerText?.toLowerCase() || '';
        const hasCredentialInputs = !!document.querySelector('input[name="email"], input[name="pass"]');
        const loginWallPhrases = [
            'see more on facebook',
            'log in to facebook',
            'email address or phone number',
            'email address or mobile number',
            'create new account',
        ];
        return hasCredentialInputs || loginWallPhrases.some((phrase) => bodyText.includes(phrase));
    }""")


async def _validate_marketplace_access(page: Page, context: BrowserContext) -> tuple[bool, str]:
    await page.goto(MARKETPLACE_VALIDATION_URL, wait_until="domcontentloaded", timeout=20000)
    await page.wait_for_timeout(3000)

    cookie_names = await _get_cookie_names(context)
    has_login_wall = await _has_login_wall(page)
    if AUTH_COOKIE_NAMES.issubset(cookie_names) and not has_login_wall:
        logger.info("[Facebook Login] Marketplace validation passed")
        return True, "validated"

    reason = f"cookies={sorted(cookie_names)} login_wall={has_login_wall} url={page.url}"
    logger.warning("[Facebook Login] Marketplace validation failed: %s", reason)
    return False, reason


async def validate_saved_session(storage_path: Path) -> tuple[bool, str]:
    """Validate a saved storage state file against Marketplace access."""
    if not storage_path.exists():
        return False, f"Storage state not found: {storage_path}"

    try:
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=["--no-sandbox"])
            context = await browser.new_context(storage_state=str(storage_path))
            page = await context.new_page()
            try:
                has_auth_cookies = await _has_authenticated_cookies(context)
                is_validated, validation_reason = await _validate_marketplace_access(page, context)
                if has_auth_cookies and is_validated:
                    return True, validation_reason
                return False, validation_reason
            finally:
                await browser.close()
    except Exception as err:  # noqa: BLE001
        logger.error("[Facebook Login] Saved session validation exception: %s", err, exc_info=True)
        return False, str(err)


async def save_validated_session_state(context: BrowserContext, auth_path: Path) -> tuple[bool, str]:
    """Persist auth state atomically and validate the saved file before use."""
    auth_path.parent.mkdir(parents=True, exist_ok=True)
    temp_path = auth_path.with_suffix(".tmp")

    try:
        await context.storage_state(path=str(temp_path))
        is_valid, reason = await validate_saved_session(temp_path)
        if not is_valid:
            temp_path.unlink(missing_ok=True)
            return False, reason

        temp_path.replace(auth_path)
        return True, reason
    except Exception:
        temp_path.unlink(missing_ok=True)
        raise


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
    logger.info("[Facebook Login] Starting login for workspace: %s", workspace_id)

    profile_dir = Path(f".profiles/facebook/{workspace_id}")
    profile_dir.mkdir(parents=True, exist_ok=True)
    auth_path = profile_dir / "auth.json"

    logger.info("[Facebook Login] Profile path: %s", auth_path)

    try:
        async with async_playwright() as p:
            logger.info("[Facebook Login] Launching browser...")
            browser = await p.chromium.launch(
                headless=True,
                args=["--no-sandbox"],
            )
            context = await browser.new_context()
            page = await context.new_page()

            logger.info("[Facebook Login] Navigating to Facebook login page...")
            await page.goto("https://www.facebook.com/login", wait_until="domcontentloaded")
            await page.wait_for_load_state("networkidle")
            await asyncio.sleep(2)
            logger.info("[Facebook Login] Page loaded, filling credentials...")

            email_input = await _find_first_visible(page, EMAIL_SELECTORS, "email")
            if email_input is not None:
                await email_input.click()
            else:
                logger.info("[Facebook Login] Falling back to role-based selector for email")
                await page.get_by_role("textbox", name="Email address or mobile number").click()

            await asyncio.sleep(0.5)
            await page.keyboard.type(email, delay=50)
            logger.info("[Facebook Login] Email entered")

            password_input = await _find_first_visible(page, PASSWORD_SELECTORS, "password")
            if password_input is not None:
                await password_input.click()
            else:
                logger.info("[Facebook Login] Falling back to role-based selector for password")
                await page.get_by_role("textbox", name="Password").click()

            await asyncio.sleep(0.5)
            await page.keyboard.type(password, delay=50)
            logger.info("[Facebook Login] Password entered")

            await asyncio.sleep(1)
            await _submit_login(page, password_input)

            logger.info("[Facebook Login] Login submitted, waiting for navigation...")

            try:
                await page.wait_for_url(lambda url: "facebook.com" in url and "/login" not in url, timeout=15000)
            except PlaywrightTimeout:
                logger.warning("[Facebook Login] Navigation timeout after submit")

            await page.wait_for_timeout(5000)
            logger.info("[Facebook Login] Current URL after submit: %s", page.url)

            has_auth_cookies = await _has_authenticated_cookies(context)
            has_login_wall = await _has_login_wall(page)
            logger.info(
                "[Facebook Login] Post-submit auth check: has_auth_cookies=%s has_login_wall=%s",
                has_auth_cookies,
                has_login_wall,
            )

            is_validated, validation_reason = await _validate_marketplace_access(page, context)
            if not has_auth_cookies or has_login_wall or not is_validated:
                logger.error(
                    "[Facebook Login] Login failed validation: has_auth_cookies=%s has_login_wall=%s reason=%s",
                    has_auth_cookies,
                    has_login_wall,
                    validation_reason,
                )
                if auth_path.exists():
                    auth_path.unlink(missing_ok=True)
                await browser.close()
                return {
                    "success": False,
                    "error": "LOGIN_NOT_AUTHENTICATED",
                    "message": "Facebook login did not create a reusable authenticated session.",
                }

            logger.info("[Facebook Login] Login successful, saving authenticated session...")
            saved_ok, save_reason = await save_validated_session_state(context, auth_path)
            await browser.close()

            if not saved_ok:
                logger.error("[Facebook Login] Saved auth state failed validation: %s", save_reason)
                auth_path.unlink(missing_ok=True)
                return {
                    "success": False,
                    "error": "LOGIN_NOT_PERSISTED",
                    "message": "Facebook login succeeded in-browser, but the saved workspace session was not reusable.",
                }

            logger.info("[Facebook Login] Complete! Saved validated session to %s", auth_path)
            return {
                "success": True,
                "message": "Successfully logged in and saved validated workspace session",
                "profile_path": str(auth_path),
            }

    except Exception as err:  # noqa: BLE001
        logger.error("[Facebook Login] Exception: %s", err, exc_info=True)
        return {
            "success": False,
            "error": "EXCEPTION",
            "message": f"Error during login: {str(err)}",
        }
