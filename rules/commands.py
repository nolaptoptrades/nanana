# PURPOSE: match explicit commands and route to the right worker directly
# RECEIVES: input string from base.py
# PASSES TO: base.py as match result or None
# DEPENDS ON: nothing
# STATUS: done

PRIORITY = 3

_COMMANDS = {
    "run reporter":  {"action": "worker", "target": "reporter"},
    "checkpoint":    {"action": "worker", "target": "stenographer"},
    "show memory":   {"action": "worker", "target": "memory_connector"},
    "show structure":{"action": "worker", "target": "structure_connector"},
}


def check(input: str):
    cleaned = input.strip().lower()
    for command, payload in _COMMANDS.items():
        if cleaned == command:
            return {"matched": True, "result": payload, "rule": f"command:{command}"}
    return None
