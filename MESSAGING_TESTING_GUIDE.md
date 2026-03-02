# Facebook Messaging API - Testing Guide

## Overview

The Messaging endpoint allows you to send messages to marketplace sellers via **Facebook's GraphQL API** (not browser automation).

**Endpoint:** `POST /api/messaging/send`

## Prerequisites

1. ✅ API server running on **http://localhost:8888**
2. ✅ Valid authenticated session (`.profiles/facebook/auth.json`)
3. ✅ Postman Desktop Agent (not Cloud Agent)

## Quick Start

### Test with Postman (Easiest)

1. **Import Updated Collection**
   - Import the updated `Postman_Collection.json`
   - Go to **💬 Messaging (GraphQL)** folder

2. **Update Listing URL** 
   - Find a real Facebook Marketplace listing
   - Get the URL: `https://www.facebook.com/marketplace/item/LISTING_ID/`
   - Replace in the request body

3. **Send Request**
   - Select: **Send Message - Simple**
   - Click **Send** button
   - Check response

### Test with cURL

```bash
# Simple message
curl -X POST "http://localhost:8888/api/messaging/send?session_id=default" \
  -H "Content-Type: application/json" \
  -d '{
    "listing_url": "https://www.facebook.com/marketplace/item/1234567890/",
    "message": "Hi, is this still available?"
  }'

# With offer
curl -X POST "http://localhost:8888/api/messaging/send?session_id=default" \
  -H "Content-Type: application/json" \
  -d '{
    "listing_url": "https://www.facebook.com/marketplace/item/1234567890/",
    "message": "I can offer $150 for this item"
  }'
```

## Request Format

### Parameters

| Parameter | Type | Required | Location | Description |
|-----------|------|----------|----------|-------------|
| `session_id` | string | Yes | Query string | Which auth session to use (default: "default") |
| `listing_url` | string | Yes | Body JSON | Full marketplace item URL |
| `message` | string | Yes | Body JSON | Message text to send |

### Example Requests

**Request 1: Simple Inquiry**
```json
{
  "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
  "message": "Hi, is this still available?"
}
```

**Request 2: With Price Offer**
```json
{
  "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
  "message": "Can you do ₫750,000? I'm interested in buying it."
}
```

**Request 3: Detailed Inquiry**
```json
{
  "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
  "message": "What's the condition? Can you send more photos? When can I pick it up?"
}
```

**Request 4: Different Session**
```bash
# Using a different authenticated session
curl -X POST "http://localhost:8888/api/messaging/send?session_id=workspace-john" \
  -H "Content-Type: application/json" \
  -d '{
    "listing_url": "https://www.facebook.com/marketplace/item/1234567890/",
    "message": "Interested!"
  }'
```

## Expected Responses

### Success (200)
```json
{
  "success": true,
  "message_id": "mid.abc123xyz789",
  "timestamp": "2026-03-02T14:27:00.123456",
  "details": {
    "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
    "message_length": 23,
    "recipient_name": "Seller Name"
  }
}
```

### Error - Invalid Listing (400)
```json
{
  "success": false,
  "error": "Invalid marketplace listing URL",
  "details": "Could not extract listing ID from URL"
}
```

### Error - Message Too Long (400)
```json
{
  "success": false,
  "error": "Message too long",
  "details": "Maximum 4096 characters allowed"
}
```

### Error - Session Invalid (401)
```json
{
  "success": false,
  "error": "Invalid or expired session",
  "details": "Session 'default' not found or authentication expired"
}
```

### Error - Server Error (500)
```json
{
  "success": false,
  "error": "Failed to send message",
  "details": "GraphQL request failed: [GraphQL error details]"
}
```

## How to Find Listing URLs

### Method 1: Browse Facebook Marketplace
1. Go to https://www.facebook.com/marketplace
2. Find an item you like
3. Click on it to open details
4. Copy URL from address bar
5. Format: `https://www.facebook.com/marketplace/item/ITEM_ID/`

