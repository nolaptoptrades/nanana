# PURPOSE: record a structured, step-by-step trace of every brain/worker call within
#          a single interaction — raw input, raw output, duration, in sequence.
#          This is production "flight recorder" data, distinct from clean isolation tests.
# RECEIVES: step records from orchestrator.py as each pipeline stage executes
# PASSES TO: logs/experiments/traces.jsonl, and in-memory for live debug display
# DEPENDS ON: config/paths.py
# VERSION: 0.0.1
# STATUS: testing

import json
import time
from datetime import datetime, timezone
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config.paths import LOGS_DIR

TRACE_LOG = LOGS_DIR / "experiments" / "traces.jsonl"

_current_trace = None


def start_trace(user_input: str):
    """Call once at the very start of orchestrator.run(). Resets the active trace."""
    global _current_trace
    _current_trace = {
        "ts":         datetime.now(timezone.utc).isoformat(),
        "user_input": user_input,
        "steps":      [],
        "final_response": None,
        "total_time": None,
        "_start":     time.time(),
    }


def record_step(module: str, raw_input: str, raw_output: str, duration: float,
                 extra: dict = None, model: str = None, model_params: dict = None,
                 tokens_in: int = None, tokens_out: int = None, done_reason: str = None,
                 pre_strip_output: str = None, context_sent: str = None):
    """
    Call after every brain/worker call. module = e.g. 'gatekeeper', 'internet_worker',
    'librarian', 'main_brain_pass_1', 'main_brain_pass_2', 'rule_check'.
    raw_input/raw_output = the ACTUAL prompt/response for that specific call, always
    stored in full here — truncation for console display happens only in
    last_trace_pretty(), never in what gets written to disk.

    model           — exact model checkpoint used for this call, e.g. "qwen2.5:1.5b"
                      (None for deterministic worker/rule steps that don't call a model)
    model_params    — dict of Ollama call options actually used, e.g. {"num_predict": 40}
    tokens_in       — prompt_eval_count from Ollama's response (input tokens consumed)
    tokens_out      — eval_count from Ollama's response (output tokens generated)
    done_reason     — Ollama's stop reason: "stop" (natural end) or "length" (hit
                      num_predict ceiling) — tells you WHY generation stopped, distinct
                      from token count which only tells you HOW MUCH was generated
    pre_strip_output — brain's raw output BEFORE signal stripping ([FETCH:]/[RECALL:]).
                      Lets you see exactly what the brain emitted, not just what was
                      passed downstream. Stored as 'raw_output' in the trace step.
    context_sent    — full assembled context string actually handed to the brain for
                      this call. Stored in full on disk; truncated with explicit char
                      count in console display so you know exactly what was cut.
    """
    if _current_trace is None:
        return
    step = {
        "ts":       datetime.now(timezone.utc).isoformat(),
        "module":   module,
        "input":    raw_input,
        "duration": round(duration, 3),
    }
    if pre_strip_output is not None:
        # brain emitted a signal — raw_output is pre-strip, output is post-strip
        step["raw_output"] = pre_strip_output
        step["output"]     = raw_output
    else:
        # no signal stripping — just store once as raw_output
        step["raw_output"] = raw_output
    if context_sent is not None:
        step["context_sent"] = context_sent
    if model is not None:
        step["model"] = model
    if model_params is not None:
        step["model_params"] = model_params
    if tokens_in is not None or tokens_out is not None:
        step["tokens"] = {"in": tokens_in, "out": tokens_out}
    if done_reason is not None:
        step["done_reason"] = done_reason
    if extra:
        step["extra"] = extra
    _current_trace["steps"].append(step)


def end_trace(final_response: str) -> dict:
    """Call once at the very end of orchestrator.run(), right before returning.
    Persists the completed trace to disk and returns it for live debug display."""
    global _current_trace
    if _current_trace is None:
        return {}

    _current_trace["final_response"] = final_response
    _current_trace["total_time"] = round(time.time() - _current_trace["_start"], 3)
    trace = {k: v for k, v in _current_trace.items() if not k.startswith("_")}

    TRACE_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(TRACE_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(trace, ensure_ascii=False) + "\n")

    _current_trace = None
    return trace


def last_trace_pretty(trace: dict, console_limit: int = 300) -> str:
    """Format a trace dict as readable multi-line text for debug console output.
    Truncates long input/output for console readability — the full untruncated
    text always remains in the persisted traces.jsonl file, never lost.
    console_limit controls truncation per field; default 300 chars.
    Truncation is shown explicitly as [...N chars cut] so you know exactly
    what was dropped and can cross-reference traces.jsonl for the full text."""

    def _clip(text: str, limit: int) -> str:
        if not text:
            return ""
        text = str(text)
        if len(text) <= limit:
            return text
        cut = len(text) - limit
        return text[:limit] + f"  [...{cut} chars cut]"

    lines = [f"USER INPUT: {trace.get('user_input', '')}"]
    for i, step in enumerate(trace.get("steps", []), 1):
        lines.append(f"\n  [{i}] {step['module']}  ({step['duration']}s)")

        # show raw signal in output if present, before stripping note
        raw_out = step.get("raw_output")
        display_out = step.get("output", "")
        if raw_out and raw_out != display_out:
            lines.append(f"      RAW: {_clip(raw_out, console_limit)}")
        lines.append(f"      IN:  {_clip(step.get('input', ''), console_limit)}")
        lines.append(f"      OUT: {_clip(display_out, console_limit)}")

        # show context summary if present — entry-by-entry for clarity
        if step.get("context_sent"):
            ctx = step["context_sent"]
            if isinstance(ctx, list):
                lines.append(f"      CTX: {len(ctx)} entries")
                for i, entry in enumerate(ctx):
                    preview = _clip(entry.get("preview", ""), 80)
                    lines.append(f"        [{i}] {entry.get('type','?'):12} {entry.get('chars',0):4}chars  {preview}")
            else:
                # legacy string format
                lines.append(f"      CTX: {_clip(str(ctx), console_limit)}")

        meta_bits = []
        if step.get("model"):
            meta_bits.append(f"model={step['model']}")
        if step.get("tokens"):
            t = step["tokens"]
            meta_bits.append(f"tokens_in={t.get('in')} tokens_out={t.get('out')}")
        if step.get("done_reason"):
            meta_bits.append(f"done_reason={step['done_reason']}")
        if meta_bits:
            lines.append(f"      META: {' | '.join(meta_bits)}")

        if step.get("extra"):
            lines.append(f"      EXTRA: {step['extra']}")

    lines.append(f"\nFINAL RESPONSE: {trace.get('final_response', '')}")
    lines.append(f"TOTAL TIME: {trace.get('total_time', 0)}s")
    return "\n".join(lines)
