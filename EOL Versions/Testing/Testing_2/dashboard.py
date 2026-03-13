import cv2

def draw_dashboard(frame, data: dict):
    """
    Draw dashboard with selective info:
    - Left hand: show all keys, but only 'speed' is mandatory; ignore 'CMD'
    - Right hand: show all keys, but only 'CMD' is mandatory; ignore 'speed'
    """
    h, w = frame.shape[:2]

    font = cv2.FONT_HERSHEY_DUPLEX
    scale = max(0.3, h / 800 * 0.8)
    thickness = 1
    line_h = int(h * 0.05)

    x = int(w * 0.01)
    y = int(h * 0.06)

    for hand, values in data.items():
        if not isinstance(values, dict):
            continue

        filtered_values = {}
        for k, v in values.items():
            if hand.lower() == "left" and k.lower() == "cmd":
                continue  # skip CMD for left hand
            if hand.lower() == "right" and k.lower() == "speed":
                continue  # skip speed for right hand
            filtered_values[k] = v

        if not filtered_values:
            continue

        # Build text
        parts = [hand]
        for k, v in filtered_values.items():
            parts.append(f"{k}: {v}")
        text = " | ".join(parts)

        # Draw text
        cv2.putText(
            frame,
            text,
            (x, y),
            font,
            scale,
            (0, 0, 0),
            thickness,
            cv2.LINE_AA
        )

        y += line_h
