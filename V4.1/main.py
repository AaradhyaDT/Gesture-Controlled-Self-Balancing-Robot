import cv2
import json
import warnings
import os
import time

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm import SerialComm
from hand_detector import HandDetector
from gesture_logic import count_fingers, gesture_to_cmd, speed_from_fingers
from gesture_stability import GestureStability
from ml_gesture import MLGesture
from dashboard import draw_dashboard
from logger_config import get_logger

logger = get_logger()

# ----------------------------
# CONFIG
# ----------------------------
CONFIG_FILE = "config.json"
config = {}

if os.path.exists(CONFIG_FILE):
    try:
        with open(CONFIG_FILE, "r") as f:
            config = json.load(f)
    except Exception as e:
        logger.warning(f"Failed to load {CONFIG_FILE}: {e}")
else:
    logger.warning(f"{CONFIG_FILE} not found. Using defaults.")

# ----------------------------
# Serial Init
# ----------------------------
serial_comm = SerialComm(logger)
serial_comm.connect(config)

# ----------------------------
# Camera Init
# ----------------------------
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera failed")
    exit(1)

# ----------------------------
# Vision + Logic Init
# ----------------------------
detector = HandDetector()
stability = GestureStability()
ml = MLGesture()

# ----------------------------
# Control State
# ----------------------------
prev_packet = ""
last_hand_time = time.time()

NO_HAND_TIMEOUT = 0.3    # seconds (safety stop)
MAX_SPEED_LEVEL = 5

logger.info("Gesture control system started")

# ----------------------------
# MAIN LOOP
# ----------------------------
while True:
    now = time.time()

    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd = None
    speed = 0

    # ----------------------------
    # HAND PROCESSING
    # ----------------------------
    if result.multi_hand_landmarks:

        last_hand_time = now
        hand_data = {}

        for i, hand in enumerate(result.multi_hand_landmarks):
            raw_label = result.multi_handedness[i].classification[0].label
            user_label = "Right" if raw_label == "Left" else "Left"

            fingers = count_fingers(hand.landmark, raw_label)
            ml_gesture = ml.classify(hand.landmark)

            if user_label == "Right":
                cmd = gesture_to_cmd(fingers)
                gesture_cmd = stability.update(cmd) or cmd
            else:
                speed = speed_from_fingers(fingers)

            hand_data[user_label] = {
                "Fingers": fingers,
                "ML Gesture": ml_gesture,
                "CMD": gesture_cmd if user_label == "Right" else "-",
                "Speed": speed if user_label == "Left" else "-"
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        # ----------------------------
        # SERIAL COMMAND
        # ----------------------------
        if gesture_cmd:
            speed_level = max(0, min(MAX_SPEED_LEVEL, speed // 50))
            packet = f"{gesture_cmd},{speed_level}"

            if packet != prev_packet:
                serial_comm.send(packet + "\n")
                logger.info(f"TX -> {packet}")
                prev_packet = packet

    # ----------------------------
    # DEAD-MAN SAFETY STOP
    # ----------------------------
    if now - last_hand_time > NO_HAND_TIMEOUT:
        if prev_packet != "S,0":
            serial_comm.send("S,0\n")
            logger.warning("NO HAND -> EMERGENCY STOP")
            prev_packet = "S,0"

    # ----------------------------
    # UI
    # ----------------------------
    draw_dashboard(frame, dashboard_data)
    enforce_aspect_ratio()
    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

# ----------------------------
# CLEANUP
# ----------------------------
cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")
