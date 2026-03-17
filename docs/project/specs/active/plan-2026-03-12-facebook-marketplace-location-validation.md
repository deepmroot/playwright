# Feature: Facebook Marketplace Location Validation and UI Fallback

**Date:** 2026-03-12 (last updated 2026-03-12)

**Author:** AI Assistant

**Status:** Draft

## Overview

Add durable location validation to Facebook Marketplace scraping so location-sensitive searches do not silently fall back to the account's default Marketplace region. When a requested location slug is invalid or unsupported, the scraper must detect that fallback and either fail clearly or use UI-driven location selection.

## Goals

- Prevent silent wrong-geo Marketplace search results
- Ensure the scraper validates final rendered location before returning listings
- Support a future-safe path for non-slug locations like Bromley
- Keep the auth/session flow compatible with the validated workspace auth changes already implemented

## Non-Goals

- Full Marketplace DOM extraction redesign
- Messaging token work
- Generalized geocoding service integration

## Background

Live Playwright validation showed:
- `marketplace/london/search?...` renders correct London results
- `marketplace/bromley/search?...` is rewritten by Facebook to generic category search
- the generic page falls back to the account's stored Marketplace location (`Ho Chi Minh City, Vietnam`)

Therefore the scraper cannot assume arbitrary location strings are valid Marketplace slugs.

## Design

### Approach

Implement a hybrid approach:
1. Continue supporting URL-based Marketplace search for known-valid slugs.
2. After navigation, validate the final URL and rendered Marketplace location filter text.
3. If fallback is detected, return a structured location mismatch error rather than scraping incorrect results.
4. Add a UI-driven location selection fallback path for locations that cannot reliably be expressed as URL slugs.

### Components

- `api/scraper.py`
  - add location validation helpers
  - add optional UI-based location picker flow
  - fail on detected location mismatch
- `api/types.py`
  - extend response shape if needed for structured location mismatch details
- `api/main.py`
  - preserve clear API error handling for location mismatch
- tests / manual validation
  - London success case
  - Bromley mismatch/fallback case
  - post-change Docker rebuild and re-test

### API Changes

Potential change:
- return structured error details when Marketplace location mismatch is detected

Example shape:
- requested location
- final URL
- rendered Marketplace location text
- mismatch/fallback reason

## Implementation Plan

### Phase 1: Location validation and explicit fallback detection

- [ ] Add helper to read Marketplace location filter text from the page
- [ ] Add helper to detect final URL fallback to generic category search
- [ ] Validate rendered location before scraping listings
- [ ] Return explicit location mismatch/fallback error instead of wrong listings

### Phase 2: UI-driven location selection fallback

- [ ] Implement Playwright flow to click Marketplace location filter
- [ ] Type requested location and select Facebook suggestion
- [ ] Re-validate rendered location after UI selection
- [ ] Use the validated location page for scraping

## Testing Strategy

- Manual Playwright CLI verification of London search
- Manual Playwright CLI verification of Bromley fallback behavior
- API curl tests for London success
- API curl tests for Bromley mismatch behavior
- Docker rebuild/restart after implementation
- Repeat end-to-end tests against restarted container

## Rollout Plan

- Implement in Facebook service repo
- Rebuild Docker image and restart `facebook-api` and `nginx`
- Verify health endpoint
- Run live Marketplace searches for London and Bromley
- Confirm no silent Ho Chi Minh fallback is returned for UK searches

## Open Questions

- Should unsupported locations fail immediately, or always attempt UI fallback first?
- Should we maintain an allowlist of known-valid Marketplace slugs?

## References

- `research-2026-03-12-facebook-marketplace-geo-location-fallback.md`
- `research-2026-03-12-facebook-auth-session-capture.md`
- `api/scraper.py`
- `api/main.py`
