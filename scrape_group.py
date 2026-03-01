#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from textwrap import dedent

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from fb_extract import ensure_required_fields, extract_post_id_from_urls, select_best_post_url

# Default CLI values and environment paths.
DEFAULT_GROUP_URL = "https://www.facebook.com/groups/462667276465477"
DEFAULT_STORAGE_PATH = Path(".profiles/facebook/auth.json")
DEFAULT_SCROLL_COUNT = 5
DEFAULT_SCROLL_DELAY_SECONDS = 2.0
DEFAULT_MAX_POSTS = 0

# Default browser viewport dimensions.
DEFAULT_VIEWPORT_WIDTH = 1280
DEFAULT_VIEWPORT_HEIGHT = 800

# Timing constants.
MS_PER_SECOND = 1000
NO_SCROLLS = 0
MIN_SCROLL_ATTEMPTS = 1
MAX_POSTS_NO_LIMIT = 0

WAIT_AFTER_NAVIGATION_MS = 2000
WAIT_FOR_FEED_TIMEOUT_MS = 20000
CLICK_TIMEOUT_MS = 1000
SCROLL_INTO_VIEW_TIMEOUT_MS = 2000
HOVER_TIMEOUT_MS = 1000

# DOM traversal and hydration limits.
MAX_PARENT_TRAVERSAL = 10
MAX_CANDIDATE_HREFS = 200
MAX_EXPAND_BUTTONS = 50
MAX_WARM_POSTS = 30
WARM_POST_WAIT_MS = 150

MISSING_FIELD_VALUE = "(missing)"

CHROME_NO_SANDBOX_ARGS = ["--no-sandbox"]

# Post payload returned from DOM evaluation before normalization.
PostPayload = dict[str, str | None | list[str]]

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


def extract_posts_via_eval(page) -> list[PostPayload]:
    """Extract post payloads from the current page DOM via JS evaluation."""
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
    return page.evaluate(script)


def load_posts(page, scrolls: int, delay_ms: int) -> list[PostPayload]:
    """Scroll and wait until post content is available, returning extracted payloads."""
    posts: list[PostPayload] = []
    attempts = max(scrolls, MIN_SCROLL_ATTEMPTS)
    for _ in range(attempts):
        posts = extract_posts_via_eval(page)
        if any(p.get("raw_text") for p in posts):
            return posts
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(delay_ms)
    return posts


