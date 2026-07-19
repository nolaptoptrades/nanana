# PURPOSE: receive input, route to rule base then worker or brain, log every interaction with full pipeline trace
# RECEIVES: raw input string from caller
# PASSES TO: rules/base.py, core/registry.py, core/query_engine.py, workers/stenographer.py, core/tracer.py
# DEPENDS ON: rules/base.py, core/registry.py, core/query_engine.py, workers/stenographer.py,
#             workers/librarian.py, workers/internet_worker.py, core/tracer.py, config/paths.py
#             (brains/gatekeeper.py retired 2026-07-06 — replaced by deterministic FETCH_TRIGGERS,
#             same pattern as RECALL_TRIGGERS. See config/constants.py note if reintroduced.)
# VERSION: 0.0.3
# STATUS: done

from pathlib import Path
import re
import time
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from rules import base as rule_base
from core import registry
from core import query_engine
from core import tracer
from workers.stenographer import append_and_curate
from config.paths import MEMORY_LOG, TEMP_MEMORY_LOG
from config.constants import MAIN_BRAIN_CONTEXT_SOURCES, FETCH_TRIGGER_WORDS, RECALL_TRIGGERS

_brain = None
_last_trace = {}

RECALL_PATTERN  = re.compile(r"\[RECALL:\s*(.+)\]", re.IGNORECASE)
RECALL_PATTERN2 = re.compile(r"\[RECALL:\s*(.+)", re.IGNORECASE)

# brain-signaled fetch fallback — mirrors RECALL_PATTERN exactly. Deterministic
# FETCH_TRIGGERS handles obvious cases with zero model cost; this catches
# whatever the brain itself recognizes as needing a lookup that the trigger
# list missed. Same two-layer design as RECALL, brought to parity.
FETCH_PATTERN   = re.compile(r"\[FETCH:\s*(.+)\]", re.IGNORECASE)
FETCH_PATTERN2  = re.compile(r"\[FETCH:\s*(.+)", re.IGNORECASE)

RECALL_PATTERN  = re.compile(r"\[RECALL:\s*(.+)\]", re.IGNORECASE)
RECALL_PATTERN2 = re.compile(r"\[RECALL:\s*(.+)", re.IGNORECASE)
FETCH_PATTERN   = re.compile(r"\[FETCH:\s*(.+)\]", re.IGNORECASE)
FETCH_PATTERN2  = re.compile(r"\[FETCH:\s*(.+)", re.IGNORECASE)


def register_brain(fn):
    global _brain
    _brain = fn


def last_trace() -> dict:
    return _last_trace


def _log(input: str, output: str, rule: str = None, source: str = None):
    append_and_curate(TEMP_MEMORY_LOG, type="interaction", tags=["orchestrator", source or "brain"], content={
        "input":  input,
        "output": output,
        "rule":   rule,
        "source": source,
    })


def _call_brain(input: str, context: list, step_name: str) -> str:
    if _brain is None:
        tracer.record_step(step_name, input, "no brain registered", 0.0)
        return "no brain registered"
    t0 = time.time()
    output = _brain(input, context)
    duration = time.time() - t0

    meta = {}
    try:
        from brains.main_brain import last_debug as main_brain_debug
        dbg = main_brain_debug()
        meta = {
            "model":        dbg.get("model"),
            "model_params": dbg.get("model_params"),
            "tokens_in":    dbg.get("tokens_in"),
            "tokens_out":   dbg.get("tokens_out"),
            "done_reason":  dbg.get("done_reason"),
            "raw_output":   dbg.get("raw_output"),
            "tool_name":    dbg.get("tool_name"),
            "tool_args":    dbg.get("tool_args"),
        }
    except Exception:
        pass

    context_summary = []
    for e in context:
        c = e.get("content", {})
        inp = c.get("input", "")
        out = c.get("output", "")
        if inp in ("[KNOWLEDGE]", "[MEMORY]", "[TOPICS]", "[CONTEXT]"):
            entry_type = inp.strip("[]")
            preview = out[:80].replace("\n", " ")
        elif "nanana personality" in inp.lower() or "nanana" in inp.lower():
            entry_type = "personality"
            preview = out[:80].replace("\n", " ")
        elif "user profile" in inp.lower() or "about f" in out.lower():
            entry_type = "user_profile"
            preview = out[:80].replace("\n", " ")
        elif inp or out:
            entry_type = "exchange"
            preview = f">> {inp[:40]} → {out[:40]}"
        else:
            continue
        context_summary.append({
            "type":    entry_type,
            "chars":   len(out),
            "preview": preview,
            "content": out,
        })

    tracer.record_step(
        step_name, input, output, duration,
        extra={
            "context_entries": len(context),
            "tool_name": meta.get("tool_name"),
            "tool_args": meta.get("tool_args"),
        },
        model=meta.get("model"),
        model_params=meta.get("model_params"),
        tokens_in=meta.get("tokens_in"),
        tokens_out=meta.get("tokens_out"),
        done_reason=meta.get("done_reason"),
        pre_strip_output=meta.get("raw_output"),
        context_sent=context_summary,
    )
    return output


