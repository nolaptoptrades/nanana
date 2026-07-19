# PURPOSE: data broker, fetches and assembles context from active sources before brain sees anything
# RECEIVES: query params from orchestrator or caller
# PASSES TO: brain or caller as assembled context package
# DEPENDS ON: config/brains.py, config/paths.py, connectors/*
# STATUS: done

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.brains import SOURCES

_CONNECTORS = {}

if SOURCES.get("memory"):
    from connectors.memory_connector import fetch as _memory_fetch
    _CONNECTORS["memory"] = _memory_fetch

if SOURCES.get("structure"):
    from connectors.structure_connector import fetch as _structure_fetch
    _CONNECTORS["structure"] = _structure_fetch

if SOURCES.get("session"):
    from connectors.session_connector import fetch as _session_fetch
    _CONNECTORS["session"] = _session_fetch

if SOURCES.get("personality"):
    from connectors.personality_connector import fetch as _personality_fetch
    _CONNECTORS["personality"] = _personality_fetch


def query(tags: list = None, type: str = None, last_n: int = None, sources: list = None) -> dict:
    active = sources if sources else list(_CONNECTORS.keys())

    results = {}
    for source in active:
        if source not in _CONNECTORS:
            continue
        results[source] = _CONNECTORS[source](tags=tags, type=type, last_n=last_n)

    return results


def assemble(tags: list = None, type: str = None, last_n: int = None, sources: list = None) -> list:
    results = query(tags=tags, type=type, last_n=last_n, sources=sources)

    combined = []
    for entries in results.values():
        combined.extend(entries)

    combined = sorted(combined, key=lambda e: e["ts"])
    return combined
