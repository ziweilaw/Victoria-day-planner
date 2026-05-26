# Victoria Day Planner — V2 Technical Overview

## Architecture

```
Browser (Static HTML)          Vercel Edge              Anthropic
─────────────────────          ────────────             ─────────
victoria_day_planner_v1.html ──POST /api/generate──▶ api/generate.js ──▶ Claude Haiku
        │                                                    │
        ├── /victoria-knowledge-base.json (fetched client-side)
        └── /reddit-knowledge.json        (fetched client-side)
```

**Hosting:** Vercel (static + 1 serverless function)  
**Model:** `claude-haiku-4-5-20251001`, `max_tokens: 1000`  
**Rate limit:** 3 requests / IP / 24 hours

---

## Files & Assets

| File | Purpose | Size |
|---|---|---|
| `victoria_day_planner_v1.html` | Full app (HTML + CSS + JS, single file) | ~950 lines |
| `index.html` | Copy of above, Vercel serves this at `/` | same |
| `api/generate.js` | Serverless function — holds API key, calls Claude | 74 lines |
| `victoria-knowledge-base.json` | Hand-curated: 25 places, 15 restaurants | 771 lines |
| `reddit-knowledge.json` | Scraped: 237 posts, 59 places with tip sentences | ~5MB |
| `scrape_reddit.py` | Python script to refresh Reddit knowledge base | 382 lines |
| `update-knowledge.sh` | Shell script: `--check`, `--quick`, full refresh | 80 lines |
| `package.json` | One dependency: `@anthropic-ai/sdk` | — |

---

## User Flow

```
1. Hero page → "Start planning"
2. Quiz (6 steps):
   dayType → groupType → transport → energy → duration → budget
3. On submit → generate() fires:
   a. Fetch both JSON files in parallel
   b. filterPlaces()      → max 8 places matching dayType + energy + transport + budget
   c. filterRestaurants() → max 5 restaurants matching dayType + budget + transport
   d. getRedditTips()     → match place names to reddit distilled_tips, filter noise
   e. buildPrompt()       → assemble structured prompt
   f. POST /api/generate  → Vercel function → Claude API
4. Result rendered with formatItin() (parses emoji markers into styled HTML)
```

---

## Knowledge Base Filtering Logic

```javascript
// Places pass ALL four filters:
dayOk       = place.best_for_day_type includes ans.dayType
energyOk    = place.best_for_energy   includes ans.energy
budgetOk    = place.cost matches budget tier
transportOk = if no car: only places tagged "walking and transit" or "cycling"
              if car:    all places pass

// Restaurants pass ALL three:
dayOk       = restaurant.best_for_day_type includes ans.dayType
              OR dayType === 'nature escape' (always shows food options)
budgetOk    = restaurant.price_range matches budget tier
walkOk      = if no car: must have "walking and transit" transport tag
```

---

## Sample API Call

**Quiz answers:** nature escape · couple · own car · moderately active · full day · mid-range

**POST `/api/generate`** body (sent from browser):
```json
{ "prompt": "<full text below>" }
```

**Actual prompt sent to Claude:**
```
You are a friendly, knowledgeable local guide for Greater Victoria, BC, Canada.
Build a day plan using ONLY the curated places below — do not invent or substitute other places.

VISITOR PREFERENCES:
- Day type: nature escape
- Group: couple
- Getting around: own car (has a car — can reach Langford (15 min), Saanich (20 min),
  Sidney (30 min), Butchart Gardens (25 min), Sooke (40 min))
- Energy: moderately active
- Duration: a full day (8+ hours)
- Budget: mid-range ($20–$60 per person)

VETTED LOCAL PLACES — choose 3–5 that best fit the day:
• Beacon Hill Park (James Bay / South Downtown) — Victoria's beloved 200-acre park...
  | Cost: free | Est. time: 1–3 hours
  Tips: Completely free entry · Children's Farm has a small admission fee
  Reddit locals say: "Beacon hill park is gorgeous..."
• Dallas Road Waterfront (James Bay) — Iconic seaside clifftop path...
• [up to 8 places total]

VETTED RESTAURANTS / FOOD SPOTS — suggest 1–2 that fit the budget:
• Red Fish Blue Fish (Inner Harbour) — A Victoria institution... | $$
• Jam Cafe (Downtown) — The most-loved brunch spot... | $$
• [up to 5 restaurants total]

FORMAT YOUR RESPONSE EXACTLY LIKE THIS:
[A catchy day title on its own line]

1️⃣ **Place Name** (Neighbourhood)
[2–3 sentences]
💡 [one practical local tip]

✨ [one warm closing sentence]

Rules: under 400 words · conversational like a local friend · include real timing suggestions
· match the budget strictly.
```

**Claude's response:** ~350–400 words, parsed by `formatItin()` into styled HTML stops.

---

## Root Causes of Reddit Feedback

| Feedback | Root cause in current code |
|---|---|
| Geography hallucinations (e.g. Malahat → Sidney in 25 min) | `buildPrompt` only gives drive-time estimates for major hubs — Claude invents times for combinations not in the prompt |
| One-way walk logic (left far from car) | Prompt has no instruction about loop routing or return trip |
| Red Fish Blue Fish every time | `filterRestaurants()` always returns it first; prompt says "suggest 1–2" but doesn't enforce variety |
| No AI disclaimer | No disclaimer exists anywhere in the UI |

---

## Known Issues (Post-Reddit Launch)

1. **Travel time hallucinations** — Claude makes up drive/walk times between stops not in the prompt
2. **No loop logic** — itineraries don't ensure the visitor ends near where they started
3. **Restaurant repetition** — same top restaurant appears across different quiz combinations
4. **Missing AI disclaimer** — users who avoid AI tools have no warning

---

## Roadmap

| Version | Focus | Status |
|---|---|---|
| V1 | Quiz + Claude API (user-supplied key) | ✅ Done |
| V2 | Knowledge base grounding + server-side key + Vercel deploy | ✅ Done |
| V3 | Live data via MCP (real-time hours, events, weather) | Planned |
