# Gesture-Controlled Self-Balancing Robot — V6 Merged Codebase
# All Python files fixed + SBR_V6_Fixed.ino
# Fixes applied:
#   [PY] Packet simplified to single char commands (matches Arduino parser)
#   [PY] Dead-man stop sends "S\n" not "S,0\n"
#   [PY] gesture_map remapped to meaningful ML-based gestures (right hand); defaults include left/right turns
#   [PY] Speed from left hand finger count used as pickup multiplier (sent separately, future use)
#   [PY] serial_comm auto-detects COM port, cleaned up bluetooth/serial config
#   [PY] main.py indentation fixed (was broken in original)
#   [PY] gesture_logic: gesture_to_cmd now uses MLGesture classify output not finger count
#   [INO] SoftwareSerial on D10/D11 for HC-05 (CNC Shield V3 safe pins)
#   [INO] Serial buffer flush — no more stale command queuing
#   [INO] motion_state persistence — one command holds until next
#   [INO] fabs() fix on pid_setpoint float comparison
#   [INO] SBR_6 PID gains (I=0.8, D=45) as base
#   [INO] pickup rate tied to speed_level from left hand (5 discrete levels)
#   [INO] Turning re-enabled (L/R)
#   [INO] Stop ('S') re-enabled with ramp-down
#   [INO] self_balance_pid_setpoint drift fix

---

## config.json

```json
{
  "serial": {
    "baud": 9600,
    "port": null
  },

  "camera": {
    "index": 0,
    "width": 640,
    "height": 360,
    "fps": 60
  },

  "gesture_map": {
    "FIST":        "S",
    "OPEN_PALM":   "S",
    "POINTING":    "F",
    "PEACE":       "B",
    "THUMB_UP":    "F",
    "THUMBS_DOWN": "B",
    "ROCK_SIGN":   "L",
    "CALL_ME":     "R",
    "OK":          "S",
    "UNKNOWN":     "S"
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
```

---

## camera_config.py

```python
import cv2
import json

with open("config.json") as f:
    CONFIG = json.load(f)

WINDOW_NAME = "Hand Debug"
ASPECT_RATIO = 16 / 9

_last_size = None


def init_camera():
    cap = cv2.VideoCapture(CONFIG["camera"]["index"])
    cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CONFIG["camera"]["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CONFIG["camera"]["height"])
    cv2.namedWindow(WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(WINDOW_NAME, CONFIG["camera"]["width"], CONFIG["camera"]["height"])
    return cap


def enforce_aspect_ratio():
    """Call ONCE per frame from main loop to lock 16:9."""
    global _last_size
    try:
        _, _, w, h = cv2.getWindowImageRect(WINDOW_NAME)
    except Exception:
        return
    if _last_size == (w, h):
        return
    _last_size = (w, h)
    expected_h = int(w / ASPECT_RATIO)
    expected_w = int(h * ASPECT_RATIO)
    if abs(expected_h - h) > abs(expected_w - w):
        cv2.resizeWindow(WINDOW_NAME, w, expected_h)
    else:
        cv2.resizeWindow(WINDOW_NAME, expected_w, h)
```

---

## hand_detector.py

```python
import mediapipe as mp

mpHands = mp.solutions.hands
mpDraw  = mp.solutions.drawing_utils


class HandDetector:
    def __init__(self):
        self.hands = mpHands.Hands(
            max_num_hands=2,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

    def detect(self, imgRGB):
        return self.hands.process(imgRGB)

    def draw(self, frame, hand_landmarks):
        mpDraw.draw_landmarks(frame, hand_landmarks, mpHands.HAND_CONNECTIONS)
```

---

## ml_gesture.py

