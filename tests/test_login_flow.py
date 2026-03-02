"""
Test Facebook login flow end-to-end.

This test was verified manually with playwright-cli:
1. playwright-cli open facebook.com
2. playwright-cli fill e48 'chemi.kanwei@gmail.com'
3. playwright-cli fill e53 'chemi123'
4. playwright-cli click e56
5. playwright-cli state-save .profiles/facebook/test-workspace/auth.json

Verified selectors:
- Email: textbox with role "Email address or mobile number"
- Password: textbox with role "Password"
- Login button: button with role "Log in"

Test credentials:
- Email: chemi.kanwei@gmail.com
- Password: chemi123
"""

import asyncio
from api.login import login_facebook


async def test_login():
    """Test Facebook login with real credentials."""
    result = await login_facebook(
        email="chemi.kanwei@gmail.com",
        password="chemi123",
        workspace_id="test-workspace"
    )
    
    print("Login result:")
    print(f"Success: {result['success']}")
    if result['success']:
        print(f"Profile path: {result['profile_path']}")
        print(f"Message: {result['message']}")
    else:
        print(f"Error: {result.get('error')}")
        print(f"Message: {result.get('message')}")
    
    return result


if __name__ == "__main__":
    result = asyncio.run(test_login())
    exit(0 if result['success'] else 1)
