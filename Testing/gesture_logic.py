import json

with open("config.json") as f:
    config = json.load(f)

GESTURE_MAP = config["gesture_map"]

def gesture_to_cmd(hand_landmarks):

    hand = hand_landmarks[0]
    lm = hand.landmark

    thumb_tip = lm[4]
    thumb_ip = lm[3]

    # Thumb Up
    if thumb_tip.y < thumb_ip.y:
        return GESTURE_MAP.get("THUMB_UP")

    # Thumb Down
    if thumb_tip.y > thumb_ip.y:
        return GESTURE_MAP.get("THUMB_DOWN")

    return None