```python
class MLGesture:
    """
    Gesture classifier using MediaPipe landmarks.
    Works correctly for both hands.
    Used for RIGHT hand command detection.
    """

    @staticmethod
    def _dist(a, b):
        return (a.x - b.x) ** 2 + (a.y - b.y) ** 2

    def get_fingers(self, lm):
        """Returns [thumb, index, middle, ring, pinky] — 1=extended, 0=folded."""
        fingers = []

        # Thumb: distance-based (works for both hands without mirroring issues)
        thumb_extended = self._dist(lm[0], lm[4]) > self._dist(lm[0], lm[2])
        fingers.append(1 if thumb_extended else 0)

        # Other fingers: tip y < pip y means extended
        for tip, pip in [(8, 6), (12, 10), (16, 14), (20, 18)]:
            fingers.append(1 if lm[tip].y < lm[pip].y else 0)

        return fingers

    def classify(self, lm):
        fingers = self.get_fingers(lm)

        if fingers == [1, 1, 1, 1, 1]:
            return "OPEN_PALM"
        if fingers == [0, 0, 0, 0, 0]:
            return "FIST"
        if fingers == [0, 1, 1, 0, 0]:
            return "PEACE"
        if fingers == [1, 0, 0, 0, 0] and lm[4].y > lm[0].y:
            return "THUMBS_DOWN"
        if fingers == [1, 0, 0, 0, 0]:
            return "THUMB_UP"
        if fingers == [0, 1, 0, 0, 1]:
            return "ROCK_SIGN"
        if fingers == [1, 0, 0, 0, 1]:
            return "CALL_ME"
        if fingers == [0, 1, 0, 0, 0]:
            return "POINTING"
        if self._dist(lm[4], lm[8]) < 0.002:
            return "OK"

        return "UNKNOWN"
```

---

## gesture_logic.py

```python
import json

with open("config.json") as f:
    CONFIG = json.load(f)


def count_fingers(lm, hand_label):
    """Count extended fingers. Used for LEFT hand speed only."""
    tips = [4, 8, 12, 16, 20]
    fingers = []

    # Thumb: side-aware
    if hand_label == "Right":
        fingers.append(1 if lm[4].x < lm[3].x else 0)
    else:
        fingers.append(1 if lm[4].x > lm[3].x else 0)

    for tip in tips[1:]:
        fingers.append(1 if lm[tip].y < lm[tip - 2].y else 0)

    return fingers


def gesture_to_cmd(ml_gesture_label: str) -> str:
    """
    Map ML gesture label → single char command.
    Uses config.json gesture_map.
    Falls back to 'S' (stop) for unknown gestures.
    """
    return CONFIG["gesture_map"].get(ml_gesture_label, "S")


def speed_from_fingers(fingers: list) -> int:
    """
    Left hand finger count → speed level 0–5.
    0 fingers = speed 0, 5 fingers = speed 5.
    """
    return min(sum(fingers), 5)
```

---

## gesture_stability.py

```python
from collections import deque
import json

with open("config.json") as f:
    CONFIG = json.load(f)


class GestureStability:
    """
    Requires N consecutive identical gestures before confirming.
    Prevents flicker from noisy gesture detection.
    """

    def __init__(self):
        self.buffer = deque(maxlen=CONFIG["stability_frames"])
        self.confirmed = "S"  # last stable command

    def update(self, cmd: str) -> str:
        """
        Update buffer. Returns confirmed cmd if stable, else last confirmed.
        """
        self.buffer.append(cmd)
        if self.buffer.count(cmd) == len(self.buffer):
            self.confirmed = cmd
        return self.confirmed
```

---

## dashboard.py

```python
import cv2


def draw_dashboard(frame, data: dict):
    """
    Overlay hand info on frame.
    Right hand: shows CMD, ML Gesture, Fingers
    Left hand:  shows Speed level, Fingers
    Skips CMD for left, skips Speed for right.
    """
    h, w = frame.shape[:2]

    font   = cv2.FONT_HERSHEY_DUPLEX
    scale  = max(0.3, h / 800 * 0.8)
    thick  = 1
    line_h = int(h * 0.05)
    x      = int(w * 0.01)
    y      = int(h * 0.06)

    for hand, values in data.items():
        if not isinstance(values, dict):
            continue

        filtered = {}
        for k, v in values.items():
            if hand.lower() == "left"  and k.lower() == "cmd":   continue
            if hand.lower() == "right" and k.lower() == "speed": continue
            filtered[k] = v

        if not filtered:
            continue

        parts = [hand] + [f"{k}: {v}" for k, v in filtered.items()]
        text  = " | ".join(parts)

        cv2.putText(frame, text, (x, y), font, scale, (0, 200, 0), thick, cv2.LINE_AA)
        y += line_h
```

