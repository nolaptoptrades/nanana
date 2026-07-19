# PURPOSE: match greetings and return canned response without waking brain
# RECEIVES: input string from base.py
# PASSES TO: base.py as match result or None
# DEPENDS ON: nothing
# STATUS: done

PRIORITY = 4

_GREETINGS = {"hi", "hello", "hey", "yo", "sup", "good morning", "good evening", "good afternoon"}


def check(input: str):
    cleaned = input.strip().lower().rstrip("!.,")
    if cleaned in _GREETINGS:
        return {"matched": True, "result": "Hey. What are we building?", "rule": "greeting"}
    return None
