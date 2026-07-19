# PURPOSE: single source of truth for all paths, nothing hardcoded elsewhere
# RECEIVES: nothing, imported by other modules
# PASSES TO: any module that needs a file path
# DEPENDS ON: nothing
# STATUS: done

from pathlib import Path

# Project root — everything resolves from here
BASE = Path(__file__).resolve().parent.parent

# Logs directory
LOGS_DIR = BASE / "logs"

# Core log files
SESSION_LOG   = LOGS_DIR / "session.jsonl"
STRUCTURE_LOG = LOGS_DIR / "structure.jsonl"
CONTEXT_DOC   = LOGS_DIR / "context.md"
MEMORY_LOG    = LOGS_DIR / "memory.jsonl"       # curated read source — what brain context assembly reads
TEMP_MEMORY_LOG = LOGS_DIR / "temp_memory.jsonl" # raw write staging — brain never reads this directly

# Curator logs
ARCHIVE_LOG   = LOGS_DIR / "archive.jsonl"
NOISE_LOG     = LOGS_DIR / "noise.jsonl"
MASTER_LOG    = LOGS_DIR / "master.jsonl"

# Memory tiers — directories, created if missing
HOT_DIR  = LOGS_DIR / "hot"
WARM_DIR = LOGS_DIR / "warm"
COLD_DIR = LOGS_DIR / "cold"

# Index file — built by index_worker later
INDEX_FILE = LOGS_DIR / "index.jsonl"

# Source directories
WORKERS_DIR    = BASE / "workers"
CORE_DIR       = BASE / "core"
CONFIG_DIR     = BASE / "config"
RULES_DIR      = BASE / "rules"
SCRIPTS_DIR    = BASE / "scripts"
CONNECTORS_DIR = BASE / "connectors"

# Ensure runtime directories exist
for _dir in [LOGS_DIR, HOT_DIR, WARM_DIR, COLD_DIR]:
    _dir.mkdir(parents=True, exist_ok=True)
