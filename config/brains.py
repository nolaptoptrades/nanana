# PURPOSE: toggle active sources and brains per device
# RECEIVES: nothing, imported by query_engine
# PASSES TO: query_engine.py
# DEPENDS ON: nothing
# STATUS: done

SOURCES = {
    "memory":      True,
    "structure":   True,
    "session":     True,
    "personality": True,
    "profile":     False,
    "internet":    False,
    "local":       False,
}

BRAINS = {
    "default": True,
}
