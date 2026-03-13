# dashboard.py — V6.5 (unchanged in V6.6)

import cv2


def draw_dashboard(frame, data: dict):
    """
    Overlay hand info on the camera frame.
    Left hand:  shows Fingers and Speed — CMD is hidden.
    Right hand: shows Fingers, ML label, and CMD — Speed is hidden.
    """
    h, w = frame.shape[:2]

    font      = cv2.FONT_HERSHEY_DUPLEX
    scale     = max(0.3, h / 800 * 0.8)
    thickness = 1
    line_h    = int(h * 0.05)

    x = int(w * 0.01)
    y = int(h * 0.06)

    for hand, values in data.items():
        if not isinstance(values, dict):
            continue

        filtered_values = {}
        for k, v in values.items():
            if hand.lower() == "left"  and k.lower() == "cmd":   continue
            if hand.lower() == "right" and k.lower() == "speed": continue
            filtered_values[k] = v

        if not filtered_values:
            continue

        parts = [hand] + [f"{k}: {v}" for k, v in filtered_values.items()]
        text  = " | ".join(parts)

        cv2.putText(frame, text, (x, y), font, scale, (0, 0, 0), thickness, cv2.LINE_AA)
        y += line_h
