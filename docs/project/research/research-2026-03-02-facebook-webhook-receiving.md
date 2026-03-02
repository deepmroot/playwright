---
title: Facebook Marketplace Message Receiving Research
description: Research on receiving messages from Facebook Marketplace
author: AI Research
---
# Research: Facebook Marketplace Message Receiving

**Date:** 2026-03-02

**Status:** Complete

## Overview

Research how to receive messages sent to us on Facebook Marketplace. Facebook Messenger Platform has official webhooks, but they require:
1. Facebook App approval
2. Page-based messaging (not personal account)
3. Business verification

For personal Marketplace messaging, we need alternative approaches.

## Key Findings

### Official Messenger Platform Webhooks

**Requirements:**
- Facebook App with Messenger permissions
- Facebook Page (not personal profile)
- Webhook URL (HTTPS, publicly accessible)
- App review and approval process
- Business verification for Marketplace

**How it works:**
1. Create Facebook App
2. Configure webhook URL
3. Subscribe to `messages` events
4. Receive POST requests when messages arrive
5. Verify webhook with challenge/response

**Limitations:**
- ❌ Only works for Facebook Pages
- ❌ Not available for personal Marketplace accounts
- ❌ Requires app approval (can take weeks)
- ❌ Business verification needed

### Alternative Approaches for Personal Accounts

**Option 1: Polling with Playwright (Recommended)**
- Periodically check for new messages
- Navigate to Facebook Messages/Messenger
- Scrape unread message count and content
- Store last seen message ID to detect new ones

**Pros:**
- ✅ Works with personal accounts
- ✅ No app approval needed
- ✅ Uses existing authenticated session
- ✅ Can access full message history

**Cons:**
- ❌ Not real-time (polling interval delay)
- ❌ More resource intensive
- ❌ Rate limits apply

**Option 2: Browser Extension / WebSocket**
- Keep browser session open
- Monitor DOM changes for new messages
- Use WebSocket to notify server

**Pros:**
- ✅ Near real-time
- ✅ Works with personal accounts

**Cons:**
- ❌ Requires browser to stay open
- ❌ More complex setup
- ❌ Less reliable

**Option 3: Email Notifications**
- Facebook sends email for new messages
- Parse emails to detect new messages
- Extract message content from email

**Pros:**
- ✅ Real-time notifications
- ✅ No polling needed

**Cons:**
- ❌ Requires email access
- ❌ Limited message content in emails
- ❌ User must have email notifications enabled

## Recommendation

**Use Polling with Playwright**

Implement a polling service that:
1. Runs every 30-60 seconds
2. Navigates to Facebook Messages
3. Checks for unread messages
4. Extracts message content and sender info
5. Stores in database
6. Triggers webhook to Convex

**Implementation Plan:**

```python
# api/message_receiver.py

async def poll_messages():
    """Poll for new messages."""
    # Navigate to messages
    await page.goto("https://www.facebook.com/messages")
    
    # Get unread conversations
    unread = await page.query_selector_all('[aria-label*="Unread"]')
    
    # For each unread conversation
    for conv in unread:
        # Click to open
        await conv.click()
        
        # Extract messages
        messages = await extract_messages(page)
        
        # Check if new (compare with last_seen_id)
        new_messages = filter_new_messages(messages)
        
        # Send to webhook
        for msg in new_messages:
            await send_to_webhook(msg)
```

**Polling Schedule:**
- Every 30 seconds during active hours
- Every 5 minutes during off-hours
- Configurable based on message volume

**Storage:**
- Store last_seen_message_id per conversation
- Track conversation_id → listing_id mapping
- Store message history for context

## Implementation Beads

Since official webhooks don't work for personal Marketplace accounts, we'll implement:

1. **Message polling service** - Check for new messages periodically
2. **Message extractor** - Parse message content from Facebook UI
3. **Webhook sender** - Send new messages to Convex
4. **Convex webhook handler** - Receive and store messages

## References

Content was rephrased for compliance with licensing restrictions.

1. [Meta Messenger Platform Webhooks](https://developers.facebook.com/docs/messenger-platform/webhooks) - Official webhook documentation
2. [Webhook Events Reference](https://developers.facebook.com/docs/messenger-platform/reference/webhook-events/) - Event types and payloads
3. [Polling vs Webhooks](https://hookdeck.com/webhooks/guides/when-to-use-webhooks) - When to use each approach

## Conclusion

For personal Facebook Marketplace accounts, official webhooks are not available. Polling with Playwright is the most practical solution, providing reliable message detection without requiring app approval or business verification.
