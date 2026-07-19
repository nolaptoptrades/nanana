# PURPOSE: classify whether user input needs an internet fact-lookup, single narrow job
# RECEIVES: raw user input string from orchestrator
# PASSES TO: orchestrator as decision dict — needs_fetch bool, search_query string
# DEPENDS ON: config/constants.py, config/prompts.py
# VERSION: 0.0.1
# STATUS: testing

import json
import time
import urllib.request
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.constants import OLLAMA_HOST, GATEKEEPER_MODEL, BRAIN_TIMEOUT
from config.prompts import gatekeeper_prompt
from datetime import date

_debug = {}


def last_debug() -> dict:
    return _debug


def _call_ollama(prompt: str) -> dict:
    payload = json.dumps({
        "model":    GATEKEEPER_MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "stream":   False,
        "options":  {"num_predict": 40}
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=BRAIN_TIMEOUT) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return {
            "content":     data["message"]["content"].strip(),
            "tokens_in":   data.get("prompt_eval_count"),
            "tokens_out":  data.get("eval_count"),
            "done_reason": data.get("done_reason"),
        }


def check(input: str) -> dict:
    start = time.time()
    today = date.today().strftime("%B %d, %Y")
    prompt = gatekeeper_prompt(today, input)

    try:
        result = _call_ollama(prompt)
        raw = result["content"]
    except Exception as e:
        elapsed = time.time() - start
        _debug.update({"raw": f"[gatekeeper error] {e}", "elapsed": elapsed, "needs_fetch": False})
        return {"needs_fetch": False, "query": ""}

    elapsed = time.time() - start

    needs_fetch = "DECISION: YES" in raw.upper() or "DECISION:YES" in raw.upper()
    query = ""
    for line in raw.splitlines():
        if line.strip().upper().startswith("QUERY:"):
            query = line.split(":", 1)[1].strip()
            break

    if needs_fetch and not query:
        query = input

    _debug.update({
        "raw":           raw,
        "elapsed":       elapsed,
        "needs_fetch":   needs_fetch,
        "query":         query,
        "model":         GATEKEEPER_MODEL,
        "model_params":  {"num_predict": 40},
        "tokens_in":     result.get("tokens_in"),
        "tokens_out":    result.get("tokens_out"),
        "done_reason":   result.get("done_reason"),
    })

    return {"needs_fetch": needs_fetch, "query": query}
