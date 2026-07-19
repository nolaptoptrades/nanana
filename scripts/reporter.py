# PURPOSE: scan all project py files, read top comment block, overwrite structure.jsonl with fresh snapshot
# RECEIVES: nothing, runs against project root
# PASSES TO: logs/structure.jsonl
# DEPENDS ON: config/paths.py
# STATUS: done

import json
from datetime import datetime, timezone
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import BASE, STRUCTURE_LOG

COMMENT_KEYS = {"PURPOSE", "RECEIVES", "PASSES TO", "DEPENDS ON", "STATUS"}

EXCLUDE_DIRS = {"venv", ".venv", "__pycache__", ".git"}


def read_comment_block(file: Path) -> dict:
    block = {}
    try:
        with open(file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line.startswith("#"):
                    break
                if ":" in line:
                    _, rest = line.split("#", 1)
                    if ":" in rest:
                        key, val = rest.split(":", 1)
                        key = key.strip()
                        if key in COMMENT_KEYS:
                            block[key.lower().replace(" ", "_")] = val.strip()
    except Exception:
        pass
    return block


def scan() -> list:
    records = []
    for file in sorted(BASE.rglob("*.py")):
        if any(ex in file.parts for ex in EXCLUDE_DIRS):
            continue
        relative = str(file.relative_to(BASE))
        block = read_comment_block(file)
        records.append({
            "ts":      datetime.now(timezone.utc).isoformat(),
            "type":    "state",
            "tier":    "hot",
            "tags":    ["structure", relative],
            "content": {
                "file":       relative,
                "purpose":    block.get("purpose", ""),
                "receives":   block.get("receives", ""),
                "passes_to":  block.get("passes_to", ""),
                "depends_on": block.get("depends_on", ""),
                "status":     block.get("status", ""),
            }
        })
    return records


def report():
    records = scan()

    with open(STRUCTURE_LOG, "w", encoding="utf-8") as f:
        for record in records:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")

    print(f"reporter: {len(records)} files snapshotted → {STRUCTURE_LOG}")


if __name__ == "__main__":
    report()
