import cv2
import json
import time
import warnings

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm import SerialComm
from hand_detector import HandDetector
from gesture_logic import count_fingers, gesture_to_cmd
from gesture_stability import GestureStability
from logger_config import get_logger

logger = get_logger()

# ----------------------------
# Load config
# ----------------------------
with open("config.json", "r") as f:
    config = json.load(f)

# ----------------------------
# Serial
# ----------------------------
serial_comm = SerialComm(logger)
serial_comm.connect(config)

# ----------------------------
# Camera
# ----------------------------
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera failed")
    exit(1)

# ----------------------------
# Init
# ----------------------------
detector = HandDetector()
stability = GestureStability()

prev_cmd = ""

logger.info("Gesture Control V6 Started (F/B/S only)")

# ----------------------------
# MAIN LOOP
# ----------------------------
while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    cmd = "S"   # Default emergency stop

    if result.multi_hand_landmarks:
        for i, hand in enumerate(result.multi_hand_landmarks):
            raw_label = result.multi_handedness[i].classification[0].label

            fingers = count_fingers(hand.landmark, raw_label)
            detected_cmd = gesture_to_cmd(fingers)

            stable_cmd = stability.update(detected_cmd)
            if stable_cmd:
                cmd = stable_cmd

            detector.draw(frame, hand)

    # ----------------------------
    # SEND COMMAND IF CHANGED
    # ----------------------------
    if cmd != prev_cmd:
        serial_comm.send(cmd)
        logger.info(f"TX -> {cmd}")
        prev_cmd = cmd

    # ----------------------------
    # UI
    # ----------------------------
    cv2.imshow(WINDOW_NAME, frame)
    enforce_aspect_ratio()

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

# ----------------------------
# CLEANUP
# ----------------------------
cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")