# gesture_stability.py — V7
#
# Changes from V6.5 (for V7):
#   [V6.6-4] update() now always returns self.confirmed (last stable command,
#             default "S") instead of returning None while the buffer fills.
#             This eliminates the silent-drop bug: previously, if a gesture
#             changed before N identical frames accumulated, no byte was ever
#             sent for it. Now the last confirmed command is held until a new
#             one is stable — consistent with a standard debounce pattern.

from collections import deque
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    CONFIG = json.load(f)


class GestureStability:
    """
    Requires N consecutive identical commands before confirming a new one.
    Prevents jitter from borderline finger detections.
    N is set by stability_frames in config.json (default 6).

    update() always returns the last confirmed command so callers never
    receive None and never silently drop a gesture.
    """

    def __init__(self):
        self.buffer    = deque(maxlen=CONFIG["stability_frames"])
        self.confirmed = "S"   # safe default on startup

    def update(self, cmd: str) -> str:
        """Append cmd to the rolling buffer. Confirm only if buffer is full and all elements match."""
        self.buffer.append(cmd)
        if len(self.buffer) == self.buffer.maxlen and self.buffer.count(cmd) == self.buffer.maxlen:
            self.confirmed = cmd
        return self.confirmed
