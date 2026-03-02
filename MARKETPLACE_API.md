# Facebook Marketplace API - Complete

## ✅ Status: WORKING

All endpoints are functional and accessible via ngrok.

## Endpoints

### 1. Health Check
```bash
curl https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/health
```

**Response:**
```json
{
  "status": "healthy",
  "service": "facebook-scraper-api",
  "timestamp": "2026-03-01T21:46:28.026344",
  "uptime": 391.0582160949707
}
```

### 2. Search Marketplace
```bash
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "iphone 14 pro",
    "location": "hochiminhcity",
    "max_listings": 5,
    "session_id": "default"
  }'
```

**Response:**
```json
{
  "success": true,
  "count": 3,
  "listings": [
    {
      "listing_id": "1595572998251875",
      "title": "Untitled",
      "price": "₫8,600,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1595572998251875/",
      "image_url": "https://...",
      "images": ["https://..."]
    }
  ]
}
```

### 3. Browse Marketplace Listings
```bash
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.facebook.com/marketplace",
    "max_listings": 5,
    "session_id": "default"
  }'
```

**Response:**
```json
{
  "success": true,
  "count": 5,
  "listings": [
    {
      "listing_id": "1446828413050988",
      "title": "Untitled",
      "price": "₫1,890,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1446828413050988/",
      "image_url": "https://...",
      "images": ["https://..."],
      "seller_name": "",
      "seller_profile_url": "",
      "description": "",
      "condition": "",
      "posted_date": "",
      "category": ""
    }
  ],
  "error": null
}
```

### 3. Browse Marketplace Listings
```bash
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.facebook.com/marketplace",
    "max_listings": 5,
    "session_id": "default"
  }'
```

**Response:**
```json
{
  "success": true,
  "count": 5,
  "listings": [
    {
      "listing_id": "1446828413050988",
      "title": "Untitled",
      "price": "₫1,890,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1446828413050988/",
      "image_url": "https://...",
      "images": ["https://..."],
      "seller_name": "",
      "seller_profile_url": "",
      "description": "",
      "condition": "",
      "posted_date": "",
      "category": ""
    }
  ],
  "error": null
}
```

### 4. Get Listing Details
```bash
curl -X POST https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/api/scrape/marketplace/item \
  -H "Content-Type: application/json" \
  -d '{
    "listing_id": "1666159398082051",
    "session_id": "default"
  }'
```

**Response:**
```json
{
  "success": true,
  "count": 1,
  "listings": [
    {
      "listing_id": "1666159398082051",
      "title": "Samsung note 9",
      "price": "₫800,000",
      "location": "Ho Chi Minh City, Vietnam",
      "listing_url": "https://www.facebook.com/marketplace/item/1666159398082051/",
      "image_url": "https://...",
      "images": ["https://...", "https://..."],
      "seller_name": "Seller details",
      "seller_profile_url": "https://www.facebook.com/marketplace/profile/100021214445466/?product_id=1666159398082051",
      "description": "",
      "condition": "Used – like new",
      "posted_date": "Listed 3 days ago in Quận 3, Hồ Chí Minh",
      "category": ""
    }
  ],
  "error": null
}
```

## Implementation Details

### Files Created
- `scrape_marketplace.py` - CLI scraper
- `test_marketplace_api.sh` - Test script
- `MARKETPLACE_API.md` - This documentation

### Files Modified
- `fb_types.py` - Added MarketplaceListing type
- `api/types.py` - Added marketplace request/response models
- `api/main.py` - Added 2 new endpoints
- `api/scraper.py` - Added async scraper functions
- `nginx/nginx.conf` - Updated upstream port to 8887
- `start.sh` - Fixed to use python -m uvicorn

### Server Configuration
- **Port:** 8887 (local)
- **Nginx Proxy:** localhost:9000/facebook/
- **Ngrok URL:** https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook/

### Authentication
Uses existing Facebook session from `.profiles/facebook/auth.json`

## Known Issues

### Text Parsing
- Title/price/location parsing needs improvement
- Some fields show "Untitled" or mixed text
- Need better DOM selector strategy

### Future Improvements
1. Improve text extraction logic
2. Add description extraction
3. Add category detection
4. Better error handling for expired sessions
5. Add pagination support for large result sets

## Testing

Run the test script:
```bash
cd /home/bozo/projects/business/pivora-services/facebook
./test_marketplace_api.sh
```

## Beads Completed
- ✅ faceb-opf2: Playwright-CLI DOM investigation
- ✅ faceb-jdso: scrape_marketplace.py implementation
- ✅ faceb-qwzf: API endpoints and types
- ✅ faceb-8koi: curl test commands and ngrok integration
