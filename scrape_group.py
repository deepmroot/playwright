#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from textwrap import dedent

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from fb_extract import ensure_required_fields, extract_post_id_from_urls, extract_structured_lead_fields, select_best_post_url, PostIdScore
from constants import *
from fb_types import PostPayload
from utils import FEED_READY_SCRIPT, extract_phone_numbers, expand_see_more, warm_posts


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
            const visibleTimeLink = Array.from(root.querySelectorAll('a[href]'))
              .find(a => isPostHref(a.getAttribute('href') || '') && isTimestampLabel(a.innerText || a.textContent || ''));
            if (visibleTimeLink) {{
              const t = (visibleTimeLink.innerText || visibleTimeLink.textContent || '').trim();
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
            const looksLikeUrlText = (value) => /https?:\/\//i.test(value || '') || /wa\.me\//i.test(value || '') || /www\./i.test(value || '') || /\.(com|net|org|io|co|in|biz)\b/i.test(value || '');
            const isFacebookNativeHref = (href) => !!href && (href.startsWith('/') || href.includes('facebook.com'));
            const isExternalOrRedirectHref = (href) => !!href && (href.includes('l.facebook.com') || href.includes('/l.php') || (!href.startsWith('/') && !href.includes('facebook.com')));
            const headingCandidates = Array.from(root.querySelectorAll('h1, h2, h3, h4, [role="heading"]'))
              .map(node => normalizeText(node.textContent || node.innerText))
              .filter(text => text && !looksLikeUrlText(text) && !isTimestampLabel(text));
            const headingName = headingCandidates[0] || null;

            const anchors = Array.from(root.querySelectorAll('a[role="link"][href], a[href]'))
              .filter(a => normalizeText(a.innerText || a.textContent));
            const isProfileHref = (href) =>
              isFacebookNativeHref(href) && (
                href.includes('/user/') ||
                href.includes('profile.php') ||
                href.includes('/people/')
              );
            const preferred = anchors.filter(a => isProfileHref(a.getAttribute('href') || ''));
            const filtered = anchors.filter(a => {{
              const href = a.getAttribute('href') || '';
              const text = normalizeText(a.textContent || a.innerText);
              return !isExternalOrRedirectHref(href) &&
                     !looksLikeUrlText(text) &&
                     !href.includes('/posts/') &&
                     !href.includes('/permalink/') &&
                     !href.includes('story_fbid=') &&
                     !href.includes('/photo') &&
                     !href.includes('/stories/') &&
                     !href.includes('/hashtag/');
            }});
            const target = preferred[0] || filtered[0] || null;
            const targetName = target ? normalizeText(target.textContent || target.innerText) : null;
            const name = headingName || targetName;
            const url = target ? target.getAttribute('href') : null;
            return {{ name: name || null, url: url || null }};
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

            data["phone_numbers"] = extract_phone_numbers(data.get("text"), data.get("raw_text"))
            data.update(extract_structured_lead_fields(data))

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

    output = json.dumps({"count": len(results), "posts": results}, ensure_ascii=False, indent=2)
    if args.out:
        args.out.write_text(output, encoding="utf-8")
    else:
        print(output)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
