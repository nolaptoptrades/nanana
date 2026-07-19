# PURPOSE: token budgets, thresholds, and limits — nothing hardcoded elsewhere
# RECEIVES: nothing, imported by query_engine and brains
# PASSES TO: query_engine.py, brains/*
# DEPENDS ON: nothing
# STATUS: done

import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
dotenv_path = BASE_DIR / '.env'

load_dotenv(dotenv_path=dotenv_path)
DATABASE_URL = os.getenv("DATABASE_URL")

# context assembly
MAX_CONTEXT_ENTRIES = 10
HOT_ENTRY_LIMIT     = 5
WARM_ENTRY_LIMIT    = 3
COLD_ENTRY_LIMIT    = 2

MAIN_BRAIN_CONTEXT_SOURCES = ["memory"]

# reserved, unused until syntax brain exists — do not wire into orchestrator yet
SYNTAX_BRAIN_CONTEXT_SOURCES = ["structure", "session"]

# brain
MAX_RESPONSE_TOKENS      = 512   
MAX_CONTEXT_RESPONSE_CHARS = 300
BRAIN_TIMEOUT            = 60

# ollama
OLLAMA_HOST         = "http://localhost:11434"
DEFAULT_MODEL       = "qwen2.5:3b"

# tiers — age in hours before promotion
HOT_TO_WARM_HOURS   = 24
WARM_TO_COLD_HOURS  = 168

# curator
SUMMARIZE_THRESHOLD = 5
MIN_SIGNAL_LENGTH   = 20

SUMMARIZER_MODEL    = "qwen2.5:3b" 
TAGGER_MODEL        = "qwen2.5:0.5b"

# ── internet sources ──────────────────────────────────────────────────────────
SERP_SOURCE         = "tavily"
SERP_FALLBACK       = "wikipedia"

TAVILY_API_KEY      = os.getenv("TAVILY_API_KEY", "")
SERPER_API_KEY      = os.getenv("SERPER_API_KEY", "")

# wikipedia/wikidata (always available, no key needed)
WIKIPEDIA_API       = "https://en.wikipedia.org/api/rest_v1/page/summary/"
WIKIPEDIA_SEARCH    = "https://en.wikipedia.org/w/api.php"
WIKIDATA_SPARQL     = "https://query.wikidata.org/sparql"

# ── fetch triggers — deterministic routing library ────────────────────────────
# if ANY word in user input matches ANY value in ANY category → fetch fires
# add words to categories to expand coverage — no logic change needed
# future: KNN approach when list grows large enough to warrant it
#
# note: these are PRIMARY routing — fires before brain pass 1
# brain native tool calling is SECONDARY — fires when no trigger matches
# both paths end at the same 2-pass flow (search → role:tool → brain answer)

FETCH_TRIGGERS = {
    # who currently holds a position — almost always needs fetch
    "role": [
        "president", "prime minister", "minister", "governor",
        "ceo", "chairman", "director", "secretary",
        "king", "queen", "emperor", "mayor", "chancellor",
        "head of", "leader of", "chief of",
    ],

    # time-sensitive signals — user is asking about now
    "recency": [
        "current", "latest", "recent", "now", "today",
        "this year", "right now", "as of", "still",
        "currently", "nowadays", "at the moment",
        "2024", "2025", "2026",
    ],

    # data types that change frequently
    "dynamic": [
        "price", "rate", "score", "result", "winner",
        "ranking", "standing", "news", "weather",
        "stock", "crypto", "bitcoin", "exchange rate",
    ],

    # explicit fetch requests from user
    "explicit": [
        "search", "search for", "look up", "find out", "check online",
        "google", "fetch", "browse", "what happened",
    ],
}

# flat set for fast O(1) word matching — built from FETCH_TRIGGERS dict
# used in orchestrator: if any word in input_lower is in FETCH_TRIGGER_WORDS → fetch
FETCH_TRIGGER_WORDS = {
    word
    for category in FETCH_TRIGGERS.values()
    for word in category
}

# ── recall triggers ───────────────────────────────────────────────────────────

RECALL_TRIGGERS = [
    "remember", "we talked about", "earlier you said",
    "we discussed", "do you recall", "last time",
    "you mentioned", "we said", "we spoke about",
]
