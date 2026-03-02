"""Test script to inspect Facebook Marketplace listing and find selectors."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


async def inspect_listing():
    """Inspect a Facebook Marketplace listing to find selectors."""
    
    listing_id = "4347887725539625"
    url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
    storage_path = Path(".profiles/facebook/k57cpvx0r50csgjwg8cvwz854n7ysszk/auth.json")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        
        # Extract all text content to see what's available
        script = """
        () => {
            const data = {
                h1_text: document.querySelector('h1')?.textContent?.trim() || 'NO H1',
                all_spans: Array.from(document.querySelectorAll('span')).map(s => s.textContent?.trim()).filter(t => t && t.length > 3).slice(0, 50),
                price_candidates: Array.from(document.querySelectorAll('span, div')).filter(el => {
                    const text = el.textContent?.trim() || '';
                    return text.startsWith('₫') || text.startsWith('$') || text.match(/^[0-9,]+\\s*₫/);
                }).map(el => el.textContent?.trim()),
                description_candidates: Array.from(document.querySelectorAll('div[style*="text-align"], div[dir="auto"]')).map(el => {
                    const text = el.textContent?.trim() || '';
                    return text.length > 50 && text.length < 1000 ? text : null;
                }).filter(t => t),
                seller_links: Array.from(document.querySelectorAll('a')).filter(a => {
                    const href = a.getAttribute('href') || '';
                    return href.includes('/marketplace/profile/') || href.includes('/user/');
                }).map(a => ({
                    text: a.textContent?.trim(),
                    href: a.getAttribute('href')
                })),
                condition_text: Array.from(document.querySelectorAll('span, div')).filter(el => {
                    const text = el.textContent?.trim() || '';
                    return text.toLowerCase().includes('condition') || text === 'New' || text === 'Used';
                }).map(el => el.textContent?.trim()),
                posted_date: Array.from(document.querySelectorAll('span, div')).filter(el => {
                    const text = el.textContent?.trim() || '';
                    return text.includes('Listed') || text.includes('ago') || text.match(/\\d+\\s+(hour|day|week|month)/);
                }).map(el => el.textContent?.trim()),
            };
            return data;
        }
        """
        
        result = await page.evaluate(script)
        
        print("\n=== TITLE ===")
        print(result['h1_text'])
        
        print("\n=== PRICE CANDIDATES ===")
        for price in result['price_candidates'][:5]:
            print(f"  - {price}")
        
        print("\n=== DESCRIPTION CANDIDATES ===")
        for desc in result['description_candidates'][:3]:
            print(f"  - {desc[:100]}...")
        
        print("\n=== SELLER LINKS ===")
        for seller in result['seller_links'][:3]:
            print(f"  - {seller['text']} -> {seller['href']}")
        
        print("\n=== CONDITION ===")
        for cond in result['condition_text'][:5]:
            print(f"  - {cond}")
        
        print("\n=== POSTED DATE ===")
        for date in result['posted_date'][:5]:
            print(f"  - {date}")
        
        print("\n=== ALL SPANS (first 20) ===")
        for span in result['all_spans'][:20]:
            print(f"  - {span}")
        
        input("\nPress Enter to close browser...")
        
        await context.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(inspect_listing())
