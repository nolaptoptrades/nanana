# PURPOSE: quality gate for memory.jsonl, sanitize, tag, route to master, trigger summarizer
# RECEIVES: nothing, reads memory.jsonl directly
# PASSES TO: logs/archive.jsonl, logs/noise.jsonl, logs/master.jsonl, brains/summarizer.py
# DEPENDS ON: config/paths.py, config/constants.py, brains/tagger.py, brains/summarizer.py
# STATUS: done

import json
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import MEMORY_LOG, TEMP_MEMORY_LOG, ARCHIVE_LOG, NOISE_LOG, MASTER_LOG
from config.constants import SUMMARIZE_THRESHOLD, MIN_SIGNAL_LENGTH

HANDLES = ["curate", "curator", "sanitize"]

NOISE_PATTERNS = [
    "[F]:",
    "How can I assist you further",
    "What would you like to know",
    "Is there anything else",
    "What specifically would you like",
    "Let me tell you",
    "I do not have personal",
    "I don't have personal",
    "I cannot form an opinion",
    "I don't serve physical",
    "I am Qwen",
    "I am an AI",
    "as an AI",
    "As an AI",
    "[internet_worker error]",
    "[main_brain error]",
    "[summarizer error]",
    "[tagger error]",
    "[stub brain]",
    "worker '",
    "not found or has no run",
    "Input is empty.",
    "Input too short.",
    "[live search result for:",
    "I'm unable",
    "I am unable",
    "I don't have real-time",
    "I cannot",
]


def _is_noise(entry: dict) -> bool:
    content = entry.get("content", {})
    out     = content.get("output", "") or content.get("summary", "")
    if any(p in out for p in NOISE_PATTERNS):
        return True
    if len(out.strip()) < MIN_SIGNAL_LENGTH:
        return True
    return False


