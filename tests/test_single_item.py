#!/usr/bin/env python
import urllib.request
import json
import sys

listing_id = "1433456071510378"

print(f'Testing item {listing_id}...')
print('=' * 60)

data = json.dumps({'listing_id': listing_id, 'workspace_id': 'default'}).encode()
req = urllib.request.Request('http://localhost:8888/api/scrape/marketplace/item',
                            data=data, headers={'Content-Type': 'application/json'}, method='POST')

try:
    with urllib.request.urlopen(req, timeout=60) as r:
        response = json.loads(r.read().decode())
        
        if 'error' in response and response['error']:
            print(f'ERROR: {response["error"][:200]}')
        else:
            print(f'Title: {response.get("title", "N/A")}')
            print(f'Description: {response.get("description", "")}')
            print(f'Condition: {response.get("condition", "")}')
            print(f'Seller: {response.get("seller_name", "")}')
            print(f'Seller joined: {response.get("seller_joined", "")}')
            print(f'Price: {response.get("price", "")}')
            
except urllib.error.HTTPError as e:
    print(f'HTTP Error: {e.code} {e.reason}')
except Exception as e:
    print(f'Error ({type(e).__name__}): {str(e)[:150]}')
