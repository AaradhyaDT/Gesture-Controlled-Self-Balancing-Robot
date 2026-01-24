
config.json:

{
  "serial": {
    "baud": 9600,
    "port": "COM10"
  },

  "bluetooth": {
    "enabled": true,
    "baud": 9600,
    "name": "HC-05"
  },

  "camera": {
    "index": 0,
    "width": 1050,
    "height": 1680,
    "fps": 60
  },

  "gesture_map": {
    "0": "B",
    "1": "X",
    "2": "L",
    "3": "R",
    "4": "O",
    "5": "F"
  },

  "stability_frames": 6,

  "dashboard": {
    "font_scale": 0.35,
    "thickness": 1,
    "margin_top_ratio": 0.05,
    "margin_left_ratio": 0.01,
    "line_spacing_ratio": 0.04,
    "nested_indent_ratio": 0.03
  }
}



===============================================================================================


camera_config.py


import cv2
import json

with open("config.json") as f:
    CONFIG = json.load(f)

WINDOW_NAME = "Hand Debug"
ASPECT_RATIO = 16 / 12

_last_size = None

def init_camera():
    cap = cv2.VideoCapture(CONFIG["camera"]["index"])

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, CONFIG["camera"]["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CONFIG["camera"]["height"])

    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)

    # Initial window size (16:12)
    cv2.resizeWindow(
        WINDOW_NAME,
        CONFIG["camera"]["width"],
        CONFIG["camera"]["height"]
    )

    return cap


def enforce_aspect_ratio():
    """
    Call this ONCE per frame from main loop
    """
    global _last_size

    try:
        _, _, w, h = cv2.getWindowImageRect(WINDOW_NAME)
    except:
        return

    if _last_size == (w, h):
        return

    _last_size = (w, h)

    expected_h = int(w / ASPECT_RATIO)
    expected_w = int(h * ASPECT_RATIO)

    # Decide which dimension user changed
    if abs(expected_h - h) > abs(expected_w - w):
        cv2.resizeWindow(WINDOW_NAME, w, expected_h)
    else:
        cv2.resizeWindow(WINDOW_NAME, expected_w, h)



===============================================================================================

dashboard.py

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



===============================================================================================

gesture_logic.py



import json

with open("config.json") as f:
    CONFIG = json.load(f)

def count_fingers(lm, hand_label):
    tips = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb logic based on hand side
    if hand_label == "Right":
        fingers.append(1 if lm[4].x < lm[3].x else 0)
    else:
        fingers.append(1 if lm[4].x > lm[3].x else 0)

    # Other fingers
    for tip in tips[1:]:
        fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)

    return fingers

def gesture_to_cmd(fingers):
    """Return command based on config.json mapping"""
    total = sum(fingers)
    return CONFIG["gesture_map"].get(str(total), "0")

def speed_from_fingers(fingers):
    """Convert finger count to speed (0-255)"""
    return min(sum(fingers) * 50, 255)


===============================================================================================
gesture_stability.py


from collections import deque
import json

with open("config.json") as f:
    CONFIG = json.load(f)

class GestureStability:
    def __init__(self):
        self.buffer = deque(maxlen=CONFIG["stability_frames"])

    def update(self, cmd):
        self.buffer.append(cmd)
        if self.buffer.count(cmd) == len(self.buffer):
            return cmd
        return None


===============================================================================================
hand_detector.py


import mediapipe as mp

mpHands = mp.solutions.hands
mpDraw = mp.solutions.drawing_utils

class HandDetector:
    def __init__(self):
        self.hands = mpHands.Hands(
            max_num_hands=2,
            min_detection_confidence=0.5
        )

    def detect(self, imgRGB):
        return self.hands.process(imgRGB)

    def draw(self, frame, hand_landmarks):
        mpDraw.draw_landmarks(
            frame,
            hand_landmarks,
            mpHands.HAND_CONNECTIONS
        )




===============================================================================================

logger_config.py



import logging

def get_logger():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler("gesture.log"),
            logging.StreamHandler()
        ]
    )
    return logging.getLogger("GESTURE_CTRL")



===============================================================================================

main.py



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
serial_comm = SerialComm(logger)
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
                cmd = gesture_to_cmd(fingers)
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
                "CMD": gesture_to_cmd(fingers) if user_label == "Right" else "-",
                "Speed": speed if user_label == "Left" else "-"
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        # ----------------------------
        # Send serial packet (only if changed)
        # ----------------------------
        if gesture_cmd:
            speed_level = max(0, min(5, speed // 50))
            packet = f"{gesture_cmd},{speed_level}"

            if packet != prev_packet:
                serial_comm.send(packet + "\n")
                logger.info(f"Command sent: {packet}")
                prev_packet = packet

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


===============================================================================================
requirements.txt

absl-py==2.3.1
attrs==25.4.0
cffi==2.0.0
contourpy==1.3.2
cycler==0.12.1
flatbuffers==25.12.19
fonttools==4.61.1
kiwisolver==1.4.9
matplotlib==3.10.8
mediapipe==0.10.9
numpy==2.2.6
opencv-contrib-python==4.12.0.88
opencv-python==4.12.0.88
packaging==25.0
pillow==12.1.0
protobuf==3.20.3
pycparser==2.23
pyparsing==3.3.1
pyserial==3.5
python-dateutil==2.9.0.post0
six==1.17.0
sounddevice==0.5.3






===============================================================================================

serial_comm.py

# serial_comm.py
import serial
import serial.tools.list_ports
import time
import logging

class SerialComm:
    def __init__(self, logger: logging.Logger, use_bluetooth=False):
        self.logger = logger
        self.ser = None
        self.use_bluetooth = use_bluetooth

    def connect(self, config=None):
        """
        Connect to the Arduino/ESP32 serial port.
        If config is None, tries to auto-detect.
        """
        if config is None:
            config = {"serial": {"port": None, "baud": 9600},
                      "bluetooth": {"baud": 9600}}
        
        if self.use_bluetooth:
            port = config.get("bluetooth_port", None)
            baud = config["bluetooth"]["baud"]
        else:
            port = config["serial"].get("port")
            baud = config["serial"].get("baud", 9600)

        # Auto-detect if port is None
        if not port:
            ports = [p.device for p in serial.tools.list_ports.comports()]
            if not ports:
                self.logger.error("No serial ports found")
                return
            port = ports[0]  # pick the first one
            self.logger.info(f"Auto-detected serial port: {port}")

        try:
            self.ser = serial.Serial(port, baud, timeout=0, write_timeout=0)
            time.sleep(2)  # allow Arduino to reset
            self.logger.info(f"Connected to {port} at {baud} baud")
        except Exception as e:
            self.logger.error(f"Failed to connect to {port}: {e}")
            self.ser = None

    def send(self, packet: str):
        """
        Send control packet. Non-blocking, safe if COM is open elsewhere.
        """
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(packet.encode())
                self.ser.flush()
            except Exception as e:
                self.logger.warning(f"Failed to send packet: {e}")
        else:
            self.logger.debug("Serial not connected, skipping packet")

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.logger.info("Serial connection closed")


