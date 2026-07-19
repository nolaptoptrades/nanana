# PURPOSE: read one exchange and return a single lowercase topic tag
# RECEIVES: input string, output string, previous tag from curator
# PASSES TO: curator as tag string
# DEPENDS ON: config/constants.py, config/prompts.py
# STATUS: done

import json
import urllib.request
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.constants import OLLAMA_HOST, TAGGER_MODEL, BRAIN_TIMEOUT
from config.prompts import tagger_shift_prompt, tagger_prompt

DEFAULT_TAG = "untagged"
TAG_PATTERN = set("abcdefghijklmnopqrstuvwxyz0123456789")


def _is_valid_tag(tag: str) -> bool:
    tag = tag.strip().lower()
    if not tag or len(tag) > 30:
        return False
    return all(c in TAG_PATTERN for c in tag)


def _call_ollama(prompt: str) -> str:
    payload = json.dumps({
        "model":    TAGGER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream":   False,
        "options":  {"num_predict": 10}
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
            return data["message"]["content"].strip().lower().split()[0]
    except Exception:
        return DEFAULT_TAG


def tag(inp: str, out: str, prev_tag: str = None, context_exchanges: list = None) -> str:
    if prev_tag and prev_tag != DEFAULT_TAG:
        shift = _call_ollama(tagger_shift_prompt(prev_tag, inp, out))
        if "no" in shift:
            return prev_tag

    context_block = ""
    if context_exchanges:
        lines = []
        for e in context_exchanges[-2:]:
            c = e.get("content", {})
            if c.get("input") and c.get("output"):
                lines.append("user: " + c["input"])
                lines.append("nanana: " + c["output"][:80])
        context_block = "\n".join(lines) + "\n\n" if lines else ""

    result = _call_ollama(tagger_prompt(context_block, inp, out))
    return result if _is_valid_tag(result) else DEFAULT_TAG
