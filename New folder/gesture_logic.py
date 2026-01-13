import json

with open("config.json", "r") as f:
    config = json.load(f)

GESTURE_RIGHT = config["gestures"]["right_hand"]
GESTURE_LEFT = config["gestures"]["left_hand"]

def gesture_to_cmd(fingers: int) -> str:
    return GESTURE_RIGHT.get(str(fingers), "S")

def speed_from_fingers(fingers: int) -> int:
    return GESTURE_LEFT.get(str(fingers), 0)

def count_fingers(landmarks, hand_label) -> int:
    tips = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb
    if hand_label == "Right":
        fingers.append(landmarks[tips[0]].x < landmarks[tips[0]-1].x)
    else:
        fingers.append(landmarks[tips[0]].x > landmarks[tips[0]-1].x)

    # Other fingers
    for i in range(1, 5):
        fingers.append(landmarks[tips[i]].y < landmarks[tips[i]-2].y)

    return fingers.count(True)
