import json
import cv2
import time
import numpy as np
from collections import deque

from camera_config import init_camera, setup_window, WINDOW_NAME
from hand_detector import HandDetector
from serial_comm import SerialComm

# ---------------- CONFIG ----------------
with open("config.json", "r") as f:
    cfg = json.load(f)

GESTURE_MAP_RIGHT = cfg["gestures"]["right_hand"]
SPEED_MAP_LEFT = cfg["gestures"]["left_hand"]
SERIAL_PORT = cfg["serial_port"]

# ---------------- LOGGER ----------------
class Logger:
    def info(self, msg): print("[INFO]", msg)
    def error(self, msg): print("[ERROR]", msg)

logger = Logger()

# ---------------- SERIAL ----------------
possible_ports = [SERIAL_PORT, "COM3", "COM4", "COM5", "COM6",
                  "COM7", "COM8", "COM9", "COM10", "COM11"]

possible_ports = list(dict.fromkeys(possible_ports))
serial_comm = None

for port in possible_ports:
    sc = SerialComm(logger, port)
    sc.connect()
    if sc.ser and sc.ser.is_open:
        serial_comm = sc
        break

if not serial_comm:
    logger.error("No serial device found")

# ---------------- CAMERA ----------------
cap = init_camera()
if not cap.isOpened():
    logger.error("Camera not opened")
setup_window()

detector = HandDetector()

# ---------------- STATE ----------------
prev_cmd = 'S'
speed = 0.2
last_send = time.time()

gesture_buffer = deque(maxlen=5)
SEND_INTERVAL = 0.1  # 100 ms heartbeat

logger.info("System started")

# ---------------- MAIN LOOP ----------------
while True:
    ret, frame = cap.read()
    if not ret:
        frame = np.zeros((360,640,3), dtype=np.uint8)
        cv2.putText(frame, "No camera feed", (50,180), cv2.FONT_HERSHEY_SIMPLEX, 1, (255,255,255), 2)
    else:
        frame = cv2.flip(frame, 1)

    img_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    results = detector.detect(img_rgb)

    right_cmd = prev_cmd
    hand_detected = False

    if results.multi_hand_landmarks:
        hand_detected = True

        # First: LEFT HAND → SPEED
        for i, hand in enumerate(results.multi_hand_landmarks):
            label = results.multi_handedness[i].classification[0].label
            fingers = detector.count_fingers(hand, label)

            if label == "Left":
                speed = SPEED_MAP_LEFT.get(str(fingers), speed)
                speed = max(0.2, min(speed, 1.0))

        # Second: RIGHT HAND → COMMAND
        for i, hand in enumerate(results.multi_hand_landmarks):
            label = results.multi_handedness[i].classification[0].label
            fingers = detector.count_fingers(hand, label)

            if label == "Right":
                cmd = GESTURE_MAP_RIGHT.get(str(fingers), "S")
                gesture_buffer.append(cmd)
                right_cmd = max(set(gesture_buffer), key=gesture_buffer.count)

            detector.draw(frame, hand)

    else:
        right_cmd = 'S'
        gesture_buffer.clear()

    # Heartbeat send
    if time.time() - last_send > SEND_INTERVAL:
        if serial_comm:
            serial_comm.send(f"{right_cmd},{speed:.2f}")
        prev_cmd = right_cmd
        last_send = time.time()

    cv2.imshow(WINDOW_NAME, frame)
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

# ---------------- CLEANUP ----------------
cap.release()
if serial_comm:
    serial_comm.send("STOP")
    serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")
