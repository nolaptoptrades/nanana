# PURPOSE: read personality and user files, return as context for brain injection
# RECEIVES: nothing
# PASSES TO: query_engine.py as context entries
# DEPENDS ON: config/paths.py
# STATUS: done

from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import BASE

PERSONALITY_DIR = BASE / "personality"
NANANA_FILE     = PERSONALITY_DIR / "nanana.md"
USER_FILE       = PERSONALITY_DIR / "user.md"


def fetch(tags: list = None, type: str = None, last_n: int = None) -> list:
    entries = []

    if NANANA_FILE.exists():
        entries.append({
            "ts":      "",
            "type":    "profile",
            "tier":    "hot",
            "tags":    ["personality", "nanana"],
            "content": {
                "input":  "[nanana personality]",
                "output": NANANA_FILE.read_text(encoding="utf-8").strip(),
                "source": "personality",
                "rule":   None,
            }
        })

    if USER_FILE.exists():
        entries.append({
            "ts":      "",
            "type":    "profile",
            "tier":    "hot",
            "tags":    ["personality", "user"],
            "content": {
                "input":  "[user profile]",
                "output": USER_FILE.read_text(encoding="utf-8").strip(),
                "source": "personality",
                "rule":   None,
            }
        })

    return entries