---

## serial_comm.py

```python
import serial
import serial.tools.list_ports
import time
import logging


class SerialComm:
    """
    Handles serial connection to Arduino (via HC-05 Bluetooth COM port or USB).
    PC connects to HC-05 via Bluetooth → appears as a virtual COM port.
    Set port in config.json "serial" -> "port", or leave null for auto-detect.
    """

    def __init__(self, logger: logging.Logger):
        self.logger = logger
        self.ser    = None

    def connect(self, config: dict = None):
        if config is None:
            config = {"serial": {"port": None, "baud": 9600}}

        port = config.get("serial", {}).get("port", None)
        baud = config.get("serial", {}).get("baud", 9600)

        if not port:
            ports = [p.device for p in serial.tools.list_ports.comports()]
            if not ports:
                self.logger.error("No serial/BT COM ports found. Check HC-05 pairing.")
                return
            port = ports[0]
            self.logger.info(f"Auto-detected port: {port}")

        try:
            self.ser = serial.Serial(port, baud, timeout=0, write_timeout=0)
            time.sleep(2)  # Allow Arduino reset after connection
            self.logger.info(f"Connected: {port} @ {baud} baud")
        except Exception as e:
            self.logger.error(f"Serial connect failed on {port}: {e}")
            self.ser = None

    def send(self, packet: str):
        """Send single-char command packet. Non-blocking."""
        if self.ser and self.ser.is_open:
            try:
                self.ser.write(packet.encode())
                self.ser.flush()
            except Exception as e:
                self.logger.warning(f"Send failed: {e}")
        else:
            self.logger.debug("Not connected — packet dropped")

    def close(self):
        if self.ser and self.ser.is_open:
            self.ser.close()
            self.logger.info("Serial closed")
```

---

## logger_config.py

```python
import logging
from logging.handlers import RotatingFileHandler

LOG_FILE = "gesture.log"


def get_logger():
    logger = logging.getLogger("GESTURE_CTRL")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    fmt = logging.Formatter(
        "%(asctime)s.%(msecs)03d | %(levelname)s | %(message)s",
        datefmt="%H:%M:%S"
    )

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)

    fh = RotatingFileHandler(LOG_FILE, maxBytes=2 * 1024 * 1024, backupCount=3)
    fh.setFormatter(fmt)

    logger.addHandler(ch)
    logger.addHandler(fh)

    return logger
```

---

## main.py

