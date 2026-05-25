"""
Reddit scraper for Victoria Day Planner knowledge base.

Usage:
    python3 scrape_reddit.py                          # scrape all subreddits
    python3 scrape_reddit.py --subs VancouverIsland TravelCanada  # specific subs only
    python3 scrape_reddit.py --merge                  # merge with existing reddit-knowledge.json

Output:
    reddit-knowledge.json  — structured tips/places extracted from Reddit
"""

import requests
import json
import time
import re
import sys
from datetime import datetime

# ── CONFIG ─────────────────────────────────────────────────────────
HEADERS = {
    "User-Agent": "VictoriaDayPlanner/1.0 (research; contact viennaluo.autumn@gmail.com)"
}
OUT_PATH = "/Users/jannie/Documents/GitHub/Claude code project/victoria day planner/reddit-knowledge.json"

REQUEST_DELAY   = 3.0   # seconds between every API call
RETRY_DELAY     = 12.0  # seconds to wait on a 429 before retrying
MAX_RETRIES     = 3

# ── SOURCES ─────────────────────────────────────────────────────────
ALL_SOURCES = [
    # ── Local subs: targeted travel searches only (top posts are too noisy) ──
    {"sub": "VictoriaBC", "mode": "search", "query": "visiting victoria first time things to do"},
    {"sub": "VictoriaBC", "mode": "search", "query": "recommend restaurant cafe food"},
    {"sub": "VictoriaBC", "mode": "search", "query": "tourist weekend hidden gem"},
    {"sub": "VictoriaBC", "mode": "search", "query": "best places newcomer tips"},
    {"sub": "VictoriaBC", "mode": "search", "query": "free cheap budget activities"},
    {"sub": "LangfordBC", "mode": "search", "query": "park trail things to do langford"},
    {"sub": "LangfordBC", "mode": "search", "query": "recommend restaurant cafe langford"},
    # ── Island + Canada subs ──────────────────────────────────────────────────
    {"sub": "VancouverIsland", "mode": "search", "query": "Victoria BC restaurant cafe food"},
    {"sub": "VancouverIsland", "mode": "search", "query": "Victoria BC things to do park trail"},
    {"sub": "VancouverIsland", "mode": "search", "query": "Victoria hidden gem local tips"},
    {"sub": "TravelCanada",    "mode": "search", "query": "Victoria BC itinerary day trip"},
    {"sub": "TravelCanada",    "mode": "search", "query": "Victoria BC tips newcomer recommend"},
    {"sub": "TravelCanada",    "mode": "search", "query": "Victoria BC budget cheap free"},
]

# ── PLACE NAMES (for mention detection) ─────────────────────────────
PLACE_NAMES = [
    "beacon hill", "fisherman's wharf", "fishermans wharf", "inner harbour",
    "fan tan alley", "chinatown", "craigdarroch", "royal bc museum",
    "butchart", "goldstream", "thetis lake", "malahat", "swan lake",
    "dallas road", "cook street", "oak bay", "james bay", "fairfield",
    "langford", "colwood", "sooke", "sidney", "saanich", "esquimalt",
    "salt spring", "victoria harbour", "gorge waterway", "galloping goose",
    "mount douglas", "mount tolmie", "east sooke", "fort rodd", "fisgard",
    "hatley", "royal roads", "lochside", "willows beach", "gonzales",
    "jam cafe", "red fish", "canoe brew", "spinnakers", "phillips brewing",
    "little jumbo", "wind cries mary", "fishhook", "be love", "the ruby",
    "maiz", "dumpling drop", "pendray", "the empress", "fairmont",
    "part and parcel", "cafe malabar", "friends and family", "bon macaron",
    "il terrazzo", "frankie's", "flying otter", "canoe brewpub",
    "blue bridge", "johnson street bridge", "ogden point", "breakwater",
    "miniature world", "bug zoo", "butterfly gardens", "victoria public market",
    "market on yates", "market square", "lower johnson", "government street",
    "wharf street", "belleville street", "fort street", "pandora",
]

