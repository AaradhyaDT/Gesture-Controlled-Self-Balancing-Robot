import cv2
import json
import warnings
import os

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
# Load configuration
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
# Initialize Serial / Bluetooth
# ----------------------------
use_bt = config.get("bluetooth", {}).get("enabled", False)
serial_comm = SerialComm(logger, use_bluetooth=use_bt)
serial_comm.connect(config)

# ----------------------------
# Initialize Camera
# ----------------------------
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera failed")
    exit(1)

# ----------------------------
# Initialize Hand Detection & Logic
# ----------------------------
detector = HandDetector()
stability = GestureStability()
ml = MLGesture()

prev_packet = ""
speed = 0

logger.info("System started")

# ----------------------------
# Main Loop
# ----------------------------
while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd = None

    if result.multi_hand_landmarks:
        hand_data = {}

        for i, hand in enumerate(result.multi_hand_landmarks):
            # MediaPipe handedness
            raw_label = result.multi_handedness[i].classification[0].label

            # Flip for user perspective
            user_label = "Right" if raw_label == "Left" else "Left"

            # ----------------------------
            # Finger-based logic (existing)
            # ----------------------------
            fingers = count_fingers(hand.landmark, raw_label)

            # ----------------------------
            # ML Gesture recognition (NEW, robust)
            # ----------------------------
            ml_gesture = ml.classify(hand.landmark)

            # ----------------------------
            # Role separation
            # ----------------------------
            if user_label == "Right":
                cmd = gesture_to_cmd(ml_gesture)
                # if classifier failed to recognise open palm but five fingers seen,
                # treat as backward for this test phase
                if sum(fingers) == 5 and cmd == "S":
                    cmd = "B"
                # enforce only forward/backward during test
                if cmd not in ("F", "B"):
                    cmd = "S"
                stable_cmd = stability.update(cmd)
                if stable_cmd:
                    gesture_cmd = stable_cmd
            else:
                speed = speed_from_fingers(fingers)

            # ----------------------------
            # Dashboard data
            # ----------------------------
            hand_data[user_label] = {
                "Fingers": fingers,
                "ML Gesture": ml_gesture,
                # show final filtered command, not raw mapping
                "CMD": cmd if user_label == "Right" else "-",
                "Speed": speed if user_label == "Left" else "-"
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        # ----------------------------
        # Send serial packet (only if changed)
        # ----------------------------
        # firmware v6 only looks at the first character, so send
        # ``<cmd>\n``.  dropping the speed byte avoids the flush bug
        # where the Arduino would end up reading the trailing newline
        # instead of the command.
        if gesture_cmd:
            packet = gesture_cmd  # single char, no speed

            if packet != prev_packet:
                serial_comm.send(packet + "\n")
                logger.info(f"Command sent: {packet}")
                prev_packet = packet
    else:
        # no hand visible -> enforce stop so robot balances
        gesture_cmd = "S"
        speed = 0
        if prev_packet != "S":
            serial_comm.send("S\n")
            logger.info("Command sent: S (no hand)")
            prev_packet = "S"

    # ----------------------------
    # UI
    # ----------------------------
    draw_dashboard(frame, dashboard_data)
    enforce_aspect_ratio()
    cv2.imshow(WINDOW_NAME, frame)

    if cv2.waitKey(1) & 0xFF == ord("q"):
        break

# ----------------------------
# Cleanup
# ----------------------------
cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")