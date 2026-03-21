# main.py — V7
#
# Changes from V6.6 (for V7):
#   [V7-1] Both hands map to commands. Speed display removed.
#   [V7-2] max_num_hands=1 in HandDetector — first detected hand only.
#   [V7-3] Dashboard shows Hand, Fingers, ML, CMD. No Speed field.
#   [V7-4] Smooth transition mode (press 'm' to toggle):
#
#           DIRECT mode (default):
#             Commands sent immediately on change — existing behaviour.
#
#           SMOOTH mode:
#             Cross-group transitions (LINEAR <-> ROTATIONAL) use momentum
#             compensation before executing the new command:
#
#             Step 1 — COMPENSATE:
#               If prev command was F, inject B for the same number of
#               frames F was held (mirrors the pid_setpoint ramp back to
#               zero). If prev was B, inject F. If prev was S, skip step 1.
#               Hold count is capped at the pid_setpoint ramp ceiling
#               (2.5 / pickup = ~278 Arduino loops). Python frames are
#               counted consistently so the ratio cancels.
#
#             Step 2 — STABILISE:
#               Send Stop until gesture_stability confirms the incoming
#               command for a full buffer (stability_frames, default 6).
#
#             Step 3 — EXECUTE:
#               Send the new command.
#
#             Same-group transitions (F<->B, L<->R, etc.) bypass all steps.
#
#           Motion groups:
#             LINEAR    : F, B, S
#             ROTATIONAL: L, R, O, X
#
#           Press 'q' to quit, 'm' to toggle mode.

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
    "L": 76,   # Turn Left  — 2 fingers
    "R": 82,   # Turn Right — 3 fingers
    "O": 79,   # Rotate CW  — 4 fintgers
    "X": 88,   # Rotate CCW — 5 fingers
    "S": 83,   # E-Stop     — no hand
}

# Opposite command for momentum compensation
OPPOSITE = {"F": "B", "B": "F"}          

# Motion type groups
MOTION_GROUP = {
    "F": "linear", "B": "linear", "S": "linear",
    "L": "rotational", "R": "rotational",
    "O": "rotational", "X": "rotational",
}

# Transition states
STATE_IDLE       = "idle"        # normal operation
STATE_COMPENSATE = "compensate"  # injecting opposite command
STATE_STABILISE  = "stabilise"   # holding Stop, waiting for stability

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

STABILITY_FRAMES = config.get("stability_frames", 6)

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

# State
prev_cmd    = ""
smooth_mode = False

# Smooth transition state machine
trans_state   = STATE_IDLE
pending_cmd   = ""    # the new command to execute after transition
comp_cmd      = ""    # the compensation command being injected (B or F)
comp_total    = 0     # how many frames to inject compensation for
comp_done     = 0     # how many compensation frames sent so far
stable_count  = 0     # consecutive frames pending_cmd confirmed during stabilise

# Linear hold counter — tracks how long F or B has been continuously held
linear_hold   = 0     # increments each frame F or B is the confirmed command

logger.info("System started — V7 | DIRECT mode | press 'm' to toggle Smooth mode")


def cross_group(cmd_a: str, cmd_b: str) -> bool:
    return MOTION_GROUP.get(cmd_a) != MOTION_GROUP.get(cmd_b)


def reset_transition():
    global trans_state, pending_cmd, comp_cmd, comp_total, comp_done, stable_count
    trans_state  = STATE_IDLE
    pending_cmd  = ""
    comp_cmd     = ""
    comp_total   = 0
    comp_done    = 0
    stable_count = 0