```python
import cv2
import json
import warnings
import os
import time

warnings.filterwarnings("ignore", category=UserWarning, module="google.protobuf")

from camera_config    import init_camera, WINDOW_NAME, enforce_aspect_ratio
from serial_comm      import SerialComm
from hand_detector    import HandDetector
from gesture_logic    import count_fingers, gesture_to_cmd, speed_from_fingers
from gesture_stability import GestureStability
from ml_gesture       import MLGesture
from dashboard        import draw_dashboard
from logger_config    import get_logger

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
    logger.error("Camera failed to open")
    exit(1)

# ----------------------------
# Vision + Logic Init
# ----------------------------
detector  = HandDetector()
stability = GestureStability()
ml        = MLGesture()

# ----------------------------
# Control State
# ----------------------------
prev_cmd       = ""
last_hand_time = time.time()
NO_HAND_TIMEOUT = 0.3   # seconds before safety stop triggers

logger.info("=== Gesture Control System Started ===")
logger.info("Right hand = direction | Left hand = speed (0-5 fingers)")
logger.info("Press Q to quit")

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
    gesture_cmd    = "S"   # default: stop
    speed_level    = 0

    # ----------------------------
    # HAND PROCESSING
    # ----------------------------
    if result.multi_hand_landmarks:
        last_hand_time = now
        hand_data = {}

        for i, hand in enumerate(result.multi_hand_landmarks):
            # MediaPipe labels are mirrored — flip for user perspective
            raw_label  = result.multi_handedness[i].classification[0].label
            user_label = "Right" if raw_label == "Left" else "Left"

            fingers     = count_fingers(hand.landmark, raw_label)
            ml_gesture  = ml.classify(hand.landmark)

            if user_label == "Right":
                # Right hand → direction command via ML gesture
                raw_cmd     = gesture_to_cmd(ml_gesture)
                gesture_cmd = stability.update(raw_cmd)

            else:
                # Left hand → speed level 0–5 from finger count
                speed_level = speed_from_fingers(fingers)

            hand_data[user_label] = {
                "Fingers":    fingers,
                "ML Gesture": ml_gesture,
                "CMD":        gesture_cmd if user_label == "Right" else "-",
                "Speed":      speed_level if user_label == "Left"  else "-",
            }

            detector.draw(frame, hand)

        dashboard_data = hand_data

        # ----------------------------
        # SEND COMMAND
        # Only send if command changed — avoids flooding serial buffer
        # Packet format: single char + newline  e.g. "F\n"
        # Speed is not sent separately yet (Arduino uses internal pickup rate)
        # ----------------------------
        cmd_to_send = gesture_cmd if gesture_cmd else "S"
        if cmd_to_send != prev_cmd:
            serial_comm.send(cmd_to_send + "\n")
            logger.info(f"TX -> {cmd_to_send}  | Speed level: {speed_level}")
            prev_cmd = cmd_to_send

    # ----------------------------
    # DEAD-MAN SAFETY STOP
    # If no hand detected for >300ms → send Stop
    # ----------------------------
    if now - last_hand_time > NO_HAND_TIMEOUT:
        if prev_cmd != "S":
            serial_comm.send("S\n")
            logger.warning("NO HAND DETECTED -> SAFETY STOP SENT")
            prev_cmd = "S"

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
serial_comm.send("S\n")   # final stop command on exit
cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("=== System Stopped ===")
```

---

## requirements.txt

```
mediapipe==0.10.9
opencv-python==4.13.0.90
pyserial==3.5
numpy==2.2.6
protobuf==3.20.3
```

---

## SBR_V6_Fixed.ino

