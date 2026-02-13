---
title: Facebook Group JSON Extraction
description: Produce stable, non-null JSON output for group posts using Playwright
author: Codex (with user guidance)
---
# Feature: Facebook Group JSON Extraction

**Date:** 2026-02-13 (last updated 2026-02-13)

**Author:** Codex

**Status:** Draft

## Overview

Ensure we can reliably extract a full, formatted JSON payload for Facebook group posts
using Playwright (and/or playwright-cli), even with dynamic/obfuscated DOMs. The output
must be consistent and avoid nulls by using resilient selectors and fallbacks.

## Goals

- Produce a JSON payload for group posts with stable, non-null fields for each post.
- Use resilient DOM anchors (e.g., message nodes + parent traversal) and fallback
  strategies to derive missing fields.
- Provide a CLI-friendly workflow that maps to Playwright CLI tools.
- Add tests to validate extraction behavior on representative HTML fixtures.

## Non-Goals

- Building a full crawler or multi-group scheduler.
- Bypassing Facebook authentication or access controls.
- Using network-based GraphQL scraping (only DOM + Playwright for now).

## Background

Facebook group pages are highly dynamic: attributes appear/disappear and stable IDs
are limited. Direct selectors often fail or return nulls. We need a robust extraction
strategy that uses nearby anchors (message nodes, author links) and derives URLs/IDs
when explicit links are missing.

## Design

### Approach

- Anchor extraction to `div[data-ad-preview="message"]` when available.
- Walk upward to find a parent container with author/link/timestamp.
- Extract post URL from any permalink-like href in the container; normalize relative URLs.
- Derive `post_id` from permalink URL and synthesize group permalink if needed.
- When no permalink-like href exists, derive a deterministic post_id hash from
  author/text/timestamp and build a fallback URL to keep fields non-null.
- Expand “See more” and warm posts (scroll/hover) to force DOM hydration.
- Provide a cleanup step to remove Facebook boilerplate text from `raw_text`.

### Components

- `scrape_group.py` (core extraction + CLI)
- Test fixtures (static HTML snapshots) in `tests/fixtures/`
- Unit tests in `tests/` for:
  - URL normalization
  - post_id derivation
  - clean_text behavior
  - extraction against fixture DOM

### API Changes

- JSON output includes: `author`, `author_url`, `timestamp`, `post_id`, `post_url`,
  `text`, `raw_text`, `clean_text`.
- No new external API; CLI parameters documented in script usage.

## Implementation Plan

### Phase 1: Stabilize extraction and output

- [x] Add fixtures that represent typical group post DOMs (with/without permalinks).
- [x] Implement deterministic extraction in Python (pure helpers for normalization/cleanup).
- [x] Ensure no-null output by applying fallbacks (e.g., derived post_url, placeholder text).
- [x] Add tests for helper functions and fixture-based extraction.

### Phase 2: Integrate helpers into the scraper

- [x] Normalize candidate hrefs and choose best post URLs.
- [x] Wire helper normalization into scraper output (non-null fields).
- [x] Replace magic numbers with documented constants.

## Testing Strategy

- Unit tests for text cleanup, URL normalization, and ID extraction.
- Integration-style tests that load fixture HTML into Playwright (no network) and
  validate JSON output matches expected structure.

## Rollout Plan

- Run tests locally.
- Validate on the target Facebook group with saved auth state.
- Save a sample JSON payload for manual verification (not committed).

## Open Questions

- All output fields are mandatory and must be non-null.
- How many posts should “full page” mean (fixed count vs scroll-until-stable)?
- Should we drop `raw_text` from output once `clean_text` is stable?

## References

- User requirement: full formatted JSON for group posts using Playwright CLI.
- Example target group: https://www.facebook.com/groups/462667276465477
