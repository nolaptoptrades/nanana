# PURPOSE: main chat brain, nanana's voice, context aware, per-interaction stateless
# RECEIVES: input string and context list from orchestrator
# PASSES TO: orchestrator as response string OR tool_call dict
# DEPENDS ON: config/constants.py, config/prompts.py
# STATUS: done

import json
import time
import re
import urllib.request
from datetime import date
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.constants import (
    OLLAMA_HOST, DEFAULT_MODEL, MAX_RESPONSE_TOKENS,
    BRAIN_TIMEOUT, MAX_CONTEXT_RESPONSE_CHARS
)
from config.prompts import main_brain_system_prompt

CHAT_CONTEXT_TYPES = {"interaction"}
PROFILE_TYPES      = {"profile"}

# tool definitions — passed to Ollama native tool calling API
# brain uses its trained tool-use pathway, not text signal parsing
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "fetch",
            "description": (
                "Fetch current information from the internet. "
                "Use when you need real-world facts that may have changed since your training: "
                "current leaders/positions, prices, recent events, sports results."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "short search query e.g. 'president indonesia 2026'"
                    }
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "recall",
            "description": (
                "Recall past conversations from memory. "
                "Use when the user references something discussed earlier "
                "(e.g. 'do you remember', 'we talked about', 'earlier you said')."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "topic keyword to search e.g. 'world cup'"
                    }
                },
                "required": ["topic"]
            }
        }
    }
]

_debug = {}


def last_debug() -> dict:
    return _debug


def _format_context(context: list) -> str:
    """Format context list into a structured string for the brain."""
    personality_lines = []
    conversation_lines = []
    knowledge_blocks = []

    for entry in context:
        etype   = entry.get("type")
        content = entry.get("content", {})

        if etype in PROFILE_TYPES:
            personality_lines.append(content.get("output", ""))

        elif etype in CHAT_CONTEXT_TYPES:
            inp = content.get("input", "")
            out = content.get("output", "")
            if not inp or not out:
                continue

            # special blocks pass through as raw text
            if inp in ("[KNOWLEDGE]", "[MEMORY]", "[TOPICS]", "[CONTEXT]"):
                knowledge_blocks.append(out)
                continue

            if any(x in out for x in ["[stub brain]", "[ollama_brain", "[main_brain", "worker '", "Input is empty"]):
                continue
            out_trimmed = out.split("\n")[0][:MAX_CONTEXT_RESPONSE_CHARS]
            conversation_lines.append(">> " + inp)
            conversation_lines.append("Nanana: " + out_trimmed)

    block = ""
    if personality_lines:
        block += "Personality and user:\n" + "\n".join(personality_lines) + "\n\n"
    if knowledge_blocks:
        block += "\n\n".join(knowledge_blocks) + "\n\n"
    if conversation_lines:
        block += "Previous conversation:\n" + "\n".join(conversation_lines)
    else:
        block += "Previous conversation:\nNo previous conversation."

    return block


