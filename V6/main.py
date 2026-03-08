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
current_speed = config.get("speed", {}).get("default", 0)

logger.info("Gesture Control V6 Started (F/B/S only) with speed support")

# ----------------------------
# MAIN LOOP
# ----------------------------
while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    # default is emergency stop (balance mode only)
    cmd, speed_indicator = "S", 0

    if result.multi_hand_landmarks:
        for i, hand in enumerate(result.multi_hand_landmarks):
            raw_label = result.multi_handedness[i].classification[0].label

            fingers = count_fingers(hand.landmark, raw_label)
            detected_cmd, detected_speed = gesture_to_cmd(fingers)

            stable = stability.update((detected_cmd, detected_speed))
            if stable:
                cmd, speed_indicator = stable

            detector.draw(frame, hand)

    # map the small speed indicator (0..5) into the configured range
    if cmd in ("F", "B"):
        min_s = config.get("speed", {}).get("min", 0)
        max_s = config.get("speed", {}).get("max", 2500)
        # linear scaling; speed_indicator==0 won't happen for F/B but safe
        current_speed = int(min_s + (max_s - min_s) * (speed_indicator / 5.0))

    # optional manual override via keyboard arrows; u=up, d=down
    key = cv2.waitKey(1) & 0xFF
    if key == ord("u"):
        current_speed = min(current_speed + 100, config["speed"]["max"])
    elif key == ord("d"):
        current_speed = max(current_speed - 100, config["speed"]["min"])


    # ----------------------------
    # SEND COMMAND IF CHANGED (include speed)
    # ----------------------------
    if cmd != prev_cmd or cmd in ("F","B"):
        # always send packets when we have motion commands so the
        # speed value is kept up-to-date
        serial_comm.send(cmd, current_speed if cmd in ("F","B") else 0)
        logger.info(f"TX -> {cmd} speed={current_speed}")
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