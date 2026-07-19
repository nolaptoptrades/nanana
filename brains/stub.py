# PURPOSE: stub brain for pipeline testing, defines the contract every real brain must follow
# RECEIVES: input string, context list from orchestrator
# PASSES TO: orchestrator as response string
# DEPENDS ON: nothing
# STATUS: stub

def run(input: str, context: list) -> str:
    return (
        f"[stub brain] received input: '{input}' "
        f"with {len(context)} context entries."
    )