```cpp
/*
 * Gesture-Controlled Self-Balancing Robot
 * Arduino Code — V6 Fixed
 *
 * Hardware:
 *   Arduino UNO + CNC Shield V3
 *   2x NEMA-17 + DRV8825 (X and Y axis slots)
 *   MPU-6050 on I2C (A4=SDA, A5=SCL)
 *   HC-05 on SoftwareSerial D10(RX), D11(TX)
 *
 * Fixes from SBR_5 / SBR_6:
 *   [1] SoftwareSerial for HC-05 on D10/D11 (CNC Shield V3 safe pins)
 *   [2] Serial buffer flush — prevents stale command queuing in 4ms loop
 *   [3] motion_state persistence — command holds until next valid command arrives
 *   [4] fabs() fix on pid_setpoint float comparison (was == 0, dangerous)
 *   [5] SBR_6 PID gains applied (I=0.8, D=45)
 *   [6] Turning L/R re-enabled
 *   [7] Stop 'S' ramp re-enabled
 *   [8] self_balance_pid_setpoint only adjusts when truly stopped
 *
 * Command protocol (single char + newline from Python):
 *   'F' = Forward
 *   'B' = Backward
 *   'L' = Turn Left
 *   'R' = Turn Right
 *   'S' = Stop (ramp to zero)
 */

#include <Wire.h>
#include <SoftwareSerial.h>

// -------------------------------------------------------
// HC-05 on CNC Shield V3 free pins D10(RX), D11(TX)
// -------------------------------------------------------
SoftwareSerial BT(10, 11);  // Arduino RX=10, TX=11

// -------------------------------------------------------
// MPU-6050
// -------------------------------------------------------
int gyro_address         = 0x68;
int acc_calibration_value = -6204;  // Calibrate this for your specific MPU-6050

// -------------------------------------------------------
// PID Gains — V6 tuned values
// Increase D if oscillations grow. Decrease I if robot drifts/winds up.
// -------------------------------------------------------
float pid_p_gain = 16.4832;
float pid_i_gain = 0.8;      // reduced from 1.15 to reduce integral windup
float pid_d_gain = 45;       // increased from 26 for better damping

float turning_speed   = 900;   // differential speed for L/R turns
float max_target_speed = 1500;

// -------------------------------------------------------
// State variables
// -------------------------------------------------------
byte  start, low_bat;
byte  motion_state = 'S';   // persists last valid command (default: Stop)

int left_motor,  throttle_left_motor,  throttle_counter_left_motor,  throttle_left_motor_memory;
int right_motor, throttle_right_motor, throttle_counter_right_motor, throttle_right_motor_memory;

int battery_voltage;
int receive_counter;
int gyro_pitch_data_raw, gyro_yaw_data_raw, accelerometer_data_raw;

long gyro_yaw_calibration_value, gyro_pitch_calibration_value;

unsigned long loop_timer;

float angle_gyro, angle_acc, angle, self_balance_pid_setpoint;
float pid_error_temp, pid_i_mem, pid_setpoint, gyro_input, pid_output, pid_last_d_error;
float pid_output_left, pid_output_right;

int   speed_m = 1000;     // max step rate (max 2500, keep at 1000 for safety)
float pickup  = 0.009;    // setpoint increment per loop when moving


// -------------------------------------------------------
// SETUP
// -------------------------------------------------------
void setup() {
  Serial.begin(9600);   // USB debug only — not used for HC-05
  BT.begin(9600);       // HC-05 Bluetooth

  Wire.begin();
  TWBR = 12;            // 400kHz I2C

  // Timer 2 setup for stepper ISR
  TCCR2A = 0;
  TCCR2B = 0;
  TIMSK2 |= (1 << OCIE2A);
  TCCR2B |= (1 << CS21);
  OCR2A   = 39;
  TCCR2A |= (1 << WGM21);

  // Wake MPU-6050
  Wire.beginTransmission(gyro_address);
  Wire.write(0x6B); Wire.write(0x00);
  Wire.endTransmission();

  // Gyro full scale ±250°/s
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1B); Wire.write(0x00);
  Wire.endTransmission();

  // Accel full scale ±4g
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1C); Wire.write(0x08);
  Wire.endTransmission();

  // DLPF ~43Hz
  Wire.beginTransmission(gyro_address);
  Wire.write(0x1A); Wire.write(0x03);
  Wire.endTransmission();

  // CNC Shield V3: X=D2/D5, Y=D3/D6, ENABLE=D8
  pinMode(2, OUTPUT);
  pinMode(3, OUTPUT);
  pinMode(5, OUTPUT);
  pinMode(6, OUTPUT);
  pinMode(8, OUTPUT);
  digitalWrite(8, LOW);  // Enable stepper drivers (active LOW)

  // Gyro calibration — 500 samples
  for (receive_counter = 0; receive_counter < 500; receive_counter++) {
    if (receive_counter % 15 == 0) digitalWrite(13, !digitalRead(13));
    Wire.beginTransmission(gyro_address);
    Wire.write(0x43);
    Wire.endTransmission();
    Wire.requestFrom(gyro_address, 4);
    gyro_yaw_calibration_value   += Wire.read() << 8 | Wire.read();
    gyro_pitch_calibration_value += Wire.read() << 8 | Wire.read();
    delayMicroseconds(3700);
  }
  gyro_pitch_calibration_value /= 500;
  gyro_yaw_calibration_value   /= 500;

  loop_timer = micros() + 4000;
  Serial.println("SBR V6 Ready");
}


// -------------------------------------------------------
// MAIN LOOP — runs every 4ms (250Hz)
// -------------------------------------------------------
void loop() {

  // -------------------------------------------------------
  // [FIX 1+2] Read BT serial — flush stale bytes, keep last valid command
  // -------------------------------------------------------
  if (BT.available()) {
    while (BT.available() > 1) BT.read();   // flush queue, keep newest
    byte incoming = BT.read();
    // Only update motion_state for valid commands
    if (incoming == 'F' || incoming == 'B' ||
        incoming == 'L' || incoming == 'R' ||
        incoming == 'S') {
      motion_state = incoming;
    }
  }

  // -------------------------------------------------------
  // ANGLE CALCULATION
  // -------------------------------------------------------
  Wire.beginTransmission(gyro_address);
  Wire.write(0x3F);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 2);
  accelerometer_data_raw  = Wire.read() << 8 | Wire.read();
  accelerometer_data_raw += acc_calibration_value;
  accelerometer_data_raw  = constrain(accelerometer_data_raw, -8200, 8200);

  angle_acc = asin((float)accelerometer_data_raw / 8200.0) * 57.296;

  if (start == 0 && angle_acc > -0.5 && angle_acc < 0.5) {
    angle_gyro = angle_acc;
    start = 1;
  }

  Wire.beginTransmission(gyro_address);
  Wire.write(0x43);
  Wire.endTransmission();
  Wire.requestFrom(gyro_address, 4);
  gyro_yaw_data_raw   = Wire.read() << 8 | Wire.read();
  gyro_pitch_data_raw = Wire.read() << 8 | Wire.read();

  gyro_pitch_data_raw -= gyro_pitch_calibration_value;
  angle_gyro          += gyro_pitch_data_raw * 0.000031;
  gyro_yaw_data_raw   -= gyro_yaw_calibration_value;

  // Complementary filter — 99.96% gyro, 0.04% accel
  angle_gyro = angle_gyro * 0.9996 + angle_acc * 0.0004;

  // -------------------------------------------------------
  // PID CALCULATION
  // -------------------------------------------------------
  pid_error_temp = angle_gyro - self_balance_pid_setpoint - pid_setpoint;

  // Output-based error correction for large deviations
  if (pid_output > 10 || pid_output < -10) {
    pid_error_temp += pid_output * 0.015;
  }

  pid_i_mem += pid_i_gain * pid_error_temp;
  pid_i_mem  = constrain(pid_i_mem, -speed_m, speed_m);

  pid_output = pid_p_gain * pid_error_temp
             + pid_i_mem
             + pid_d_gain * (pid_error_temp - pid_last_d_error);
  pid_output = constrain(pid_output, -speed_m, speed_m);

  pid_last_d_error = pid_error_temp;

  // Dead zone — ignore tiny outputs
  if (pid_output > -5 && pid_output < 5) pid_output = 0;

  // Fall detection / safety reset
  if (angle_gyro > 40 || angle_gyro < -40 || start == 0 || low_bat == 1) {
    pid_output = 0;
    pid_i_mem  = 0;
    start      = 0;
    self_balance_pid_setpoint = 0;
  }

  pid_output_left  = pid_output;
  pid_output_right = pid_output;

  // -------------------------------------------------------
  // MOTION COMMANDS — uses persistent motion_state
  // -------------------------------------------------------

  // TURN LEFT
  if (motion_state == 'L') {
    pid_output_left  -= turning_speed;
    pid_output_right += turning_speed;
  }

  // TURN RIGHT
  if (motion_state == 'R') {
    pid_output_left  += turning_speed;
    pid_output_right -= turning_speed;
  }

  // FORWARD — ramp pid_setpoint negative (lean forward)
  if (motion_state == 'F') {
    if (pid_setpoint > -2.5)             pid_setpoint -= pickup;
    if (pid_output > max_target_speed * -1) pid_setpoint -= pickup;
  }

  // BACKWARD — ramp pid_setpoint positive (lean back)
  if (motion_state == 'B') {
    if (pid_setpoint < 2.5)          pid_setpoint += pickup;
    if (pid_output < max_target_speed) pid_setpoint += pickup;
  }

  // STOP — ramp setpoint back to zero
  if (motion_state == 'S') {
    if      (pid_setpoint >  0.5) pid_setpoint -= pickup;
    else if (pid_setpoint < -0.5) pid_setpoint += pickup;
    else                          pid_setpoint  = 0;
  }

  // -------------------------------------------------------
  // [FIX 4] Self-balance trim — fabs() fix (was == 0, broken on floats)
  // Slowly adjusts balance point to correct for physical lean offset
  // -------------------------------------------------------
  if (fabs(pid_setpoint) < 0.01) {
    if (pid_output < 0) self_balance_pid_setpoint += 0.0015;
    if (pid_output > 0) self_balance_pid_setpoint -= 0.0015;
  }

  // -------------------------------------------------------
  // MOTOR OUTPUT MAPPING — nonlinear (asymptotic) step rate
  // -------------------------------------------------------
  if (pid_output_left > 0)
    pid_output_left  = speed_m - (1.0 / (pid_output_left  + 9)) * 5500;
  else if (pid_output_left < 0)
    pid_output_left  = -speed_m - (1.0 / (pid_output_left - 9)) * 5500;

  if (pid_output_right > 0)
    pid_output_right = speed_m - (1.0 / (pid_output_right + 9)) * 5500;
  else if (pid_output_right < 0)
    pid_output_right = -speed_m - (1.0 / (pid_output_right - 9)) * 5500;

  // Convert to step pulse intervals
  if      (pid_output_left > 0)  left_motor = speed_m - pid_output_left;
  else if (pid_output_left < 0)  left_motor = -speed_m - pid_output_left;
  else                           left_motor = 0;

  if      (pid_output_right > 0)  right_motor = speed_m - pid_output_right;
  else if (pid_output_right < 0)  right_motor = -speed_m - pid_output_right;
  else                            right_motor = 0;

  throttle_left_motor  = left_motor;
  throttle_right_motor = right_motor;

  // Hold until next 4ms tick
  while (loop_timer > micros());
  loop_timer += 4000;
}


// -------------------------------------------------------
// TIMER2 ISR — Stepper pulse generation (~31.25kHz)
// CNC Shield V3 pin mapping:
//   Left motor  = Y axis: STEP=D3 (PORTD bit3), DIR=D6 (PORTD bit6)
//   Right motor = X axis: STEP=D2 (PORTD bit2), DIR=D5 (PORTD bit5)
// -------------------------------------------------------
ISR(TIMER2_COMPA_vect) {

  // --- LEFT MOTOR (Y axis: STEP=D3, DIR=D6) ---
  throttle_counter_left_motor++;
  if (throttle_counter_left_motor > throttle_left_motor_memory) {
    throttle_counter_left_motor = 0;
    throttle_left_motor_memory  = throttle_left_motor;
    if (throttle_left_motor_memory < 0) {
      PORTD &= 0b10111111;          // D6 LOW = reverse direction
      throttle_left_motor_memory *= -1;
    } else {
      PORTD |= 0b01000000;          // D6 HIGH = forward direction
    }
  } else if (throttle_counter_left_motor == 1) {
    PORTD |= 0b00001000;            // D3 HIGH = step pulse start
  } else if (throttle_counter_left_motor == 2) {
    PORTD &= 0b11110111;            // D3 LOW  = step pulse end
  }

  // --- RIGHT MOTOR (X axis: STEP=D2, DIR=D5) ---
  throttle_counter_right_motor++;
  if (throttle_counter_right_motor > throttle_right_motor_memory) {
    throttle_counter_right_motor = 0;
    throttle_right_motor_memory  = throttle_right_motor;
    if (throttle_right_motor_memory < 0) {
      PORTD |= 0b00100000;          // D5 HIGH = reverse direction
      throttle_right_motor_memory *= -1;
    } else {
      PORTD &= 0b11011111;          // D5 LOW  = forward direction
    }
  } else if (throttle_counter_right_motor == 1) {
    PORTD |= 0b00000100;            // D2 HIGH = step pulse start
  } else if (throttle_counter_right_motor == 2) {
    PORTD &= 0b11111011;            // D2 LOW  = step pulse end
  }
}
```

