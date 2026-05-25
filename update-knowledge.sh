#!/bin/bash
# ============================================================
#  Victoria Day Planner — Knowledge Base Updater
#  Run this monthly to keep Reddit tips fresh.
#
#  Usage:
#    ./update-knowledge.sh           → full refresh (all subreddits, merge)
#    ./update-knowledge.sh --quick   → VictoriaBC + LangfordBC only (faster)
#    ./update-knowledge.sh --check   → just show how stale the data is
# ============================================================

DIR="$(cd "$(dirname "$0")" && pwd)"
KB_JSON="$DIR/victoria-knowledge-base.json"
REDDIT_JSON="$DIR/reddit-knowledge.json"

GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

echo ""
echo "=================================================="
echo "  Victoria Day Planner — Knowledge Base Updater"
echo "=================================================="
echo ""

# ── Check how stale the data is ──────────────────────────────
check_staleness() {
  echo "📊  Current knowledge base status:"
  echo ""

  if [ -f "$REDDIT_JSON" ]; then
    scraped_at=$(python3 -c "import json; d=json.load(open('$REDDIT_JSON')); print(d['meta']['scraped_at'])" 2>/dev/null)
    total_posts=$(python3 -c "import json; d=json.load(open('$REDDIT_JSON')); print(d['meta']['total_posts'])" 2>/dev/null)
    tip_places=$(python3 -c "import json; d=json.load(open('$REDDIT_JSON')); print(len(d.get('distilled_tips', {})))" 2>/dev/null)
    echo -e "  ${GREEN}reddit-knowledge.json${NC}"
    echo "    Last scraped : $scraped_at"
    echo "    Posts saved  : $total_posts"
    echo "    Places with tips: $tip_places"
    echo ""

    # Warn if older than 30 days
    days_old=$(python3 -c "
from datetime import datetime
scraped = datetime.strptime('$scraped_at', '%Y-%m-%d %H:%M')
delta = (datetime.now() - scraped).days
print(delta)
" 2>/dev/null)

    if [ -n "$days_old" ] && [ "$days_old" -gt 30 ]; then
      echo -e "  ${YELLOW}⚠️  Reddit data is ${days_old} days old — a refresh is recommended.${NC}"
    else
      echo -e "  ${GREEN}✅  Reddit data is ${days_old:-?} days old — looks fresh.${NC}"
    fi
  else
    echo -e "  ${RED}❌  reddit-knowledge.json not found — run a full scrape.${NC}"
  fi

  echo ""

  if [ -f "$KB_JSON" ]; then
    places=$(python3 -c "import json; d=json.load(open('$KB_JSON')); print(len(d.get('places', [])))" 2>/dev/null)
    restaurants=$(python3 -c "import json; d=json.load(open('$KB_JSON')); print(len(d.get('restaurants', [])))" 2>/dev/null)
    echo -e "  ${GREEN}victoria-knowledge-base.json${NC}"
    echo "    Places      : $places"
    echo "    Restaurants : $restaurants"
    echo -e "  ${YELLOW}ℹ️   This file is manually curated — update by hand when restaurants open/close.${NC}"
  else
    echo -e "  ${RED}❌  victoria-knowledge-base.json not found.${NC}"
  fi
  echo ""
}

# ── --check mode: just show status, no scraping ──────────────
if [[ "$1" == "--check" ]]; then
  check_staleness
  exit 0
fi

# ── Show current status before starting ──────────────────────
check_staleness

# ── Run the scraper ──────────────────────────────────────────
if [[ "$1" == "--quick" ]]; then
  echo "⚡  Running QUICK refresh (VictoriaBC + LangfordBC only)…"
  echo ""
  python3 "$DIR/scrape_reddit.py" --subs VictoriaBC LangfordBC --merge
else
  echo "🔄  Running FULL refresh (all subreddits, merging with existing)…"
  echo "    (This takes ~3–5 minutes due to Reddit rate limiting.)"
  echo ""
  python3 "$DIR/scrape_reddit.py" --merge
fi

echo ""
echo "=================================================="
echo "  ✅  Done! Both knowledge bases are up to date."
echo "      Reload the Victoria Day Planner in your"
echo "      browser and try a new search to verify."
echo "=================================================="
echo ""