def _call_brain_pass2(input: str, context: list,
                       tool_name: str, tool_result: str, step_name: str) -> str:
    """
    Brain pass 2 — sends tool result via native role:tool message.
    Brain was trained to answer from tool results in this format.
    """
    from brains.main_brain import run_with_tool_result
    t0 = time.time()
    output = run_with_tool_result(input, context, tool_name, tool_result)
    duration = time.time() - t0

    meta = {}
    try:
        from brains.main_brain import last_debug as main_brain_debug
        dbg = main_brain_debug()
        meta = {
            "model":       dbg.get("model"),
            "tokens_in":   dbg.get("tokens_in"),
            "tokens_out":  dbg.get("tokens_out"),
            "done_reason": dbg.get("done_reason"),
            "raw_output":  dbg.get("raw_output"),
        }
    except Exception:
        pass

    tracer.record_step(
        step_name, input, output, duration,
        extra={
            "tool_name":   tool_name,
            "tool_result": tool_result[:150],
        },
        model=meta.get("model"),
        tokens_in=meta.get("tokens_in"),
        tokens_out=meta.get("tokens_out"),
        done_reason=meta.get("done_reason"),
        pre_strip_output=meta.get("raw_output"),
    )
    return output


def _strip_signal(response: str, pattern: str) -> str:
    return re.sub(rf'\[{pattern}:[^\]]*\]\s*', '', response, flags=re.IGNORECASE).strip()


