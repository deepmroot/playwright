"""Utility functions for Facebook scraper."""
from __future__ import annotations
import re
from textwrap import dedent
from constants import *

FEED_READY_SCRIPT = dedent(
    """
    () => {
      const articles = document.querySelectorAll('div[role="article"]');
      return Array.from(articles).some(a => {
        const t = (a.innerText || '').trim();
        return t && t.toLowerCase() !== 'loading...';
      });
    }
    """
).strip()


def extract_phone_numbers(text: str | None, raw_text: str | None) -> list[str]:
    """Extract phone numbers from post content."""
    phone_numbers = []
    phone_patterns = [
        re.compile(r"\b(\d{10})\b"),
        re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}"),
        re.compile(r"\+\d{10,15}"),
        re.compile(r"contact\s*(?:no|number)\s*[:.]?\s*([\d\s.-]+)", re.IGNORECASE),
    ]
    
    for field in (text or "", raw_text or ""):
        if field:
            for pattern in phone_patterns:
                matches = pattern.findall(field)
                if matches:
                    phone_numbers.extend([str(m).strip() for m in matches if m])
    
    return list({re.sub(r'\s+', '', p) for p in phone_numbers if p.strip()})


def expand_see_more(page) -> None:
    """Expand truncated post bodies to reveal hidden phone numbers."""
    print("[DEBUG] expand_see_more starting - clicking 'See more' to reveal hidden content")
    
    try:
        script = """
        () => {
            let clicked = 0;
            let allElements = document.querySelectorAll('*');
            
            for (let elem of allElements) {
                const text = (elem.innerText || elem.textContent || '').trim();
                
                if (text === 'See more' || text === 'See more…' || text === '… See more') {
                    try {
                        if (elem.offsetHeight > 0) {
                            elem.click();
                            clicked++;
                        }
                    } catch (e) {
                        try {
                            if (elem.parentElement && elem.parentElement.offsetHeight > 0) {
                                elem.parentElement.click();
                                clicked++;
                            }
                        } catch (e2) {}
                    }
                }
            }
            return clicked;
        }
        """
        
        for attempt in range(3):
            clicked = page.evaluate(script)
            print(f"[DEBUG] Attempt {attempt+1}: Clicked {clicked} 'See more' elements")
            
            if clicked == 0:
                break
            
            page.wait_for_timeout(2000)
                
    except Exception as e:
        print(f"[DEBUG] Error in expand_see_more: {e}")


def warm_posts(page, limit: int = MAX_WARM_POSTS) -> None:
    """Hover and scroll posts into view to trigger DOM hydration."""
    try:
        articles = page.locator("div[role='article']")
        count = min(articles.count(), limit)
        for i in range(count):
            item = articles.nth(i)
            try:
                item.scroll_into_view_if_needed(timeout=SCROLL_INTO_VIEW_TIMEOUT_MS)
            except Exception:
                pass
            try:
                item.hover(timeout=HOVER_TIMEOUT_MS)
            except Exception:
                pass
            page.wait_for_timeout(WARM_POST_WAIT_MS)
    except Exception:
        pass
