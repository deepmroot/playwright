# Postman Collection Guide

## Overview
This Postman collection contains all API endpoints for the Facebook Playwright automation service. Use this to test and interact with the API.

## Setup Instructions

### 1. Download & Install Postman
- Download from: https://www.postman.com/downloads/
- Install and open Postman

### 2. Import the Collection

**Method 1: Direct File Import**
1. Open Postman
2. Click **Import** button (top left)
3. Select **File** tab
4. Choose `Postman_Collection.json` from this folder
5. Click **Import**

**Method 2: Copy-Paste JSON**
1. Open Postman
2. Click **Import** → **Paste Raw Text**
3. Copy all content from `Postman_Collection.json`
4. Paste and click **Import**

### 3. Configure Environment Variables

**Optional but Recommended:**

1. In Postman, click **Environments** (left sidebar)
2. Click **Create New** or **+**
3. Name it: `Facebook API Local`
4. Add these variables:
   ```
   base_url = http://localhost:8887
   session_id = default
   group_url = https://www.facebook.com/groups/462667276465477
   ```
5. Click **Save**
6. Select this environment in the top-right dropdown

## Collection Structure

### 📋 Health & Status
- **Health Check** - Verify API is running

### 📝 Group Scraping
- **Scrape Group - Basic** - Extract 10 posts
- **Scrape Group - Max Posts** - Extract up to 50 posts
- **Scrape Group - Phone Numbers Focus** - Deep scrape for contact info

### 🛒 Marketplace Scraping
- **Scrape Marketplace Listing** - Get details from specific listing
- **Browse Marketplace URL** - Scrape multiple listings from a search

### 🔍 Marketplace Search
- **Search by Query** - Basic search
- **Search with Filters** - Advanced search with price/condition/location

### 💬 Messaging
- **Send Message to Seller** - Simple message
- **Send Message with Offer** - Message with price offer

### 🔐 Session Management
- **List Sessions** - See all active sessions
- **Create New Session** - Add another authenticated user
- **Delete Session** - Close a session

---

## How to Use

### Starting the API Server

**Option 1: Simple startup**
```bash
cd c:\Users\HP\crawler\facebook_playwright
./start.sh
```

**Option 2: Manual startup**
```bash
python -m uvicorn api.main:app --host 0.0.0.0 --port 8887 --reload
```

**Option 3: Docker**
```bash
docker-compose up -d
```

The API will be available at: `http://localhost:8887`

### Testing an Endpoint

1. **Health Check** (simplest test)
   - Click on **Health & Status** → **Health Check**
   - Click **Send** button
   - You should see status `200` with JSON response

2. **Scrape a Group**
   - Click **Group Scraping** → **Scrape Group - Basic**
   - Modify the group URL if needed (in request body)
   - Click **Send**
   - Wait for scraping to complete (30-120 seconds)
   - Response will contain posts array with phone numbers

3. **Search Marketplace**
   - Click **Marketplace Search** → **Search by Query**
   - Modify query parameters if needed
   - Click **Send**
   - Response shows listing results

---

## Expected Responses

### Successful Group Scrape (200 OK)
```json
{
  "success": true,
  "count": 10,
  "posts": [
    {
      "author": "John Doe",
      "timestamp": "2 hours ago",
      "text": "Post content here",
      "phone_numbers": ["9876543210"],
      "post_url": "https://www.facebook.com/groups/xxx/permalink/yyy/"
    }
  ],
  "extracted_at": "2026-03-02T14:27:00.000000",
  "execution_time_ms": 45321
}
```

### Health Check (200 OK)
```json
{
  "status": "healthy",
  "service": "facebook-scraper-api",
  "timestamp": "2026-03-02T14:27:00.000000",
  "uptime": 125.5
}
```

### Error Response (400/500)
```json
{
  "success": false,
  "error": "Invalid group URL",
  "detail": "URL must be a valid Facebook group link"
}
```

---

## Common Issues & Solutions

### Connection Refused (couldn't connect to server)
- Make sure API is running on port 8887
- Check: `http://localhost:8887/health` in browser
- If not working, start the API: `python -m uvicorn api.main:app --host 0.0.0.0 --port 8887`

### Authentication Error (401/403)
- Authentication session may have expired
- Run `python save_fb_auth.py` to refresh authentication
- Try with API server restarted

### Timeout (request takes too long)
- Postman default timeout is 30 seconds for most networks
- Adjust timeout in Postman:
  - Click **Settings** → **General**
  - Increase **Request timeout** (in milliseconds)
  - Try 180000 (3 minutes) for heavy scraping

### No Phone Numbers Found
- Group might not have posts with phone numbers
- Try a different group URL
- Increase `scrolls` and `max_posts` to get more data

---

## Advanced Usage

### Using Different Sessions

If you have multiple Facebook accounts authenticated:

```json
{
  "group_url": "https://www.facebook.com/groups/123456789",
  "max_posts": 50,
  "session_id": "workspace-john"
}
```

### Batch Testing

1. Select multiple requests
2. Use **Collection Runner** (button next to collection name)
3. Choose requests to run in sequence
4. Click **Run**
5. View all responses at once

### Saving Responses

1. After sending a request, click **Save Response**
2. Choose **Save as example**
3. Response is saved with the request for reference

### Environment Variables in Requests

Use `{{variable_name}}` syntax:
```json
{
  "group_url": "{{group_url}}",
  "session_id": "{{session_id}}"
}
```

---

## API Documentation

For detailed API documentation, visit:
- **Swagger UI**: http://localhost:8887/docs
- **ReDoc**: http://localhost:8887/redoc

---

## Tips for Testing

1. **Start with Health Check** - Verify connectivity first
2. **Use small max_posts first** - Test with 5-10 before 50+
3. **Watch the console** - API server console shows debug messages
4. **Check response time** - Can indicate if scraping is working
5. **Save working requests** - Right-click request → Duplicate
6. **Use Tests tab** - Add assertions to validate responses

---

## Need Help?

1. Check API server logs (terminal where you started it)
2. Try Health Check endpoint to confirm connectivity
3. Verify Facebook authentication: `ls .profiles/facebook/auth.json`
4. Review README.md for detailed documentation

---

**Last Updated**: March 2, 2026
**Collection Version**: 1.0.0
