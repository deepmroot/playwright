---
title: Facebook Automation Anti-Detection Techniques
description: Research on avoiding bot detection and account bans in Facebook automation
author: AI Research
---
# Research: Facebook Automation Anti-Detection

**Date:** 2026-03-02

**Status:** Complete

## Overview

Facebook uses sophisticated behavior-based detection to identify automated activity. This research documents techniques to make Playwright automation appear human-like and avoid account bans when sending messages on Facebook Marketplace.

## Key Findings

### 1. Detection Mechanisms

Facebook tracks multiple behavioral signals:
- **Mouse movements**: Straight-line cursor paths indicate bots
- **Click patterns**: Clicking exact same coordinates repeatedly
- **Typing speed**: Instant text input without keypress events
- **Scroll behavior**: Perfect incremental scrolling
- **Timing patterns**: Actions at exact intervals
- **Action frequency**: Too many actions too quickly

### 2. Randomization Techniques

**Random Delays (Critical)**
```python
import random
import asyncio

# Between actions
await asyncio.sleep(random.uniform(1.5, 4.0))

# Before clicking
await asyncio.sleep(random.uniform(0.3, 0.8))

# After page load
await asyncio.sleep(random.uniform(2.0, 5.0))
```

**Random Mouse Movements**
```python
import random

async def random_mouse_move(page):
    """Move mouse to random position"""
    viewport = page.viewport_size
    x = random.randint(0, viewport['width'])
    y = random.randint(0, viewport['height'])
    await page.mouse.move(x, y)
```

**Random Click Position**
```python
async def click_with_offset(element):
    """Click at random position within element bounds"""
    box = await element.bounding_box()
    x = box['x'] + random.uniform(5, box['width'] - 5)
    y = box['y'] + random.uniform(5, box['height'] - 5)
    await page.mouse.click(x, y)
```

**Human-like Typing**
```python
# Use press_sequentially with random delays
await textarea.press_sequentially(
    "Your message here",
    delay=random.randint(50, 150)  # ms between keystrokes
)
```

**Random Scrolling**
```python
async def random_scroll(page):
    """Scroll random amount"""
    scroll_amount = random.randint(100, 500)
    await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
    await asyncio.sleep(random.uniform(0.5, 1.5))
```

### 3. Timing Patterns

**Action Delays (Recommended)**
- Between page navigation: 2-5 seconds
- Before clicking button: 0.3-0.8 seconds
- After dialog opens: 1-3 seconds
- Between typing and sending: 0.5-2 seconds
- Between messages to different sellers: 30-120 seconds

**Daily Limits (Conservative)**
- Messages sent: 20-30 per day maximum
- Avoid sending more than 5 messages per hour
- Spread activity across different times of day
- Take breaks (no activity for 1-2 hours)

### 4. Playwright-Specific Techniques

**Use Authenticated Context (Not Headless)**
```python
# Use saved session (already doing this)
context = await browser.new_context(
    storage_state=".profiles/facebook/auth.json"
)
```

**Simulate Human Behavior Before Action**
```python
async def human_like_action(page, action_fn):
    """Wrap action with human-like behavior"""
    # Random mouse movement
    await random_mouse_move(page)
    await asyncio.sleep(random.uniform(0.2, 0.5))
    
    # Random small scroll
    if random.random() > 0.5:
        await page.evaluate(f"window.scrollBy(0, {random.randint(-50, 50)})")
    
    await asyncio.sleep(random.uniform(0.3, 0.8))
    
    # Perform actual action
    await action_fn()
```

**Avoid Instant Actions**
```python
# BAD: Instant sequence
await button.click()
await textarea.fill("message")
await send_btn.click()

# GOOD: Human-like sequence
await asyncio.sleep(random.uniform(0.5, 1.2))
await button.click()
await asyncio.sleep(random.uniform(1.5, 3.0))
await textarea.press_sequentially("message", delay=random.randint(50, 150))
await asyncio.sleep(random.uniform(0.8, 2.0))
await send_btn.click()
```

### 5. Best Practices from Community

**From BlackHatWorld/Automation Forums:**
- Add real human-like delays between all actions
- Scroll pages randomly before interacting
- Use full browser profile swaps for different sessions
- Rotate timing patterns (don't use same delays every time)
- Limit actions per session (5-10 messages max per session)
- Take random breaks during automation

**Warning Signs to Avoid:**
- Sending messages at exact intervals (e.g., every 60 seconds)
- Clicking exact same pixel coordinates
- Typing at constant speed
- No mouse movement between actions
- Too many actions in short time window

## Implementation Recommendations

### Constants for Randomization

```python
# api/constants.py additions

# Delay ranges (seconds)
DELAY_AFTER_PAGE_LOAD = (2.0, 5.0)
DELAY_BEFORE_CLICK = (0.3, 0.8)
DELAY_AFTER_DIALOG_OPEN = (1.0, 3.0)
DELAY_BEFORE_SEND = (0.5, 2.0)
DELAY_BETWEEN_MESSAGES = (30.0, 120.0)

# Typing speed (milliseconds between keystrokes)
TYPING_DELAY_MIN = 50
TYPING_DELAY_MAX = 150

# Scroll amounts (pixels)
SCROLL_AMOUNT_MIN = 100
SCROLL_AMOUNT_MAX = 500

# Daily limits
MAX_MESSAGES_PER_DAY = 30
MAX_MESSAGES_PER_HOUR = 5
```

### Utility Functions Needed

```python
# api/utils.py additions

async def random_delay(min_sec: float, max_sec: float):
    """Sleep for random duration"""
    await asyncio.sleep(random.uniform(min_sec, max_sec))

async def random_mouse_movement(page: Page):
    """Move mouse to random position"""
    
async def human_like_click(page: Page, selector: str):
    """Click with random offset and delays"""
    
async def human_like_typing(element, text: str):
    """Type with random delays between keystrokes"""
    
async def random_scroll(page: Page):
    """Scroll random amount"""
```

## References

Content was rephrased for compliance with licensing restrictions.

1. [AgentQL - User-like behavior](https://docs.agentql.com/avoiding-bot-detection/user-like-behavior) - Randomization techniques for mouse, clicks, scrolling
2. [Scrapeless - Avoid Bot Detection With Playwright](https://browserless.scrapeless.com/en/blog/avoid-bot-detection) - Playwright stealth techniques
3. [Round Proxies - Human Typing in Playwright](https://roundproxies.com/blog/human-typing-playwright/) - Natural keyboard input simulation
4. BlackHatWorld forums - Community insights on Facebook automation (multiple threads)
5. [Castle.io - Anti-detect frameworks](https://blog.castle.io/from-puppeteer-stealth-to-nodriver-how-anti-detect-frameworks-evolved-to-evade-bot-detection/) - Evolution of detection evasion

## Next Steps

1. Create beads for implementing randomization utilities
2. Add human-like behavior wrappers to messaging flow
3. Implement rate limiting and daily quotas
4. Test with conservative limits first
5. Monitor for any "automated behavior" warnings