while True:
    ret, frame = cap.read()
    if not ret:
        continue

    imgRGB = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    result = detector.detect(imgRGB)

    dashboard_data = {}
    gesture_cmd    = None

    if result.multi_hand_landmarks:
        hand       = result.multi_hand_landmarks[0]
        raw_label  = result.multi_handedness[0].classification[0].label
        user_label = "Right" if raw_label == "Left" else "Left"

        fingers    = ml.get_fingers(hand.landmark, raw_label)
        ml_gesture = ml.classify(hand.landmark, raw_label)
        cmd        = fingers_to_cmd(fingers)
        gesture_cmd = stability.update(cmd)

        detector.draw(frame, hand)
        dashboard_data = {
            user_label: {
                "Fingers": fingers,
                "ML":      ml_gesture,
                "CMD":     gesture_cmd,
            }
        }
    else:
        gesture_cmd = stability.update("S")

    # ── Linear hold counter ───────────────────────────────────────────────
    # Track consecutive frames of F or B so we know how much momentum
    # has built up. Capped at 278 frames (~pid_setpoint ramp ceiling).
    if gesture_cmd in ("F", "B"):
        if gesture_cmd == prev_cmd:
            linear_hold = min(linear_hold + 1, 278)
        else:
            linear_hold = 1
    elif gesture_cmd == "S":
        # Decay hold on Stop — robot is ramping back down
        linear_hold = max(linear_hold - 1, 0)
    else:
        linear_hold = 0

    # ── Command dispatch ──────────────────────────────────────────────────

    if not smooth_mode:
        # DIRECT mode
        if gesture_cmd != prev_cmd:
            byte_val = CMD_BYTES.get(gesture_cmd, 83)
            serial_comm.send_byte(byte_val)
            logger.info(f"[DIRECT] {gesture_cmd} -> {byte_val}")
            prev_cmd = gesture_cmd

    else:
        # SMOOTH mode state machine
        if trans_state == STATE_IDLE:
            if gesture_cmd != prev_cmd:
                if cross_group(prev_cmd, gesture_cmd):
                    # Cross-group: start transition
                    pending_cmd = gesture_cmd
                    opp         = OPPOSITE.get(prev_cmd)

                    if opp and linear_hold > 0:
                        # Step 1: compensate with opposite command
                        trans_state = STATE_COMPENSATE
                        comp_cmd    = opp
                        comp_total  = linear_hold
                        comp_done   = 0
                        serial_comm.send_byte(CMD_BYTES[comp_cmd])
                        logger.info(f"[SMOOTH] Compensate: {prev_cmd} held {linear_hold} frames -> inject {comp_cmd}")
                        prev_cmd = comp_cmd
                    else:
                        # No momentum (came from S) — skip to stabilise
                        trans_state  = STATE_STABILISE
                        stable_count = 0
                        serial_comm.send_byte(CMD_BYTES["S"])
                        logger.info(f"[SMOOTH] No momentum, skip to stabilise -> {pending_cmd}")
                        prev_cmd = "S"
                else:
                    # Same group: send immediately
                    byte_val = CMD_BYTES.get(gesture_cmd, 83)
                    serial_comm.send_byte(byte_val)
                    logger.info(f"[SMOOTH] Same-group: {gesture_cmd} -> {byte_val}")
                    prev_cmd = gesture_cmd

        elif trans_state == STATE_COMPENSATE:
            comp_done += 1
            if comp_done < comp_total:
                # Keep injecting compensation
                serial_comm.send_byte(CMD_BYTES[comp_cmd])
            else:
                # Compensation done — move to stabilise
                trans_state  = STATE_STABILISE
                stable_count = 0
                serial_comm.send_byte(CMD_BYTES["S"])
                logger.info(f"[SMOOTH] Compensation done ({comp_done} frames) -> stabilising")
                prev_cmd = "S"

        elif trans_state == STATE_STABILISE:
            serial_comm.send_byte(CMD_BYTES["S"])

            if gesture_cmd == pending_cmd:
                stable_count += 1
            else:
                # Gesture changed — update target, reset count
                pending_cmd  = gesture_cmd
                stable_count = 1
                logger.info(f"[SMOOTH] Pending updated to {pending_cmd} mid-stabilise")

            if stable_count >= STABILITY_FRAMES:
                # Robot stable and gesture confirmed — execute
                byte_val = CMD_BYTES.get(pending_cmd, 83)
                serial_comm.send_byte(byte_val)
                logger.info(f"[SMOOTH] Execute: {pending_cmd} -> {byte_val}")
                prev_cmd    = pending_cmd
                linear_hold = 0
                reset_transition()

    # ── Mode + transition indicator ───────────────────────────────────────
    if trans_state == STATE_COMPENSATE:
        status = f"compensating {comp_done}/{comp_total}"
    elif trans_state == STATE_STABILISE:
        status = f"stabilising {stable_count}/{STABILITY_FRAMES}"
    else:
        status = "m=toggle"

    mode_str   = "SMOOTH" if smooth_mode else "DIRECT"
    hud_label  = f"{mode_str} mode | {status}"
    cv2.putText(frame, hud_label, (10, frame.shape[0] - 10),
                cv2.FONT_HERSHEY_DUPLEX, 0.42, (0, 0, 0), 1, cv2.LINE_AA)

    draw_dashboard(frame, dashboard_data)
    enforce_aspect_ratio()
    cv2.imshow(WINDOW_NAME, frame)

    key = cv2.waitKey(1) & 0xFF
    if key == ord("q"):
        break
    elif key == ord("m"):
        smooth_mode = not smooth_mode
        linear_hold = 0
        reset_transition()
        logger.info(f"Mode -> {'SMOOTH' if smooth_mode else 'DIRECT'}")

cap.release()
serial_comm.close()
cv2.destroyAllWindows()
logger.info("System stopped")