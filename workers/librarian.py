# PURPOSE: search archive and master logs for entries matching a keyword, no index, direct search
# RECEIVES: query string from orchestrator
# PASSES TO: orchestrator as list of matching entries
# DEPENDS ON: config/paths.py
# VERSION: 0.0.1
# STATUS: done

import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import ARCHIVE_LOG, MASTER_LOG

HANDLES = ["recall", "librarian", "remember"]

MAX_RESULTS = 5


def _read_all(file: Path) -> list:
    if not file.exists():
        return []
    lines = file.read_text(encoding="utf-8").splitlines()
    entries = []
    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entries.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return entries


def _matches(entry: dict, keywords: list) -> bool:
    tags    = [t.lower() for t in entry.get("tags", [])]
    content = entry.get("content", {})
    text    = (content.get("input", "") + " " + content.get("output", "")).lower()

    for kw in keywords:
        kw = kw.lower().strip()
        if not kw:
            continue
        if kw in tags or kw in text:
            return True
    return False


def recall(query: str) -> list:
    keywords = query.lower().replace(",", " ").split()
    # drop common filler words
    filler = {"the", "a", "an", "about", "what", "when", "where", "we", "did", "talk",
              "remember", "recall", "previous", "earlier", "before", "is", "of", "on"}
    keywords = [k for k in keywords if k not in filler and len(k) > 2]

    if not keywords:
        return []

    seen_ts = set()
    results = []

    for source in (ARCHIVE_LOG, MASTER_LOG):
        for entry in _read_all(source):
            ts = entry.get("ts")
            if ts in seen_ts:
                continue
            if _matches(entry, keywords):
                seen_ts.add(ts)
                results.append(entry)

    results = sorted(results, key=lambda e: e.get("ts", ""), reverse=True)
    return results[:MAX_RESULTS]


def run(query: str) -> str:
    results = recall(query)
    if not results:
        return "No matching memories found."
    lines = []
    for e in results:
        content = e.get("content", {})
        lines.append(f"{content.get('input','')} -> {content.get('output','')[:100]}")
    return "\n".join(lines)
