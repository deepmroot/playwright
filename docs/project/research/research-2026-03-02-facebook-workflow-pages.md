---
title: Facebook Workflow Pages Implementation
description: Research and plan for implementing Facebook workflow pages in CbamReady app
author: AI Research
---
# Research: Facebook Workflow Pages Implementation

**Date:** 2026-03-02

**Status:** In Progress

## Overview

Implement 3 Facebook workflow pages in CbamReady app following the WhatsApp pattern:
1. **Scrape Facebook Groups** - Scroll and scrape posts from Facebook groups
2. **Mass DM Facebook Marketplace** - Send bulk messages to marketplace sellers
3. **Scrape Facebook Marketplace** - Scrape marketplace listings

## Workflow Pattern Analysis

### WhatsApp Number Verification Pattern

**File Structure:**
```
app/workflows/WhatsAppNumberVerificationPage.tsx
public/workflows/whatsapp-number-verification.json
convex/components/whatsapp/
```

**Key Components:**
1. **Workflow Page (TSX)**
   - Uses `useWorkflowPage` hook
   - Shows connection status (WhatsAppConnect component)
   - Displays "How To Use" steps
   - Shows API interface documentation
   - Handles workflow execution

2. **Workflow Config (JSON)**
   - Workflow metadata (id, title, description)
   - API endpoint specification
   - Request/response schemas
   - cURL examples

3. **Convex Component**
   - Sessions management
   - Messages storage
   - Workflow execution logic

### Three Main Rules for New Components

Based on WhatsApp pattern:
1. **Session-based architecture** - All operations tied to a session
2. **Workflow page with steps** - Clear UI showing progress
3. **API interface documentation** - Self-documenting with examples

## Facebook Workflows to Implement

### 1. Scrape Facebook Groups

**Purpose:** Scroll through Facebook group and scrape posts

**Workflow Steps:**
1. Connect Facebook account (session)
2. Enter group URL
3. Configure scraping (max posts, scroll depth)
4. Execute scraping
5. Download results

**API Endpoint:**
```
POST /api/workflows/facebook-scrape-groups
{
  "sessionId": "uuid",
  "groupUrl": "https://www.facebook.com/groups/...",
  "maxPosts": 100,
  "scrollDepth": 10
}
```

**Files Needed:**
- `app/workflows/FacebookScrapeGroupsPage.tsx`
- `public/workflows/facebook-scrape-groups.json`
- `convex/actions/workflows/facebookScrapeGroups/`

### 2. Mass DM Facebook Marketplace

**Purpose:** Send bulk messages to marketplace sellers

**Workflow Steps:**
1. Connect Facebook account (session)
2. Upload CSV with listing URLs
3. Configure message template
4. Set rate limits (messages per hour)
5. Execute mass DM
6. Monitor progress

**API Endpoint:**
```
POST /api/workflows/facebook-mass-dm-marketplace
{
  "sessionId": "uuid",
  "listingUrls": ["url1", "url2"],
  "messageTemplate": "Hi, is this available?",
  "rateLimit": 5
}
```

**Files Needed:**
- `app/workflows/FacebookMassDmMarketplacePage.tsx`
- `public/workflows/facebook-mass-dm-marketplace.json`
- `convex/actions/workflows/facebookMassDmMarketplace/`

### 3. Scrape Facebook Marketplace

**Purpose:** Scrape marketplace listings by search query

**Workflow Steps:**
1. Connect Facebook account (session)
2. Enter search query and location
3. Configure filters (price, condition, etc.)
4. Execute scraping
5. Download results

**API Endpoint:**
```
POST /api/workflows/facebook-scrape-marketplace
{
  "sessionId": "uuid",
  "query": "iphone",
  "location": "hochiminhcity",
  "maxListings": 50,
  "filters": {
    "minPrice": 1000000,
    "maxPrice": 5000000
  }
}
```

**Files Needed:**
- `app/workflows/FacebookScrapeMarketplacePage.tsx`
- `public/workflows/facebook-scrape-marketplace.json`
- `convex/actions/workflows/facebookScrapeMarketplace/`

## Common Components Needed

### FacebookConnect Component
Similar to WhatsAppConnect, handles:
- Session creation
- Profile authentication status
- Connection health check

### FacebookSessionProvider Hook
```typescript
export function useFacebookSession(workspaceId: string | null) {
  // Query facebook component for session
  // Return session status, sessionId, etc.
}
```

