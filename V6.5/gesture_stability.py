from collections import deque
import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    CONFIG = json.load(f)


class GestureStability:
    """
    Requires N consecutive identical commands before confirming.
    Prevents jitter from borderline finger detections.
    N is set by stability_frames in config.json (default 6).
    """

    def __init__(self):
        self.buffer    = deque(maxlen=CONFIG["stability_frames"])
        self.confirmed = "S"

    def update(self, cmd: str) -> str:
        self.buffer.append(cmd)
        if self.buffer.count(cmd) == len(self.buffer):
            self.confirmed = cmd
        return self.confirmed
