from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    browser = p.chromium.launch(channel="chrome", headless=False)
    context = browser.new_context()
    page = context.new_page()

    page.goto("https://facebook.com")
    input("Login manually, then press Enter here...")

    context.storage_state(path=".profiles/facebook/auth.json")
    browser.close()