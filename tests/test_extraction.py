"""Test JavaScript extraction logic."""
import asyncio
from pathlib import Path
from playwright.async_api import async_playwright


async def test_extraction():
    """Test the extraction logic."""
    
    listing_id = "898435465881251"
    url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
    storage_path = Path(".profiles/facebook/k57cpvx0r50csgjwg8cvwz854n7ysszk/auth.json")
    
    CONDITION_LABEL = "Tình trạng"
    BRAND_LABEL = "Thương hiệu"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        await page.goto(url, wait_until="domcontentloaded")
        await page.wait_for_timeout(5000)
        
        # Test extraction
        result = await page.evaluate(f"""
            () => {{
              const allSpans = Array.from(document.querySelectorAll('span.x193iq5w'));
              const textNodes = allSpans.map(span => ({{
                text: span.textContent.trim(),
                classes: span.className
              }}));
              
              console.log('Total spans:', textNodes.length);
              console.log('First 10:', textNodes.slice(0, 10));
              
              const getFieldAfterLabel = (label) => {{
                for (let i = 0; i < textNodes.length - 1; i++) {{
                  if (textNodes[i].text === label) {{
                    console.log('Found label:', label, 'at index', i);
                    console.log('Next value:', textNodes[i + 1].text);
                    return textNodes[i + 1].text;
                  }}
                }}
                console.log('Label not found:', label);
                return '';
              }};
              
              const conditionValue = getFieldAfterLabel('{CONDITION_LABEL}');
              const brandValue = getFieldAfterLabel('{BRAND_LABEL}');
              
              return {{
                totalSpans: textNodes.length,
                condition: conditionValue,
                brand: brandValue,
                sample: textNodes.slice(75, 85).map(n => n.text)
              }};
            }}
        """)
        
        print("Result:", result)
        
        await context.close()
        await browser.close()


if __name__ == "__main__":
    asyncio.run(test_extraction())