def _append_to(file: Path, entry: dict):
    file.parent.mkdir(parents=True, exist_ok=True)
    with open(file, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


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


def _write_all(file: Path, entries: list):
    file.write_text(
        "\n".join(json.dumps(e, ensure_ascii=False) for e in entries) + "\n",
        encoding="utf-8"
    )


def _log_error(stage: str, entry: dict, error: Exception):
    """
    Curator's own failures need to be visible, not silent.
    Written straight to master.jsonl — tagged 'curator_error' so it's
    queryable the same way as everything else, no new file needed.
    """
    error_entry = {
        "ts":      datetime.now(timezone.utc).isoformat(),
        "type":    "state",
        "tier":    "hot",
        "tags":    ["curator_error", stage],
        "content": {
            "failed_entry_ts": entry.get("ts"),
            "stage":           stage,
            "error":           str(error),
        },
    }
    _append_to(MASTER_LOG, error_entry)


def _get_prev_tag(entries: list) -> str:
    for entry in reversed(entries):
        for tag in entry.get("tags", []):
            if tag not in ("orchestrator", "brain", "rule", "worker",
                           "fetch", "internet", "digest"):
                return tag
    return None


def _tag_count(entries: list) -> dict:
    counts = {}
    for entry in entries:
        for tag in entry.get("tags", []):
            if tag in ("orchestrator", "brain", "rule", "worker",
                       "fetch", "internet", "digest", "untagged"):
                continue
            counts[tag] = counts.get(tag, 0) + 1
    return counts


def _apply_tag(entries: list, ts: str, topic_tag: str) -> list:
    for entry in entries:
        if entry.get("ts") == ts:
            if topic_tag not in entry["tags"]:
                entry["tags"].append(topic_tag)
    return entries


def sanitize_and_tag() -> dict:
    from brains.tagger import tag as tag_exchange

    # A4: read from staging buffer (raw writes), promote clean to read source
    entries  = _read_all(TEMP_MEMORY_LOG)
    clean    = []
    noise    = []
    failed   = 0

    existing_master_ts  = {e.get("ts") for e in _read_all(MASTER_LOG)}
    existing_archive_ts = {e.get("ts") for e in _read_all(ARCHIVE_LOG)}
    existing_memory_ts  = {e.get("ts") for e in _read_all(MEMORY_LOG)}

    prev_tag = _get_prev_tag(entries)

    for entry in entries:
        if _is_noise(entry):
            noise.append(entry)
            # still write to master — noise is data too
            if entry.get("ts") not in existing_master_ts:
                entry_copy = dict(entry)
                entry_copy["tags"] = entry["tags"] + ["noise"]
                _append_to(MASTER_LOG, entry_copy)
            continue

        # tag the entry — isolated per-entry, one bad call must not
        # abort the whole batch (this was the root cause of entries
        # piling up unprocessed in memory.jsonl)
        content  = entry.get("content", {})
        inp      = content.get("input", "")
        out      = content.get("output", "")
        context  = [e for e in clean[-3:]] if clean else []

        try:
            topic = tag_exchange(inp, out, prev_tag=prev_tag, context_exchanges=context)
            if topic not in entry["tags"]:
                entry["tags"].append(topic)
            prev_tag = topic
        except Exception as e:
            failed += 1
            _log_error("tagger", entry, e)
            if "tagger_failed" not in entry["tags"]:
                entry["tags"].append("tagger_failed")
            # prev_tag intentionally left unchanged — a failed call
            # shouldn't corrupt topic continuity for the next entry

        # entry proceeds regardless of tag success/failure — a flaky
        # model call should not block real conversation data from
        # reaching archive/master
        clean.append(entry)

        if entry.get("ts") not in existing_master_ts:
            _append_to(MASTER_LOG, entry)

        if entry.get("ts") not in existing_archive_ts:
            _append_to(ARCHIVE_LOG, entry)

        # A4: promote clean entry to curated read source (memory.jsonl)
        # this is what context assembly and memory_connector read from
        if entry.get("ts") not in existing_memory_ts:
            _append_to(MEMORY_LOG, entry)

    for e in noise:
        _append_to(NOISE_LOG, e)

    # A4: clear staging buffer after processing — entries now live in
    # memory.jsonl (clean) or noise.jsonl (rejected). Staging stays lean.
    _write_all(TEMP_MEMORY_LOG, [])

    # check and compress any tags that hit threshold
    tags = needs_summarize()
    for tag in tags:
        compress(tag)

    return {
        "kept":       len(clean),
        "noise":      len(noise),
        "failed":     failed,
        "summarized": tags,
    }


def needs_summarize() -> list:
    entries = _read_all(MEMORY_LOG)
    counts  = _tag_count(entries)
    return [tag for tag, count in counts.items() if count >= SUMMARIZE_THRESHOLD]


def compress(tag: str):
    from brains.summarizer import summarize

    entries     = _read_all(MEMORY_LOG)
    tag_entries = [e for e in entries if tag in e.get("tags", [])]
    other       = [e for e in entries if tag not in e.get("tags", [])]

    if len(tag_entries) < SUMMARIZE_THRESHOLD:
        return

    try:
        digest_text = summarize(tag_entries, tag)
    except Exception as e:
        _log_error("summarizer", {"ts": None}, e)
        return

    if not digest_text or "[summarizer error]" in digest_text:
        return

    digest = {
        "ts":      datetime.now(timezone.utc).isoformat(),
        "type":    "interaction",
        "tier":    "hot",
        "tags":    ["digest", tag],
        "content": {
            "input":  f"[digest of {len(tag_entries)} exchanges tagged: {tag}]",
            "output": digest_text,
            "source": "summarizer",
            "rule":   None,
        }
    }

    for e in tag_entries:
        existing_archive_ts = {ex.get("ts") for ex in _read_all(ARCHIVE_LOG)}
        if e.get("ts") not in existing_archive_ts:
            _append_to(ARCHIVE_LOG, e)

    _append_to(MASTER_LOG, digest)
    _write_all(MEMORY_LOG, other + [digest])


def run(query: str = "") -> str:
    result = sanitize_and_tag()
    tags   = needs_summarize()

    for tag in tags:
        compress(tag)

    return (
        f"curator: kept={result['kept']} noise={result['noise']} "
        f"failed={result['failed']} summarized={tags}"
    )
