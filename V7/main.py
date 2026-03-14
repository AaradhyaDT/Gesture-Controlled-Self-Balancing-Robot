# main.py — V7
#
# Changes from V6.6:
#   [V7-1] Both hands now map to commands via fingers_to_cmd().
#           Speed display and count_fingers() / speed_from_fingers() removed
#           entirely — speed control is not feasible for a self-balancing robot.
#   [V7-2] Only one hand is processed per frame. Whichever hand MediaPipe
#           reports first is used; any additional hand detected in the same
#           frame is ignored. This prevents conflicting commands if both hands
#           are briefly visible.
#   [V7-3] Dashboard simplified — shows Hand label, Fingers, ML, CMD.
#           No Speed field on either hand.

import cv2
import json
import warnings
import os
import re

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config     import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm       import SerialComm
from hand_detector     import HandDetector
from gesture_logic     import fingers_to_cmd
from gesture_stability import GestureStability
from ml_gesture        import MLGesture
from dashboard         import draw_dashboard
from logger_config     import get_logger

logger = get_logger()

# Command byte map
CMD_BYTES = {
    "F": 70,   # Forward    — 0 fingers
    "B": 66,   # Backward   — 1 finger
    "R": 82,   # Turn Right — 2 fingers  (per config.json gesture_map)
    "L": 76,   # Turn Left  — 3 fingers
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

logger.info("System started — V7 single-hand command mode (both hands supported)")

while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd    = None

    if result.multi_hand_landmarks:

        # [V7-2] Only process the first detected hand — ignore any others.
        hand      = result.multi_hand_landmarks[0]
        raw_label = result.multi_handedness[0].classification[0].label

        # MediaPipe mirrors labels — swap to get the user's actual hand side
        user_label = "Right" if raw_label == "Left" else "Left"

        # Finger array and command — same logic for both hands
        fingers    = ml.get_fingers(hand.landmark, raw_label)
        ml_gesture = ml.classify(hand.landmark, raw_label)
        cmd        = fingers_to_cmd(fingers)
        gesture_cmd = stability.update(cmd)

        # Draw landmarks for the active hand only
        detector.draw(frame, hand)

        # Also draw any additional hands that are visible (but don't use them)
        for extra_hand in result.multi_hand_landmarks[1:]:
            detector.draw(frame, extra_hand)

        dashboard_data = {
            user_label: {
                "Fingers": fingers,
                "ML":      ml_gesture,
                "CMD":     gesture_cmd,
            }
        }

        if gesture_cmd != prev_cmd:
            byte_val = CMD_BYTES.get(gesture_cmd, 83)
            serial_comm.send_byte(byte_val)
            logger.info(f"CMD: {gesture_cmd} -> byte {byte_val} ({user_label} hand)")
            prev_cmd = gesture_cmd

    else:
        # No hand detected — emergency stop
        gesture_cmd = stability.update("S")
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