def run(input: str, context: list) -> str:
    """
    Main brain call. Returns either:
    - response string (direct answer)
    - "__TOOL__:fetch:<query>" if brain wants to fetch
    - "__TOOL__:recall:<topic>" if brain wants to recall
    Orchestrator catches __TOOL__ prefix and handles accordingly.
    """
    context_block = _format_context(context)
    today         = date.today().strftime("%B %d, %Y")
    system_prompt = main_brain_system_prompt(today)

    prompt = (
        "[Today is " + today + ".]\n\n"
        + context_block + "\n\n"
        ">> " + input + "\n"
        "Nanana:"
    )

    messages = [{"role": "user", "content": prompt}]

    payload = json.dumps({
        "model":    DEFAULT_MODEL,
        "messages": messages,
        "system":   system_prompt,
        "tools":    TOOLS,
        "stream":   False,
        "options":  {
            "num_predict": MAX_RESPONSE_TOKENS,
            "stop": [">>", "\n>>", "\n[you]", "Nanana:", "\nNanana:", "F:", "\nF:"],
        }
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=BRAIN_TIMEOUT) as resp:
            data    = json.loads(resp.read().decode("utf-8"))
            elapsed = time.time() - start
            msg     = data.get("message", {})

            tokens_in   = data.get("prompt_eval_count")
            tokens_out  = data.get("eval_count")
            done_reason = data.get("done_reason")

            # check for native tool call first
            tool_calls = msg.get("tool_calls", [])
            if tool_calls:
                first = tool_calls[0].get("function", {})
                tool_name = first.get("name", "")
                tool_args = first.get("arguments", {})

                _debug.update({
                    "context_count": len(context),
                    "context_block": context_block,
                    "system_prompt": system_prompt,
                    "raw":           f"[tool_call:{tool_name}] {tool_args}",
                    "raw_output":    f"[tool_call:{tool_name}] {tool_args}",
                    "elapsed":       elapsed,
                    "model":         DEFAULT_MODEL,
                    "model_params":  {"num_predict": MAX_RESPONSE_TOKENS},
                    "tokens_in":     tokens_in,
                    "tokens_out":    tokens_out,
                    "done_reason":   "tool_call",
                    "tool_name":     tool_name,
                    "tool_args":     tool_args,
                })

                # return structured signal for orchestrator to handle
                if tool_name == "fetch":
                    query = tool_args.get("query", input)
                    return f"__TOOL__:fetch:{query}"
                elif tool_name == "recall":
                    topic = tool_args.get("topic", "")
                    return f"__TOOL__:recall:{topic}"

            # regular text response
            raw = msg.get("content", "").strip()
            raw = re.sub(r'^\[F:\s*', '', raw)
            raw = re.sub(r'^\[Nanana:\s*', '', raw)
            raw = re.sub(r'\]$', '', raw).strip()

            _debug.update({
                "context_count": len(context),
                "context_block": context_block,
                "system_prompt": system_prompt,
                "prompt":        prompt,
                "raw":           raw,
                "raw_output":    raw,
                "elapsed":       elapsed,
                "model":         DEFAULT_MODEL,
                "model_params":  {"num_predict": MAX_RESPONSE_TOKENS},
                "tokens_in":     tokens_in,
                "tokens_out":    tokens_out,
                "done_reason":   done_reason,
            })

            return raw

    except Exception as e:
        _debug.update({"error": str(e)})
        return f"[main_brain error] {e}"


def run_with_tool_result(input: str, context: list,
                          tool_name: str, tool_result: str) -> str:
    """
    Brain pass 2 — called after tool execution.
    Sends tool result as role:tool message in native format.
    Brain was trained to answer from tool results — this is the correct channel.
    """
    context_block = _format_context(context)
    today         = date.today().strftime("%B %d, %Y")
    system_prompt = main_brain_system_prompt(today)

    prompt = (
        "[Today is " + today + ".]\n\n"
        + context_block + "\n\n"
        ">> " + input + "\n"
        "[Use the tool result above to answer. Respond as Nanana — stay in character.]\n"
        "Nanana:"
    )

    # native tool calling message format:
    # user → assistant (tool_call) → tool (result) → assistant (final answer)
    messages = [
        {"role": "user",      "content": prompt},
        {"role": "assistant", "content": "", "tool_calls": [{
            "function": {"name": tool_name, "arguments": {}}
        }]},
        {"role": "tool",      "content": tool_result},
    ]

    payload = json.dumps({
        "model":    DEFAULT_MODEL,
        "messages": messages,
        "system":   system_prompt,
        "stream":   False,
        "options":  {
            "num_predict": MAX_RESPONSE_TOKENS,
            "stop": [">>", "\n>>", "Nanana:", "\nNanana:", "F:", "\nF:"],
        }
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{OLLAMA_HOST}/api/chat",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST"
    )

    start = time.time()
    try:
        with urllib.request.urlopen(req, timeout=BRAIN_TIMEOUT) as resp:
            data    = json.loads(resp.read().decode("utf-8"))
            elapsed = time.time() - start
            msg     = data.get("message", {})
            raw     = msg.get("content", "").strip()
            raw = re.sub(r'^\[F:\s*', '', raw)
            raw = re.sub(r'^\[Nanana:\s*', '', raw)
            raw = re.sub(r'\]$', '', raw).strip()

            _debug.update({
                "raw":          raw,
                "raw_output":   raw,
                "elapsed":      elapsed,
                "tokens_in":    data.get("prompt_eval_count"),
                "tokens_out":   data.get("eval_count"),
                "done_reason":  data.get("done_reason"),
                "tool_result":  tool_result[:200],
            })

            return raw
    except Exception as e:
        _debug.update({"error": str(e)})
        return f"[main_brain error] {e}"