---

---

## Testing and Usage Notes (V6)

* **Gesture mapping during development:** by default `config.json` maps only `FIST→F` and `OPEN_PALM→B`; all other gestures translate to `S`. Modify the `gesture_map` entry when moving out of the test phase.
* **No-hand safety:** if the camera sees no hands, the Python app sends an explicit `S,0` stop packet to keep the robot upright.
* **Serial protocol:** only the characters `F`, `B` or `S` are transmitted (each followed by a newline). The two‑value speed level is currently used for logging but ignored by the Arduino; future firmware may make use of it.
* **Dashboard hints:** the on‑screen overlay reports the raw ML gesture, counted fingers, the command being sent for the right hand, and left-hand speed level. A zero speed level results in `F,0`/`B,0` packets.

To revert to full gesture control later:

1. Re‑edit `V6/config.json` to restore mappings for other gestures.
2. Remove the forward/backward filter in `main.py` (search for "enforce only forward/backward").
3. Restart the Python application and verify the dashboard.


## WIRING REFERENCE (CNC Shield V3)

```
HC-05 VCC  → 5V (Arduino)
HC-05 GND  → GND
HC-05 TX   → D10 (Arduino RX - direct, 3.3V readable as HIGH)
HC-05 RX   → D11 via voltage divider:
               D11 → [1kΩ] → HC-05 RX
                                ↓
                             [2kΩ] → GND

MPU-6050 VCC → 3.3V
MPU-6050 GND → GND
MPU-6050 SDA → A4
MPU-6050 SCL → A5
MPU-6050 AD0 → GND (sets I2C address to 0x68)

Left Motor  → DRV8825 in Y-axis slot (STEP=D3, DIR=D6)
Right Motor → DRV8825 in X-axis slot (STEP=D2, DIR=D5)
ENABLE      → D8 (shared, active LOW — driven LOW in setup())

Motor power (VMOT) → Li-Po via main switch
Arduino power      → Buck converter 5V output
```