def expand_see_more(page) -> None:
    """Expand truncated post bodies to reveal hidden phone numbers."""
    print("[DEBUG] expand_see_more starting - clicking 'See more' to reveal hidden content")
    
    try:
        # Use JavaScript to click all "See more" buttons
        script = """
        () => {
            let clicked = 0;
            let allElements = document.querySelectorAll('*');
            
            for (let elem of allElements) {
                const text = (elem.innerText || elem.textContent || '').trim();
                
                // Match exactly "See more" text
                if (text === 'See more' || text === 'See more…' || text === '… See more') {
                    try {
                        if (elem.offsetHeight > 0) {  // Element is visible
                            elem.click();
                            clicked++;
                        }
                    } catch (e) {
                        // Try parent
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
        
        # Run multiple times to catch nested expansions
        for attempt in range(3):
            clicked = page.evaluate(script)
            print(f"[DEBUG] Attempt {attempt+1}: Clicked {clicked} 'See more' elements")
            
            if clicked == 0:
                break
            
            # Wait for content to load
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


def main() -> int:
    """Run the scraper CLI and print or write JSON output."""
    parser = argparse.ArgumentParser(description="Scrape Facebook group posts to JSON.")
    parser.add_argument("--url", default=DEFAULT_GROUP_URL, help="Group URL")
    parser.add_argument(
        "--storage",
        type=Path,
        default=DEFAULT_STORAGE_PATH,
        help="Playwright storage state JSON",
    )
    parser.add_argument("--scrolls", type=int, default=DEFAULT_SCROLL_COUNT, help="Number of scrolls to load more posts")
    parser.add_argument(
        "--delay",
        type=float,
        default=DEFAULT_SCROLL_DELAY_SECONDS,
        help="Seconds to wait between scrolls",
    )
    parser.add_argument("--headless", action="store_true", help="Run browser in headless mode")
    parser.add_argument("--max-posts", type=int, default=DEFAULT_MAX_POSTS, help="Max posts to return (0 = no limit)")
    parser.add_argument("--out", type=Path, default=None, help="Write JSON to file instead of stdout")
    args = parser.parse_args()

    storage_path = args.storage
    if not storage_path.exists():
        raise SystemExit(f"Storage state not found: {storage_path}")

    group_id: str | None = None
    m = re.search(r"/groups/(\d+)", args.url)
    if m:
        group_id = m.group(1)

    results: list[dict[str, str]] = []
    seen = set()

    with sync_playwright() as p:
        browser = p.chromium.launch(
            channel="chrome",
            headless=args.headless,
            args=CHROME_NO_SANDBOX_ARGS,
        )
        context = browser.new_context(
            storage_state=storage_path,
            viewport={"width": DEFAULT_VIEWPORT_WIDTH, "height": DEFAULT_VIEWPORT_HEIGHT},
        )
        page = context.new_page()

        page.goto(args.url, wait_until="domcontentloaded")
        page.wait_for_timeout(WAIT_AFTER_NAVIGATION_MS)

        # Dismiss common cookie banners if present
        try:
            page.get_by_role(
                "button", name=re.compile(r"allow all cookies|accept all|accept cookies", re.I)
            ).first.click(timeout=WAIT_AFTER_NAVIGATION_MS)
        except Exception:
            pass

        # Wait for feed / articles to appear
        try:
            page.wait_for_selector("div[role='article']", timeout=WAIT_FOR_FEED_TIMEOUT_MS)
            page.wait_for_function(FEED_READY_SCRIPT, timeout=WAIT_FOR_FEED_TIMEOUT_MS)
        except PlaywrightTimeoutError:
            pass

        scroll_delay_ms = int(args.delay * MS_PER_SECOND)
        for _ in range(max(args.scrolls, NO_SCROLLS)):
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(scroll_delay_ms)

        expand_see_more(page)
        warm_posts(page)
        
        # Wait for expanded content to load before extracting
        page.wait_for_timeout(3000)

        raw_posts = load_posts(page, args.scrolls, scroll_delay_ms)
        for data in raw_posts:
            candidate_hrefs = data.pop("candidate_hrefs", []) if isinstance(data, dict) else []
            if candidate_hrefs:
                if not data.get("post_url"):
                    data["post_url"] = select_best_post_url(candidate_hrefs)
                if not data.get("post_id"):
                    data["post_id"] = extract_post_id_from_urls(candidate_hrefs)

            data = ensure_required_fields(data, group_id, fill_value=MISSING_FIELD_VALUE)

            # Extract phone numbers from post content
            phone_numbers = []
            phone_patterns = [
                re.compile(r"\b(\d{10})\b"),  # 10-digit Indian format
                re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?)\d{3}[\s.-]?\d{4}"),  # US/International
                re.compile(r"\+\d{10,15}"),  # International with +
                re.compile(r"contact\s*(?:no|number)\s*[:.]?\s*([\d\s.-]+)", re.IGNORECASE),
            ]
            
            for field in (data.get("text", ""), data.get("raw_text", "")):
                if field:
                    for pattern in phone_patterns:
                        matches = pattern.findall(field)
                        if matches:
                            if isinstance(matches, list):
                                phone_numbers.extend([str(m).strip() for m in matches if m])
            
            # Remove duplicates, clean up
            phone_numbers = list({re.sub(r'\s+', '', p) for p in phone_numbers if p.strip()})
            data["phone_numbers"] = phone_numbers

            author = data.get("author") or ""
            text = data.get("text") or ""
            key = data.get("post_url") or f"{author}|{text}"
            if key and key in seen:
                continue
            if key:
                seen.add(key)
            results.append(data)
            if args.max_posts != MAX_POSTS_NO_LIMIT and len(results) >= args.max_posts:
                break

        context.close()
        browser.close()

    output = json.dumps({"count": len(results), "posts": results}, ensure_ascii=True, indent=2)
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
