def count_fingers(lm, hand_label):
    tips = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb
    if hand_label == "Right":
        fingers.append(1 if lm[4].x < lm[3].x else 0)
    else:
        fingers.append(1 if lm[4].x > lm[3].x else 0)

    # Other fingers
    for tip in tips[1:]:
        fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)

    return fingers


def gesture_to_cmd(fingers):
    total = sum(fingers)

    if total == 5:
        return 'F'      # Forward
    elif total == 0:
        return 'B'      # Backward
    else:
        return 'S'      # Balance only