# ── TRAVEL/PLACE KEYWORDS (for relevance check) ─────────────────────
RELEVANT_KEYWORDS = [
    "restaurant", "cafe", "coffee", "brunch", "lunch", "dinner", "eat", "food", "menu",
    "park", "trail", "hike", "beach", "walk", "nature", "outdoor", "garden",
    "museum", "tour", "visit", "attraction", "thing to do", "things to do",
    "recommend", "suggestion", "hidden gem", "underrated", "must try", "must see",
    "favourite", "favorite", "best", "tip", "guide", "advice", "newcomer",
    "new to victoria", "first time", "weekend", "day trip", "itinerary",
    "brewery", "brewpub", "pub", "bar", "craft beer", "market", "whale",
    "kayak", "cycle", "cycling", "bike", "ferry", "harbour",
    "budget", "cheap", "free", "affordable", "worth it", "value",
    "sunset", "viewpoint", "scenic", "beautiful", "gorgeous", "stunning",
]

# ── TIP EXTRACTION PATTERNS ─────────────────────────────────────────
# Sentence patterns that suggest a genuine local tip or recommendation
TIP_PATTERNS = [
    r"(?:i\s+)?(?:really\s+)?(?:love|loved|enjoy|enjoyed|recommend|suggest|prefer)\s+\w",
    r"(?:you\s+)?(?:should|must|have to|gotta|need to)\s+(?:try|visit|go to|check out|see)",
    r"(?:best|great|amazing|fantastic|excellent|incredible|awesome|wonderful)\s+\w+\s+(?:in|near|around)\s+victoria",
    r"(?:hidden gem|local favourite|local favorite|underrated|off the beaten)",
    r"(?:my\s+)?(?:favourite|favorite|go-to|top pick)",
    r"(?:if you'?re?\s+(?:ever\s+)?(?:in|visiting|coming to)\s+victoria)",
    r"(?:don'?t\s+miss|worth\s+(?:a\s+)?visit|worth\s+(?:the\s+)?trip)",
    r"(?:tip:|pro tip:|local tip:|heads up:)",
    r"(?:i'?ve?\s+been\s+(?:here|there)\s+\w+\s+times)",
    r"(?:\$[\d]+|\bfree\b|\bno\s+charge\b|\bno\s+cost\b)",
]

TIP_COMPILED = [re.compile(p, re.IGNORECASE) for p in TIP_PATTERNS]

# ── HELPERS ──────────────────────────────────────────────────────────

def get_json(url, params=None, retries=MAX_RETRIES):
    """GET with retry logic on 429."""
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, params=params, timeout=15)
            if r.status_code == 200:
                return r.json()
            elif r.status_code == 429:
                wait = RETRY_DELAY * (attempt + 1)
                print(f"  ⏳ Rate limited (429) — waiting {wait:.0f}s before retry {attempt+1}/{retries}")
                time.sleep(wait)
            else:
                print(f"  [WARN] HTTP {r.status_code} for {url[:70]}")
                return None
        except Exception as e:
            print(f"  [ERROR] {e}")
            time.sleep(REQUEST_DELAY)
    return None


def fetch_top_posts(subreddit, limit=50, time_filter="year"):
    url = f"https://www.reddit.com/r/{subreddit}/top.json?limit={limit}&t={time_filter}"
    data = get_json(url)
    time.sleep(REQUEST_DELAY)
    return data["data"]["children"] if data else []


def fetch_search_posts(subreddit, query, limit=25):
    url = f"https://www.reddit.com/r/{subreddit}/search.json"
    params = {"q": query, "sort": "top", "t": "year", "limit": limit, "restrict_sr": "1"}
    data = get_json(url, params=params)
    time.sleep(REQUEST_DELAY)
    return data["data"]["children"] if data else []


