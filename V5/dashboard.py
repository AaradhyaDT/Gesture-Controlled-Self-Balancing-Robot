import cv2

BLACK = (0, 0, 0)
GRAY = (80, 80, 80)
GREEN = (0, 255, 0)

def draw_dashboard(frame, data, calibrate_mode=False):
    h, w = frame.shape[:2]

    font = cv2.FONT_HERSHEY_SIMPLEX
    scale = max(0.7, h / 900)
    thickness = 2
    line_h = int(h * 0.06)

    x = int(w * 0.02)
    y = int(h * 0.08)

    for hand, values in data.items():
        # ----------------------------
        # Hand header
        # ----------------------------
        header = f"{hand} HAND"
        cv2.putText(frame, header, (x, y),
                    font, scale, BLACK, thickness + 1)
        y += int(line_h * 0.7)

        # ----------------------------
        # Gesture
        # ----------------------------
        gesture = values.get("Gesture", "-")
        conf = values.get("Confidence", 0.0)

        cv2.putText(frame, f"Gesture: {gesture}", (x, y),
                    font, scale, BLACK, thickness)
        y += int(line_h * 0.6)

        # ----------------------------
        # Confidence bar
        # ----------------------------
        bar_w = int(w * 0.25)
        filled = int(bar_w * min(conf, 1.0))

        bar_y1 = y
        bar_y2 = y + 18

        cv2.rectangle(frame, (x, bar_y1), (x + bar_w, bar_y2),
                      GRAY, 1)
        cv2.rectangle(frame, (x, bar_y1), (x + filled, bar_y2),
                      GREEN, -1)

        cv2.putText(frame, f"{conf:.2f}",
                    (x + bar_w + 10, bar_y2),
                    font, scale * 0.7, BLACK, 1)

        y += line_h

        # ----------------------------
        # Command / Speed
        # ----------------------------
        cmd = values.get("CMD", "-")
        speed = values.get("Speed", "-")

        cv2.putText(frame, f"CMD: {cmd}", (x, y),
                    font, scale, BLACK, thickness)
        y += int(line_h * 0.8)

        cv2.putText(frame, f"Speed: {speed}", (x, y),
                    font, scale, BLACK, thickness)

        y += int(line_h * 1.2)

    # ----------------------------
    # Calibration indicator
    # ----------------------------
    if calibrate_mode:
        txt = "CALIBRATION MODE ACTIVE"
        cv2.putText(frame, txt,
                    (int(w * 0.3), int(h * 0.95)),
                    font, scale, BLACK, thickness + 1)


def draw_graph(frame, values, x, y, w, h, color):
    if len(values) < 2:
        return
    step = w / len(values)
    for i in range(1, len(values)):
        cv2.line(
            frame,
            (int(x+(i-1)*step), int(y+h-values[i-1])),
            (int(x+i*step), int(y+h-values[i])),
            color, 2
        )
