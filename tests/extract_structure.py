"""Extract all page content to analyze Facebook Marketplace structure."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


async def extract_page_structure():
    """Extract all text and structure from Facebook Marketplace listing."""
    
    listing_id = "898435465881251"
    url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
    storage_path = Path(".profiles/facebook/k57cpvx0r50csgjwg8cvwz854n7ysszk/auth.json")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        
        # Extract ALL text content with structure
        script = """
        () => {
            const allText = [];
            const walker = document.createTreeWalker(
                document.body,
                NodeFilter.SHOW_TEXT,
                null,
                false
            );
            
            let node;
            while (node = walker.nextNode()) {
                const text = node.textContent.trim();
                if (text && text.length > 2) {
                    const parent = node.parentElement;
                    allText.push({
                        text: text,
                        tag: parent.tagName,
                        classes: parent.className,
                        id: parent.id
                    });
                }
            }
            
            return allText;
        }
        """
        
        result = await page.evaluate(script)
        
        # Save to file
        with open('tests/page_structure.txt', 'w', encoding='utf-8') as f:
            f.write(f"=== FACEBOOK MARKETPLACE LISTING STRUCTURE ===\n")
            f.write(f"URL: {url}\n")
            f.write(f"Total text nodes: {len(result)}\n\n")
            
            for i, item in enumerate(result):
                classes = str(item.get('classes', ''))[:50]
                f.write(f"\n[{i}] <{item['tag']}> class='{classes}'\n")
                f.write(f"    {item['text'][:200]}\n")
        
        print(f"✓ Extracted {len(result)} text nodes to tests/page_structure.txt")
        
        await context.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(extract_page_structure())
