# ==============================
# SELF BALANCING BOT - V6
# No Speed Control
# No Hands = EMERGENCY
# ==============================

import cv2
import warnings

warnings.filterwarnings("ignore", category=UserWarning)

from camera_config import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm import SerialComm
from hand_detector import HandDetector
from gesture_logic import gesture_to_cmd
from gesture_stability import GestureStability
from dashboard import draw_dashboard

# ================= INITIALIZE =================

cap = init_camera()
serial = SerialComm("COM6", 9600)
detector = HandDetector()
stability = GestureStability(stable_frames=6)

current_cmd = 'S'
last_sent_cmd = None

print("V6 Started - No Speed Mode | No Hands = EMERGENCY")

# ================= MAIN LOOP =================

while True:
    ret, frame = cap.read()
    if not ret:
        break

    frame = enforce_aspect_ratio(frame)
    frame, hand_landmarks = detector.detect(frame)

    # ----- NO HANDS = EMERGENCY -----
    if not hand_landmarks:
        detected_cmd = 'E'
    else:
        detected_cmd = gesture_to_cmd(hand_landmarks)

    # Stability filter
    stable_cmd = stability.update(detected_cmd)
    if stable_cmd:
        current_cmd = stable_cmd

    # Send only when changed
    if current_cmd != last_sent_cmd:
        serial.send(current_cmd)
        last_sent_cmd = current_cmd
        print("Sent:", current_cmd)

    # Draw dashboard
    draw_dashboard(frame, current_cmd)

    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == 27:
        break

# ================= CLEANUP =================

serial.send('S')
cap.release()
cv2.destroyAllWindows()