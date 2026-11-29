import sys
def keep_awake(on=True):
    """Ask Windows not to sleep while the app runs. No-op elsewhere."""
    if not sys.platform.startswith("win"): return False
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM, ES_AWAY = 0x80000000, 0x1, 0x40
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM | ES_AWAY if on else ES_CONTINUOUS)
    return True
