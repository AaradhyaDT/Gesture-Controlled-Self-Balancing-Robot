from collections import deque
import json

with open("config.json") as f:
    CONFIG = json.load(f)

class GestureStability:
    def __init__(self):
        # buffer now stores (cmd,speed) tuples so we can stabilise both
        self.buffer = deque(maxlen=CONFIG["stability_frames"])

    def update(self, cmd_speed):
        # cmd_speed is a tuple like ("F", 3) or ("S", 0)
        self.buffer.append(cmd_speed)
        if self.buffer.count(cmd_speed) == len(self.buffer):
            return cmd_speed
        return None
