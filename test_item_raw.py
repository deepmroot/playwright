#!/usr/bin/env python
import urllib.request
import json

print('Raw response test...')

listing_id = "1433456071510378"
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

try:
    with urllib.request.urlopen(req, timeout=60) as response:
        raw = response.read().decode('utf-8')
        print('Response (first 500 chars):')
        print(raw[:500])
        
        if len(raw) > 500:
            print(f'\n... (total length: {len(raw)} chars)')
        
        # Try to parse
        data = json.loads(raw)
        print(f'\nParsed successfully')
        print(f'Keys: {list(data.keys())}')
        print(f'Title: {data.get("title")}')
        print(f'Description: {data.get("description")}')
        
except Exception as e:
    print(f'Error: {e}')
