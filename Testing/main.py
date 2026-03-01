# ==============================
# SELF BALANCING BOT - V6 FINAL
# No Speed Control
# No Hands = EMERGENCY
# ==============================

import cv2
import json
from camera_config import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm import SerialComm
from hand_detector import HandDetector
from gesture_logic import gesture_to_cmd
from gesture_stability import GestureStability
from dashboard import draw_dashboard

with open("config.json") as f:
    config = json.load(f)

cap = init_camera()
serial = SerialComm()
detector = HandDetector()
stability = GestureStability(config["stable_frames"])

current_cmd = 'E'
last_sent_cmd = None

print("V6 Started - No Speed Mode | No Hands = EMERGENCY")

while True:

    ret, frame = cap.read()
    if not ret:
        break

    frame = enforce_aspect_ratio(frame)
    frame, hand_landmarks = detector.detect(frame)

    # ===== EMERGENCY IF NO HANDS =====
    if hand_landmarks is None:
        detected_cmd = 'E'
    else:
        cmd = gesture_to_cmd(hand_landmarks)
        detector.draw(frame, hand_landmarks)

        if cmd is None:
            detected_cmd = None
        else:
            detected_cmd = cmd

    # ===== Stability =====
    if detected_cmd is not None:
        stable_cmd = stability.update(detected_cmd)
        if stable_cmd:
            current_cmd = stable_cmd

    # ===== Send only when changed =====
    if current_cmd != last_sent_cmd:
        serial.send(current_cmd)
        last_sent_cmd = current_cmd
        print("Sent:", current_cmd)

    draw_dashboard(frame, current_cmd)
    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == 27:
        break

# ===== SAFE SHUTDOWN =====
print("Shutting down safely...")
serial.send('E')
cap.release()
cv2.destroyAllWindows()