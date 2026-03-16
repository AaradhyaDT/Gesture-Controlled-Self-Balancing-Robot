# dashboard.py — V7
#
# Changes from V6.5 (for V7):
#   [V7-1] Speed field removed — speed control dropped entirely.
#   [V7-2] No longer filters fields by hand side (Left/Right).
#           Displays Fingers, ML, and CMD for whichever hand is active.

import cv2


def draw_dashboard(frame, data: dict):
    """
    Overlay gesture info on the camera frame.
    Shows: hand side label | Fingers | ML | CMD
    Works identically for Left or Right hand — no Speed field.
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

        parts = [hand] + [f"{k}: {v}" for k, v in values.items()]
        text  = " | ".join(parts)

        cv2.putText(frame, text, (x, y), font, scale, (0, 0, 0), thickness, cv2.LINE_AA)
        y += line_h