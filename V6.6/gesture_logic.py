# gesture_logic.py — V6.5 (unchanged in V6.6)
#
# fingers_to_cmd() replaces gesture_to_cmd() from V6.4.
# Command is now derived purely from the sum of the finger array,
# mapped via config.json gesture_map keys "0" through "5".
# count_fingers() and speed_from_fingers() are unchanged.

import json
import os

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    CONFIG = json.load(f)


def count_fingers(lm, hand_label):
    """Count extended fingers. Used for LEFT hand speed display only."""
    tips = [4, 8, 12, 16, 20]
    fingers = []

    if hand_label == "Right":
        fingers.append(1 if lm[4].x < lm[3].x else 0)
    else:
        fingers.append(1 if lm[4].x > lm[3].x else 0)

    for tip in tips[1:]:
        fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)

    return fingers


def fingers_to_cmd(fingers: list) -> str:
    """
    Map finger count to command string via config.json gesture_map.

    The SUM of the finger array is the key — order does not matter.

        sum=0 -> "F"  Forward
        sum=1 -> "B"  Backward
        sum=2 -> "L"  Turn Left
        sum=3 -> "R"  Turn Right
        sum=4 -> "O"  Rotate Clockwise
        sum=5 -> "X"  Rotate Counter-Clockwise
    """
    count = sum(fingers)
    return CONFIG["gesture_map"].get(str(count), "S")


def speed_from_fingers(fingers: list) -> int:
    """Left hand finger count mapped to speed level 0-5 (display only)."""
    return min(sum(fingers), 5)
