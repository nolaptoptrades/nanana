# PURPOSE: fetch live information from multiple sources — Tavily, Wikidata, Wikipedia
# RECEIVES: search query string from orchestrator
# PASSES TO: orchestrator as plain text result
# DEPENDS ON: config/constants.py
# VERSION: 0.0.3
# STATUS: done

import json
import urllib.request
import urllib.parse
import re
from pathlib import Path
from datetime import date
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.constants import (
    WIKIPEDIA_API, WIKIPEDIA_SEARCH, WIKIDATA_SPARQL,
    SERP_SOURCE, SERP_FALLBACK,
    TAVILY_API_KEY, SERPER_API_KEY,
)

HANDLES = ["internet", "fetch", "search", "web"]
TIMEOUT = 10
HEADERS = {"User-Agent": "nanana/1.0 (personal assistant)"}

# role keywords for Wikidata routing — kept local, no need in constants
ROLE_KEYWORDS = [
    "president", "prime minister", "ceo", "minister", "governor",
    "chancellor", "secretary", "director", "chairman", "king",
    "queen", "emperor", "mayor", "head of government", "head of state",
]

# ── query cleaning ────────────────────────────────────────────────────────────

def _clean_query(query: str) -> str:
    """Strip conversational phrasing before hitting any source. Deterministic, no model call."""
    q = query.strip()

    # strip [FETCH: ...] signal wrapper if brain emitted it
    fetch_match = re.match(r'\[FETCH:\s*(.+?)\]?\s*$', q, re.IGNORECASE)
    if fetch_match:
        q = fetch_match.group(1).strip(']').strip()

    q = q.lower()

    # normalize internal punctuation
    q = re.sub(r'[?!,]+', ' ', q).strip()

    # strip conversational prefixes — loop until stable
    prefixes = [
        "then ", "so ", "also ", "hey ", "wait ",
        "can you find ", "can you ", "could you ", "find ",
        "search ", "try to ", "please ", "just ",
        "still ", "really ", "actually ",
        "who is the ", "who is ", "who are the ", "who are ",
        "what is the ", "what is ", "what are the ", "what are ",
        "where is the ", "where is ", "where are ",
        "when is the ", "when is ", "when was ",
        "tell me about ", "do you know about ", "do you know ",
        "can you tell me ", "i want to know ",
        "are you sure ", "are u sure ",
        "what did the ", "what does the ",
        "current ", "currently ",
        "as of today ", "as of now ", "as of ",
    ]
    changed = True
    while changed:
        changed = False
        for p in prefixes:
            if q.startswith(p):
                q = q[len(p):]
                changed = True
                break

    q = q.rstrip("?.!,").strip()

    if len(q) < 3:
        return ""

    # only append year for non-role queries
    is_role = any(r in q for r in ROLE_KEYWORDS)
    has_year = any(str(y) in q for y in range(2020, 2030))
    if not has_year and not is_role:
        q = q + " " + str(date.today().year)

    return q


# ── Tavily ────────────────────────────────────────────────────────────────────

def _tavily(query: str) -> str:
    """Tavily search API — primary source. 1000 free/month."""
    if not TAVILY_API_KEY:
        return ""
    try:
        payload = json.dumps({
            "api_key": TAVILY_API_KEY,
            "query":   query,
            "search_depth": "basic",
            "max_results":  3,
            "include_answer": True,
        }).encode("utf-8")
        req = urllib.request.Request(
            "https://api.tavily.com/search",
            data=payload,
            headers={"Content-Type": "application/json", **HEADERS},
            method="POST"
        )
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            # prefer the synthesized answer if present
            answer = data.get("answer", "")
            if answer:
                return answer
            # fall back to first result snippet
            results = data.get("results", [])
            if results:
                return results[0].get("content", "")[:500]
        return ""
    except Exception as e:
        return f"[tavily error] {e}"


# ── Wikidata ──────────────────────────────────────────────────────────────────

