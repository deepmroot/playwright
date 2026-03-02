# Research Brief: Facebook Login Automation with Playwright

**Date:** 2026-03-02  
**Author:** AI Assistant  
**Status:** In Progress

## Objective

Research and implement a secure Facebook login automation flow using Playwright that:
1. Accepts user credentials (email/password) from the UI
2. Uses Playwright to automate login on a fresh browser profile
3. Captures and saves the authenticated session (cookies/storage state)
4. Ties the saved profile to a workspace ID
5. Does NOT store user credentials permanently

## Background

Current implementation creates a session ID but skips the actual login step. Users need a way to authenticate their Facebook account through the UI, which then triggers backend automation to capture the session.

## Research Questions

1. How to use Playwright to automate Facebook login with email/password?
2. What is the best way to save authenticated session state (storage_state)?
3. How to handle 2FA/security challenges?
4. How to organize profiles per workspace?
5. Security considerations for handling credentials in transit?

## Approach

### Phase 1: Manual Testing with playwright-cli
Test Facebook login flow manually to identify selectors and challenges.

### Phase 2: Backend Implementation  
Create login endpoint that uses Playwright to automate login and save session.

### Phase 3: Frontend Integration
Update FacebookConnect with email/password form.

## Initial Findings

### Playwright Storage State
```python
await context.storage_state(path="auth.json")
```
Saves cookies, localStorage, sessionStorage.

### Facebook Login Flow (to be verified)
1. Navigate to facebook.com
2. Enter email in email field
3. Enter password in password field
4. Click login button
5. Wait for redirect to home/feed
6. Save storage_state

## Next Steps

1. ✅ Create research document
2. ✅ Test login with playwright-cli on fresh profile
3. ⏳ Document exact selectors
4. ✅ Implement backend `/api/sessions/login` endpoint
5. ✅ Update FacebookConnect UI
6. ⏳ Test end-to-end with real credentials

## Testing with playwright-cli

### Open Facebook
```bash
cd /home/bozo/projects/business/pivora-services/facebook
playwright-cli open facebook.com
```

### Test Login Flow
```bash
# Take snapshot to see available elements
playwright-cli snapshot

# Fill email
playwright-cli fill 'input[name="email"]' 'your-email@example.com'

# Fill password
playwright-cli fill 'input[name="pass"]' 'your-password'

# Click login button
playwright-cli click 'button[name="login"]'

# Wait for login to complete, then save auth state
playwright-cli state-save .profiles/facebook/{workspace_id}/auth.json
```

### Verified Selectors
- Email input: `input[name="email"]` ✅
- Password input: `input[name="pass"]` ✅
- Login button: `button[name="login"]` ✅

## Implementation Complete

### Backend (`api/login.py`)
- Uses Playwright to automate login
- Saves storage_state to workspace-specific path
- Handles 2FA detection and errors

### API Endpoint (`/api/sessions/login`)
- POST endpoint accepting email, password, workspace_id
- Returns session ID on success

### Frontend (`FacebookConnect.tsx`)
- Email/password form
- Calls loginWithCredentials action
- Shows errors and loading states

## Security Notes

- Credentials sent over HTTPS only
- Backend must NOT log credentials
- Handle rate limiting
- Profile per workspace (not per user)
