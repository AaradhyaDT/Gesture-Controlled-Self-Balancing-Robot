import json

with open("config.json") as f:
    CONFIG = json.load(f)


def count_fingers(lm, hand_label):
    """Count extended fingers. Used for LEFT hand speed only."""
    tips = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb: side-aware
    if hand_label == "Right":
        fingers.append(1 if lm[4].x < lm[3].x else 0)
    else:
        fingers.append(1 if lm[4].x > lm[3].x else 0)

    for tip in tips[1:]:
        fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)

    return fingers


def gesture_to_cmd(ml_gesture_label: str) -> str:
    """
    Map ML gesture label 10 single char command.
    Uses config.json gesture_map.
    Falls back to 'S' (stop) for unknown gestures.
    """
    return CONFIG["gesture_map"].get(ml_gesture_label, "S")


def speed_from_fingers(fingers: list) -> int:
    """
    Left hand finger count 10 speed level 0	6.
    0 fingers = speed 0, 5 fingers = speed 5.
    """
    return min(sum(fingers), 5)
