from collections import deque
import json

with open("config.json") as f:
    CONFIG = json.load(f)


class GestureStability:
    """
    Requires N consecutive identical gestures before confirming.
    Prevents flicker from noisy gesture detection.
    """

    def __init__(self):
        self.buffer = deque(maxlen=CONFIG["stability_frames"])
        self.confirmed = "S"  # last stable command

    def update(self, cmd: str) -> str:
        """
        Update buffer. Returns confirmed cmd if stable, else last confirmed.
        """
        self.buffer.append(cmd)
        if self.buffer.count(cmd) == len(self.buffer):
            self.confirmed = cmd
        return self.confirmed
