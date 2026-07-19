# PURPOSE: run all rules in priority order, return first match or None
# RECEIVES: input string from orchestrator
# PASSES TO: orchestrator as match result or None
# DEPENDS ON: rules/guards.py, rules/commands.py, rules/greetings.py
# STATUS: done

import importlib.util
from pathlib import Path

_RULES_DIR = Path(__file__).resolve().parent
_rules = []


def _load():
    modules = []
    for file in _RULES_DIR.glob("*.py"):
        if file.name.startswith("_") or file.name == "base.py":
            continue
        spec = importlib.util.spec_from_file_location(file.stem, file)
        mod = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(mod)
            if hasattr(mod, "check") and hasattr(mod, "PRIORITY"):
                modules.append(mod)
        except Exception:
            continue
    modules.sort(key=lambda m: m.PRIORITY)
    return modules


def check(input: str):
    global _rules
    if not _rules:
        _rules = _load()

    for rule in _rules:
        result = rule.check(input)
        if result:
            return result

    return None
