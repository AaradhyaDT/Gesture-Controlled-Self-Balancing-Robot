# hand_detector.py — V7
#
# Changes from V6.5 (for V7):
#   [V7-1] max_num_hands reduced from 2 to 1.
#           Only one hand is ever needed for commands — detecting a second
#           hand was wasted work. MediaPipe now stops searching after the
#           first hand is found each frame.

import mediapipe as mp

mpHands = mp.solutions.hands
mpDraw  = mp.solutions.drawing_utils


class HandDetector:
    def __init__(self):
        self.hands = mpHands.Hands(
            max_num_hands=1,
            min_detection_confidence=0.5
        )

    def detect(self, imgRGB):
        return self.hands.process(imgRGB)

    def draw(self, frame, hand_landmarks):
        mpDraw.draw_landmarks(frame, hand_landmarks, mpHands.HAND_CONNECTIONS)