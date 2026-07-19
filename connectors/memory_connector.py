# PURPOSE: fetch entries from memory.jsonl by tag, type, or recency
# RECEIVES: query params from query_engine.py
# PASSES TO: query_engine.py as list of envelope dicts
# DEPENDS ON: config/paths.py, workers/stenographer.py
# STATUS: done

import json
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import MEMORY_LOG


def fetch(tags: list = None, type: str = None, last_n: int = None) -> list:
    if not MEMORY_LOG.exists():
        return []

    lines = MEMORY_LOG.read_text(encoding="utf-8").splitlines()
    entries = []

    for line in lines:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
            if not all(k in entry for k in ("ts", "type", "tier", "tags", "content")):
                continue
            entries.append(entry)
        except json.JSONDecodeError:
            continue

    if type:
        entries = [e for e in entries if e["type"] == type]

    if tags:
        entries = [e for e in entries if any(t in e["tags"] for t in tags)]

    entries = sorted(entries, key=lambda e: e["ts"])

    if last_n:
        entries = entries[-last_n:]

    return entries
