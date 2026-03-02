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
    """Scrape marketplace listings with full details asynchronously."""
    
    if not storage_path.exists():
        raise FileNotFoundError(f"Storage state not found: {storage_path}")
    
    CONDITION_LABEL = "Tình trạng"
    BRAND_LABEL = "Thương hiệu"
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless, args=CHROME_NO_SANDBOX_ARGS)
        context = await browser.new_context(storage_state=str(storage_path))
        page = await context.new_page()
        
        try:
            await page.goto(url, wait_until="domcontentloaded")
            await page.wait_for_timeout(3000)
            
            # Scroll to load more listings
            for _ in range(3):
                await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                await page.wait_for_timeout(2000)
            
            # Extract listing IDs from search page
            listing_ids = await page.evaluate("""() => {
                const links = Array.from(document.querySelectorAll('a[href*="/marketplace/item/"]'));
                const ids = [];
                for (const link of links) {
                    const href = link.getAttribute('href') || '';
                    const match = href.match(/\\/marketplace\\/item\\/(\\d+)/);
                    if (match && !ids.includes(match[1])) {
                        ids.push(match[1]);
                    }
                }
                return ids.slice(0, 20);
            }""")
            
            print(f"[INFO] Found {len(listing_ids)} listing IDs to scrape")
            
            # Navigate and scrape details for each listing
            listings = []
            for idx, listing_id in enumerate(listing_ids[:max_listings]):
                print(f"[INFO] Scraping listing {idx+1}/{len(listing_ids[:max_listings])}: {listing_id}")
                item_url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
                
                try:
                    await page.goto(item_url, wait_until="domcontentloaded", timeout=20000)
                    await page.wait_for_timeout(1500)
                    
                    # Click "See more" buttons to expand content
                    for attempt in range(3):
                        see_more_count = await page.evaluate("""() => {
                            const buttons = Array.from(document.querySelectorAll('button, [role="button"]'))
                                .filter(btn => {
                                    const text = btn.textContent.toLowerCase();
                                    return text.includes('see more') || text.includes('xem thêm');
                                });
                            if (buttons.length > 0) {
                                buttons[0].click();
                            }
                            return buttons.length;
                        }""")
                        await page.wait_for_timeout(500)
                        if see_more_count == 0:
                            break
                    
                    # Extract listing details
                    script = dedent(f"""
                        () => {{
                          const url = window.location.href;
                          const match = url.match(/\\/marketplace\\/item\\/(\\d+)/);
                          if (!match) return null;
                          
                          const listingId = match[1];
                          
                          // Title
                          const h1 = document.querySelector('h1');
                          const title = h1 ? h1.textContent.trim() : '';
                          
                          // Extract all text for parsing
                          const allSpans = Array.from(document.querySelectorAll('span'));
                          const textNodes = allSpans.map(span => span.textContent.trim()).filter(t => t);
                          
                          // Description - find longest paragraph-like text
                          let description = '';
                          const descCandidates = textNodes
                            .filter(t => t.length > 30 && t.length < 2000)
                            .filter(t => !t.includes('Người bán') && !t.includes('Seller'))
                            .filter(t => !t.match(/[\\d.,]+\\s*(?:đ|₫|\\$)/))
                            .filter(t => !t.includes('Tình trạng') && !t.includes('Thương hiệu'))
                            .filter(t => !t.includes('Miễn phí') && t.length > 50);
                          if (descCandidates.length > 0) {{
                            description = descCandidates[0];
                          }}
                          
                          // Price
                          let price = '';
                          for (const node of textNodes) {{
                            if (node.includes('Miễn phí') || node.includes('Free')) {{
                              price = 'Free';
                              break;
                            }}
                            if (node.match(/[\\d.,]+\\s*(?:đ|₫|\\$)/) && !price) {{
                              price = node;
                              break;
                            }}
                          }}
                          if (!price) price = 'Free';
                          
                          // Location
                          let location = '';
                          for (const node of textNodes) {{
                            if (node.includes('Vietnam') || node.includes('Hồ Chí Minh') || node.includes('Quận')) {{
                              location = node;
                              break;
                            }}
                          }}
                          
                          // Condition
                          let condition = '';
                          const condIdx = textNodes.findIndex(n => n === '{CONDITION_LABEL}');
                          if (condIdx >= 0) {{
                            for (let i = condIdx + 1; i < textNodes.length; i++) {{
                              if (textNodes[i] && textNodes[i] !== '{CONDITION_LABEL}') {{
                                condition = textNodes[i];
                                break;
                              }}
                            }}
                          }}
                          
                          // Category
                          let category = '';
                          const catIdx = textNodes.findIndex(n => n === '{BRAND_LABEL}');
                          if (catIdx >= 0) {{
                            for (let i = catIdx + 1; i < textNodes.length; i++) {{
                              if (textNodes[i] && textNodes[i] !== '{BRAND_LABEL}') {{
                                category = textNodes[i];
                                break;
                              }}
                            }}
                          }}
                          
                          // Seller info
                          const allLinks = Array.from(document.querySelectorAll('a[href]'));
                          const sellerLink = allLinks.find(a => {{
                            const href = a.getAttribute('href') || '';
                            const text = a.textContent.trim();
                            return text.length > 0 && text.length < 50 && 
                              (href.includes('/marketplace/profile/') || href.includes('profile.php'));
                          }});
                          
                          const sellerName = sellerLink ? sellerLink.textContent.trim() : '';
                          const sellerProfileUrl = sellerLink ? sellerLink.getAttribute('href') : '';
                          
                          // Seller join date
                          let sellerJoinDate = '';
                          if (sellerLink) {{
                            const section = sellerLink.closest('div');
                            if (section) {{
                              const joinMatch = section.textContent.match(/(?:Joined\\s+(?:Facebook\\s+)?(?:in\\s+)?)(\\d{{4}}|\\w+\\s+\\d{{4}}|\\d+\\s+\\w+\\s+ago)/i);
                              if (joinMatch) {{
                                sellerJoinDate = joinMatch[1].trim();
                              }}
                            }}
                          }}
                          
                          // Images
                          const images = Array.from(document.querySelectorAll('img[alt*="Product"]'))
                            .map(img => img.src || img.getAttribute('src'))
                            .filter(src => src && src.includes('scontent'));
                          
                          return {{
                            listing_id: listingId,
                            title: title || 'Untitled',
                            price: price,
                            location: location,
                            listing_url: url,
                            image_url: images[0] || '',
                            images: images,
                            seller_name: sellerName,
                            seller_profile_url: sellerProfileUrl ? `https://www.facebook.com${{sellerProfileUrl}}` : '',
                            seller_joined: sellerJoinDate,
                            description: description,
                            condition: condition,
                            posted_date: '',
                            category: category
                          }};
                        }}
                    """)
                    
                    listing_data = await page.evaluate(script)
                    if listing_data:
                        listings.append(listing_data)
                        
                except Exception as e:
                    print(f"[ERROR] Failed to scrape {listing_id}: {e}")
            
            return listings
            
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
            await page.goto(url, wait_until="domcontentloaded", timeout=20000)
            await page.wait_for_timeout(2000)  # Brief pause for content rendering
            
            # Wait for the listing content to load
            try:
                await page.wait_for_selector("h1", timeout=10000)
            except Exception as e:
                print(f"[DEBUG] h1 not found, continuing anyway: {e}")
            
            # Wait longer for dynamic content to load
            for _ in range(5):
                await page.evaluate("window.scrollTo(0, 0)")
                await page.wait_for_timeout(800)
            
            # Click all "See more" buttons to expand full description
            print("[INFO] Clicking 'See more' buttons to expand content...")
            clicked_count = 0
            for attempt in range(5):  # Try multiple times to click all "See more" buttons
                see_more_buttons = await page.evaluate("""() => {
                    const buttons = Array.from(document.querySelectorAll('button, [role="button"]'))
                        .filter(btn => {
                            const text = btn.textContent.toLowerCase();
                            return text.includes('see more') || text.includes('xem thêm');
                        });
                    return buttons.length;
                }""")
                
                if see_more_buttons == 0:
                    break
                
                await page.evaluate("""() => {
                    const btn = Array.from(document.querySelectorAll('button, [role="button"]'))
                        .find(btn => {
                            const text = btn.textContent.toLowerCase();
                            return text.includes('see more') || text.includes('xem thêm');
                        });
                    if (btn) btn.click();
                }""")
                clicked_count += 1
                await page.wait_for_timeout(500)
            
            print(f"[INFO] Clicked {clicked_count} 'See more' buttons")
            await page.wait_for_timeout(2000)
            
            # Debug: Save screenshot
            await page.screenshot(path="debug_marketplace.png", full_page=True)
            
            script = dedent(f"""
                () => {{
                  const url = window.location.href;
                  const match = url.match(/\\/marketplace\\/item\\/(\\d+)/);
                  if (!match) return null;
                  
                  const listingId = match[1];
                  
                  // Find the main marketplace item container
                  let itemContainer = document.querySelector('[data-testid*="marketplace"]') ||
                                      document.querySelector('main') ||
                                      document.querySelector('[role="main"]') ||
                                      document.body;
                  
                  // Title - look for h1 or first large heading
                  let title = '';
                  const h1 = itemContainer.querySelector('h1');
                  if (h1) {{
                    title = h1.textContent.trim();
                  }} else {{
                    // Fallback: find first large text
                    const headings = itemContainer.querySelectorAll('h1, h2, [class*="heading"], [class*="title"]');
                    if (headings.length > 0) {{
                      for (const h of headings) {{
                        const text = h.textContent.trim();
                        if (text.length > 5 && text.length < 200 && text !== 'Notifications') {{
                          title = text;
                          break;
                        }}
                      }}
                    }}
                  }}
                  
                  // Get all text from the container for field extraction
                  const allText = itemContainer.textContent;
                  const lines = allText.split('\\n').map(l => l.trim()).filter(l => l);
                  
                  // Description - find longest block that looks like product description
                  let description = '';
                  const descLines = lines.filter(l => 
                    l.length > 50 && l.length < 3000 &&
                    !l.includes('Người bán') && !l.includes('Seller') &&
                    !l.toLowerCase().includes('facebook') &&
                    !l.toLowerCase().includes('notifications') &&
                    !l.match(/^[₫$\\d,.\s]+$/)  // not just prices
                  );
                  if (descLines.length > 0) {{
                    // Pick the LONGEST description candidate (not the first)
                    description = descLines.reduce((a, b) => a.length > b.length ? a : b, '');
                    // If it's still the title, try to find a longer one
                    if (description === title && descLines.length > 1) {{
                      description = descLines.slice(1).reduce((a, b) => a.length > b.length ? a : b, '');
                    }}
                  }}
                  
                  // Price
                  let price = '';
                  for (const line of lines) {{
                    if (line.match(/[\\d.,]+\\s*[₫$]/)) {{
                      // Found a price-like string
                      const match = line.match(/([₫$]?[\\d.,]+\\s*[₫$]?)/);
                      if (match && match[1].length > 0) {{
                        price = line.substring(0, 50);  // Get context around price
                        break;
                      }}
                    }}
                  }}
                  
                  // Location
                  let location = '';
                  for (const line of lines) {{
                    if (line.includes('Vietnam') || line.includes('Hồ Chí Minh') || 
                        line.includes('Quận') || line.includes('Listed in')) {{
                      location = line;
                      break;
                    }}
                  }}
                  
                  // Condition
                  let condition = '';
                  const condIDX = lines.findIndex(l => l === '{CONDITION_LABEL}' || l.includes('Tình trạng'));
                  if (condIDX >= 0 && condIDX + 1 < lines.length) {{
                    condition = lines[condIDX + 1];
                  }}
                  
                  // Category/Brand
                  let category = '';
                  const catIDX = lines.findIndex(l => l === '{BRAND_LABEL}' || l.includes('Thương hiệu'));
                  if (catIDX >= 0 && catIDX + 1 < lines.length) {{
                    category = lines[catIDX + 1];
                  }}
                  
                  // Seller info
                  const sellerLinks = Array.from(itemContainer.querySelectorAll('a[href]'))
                    .filter(a => {{
                      const href = a.getAttribute('href') || '';
                      const text = a.textContent.trim();
                      return (href.includes('/marketplace/profile/') || href.includes('profile.php?id')) &&
                             text.length > 2 && text.length < 50;
                    }});
                  
                  const sellerName = sellerLinks.length > 0 ? sellerLinks[0].textContent.trim() : '';
                  const sellerProfileUrl = sellerLinks.length > 0 ? sellerLinks[0].getAttribute('href') : '';
                  
                  // Seller join date
                  let sellerJoinDate = '';
                  if (sellerLinks.length > 0) {{
                    const section = sellerLinks[0].closest('div');
                    if (section) {{
                      const joinMatch = section.textContent.match(/(?:Joined\\s+(?:Facebook\\s+)?(?:in\\s+)?)(\\d{{4}}|\\w+\\s+\\d{{4}}|\\d+\\s+\\w+\\s+ago)/i);
                      if (joinMatch) {{
                        sellerJoinDate = joinMatch[1].trim();
                      }}
                    }}
                  }}
                  
                  // Images
                  const images = Array.from(itemContainer.querySelectorAll('img'))
                    .map(img => img.src || img.getAttribute('src'))
                    .filter(src => src && (src.includes('scontent') || src.includes('fbcdn')))
                    .slice(0, 10);
                  
                  return {{
                    listing_id: listingId,
                    title: title || 'Untitled',
                    price: price,
                    location: location,
                    listing_url: url,
                    image_url: images[0] || '',
                    images: images,
                    seller_name: sellerName,
                    seller_profile_url: sellerProfileUrl ? `https://www.facebook.com${{sellerProfileUrl}}` : '',
                    seller_joined: sellerJoinDate,
                    description: description,
                    condition: condition,
                    posted_date: '',
                    category: category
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
