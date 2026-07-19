# PURPOSE: entry point, CLI loop, front door to the nanana network
# RECEIVES: user input from terminal
# PASSES TO: core/orchestrator.py
# DEPENDS ON: core/orchestrator.py, brains/main_brain.py, core/tracer.py
# VERSION: 0.0.3
# STATUS: done

import sys
import time
import threading
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))

from core.orchestrator import run, register_brain, last_trace
from brains.main_brain import run as brain_run
from core.tracer import last_trace_pretty

register_brain(brain_run)

DEBUG = "--debug" in sys.argv

_state = {"cold": True}

print("nanana [cold] — first interaction will load the model, expect longer wait.\n")

while True:
    try:
        user_input = input(">> ").strip()
        if not user_input:
            continue

        stop_event = threading.Event()
        is_cold = _state["cold"]

        def thinking_timer(stop_event, is_cold):
            start = time.time()
            label = "loading model" if is_cold else "thinking"
            while not stop_event.is_set():
                elapsed = time.time() - start
                print(f"      {label}... {elapsed:.1f}s", end="\r", flush=True)
                time.sleep(0.1)
            print(" " * 40, end="\r", flush=True)

        timer_thread = threading.Thread(target=thinking_timer, args=(stop_event, is_cold), daemon=True)
        timer_thread.start()

        response = run(user_input)

        stop_event.set()
        timer_thread.join()

        if _state["cold"]:
            _state["cold"] = False
            print("nanana [ready]\n")

        if DEBUG:
            trace = last_trace()
            print(f"\n--- pipeline trace ---")
            print(last_trace_pretty(trace))
            print(f"--- end trace ---\n")

        print(f"Nanana: {response}\n")

    except KeyboardInterrupt:
        print("\nnanana offline.")
        sys.exit(0)