def fetch_comments(permalink, limit=50):
    """Fetch comments and return only travel-tip-worthy ones."""
    url = f"https://www.reddit.com{permalink}.json?limit={limit}&sort=top"
    data = get_json(url)
    time.sleep(REQUEST_DELAY)
    if not data or len(data) < 2:
        return []

    raw_comments = data[1]["data"]["children"]
    useful = []
    for c in raw_comments:
        if c["kind"] != "t1":
            continue
        body  = c["data"].get("body", "")
        score = c["data"].get("score", 0)
        if score < 3 or len(body) < 40 or body in ("[deleted]", "[removed]"):
            continue

        # Extract only sentences that look like tips/recommendations
        tips = extract_tip_sentences(body)
        if tips:
            useful.append({
                "score": score,
                "full_text": body[:600],
                "tip_sentences": tips,
                "places_mentioned": extract_place_mentions(body),
            })

    return useful


def extract_tip_sentences(text):
    """Split text into sentences, return only tip-like ones that mention places or keywords."""
    # Split on sentence boundaries
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    tips = []
    for sent in sentences:
        sent = sent.strip()
        if len(sent) < 25:
            continue
        sent_lower = sent.lower()
        has_place   = any(p in sent_lower for p in PLACE_NAMES)
        has_keyword = any(k in sent_lower for k in RELEVANT_KEYWORDS)
        has_pattern = any(p.search(sent) for p in TIP_COMPILED)
        if (has_place or has_keyword) and (has_pattern or has_place):
            tips.append(sent)
    return tips


def extract_place_mentions(text):
    text_lower = text.lower()
    return sorted(set(p for p in PLACE_NAMES if p in text_lower))


def is_relevant(text):
    text_lower = text.lower()
    return any(kw in text_lower for kw in RELEVANT_KEYWORDS)


def process_post(post_data, subreddit):
    d = post_data["data"]
    title    = d.get("title", "")
    selftext = d.get("selftext", "")
    score    = d.get("score", 0)
    n_cmts   = d.get("num_comments", 0)
    permalink= d.get("permalink", "")
    pid      = d.get("id", "")

    if selftext in ("[deleted]", "[removed]"):
        selftext = ""

    full_text = f"{title} {selftext}"
    if not is_relevant(full_text):
        return None, pid

    tip_sentences = extract_tip_sentences(full_text)
    places        = extract_place_mentions(full_text)

    return {
        "id":               pid,
        "subreddit":        subreddit,
        "title":            title,
        "body":             selftext[:600],
        "tip_sentences":    tip_sentences,
        "places_mentioned": places,
        "score":            score,
        "num_comments":     n_cmts,
        "permalink":        f"https://reddit.com{permalink}",
        "top_comments":     [],
    }, pid


# ── MAIN ─────────────────────────────────────────────────────────────

def scrape(sources, seen_ids=None):
    if seen_ids is None:
        seen_ids = set()
    all_posts = []

    for source in sources:
        sub  = source["sub"]
        mode = source["mode"]

        if mode == "top":
            print(f"\n📥  r/{sub} — top posts (past year)")
            raw = fetch_top_posts(sub, limit=50, time_filter="year")
            print(f"  + fetching all-time top…")
            raw += fetch_top_posts(sub, limit=25, time_filter="all")
        else:
            q = source["query"]
            print(f"\n🔍  r/{sub} — search: '{q}'")
            raw = fetch_search_posts(sub, q, limit=25)

        n_relevant = 0
        for post in raw:
            processed, pid = process_post(post, sub)
            if pid in seen_ids or not processed:
                continue
            seen_ids.add(pid)
            n_relevant += 1

            # Fetch comments for high-engagement posts
            if processed["score"] >= 15 and processed["num_comments"] >= 5:
                print(f"  💬 Comments → {processed['title'][:65]}")
                processed["top_comments"] = fetch_comments(post["data"]["permalink"])

            all_posts.append(processed)

        print(f"  ✅  {n_relevant} relevant from {len(raw)} posts")

    return all_posts, seen_ids