### Workflow Configuration Files
Each workflow needs JSON config with:
- API endpoint specification
- Request/response schemas
- cURL examples
- Response examples (200, 400, 401, 500)

## Design Decisions & Standards

### Component Structure (Based on WhatsApp Pattern)

**FacebookConnect Component:**
```typescript
// workflows/components/FacebookConnect.tsx
- Shows 3 states: idle, pending (with profile), connected
- Uses useFacebookSession hook
- Calls api.actions.api.facebook.index.getOrCreateSession
- Displays profile picture when connected
- "Connect Facebook Account" button
- Regenerate session button
```

**useFacebookSession Hook:**
```typescript
// hooks/useFacebookSession.ts
export const useFacebookSession = (workspaceId: string | null) => {
  const session = useQuery(
    api.queries.facebook.getSessionByWorkspace,
    workspaceId ? { workspaceId } : 'skip'
  );
  
  // Only return if status is 'active'
  if (!session || session.status !== 'active') {
    return null;
  }
  
  return session;
};
```

### Convex Queries Needed

**convex/queries/facebook.ts:**
```typescript
export const getSessionByWorkspace = query({
  args: { workspaceId: v.string() },
  handler: async (ctx, args) => {
    return await ctx.db
      .query("facebook:sessions")
      .withIndex("by_workspace", (q) => q.eq("workspaceId", args.workspaceId))
      .first();
  },
});
```

### Convex Actions Needed

**convex/actions/api/facebook/index.ts:**
```typescript
export const getOrCreateSession = action({
  args: { workspaceId: v.string() },
  handler: async (ctx, args) => {
    // Call Facebook API service to create session
    // Store session in Convex
    // Return sessionId
  },
});
```

### Verification Steps (CRITICAL)

**After Each Component:**
1. Run `npx convex dev` in CbamReady
2. Check for TypeScript errors
3. Verify _generated files updated
4. Test component in browser
5. Check Convex dashboard for data

**Verification Checklist:**
- [ ] Component renders without errors
- [ ] Hook returns correct data structure
- [ ] Convex query/action works
- [ ] Types are generated correctly
- [ ] No console errors
- [ ] Data persists in Convex

## Implementation Status

### ✅ COMPLETED (54 beads)

**Phase 1: Core Infrastructure**
- ✅ convex/queries/facebook.ts (verified with npx convex dev)
- ✅ convex/actions/api/facebook/index.ts (verified)
- ✅ hooks/useFacebookSession.ts (verified)
- ✅ workflows/components/FacebookConnect.tsx (created)
- ✅ workflows/workflows/workflows.json (3 workflows added)
- ✅ package.json (dev:facebook script added)
- ✅ scripts/dev-with-services.sh (Facebook startup added)

**Phase 2: API Configurations**
- ✅ public/workflows/facebook-scrape-groups.json (validated)
- ✅ public/workflows/facebook-mass-dm-marketplace.json (validated)
- ✅ public/workflows/facebook-scrape-marketplace.json (validated)

**Phase 3: Workflow Pages**
- ✅ app/workflows/FacebookScrapeGroupsPage.tsx
- ✅ app/workflows/FacebookMassDmMarketplacePage.tsx
- ✅ app/workflows/FacebookScrapeMarketplacePage.tsx

### 🔄 REMAINING (8 beads)

**Convex Actions (3 beads):**
- faceb-8huc: convex/actions/workflows/facebookScrapeGroups/index.ts
- faceb-lyye: convex/actions/workflows/facebookMassDmMarketplace/index.ts
- faceb-7180: convex/actions/workflows/facebookScrapeMarketplace/index.ts

**Integration & Testing (2 beads):**
- faceb-blgn: Test Facebook Convex component integration
- faceb-1b0h: Create polling service for messages

**Additional Requirements Identified:**
- Routes for workflow pages (app routing)
- Translation labels for step names
- Workflow forms (input fields for each workflow)

## Next Steps
1. Create `FacebookConnect` component
2. Create `useFacebookSession` hook
3. Add Facebook session UI to workflow pages
4. Test session creation/management

### Phase 2: Workflow Pages
1. Create 3 workflow page components
2. Create 3 workflow JSON configs
3. Add routes to app
4. Test UI flow

### Phase 3: Convex Actions
1. Create workflow action handlers
2. Integrate with Facebook API service
3. Add progress tracking
4. Test end-to-end execution

### Phase 4: API Documentation
1. Generate API docs from JSON configs
2. Add code examples
3. Test API endpoints
4. Update documentation

