# main.py — V6.6
#
# Changes from V6.5:
#   [V6.6-1] cmd = "-" set in Left-hand branch so cmd is always defined
#             before hand_data dict is built — fixes NameError when only
#             Left hand is visible.
#   [V6.6-2] gesture_cmd assigned unconditionally from stability.update()
#             because GestureStability.update() now always returns the last
#             confirmed command (never None). Removes the silent-drop bug
#             that prevented 0-finger fist from sending Forward.

import cv2
import json
import warnings
import os
import re

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config     import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm       import SerialComm
from hand_detector     import HandDetector
from gesture_logic     import count_fingers, fingers_to_cmd, speed_from_fingers
from gesture_stability import GestureStability
from ml_gesture        import MLGesture
from dashboard         import draw_dashboard
from logger_config     import get_logger

logger = get_logger()

# Command byte map
CMD_BYTES = {
    "F": 70,   # Forward    — 0 fingers
    "B": 66,   # Backward   — 1 finger
    "L": 76,   # Turn Left  — 2 fingers
    "R": 82,   # Turn Right — 3 fingers
    "O": 79,   # Rotate CW  — 4 fingers
    "X": 88,   # Rotate CCW — 5 fingers
    "S": 83,   # E-Stop     — no hand
}


# Load config
CONFIG_FILE = os.path.join(os.path.dirname(__file__), "config.json")
config = {}

if os.path.exists(CONFIG_FILE):
    try:
        raw      = open(CONFIG_FILE).read()
        stripped = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
        stripped = re.sub(r"//.*", "", stripped)
        config   = json.loads(stripped)
        logger.info(f"Loaded config from {CONFIG_FILE}")
    except Exception as e:
        logger.warning(f"Config load failed: {e}")
else:
    logger.warning(f"{CONFIG_FILE} not found — using defaults")

# Serial / Bluetooth
use_bt      = config.get("bluetooth", {}).get("enabled", False)
serial_comm = SerialComm(logger, use_bluetooth=use_bt)
serial_comm.connect(config)

# Camera
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera failed to open")
    exit(1)

# Hand detection & gesture pipeline
detector  = HandDetector()
stability = GestureStability()
ml        = MLGesture()

prev_cmd = ""
speed    = 0

logger.info("System started — V6.6 finger count protocol")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd    = None

    if result.multi_hand_landmarks:
        hand_data = {}

        for i, hand in enumerate(result.multi_hand_landmarks):
            raw_label  = result.multi_handedness[i].classification[0].label
            user_label = "Right" if raw_label == "Left" else "Left"

            # Finger array — sole source of truth for commands
            fingers    = ml.get_fingers(hand.landmark)

            # ML label — dashboard display only
            ml_gesture = ml.classify(hand.landmark)

            if user_label == "Right":
                cmd         = fingers_to_cmd(fingers)
                # [V6.6-2] update() always returns the confirmed command
                gesture_cmd = stability.update(cmd)
            else:
                # [V6.6-1] cmd always defined before hand_data is built
                cmd   = "-"
                speed = speed_from_fingers(count_fingers(hand.landmark, raw_label))

            hand_data[user_label] = {
                "Fingers": fingers,
                "ML":      ml_gesture,
                "CMD":     cmd   if user_label == "Right" else "-",
                "Speed":   speed if user_label == "Left"  else "-",
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        if gesture_cmd and gesture_cmd != prev_cmd:
            byte_val = CMD_BYTES.get(gesture_cmd, 83)
            serial_comm.send_byte(byte_val)
            logger.info(f"CMD: {gesture_cmd} -> byte {byte_val}")
            prev_cmd = gesture_cmd

    else:
        # No hand detected — emergency stop
        gesture_cmd = "S"
        speed       = 0
        if prev_cmd != "S":
            serial_comm.send_byte(CMD_BYTES["S"])
            logger.info("CMD: S=83 (no hand — emergency stop)")
            prev_cmd = "S"

    draw_dashboard(frame, dashboard_data)
    enforce_aspect_ratio()
    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")