def build_summary(posts):
    """Aggregate place frequency and collect best tip sentences."""
    place_freq = {}
    distilled_tips = {}   # place → list of tip sentences

    for post in posts:
        for place in post.get("places_mentioned", []):
            place_freq[place] = place_freq.get(place, 0) + 1

        # Tips from post body
        for sent in post.get("tip_sentences", []):
            for place in extract_place_mentions(sent):
                distilled_tips.setdefault(place, [])
                if sent not in distilled_tips[place]:
                    distilled_tips[place].append(sent)

        # Tips from comments
        for comment in post.get("top_comments", []):
            for sent in comment.get("tip_sentences", []):
                for place in extract_place_mentions(sent):
                    distilled_tips.setdefault(place, [])
                    if sent not in distilled_tips[place] and len(distilled_tips[place]) < 8:
                        distilled_tips[place].append(sent)

    # Keep top 6 tips per place
    distilled_tips = {k: v[:6] for k, v in distilled_tips.items()}

    return (
        sorted(place_freq.items(), key=lambda x: x[1], reverse=True),
        distilled_tips,
    )


def main():
    # ── Parse --subs and --merge flags ──────────────────────────────
    args = sys.argv[1:]
    target_subs = None
    do_merge    = "--merge" in args

    if "--subs" in args:
        idx = args.index("--subs")
        target_subs = []
        for a in args[idx+1:]:
            if a.startswith("--"):
                break
            target_subs.append(a)

    sources = ALL_SOURCES
    if target_subs:
        sources = [s for s in ALL_SOURCES if s["sub"] in target_subs]
        print(f"Targeting subreddits: {target_subs}")

    print("=" * 62)
    print("  Victoria Day Planner — Reddit Scraper  v2")
    print(f"  {datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print("=" * 62)

    # ── Load existing data if merging ────────────────────────────────
    existing_posts = []
    seen_ids       = set()
    if do_merge:
        try:
            with open(OUT_PATH, encoding="utf-8") as f:
                existing = json.load(f)
            existing_posts = existing.get("posts", [])
            seen_ids       = {p["id"] for p in existing_posts if "id" in p}
            print(f"  Merging with {len(existing_posts)} existing posts (skipping duplicates)")
        except FileNotFoundError:
            print("  No existing file — starting fresh")

    # ── Scrape ───────────────────────────────────────────────────────
    new_posts, seen_ids = scrape(sources, seen_ids)
    all_posts = existing_posts + new_posts
    all_posts.sort(key=lambda x: x["score"], reverse=True)

    # ── Build summary ────────────────────────────────────────────────
    place_freq, distilled_tips = build_summary(all_posts)

    output = {
        "meta": {
            "scraped_at":   datetime.now().strftime("%Y-%m-%d %H:%M"),
            "total_posts":  len(all_posts),
            "new_this_run": len(new_posts),
            "subreddits":   list({s["sub"] for s in sources}),
        },
        "most_mentioned_places": place_freq,
        "distilled_tips": distilled_tips,   # ← NEW: place → tip sentences
        "posts": all_posts,
    }

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(output, f, indent=2, ensure_ascii=False)

    # ── Print summary ────────────────────────────────────────────────
    print("\n" + "=" * 62)
    print(f"  ✅  {len(new_posts)} new posts  |  {len(all_posts)} total saved")
    print(f"\n  📍  Most mentioned places:")
    for place, count in place_freq[:15]:
        tips_n = len(distilled_tips.get(place, []))
        print(f"     {count:>3}x  {place:<28}  ({tips_n} tips extracted)")
    if distilled_tips:
        sample_place = next(iter(distilled_tips))
        print(f"\n  💡  Sample tips for '{sample_place}':")
        for t in distilled_tips[sample_place][:3]:
            print(f"     • {t[:90]}")
    print(f"\n  💾  Saved → reddit-knowledge.json")
    print("=" * 62)


if __name__ == "__main__":
    main()
