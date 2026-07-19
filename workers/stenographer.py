# PURPOSE: append only JSONL writer, the stenographer, all writes go through here
# RECEIVES: file path, type, tags, content from any caller
# PASSES TO: target JSONL file on disk
# DEPENDS ON: config/paths.py
# STATUS: done

import json
from datetime import datetime, timezone
from pathlib import Path

HANDLES = ["log", "write", "append", "stenographer"]

VALID_TYPES = {"interaction", "decision", "state", "intent", "profile"}


def append(file: Path | str, type: str, tags: list, content: dict) -> dict:
    if type not in VALID_TYPES:
        raise ValueError(f"Invalid type '{type}'. Must be one of: {VALID_TYPES}")

    if not isinstance(tags, list):
        raise ValueError(f"tags must be a list, got {tags.__class__.__name__}")

    if not isinstance(content, dict):
        raise ValueError(f"content must be a dict, got {content.__class__.__name__}")

    entry = {
        "ts":      datetime.now(timezone.utc).isoformat(),
        "type":    type,
        "tier":    "hot",
        "tags":    tags,
        "content": content,
    }

    file = Path(file)
    file.parent.mkdir(parents=True, exist_ok=True)

    # write to temp first to avoid partial writes on failure
    tmp = file.with_suffix(".tmp")
    try:
        line = json.dumps(entry, ensure_ascii=False) + "\n"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(line)
        with open(tmp, "r", encoding="utf-8") as src, \
             open(file, "a", encoding="utf-8") as dst:
            dst.write(src.read())
    except Exception as e:
        raise IOError(f"stenographer failed to write to {file}: {e}") from e
    finally:
        if tmp.exists():
            tmp.unlink()

    return entry


def read_last(file: Path | str, n: int = 5) -> list:
    file = Path(file)
    if not file.exists():
        return []

    lines = file.read_text(encoding="utf-8").splitlines()
    tail = lines[-n:] if len(lines) >= n else lines

    entries = []
    for line in tail:
        line = line.strip()
        if not line:
            continue
        try:
            entry = json.loads(line)
            # skip entries predating the locked envelope schema
            if not all(k in entry for k in ("ts", "type", "tier", "tags", "content")):
                continue
            entries.append(entry)
        except json.JSONDecodeError:
            continue

    return entries


def append_and_curate(file, type: str, tags: list, content: dict) -> dict:
    entry = append(file, type, tags, content)
    # only curate memory log — not session or structure
    from config.paths import MEMORY_LOG, TEMP_MEMORY_LOG
    if Path(file) == TEMP_MEMORY_LOG:
        import threading
        from workers.curator import sanitize_and_tag
        t = threading.Thread(target=sanitize_and_tag, daemon=True)
        t.start()
    return entry
