import cv2
import mediapipe as mp
from mediapipe.python.solutions import drawing_utils

mp_hands = mp.solutions.hands
mp_drawing = drawing_utils

class HandDetector:
    def __init__(self,
                 mode=False,
                 max_hands=2,
                 detection_confidence=0.7,
                 tracking_confidence=0.5):
        self.hands = mp_hands.Hands(
            static_image_mode=mode,
            max_num_hands=max_hands,
            min_detection_confidence=detection_confidence,
            min_tracking_confidence=tracking_confidence
        )

    def detect(self, frame):
        return self.hands.process(frame)

    def draw(self, frame, hand_landmarks):
        mp_drawing.draw_landmarks(
            frame, hand_landmarks, mp_hands.HAND_CONNECTIONS
        )

    def count_fingers(self, hand_landmarks, hand_label):
        finger_tips = [4, 8, 12, 16, 20]
        fingers = []

        # Thumb
        if hand_label == "Right":
            fingers.append(
                hand_landmarks.landmark[4].x <
                hand_landmarks.landmark[3].x
            )
        else:
            fingers.append(
                hand_landmarks.landmark[4].x >
                hand_landmarks.landmark[3].x
            )

        # Other fingers
        for tip in finger_tips[1:]:
            fingers.append(
                hand_landmarks.landmark[tip].y <
                hand_landmarks.landmark[tip - 2].y
            )

        return fingers.count(True)
