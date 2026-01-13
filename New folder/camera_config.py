import cv2
import json

WINDOW_NAME = "Gesture Control SBR"

with open("config.json", "r") as f:
    cfg = json.load(f)

def init_camera():
    cam = cfg["camera"]
    for i in range(5):  # Try indices 0 to 4
        cap = cv2.VideoCapture(i)
        if cap.isOpened():
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam["width"])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam["height"])
            print(f"Camera opened on index {i}")
            return cap
    print("No camera found")
    return cv2.VideoCapture(0)  # Return anyway

def setup_window():
    win = cfg["window"]
    flags = cv2.WINDOW_NORMAL if win["resizable"] else cv2.WINDOW_AUTOSIZE
    cv2.namedWindow(WINDOW_NAME, flags)
    cv2.resizeWindow(WINDOW_NAME, win["max_width"], win["max_height"])

def enforce_aspect_ratio(frame):
    return frame
