#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from textwrap import dedent

from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError

from constants import *
from fb_types import MarketplaceListing


def extract_marketplace_listings(page) -> list[MarketplaceListing]:
    """Extract marketplace listing data from current page."""
    script = dedent(
        """
        () => {
          const listings = [];
          const links = Array.from(document.querySelectorAll('a[href*="/marketplace/item/"]'));
          
          for (const link of links) {
            const href = link.getAttribute('href') || '';
            const match = href.match(/\\/marketplace\\/item\\/(\\d+)/);
            if (!match) continue;
            
            const listingId = match[1];
            
            // Get all text content from the link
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
        """
    )
    
    try:
        result = page.evaluate(script)
        return result if result else []
    except Exception as e:
        print(f"Error extracting listings: {e}")
        return []


def extract_listing_detail(page) -> MarketplaceListing | None:
    """Extract detailed listing information from detail page."""
    script = dedent(
        """
        () => {
          const url = window.location.href;
          const match = url.match(/\\/marketplace\\/item\\/(\\d+)/);
          if (!match) return null;
          
          const listingId = match[1];
          
          const h1 = document.querySelector('h1');
          const title = h1 ? h1.textContent.trim() : '';
          
          const generics = Array.from(document.querySelectorAll('generic, div, span'));
          let price = '';
          let location = '';
          let description = '';
          let condition = '';
          let postedDate = '';
          
          for (const el of generics) {
            const text = (el.textContent || '').trim();
            if (text.startsWith('₫') && !price) {
              price = text;
            } else if (text.includes('Vietnam') || text.includes('City')) {
              location = text;
            } else if (text.includes('Condition')) {
              const next = el.nextElementSibling;
              if (next) condition = next.textContent.trim();
            } else if (text.startsWith('Listed') && text.includes('ago')) {
              postedDate = text;
            }
          }
          
          const detailsHeading = Array.from(document.querySelectorAll('h2'))
            .find(h => h.textContent.includes('Details'));
          if (detailsHeading) {
            const parent = detailsHeading.closest('generic, div');
            if (parent) {
              const textEls = Array.from(parent.querySelectorAll('generic, div, span'));
              const texts = textEls.map(el => el.textContent.trim()).filter(t => t && t.length > 20);
              if (texts.length > 0) {
                description = texts[0];
              }
            }
          }
          
          const sellerLink = document.querySelector('a[href*="/marketplace/profile/"]');
          const sellerName = sellerLink ? sellerLink.textContent.trim() : '';
          const sellerProfileUrl = sellerLink ? sellerLink.getAttribute('href') : '';
          
          const images = Array.from(document.querySelectorAll('img[alt*="Product photo"]'))
            .map(img => img.src || img.getAttribute('src'))
            .filter(src => src);
          
          return {
            listing_id: listingId,
            title: title,
            price: price,
            location: location,
            listing_url: url,
            image_url: images[0] || '',
            images: images,
            seller_name: sellerName,
            seller_profile_url: sellerProfileUrl ? `https://www.facebook.com${sellerProfileUrl}` : '',
            description: description,
            condition: condition,
            posted_date: postedDate,
            category: ''
          };
        }
        """
    )
    
    try:
        result = page.evaluate(script)
        return result
    except Exception as e:
        print(f"Error extracting detail: {e}")
        return None


def scrape_marketplace(
    url: str,
    max_listings: int = 20,
    storage_path: Path = DEFAULT_STORAGE_PATH,
    headless: bool = True,
    timeout: int = 30000
) -> list[MarketplaceListing]:
    """Scrape Facebook Marketplace listings."""
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        
        if storage_path.exists():
            context = browser.new_context(storage_state=str(storage_path))
        else:
            context = browser.new_context()
        
        page = context.new_page()
        page.set_default_timeout(timeout)
        
        try:
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            
            # Scroll to load more listings
            for _ in range(3):
                page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                page.wait_for_timeout(2000)
            
            listings = extract_marketplace_listings(page)
            
            return listings[:max_listings]
            
        except PlaywrightTimeoutError:
            print(f"Timeout loading {url}")
            return []
        finally:
            context.close()
            browser.close()


def scrape_listing_detail(
    listing_id: str,
    storage_path: Path = DEFAULT_STORAGE_PATH,
    headless: bool = True,
    timeout: int = 30000
) -> MarketplaceListing | None:
    """Scrape detailed information for a specific listing."""
    
    url = f"https://www.facebook.com/marketplace/item/{listing_id}/"
    
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=headless)
        
        if storage_path.exists():
            context = browser.new_context(storage_state=str(storage_path))
        else:
            context = browser.new_context()
        
        page = context.new_page()
        page.set_default_timeout(timeout)
        
        try:
            page.goto(url, wait_until="domcontentloaded")
            page.wait_for_timeout(3000)
            
            detail = extract_listing_detail(page)
            return detail
            
        except PlaywrightTimeoutError:
            print(f"Timeout loading {url}")
            return None
        finally:
            context.close()
            browser.close()


def main():
    parser = argparse.ArgumentParser(description="Scrape Facebook Marketplace listings")
    parser.add_argument("url", help="Marketplace URL to scrape")
    parser.add_argument("--max-listings", type=int, default=20, help="Max listings to extract")
    parser.add_argument("--detail", action="store_true", help="Scrape listing detail (url should be listing ID)")
    parser.add_argument("--storage", type=Path, default=DEFAULT_STORAGE_PATH, help="Auth storage path")
    parser.add_argument("--headless", action="store_true", help="Run in headless mode")
    parser.add_argument("--output", type=Path, help="Output JSON file")
    
    args = parser.parse_args()
    
    if args.detail:
        listing = scrape_listing_detail(args.url, args.storage, args.headless)
        result = [listing] if listing else []
    else:
        result = scrape_marketplace(args.url, args.max_listings, args.storage, args.headless)
    
    output = json.dumps(result, ensure_ascii=False, indent=2)
    
    if args.output:
        args.output.write_text(output)
        print(f"Saved {len(result)} listing(s) to {args.output}")
    else:
        print(output)


if __name__ == "__main__":
    main()
