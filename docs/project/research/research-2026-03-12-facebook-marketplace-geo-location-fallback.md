# Research: Facebook Marketplace Geo-Location Fallback and UI-Driven Location Selection

**Date:** 2026-03-12 (last updated 2026-03-12)

**Author:** AI Assistant

**Status:** Complete

## Overview

We are investigating why Facebook Marketplace searches sometimes return results from the wrong geography even when the requested search URL includes a target location such as London or Bromley. The immediate production problem is that location-sensitive searches can silently fall back to the account's stored Marketplace location, producing incorrect results while still appearing superficially successful.

This matters because workflow users expect the real requested location to be honored. If the backend silently scrapes fallback results, downstream workflows will act on the wrong market.

## Questions to Answer

1. When does Facebook honor a location slug in the Marketplace URL, and when does it silently fall back?
2. Is the wrong-location issue caused by auth/session state or by URL/location resolution behavior?
3. What is the most reliable implementation path for suburb/borough-level searches such as Bromley in South London?

## Scope

**Included:**
- Live Playwright CLI validation using authenticated Marketplace session
- URL and final-location behavior for valid vs invalid Marketplace location slugs
- Recommendations for durable backend behavior
- Input-validation and fallback-detection requirements

**Excluded:**
- Full Marketplace extraction rewrite
- Messaging flow updates
- Location autocomplete reverse engineering beyond the immediate UI strategy recommendation

## Findings

### Live Marketplace Behavior with a Valid London Slug

Using Playwright CLI with authenticated state:
- Loaded `https://www.facebook.com/marketplace/london/search?query=bike`
- Facebook kept the page on the London URL
- The Marketplace filter UI showed `London, United Kingdom · Within 9 km`
- The visible results were real London listings, including bikes priced at £30 and £40

This proves the authenticated session can search the correct UK geography when the location slug is valid.

### Live Marketplace Behavior with an Invalid/Unrecognized Bromley Slug

Using Playwright CLI with authenticated state:
- Loaded `https://www.facebook.com/marketplace/bromley/search?query=bike`
- Facebook rewrote the page to `https://www.facebook.com/marketplace/category/search/?query=bike`
- The Marketplace filter UI showed `Ho Chi Minh City, Vietnam · Within 9 km`
- The visible results were Ho Chi Minh listings, not UK listings

This proves the wrong-location issue is reproducible and caused by Facebook fallback behavior when the requested location slug is not recognized.

### Price and Sort Parameters Are Not the Root Cause

Using Playwright CLI:
- Loaded `https://www.facebook.com/marketplace/london/search?query=bike&maxPrice=31&sortBy=price_ascend`
- Facebook kept the page on the London URL
- The UI still showed `London, United Kingdom`

So the wrong-location behavior is not caused by price/sort parameters.

### Root Cause

The issue is not authentication.

The issue is that the backend assumes arbitrary user-supplied locations can be converted directly into Marketplace URL slugs. When Facebook does not recognize that slug, it silently falls back to generic Marketplace category search, which then uses the account's stored Marketplace location.

### Operational Consequence

If the backend only checks that a page loaded and listings were extracted, it can return geographically wrong results without surfacing an error.

That makes location-sensitive workflows unreliable.

## Options Considered

### Option A: Continue using URL slug construction only

**Description:** Keep building URLs as `/marketplace/{location}/search?...` and scrape whatever loads.

**Pros:**
- Simple implementation
- Lowest code churn

**Cons:**
- Silent geographic fallback remains possible
- Borough/suburb searches remain unreliable
- Produces wrong user-facing results without warning

### Option B: Validate final URL and rendered location after navigation

**Description:** Keep URL-based navigation but explicitly verify the final page location before scraping.

**Pros:**
- Catches silent fallback
- Small, safe change to backend behavior
- Prevents returning misleading results

**Cons:**
- Does not solve unsupported suburb/borough targeting by itself
- Still depends on valid Facebook-recognized slugs

### Option C: Use UI-driven location selection when URL slug is missing/invalid

**Description:** Use Playwright to open Marketplace search, click the location filter, type a user-provided location, select Facebook's UI suggestion, then scrape.

**Pros:**
- Most robust for non-slug locations like Bromley
- Uses Facebook's own location-selection mechanism
- Best match for real user search intent

**Cons:**
- More implementation complexity
- Requires selector hardening for location picker UI

### Option D: Hybrid validation + UI fallback (Recommended)

**Description:** First try URL-based navigation. Validate final rendered location. If mismatch/fallback occurs, either raise an explicit error or use UI-driven location selection.

**Pros:**
- Safe and incremental
- Prevents silent wrong-geo scraping
- Supports future Bromley-style searches correctly

**Cons:**
- Slightly more code than validation-only

## Recommendations

Recommend **Option D**.

Implementation should:
1. Navigate to Marketplace search URL using the requested location slug when provided.
2. Inspect the final URL after navigation.
3. Inspect the rendered Marketplace location filter text.
4. If the page falls back to generic category search or the rendered location does not match expectations, do not silently scrape.
5. Add a UI-driven location selection path for locations that are not safe to represent as URL slugs.

## Next Steps

- [x] Validate live London behavior
- [x] Validate live Bromley fallback behavior
- [x] Confirm auth is not the root cause
- [ ] Add backend location validation before scrape
- [ ] Add structured location-mismatch error handling
- [ ] Add UI-driven location selection fallback for unsupported slugs
- [ ] Test via Dockerized service restart
- [ ] Re-test London and Bromley searches end-to-end

## References

- `docs/project/research/research-2026-03-12-facebook-auth-session-capture.md`
- `docs/project/research/research-2026-03-02-facebook-marketplace-scraper.md`
- `api/scraper.py`
- `api/main.py`
