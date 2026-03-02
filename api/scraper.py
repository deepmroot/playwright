"""Async scraper functions for API use."""
from __future__ import annotations

import re
from pathlib import Path
from textwrap import dedent

from playwright.async_api import async_playwright, TimeoutError as PlaywrightTimeoutError

from fb_extract import ensure_required_fields, extract_post_id_from_urls, select_best_post_url
from constants import *
from fb_types import PostPayload, MarketplaceListing
from utils import FEED_READY_SCRIPT, extract_phone_numbers, expand_see_more, warm_posts


async def scrape_marketplace_listings(
    url: str,
    storage_path: Path,
    max_listings: int = 20,
    headless: bool = True,
) -> list[MarketplaceListing]:
    """Scrape marketplace listings asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless, args=CHROME_NO_SANDBOX_ARGS)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)
            
            for _ in range(3):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)
            
            script = dedent("""
                () => {
                  const listings = [];
                  const links = Array.from(document.querySelectorAll('a[href*="/marketplace/item/"]'));
                  
                  for (const link of links) {
                    const href = link.getAttribute('href') || '';
                    const match = href.match(/\\/marketplace\\/item\\/(\\d+)/);
                    if (!match) continue;
                    
                    const listingId = match[1];
                    const allText = link.textContent || '';
                    const lines = allText.split('\\n').map(l => l.trim()).filter(l => l);
                    
                    let title = '';
                    let price = '';
                    let location = '';
                    
                    for (const line of lines) {
                      if (line.startsWith('₫') || line.startsWith('$')) {
                        price = line;
                      } else if (line.includes('Vietnam') || line.includes('City') || line.includes('Quận')) {
                        location = line;
                      } else if (line.length > 5 && !price && !title) {
                        title = line;
                      }
                    }
                    
                    const img = link.querySelector('img');
                    const imageUrl = img ? (img.src || '') : '';
                    
                    if (listingId) {
                      listings.push({
                        listing_id: listingId,
                        title: title || 'Untitled',
                        price: price,
                        location: location,
                        listing_url: `https://www.facebook.com/marketplace/item/${listingId}/`,
                        image_url: imageUrl,
                        images: imageUrl ? [imageUrl] : [],
                        seller_name: '',
                        seller_profile_url: '',
                        description: '',
                        condition: '',
                        posted_date: '',
                        category: ''
                      });
                    }
                  }
                  
                  return listings;
                }
            """)
            
            result = await page.evaluate(script)
            return result[:max_listings] if result else []
            
        finally:
            await context.close()
            await browser.close()


async def scrape_marketplace_item(
    listing_id: str,
    storage_path: Path,
    headless: bool = True,
) -> MarketplaceListing | None:
    """Scrape marketplace item details asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")
    
    url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
    
    # Vietnamese labels
    CONDITION_LABEL = "Tình trạng"
    BRAND_LABEL = "Thương hiệu"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless, args=CHROME_NO_SANDBOX_ARGS)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="networkidle")  # Wait for network to be idle
            
            # Wait for the listing content to load
            try:
                await page.wait_for_selector("h1", timeout=10000)
                await page.wait_for_timeout(3000)
            except Exception as e:
                print(f"[ERROR] Timeout waiting for listing: {e}")
            
            # Check if we're on the listing page or login page
            current_url = page.url
            if "/login" in current_url or "checkpoint" in current_url:
                print(f"[ERROR] Redirected to login/checkpoint: {current_url}")
                return None
            
            # Debug: Save screenshot
            await page.screenshot(path="debug_marketplace.png", full_page=True)
            
            script = dedent(f"""
                () => {{
                  const url = window.location.href;
                  const match = url.match(/\\/marketplace\\/item\\/(\\d+)/);
                  if (!match) return null;
                  
                  const listingId = match[1];
                  
                  // Extract all text nodes with structure
                  const allSpans = Array.from(document.querySelectorAll('span.x193iq5w'));
                  const textNodes = allSpans.map(span => ({{
                    text: span.textContent.trim(),
                    classes: span.className
                  }}));
                  
                  // Find indices of our labels
                  const conditionIndex = textNodes.findIndex(n => n.text === '{CONDITION_LABEL}');
                  const brandIndex = textNodes.findIndex(n => n.text === '{BRAND_LABEL}');
                  
                  // Title
                  const h1 = document.querySelector('h1');
                  const title = h1 ? h1.textContent.trim() : '';
                  
                  // Extract field after label helper - skip duplicate labels
                  const getFieldAfterLabel = (label) => {{
                    const idx = textNodes.findIndex(n => n.text === label);
                    if (idx >= 0) {{
                      // Skip duplicates - find first different text
                      for (let i = idx + 1; i < textNodes.length; i++) {{
                        if (textNodes[i].text !== label && textNodes[i].text !== '') {{
                          return textNodes[i].text;
                        }}
                      }}
                    }}
                    return '';
                  }};
                  
                  // Condition: after "Tình trạng" label
                  const conditionValue = getFieldAfterLabel('{CONDITION_LABEL}');
                  
                  // Brand: after "Thương hiệu" label
                  const brandValue = getFieldAfterLabel('{BRAND_LABEL}');
                  
                  // Description: span with x1lliih class
                  let description = '';
                  const descSpan = document.querySelector('span.x1lliih');
                  if (descSpan) {{
                    description = descSpan.textContent.trim();
                  }}
                  
                  // Fallback: Find longest text in spans (likely description)
                  if (!description) {{
                    const longTexts = textNodes
                      .filter(n => n.text.length > 50)
                      .sort((a, b) => b.text.length - a.text.length);
                    if (longTexts.length > 0) {{
                      description = longTexts[0].text;
                    }}
                  }}
                  
                  // Price: Look for "Miễn phí" or currency
                  let price = '';
                  const pricePattern = /[\\d.,]+\\s*(?:đ|₫|\\$|USD|VND)/i;
                  
                  // Check for free first (higher priority)
                  for (const node of textNodes) {{
                    const text = node.text.toLowerCase();
                    if (text === 'miễn phí' || text === 'free' || text.includes('miễn phí')) {{
                      price = 'Free';
                      break;
                    }}
                  }}
                  
                  // If not free, look for price
                  if (!price) {{
                    // Search all text nodes for valid prices
                    for (const node of textNodes) {{
                      if (node.text.match(pricePattern)) {{
                        const match = node.text.match(pricePattern)[0];
                        // Skip "1 ₫" or "1 đ" placeholder
                        const normalized = match.replace(/\\s+/g, ' ').trim();
                        if (normalized !== '1 ₫' && normalized !== '1 đ' && !normalized.startsWith('1₫')) {{
                          price = match;
                          break;
                        }}
                      }}
                    }}
                  }}
                  
                  // Default to Free if no valid price found or only found placeholder
                  if (!price || price === '1 ₫' || price === '1 đ') {{
                    price = 'Free';
                  }}
                  
                  // Location
                  let location = '';
                  for (const node of textNodes) {{
                    if (node.text.includes('Vietnam') || node.text.includes('Hồ Chí Minh') || node.text.includes('Quận')) {{
                      location = node.text;
                      break;
                    }}
                  }}
                  
                  // Seller - try all profile link patterns
                  const allLinks = Array.from(document.querySelectorAll('a[href]'));
                  let sellerLink = allLinks.find(a => {{
                    const href = a.getAttribute('href') || '';
                    const text = a.textContent.trim();
                    // Must have text and be a profile link
                    return text.length > 0 && text.length < 100 && (
                      href.includes('/marketplace/profile/') || 
                      href.includes('/user/') || 
                      (href.includes('profile.php') && href.includes('id='))
                    );
                  }});
                  
                  // Fallback: Look for links near "Người bán" or seller section
                  if (!sellerLink) {{
                    const sellerSection = Array.from(document.querySelectorAll('span'))
                      .find(s => s.textContent.includes('Người bán') || s.textContent.includes('Seller'));
                    if (sellerSection) {{
                      const nearbyLinks = sellerSection.closest('div')?.querySelectorAll('a[href]');
                      if (nearbyLinks && nearbyLinks.length > 0) {{
                        sellerLink = nearbyLinks[0];
                      }}
                    }}
                  }}
                  
                  const sellerName = sellerLink ? sellerLink.textContent.trim() : '';
                  const sellerProfileUrl = sellerLink ? sellerLink.getAttribute('href') : '';
                  
                  // Images
                  const images = Array.from(document.querySelectorAll('img[alt*="Product photo"]'))
                    .map(img => img.src || img.getAttribute('src'))
                    .filter(src => src);
                  
                  // Try alternate image selector
                  if (images.length === 0) {{
                    const allImages = Array.from(document.querySelectorAll('img[src*="scontent"]'))
                      .map(img => img.src)
                      .filter(src => src && !src.includes('emoji'));
                    images.push(...allImages.slice(0, 5));
                  }}
                  
                  // DEBUG: Sample around condition
                  const debugSample = conditionIndex >= 0 ? 
                    textNodes.slice(Math.max(0, conditionIndex - 2), conditionIndex + 5).map(n => n.text) :
                    [];
                  
                  return {{
                    _debug: {{
                      totalSpans: textNodes.length,
                      conditionIndex,
                      brandIndex,
                      sample: debugSample,
                      hasDescSpan: !!descSpan,
                      descSpanCount: document.querySelectorAll('span.x1lliih').length,
                      hasSellerLink: !!sellerLink,
                      imageCount: images.length,
                      longTextCount: textNodes.filter(n => n.text.length > 50).length,
                      allLinksCount: allLinks.length
                    }},
                    listing_id: listingId,
                    title: title,
                    price: price,
                    location: location,
                    listing_url: url,
                    image_url: images[0] || '',
                    images: images,
                    seller_name: sellerName,
                    seller_profile_url: sellerProfileUrl ? `https://www.facebook.com${{sellerProfileUrl}}` : '',
                    description: description,
                    condition: conditionValue,
                    posted_date: '',
                    category: brandValue
                  }};
                }}
            """)
            
            result = await page.evaluate(script)
            
            # Debug
            if result and '_debug' in result:
                debug = result['_debug']
                print(f"[DEBUG] Total spans: {debug['totalSpans']}, conditionIndex: {debug['conditionIndex']}")
                print(f"[DEBUG] hasDescSpan: {debug.get('hasDescSpan')}, longTextCount: {debug.get('longTextCount')}")
                print(f"[DEBUG] hasSellerLink: {debug.get('hasSellerLink')}, allLinksCount: {debug.get('allLinksCount')}")
                print(f"[DEBUG] price={result.get('price')}, seller={result.get('seller_name')}, desc_len={len(result.get('description', ''))}")
            
            return result
            
        finally:
            await context.close()
            await browser.close()