ROLE_SPARQL_TEMPLATES = {
    "head of government": """
        SELECT ?personLabel ?start WHERE {{
          ?country wdt:P31/wdt:P279* wd:Q6256 .
          ?country rdfs:label "{country}"@en .
          ?country p:P6 ?stmt .
          ?stmt ps:P6 ?person .
          OPTIONAL {{ ?stmt pq:P580 ?start }}
          FILTER NOT EXISTS {{ ?stmt pq:P582 ?end }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" }}
        }} LIMIT 1
    """,
    "head of state": """
        SELECT ?personLabel ?start WHERE {{
          ?country wdt:P31/wdt:P279* wd:Q6256 .
          ?country rdfs:label "{country}"@en .
          ?country p:P35 ?stmt .
          ?stmt ps:P35 ?person .
          OPTIONAL {{ ?stmt pq:P580 ?start }}
          FILTER NOT EXISTS {{ ?stmt pq:P582 ?end }}
          SERVICE wikibase:label {{ bd:serviceParam wikibase:language "en" }}
        }} LIMIT 1
    """,
}


def _extract_country(query: str) -> str:
    q = query.lower()
    for role in ROLE_KEYWORDS:
        if role in q:
            parts = q.split(role)
            if len(parts) > 1:
                country = parts[-1].strip().lstrip("of ").strip()
                return country.title()
    return ""


def _wikidata_role(query: str) -> str:
    country = _extract_country(query)
    if not country:
        return ""
    for role_type, template in ROLE_SPARQL_TEMPLATES.items():
        sparql = template.format(country=country)
        params = urllib.parse.urlencode({"query": sparql, "format": "json"})
        req = urllib.request.Request(
            WIKIDATA_SPARQL + "?" + params,
            headers={**HEADERS, "Accept": "application/sparql-results+json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                bindings = data.get("results", {}).get("bindings", [])
                if bindings:
                    name = bindings[0].get("personLabel", {}).get("value", "")
                    start = bindings[0].get("start", {}).get("value", "")
                    if name:
                        result = f"{name} is the current {role_type} of {country}."
                        if start:
                            result += f" In office since {start[:4]}."
                        return result
        except Exception:
            continue
    return ""


# ── Wikipedia ─────────────────────────────────────────────────────────────────

def _wikipedia_direct(topic: str) -> str:
    topic_encoded = urllib.parse.quote(topic.replace(" ", "_"))
    url = WIKIPEDIA_API + topic_encoded
    req = urllib.request.Request(url, headers=HEADERS)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("extract", "")
    except Exception:
        return ""


GENERIC_TITLE_MARKERS = [
    "List of", "President of", "Vice President of",
    "Prime Minister of", "Governor of", "Minister of"
]


def _wikipedia_search(query: str) -> str:
    params = urllib.parse.urlencode({
        "action": "query", "list": "search",
        "srsearch": query, "format": "json", "srlimit": 5,
    })
    req = urllib.request.Request(
        WIKIPEDIA_SEARCH + "?" + params, headers=HEADERS
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            results = data.get("query", {}).get("search", [])
            if not results:
                return ""
            ordered = sorted(
                results,
                key=lambda r: any(r.get("title","").startswith(m) for m in GENERIC_TITLE_MARKERS)
            )
            for candidate in ordered:
                summary = _wikipedia_direct(candidate.get("title", ""))
                if summary:
                    return summary[:500]
        return ""
    except Exception as e:
        return f"[internet_worker error] {e}"


def _wikipedia(query: str) -> str:
    result = _wikipedia_direct(query)
    if not result:
        result = _wikipedia_search(query)
    return result[:500] if result else ""


# ── source router ─────────────────────────────────────────────────────────────

def _route(query: str) -> str:
    """
    Route to correct source based on SERP_SOURCE constant.
    Wikidata is always tried first for role/person queries — it returns
    structured current data that Wikipedia can't reliably provide.
    Falls back to SERP_FALLBACK if primary returns nothing.
    """
    is_role = any(r in query.lower() for r in ROLE_KEYWORDS)

    # Wikidata first for role queries — best structured source
    if is_role:
        result = _wikidata_role(query)
        if result:
            return result

    # primary source
    if SERP_SOURCE == "tavily":
        result = _tavily(query)
    elif SERP_SOURCE == "wikipedia":
        result = _wikipedia(query)
    else:
        result = ""

    if result and not result.startswith("["):
        return result

    # fallback
    if SERP_FALLBACK == "wikipedia" and SERP_SOURCE != "wikipedia":
        result = _wikipedia(query)

    return result or "No information found for that query."


# ── main entry ────────────────────────────────────────────────────────────────

def search(query: str) -> str:
    clean = _clean_query(query)
    if not clean:
        return "No information found for that query."
    return _route(clean)


def run(query: str = "") -> str:
    return search(query)
