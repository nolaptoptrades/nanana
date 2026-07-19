# PURPOSE: compress multiple memory entries on the same topic into one digest sentence
# RECEIVES: list of entries and a tag from curator
# PASSES TO: curator as digest string
# DEPENDS ON: config/constants.py, config/prompts.py
# STATUS: done

import json
import urllib.request
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.constants import OLLAMA_HOST, SUMMARIZER_MODEL, BRAIN_TIMEOUT
from config.prompts import summarizer_prompt


def _format_exchanges(entries: list) -> str:
    lines = []
    for entry in entries:
        content = entry.get("content", {})
        inp = content.get("input", "")
        out = content.get("output", "")
        if inp and out:
            lines.append("user: " + inp)
            lines.append("nanana: " + out[:120])
    return "\n".join(lines)


def summarize(entries: list, tag: str) -> str:
    formatted = _format_exchanges(entries)
    if not formatted:
        return ""

    prompt = summarizer_prompt(formatted)

    payload = json.dumps({
        "model":    SUMMARIZER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream":   False,
        "options":  {"num_predict": 80}
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=BRAIN_TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data["message"]["content"].strip()
    except Exception as e:
        return f"[summarizer error] {e}"
