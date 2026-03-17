#!/usr/bin/env python
import urllib.request
import json

print('Testing marketplace ITEM endpoint...')
print('=' * 60)

# Example listing IDs from your earlier response
listing_ids = [
    "1433456071510378",
    "3130680813798401", 
    "1244414390440669"
]

for listing_id in listing_ids:
    try:
        data_to_send = json.dumps({
            'listing_id': listing_id,
            'workspace_id': 'default'
        }).encode('utf-8')
        
        req = urllib.request.Request(
            'http://localhost:8888/api/scrape/marketplace/item',
            data=data_to_send,
            headers={'Content-Type': 'application/json'},
            method='POST'
        )
        
        print(f'\n[Fetching listing {listing_id}...]')
        with urllib.request.urlopen(req, timeout=60) as response:
            response_data = response.read().decode('utf-8')
            item = json.loads(response_data)
            
            print(f'Title: {item.get("title", "N/A")[:70]}')
            desc = item.get('description', '')
            print(f'Description length: {len(desc)} chars')
            if desc:
                print(f'Description: {desc[:200]}...')
            else:
                print('Description: (EMPTY)')
            print(f'Condition: {item.get("condition", "N/A")}')
            print(f'Seller: {item.get("seller_name", "N/A")}')
            print(f'Seller joined: {item.get("seller_joined", "N/A")}')
            print(f'Price: {item.get("price", "N/A")}')
            
    except Exception as e:
        print(f'Error for {listing_id}: {type(e).__name__}: {str(e)[:100]}')

print('\n' + '=' * 60)
print('Test complete')
