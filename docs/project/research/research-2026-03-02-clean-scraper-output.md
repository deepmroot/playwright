# Research: Clean Up Scraper Output - Unicode and Text Issues

**Date:** 2026-03-02

**Author:** AI Assistant

**Status:** In Progress

## Overview

The scraper output contains garbled text with unicode escape sequences (`\u00a0`, `\u200e`) and malformed newlines (`.\n`). We need to clean up the extracted text to make it readable and properly formatted.

## Questions to Answer

1. Why are unicode escape sequences appearing in the output?
2. Why is author extraction picking up garbled text?
3. Why are newlines not being properly handled?
4. What text cleaning should happen before output?

## Scope

**Included:**
- Analyze current output issues
- Identify where unicode/newline issues originate
- Implement proper text cleaning
- Fix author extraction to avoid garbled text
- Ensure clean, readable JSON output

**Excluded:**
- Changing the scraping logic
- Modifying the DOM extraction approach
- Adding new fields

## Findings

### Issue Analysis from Sample Output

**Issue 1: Unicode Escape Sequences**
```
"\\u00a0 \\u00b7 FollowdnsStoerpo0ifhci6g1ih9l4g"
"\\u200eGujranwala - \\u06af\\u0648\\u062c\\u0631\\u0627\\u0646\\u0648\\u0627\\u0644\\u06c1\\u200e"
```
- `\u00a0` = non-breaking space
- `\u200e` = left-to-right mark
- `\u06af` etc = Arabic/Urdu characters
- These are being escaped in JSON output instead of rendered

**Issue 2: Garbled Author Text**
```
"author": "lsIqUZEj.comSourcingour Own Water Purifier's Pump Domestic & Commercial RO System's Pump Available..."
```
- Author field contains entire post content
- Should be just a name
- `is_garbled_author()` not catching this

**Issue 3: Garbled Timestamp**
```
"timestamp": "our Own Water Purifier's PumpDomestic & Commercial RO System's Pump Available..."
```
- Timestamp contains post content
- Should be a date/time string

**Issue 4: Raw Text Contains Noise**
```
"raw_text": "...dnsStoerpo0ifhci6g1i\\u00a09l4gouMl3h9f00Lg1nerm42rhcm810e615iagc5..."
```
- Random character sequences from Facebook's internal tracking
- Should be filtered out

### Root Causes

1. **JSON encoding**: Using `ensure_ascii=True` converts unicode to escape sequences
2. **Author extraction**: DOM selector picking wrong elements or too much content
3. **Text cleaning**: `clean_text()` not removing Facebook tracking strings
4. **Timestamp extraction**: Fallback logic picking wrong elements

### Proposed Solutions

#### Solution 1: Fix JSON Encoding
Change `ensure_ascii=True` to `ensure_ascii=False` to render unicode properly

#### Solution 2: Improve Author Validation
Enhance `is_garbled_author()` to detect:
- Authors longer than reasonable name length (e.g., > 100 chars)
- Authors containing URLs (.com, .net)
- Authors with "Contact No." or similar business text

#### Solution 3: Enhanced Text Cleaning
Add patterns to `clean_text()` to remove:
- Facebook tracking strings (pattern: `dnsStoerpo0ifhci6g1i...`)
- Non-breaking spaces and directional marks
- Repeated special characters

#### Solution 4: Better Timestamp Validation
Improve `is_garbled_timestamp()` to reject:
- Timestamps longer than reasonable (e.g., > 50 chars)
- Timestamps containing business keywords

## Options Considered

### Option A: Minimal Fix (JSON encoding only)

**Description:** Just change `ensure_ascii=False`

**Pros:**
- Quick fix
- Renders unicode properly

**Cons:**
- Doesn't fix garbled author/timestamp
- Doesn't remove tracking noise

### Option B: Comprehensive Cleaning (Recommended)

**Description:** Fix JSON encoding + improve validation + enhance text cleaning

**Pros:**
- Addresses all issues
- Clean, readable output
- Better data quality

**Cons:**
- More changes required
- Need to test edge cases

### Option C: Post-Processing Filter

**Description:** Add a final cleanup pass after extraction

**Pros:**
- Doesn't touch extraction logic
- Easy to add more filters

**Cons:**
- Adds extra processing step
- Might miss context-specific issues

## Recommendations

**Recommend Option B: Comprehensive Cleaning**

Implement in this order:
1. Change JSON encoding to `ensure_ascii=False`
2. Enhance `is_garbled_author()` with length and content checks
3. Enhance `is_garbled_timestamp()` with length checks
4. Add Facebook tracking string removal to `clean_text()`
5. Add unicode normalization (convert special spaces to regular spaces)

## Next Steps

- [ ] Update `scrape_group.py` JSON output to use `ensure_ascii=False`
- [ ] Enhance `is_garbled_author()` in `fb_extract.py` with length/URL checks
- [ ] Enhance `is_garbled_timestamp()` in `fb_extract.py` with length checks
- [ ] Add tracking string removal patterns to `clean_text()` in `fb_extract.py`
- [ ] Add unicode normalization helper function
- [ ] Test with sample output to verify improvements

## References

- Current output sample showing issues
- `fb_extract.py` - text cleaning functions
- `scrape_group.py` - JSON output generation
