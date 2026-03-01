import cv2
import json

with open("config.json") as f:
    config = json.load(f)

WINDOW_NAME = "SBR V6 - Gesture Control"

def init_camera():
    cap = cv2.VideoCapture(config["camera_index"])
    return cap

def enforce_aspect_ratio(frame):
    return frame