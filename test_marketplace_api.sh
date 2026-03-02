#!/bin/bash
# Test Facebook Marketplace API via ngrok

NGROK_URL="https://metalliferous-adelia-murmurous.ngrok-free.dev/facebook"

echo "=== Testing Facebook Marketplace API ==="
echo

echo "1. Health Check"
curl -s "${NGROK_URL}/health" | jq .
echo
echo

echo "2. Scrape Marketplace Browse (5 listings)"
curl -s -X POST "${NGROK_URL}/api/scrape/marketplace" \
  -H "Content-Type: application/json" \
  -d '{
    "url": "https://www.facebook.com/marketplace",
    "max_listings": 5,
    "session_id": "default"
  }' | jq '.success, .count, .listings[0]'
echo
echo

echo "3. Scrape Specific Listing Detail"
curl -s -X POST "${NGROK_URL}/api/scrape/marketplace/item" \
  -H "Content-Type: application/json" \
  -d '{
    "listing_id": "1666159398082051",
    "session_id": "default"
  }' | jq '.success, .count, .listings[0] | select(. != null) | {title, price, condition, seller_name}'
echo
echo

echo "=== Tests Complete ==="