### Method 2: Use the Search Endpoint
```bash
curl "http://localhost:8888/api/search/marketplace?query=iphone&max_results=5"
```

Response will include listing URLs:
```json
{
  "listings": [
    {
      "id": "1666159398082051",
      "url": "https://www.facebook.com/marketplace/item/1666159398082051/",
      "title": "iPhone 13",
      "price": 650
    }
  ]
}
```

## Testing Checklist

- [ ] API server running on port 8888
- [ ] Postman Desktop Agent selected (not Cloud)
- [ ] Valid listing URL (not placeholder)
- [ ] Message text is not empty
- [ ] Session ID exists and is authenticated
- [ ] Try simple message first ("Hi, is this available?")
- [ ] Check API server logs for errors
- [ ] Verify message appears in Facebook Messenger for seller

## Common Issues & Solutions

### "Cloud Agent cannot reach localhost"
**Solution:** Switch to Postman Desktop Agent
- Top right of Postman → Select **Desktop Agent**

### "Session not found"
**Solution:** Create/verify auth session
```bash
python save_fb_auth.py
```
Then check session exists:
```bash
curl "http://localhost:8888/api/sessions"
```

### "Invalid marketplace listing URL"
**Solution:** Verify URL format
- ✅ Correct: `https://www.facebook.com/marketplace/item/1666159398082051/`
- ❌ Wrong: `facebook.com/marketplace/item/123`
- ❌ Wrong: `https://www.facebook.com/marketplace/` (no item ID)

### "GraphQL request failed"
**Solution:** 
- Check network logs in browser console
- Verify authenticated session is still valid (sessions expire after ~30 days)
- Try re-authenticating with `python save_fb_auth.py`

### Message sent but seller doesn't see it
**Possible causes:**
- Seller has messaging disabled
- Account is new/limited
- Facebook blocking automated messages (rate limiting)
- Message filtered to "Other" folder

## Advanced Testing

### Rate Limiting Test
```bash
# Send multiple messages quickly
for i in {1..5}; do
  curl -X POST "http://localhost:8888/api/messaging/send?session_id=default" \
    -H "Content-Type: application/json" \
    -d "{\"listing_url\": \"https://www.facebook.com/marketplace/item/1666159398082051/\", \"message\": \"Test $i\"}"
  sleep 1
done
```

### Different Message Types
```bash
# Short message
{"listing_url": "...", "message": "Hi!"}

# With emojis
{"listing_url": "...", "message": "Hi! 👋 Is this available? 😊"}

# With special characters
{"listing_url": "...", "message": "Hi! Price: €150, still interested?"}

# Multi-line
{"listing_url": "...", "message": "Hi!\n\nI'm interested. Can you:\n- Send more photos?\n- Lower the price?"}
```

### Test Different Sessions
```bash
# Create second session
python save_fb_auth.py --session-id workspace-2

# Send message from it
curl -X POST "http://localhost:8888/api/messaging/send?session_id=workspace-2" \
  -H "Content-Type: application/json" \
  -d '{"listing_url": "...", "message": "Message from account 2"}'
```

## Postman Tips

### Save Test Results
1. After sending request, click **Save Response**
2. Choose **Save as example**
3. Response is stored with the request

### Add Tests
1. Click **Tests** tab
2. Add assertions:
```javascript
pm.test("Response status is 200", function() {
    pm.response.to.have.status(200);
});

pm.test("Message sent successfully", function() {
    var jsonData = pm.response.json();
    pm.expect(jsonData.success).to.equal(true);
    pm.expect(jsonData.message_id).to.exist;
});
```

### Use Environment Variables
1. In Postman, click **Environments**
2. Select **Facebook API Local**
3. Use in requests: `{{listing_url}}`

## Documentation Links

- **API Docs**: http://localhost:8888/docs
- **Interactive Swagger**: http://localhost:8888/swagger
- **ReDoc**: http://localhost:8888/redoc

---

**Last Updated:** March 2, 2026  
**API Server Port:** 8888 (NOT 8887)
