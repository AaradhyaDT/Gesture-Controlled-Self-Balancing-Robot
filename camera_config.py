import cv2

WINDOW_NAME = "Self Balancing Bot - V6"

def init_camera():
    cap = cv2.VideoCapture(0)
    cap.set(3, 640)
    cap.set(4, 480)
    return cap

def enforce_aspect_ratio(frame):
    return frame