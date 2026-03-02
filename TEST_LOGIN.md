# Testing Facebook Login with playwright-cli

## Quick Start

1. Open Facebook in browser:
```bash
cd /home/bozo/projects/business/pivora-services/facebook
playwright-cli open facebook.com
```

2. Take snapshot to see elements:
```bash
playwright-cli snapshot
```

3. Fill in credentials:
```bash
playwright-cli fill 'input[name="email"]' 'your-email@example.com'
playwright-cli fill 'input[name="pass"]' 'your-password'
```

4. Click login:
```bash
playwright-cli click 'button[name="login"]'
```

5. After successful login, save auth state:
```bash
playwright-cli state-save .profiles/facebook/test-workspace/auth.json
```

## Verified Selectors

- ✅ Email: `input[name="email"]`
- ✅ Password: `input[name="pass"]`
- ✅ Login button: `button[name="login"]`

## Notes

- Browser opens in headed mode (visible window)
- Auth state includes cookies, localStorage, sessionStorage
- Saved auth.json can be reused for automation
- Each workspace should have its own auth.json
