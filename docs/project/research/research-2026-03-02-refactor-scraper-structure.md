# Research: Refactor Facebook Scraper into Modular Structure

**Date:** 2026-03-02

**Author:** AI Assistant

**Status:** In Progress

## Overview

Refactor the current `scrape_group.py` monolithic script into a clean, modular structure with separate modules for constants, utilities, types, and core logic. This will improve maintainability, testability, and code organization.

## Questions to Answer

1. What are the logical boundaries between constants, utilities, types, and core scraping logic?
2. How should we organize the phone number extraction logic?
3. What types/data structures should be explicitly defined?
4. How can we minimize code duplication between `fb_extract.py` and `scrape_group.py`?

## Scope

**Included:**
- Extract all constants into `constants.py`
- Create utility functions module `utils.py`
- Define explicit types in `types.py`
- Refactor `scrape_group.py` to use the new modules
- Maintain backward compatibility with existing CLI interface
- Keep all existing functionality intact

**Excluded:**
- Adding new features
- Changing the authentication mechanism
- Modifying the output format
- Adding tests (unless explicitly requested)

## Findings

### Current Structure Analysis

**scrape_group.py** (414 lines):
- Constants mixed with logic (lines 1-50)
- DOM extraction JavaScript generation (lines 52-200)
- Post loading and expansion logic (lines 202-300)
- CLI argument parsing and main execution (lines 302-414)
- Phone number extraction inline in main()

**fb_extract.py** (280 lines):
- Post ID extraction patterns and scoring
- URL normalization and selection
- Text cleaning utilities
- Author/timestamp validation
- Field normalization

### Proposed Module Structure

#### `constants.py`
- All configuration constants
- Default values
- Timeout values
- DOM traversal limits
- Browser settings
- Required field definitions

#### `types.py`
- `PostPayload` TypedDict
- `PostIdScore` class (move from fb_extract)
- `ScraperConfig` dataclass for CLI args
- Return types for extraction functions

#### `utils.py`
- Phone number extraction (regex patterns + extraction logic)
- DOM interaction helpers (expand_see_more, warm_posts)
- Browser setup utilities
- Feed ready detection

#### `scrape_group.py` (refactored)
- CLI argument parsing
- Main orchestration logic
- Minimal, clean entry point

#### `fb_extract.py` (keep as-is)
- Already well-structured
- Post ID/URL extraction
- Text cleaning
- Field normalization

## Options Considered

### Option A: Minimal Refactor (Keep Most Logic in scrape_group.py)

**Description:** Only extract constants and keep most logic in scrape_group.py

**Pros:**
- Minimal changes
- Less risk of breaking existing functionality
- Faster to implement

**Cons:**
- Doesn't significantly improve maintainability
- Still hard to test individual components
- Doesn't address code organization issues

### Option B: Full Modular Refactor (Recommended)

**Description:** Create constants.py, types.py, utils.py with clear separation of concerns

**Pros:**
- Clean separation of concerns
- Each module has a single responsibility
- Easier to test individual components
- Better code discoverability
- Follows Python best practices

**Cons:**
- More files to manage
- Requires careful import management
- Slightly more complex initial setup

### Option C: Single utils.py Module

**Description:** Combine constants, types, and utilities into one utils.py

**Pros:**
- Fewer files
- Simple import structure

**Cons:**
- Large utils.py becomes a dumping ground
- Harder to navigate
- Doesn't scale well

## Recommendations

**Recommend Option B: Full Modular Refactor**

Create the following structure:
```
facebook_playwright/
├── constants.py          # All constants
├── types.py              # Type definitions
├── utils.py              # Utility functions
├── fb_extract.py         # Keep as-is (already good)
├── scrape_group.py       # Refactored main script
└── docs/
    └── project/
        └── research/
            └── research-2026-03-02-refactor-scraper-structure.md
```

## Next Steps

- [ ] Create `constants.py` with all configuration values
- [ ] Create `types.py` with PostPayload, ScraperConfig, PostIdScore
- [ ] Create `utils.py` with phone extraction, DOM helpers, browser setup
- [ ] Refactor `scrape_group.py` to import from new modules
- [ ] Test that CLI still works with same arguments
- [ ] Verify output format is unchanged
- [ ] Update README.md if needed

## References

- Current codebase: `scrape_group.py`, `fb_extract.py`
- Python project structure best practices
- Separation of concerns principle
