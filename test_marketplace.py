#!/usr/bin/env python
import urllib.request
import urllib.parse
import json

print('Testing marketplace API...')
print('=' * 60)

try:
    data_to_send = json.dumps({
        'url': 'https://www.facebook.com/marketplace/',
        'session_id': 'default'
    }).encode('utf-8')
    
    req = urllib.request.Request(
        'http://localhost:8888/api/scrape/marketplace',
        data=data_to_send,
        headers={'Content-Type': 'application/json'},
        method='POST'
    )
    
    with urllib.request.urlopen(req, timeout=300) as response:
        response_data = response.read().decode('utf-8')
        data = json.loads(response_data)
        
        print(f'\nSUCCESS! Got {data["count"]} listings')
        print('\nFirst 3 listings:')
        print('=' * 60)
        
        for i, lst in enumerate(data['listings'][:3]):
            print(f'\n[Listing {i+1}]')
            print(f'Title: {lst["title"][:70]}')
            desc = lst.get('description', '')
            print(f'Description length: {len(desc)} chars')
            if desc:
                print(f'Description: {desc[:150]}...')
            else:
                print('Description: (EMPTY)')
            cond = lst.get('condition', '')
            print(f'Condition: {cond if cond else "(EMPTY)"}')
            print(f'Price: {lst.get("price", "(EMPTY)")}')
        
except Exception as e:
    print(f'Exception: {type(e).__name__}: {e}')