async def scrape_facebook_group(
    group_url: str,
    storage_path: Path,
    max_posts: int = 0,
    scrolls: int = 5,
    scroll_delay: float = 2.0,
    headless: bool = True,
) -> dict:
    """Scrape Facebook group posts asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")

    group_id: str | None = None
    m = re.search(r"/groups/(\d+)", group_url)
    if m:
        group_id = m.group(1)

    results: list[dict[str, str]] = []
    seen = set()

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=headless,
            args=CHROME_NO_SANDBOX_ARGS,
        )
        context = await browser.new_context(
            storage_state=str(storage_path),
            viewport={"width": DEFAULT_VIEWPORT_WIDTH, "height": DEFAULT_VIEWPORT_HEIGHT},
        )
        page = await context.new_page()

        await page.goto(group_url, wait_until="domcontentloaded")
        await page.wait_for_timeout(WAIT_AFTER_NAVIGATION_MS)

        try:
            await page.get_by_role(
                "button", name=re.compile(r"allow all cookies|accept all|accept cookies", re.I)
            ).first.click(timeout=WAIT_AFTER_NAVIGATION_MS)
        except Exception:
            pass

        try:
            await page.wait_for_selector("div[role='article']", timeout=WAIT_FOR_FEED_TIMEOUT_MS)
            await page.wait_for_function(FEED_READY_SCRIPT, timeout=WAIT_FOR_FEED_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            pass

        scroll_delay_ms = int(scroll_delay * MS_PER_SECOND)
        for _ in range(max(scrolls, NO_SCROLLS)):
            await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            await page.wait_for_timeout(scroll_delay_ms)

        await expand_see_more_async(page)
        await warm_posts_async(page)
        
        await page.wait_for_timeout(3000)

        raw_posts = await extract_posts_via_eval_async(page)
        for data in raw_posts:
            candidate_hrefs = data.pop("candidate_hrefs", []) if isinstance(data, dict) else []
            if candidate_hrefs:
                if not data.get("post_url"):
                    data["post_url"] = select_best_post_url(candidate_hrefs)
                if not data.get("post_id"):
                    data["post_id"] = extract_post_id_from_urls(candidate_hrefs)

            data = ensure_required_fields(data, group_id, fill_value=MISSING_FIELD_VALUE)
            data["phone_numbers"] = extract_phone_numbers(data.get("text"), data.get("raw_text"))

            author = data.get("author") or ""
            text = data.get("text") or ""
            key = data.get("post_url") or f"{author}|{text}"
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            results.append(data)
            if max_posts != MAX_POSTS_NO_LIMIT and len(results) >= max_posts:
                break

        await context.close()
        await browser.close()

    return {"count": len(results), "posts": results}


async def extract_posts_via_eval_async(page) -> list[PostPayload]:
    """Extract post payloads from the current page DOM via JS evaluation."""
    from textwrap import dedent
    
    script = dedent(
        f"""
        () => {{
          const maxCandidateHrefs = {MAX_CANDIDATE_HREFS};
          const maxParentTraversal = {MAX_PARENT_TRAVERSAL};
          const pick = (root, sel) => root.querySelector(sel);
          const normalizeHref = (href) => {{
            if (!href) return null;
            const trimmed = href.trim();
            if (!trimmed || trimmed === '#' || trimmed.startsWith('?')) return null;
            if (trimmed.startsWith('javascript:')) return null;
            return trimmed;
          }};

          const getCandidateHrefs = (root) => {{
            const anchors = Array.from(root.querySelectorAll('a'));
            const hrefs = [];
            for (const a of anchors) {{
              const attrHref = normalizeHref(a.getAttribute('href'));
              const propHref = normalizeHref(a.href);
              const candidate = attrHref || propHref;
              if (!candidate) continue;
              if (candidate === window.location.href) continue;
              hrefs.push(candidate);
            }}
            return Array.from(new Set(hrefs)).slice(0, maxCandidateHrefs);
          }};

          const isPostHref = (href) =>
            href &&
            (href.includes('/posts/') ||
             href.includes('/permalink/') ||
             href.includes('permalink.php') ||
             href.includes('story_fbid=') ||
             (href.includes('/groups/') && href.includes('/posts/')));

          const bestPostHref = (hrefs) => {{
            const candidates = hrefs.filter(isPostHref);
            if (!candidates.length) return null;
            candidates.sort((a, b) => b.length - a.length);
            return candidates[0];
          }};

          const isTimestampLabel = (label) => {{
            if (!label) return false;
            const lower = label.toLowerCase();
            return lower.includes(' at ') ||
              lower.includes('yesterday') ||
              lower.includes('today') ||
              lower.includes('just now') ||
              /\\d{{1,2}}:\\d{{2}}/.test(lower) ||
              /\\d{{4}}/.test(lower) ||
              /\\b\\d+\\s*(m|min|mins|h|hr|hrs|d|day|days|w|wk|wks|y|yr|yrs)\\b/.test(lower) ||
              /\\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)\\b/.test(lower);
          }};

          const extractTimestamp = (root, postHref) => {{
            const abbr = pick(root, 'abbr');
            if (abbr) {{
              const t = (abbr.getAttribute('title') || abbr.innerText || '').trim();
              if (t) return t;
              const utime = abbr.getAttribute('data-utime');
              if (utime) return utime;
            }}
            const utimeEl = pick(root, '[data-utime]');
            if (utimeEl) {{
              const ut = utimeEl.getAttribute('data-utime');
              if (ut) return ut;
            }}
            const timeLink = Array.from(root.querySelectorAll('a[aria-label][href]'))
              .find(a => isPostHref(a.getAttribute('href') || '') && isTimestampLabel(a.getAttribute('aria-label')));
            if (timeLink) {{
              const t = (timeLink.getAttribute('aria-label') || '').trim();
              if (t) return t;
            }}
            const timeTextEl = Array.from(root.querySelectorAll('a, span'))
              .find(el => isTimestampLabel(el.getAttribute('aria-label') || el.innerText || ''));
            if (timeTextEl) {{
              const label = (timeTextEl.getAttribute('aria-label') || '').trim();
              const text = (timeTextEl.innerText || timeTextEl.textContent || '').trim();
              return label || text || null;
            }}
            return null;
          }};

          const pickAuthor = (root) => {{
            const normalizeText = (value) => (value || '').replace(/\\s+/g, ' ').trim();
            const anchors = Array.from(root.querySelectorAll('a[role=\"link\"][href]'))
              .filter(a => normalizeText(a.innerText || a.textContent));
            const isProfileHref = (href) =>
              href.includes('/user/') ||
              href.includes('profile.php') ||
              href.includes('/people/');
            const preferred = anchors.filter(a => isProfileHref(a.getAttribute('href') || ''));
            const filtered = anchors.filter(a => {{
              const href = a.getAttribute('href') || '';
              return !href.includes('/posts/') &&
                     !href.includes('/permalink/') &&
                     !href.includes('story_fbid=') &&
                     !href.includes('/photo') &&
                     !href.includes('/stories/') &&
                     !href.includes('/hashtag/');
            }});
            const target = preferred[0] || filtered[0] || anchors[0];
            if (!target) return {{ name: null, url: null }};
            const name = normalizeText(target.textContent || target.innerText);
            return {{ name: name || null, url: target.getAttribute('href') }};
          }};

          const messageNodes = Array.from(document.querySelectorAll('div[data-ad-preview=\"message\"]'));
          if (messageNodes.length) {{
            return messageNodes.map(msg => {{
              let root = msg.closest('div[role=\"article\"]');
              if (!root) {{
                root = msg;
                for (let i = 0; i < maxParentTraversal && root; i++) {{
                  const hrefs = getCandidateHrefs(root);
                  if (hrefs.length) break;
                  root = root.parentElement;
                }}
              }}
              if (!root) root = msg.parentElement || msg;
              const candidate_hrefs = getCandidateHrefs(root);
              const linkHref = bestPostHref(candidate_hrefs);
              const authorPick = pickAuthor(root);
              const timestamp = extractTimestamp(root, linkHref);
              const text = (msg.innerText || msg.textContent || '').trim() || null;
              const raw_text = ((root.innerText || root.textContent) || '').trim() || null;

              return {{
                author: authorPick.name,
                author_url: authorPick.url,
                timestamp,
                post_id: null,
                post_url: linkHref,
                text,
                raw_text,
                candidate_hrefs
              }};
            }});
          }}

          const articles = Array.from(document.querySelectorAll('div[role=\"article\"]'));
          return articles.map(a => {{
            const candidate_hrefs = getCandidateHrefs(a);
            const linkHref = bestPostHref(candidate_hrefs);
            const msgEl = pick(a, \"div[data-ad-preview='message']\");
            const authorPick = pickAuthor(a);
            const timestamp = extractTimestamp(a, linkHref);
            const text = msgEl ? (msgEl.innerText || '').trim() || null : null;
            const raw_text = ((a.innerText || a.textContent) || '').trim() || null;
            return {{
              author: authorPick.name,
              author_url: authorPick.url,
              timestamp,
              post_id: null,
              post_url: linkHref,
              text,
              raw_text,
              candidate_hrefs
            }};
          }});
        }}
        """
    ).strip()
    return await page.evaluate(script)


async def expand_see_more_async(page) -> None:
    """Async version of expand_see_more."""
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
            clicked = await page.evaluate(script)
            print(f"[DEBUG] Attempt {attempt+1}: Clicked {clicked} 'See more' elements")
            
            if clicked == 0:
                break
            
            await page.wait_for_timeout(2000)
                
    except Exception as e:
        print(f"[DEBUG] Error in expand_see_more: {e}")


async def warm_posts_async(page, limit: int = MAX_WARM_POSTS) -> None:
    """Async version of warm_posts."""
    try:
        articles = page.locator("div[role='article']")
        count = min(await articles.count(), limit)
        for i in range(count):
            item = articles.nth(i)
            try:
                await item.scroll_into_view_if_needed(timeout=SCROLL_INTO_VIEW_TIMEOUT_MS)
            except Exception:
                pass
            try:
                await item.hover(timeout=HOVER_TIMEOUT_MS)
            except Exception:
                pass
            await page.wait_for_timeout(WARM_POST_WAIT_MS)
    except Exception:
        pass