## Files to Create

### 1. workflows/workflows/workflows.json (ADD entries)

```json
{
  "id": "facebook-scrape-groups",
  "title": "Facebook Scrape Groups",
  "description": "Scroll through Facebook groups and scrape posts with engagement data.",
  "subtext": "",
  "slotsLabel": "Workflow",
  "icons": ["facebook"],
  "tags": ["Facebook", "Scraping", "Lead generation", "Workflow automation"],
  "href": "/workflows/facebook-scrape-groups",
  "category": "Workflow automation",
  "status": "beta",
  "launchType": "Manual"
},
{
  "id": "facebook-mass-dm-marketplace",
  "title": "Facebook Mass DM Marketplace",
  "description": "Send bulk messages to Facebook Marketplace sellers with rate limiting.",
  "subtext": "",
  "slotsLabel": "Workflow",
  "icons": ["facebook"],
  "tags": ["Facebook", "Messaging", "Marketplace", "Workflow automation"],
  "href": "/workflows/facebook-mass-dm-marketplace",
  "category": "Workflow automation",
  "status": "beta",
  "launchType": "Manual"
},
{
  "id": "facebook-scrape-marketplace",
  "title": "Facebook Scrape Marketplace",
  "description": "Scrape Facebook Marketplace listings by search query with filters.",
  "subtext": "",
  "slotsLabel": "Workflow",
  "icons": ["facebook"],
  "tags": ["Facebook", "Scraping", "Marketplace", "Lead generation"],
  "href": "/workflows/facebook-scrape-marketplace",
  "category": "Workflow automation",
  "status": "beta",
  "launchType": "Manual"
}
```

### 2. API Route Definitions

Need to add to API routes (check existing pattern):
- `/api/workflows/facebook-scrape-groups`
- `/api/workflows/facebook-mass-dm-marketplace`
- `/api/workflows/facebook-scrape-marketplace`

### 3. Files Structure

```
CbamReady/
├── app/
│   ├── workflows/
│   │   ├── FacebookScrapeGroupsPage.tsx
│   │   ├── FacebookMassDmMarketplacePage.tsx
│   │   └── FacebookScrapeMarketplacePage.tsx
│   └── components/
│       └── FacebookConnect.tsx
├── public/
│   └── workflows/
│       ├── facebook-scrape-groups.json
│       ├── facebook-mass-dm-marketplace.json
│       └── facebook-scrape-marketplace.json
├── convex/
│   └── actions/
│       └── workflows/
│           ├── facebookScrapeGroups/
│           ├── facebookMassDmMarketplace/
│           └── facebookScrapeMarketplace/
└── hooks/
    └── useFacebookSession.ts
```

## Next Steps

### 1. Create Convex Actions (3 beads)

Each action needs to:
- Accept workflow parameters (sessionId, query params)
- Call Facebook API service endpoints
- Track workflow progress
- Store results in Convex
- Return workflowId for polling

**Example structure:**
```typescript
"use node";
import { action } from "../../../_generated/server";
import { v } from "convex/values";

export const execute = action({
  args: {
    workspaceId: v.string(),
    sessionId: v.string(),
    // workflow-specific params
  },
  handler: async (ctx, args) => {
    // Call Facebook API service
    const response = await fetch(`${FACEBOOK_API_URL}/api/...`);
    // Store results
    // Return workflowId
  },
});
```

### 2. Add Routes

Need to add to app routing:
- `/workflows/facebook-scrape-groups`
- `/workflows/facebook-mass-dm-marketplace`
- `/workflows/facebook-scrape-marketplace`

### 3. Add Translation Labels

Add to translation files:
```json
{
  "howToUseWorkflow": {
    "steps": {
      "connectFacebookAccount": "Connect Facebook Account"
    }
  }
}
```

### 4. Build Workflow Forms

Each page needs input form:
- FacebookScrapeGroups: groupUrl, maxPosts, scrollDepth
- FacebookMassDmMarketplace: listingUrls (CSV), messageTemplate, rateLimit
- FacebookScrapeMarketplace: query, location, maxListings, filters

### 5. Test Integration

- Test session creation flow
- Test workflow execution
- Test API endpoints
- Verify data flows correctly

### 6. Implement Polling Service (Optional)

For receiving messages - separate from workflow execution.

## References

- WhatsApp Number Verification implementation
- WhatsApp Add DM workflow
- Existing Facebook API service (pivora-services/facebook)
