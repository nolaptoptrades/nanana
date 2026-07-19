# PURPOSE: discover workers and build a routing phone book for orchestrator
# RECEIVES: nothing, scans workers directory on load
# PASSES TO: orchestrator.py as routing table
# DEPENDS ON: config/paths.py
# STATUS: done

import importlib.util
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import WORKERS_DIR

_registry = {}


def _load():
    for file in sorted(WORKERS_DIR.glob("*.py")):
        if file.name.startswith("_"):
            continue
        spec = importlib.util.spec_from_file_location(file.stem, file)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
        except Exception:
            continue
        handles = getattr(mod, "HANDLES", None)
        if handles:
            for keyword in handles:
                _registry[keyword.lower()] = mod

    return _registry


def get(keyword: str):
    if not _registry:
        _load()
    return _registry.get(keyword.lower())


def all_workers() -> dict:
    if not _registry:
        _load()
    return dict(_registry)