def run(input: str) -> str:
    tracer.start_trace(input)

    t0 = time.time()
    match = rule_base.check(input)
    tracer.record_step("rule_check", input, str(match), time.time() - t0)

    if match:
        result = match["result"]
        rule   = match["rule"]

        if isinstance(result, dict) and result.get("action") == "worker":
            target = result.get("target")
            worker = registry.get(target)
            t0 = time.time()
            if worker and hasattr(worker, "run"):
                output = worker.run(input)
            else:
                output = f"worker '{target}' not found or has no run()"
            tracer.record_step(f"worker:{target}", input, output, time.time() - t0)
            _log(input, output, rule=rule, source="worker")
            _last_trace.clear()
            _last_trace.update(tracer.end_trace(output))
            return output

        _log(input, str(result), rule=rule, source="rule")
        _last_trace.clear()
        _last_trace.update(tracer.end_trace(str(result)))
        return str(result)

    t0 = time.time()
    personality = query_engine.assemble(sources=["personality"])
    memory      = query_engine.assemble(last_n=5, sources=MAIN_BRAIN_CONTEXT_SOURCES)

    # log the ACTUAL assembled text, not just a count — this is what actually
    # gets handed to the brain, and is the only way to verify whether input
    # content itself (not the brain's reasoning) is the source of an issue
    personality_text = "\n---\n".join(
        e.get("content", {}).get("output", "") for e in personality
    )
    memory_text = "\n---\n".join(
        f"[{e.get('content', {}).get('input','')}] -> [{e.get('content', {}).get('output','')}]"
        for e in memory
    )

    # A2: build topic-only standing context from memory tags
    # brain sees topic labels, not full exchanges — keeps context lean and clean
    # full content is only injected on explicit [RECALL:] signal via librarian
    topic_tags = []
    for e in memory:
        for tag in e.get("tags", []):
            if tag not in ("orchestrator", "brain", "rule", "worker", "fetch",
                           "internet", "digest", "noise", "recall", "librarian",
                           "untagged", "tagger_failed", "hot", "warm", "cold"):
                if tag not in topic_tags:
                    topic_tags.append(tag)
    topics_text = ", ".join(topic_tags) if topic_tags else "none yet"
    tracer.record_step(
        "context_assembly",
        "-",
        f"PERSONALITY ({len(personality)} entries):\n{personality_text}\n\n"
        f"TOPICS (from {len(memory)} memory entries): {topics_text}\n\n"
        f"[full memory content kept in memory.jsonl, injected only on RECALL signal]",
        time.time() - t0
    )

    # A2: brain receives personality + topic summary + last-2 curated exchanges
    # last-2 from memory.jsonl (curated source only, never staging) gives
    # conversational thread continuity for follow-ups ("so how is it?")
    # without reintroducing poisoning risk from unfiltered staging buffer
    recent_exchanges = memory[-2:] if len(memory) >= 2 else memory
    recent_text = "\n---\n".join(
        f">> {e.get('content', {}).get('input', '')}\n"
        f"Nanana: {e.get('content', {}).get('output', '')[:200]}"
        for e in recent_exchanges
        if e.get('content', {}).get('input') and e.get('content', {}).get('output')
    )

    def _make_context(extra_entries=None):
        base = personality[:]
        if topic_tags:
            base.append({
                "ts": "", "type": "state", "tier": "hot", "tags": ["topics"],
                "content": {
                    "input":  "[TOPICS]",
                    "output": f"Recent topics discussed: {topics_text}. Use [RECALL: topic] if you need detail on any of these.",
                }
            })
        # MEMORY (prior exchanges) injected before KNOWLEDGE —
        # KNOWLEDGE must be LAST (highest attention position) so brain
        # reads fresh retrieved data most recently before generating.
        # lost-in-the-middle: last items get highest attention on small models.
        if recent_text:
            base.append({
                "ts": "", "type": "interaction", "tier": "hot", "tags": ["memory", "recent"],
                "content": {
                    "input":  "[CONTEXT]",
                    "output": f"[CONTEXT: previous exchanges — for continuity only, may contain errors]\n{recent_text}\n[/CONTEXT]",
                }
            })
        if extra_entries:
            base.extend(extra_entries)
        return base

    input_lower   = input.lower()
    forced_recall = any(t in input_lower for t in RECALL_TRIGGERS)

    if forced_recall:
        t0 = time.time()
        from workers.librarian import recall as librarian_recall
        recalled = librarian_recall(input)
        recall_text = "\n".join(
            f"{e['content'].get('input','')} -> {e['content'].get('output','')[:150]}"
            for e in recalled
        ) if recalled else "No matching memories found in archive."
        tracer.record_step("librarian_search", input, recall_text, time.time() - t0)

        response = _call_brain_pass2(input, _make_context(), "recall", recall_text, "main_brain_recall_pass")
        _log(input, response, source="brain")
        _last_trace.clear()
        _last_trace.update(tracer.end_trace(response))
        return response

    # FETCH_TRIGGERS: primary deterministic routing
    # Brain native tool call: secondary path via __TOOL__ signal
    input_words  = [w.strip("?,!.") for w in input_lower.split()]
    forced_fetch = any(w in FETCH_TRIGGER_WORDS for w in input_words)

    if forced_fetch:
        t0 = time.time()
        from workers.internet_worker import search, _clean_query
        clean_query = _clean_query(input)
        live_data = search(input)
        tracer.record_step("internet_search", f"{input} → cleaned: {clean_query}", live_data, time.time() - t0)
        response = _call_brain_pass2(input, _make_context(), "fetch", live_data, "main_brain_fetch_pass")
        path = "fetch_trigger->fetch->brain_pass2"
    else:
        context  = _make_context()
        response = _call_brain(input, context, "main_brain_direct_pass")
        path     = "direct->brain"

    # handle native tool call signals from brain pass 1
    if response.startswith("__TOOL__:fetch:"):
        query = response[len("__TOOL__:fetch:"):]
        t0 = time.time()
        from workers.internet_worker import search
        live_data = search(query)
        tracer.record_step("tool_call:fetch", query, live_data, time.time() - t0)
        response = _call_brain_pass2(input, _make_context(), "fetch", live_data, "main_brain_fetch_pass2")
        path += "->tool_fetch->brain_pass2"

    elif response.startswith("__TOOL__:recall:"):
        topic = response[len("__TOOL__:recall:"):]
        t0 = time.time()
        from workers.librarian import recall as librarian_recall
        recalled = librarian_recall(topic)
        recall_text = "\n".join(
            f"{e['content'].get('input','')} -> {e['content'].get('output','')[:150]}"
            for e in recalled
        ) if recalled else "No matching memories found."
        tracer.record_step("tool_call:recall", topic, recall_text, time.time() - t0)
        response = _call_brain_pass2(input, _make_context(), "recall", recall_text, "main_brain_recall_pass2")
        path += "->tool_recall->brain_pass2"

    # legacy text signal fallback — kept for backward compatibility
    # will be removed once native tool calling is proven stable
    else:
        recall_match = RECALL_PATTERN.search(response) or RECALL_PATTERN2.search(response)
        fetch_match  = None if recall_match else (FETCH_PATTERN.search(response) or FETCH_PATTERN2.search(response))

        if recall_match:
            query = recall_match.group(1).strip()
            t0 = time.time()
            from workers.librarian import recall as librarian_recall
            recalled = librarian_recall(query)
            recall_text = "\n".join(
                f"{e['content'].get('input','')} -> {e['content'].get('output','')[:150]}"
                for e in recalled
            ) if recalled else "No matching memories found."
            tracer.record_step("librarian_search_secondary", query, recall_text, time.time() - t0)
            response = _call_brain_pass2(input, _make_context(), "recall", recall_text, "main_brain_recall_secondary")
            path += "->recall_legacy"

        elif fetch_match:
            query = fetch_match.group(1).strip()
            t0 = time.time()
            from workers.internet_worker import search
            live_data = search(query)
            tracer.record_step("internet_search_secondary", query, live_data, time.time() - t0)
            response = _call_brain_pass2(input, _make_context(), "fetch", live_data, "main_brain_fetch_secondary")
            path += "->fetch_legacy"

    _log(input, response, source="brain")
    _last_trace.clear()
    _last_trace.update(tracer.end_trace(response))
    return response
