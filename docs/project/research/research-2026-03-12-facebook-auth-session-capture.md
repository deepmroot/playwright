# Research: Facebook Auth Session Capture for Reusable Marketplace Access

**Date:** 2026-03-12 (last updated 2026-03-12)

**Author:** AI Assistant

**Status:** In Progress

## Overview

We need a reliable Facebook login/session capture flow that produces a reusable authenticated workspace profile for Marketplace scraping and messaging.

The practical problem is that the service currently reports active sessions in `sessions/*.json`, but the corresponding workspace auth files are missing, while the actual saved browser profile/auth state is inconsistent. As a result, infrastructure may be healthy while authenticated scraping fails.

The immediate goal is to determine how to:
1. log in with real account credentials using browser automation,
2. ensure the authenticated browser context actually contains the required Facebook auth cookies/tokens,
3. persist the usable auth state to workspace-specific `auth.json`, and
4. validate that the saved state works for Marketplace requests via API/nginx/ngrok.

## Questions to Answer

1. Which cookies/tokens are the minimum required indicators of a reusable authenticated Facebook Marketplace session?
2. Is Playwright `storage_state` alone sufficient, or do we need persistent browser-profile capture and export?
3. What is the most reliable login flow: backend headless login, headed Playwright CLI login, or profile-based login then export?
4. How should workspace session metadata and `auth.json` files stay in sync?
5. How do we validate that a captured auth state is actually reusable for Marketplace scraping and messaging?

## Scope

**Included:**
- Existing repo docs and implementation review
- Playwright CLI capabilities review
- Session metadata vs auth file consistency analysis
- Cookie/token capture requirements for authenticated reuse
- Recommended implementation plan and validation flow

**Excluded for now:**
- Large refactor of unrelated Marketplace extraction logic
- Multi-account orchestration
- Production credential vaulting

## Findings

### Current Runtime State

Observed in repo/runtime:
- Facebook API is healthy on `localhost:8887`
- Monorepo nginx proxy is healthy on `localhost:9000/facebook/health`
- Public ngrok endpoint is healthy at `/facebook/health`
- Requests using `workspace_id: default` fail because no `default` auth file exists
- Session metadata exists for workspace IDs whose `.profiles/facebook/<workspace_id>/auth.json` files do not exist
- Only `.profiles/facebook/test-workspace/auth.json` currently exists as an explicit saved storage-state file

This proves the current issue is not service availability; it is auth-state persistence and reuse.

### Existing Implementation Behavior

From `api/login.py`:
- Login automation already looks for `c_user` and `xs`
- Validation already checks Marketplace access and login-wall detection
- Login uses a fresh `browser.new_context()` and saves `context.storage_state(path=auth.json)` on success

Potential weak points:
- Headless login may not be the most reliable path for interactive Facebook auth
- Session metadata creation can outlive actual auth files
- There is no enforced reconciliation between saved session metadata and real profile/auth assets on disk
- Existing docs assume auth reuse works, but current filesystem state shows drift

### Existing Research Already in Repo

Related docs found:
- `docs/facebook-login-research.md`
- `docs/project/research/research-2026-03-02-facebook-marketplace-scraper.md`
- `docs/project/research/research-2026-03-02-facebook-automation-anti-detection.md`
- `docs/project/research/research-2026-03-02-facebook-messaging-webhooks.md`

Important prior conclusions:
- Marketplace flows assume `auth.json` can be reused
- Messaging research notes that additional tokens like `fb_dtsg` may be needed for some actions
- Playwright CLI session management and `state-save`/`state-load` were previously considered workable

### Playwright CLI Capabilities Relevant to This Problem

`playwright-cli --help` confirms support for:
- `state-save` / `state-load`
- `cookie-list` / `cookie-get`
- `localstorage-list` / `sessionstorage-list`
- `network`
- `run-code`
- named browser sessions via `-s=<session>`

This makes it suitable for manual validation of:
- successful login state,
- cookie presence (`c_user`, `xs`, possibly others),
- token discovery,
- export of working storage state to workspace `auth.json`.