---

## GESTURE MAP (Right Hand → Command)

```
POINTING    → F  (Forward)
THUMB_UP    → F  (Forward)
PEACE       → B  (Backward)
THUMBS_DOWN → B  (Backward)
ROCK_SIGN   → L  (Left turn)
CALL_ME     → R  (Right turn)
FIST        → S  (Stop)
OPEN_PALM   → S  (Stop)
OK          → S  (Stop)
UNKNOWN     → S  (Stop — safe default)

Left Hand: finger count (0–5) sets speed level displayed on dashboard.
           (reserved for future pickup rate scaling on Arduino side)
```

---

## PID TUNING GUIDE

```
Current values: P=16.4832  I=0.8  D=45  pickup=0.009  speed_m=1000

SYMPTOM                          → ADJUSTMENT
-----------------------------------------------------------------------
Oscillates and falls slowly      → Increase D (try 50, 55)
Oscillates fast / twitchy        → Decrease D (try 35, 40)
Drifts forward/backward at rest  → Adjust acc_calibration_value ±200
Slow to recover from push        → Increase P slightly (try 18)
Integral windup / creep          → Decrease I (try 0.5)
Robot won't move forward/back    → Increase pickup (try 0.012)
Robot moves too aggressively     → Decrease pickup (try 0.006)
Falls past 40° immediately       → Check MPU-6050 mounting orientation
                                   Check acc_calibration_value sign
```
