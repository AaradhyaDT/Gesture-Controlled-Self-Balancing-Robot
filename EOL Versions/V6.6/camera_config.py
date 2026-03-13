# camera_config.py — V6.5 (unchanged in V6.6)

import cv2
import json
import os
import re

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")
with open(CONFIG_PATH) as f:
    raw = f.read()
    stripped = re.sub(r"/\*.*?\*/", "", raw, flags=re.DOTALL)
    stripped = re.sub(r"//.*", "", stripped)
    CONFIG = json.loads(stripped)

WINDOW_NAME  = "Hand Debug"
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
    """Call once per frame to lock the window to 16:9."""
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
    if abs(expected_h - h) > abs(expected_w - w):
        cv2.resizeWindow(WINDOW_NAME, w, expected_h)
    else:
        cv2.resizeWindow(WINDOW_NAME, expected_w, h)