### Working Hypothesis

The most reliable path is likely:
1. use a real browser session/profile (preferably headed) to complete login,
2. inspect cookies/tokens directly in that authenticated session,
3. export the resulting storage state to workspace `auth.json`,
4. immediately validate Marketplace access using the saved workspace auth file,
5. only then persist session metadata / mark the session active.

## Options Considered

### Option A: Keep current headless backend login as primary path

**Description:** Continue using `login_facebook()` with a fresh headless browser context and save `storage_state`.

**Pros:**
- Simple API flow
- Minimal user interaction
- Fits current backend design

**Cons:**
- More fragile for Facebook interactive auth/challenges
- Harder to inspect failures
- Current repo evidence suggests persistence/reconciliation issues remain

### Option B: Use Playwright CLI/manual browser-profile login as source of truth, then export to `auth.json`

**Description:** Login in a persistent named browser session/profile, inspect cookies/tokens, then `state-save` to workspace auth path.

**Pros:**
- Easier to debug visually
- Better for 2FA/challenge handling
- Lets us directly confirm cookies/tokens before export
- Aligns with current need to diagnose missing auth artifacts

**Cons:**
- More manual during validation
- Needs a clear operational workflow for production use

### Option C: Hybrid approach (Recommended)

**Description:** Use Playwright CLI/headed profile flow for validation and debugging, then harden backend implementation to mirror the proven sequence.

**Pros:**
- Fastest route to certainty
- Lowest risk of guessing wrong
- Produces both an operational workaround and a durable code fix

**Cons:**
- Two-phase work instead of one

## Recommendations

Recommend **Option C**:
1. Prove the exact cookie/token persistence behavior in a named Playwright CLI browser session.
2. Capture a known-good workspace `auth.json` from that live session.
3. Validate it via Marketplace curl/API requests.
4. Update backend login/session persistence to follow the same proven flow.
5. Add session/auth reconciliation so stale metadata cannot masquerade as an active session.

## Planned Implementation / Validation Flow

1. Inspect existing auth/session files and identify drift.
2. Use Playwright CLI to open a named browser session.
3. Sign in with real credentials in the browser profile.
4. Inspect cookies for `c_user`, `xs`, and any additional relevant auth artifacts.
5. Save state to `.profiles/facebook/<workspace_id>/auth.json`.
6. Validate saved state with Marketplace access.
7. Update backend login/session logic to keep metadata and auth files in sync.
8. Re-test through:
   - local API `:8887`
   - nginx proxy `:9000/facebook`
   - ngrok public URL

## tbd Beads for This Work

- `faceb-4vpv` feature: Fix Facebook auth capture so reusable authenticated session includes required cookies/tokens for Marketplace scraping
- `faceb-e6vq` task: Research Facebook login/session capture requirements (in progress)
- `faceb-6x0w` task: Validate playwright-cli workflow for login, cookie extraction, state-save, and profile reuse
- `faceb-w5fh` task: Implement reliable workspace auth persistence and session validation for Facebook login
- `faceb-k7x3` task: End-to-end test Facebook login with real account and verify Marketplace curl works through nginx/ngrok

## Next Steps

- [x] Review existing implementation and research
- [x] Confirm infrastructure is healthy independent of auth state
- [x] Confirm workspace auth/session drift exists
- [x] Inspect Playwright CLI capabilities
- [ ] Validate login flow in a real browser session with credentials
- [ ] Confirm which cookies/tokens must be present after login
- [ ] Save working state to workspace-specific `auth.json`
- [ ] Update backend implementation to match validated flow
- [ ] Verify Marketplace scraping through local and ngrok endpoints

## References

- `api/login.py`
- `api/main.py`
- `api/session_manager.py`
- `docs/facebook-login-research.md`
- `docs/project/research/research-2026-03-02-facebook-marketplace-scraper.md`
- `docs/project/research/research-2026-03-02-facebook-messaging-webhooks.md`
- `TEST_LOGIN.md`
