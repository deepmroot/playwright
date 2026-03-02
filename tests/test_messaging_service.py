#!/usr/bin/env python3
"""Test messaging API endpoint."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from api.messaging import MessagingService
from api.types import SendMessageRequest


async def test_messaging_endpoint():
    """Test messaging service directly."""
    print("🧪 Testing Messaging Service...")
    
    service = MessagingService()
    
    try:
        await service.initialize()
        print("✅ Service initialized")
        
        request = SendMessageRequest(
            listing_url="https://www.facebook.com/marketplace/item/1633702130991082/",
            message="TEST - Automated test message, please ignore"
        )
        
        print(f"\n📤 Sending message to: {request.listing_url}")
        print(f"📝 Message: {request.message}")
        
        result = await service.send_message(request)
        
        print(f"\n📊 Result:")
        print(f"  Success: {result.success}")
        if result.error:
            print(f"  Error: {result.error}")
        if result.message_id:
            print(f"  Message ID: {result.message_id}")
        
        if result.success:
            print("\n✅ MESSAGE SENT SUCCESSFULLY!")
        else:
            print(f"\n❌ FAILED: {result.error}")
        
        return result.success
        
    finally:
        await service.close()
        print("\n🔒 Service closed")


if __name__ == "__main__":
    result = asyncio.run(test_messaging_endpoint())
    sys.exit(0 if result else 1)
