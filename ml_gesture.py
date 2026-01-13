import math

class MLGesture:
    """Fast rule-based gesture classifier using hand landmarks (both hands supported)"""

    def get_fingers(self, lm, hand_label="Right"):
        """
        Returns [thumb, index, middle, ring, pinky] as 1=extended, 0=folded
        lm: list of 21 landmarks from MediaPipe
        hand_label: "Right" or "Left"
        """
        fingers = []

        # Thumb: check direction relative to hand MCP
        if hand_label.lower() == "right":
            fingers.append(1 if lm[4].x > lm[2].x else 0)
        else:  # left hand
            fingers.append(1 if lm[4].x < lm[2].x else 0)

        # Other fingers: tip y < pip y => extended
        fingers.append(1 if lm[8].y < lm[6].y else 0)   # index
        fingers.append(1 if lm[12].y < lm[10].y else 0) # middle
        fingers.append(1 if lm[16].y < lm[14].y else 0) # ring
        fingers.append(1 if lm[20].y < lm[18].y else 0) # pinky

        return fingers

    def classify(self, lm, hand_label="Right"):
        """
        Classify gesture based on landmarks.
        lm: list of 21 landmarks
        hand_label: "Right" or "Left"
        Returns: string gesture name
        """
        fingers = self.get_fingers(lm, hand_label)
        t, i, m, r, p = fingers

        # OPEN PALM: all fingers extended
        if fingers == [1, 1, 1, 1, 1]:
            return "OPEN_PALM"

        # FIST: all fingers folded
        elif fingers == [0, 0, 0, 0, 0]:
            return "FIST"

        # PEACE: index & middle extended, others folded
        elif fingers == [0, 1, 1, 0, 0]:
            return "PEACE"

        # THUMB_UP: thumb extended, others folded
        elif fingers == [1, 0, 0, 0, 0]:
            return "THUMB_UP"

        # ROCK_SIGN: index & pinky extended, others folded
        elif fingers == [0, 1, 0, 0, 1]:
            return "ROCK_SIGN"

        # CALL_ME: thumb & pinky extended, others folded
        elif fingers == [1, 0, 0, 0, 1]:
            return "CALL_ME"

        # POINTING: index extended, others folded
        elif fingers == [0, 1, 0, 0, 0]:
            return "POINTING"

        # OK gesture: thumb tip touches index tip (squared distance for speed)
        dx = lm[4].x - lm[8].x
        dy = lm[4].y - lm[8].y
        if dx*dx + dy*dy < 0.0025:  # distance < 0.05
            return "OK"

        return "UNKNOWN"
