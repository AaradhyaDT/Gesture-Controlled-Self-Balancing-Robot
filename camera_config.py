import cv2
import json

WINDOW_NAME = "Gesture Control SBR"

with open("config.json", "r") as f:
    cfg = json.load(f)

def init_camera():
    cam = cfg["camera"]
    cap = cv2.VideoCapture(cam["index"])
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, cam["width"])
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, cam["height"])
    return cap

def setup_window():
    win = cfg["window"]
    flags = cv2.WINDOW_NORMAL if win["resizable"] else cv2.WINDOW_AUTOSIZE
    cv2.namedWindow(WINDOW_NAME, flags)
    cv2.resizeWindow(WINDOW_NAME, win["max_width"], win["max_height"])

def enforce_aspect_ratio(frame):
    return frame
