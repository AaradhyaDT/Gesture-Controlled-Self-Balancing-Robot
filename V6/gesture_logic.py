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
    """Map a finger count to a simple command plus a relative speed indicator.

    We only care about Forward, Backward, or Stop.
    A secondary "speed" value (0..5) is returned so that callers can
    scale it to the motor range. 5 is fastest, 0 is no motion.

    The mapping chosen here is intentionally coarse so that the
    primary gesture is easy to perform:
      * 4–5 fingers -> forward (speed equal to finger count)
      * 0–1 fingers -> backward (speed = 5 - total)
      * otherwise -> stop/hold balance
    """
    total = sum(fingers)

    if total >= 4:
        # open hand indicates forward motion; more fingers => faster
        return 'F', total
    elif total <= 1:
        # fist (0) or single finger (1) indicates backward
        return 'B', 5 - total
    else:
        # anything in the middle is treated as balance only
        return 'S', 0